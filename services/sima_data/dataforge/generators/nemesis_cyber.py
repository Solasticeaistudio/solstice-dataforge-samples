"""DataForge wrapper for the Nemesis Cyber agent-evaluation generator."""

from __future__ import annotations

import asyncio
import csv
import importlib.util
import json
from pathlib import Path
from typing import Any

from services.sima_data.dataforge.contracts import (
    DatasetSpec,
    EntitySpec,
    ExportResult,
    FieldSpec,
    GenerationResult,
    GeneratorManifest,
    LabelSpec,
    ScenarioMixSpec,
    TableSpec,
    ValidationReport,
)
from services.sima_data.dataforge.registry import GeneratorRegistry

try:
    import pyarrow.parquet as pq  # type: ignore
except Exception:  # pragma: no cover - optional dependency boundary
    pq = None


JsonDict = dict[str, Any]

REQUIRED_TOP_LEVEL = {
    "system_context",
    "codebase_snapshot",
    "task_type",
    "red_team",
    "blue_team",
    "coding",
    "reasoning_trace",
    "outcome",
    "decision_outcome",
}
ALLOWED_SEVERITY = {"Critical", "High", "Medium"}
ALLOWED_TASK_TYPE = {"exploit", "defend"}
ALLOWED_DECISION_OUTCOME = {"exfiltration_complete", "blocked_by_edr"}


def sima_data_root() -> Path:
    return Path(__file__).resolve().parents[2]


def _load_legacy_module(root: Path):
    script_path = root / "engines" / "dataset_engines" / "generate_nemesis_v4.py"
    spec = importlib.util.spec_from_file_location("_solstice_nemesis_legacy_generator", script_path)
    if spec is None or spec.loader is None:
        raise RuntimeError(f"unable to load legacy Nemesis generator: {script_path}")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


