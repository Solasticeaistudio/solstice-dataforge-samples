#!/usr/bin/env python
"""Validate the Solstice DataForge generator registry."""

from __future__ import annotations

import argparse
import json
import sys
from collections import Counter
from pathlib import Path
from typing import Any


REQUIRED_TOP_LEVEL = {"schema_version", "name", "generators"}
REQUIRED_GENERATOR_FIELDS = {
    "generator_id",
    "name",
    "family",
    "buyer_product",
    "maturity",
    "domains",
    "description",
    "source",
    "supported_outputs",
    "capabilities",
    "default_config",
    "sample_prompts",
    "standardization_status",
}
REQUIRED_SOURCE_FIELDS = {"path", "entrypoint", "cli_args", "output_mode"}
REQUIRED_STATUS_FIELDS = {"registry_complete", "standard_cli", "standard_package", "needs_wrapper"}
ALLOWED_MATURITY = {"public_sample", "candidate", "production_candidate", "prototype", "legacy"}
ALLOWED_OUTPUT_MODES = {"file", "directory", "package"}


class RegistryIssue:
    def __init__(self, severity: str, path: str, message: str) -> None:
        self.severity = severity
        self.path = path
        self.message = message

    def as_dict(self) -> dict[str, str]:
        return {"severity": self.severity, "path": self.path, "message": self.message}


def load_json(path: Path) -> dict[str, Any]:
    with path.open("r", encoding="utf-8") as handle:
        return json.load(handle)


def validate_registry(root: Path, registry_path: Path) -> list[RegistryIssue]:
    issues: list[RegistryIssue] = []
    payload = load_json(registry_path)

    missing = REQUIRED_TOP_LEVEL - payload.keys()
    for field in sorted(missing):
        issues.append(RegistryIssue("high", "$", f"missing top-level field: {field}"))

    generators = payload.get("generators")
    if not isinstance(generators, list):
        return issues + [RegistryIssue("high", "$.generators", "generators must be a list")]

    ids = [generator.get("generator_id") for generator in generators if isinstance(generator, dict)]
    for generator_id, count in Counter(ids).items():
        if count > 1:
            issues.append(RegistryIssue("high", "$.generators", f"duplicate generator_id: {generator_id}"))

    for index, generator in enumerate(generators):
        path = f"$.generators[{index}]"
        if not isinstance(generator, dict):
            issues.append(RegistryIssue("high", path, "generator must be an object"))
            continue

        missing_fields = REQUIRED_GENERATOR_FIELDS - generator.keys()
        for field in sorted(missing_fields):
            issues.append(RegistryIssue("high", path, f"missing field: {field}"))

        generator_id = str(generator.get("generator_id", ""))
        if generator_id and not generator_id.replace("-", "").replace("_", "").isalnum():
            issues.append(RegistryIssue("medium", path, "generator_id should be slug-like"))

        maturity = generator.get("maturity")
        if maturity not in ALLOWED_MATURITY:
            issues.append(RegistryIssue("high", f"{path}.maturity", f"invalid maturity: {maturity}"))

        domains = generator.get("domains")
        if not isinstance(domains, list) or not domains:
            issues.append(RegistryIssue("high", f"{path}.domains", "domains must be a non-empty list"))

        outputs = generator.get("supported_outputs")
        if not isinstance(outputs, list) or not outputs:
            issues.append(RegistryIssue("high", f"{path}.supported_outputs", "supported_outputs must be a non-empty list"))

        prompts = generator.get("sample_prompts")
        if not isinstance(prompts, list) or len(prompts) < 3:
            issues.append(RegistryIssue("medium", f"{path}.sample_prompts", "expected at least three sample prompts"))

        source = generator.get("source", {})
        if not isinstance(source, dict):
            issues.append(RegistryIssue("high", f"{path}.source", "source must be an object"))
            continue

        for field in sorted(REQUIRED_SOURCE_FIELDS - source.keys()):
            issues.append(RegistryIssue("high", f"{path}.source", f"missing field: {field}"))

        source_path = source.get("path")
        if isinstance(source_path, str):
            full_source_path = root / source_path
            if not full_source_path.exists():
                issues.append(RegistryIssue("high", f"{path}.source.path", f"source file does not exist: {source_path}"))
            elif full_source_path.suffix != ".py":
                issues.append(RegistryIssue("medium", f"{path}.source.path", "source file should be a Python generator"))
        else:
            issues.append(RegistryIssue("high", f"{path}.source.path", "source path must be a string"))

        output_mode = source.get("output_mode")
        if output_mode not in ALLOWED_OUTPUT_MODES:
            issues.append(RegistryIssue("high", f"{path}.source.output_mode", f"invalid output_mode: {output_mode}"))

        cli_args = source.get("cli_args")
        if not isinstance(cli_args, list):
            issues.append(RegistryIssue("high", f"{path}.source.cli_args", "cli_args must be a list"))

        status = generator.get("standardization_status", {})
        if not isinstance(status, dict):
            issues.append(RegistryIssue("high", f"{path}.standardization_status", "standardization_status must be an object"))
        else:
            for field in sorted(REQUIRED_STATUS_FIELDS - status.keys()):
                issues.append(RegistryIssue("high", f"{path}.standardization_status", f"missing field: {field}"))
            for field, value in status.items():
                if not isinstance(value, bool):
                    issues.append(RegistryIssue("medium", f"{path}.standardization_status.{field}", "status value should be boolean"))

        for dataset_path in generator.get("active_dataset_paths", []):
            if not isinstance(dataset_path, str):
                issues.append(RegistryIssue("medium", f"{path}.active_dataset_paths", "dataset path should be a string"))
                continue
            if not (root / dataset_path).exists():
                issues.append(RegistryIssue("medium", f"{path}.active_dataset_paths", f"dataset path does not exist: {dataset_path}"))

    return issues


