"""Command line interface for Solstice DataForge."""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Any

from services.sima_data.dataforge.doctor import run_dataforge_doctor
from services.sima_data.dataforge.generators import build_generator
from services.sima_data.dataforge.jobs import DataForgeJobStore, default_jobs_path
from services.sima_data.dataforge.package_validator import (
    catalog_dataforge_packages,
    score_dataforge_package,
    validate_dataforge_package,
)
from services.sima_data.dataforge.registry import GeneratorRegistry


JsonDict = dict[str, Any]


def _default_root() -> Path:
    return Path(__file__).resolve().parents[1]


def _registry(root: Path) -> GeneratorRegistry:
    return GeneratorRegistry.load(root / "registry" / "generator_registry.json")


def _print_json(payload: Any) -> None:
    print(json.dumps(payload, indent=2, sort_keys=True))


def _add_common_args(parser: argparse.ArgumentParser) -> None:
    parser.add_argument(
        "--root",
        type=Path,
        default=_default_root(),
        help="SIMA data root. Defaults to services/sima_data.",
    )
    parser.add_argument(
        "--jobs-path",
        type=Path,
        default=None,
        help="DataForge job JSONL path. Defaults to <root>/jobs/dataforge_jobs.jsonl.",
    )


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="python -m services.sima_data.dataforge",
        description="Solstice DataForge generator registry and generation CLI.",
    )
    _add_common_args(parser)

    subparsers = parser.add_subparsers(dest="command", required=True)

    list_parser = subparsers.add_parser("list", help="List registered generators.")
    list_parser.add_argument("--json", action="store_true", help="Print full registry entries as JSON.")
    list_parser.add_argument("--family", help="Filter by generator family.")
    list_parser.add_argument("--domain", help="Filter by domain tag.")

    describe_parser = subparsers.add_parser("describe", help="Describe a registered generator.")
    describe_parser.add_argument("generator_id", help="Generator ID or legacy alias.")
    describe_parser.add_argument("--json", action="store_true", help="Print full registry entry as JSON.")

    schema_parser = subparsers.add_parser("config-schema", help="Print a standardized generator config schema.")
    schema_parser.add_argument("generator_id", help="Generator ID or legacy alias.")

    design_parser = subparsers.add_parser("design", help="Create a DatasetSpec from a prompt using a standardized wrapper.")
    design_parser.add_argument("generator_id", help="Generator ID or legacy alias.")
    design_parser.add_argument("prompt", help="Plain-English data request.")

    generate_parser = subparsers.add_parser("generate", help="Generate a DataForge package.")
    generate_parser.add_argument("generator_id", help="Generator ID or legacy alias.")
    generate_parser.add_argument("--output-dir", help="Package directory to create.")
    generate_parser.add_argument("--count", type=int, help="Record or trace count for generators that support it.")
    generate_parser.add_argument("--companies", type=int, help="SaaS growth company count.")
    generate_parser.add_argument("--start-date", help="Inclusive start date in YYYY-MM-DD format.")
    generate_parser.add_argument("--end-date", help="Inclusive end date in YYYY-MM-DD format.")
    generate_parser.add_argument("--seed", type=int, help="Random seed.")
    generate_parser.add_argument("--no-parquet", action="store_true", help="Skip Parquet output when supported.")
    generate_parser.add_argument("--no-jsonl", action="store_true", help="Skip JSONL output when supported.")
    generate_parser.add_argument("--json", action="store_true", help="Print generation result as JSON.")

    validate_parser = subparsers.add_parser("validate", help="Validate a generated package with a standardized wrapper.")
    validate_parser.add_argument("generator_id", help="Generator ID or legacy alias.")
    validate_parser.add_argument("package_path", type=Path, help="Package path to validate.")
    validate_parser.add_argument("--json", action="store_true", help="Print validation report as JSON.")

    package_parser = subparsers.add_parser("package", help="Inspect generated DataForge packages.")
    package_subparsers = package_parser.add_subparsers(dest="package_command", required=True)
    package_validate_parser = package_subparsers.add_parser("validate", help="Validate the common package contract.")
    package_validate_parser.add_argument("package_path", type=Path, help="Package path to validate.")
    package_validate_parser.add_argument("--json", action="store_true", help="Print validation report as JSON.")
    package_score_parser = package_subparsers.add_parser("score", help="Print package quality score and grade.")
    package_score_parser.add_argument("package_path", type=Path, help="Package path to score.")
    package_score_parser.add_argument("--json", action="store_true", help="Print score as JSON.")
    package_catalog_parser = package_subparsers.add_parser("catalog", help="Score packages under a directory.")
    package_catalog_parser.add_argument("packages_root", type=Path, help="Directory containing generated packages.")
    package_catalog_parser.add_argument("--recursive", action="store_true", help="Find packages recursively.")
    package_catalog_parser.add_argument("--json", action="store_true", help="Print package catalog as JSON.")

    doctor_parser = subparsers.add_parser("doctor", help="Run DataForge registry, wrapper, and smoke-generation checks.")
    doctor_parser.add_argument("--json", action="store_true", help="Print doctor report as JSON.")
    doctor_parser.add_argument("--skip-smoke", action="store_true", help="Skip tiny smoke generation for wrapped generators.")
    doctor_parser.add_argument("--output-dir", type=Path, help="Directory for smoke packages. Defaults to a temp directory.")

    jobs_parser = subparsers.add_parser("jobs", help="Inspect DataForge generation jobs.")
    jobs_subparsers = jobs_parser.add_subparsers(dest="jobs_command", required=True)
    jobs_list_parser = jobs_subparsers.add_parser("list", help="List latest generation jobs.")
    jobs_list_parser.add_argument("--limit", type=int, default=20, help="Maximum number of jobs to show.")
    jobs_list_parser.add_argument("--json", action="store_true", help="Print jobs as JSON.")
    jobs_show_parser = jobs_subparsers.add_parser("show", help="Show one generation job and its events.")
    jobs_show_parser.add_argument("job_id", help="Job ID to inspect.")
    jobs_show_parser.add_argument("--json", action="store_true", help="Print job details as JSON.")

    return parser