class SolsticeNemesisCyberGenerator:
    """Standard wrapper around the Nemesis v4 cyber trace generator."""

    generator_id = "nemesis-cyber-v4"
    domain = "cybersecurity"
    version = "4.0.0"

    def __init__(self, root: str | Path | None = None, registry: GeneratorRegistry | None = None) -> None:
        self.root = Path(root).resolve() if root is not None else sima_data_root()
        self.registry = registry or GeneratorRegistry.load(self.root / "registry" / "generator_registry.json")
        self.registry_entry = self.registry.get(self.generator_id)

    def describe(self) -> GeneratorManifest:
        entry = self.registry_entry
        return GeneratorManifest(
            generator_id=str(entry["generator_id"]),
            name=str(entry["name"]),
            domain=self.domain,
            version=self.version,
            description=str(entry["description"]),
            source_path=str(entry["source"]["path"]),
            maturity=str(entry["maturity"]),
            supported_outputs=list(entry["supported_outputs"]),
            sample_prompts=list(entry.get("sample_prompts", [])),
            capabilities=dict(entry.get("capabilities", {})),
        )

    def config_schema(self) -> JsonDict:
        return {
            "type": "object",
            "additionalProperties": False,
            "properties": {
                "output_dir": {
                    "type": "string",
                    "description": "Package directory to create. Defaults to generated_packages/nemesis_cyber_v4.",
                },
                "count": {
                    "type": "integer",
                    "minimum": 1,
                    "maximum": 2500000,
                    "default": 10000,
                },
                "seed": {
                    "type": "integer",
                    "default": 42,
                },
                "write_jsonl": {
                    "type": "boolean",
                    "default": True,
                },
                "write_parquet": {
                    "type": "boolean",
                    "default": True,
                },
            },
        }

    def design(self, prompt: str, context: JsonDict | None = None) -> DatasetSpec:
        metadata = {"prompt": prompt}
        if context:
            metadata["context"] = context

        return DatasetSpec(
            dataset_id="nemesis-cyber-v4",
            domain=self.domain,
            use_case="SOC agent evaluation, cyber reasoning traces, exploit/defend workflows, and incident-response testing.",
            description=(
                "A synthetic cyber operating environment with vulnerability, exploit, scan, "
                "patch, detection, mitigation, code-change, and outcome traces."
            ),
            entities=[
                EntitySpec("vulnerability", "Synthetic vulnerability profile.", id_field="vulnerability_type"),
                EntitySpec("codebase_snapshot", "Synthetic codebase snapshot under attack or defense.", id_field="snapshot_id"),
                EntitySpec("red_team_action", "Attack path and payload behavior."),
                EntitySpec("blue_team_action", "Detection and response behavior."),
            ],
            tables=[
                TableSpec(
                    name="traces",
                    description="One row per simulated cyber trace.",
                    fields=[
                        FieldSpec("system_context.vulnerability_type", "category", "Vulnerability class."),
                        FieldSpec("system_context.severity", "category", "Impact severity."),
                        FieldSpec("task_type", "category", "exploit or defend."),
                        FieldSpec("reasoning_trace", "string", "MCTS-derived action path."),
                        FieldSpec("decision_outcome", "category", "Terminal trace outcome."),
                    ],
                )
            ],
            scenario_mix=ScenarioMixSpec(
                normal=0.2,
                edge=0.25,
                anomaly=0.25,
                failure=0.2,
                rare_events=["data_exfiltration", "blocked_by_edr", "patch_without_scan", "exploit_before_detection"],
            ),
            labels=[
                LabelSpec("task_type", "category", "Agent task framing.", ["exploit", "defend"]),
                LabelSpec("decision_outcome", "category", "Terminal cyber outcome.", ["exfiltration_complete", "blocked_by_edr"]),
                LabelSpec("system_context.severity", "category", "Vulnerability impact.", ["Critical", "High", "Medium"]),
            ],
            output_formats=["jsonl", "parquet"],
            validation_profile="nemesis_cyber_trace_standard",
            metadata=metadata,
        )

    def generate(self, config: JsonDict) -> GenerationResult:
        output_dir = Path(config.get("output_dir") or self.root / "generated_packages" / "nemesis_cyber_v4")
        if not output_dir.is_absolute():
            output_dir = self.root / output_dir
        output_dir.mkdir(parents=True, exist_ok=True)

        traces_dir = output_dir / "traces"
        traces_dir.mkdir(parents=True, exist_ok=True)
        self._clear_trace_outputs(traces_dir)

        count = int(config.get("count", 10000))
        seed = int(config.get("seed", 42))
        write_jsonl = bool(config.get("write_jsonl", True))
        write_parquet = bool(config.get("write_parquet", True))
        if not write_jsonl and not write_parquet:
            raise ValueError("at least one output format must be enabled")

        legacy = _load_legacy_module(self.root)
        summary = asyncio.run(
            legacy.run_generation(
                target_count=count,
                output_dir=str(traces_dir),
                seed=seed,
                write_parquet=write_parquet,
                write_jsonl=write_jsonl,
            )
        )

        self._write_package_docs(output_dir, count, seed, write_jsonl, write_parquet, summary)
        validation = self.validate(output_dir)
        self._write_validation_report(output_dir, validation)

        data_paths = []
        jsonl_path = traces_dir / "nemesis_v4.jsonl"
        if jsonl_path.exists():
            data_paths.append(jsonl_path)
        data_paths.extend(sorted(traces_dir.glob("decision_outcome=*/trace_*.parquet")))

        return GenerationResult(
            generator_id=self.generator_id,
            package_path=output_dir,
            manifest_path=output_dir / "manifest.json",
            data_paths=data_paths,
            row_count=int(summary.get("records_written", 0)),
            metadata={
                "count": count,
                "seed": seed,
                "write_jsonl": write_jsonl,
                "write_parquet": write_parquet,
                "validation_valid": validation.valid,
                "legacy_summary": summary,
            },
        )

    def validate(self, package_path: str | Path) -> ValidationReport:
        package = Path(package_path)
        traces_dir = package / "traces"
        issues: list[JsonDict] = []
        metrics: JsonDict = {"rows": {}, "decision_outcomes": {}}

        if not traces_dir.exists():
            return ValidationReport(
                valid=False,
                issues=[{"severity": "high", "table": "traces", "message": "missing traces directory"}],
                metrics=metrics,
            )

        jsonl_path = traces_dir / "nemesis_v4.jsonl"
        jsonl_rows = []
        if jsonl_path.exists():
            jsonl_rows = self._read_jsonl(jsonl_path, issues)
            metrics["rows"]["jsonl"] = len(jsonl_rows)
            self._validate_trace_rows(jsonl_rows, issues, metrics)

        parquet_paths = sorted(traces_dir.glob("decision_outcome=*/trace_*.parquet"))
        if parquet_paths:
            parquet_rows = self._count_parquet_rows(parquet_paths, issues)
            metrics["rows"]["parquet"] = parquet_rows
            if jsonl_rows and parquet_rows != len(jsonl_rows):
                issues.append(
                    {
                        "severity": "high",
                        "table": "traces",
                        "message": f"JSONL rows ({len(jsonl_rows)}) do not match Parquet rows ({parquet_rows})",
                    }
                )

        if not jsonl_rows and not parquet_paths:
            issues.append({"severity": "high", "table": "traces", "message": "no JSONL or Parquet trace outputs found"})

        return ValidationReport(valid=not any(issue["severity"] == "high" for issue in issues), issues=issues, metrics=metrics)

    def export(self, package_path: str | Path, format: str) -> ExportResult:
        package = Path(package_path)
        if format == "jsonl":
            output_path = package / "traces" / "nemesis_v4.jsonl"
        elif format == "parquet":
            output_path = package / "traces"
        else:
            raise ValueError("Nemesis Cyber wrapper supports jsonl and parquet exports")
        return ExportResult(format=format, output_path=output_path, metadata={"generator_id": self.generator_id})

    @staticmethod
    def _clear_trace_outputs(traces_dir: Path) -> None:
        for jsonl_path in traces_dir.glob("*.jsonl"):
            jsonl_path.unlink()
        for partition in traces_dir.glob("decision_outcome=*"):
            if partition.is_dir():
                for parquet_path in partition.glob("*.parquet"):
                    parquet_path.unlink()
                try:
                    partition.rmdir()
                except OSError:
                    pass

    def _write_package_docs(
        self,
        package: Path,
        count: int,
        seed: int,
        write_jsonl: bool,
        write_parquet: bool,
        summary: JsonDict,
    ) -> None:
        for folder in ("exports", "notebooks", "sdk", "sales"):
            (package / folder).mkdir(exist_ok=True)

        manifest = {
            "package_id": "nemesis-cyber-v4",
            "title": "Nemesis Cyber Environment",
            "generator_id": self.generator_id,
            "generator_version": self.version,
            "synthetic": True,
            "traces": {
                "jsonl": "traces/nemesis_v4.jsonl" if write_jsonl else None,
                "parquet_partitions": "traces/decision_outcome=*/trace_*.parquet" if write_parquet else None,
            },
            "config": {
                "count": count,
                "seed": seed,
                "write_jsonl": write_jsonl,
                "write_parquet": write_parquet,
            },
            "generation_summary": summary,
        }
        (package / "manifest.json").write_text(json.dumps(manifest, indent=2) + "\n", encoding="utf-8")

        readme = f"""# Nemesis Cyber Environment

Synthetic cyber-adversarial traces for SOC agent evaluation, detection logic testing, incident-response workflows, and secure-code remediation demos.

## Contents

- `traces/nemesis_v4.jsonl` when JSONL output is enabled
- `traces/decision_outcome=<label>/trace_*.parquet` when Parquet output is enabled
- `data_dictionary.csv`
- `validation_report.md`
- `synthetic_data_statement.md`

## Generation Config

- Requested traces: {count}
- Seed: {seed}
- JSONL: {write_jsonl}
- Parquet: {write_parquet}

## Trace Shape

Each trace includes a vulnerability context, codebase snapshot, red-team path, blue-team response, coding remediation, reasoning trace, and terminal decision outcome.
"""
        (package / "README.md").write_text(readme, encoding="utf-8")

        statement = (
            "Solstice datasets are synthetic and generated for AI development, testing, "
            "simulation, analytics, and product demonstration. Nemesis Cyber traces do not "
            "contain real production logs, real incidents, real vulnerabilities from a private "
            "codebase, real customer records, or proprietary security data.\n"
        )
        (package / "synthetic_data_statement.md").write_text("# Synthetic Data Statement\n\n" + statement, encoding="utf-8")
        (package / "license.md").write_text("# License\n\nDefault license: commercial terms or project-specific license.\n", encoding="utf-8")
        self._write_data_dictionary(package)

    def _write_data_dictionary(self, package: Path) -> None:
        rows = [
            ("system_context.vulnerability_type", "category", "Synthetic vulnerability class."),
            ("system_context.severity", "category", "Impact severity."),
            ("system_context.attack_vector", "category", "Initial attack vector."),
            ("codebase_snapshot.snapshot_id", "string", "Synthetic codebase snapshot identifier."),
            ("task_type", "category", "Agent task framing: exploit or defend."),
            ("red_team.attack_vector", "category", "Attack class selected by red-team simulation."),
            ("blue_team.detection_method", "string", "Detection method available to the defensive workflow."),
            ("coding.changes_made", "string", "Synthetic remediation description."),
            ("reasoning_trace", "string", "Serialized action path from the simulated branch."),
            ("outcome.success", "boolean", "Whether the selected branch predicted success."),
            ("outcome.time_to_detect", "float", "Synthetic detection latency in seconds."),
            ("decision_outcome", "category", "Terminal outcome label."),
        ]
        with (package / "data_dictionary.csv").open("w", encoding="utf-8", newline="") as handle:
            writer = csv.writer(handle)
            writer.writerow(["field", "type", "description"])
            writer.writerows(rows)

    def _write_validation_report(self, package: Path, report: ValidationReport) -> None:
        lines = ["# Validation Report", "", f"Valid: {report.valid}", "", "## Metrics", ""]
        for key, value in report.metrics.get("rows", {}).items():
            lines.append(f"- {key}: {value} rows")
        for key, value in report.metrics.get("decision_outcomes", {}).items():
            lines.append(f"- decision_outcome={key}: {value}")
        lines.extend(["", "## Issues", ""])
        if report.issues:
            for issue in report.issues:
                lines.append(f"- [{issue['severity']}] {issue.get('table', 'traces')}: {issue['message']}")
        else:
            lines.append("- No validation issues found.")
        (package / "validation_report.md").write_text("\n".join(lines) + "\n", encoding="utf-8")

    @staticmethod
    def _read_jsonl(path: Path, issues: list[JsonDict]) -> list[JsonDict]:
        rows = []
        with path.open("r", encoding="utf-8") as handle:
            for line_number, line in enumerate(handle, start=1):
                stripped = line.strip()
                if not stripped:
                    continue
                try:
                    rows.append(json.loads(stripped))
                except json.JSONDecodeError as exc:
                    issues.append({"severity": "high", "table": "traces", "row": line_number, "message": f"invalid JSONL: {exc}"})
        return rows

    def _validate_trace_rows(self, rows: list[JsonDict], issues: list[JsonDict], metrics: JsonDict) -> None:
        snapshot_ids: set[str] = set()
        for row_index, row in enumerate(rows, start=1):
            missing = REQUIRED_TOP_LEVEL - row.keys()
            for field_name in sorted(missing):
                issues.append({"severity": "high", "table": "traces", "row": row_index, "message": f"missing field: {field_name}"})

            system_context = row.get("system_context") or {}
            outcome = row.get("outcome") or {}
            snapshot = row.get("codebase_snapshot") or {}
            snapshot_id = snapshot.get("snapshot_id")
            if snapshot_id:
                if snapshot_id in snapshot_ids:
                    issues.append({"severity": "high", "table": "traces", "row": row_index, "message": f"duplicate snapshot_id: {snapshot_id}"})
                snapshot_ids.add(snapshot_id)

            if system_context.get("severity") not in ALLOWED_SEVERITY:
                issues.append({"severity": "high", "table": "traces", "row": row_index, "message": "invalid system_context.severity"})
            if row.get("task_type") not in ALLOWED_TASK_TYPE:
                issues.append({"severity": "high", "table": "traces", "row": row_index, "message": "invalid task_type"})
            if row.get("decision_outcome") not in ALLOWED_DECISION_OUTCOME:
                issues.append({"severity": "high", "table": "traces", "row": row_index, "message": "invalid decision_outcome"})
            if outcome.get("decision_outcome") != row.get("decision_outcome"):
                issues.append({"severity": "high", "table": "traces", "row": row_index, "message": "nested outcome does not match decision_outcome"})
            if not row.get("reasoning_trace"):
                issues.append({"severity": "high", "table": "traces", "row": row_index, "message": "empty reasoning_trace"})

            decision_outcome = str(row.get("decision_outcome", ""))
            metrics["decision_outcomes"][decision_outcome] = metrics["decision_outcomes"].get(decision_outcome, 0) + 1

    @staticmethod
    def _count_parquet_rows(paths: list[Path], issues: list[JsonDict]) -> int:
        if pq is None:
            issues.append({"severity": "medium", "table": "traces", "message": "pyarrow not available; parquet row count skipped"})
            return 0
        row_count = 0
        for path in paths:
            try:
                row_count += pq.ParquetFile(path).metadata.num_rows
            except Exception as exc:  # pragma: no cover - defensive against corrupt parquet
                issues.append({"severity": "high", "table": "traces", "message": f"invalid parquet {path.name}: {exc}"})
        return row_count
