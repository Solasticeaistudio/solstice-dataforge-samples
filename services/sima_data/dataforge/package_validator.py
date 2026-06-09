"""Generic validation for generated DataForge packages."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from services.sima_data.dataforge.contracts import ValidationReport


JsonDict = dict[str, Any]

DATA_REFERENCE_KEYS = {
    "tables",
    "table",
    "traces",
    "trace",
    "events",
    "event",
    "episodes",
    "episode",
    "data",
    "datasets",
    "outputs",
    "files",
    "csv",
    "jsonl",
    "parquet",
    "parquet_partitions",
    "json",
    "quality_artifacts",
    "audit_report",
    "flight_recorder",
    "source_manifest",
    "dataset_card",
    "schema",
    "primary_use_cases",
    "audit_summary",
}
PATH_SUFFIXES = (".csv", ".jsonl", ".json", ".parquet", ".md")
DEFAULT_SCHEMA_PATH = Path(__file__).resolve().parent / "schemas" / "package_manifest.schema.json"


def validate_dataforge_package(package_path: str | Path, schema_path: str | Path | None = None) -> ValidationReport:
    """Validate the common package contract independent of generator domain."""

    package = Path(package_path).resolve()
    schema = _load_manifest_schema(schema_path)
    required_fields = set(schema.get("required", []))
    required_docs = list(schema.get("x-required-package-docs", []))
    issues: list[JsonDict] = []
    metrics: JsonDict = {
        "package_path": str(package),
        "schema_path": str(Path(schema_path).resolve() if schema_path else DEFAULT_SCHEMA_PATH),
        "docs": {"present": [], "missing": []},
        "manifest": {"present": False, "required_fields": sorted(required_fields)},
        "data_references": {"declared": 0, "resolved": 0, "missing": 0},
    }

    if not package.exists():
        return ValidationReport(
            valid=False,
            issues=[{"severity": "high", "table": "package", "message": f"package path does not exist: {package}"}],
            metrics=metrics,
        )
    if not package.is_dir():
        return ValidationReport(
            valid=False,
            issues=[{"severity": "high", "table": "package", "message": f"package path is not a directory: {package}"}],
            metrics=metrics,
        )

    manifest_path = package / "manifest.json"
    manifest: JsonDict | None = None
    if not manifest_path.exists():
        issues.append({"severity": "high", "table": "manifest", "message": "missing manifest.json"})
    else:
        metrics["manifest"]["present"] = True
        try:
            manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
        except json.JSONDecodeError as exc:
            issues.append({"severity": "high", "table": "manifest", "message": f"invalid manifest JSON: {exc}"})

    if manifest is not None:
        _validate_manifest(package, manifest, schema, issues, metrics)

    _validate_docs(package, required_docs, issues, metrics)
    metrics["quality"] = _score_package(issues, metrics)

    return ValidationReport(
        valid=not any(issue["severity"] == "high" for issue in issues),
        issues=issues,
        metrics=metrics,
    )


def score_dataforge_package(package_path: str | Path, schema_path: str | Path | None = None) -> JsonDict:
    report = validate_dataforge_package(package_path, schema_path=schema_path)
    quality = report.metrics.get("quality", {})
    manifest = report.metrics.get("manifest", {})
    return {
        "package_path": str(Path(package_path).resolve()),
        "valid": report.valid,
        "grade": quality.get("grade", "Fail"),
        "score": quality.get("score", 0),
        "generator_id": manifest.get("generator_id"),
        "package_id": manifest.get("package_id"),
        "issues": len(report.issues),
        "high_issues": quality.get("high_issues", 0),
        "medium_issues": quality.get("medium_issues", 0),
    }


def catalog_dataforge_packages(packages_root: str | Path, recursive: bool = False) -> list[JsonDict]:
    root = Path(packages_root).resolve()
    candidates: list[Path] = []
    if (root / "manifest.json").exists():
        candidates.append(root)
    if root.exists() and root.is_dir():
        pattern = "**/manifest.json" if recursive else "*/manifest.json"
        candidates.extend(path.parent for path in root.glob(pattern))

    seen: set[Path] = set()
    scores = []
    for package in candidates:
        resolved = package.resolve()
        if resolved in seen:
            continue
        seen.add(resolved)
        scores.append(score_dataforge_package(resolved))
    return sorted(scores, key=lambda item: str(item["package_path"]))


def _load_manifest_schema(schema_path: str | Path | None) -> JsonDict:
    path = Path(schema_path).resolve() if schema_path else DEFAULT_SCHEMA_PATH
    with path.open("r", encoding="utf-8") as handle:
        return json.load(handle)


def _validate_manifest(package: Path, manifest: JsonDict, schema: JsonDict, issues: list[JsonDict], metrics: JsonDict) -> None:
    missing_fields = sorted(set(schema.get("required", [])) - manifest.keys())
    metrics["manifest"]["missing_fields"] = missing_fields
    metrics["manifest"]["package_id"] = manifest.get("package_id")
    metrics["manifest"]["generator_id"] = manifest.get("generator_id")

    _validate_schema_subset("$", manifest, schema, issues)

    references = sorted(set(_iter_data_references(manifest)))
    metrics["data_references"]["declared"] = len(references)
    for reference in references:
        matches = _resolve_reference(package, reference)
        if matches:
            metrics["data_references"]["resolved"] += len(matches)
        else:
            metrics["data_references"]["missing"] += 1
            issues.append(
                {
                    "severity": "high",
                    "table": "manifest",
                    "message": f"referenced data path does not exist: {reference}",
                }
            )


def _validate_schema_subset(path: str, value: Any, schema: JsonDict, issues: list[JsonDict]) -> None:
    expected_type = schema.get("type")
    if expected_type and not _matches_json_type(value, str(expected_type)):
        issues.append({"severity": "high", "table": "manifest", "message": f"{path} must be {expected_type}"})
        return

    if "const" in schema and value != schema["const"]:
        issues.append({"severity": "high", "table": "manifest", "message": f"{path} must equal {schema['const']}"})

    min_length = schema.get("minLength")
    if isinstance(min_length, int) and isinstance(value, str) and len(value) < min_length:
        issues.append({"severity": "high", "table": "manifest", "message": f"{path} must not be empty"})

    if isinstance(value, dict):
        for field_name in sorted(set(schema.get("required", [])) - value.keys()):
            issues.append({"severity": "high", "table": "manifest", "message": f"missing required field: {field_name}"})

        properties = schema.get("properties", {})
        if isinstance(properties, dict):
            for key, child_schema in properties.items():
                if key in value and isinstance(child_schema, dict):
                    _validate_schema_subset(f"{path}.{key}", value[key], child_schema, issues)

    if isinstance(value, list):
        item_schema = schema.get("items")
        if isinstance(item_schema, dict):
            for index, item in enumerate(value):
                _validate_schema_subset(f"{path}[{index}]", item, item_schema, issues)


def _matches_json_type(value: Any, expected_type: str) -> bool:
    if expected_type == "object":
        return isinstance(value, dict)
    if expected_type == "array":
        return isinstance(value, list)
    if expected_type == "string":
        return isinstance(value, str)
    if expected_type == "boolean":
        return isinstance(value, bool)
    if expected_type == "integer":
        return isinstance(value, int) and not isinstance(value, bool)
    if expected_type == "number":
        return isinstance(value, (int, float)) and not isinstance(value, bool)
    if expected_type == "null":
        return value is None
    return True


def _validate_docs(package: Path, required_docs: list[str], issues: list[JsonDict], metrics: JsonDict) -> None:
    for doc_name in required_docs:
        if (package / doc_name).exists():
            metrics["docs"]["present"].append(doc_name)
        else:
            metrics["docs"]["missing"].append(doc_name)
            issues.append({"severity": "high", "table": "package", "message": f"missing required document: {doc_name}"})


def _iter_data_references(value: Any, key_context: str | None = None) -> list[str]:
    references: list[str] = []
    if isinstance(value, dict):
        for key, child in value.items():
            normalized = str(key).lower()
            if normalized in {"config", "generation_summary", "coverage", "dna_stats"}:
                continue
            references.extend(_iter_data_references(child, normalized))
    elif isinstance(value, list):
        for child in value:
            references.extend(_iter_data_references(child, key_context))
    elif isinstance(value, str) and _looks_like_data_reference(value, key_context):
        references.append(value)
    return references


def _looks_like_data_reference(value: str, key_context: str | None) -> bool:
    normalized = value.replace("\\", "/")
    if not normalized or normalized.startswith("http://") or normalized.startswith("https://"):
        return False
    if key_context not in DATA_REFERENCE_KEYS:
        return False
    return (
        "/" in normalized
        or "*" in normalized
        or "<" in normalized
        or normalized.endswith(PATH_SUFFIXES)
    )


def _resolve_reference(package: Path, reference: str) -> list[Path]:
    normalized = reference.replace("\\", "/")
    glob_pattern = _placeholder_to_glob(normalized)
    if any(char in glob_pattern for char in "*?[]"):
        return sorted(package.glob(glob_pattern))

    path = package / normalized
    return [path] if path.exists() else []


def _placeholder_to_glob(value: str) -> str:
    output = []
    in_placeholder = False
    for char in value:
        if char == "<":
            in_placeholder = True
            output.append("*")
        elif char == ">":
            in_placeholder = False
        elif not in_placeholder:
            output.append(char)
    return "".join(output)


def _score_package(issues: list[JsonDict], metrics: JsonDict) -> JsonDict:
    score = 100
    high_count = sum(1 for issue in issues if issue.get("severity") == "high")
    medium_count = sum(1 for issue in issues if issue.get("severity") == "medium")
    missing_docs = len(metrics.get("docs", {}).get("missing", []))
    missing_refs = int(metrics.get("data_references", {}).get("missing", 0))

    score -= high_count * 25
    score -= medium_count * 8
    score -= missing_docs * 10
    score -= missing_refs * 15
    score = max(0, score)

    if high_count:
        grade = "Fail"
    elif score >= 90:
        grade = "A"
    elif score >= 80:
        grade = "B"
    elif score >= 70:
        grade = "C"
    else:
        grade = "Fail"

    return {
        "score": score,
        "grade": grade,
        "high_issues": high_count,
        "medium_issues": medium_count,
        "missing_docs": missing_docs,
        "missing_data_references": missing_refs,
    }