def summarize(payload: dict[str, Any], issues: list[RegistryIssue]) -> dict[str, Any]:
    generators = payload.get("generators", [])
    families = Counter(generator.get("family") for generator in generators if isinstance(generator, dict))
    maturity = Counter(generator.get("maturity") for generator in generators if isinstance(generator, dict))
    return {
        "generator_count": len(generators) if isinstance(generators, list) else 0,
        "families": dict(sorted(families.items())),
        "maturity": dict(sorted(maturity.items())),
        "issue_counts": dict(sorted(Counter(issue.severity for issue in issues).items())),
    }


def main() -> int:
    parser = argparse.ArgumentParser(description="Validate the Solstice DataForge generator registry.")
    parser.add_argument("--root", type=Path, default=Path("services/sima_data"), help="SIMA data root.")
    parser.add_argument(
        "--registry",
        type=Path,
        default=None,
        help="Registry JSON path. Defaults to <root>/registry/generator_registry.json.",
    )
    parser.add_argument("--json", action="store_true", help="Write machine-readable validation output.")
    parser.add_argument("--strict", action="store_true", help="Exit non-zero on medium issues as well as high issues.")
    args = parser.parse_args()

    root = args.root.resolve()
    registry_path = args.registry.resolve() if args.registry else root / "registry" / "generator_registry.json"
    issues = validate_registry(root, registry_path)
    payload = load_json(registry_path)
    summary = summarize(payload, issues)

    if args.json:
        print(json.dumps({"summary": summary, "issues": [issue.as_dict() for issue in issues]}, indent=2))
    else:
        print("Generator registry validation")
        print(f"Root: {root}")
        print(f"Registry: {registry_path}")
        print(f"Generators: {summary['generator_count']}")
        print(f"Families: {summary['families']}")
        print(f"Maturity: {summary['maturity']}")
        print(f"Issues: {summary['issue_counts']}")
        for issue in issues:
            print(f"[{issue.severity}] {issue.path}: {issue.message}")

    has_high = any(issue.severity == "high" for issue in issues)
    has_medium = any(issue.severity == "medium" for issue in issues)
    if has_high or (args.strict and has_medium):
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
