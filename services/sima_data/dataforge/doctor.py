"""DataForge health checks."""

from __future__ import annotations

import tempfile
from pathlib import Path
from typing import Any

from services.sima_data.dataforge.generators import build_generator
from services.sima_data.dataforge.package_validator import validate_dataforge_package
from services.sima_data.dataforge.registry import GeneratorRegistry
from services.sima_data.tools.validate_generator_registry import validate_registry


JsonDict = dict[str, Any]


def run_dataforge_doctor(root: str | Path, smoke: bool = True, output_dir: str | Path | None = None) -> JsonDict:
    """Run registry, wrapper-import, and optional smoke-generation checks."""

    root_path = Path(root).resolve()
    registry_path = root_path / "registry" / "generator_registry.json"
    smoke_root = Path(output_dir).resolve() if output_dir else Path(tempfile.mkdtemp(prefix="dataforge_doctor_"))
    checks: list[JsonDict] = []

    registry_issues = [issue.as_dict() for issue in validate_registry(root_path, registry_path)]
    _add_check(
        checks,
        name="registry",
        status="failed" if any(issue["severity"] == "high" for issue in registry_issues) else "passed",
        details={"issues": registry_issues, "registry_path": str(registry_path)},
    )

    registry = GeneratorRegistry.load(registry_path)
    wrapped_entries = [entry for entry in registry.generators() if entry.get("wrapper")]
    imported: list[tuple[JsonDict, Any, JsonDict]] = []
    for entry in wrapped_entries:
        generator_id = str(entry["generator_id"])
        try:
            generator = build_generator(entry, root=root_path)
            config_schema = generator.config_schema()
            imported.append((entry, generator, config_schema))
            _add_check(
                checks,
                name="wrapper_import",
                status="passed",
                generator_id=generator_id,
                details={"wrapper": entry.get("wrapper")},
            )
        except Exception as exc:
            _add_check(
                checks,
                name="wrapper_import",
                status="failed",
                generator_id=generator_id,
                details={"wrapper": entry.get("wrapper"), "error": str(exc)},
            )

    for entry in registry.generators():
        status = entry.get("standardization_status", {})
        if status.get("needs_wrapper") is False and not entry.get("wrapper"):
            _add_check(
                checks,
                name="wrapper_import",
                status="failed",
                generator_id=str(entry.get("generator_id")),
                details={"error": "entry is marked wrapped but has no wrapper path"},
            )

    if smoke:
        smoke_root.mkdir(parents=True, exist_ok=True)
        for entry, generator, config_schema in imported:
            generator_id = str(entry["generator_id"])
            package_dir = smoke_root / generator_id.replace("-", "_")
            config = _smoke_config(config_schema, package_dir)
            try:
                result = generator.generate(config)
                domain_validation = generator.validate(result.package_path)
                package_validation = validate_dataforge_package(result.package_path)
                passed = domain_validation.valid and package_validation.valid
                _add_check(
                    checks,
                    name="smoke_generate",
                    status="passed" if passed else "failed",
                    generator_id=generator_id,
                    details={
                        "package_path": str(result.package_path),
                        "rows": result.row_count,
                        "domain_valid": domain_validation.valid,
                        "package_valid": package_validation.valid,
                        "package_grade": package_validation.metrics.get("quality", {}).get("grade"),
                        "domain_issues": domain_validation.issues,
                        "package_issues": package_validation.issues,
                    },
                )
            except Exception as exc:
                _add_check(
                    checks,
                    name="smoke_generate",
                    status="failed",
                    generator_id=generator_id,
                    details={"package_path": str(package_dir), "error": str(exc)},
                )

    failed = [check for check in checks if check["status"] == "failed"]
    return {
        "valid": not failed,
        "root": str(root_path),
        "smoke": smoke,
        "smoke_output_dir": str(smoke_root) if smoke else None,
        "summary": {
            "checks": len(checks),
            "failed": len(failed),
            "registry_issues": len(registry_issues),
            "wrapped_generators": len(wrapped_entries),
            "smoke_generators": len(imported) if smoke else 0,
        },
        "checks": checks,
    }


def _add_check(
    checks: list[JsonDict],
    name: str,
    status: str,
    details: JsonDict,
    generator_id: str | None = None,
) -> None:
    check: JsonDict = {"name": name, "status": status, "details": details}
    if generator_id:
        check["generator_id"] = generator_id
    checks.append(check)


def _smoke_config(config_schema: JsonDict, package_dir: Path) -> JsonDict:
    properties = config_schema.get("properties", {})
    config: JsonDict = {"output_dir": str(package_dir)}
    if "companies" in properties:
        config["companies"] = 1
    if "start_date" in properties:
        config["start_date"] = "2024-01-01"
    if "end_date" in properties:
        config["end_date"] = "2024-01-01"
    if "count" in properties:
        config["count"] = 1
    if "seed" in properties:
        config["seed"] = 101
    if "write_jsonl" in properties:
        config["write_jsonl"] = True
    if "write_parquet" in properties:
        config["write_parquet"] = False
    return config