def _generator_entries(registry: GeneratorRegistry, args: argparse.Namespace) -> list[JsonDict]:
    if getattr(args, "family", None):
        entries = registry.by_family(args.family)
    elif getattr(args, "domain", None):
        entries = registry.by_domain(args.domain)
    else:
        entries = registry.generators()
    return entries


def _handle_list(registry: GeneratorRegistry, args: argparse.Namespace) -> int:
    entries = _generator_entries(registry, args)
    if args.json:
        _print_json(entries)
        return 0

    for entry in entries:
        status = entry.get("standardization_status", {})
        wrapper_state = "wrapped" if status.get("needs_wrapper") is False else "needs-wrapper"
        print(
            f"{entry['generator_id']}\t{entry['family']}\t{entry['maturity']}\t"
            f"{wrapper_state}\t{entry['name']}"
        )
    return 0


def _handle_describe(registry: GeneratorRegistry, args: argparse.Namespace) -> int:
    entry = registry.get(args.generator_id)
    if args.json:
        _print_json(entry)
        return 0

    print(entry["name"])
    print(f"ID: {entry['generator_id']}")
    if entry.get("legacy_ids"):
        print(f"Legacy IDs: {', '.join(entry['legacy_ids'])}")
    print(f"Family: {entry['family']}")
    print(f"Maturity: {entry['maturity']}")
    print(f"Buyer product: {entry['buyer_product']}")
    print(f"Outputs: {', '.join(entry['supported_outputs'])}")
    print(f"Description: {entry['description']}")
    wrapper = entry.get("wrapper")
    print(f"Wrapper: {wrapper if wrapper else 'not standardized yet'}")
    return 0


