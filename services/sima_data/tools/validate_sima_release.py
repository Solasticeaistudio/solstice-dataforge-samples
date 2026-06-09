#!/usr/bin/env python
"""
Validate and catalog the SIMA dataset release tree.

The validator is intentionally conservative: it catches hard release blockers
such as malformed JSONL, stale schema splits, manifest paths pointing outside a
pack, buyer-visible encoding artifacts, generated cache files, and basic array
or parquet readability issues. It also writes a machine-readable catalog for the
current tree layout.
"""

from __future__ import annotations

import argparse
import csv
import hashlib
import json
import math
import os
import re
import sys
from collections import Counter, defaultdict
from dataclasses import dataclass, field
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Iterable

try:
    import numpy as np  # type: ignore
except Exception:  # pragma: no cover - optional local dependency
    np = None

try:
    import pyarrow.parquet as pq  # type: ignore
except Exception:  # pragma: no cover - optional local dependency
    pq = None


TEXT_EXTENSIONS = {".md", ".txt", ".csv", ".json", ".jsonl", ".py"}
MOJIBAKE_PATTERNS = (
    "\u00e2",  # Common mojibake prefix for UTF-8 punctuation decoded as Windows-1252.
    "\u00c3\u00a2",  # Double-encoded variant of the same pattern.
    "\ufffd",
)
ARTIFACT_EXTENSIONS = {".pyc", ".db", ".zip"}
DEFAULT_SKIP_DIRS = {"archive", "catalog", ".git", "__pycache__"}


@dataclass
class Issue:
    severity: str
    path: str
    message: str
    line: int | None = None

    def as_dict(self) -> dict[str, Any]:
        payload = {
            "severity": self.severity,
            "path": self.path,
            "message": self.message,
        }
        if self.line is not None:
            payload["line"] = self.line
        return payload


@dataclass
class AssetSummary:
    path: str
    kind: str
    bytes: int
    rows: int | None = None
    columns: int | None = None
    schema_versions: list[str] = field(default_factory=list)
    sha256: str | None = None
    details: dict[str, Any] = field(default_factory=dict)

    def as_dict(self) -> dict[str, Any]:
        payload = {
            "path": self.path,
            "kind": self.kind,
            "bytes": self.bytes,
        }
        if self.rows is not None:
            payload["rows"] = self.rows
        if self.columns is not None:
            payload["columns"] = self.columns
        if self.schema_versions:
            payload["schema_versions"] = self.schema_versions
        if self.sha256:
            payload["sha256"] = self.sha256
        if self.details:
            payload["details"] = self.details
        return payload


@dataclass
class DatasetSummary:
    name: str
    version: str
    section: str
    release_status: str = "candidate"
    paths: set[str] = field(default_factory=set)
    schema_versions: Counter[str] = field(default_factory=Counter)
    row_counts: Counter[str] = field(default_factory=Counter)
    file_counts: Counter[str] = field(default_factory=Counter)
    assets: list[AssetSummary] = field(default_factory=list)

    def as_dict(self) -> dict[str, Any]:
        return {
            "name": self.name,
            "version": self.version,
            "section": self.section,
            "release_status": self.release_status,
            "paths": sorted(self.paths),
            "schema_versions": dict(sorted(self.schema_versions.items())),
            "row_counts": dict(sorted(self.row_counts.items())),
            "file_counts": dict(sorted(self.file_counts.items())),
            "assets": [asset.as_dict() for asset in self.assets],
        }