def _build_config(args: argparse.Namespace) -> JsonDict:
    config: JsonDict = {}
    for name in ("output_dir", "count", "companies", "start_date", "end_date", "seed"):
        value = getattr(args, name, None)
        if value is not None:
            config[name] = str(value) if isinstance(value, Path) else value
    if getattr(args, "no_parquet", False):
        config["write_parquet"] = False
    if getattr(args, "no_jsonl", False):
        config["write_jsonl"] = False
    return config


def _handle_config_schema(registry: GeneratorRegistry, args: argparse.Namespace, root: Path) -> int:
    generator = build_generator(registry.get(args.generator_id), root=root)
    _print_json(generator.config_schema())
    return 0


def _handle_design(registry: GeneratorRegistry, args: argparse.Namespace, root: Path) -> int:
    generator = build_generator(registry.get(args.generator_id), root=root)
    _print_json(generator.design(args.prompt).as_dict())
    return 0


def _handle_generate(
    registry: GeneratorRegistry,
    args: argparse.Namespace,
    root: Path,
    job_store: DataForgeJobStore,
) -> int:
    entry = registry.get(args.generator_id)
    config = _build_config(args)
    started = job_store.start(str(entry["generator_id"]), config)
    job_id = str(started["job_id"])
    try:
        generator = build_generator(entry, root=root)
        result = generator.generate(config)
        validation = generator.validate(result.package_path)
        package_validation = validate_dataforge_package(result.package_path)
        job_store.complete(job_id, result.as_dict(), validation.as_dict(), package_validation.as_dict())
    except Exception as exc:
        job_store.fail(job_id, str(exc))
        raise

    if args.json:
        payload = result.as_dict()
        payload["job_id"] = job_id
        _print_json(payload)
        return 0

    print(f"Generated {result.generator_id}")
    print(f"Job: {job_id}")
    print(f"Package: {result.package_path}")
    print(f"Rows: {result.row_count}")
    if result.manifest_path:
        print(f"Manifest: {result.manifest_path}")
    print(f"Package valid: {package_validation.valid}")
    return 0


def _handle_validate(registry: GeneratorRegistry, args: argparse.Namespace, root: Path) -> int:
    generator = build_generator(registry.get(args.generator_id), root=root)
    report = generator.validate(args.package_path)
    if args.json:
        _print_json(report.as_dict())
    else:
        print(f"Valid: {report.valid}")
        print(f"Issues: {len(report.issues)}")
        for issue in report.issues:
            print(f"[{issue['severity']}] {issue.get('table', 'package')}: {issue['message']}")
    return 0 if report.valid else 1


def _handle_jobs(args: argparse.Namespace, job_store: DataForgeJobStore) -> int:
    if args.jobs_command == "list":
        jobs = job_store.latest_jobs(limit=args.limit)
        if args.json:
            _print_json(jobs)
            return 0
        for job in jobs:
            result = job.get("result", {})
            validation = job.get("validation", {})
            package_validation = job.get("package_validation", {})
            valid = validation.get("valid")
            package_valid = package_validation.get("valid")
            package_path = result.get("package_path", "")
            print(
                f"{job.get('job_id')}\t{job.get('status')}\t{job.get('generator_id')}\t"
                f"rows={result.get('row_count')}\tvalid={valid}\tpackage_valid={package_valid}\t{package_path}"
            )
        return 0

    if args.jobs_command == "show":
        payload = job_store.show(args.job_id)
        if args.json:
            _print_json(payload)
            return 0
        job = payload["job"]
        print(f"Job: {job.get('job_id')}")
        print(f"Status: {job.get('status')}")
        print(f"Generator: {job.get('generator_id')}")
        print(f"Created: {job.get('created_at')}")
        print(f"Updated: {job.get('updated_at')}")
        if job.get("result"):
            result = job["result"]
            print(f"Package: {result.get('package_path')}")
            print(f"Rows: {result.get('row_count')}")
        if job.get("validation"):
            validation = job["validation"]
            print(f"Validation: {validation.get('valid')}")
            print(f"Issues: {len(validation.get('issues', []))}")
        if job.get("package_validation"):
            package_validation = job["package_validation"]
            print(f"Package validation: {package_validation.get('valid')}")
            print(f"Package issues: {len(package_validation.get('issues', []))}")
        if job.get("error"):
            print(f"Error: {job['error']}")
        print(f"Events: {len(payload['events'])}")
        return 0

    raise ValueError(f"unknown jobs command: {args.jobs_command}")


def _handle_package(args: argparse.Namespace) -> int:
    if args.package_command == "validate":
        report = validate_dataforge_package(args.package_path)
        if args.json:
            _print_json(report.as_dict())
        else:
            print(f"Valid: {report.valid}")
            print(f"Issues: {len(report.issues)}")
            for issue in report.issues:
                print(f"[{issue['severity']}] {issue.get('table', 'package')}: {issue['message']}")
        return 0 if report.valid else 1

    if args.package_command == "score":
        score = score_dataforge_package(args.package_path)
        if args.json:
            _print_json(score)
        else:
            print(f"Grade: {score['grade']}")
            print(f"Score: {score['score']}")
            print(f"Valid: {score['valid']}")
            print(f"Generator: {score.get('generator_id')}")
            print(f"Package: {score.get('package_id')}")
            print(f"Issues: {score['issues']}")
        return 0 if score["valid"] else 1

    if args.package_command == "catalog":
        catalog = catalog_dataforge_packages(args.packages_root, recursive=args.recursive)
        if args.json:
            _print_json(catalog)
        else:
            for row in catalog:
                print(
                    f"{row['grade']}\t{row['score']}\tvalid={row['valid']}\t"
                    f"{row.get('generator_id')}\t{row['package_path']}"
                )
        return 0 if all(row["valid"] for row in catalog) else 1

    raise ValueError(f"unknown package command: {args.package_command}")


def _handle_doctor(args: argparse.Namespace, root: Path) -> int:
    report = run_dataforge_doctor(root=root, smoke=not args.skip_smoke, output_dir=args.output_dir)
    if args.json:
        _print_json(report)
        return 0 if report["valid"] else 1

    summary = report["summary"]
    print(f"DataForge doctor: {'passed' if report['valid'] else 'failed'}")
    print(f"Checks: {summary['checks']}")
    print(f"Failed: {summary['failed']}")
    print(f"Wrapped generators: {summary['wrapped_generators']}")
    if report.get("smoke_output_dir"):
        print(f"Smoke output: {report['smoke_output_dir']}")
    for check in report["checks"]:
        if check["status"] != "failed":
            continue
        generator = f" {check['generator_id']}" if check.get("generator_id") else ""
        print(f"[failed] {check['name']}{generator}: {check['details']}")
    return 0 if report["valid"] else 1


def main(argv: list[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    root = args.root.resolve()
    registry = _registry(root)
    job_store = DataForgeJobStore(args.jobs_path or default_jobs_path(root))

    try:
        if args.command == "list":
            return _handle_list(registry, args)
        if args.command == "describe":
            return _handle_describe(registry, args)
        if args.command == "config-schema":
            return _handle_config_schema(registry, args, root)
        if args.command == "design":
            return _handle_design(registry, args, root)
        if args.command == "generate":
            return _handle_generate(registry, args, root, job_store)
        if args.command == "validate":
            return _handle_validate(registry, args, root)
        if args.command == "package":
            return _handle_package(args)
        if args.command == "doctor":
            return _handle_doctor(args, root)
        if args.command == "jobs":
            return _handle_jobs(args, job_store)
    except (KeyError, ValueError) as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 2

    parser.error(f"unknown command: {args.command}")
    return 2


if __name__ == "__main__":
    sys.exit(main())