class ReleaseValidator:
    def __init__(
        self,
        root: Path,
        include_archive: bool = False,
        hash_limit_mb: int = 512,
        max_jsonl_duplicate_tracking: int = 250_000,
    ) -> None:
        self.root = root.resolve()
        self.include_archive = include_archive
        self.hash_limit = hash_limit_mb * 1024 * 1024
        self.max_jsonl_duplicate_tracking = max_jsonl_duplicate_tracking
        self.issues: list[Issue] = []
        self.assets: list[AssetSummary] = []
        self.datasets: dict[tuple[str, str, str], DatasetSummary] = {}

    def run(self) -> dict[str, Any]:
        for path in self.iter_files():
            suffix = path.suffix.lower()
            try:
                if suffix == ".jsonl":
                    asset = self.validate_jsonl(path)
                elif suffix == ".csv":
                    asset = self.validate_csv(path)
                elif suffix == ".parquet":
                    asset = self.validate_parquet(path)
                elif suffix == ".npy":
                    asset = self.validate_npy(path)
                elif suffix in {".json"}:
                    asset = self.validate_json(path)
                elif suffix in {".md", ".txt", ".py"}:
                    asset = self.validate_text(path)
                else:
                    asset = AssetSummary(self.rel(path), suffix.lstrip(".") or "file", path.stat().st_size)
                    if path.stat().st_size <= self.hash_limit:
                        asset.sha256 = self.sha256(path)
            except Exception as exc:  # pragma: no cover - defensive validator boundary
                self.add_issue("high", path, f"validator failed: {exc}")
                asset = AssetSummary(self.rel(path), suffix.lstrip(".") or "file", path.stat().st_size)

            if suffix in ARTIFACT_EXTENSIONS and "archive" not in path.parts:
                self.add_issue("medium", path, f"generated artifact still in release tree: {suffix}")

            self.assets.append(asset)
            self.add_asset_to_dataset(path, asset)

        self.cross_check_aestrea()
        self.cross_check_manifests()

        return self.catalog()

    def iter_files(self) -> Iterable[Path]:
        skip_dirs = set(DEFAULT_SKIP_DIRS)
        if self.include_archive:
            skip_dirs.discard("archive")

        for current, dirs, files in os.walk(self.root):
            current_path = Path(current)
            dirs[:] = [name for name in dirs if name not in skip_dirs]
            for name in files:
                yield current_path / name

    def rel(self, path: Path) -> str:
        return path.resolve().relative_to(self.root).as_posix()

    def add_issue(self, severity: str, path: Path, message: str, line: int | None = None) -> None:
        self.issues.append(Issue(severity, self.rel(path), message, line))

    def sha256(self, path: Path) -> str:
        digest = hashlib.sha256()
        with path.open("rb") as handle:
            for chunk in iter(lambda: handle.read(1024 * 1024), b""):
                digest.update(chunk)
        return digest.hexdigest()

    def dataset_key_for_path(self, path: Path) -> tuple[str, str, str]:
        relative = path.resolve().relative_to(self.root)
        parts = relative.parts
        if len(parts) >= 2 and parts[0] in {"engines", "archive"}:
            return parts[0], parts[1], "unversioned"

        if len(parts) >= 3 and parts[0] in {"datasets", "samples"}:
            section = parts[0]
            name = parts[1]
            version = parts[2] if len(parts) >= 3 else "unversioned"
            return section, name, version

        if len(parts) >= 2 and path.is_relative_to(self.root / "Dataset Engines"):
            return "engines", "legacy_dataset_engines", "unversioned"

        if len(parts) >= 2:
            return "root", parts[0], "unversioned"

        return "root", path.stem, "unversioned"

    def add_asset_to_dataset(self, path: Path, asset: AssetSummary) -> None:
        section, name, version = self.dataset_key_for_path(path)
        key = (section, name, version)
        dataset = self.datasets.setdefault(key, DatasetSummary(name=name, version=version, section=section))
        dataset.paths.add(str(Path(asset.path).parts[0]) if Path(asset.path).parts else asset.path)
        dataset.file_counts[asset.kind] += 1
        if asset.rows is not None:
            dataset.row_counts[asset.path] = asset.rows
        for version_name in asset.schema_versions:
            dataset.schema_versions[version_name] += 1
        if len(dataset.assets) < 200:
            dataset.assets.append(asset)

    def validate_jsonl(self, path: Path) -> AssetSummary:
        schemas: Counter[str] = Counter()
        ids: set[str] = set()
        dup_ids = 0
        text_hashes: set[str] = set()
        dup_text = 0
        rows = 0
        bad = 0
        first_keys: list[str] = []

        with path.open("r", encoding="utf-8") as handle:
            for line_number, line in enumerate(handle, start=1):
                if not line.strip():
                    continue
                rows += 1
                try:
                    obj = json.loads(line)
                except json.JSONDecodeError as exc:
                    bad += 1
                    self.add_issue("high", path, f"malformed JSONL: {exc.msg}", line_number)
                    continue

                if rows == 1 and isinstance(obj, dict):
                    first_keys = sorted(obj.keys())

                if isinstance(obj, dict):
                    schema = obj.get("schema_version")
                    if isinstance(schema, str):
                        schemas[schema] += 1

                    record_id = self.extract_record_id(obj)
                    if record_id:
                        if record_id in ids:
                            dup_ids += 1
                        elif len(ids) < self.max_jsonl_duplicate_tracking:
                            ids.add(record_id)
                    else:
                        signature = self.text_signature(obj)
                        if signature:
                            if signature in text_hashes:
                                dup_text += 1
                            elif len(text_hashes) < self.max_jsonl_duplicate_tracking:
                                text_hashes.add(signature)

        if bad:
            self.add_issue("high", path, f"{bad} malformed JSONL rows found")
        if dup_ids:
            self.add_issue("high", path, f"{dup_ids} duplicate record ids found")
        if dup_text and rows > 100 and dup_text / rows >= 0.05:
            self.add_issue("medium", path, f"{dup_text} duplicate no-id text signatures found")
        if rows == 0:
            self.add_issue("medium", path, "empty JSONL file")
        if not schemas and rows:
            self.add_issue("low", path, "JSONL has no schema_version values")

        asset = AssetSummary(
            path=self.rel(path),
            kind="jsonl",
            bytes=path.stat().st_size,
            rows=rows,
            schema_versions=sorted(schemas),
            details={"first_keys": first_keys, "bad_rows": bad, "duplicate_ids": dup_ids, "duplicate_text_signatures": dup_text},
        )
        if path.stat().st_size <= self.hash_limit:
            asset.sha256 = self.sha256(path)
        return asset

    def validate_csv(self, path: Path) -> AssetSummary:
        rows = 0
        exact_hashes: set[str] = set()
        exact_dups = 0
        headers: list[str] = []
        self.scan_text_encoding(path)
        with path.open("r", encoding="utf-8", newline="") as handle:
            reader = csv.reader(handle)
            try:
                headers = next(reader)
            except StopIteration:
                self.add_issue("medium", path, "empty CSV file")
                return AssetSummary(self.rel(path), "csv", path.stat().st_size, rows=0, columns=0)
            for row in reader:
                rows += 1
                digest = hashlib.sha1(repr(row).encode("utf-8")).hexdigest()
                if digest in exact_hashes:
                    exact_dups += 1
                elif len(exact_hashes) < self.max_jsonl_duplicate_tracking:
                    exact_hashes.add(digest)

        if exact_dups and rows >= 25 and exact_dups / rows >= 0.5:
            self.add_issue("low", path, f"{exact_dups} exact duplicate CSV rows")
        return AssetSummary(
            self.rel(path),
            "csv",
            path.stat().st_size,
            rows=rows,
            columns=len(headers),
            details={"headers": headers[:50], "exact_duplicate_rows": exact_dups},
        )

    def validate_parquet(self, path: Path) -> AssetSummary:
        if pq is None:
            self.add_issue("low", path, "pyarrow unavailable; parquet readability skipped")
            return AssetSummary(self.rel(path), "parquet", path.stat().st_size)
        meta = pq.ParquetFile(path).metadata
        return AssetSummary(
            self.rel(path),
            "parquet",
            path.stat().st_size,
            rows=meta.num_rows,
            columns=meta.num_columns,
            details={"row_groups": meta.num_row_groups},
        )

    def validate_npy(self, path: Path) -> AssetSummary:
        if np is None:
            self.add_issue("low", path, "numpy unavailable; npy readability skipped")
            return AssetSummary(self.rel(path), "npy", path.stat().st_size)
        arr = np.load(path, mmap_mode="r")
        details = {"shape": list(arr.shape), "dtype": str(arr.dtype)}
        if arr.size:
            sample = np.asarray(arr)
            if bool(np.isnan(sample).any()) if np.issubdtype(sample.dtype, np.floating) else False:
                self.add_issue("high", path, "NPY array contains NaN")
            if not bool(sample.any()):
                self.add_issue("medium", path, "NPY array is all zero")
        return AssetSummary(self.rel(path), "npy", path.stat().st_size, details=details)

    def validate_json(self, path: Path) -> AssetSummary:
        self.scan_text_encoding(path)
        try:
            with path.open("r", encoding="utf-8") as handle:
                payload = json.load(handle)
        except json.JSONDecodeError as exc:
            self.add_issue("high", path, f"malformed JSON: {exc.msg}", exc.lineno)
            return AssetSummary(self.rel(path), "json", path.stat().st_size)
        details: dict[str, Any] = {}
        if isinstance(payload, dict):
            details["keys"] = sorted(payload.keys())[:50]
        return AssetSummary(self.rel(path), "json", path.stat().st_size, details=details)

    def validate_text(self, path: Path) -> AssetSummary:
        self.scan_text_encoding(path)
        return AssetSummary(self.rel(path), path.suffix.lower().lstrip("."), path.stat().st_size)

    def scan_text_encoding(self, path: Path) -> None:
        if path.suffix.lower() not in TEXT_EXTENSIONS:
            return
        try:
            text = path.read_text(encoding="utf-8")
        except UnicodeDecodeError as exc:
            self.add_issue("medium", path, f"not valid UTF-8 text: {exc}")
            return
        for pattern in MOJIBAKE_PATTERNS:
            index = text.find(pattern)
            if index >= 0:
                line = text.count("\n", 0, index) + 1
                self.add_issue("medium", path, f"possible mojibake marker {pattern!r}", line)
                return

    def extract_record_id(self, obj: dict[str, Any]) -> str | None:
        candidates = [
            ("record_id",),
            ("id",),
            ("event", "id"),
            ("episode", "episode_id"),
            ("episode_id",),
            ("prediction_id",),
            ("feedback_id",),
            ("window_id",),
            ("session_id",),
        ]
        for path in candidates:
            value: Any = obj
            for key in path:
                if not isinstance(value, dict) or key not in value:
                    value = None
                    break
                value = value[key]
            if isinstance(value, (str, int)):
                return str(value)
        return None

    def text_signature(self, obj: dict[str, Any]) -> str | None:
        fields = []
        for key in ("text", "prompt", "completion", "language", "instruction", "subgoals", "message_text"):
            value = obj.get(key)
            if isinstance(value, str):
                fields.append(value)
        if not fields:
            serialized = json.dumps(obj, sort_keys=True, separators=(",", ":"))
            if len(serialized) < 256:
                return None
            fields.append(serialized)
        digest = hashlib.sha1("\n".join(fields).encode("utf-8")).hexdigest()
        return digest

    def cross_check_aestrea(self) -> None:
        versions_by_path = {
            asset.path: set(asset.schema_versions)
            for asset in self.assets
            if asset.kind == "jsonl" and "aestrea_arc_t" in asset.path and "archive/" not in asset.path
        }
        for asset_path, versions in versions_by_path.items():
            if versions and versions != {"3.0.0-aestrea-arc-t"}:
                self.issues.append(
                    Issue(
                        "high",
                        asset_path,
                        f"Aestrea active release file has non-v3 schema versions: {sorted(versions)}",
                    )
                )

    def cross_check_manifests(self) -> None:
        for path in self.root.rglob("manifest.json"):
            if not self.include_archive and "archive" in path.parts:
                continue
            try:
                payload = json.loads(path.read_text(encoding="utf-8"))
            except Exception:
                continue
            parent = path.parent.resolve()
            for key in ("output_dir", "file_path"):
                value = payload.get(key)
                if isinstance(value, str) and value:
                    value_path = Path(value)
                    if value_path.is_absolute():
                        try:
                            resolved = value_path.resolve()
                        except OSError:
                            continue
                        if not self.is_relative_to(resolved, parent):
                            self.add_issue("medium", path, f"{key} points outside pack directory: {value}")

    def is_relative_to(self, child: Path, parent: Path) -> bool:
        try:
            child.relative_to(parent)
            return True
        except ValueError:
            return False

    def catalog(self) -> dict[str, Any]:
        severity_counts = Counter(issue.severity for issue in self.issues)
        return {
            "generated_at_utc": datetime.now(timezone.utc).isoformat(),
            "root": str(self.root),
            "summary": {
                "files_scanned": len(self.assets),
                "bytes_scanned": sum(asset.bytes for asset in self.assets),
                "issue_counts": dict(sorted(severity_counts.items())),
            },
            "datasets": [dataset.as_dict() for dataset in sorted(self.datasets.values(), key=lambda d: (d.section, d.name, d.version))],
            "issues": [issue.as_dict() for issue in self.issues],
        }


def write_catalog_markdown(catalog: dict[str, Any], output: Path) -> None:
    lines = [
        "# SIMA Data Catalog",
        "",
        f"Generated: `{catalog['generated_at_utc']}`",
        f"Root: `{catalog['root']}`",
        "",
        "## Summary",
        "",
        f"- Files scanned: {catalog['summary']['files_scanned']}",
        f"- Bytes scanned: {catalog['summary']['bytes_scanned']}",
        f"- Issue counts: `{json.dumps(catalog['summary']['issue_counts'], sort_keys=True)}`",
        "",
        "## Datasets",
        "",
        "| Section | Dataset | Version | Files | Rows | Schemas | Status |",
        "| --- | --- | --- | ---: | ---: | --- | --- |",
    ]
    for dataset in catalog["datasets"]:
        rows = sum(dataset.get("row_counts", {}).values())
        schemas = ", ".join(dataset.get("schema_versions", {}).keys()) or "-"
        files = sum(dataset.get("file_counts", {}).values())
        lines.append(
            f"| {dataset['section']} | {dataset['name']} | {dataset['version']} | {files} | {rows} | {schemas} | {dataset['release_status']} |"
        )

    lines.extend(["", "## Open Issues", ""])
    if catalog["issues"]:
        for issue in catalog["issues"]:
            location = issue["path"]
            if "line" in issue:
                location = f"{location}:{issue['line']}"
            lines.append(f"- **{issue['severity']}** `{location}`: {issue['message']}")
    else:
        lines.append("- No issues found.")
    output.write_text("\n".join(lines) + "\n", encoding="utf-8")


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Validate and catalog SIMA dataset releases.")
    parser.add_argument("--root", default=str(Path(__file__).resolve().parents[1]), help="Path to services/sima_data")
    parser.add_argument("--include-archive", action="store_true", help="Scan archive/ too")
    parser.add_argument("--catalog-json", default="catalog/sima_data_catalog.json", help="Catalog JSON output path, relative to root unless absolute")
    parser.add_argument("--catalog-md", default="catalog/sima_data_catalog.md", help="Catalog Markdown output path, relative to root unless absolute")
    parser.add_argument("--hash-limit-mb", type=int, default=512, help="Only SHA256 files up to this size")
    parser.add_argument("--strict", action="store_true", help="Exit nonzero on medium issues as well as high issues")
    args = parser.parse_args(argv)

    root = Path(args.root).resolve()
    validator = ReleaseValidator(root, include_archive=args.include_archive, hash_limit_mb=args.hash_limit_mb)
    catalog = validator.run()

    json_path = Path(args.catalog_json)
    if not json_path.is_absolute():
        json_path = root / json_path
    md_path = Path(args.catalog_md)
    if not md_path.is_absolute():
        md_path = root / md_path
    json_path.parent.mkdir(parents=True, exist_ok=True)
    md_path.parent.mkdir(parents=True, exist_ok=True)

    json_path.write_text(json.dumps(catalog, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    write_catalog_markdown(catalog, md_path)

    counts = catalog["summary"]["issue_counts"]
    print(f"Scanned {catalog['summary']['files_scanned']} files")
    print(f"Issues: {json.dumps(counts, sort_keys=True)}")
    print(f"Wrote {json_path}")
    print(f"Wrote {md_path}")

    if counts.get("high", 0):
        return 1
    if args.strict and counts.get("medium", 0):
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
