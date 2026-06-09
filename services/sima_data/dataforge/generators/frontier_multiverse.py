"""DataForge wrapper for the Frontier Multiverse infrastructure generator."""

from __future__ import annotations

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

SCHEMA_VERSION = "1.0.0-frontier-multiverse"
REQUIRED_TOP_LEVEL = {
    "schema_version",
    "event",
    "organization",
    "infrastructure_context",
    "demand_context",
    "risk_context",
    "telemetry_stream",
    "detection",
    "counterfactuals",
    "agent_reasoning",
    "execution_summary",
    "delta_runtime",
    "impact",
    "response",
    "simulation",
}
ALLOWED_SCENARIOS = {
    "utility_voltage_sag",
    "cooling_loop_instability",
    "fiber_backbone_regression",
    "generator_fuel_constraint",
    "spare_parts_shortage",
    "gpu_backlog_surge",
}
ALLOWED_OUTCOMES = {"resilience_gained", "risk_contained", "degraded_but_recovering", "capacity_lost"}
ALLOWED_SEVERITIES = {"low", "medium", "high", "critical"}
ALLOWED_INTENSITIES = {"routine", "strained", "critical"}
GENERATED_FILES = [
    "frontier_multiverse_dataset.jsonl",
    "frontier_multiverse_dataset.parquet",
    "audit_report.json",
    "manifest.json",
    "frontier_multiverse_source_manifest.json",
    "flight_recorder.json",
    "README.md",
    "SCHEMA.md",
    "DATASET_CARD.md",
    "PRIMARY_USE_CASES.md",
    "audit_summary.md",
    "synthetic_data_statement.md",
    "data_dictionary.csv",
    "validation_report.md",
    "license.md",
]


def sima_data_root() -> Path:
    return Path(__file__).resolve().parents[2]


def _load_legacy_module(root: Path):
    script_path = root / "engines" / "dataset_engines" / "generate_frontier_multiverse_dataset.py"
    spec = importlib.util.spec_from_file_location("_solstice_frontier_multiverse_legacy_generator", script_path)
    if spec is None or spec.loader is None:
        raise RuntimeError(f"unable to load legacy Frontier Multiverse generator: {script_path}")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


class SolsticeFrontierMultiverseGenerator:
    """Standard wrapper around the Frontier Multiverse infrastructure generator."""

    generator_id = "frontier-multiverse"
    domain = "industrial_infrastructure"
    version = "1.0.0"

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
                    "description": "Package directory to create. Defaults to generated_packages/frontier_multiverse.",
                },
                "count": {
                    "type": "integer",
                    "minimum": 1,
                    "maximum": 250000,
                    "default": 1500,
                },
                "seed": {
                    "type": "integer",
                    "default": 42,
                },
                "write_jsonl": {
                    "type": "boolean",
                    "default": True,
                    "description": "Frontier Multiverse always emits JSONL; false is rejected.",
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
            dataset_id="frontier-multiverse",
            domain=self.domain,
            use_case="AI-infrastructure resilience, data-center incident response, and operations-agent evaluation.",
            description=(
                "A synthetic infrastructure operating environment with telemetry streams, "
                "counterfactual mitigation plans, reasoning traces, and business-impact labels."
            ),
            entities=[
                EntitySpec("event", "Synthetic resilience event.", id_field="event.id"),
                EntitySpec("organization", "Market, campus, and operating context."),
                EntitySpec("telemetry_signal", "Ordered infrastructure telemetry observation."),
                EntitySpec("counterfactual_plan", "Alternative mitigation branch considered by the agent."),
            ],
            tables=[
                TableSpec(
                    name="events",
                    description="One row per AI-infrastructure resilience event.",
                    fields=[
                        FieldSpec("event.id", "string", "Stable synthetic event ID."),
                        FieldSpec("event.scenario", "category", "Infrastructure stress scenario."),
                        FieldSpec("event.severity", "category", "Pre-mitigation severity tier."),
                        FieldSpec("event.outcome", "category", "Terminal outcome label."),
                        FieldSpec("telemetry_stream", "array", "Ordered infrastructure telemetry."),
                        FieldSpec("execution_summary.reward", "float", "MCTS branch reward."),
                    ],
                )
            ],
            scenario_mix=ScenarioMixSpec(
                normal=0.35,
                edge=0.25,
                anomaly=0.15,
                failure=0.2,
                rare_events=["generator_fuel_constraint", "spare_parts_shortage", "fiber_backbone_regression"],
            ),
            labels=[
                LabelSpec("event.scenario", "category", "Scenario family.", sorted(ALLOWED_SCENARIOS)),
                LabelSpec("event.severity", "category", "Severity tier.", sorted(ALLOWED_SEVERITIES)),
                LabelSpec("event.outcome", "category", "Terminal outcome.", sorted(ALLOWED_OUTCOMES)),
            ],
            output_formats=["jsonl", "parquet"],
            validation_profile="frontier_multiverse_event_standard",
            metadata=metadata,
        )

    def generate(self, config: JsonDict) -> GenerationResult:
        output_dir = Path(config.get("output_dir") or self.root / "generated_packages" / "frontier_multiverse")
        if not output_dir.is_absolute():
            output_dir = self.root / output_dir
        output_dir.mkdir(parents=True, exist_ok=True)
        self._clear_generated_outputs(output_dir)

        count = int(config.get("count", 1500))
        seed = int(config.get("seed", 42))
        write_jsonl = bool(config.get("write_jsonl", True))
        write_parquet = bool(config.get("write_parquet", True))
        if count < 1:
            raise ValueError("count must be at least 1")
        if not write_jsonl:
            raise ValueError("Frontier Multiverse requires JSONL output")

        legacy = _load_legacy_module(self.root)
        summary = legacy.generate_dataset(
            count=count,
            seed=seed,
            output_dir=output_dir,
            write_parquet=write_parquet,
        )

        self._write_package_docs(output_dir, count, seed, write_jsonl, write_parquet, summary)
        validation = self.validate(output_dir)
        self._write_validation_report(output_dir, validation)

        jsonl_path = output_dir / "frontier_multiverse_dataset.jsonl"
        parquet_path = output_dir / "frontier_multiverse_dataset.parquet"
        data_paths = [path for path in [jsonl_path, parquet_path] if path.exists()]

        return GenerationResult(
            generator_id=self.generator_id,
            package_path=output_dir,
            manifest_path=output_dir / "manifest.json",
            data_paths=data_paths,
            row_count=int(validation.metrics.get("rows", {}).get("jsonl", 0)),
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
        issues: list[JsonDict] = []
        metrics: JsonDict = {
            "rows": {},
            "scenarios": {},
            "outcomes": {},
            "severities": {},
            "scenario_intensities": {},
        }

        jsonl_path = package / "frontier_multiverse_dataset.jsonl"
        jsonl_rows = []
        if jsonl_path.exists():
            jsonl_rows = self._read_jsonl(jsonl_path, issues)
            metrics["rows"]["jsonl"] = len(jsonl_rows)
            self._validate_event_rows(jsonl_rows, issues, metrics)
        else:
            issues.append({"severity": "high", "table": "events", "message": "missing frontier_multiverse_dataset.jsonl"})

        parquet_path = package / "frontier_multiverse_dataset.parquet"
        if parquet_path.exists():
            parquet_rows = self._count_parquet_rows(parquet_path, issues)
            metrics["rows"]["parquet"] = parquet_rows
            if jsonl_rows and parquet_rows != len(jsonl_rows):
                issues.append(
                    {
                        "severity": "high",
                        "table": "events",
                        "message": f"JSONL rows ({len(jsonl_rows)}) do not match Parquet rows ({parquet_rows})",
                    }
                )

        if not jsonl_rows:
            issues.append({"severity": "high", "table": "events", "message": "no event rows found"})

        return ValidationReport(valid=not any(issue["severity"] == "high" for issue in issues), issues=issues, metrics=metrics)

    def export(self, package_path: str | Path, format: str) -> ExportResult:
        package = Path(package_path)
        if format == "jsonl":
            output_path = package / "frontier_multiverse_dataset.jsonl"
        elif format == "parquet":
            output_path = package / "frontier_multiverse_dataset.parquet"
        else:
            raise ValueError("Frontier Multiverse wrapper supports jsonl and parquet exports")
        return ExportResult(format=format, output_path=output_path, metadata={"generator_id": self.generator_id})

    @staticmethod
    def _clear_generated_outputs(package: Path) -> None:
        for filename in GENERATED_FILES:
            path = package / filename
            if path.exists() and path.is_file():
                path.unlink()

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

        source_manifest = summary.get("manifest", {})
        (package / "frontier_multiverse_source_manifest.json").write_text(
            json.dumps(source_manifest, indent=2) + "\n",
            encoding="utf-8",
        )

        jsonl_path = package / "frontier_multiverse_dataset.jsonl"
        parquet_path = package / "frontier_multiverse_dataset.parquet"
        manifest = {
            "package_id": "frontier-multiverse-pack",
            "title": "Frontier Multiverse Infrastructure Resilience",
            "generator_id": self.generator_id,
            "generator_version": self.version,
            "synthetic": True,
            "events": {
                "jsonl": "frontier_multiverse_dataset.jsonl" if jsonl_path.exists() else None,
                "parquet": "frontier_multiverse_dataset.parquet" if parquet_path.exists() else None,
            },
            "quality_artifacts": {
                "audit_report": "audit_report.json",
                "flight_recorder": "flight_recorder.json",
                "source_manifest": "frontier_multiverse_source_manifest.json",
                "dataset_card": "DATASET_CARD.md",
                "schema": "SCHEMA.md",
                "primary_use_cases": "PRIMARY_USE_CASES.md",
                "audit_summary": "audit_summary.md",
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

        readme = f"""# Frontier Multiverse Infrastructure Resilience

Synthetic AI-infrastructure resilience events for data-center operations, incident-response agents, digital-twin demos, and decision-intelligence workflows.

## Contents

- `frontier_multiverse_dataset.jsonl`
- `frontier_multiverse_dataset.parquet` when Parquet output is enabled and available
- `audit_report.json`
- `frontier_multiverse_source_manifest.json`
- `DATASET_CARD.md`
- `SCHEMA.md`
- `PRIMARY_USE_CASES.md`
- `data_dictionary.csv`
- `validation_report.md`
- `synthetic_data_statement.md`

## Generation Config

- Requested events: {count}
- Seed: {seed}
- JSONL: {write_jsonl}
- Parquet requested: {write_parquet}

## Event Shape

Each event includes organization and infrastructure context, ordered telemetry signals, detection evidence, counterfactual mitigation branches, agent reasoning metadata, execution summary, impact estimates, response plan, and SIMA delta-runtime telemetry.
"""
        (package / "README.md").write_text(readme, encoding="utf-8")

        statement = (
            "Solstice datasets are synthetic and generated for AI development, testing, "
            "simulation, analytics, and product demonstration. Frontier Multiverse events do not "
            "contain real data-center incidents, real utility telemetry, real tenant activity, "
            "real customer records, or proprietary infrastructure data.\n"
        )
        (package / "synthetic_data_statement.md").write_text("# Synthetic Data Statement\n\n" + statement, encoding="utf-8")
        (package / "license.md").write_text("# License\n\nDefault license: commercial terms or project-specific license.\n", encoding="utf-8")
        self._write_data_dictionary(package)

    def _write_data_dictionary(self, package: Path) -> None:
        rows = [
            ("event.id", "string", "Synthetic resilience event identifier."),
            ("event.trace_id", "string", "Reasoning trace identifier."),
            ("event.timestamp", "datetime", "Synthetic event timestamp."),
            ("event.severity", "category", "Pre-mitigation severity tier."),
            ("event.scenario", "category", "Infrastructure scenario."),
            ("event.scenario_intensity", "category", "Routine, strained, or critical pressure tier."),
            ("event.outcome", "category", "Terminal outcome label."),
            ("organization.market", "category", "Synthetic operating market."),
            ("organization.campus_id", "string", "Synthetic campus identifier."),
            ("infrastructure_context.redundancy_tier", "category", "Modeled redundancy posture."),
            ("demand_context.service_tier", "category", "Workload service tier."),
            ("risk_context.dominant_risks", "object", "Post-action risk components."),
            ("telemetry_stream", "array", "Ordered telemetry observations with signals."),
            ("detection.evidence_summary", "object", "Aggregated telemetry evidence."),
            ("counterfactuals", "array", "Alternative mitigation branches with rewards."),
            ("agent_reasoning.phenotype", "category", "Reasoning phenotype selected for the event."),
            ("execution_summary.actions_executed", "array", "Selected mitigation action sequence."),
            ("execution_summary.reward", "float", "MCTS reward for selected path."),
            ("impact.annualized_revenue_impact_usd", "decimal", "Modeled revenue at risk."),
            ("response.recommended_actions", "array", "Readable response actions."),
            ("delta_runtime", "object", "SIMA delta-store and KV-cache runtime telemetry."),
        ]
        with (package / "data_dictionary.csv").open("w", encoding="utf-8", newline="") as handle:
            writer = csv.writer(handle)
            writer.writerow(["field", "type", "description"])
            writer.writerows(rows)

    def _write_validation_report(self, package: Path, report: ValidationReport) -> None:
        lines = ["# Validation Report", "", f"Valid: {report.valid}", "", "## Metrics", ""]
        for key, value in report.metrics.get("rows", {}).items():
            lines.append(f"- {key}: {value} rows")
        for key, value in report.metrics.get("scenarios", {}).items():
            lines.append(f"- scenario={key}: {value}")
        for key, value in report.metrics.get("outcomes", {}).items():
            lines.append(f"- outcome={key}: {value}")
        for key, value in report.metrics.get("severities", {}).items():
            lines.append(f"- severity={key}: {value}")
        for key, value in report.metrics.get("scenario_intensities", {}).items():
            lines.append(f"- scenario_intensity={key}: {value}")
        lines.extend(["", "## Issues", ""])
        if report.issues:
            for issue in report.issues:
                lines.append(f"- [{issue['severity']}] {issue.get('table', 'events')}: {issue['message']}")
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
                    issues.append({"severity": "high", "table": "events", "row": line_number, "message": f"invalid JSONL: {exc}"})
        return rows

    def _validate_event_rows(self, rows: list[JsonDict], issues: list[JsonDict], metrics: JsonDict) -> None:
        event_ids: set[str] = set()
        trace_ids: set[str] = set()
        for row_index, row in enumerate(rows, start=1):
            missing = REQUIRED_TOP_LEVEL - row.keys()
            for field_name in sorted(missing):
                issues.append({"severity": "high", "table": "events", "row": row_index, "message": f"missing field: {field_name}"})

            if row.get("schema_version") != SCHEMA_VERSION:
                issues.append({"severity": "high", "table": "events", "row": row_index, "message": "invalid schema_version"})

            event = row.get("event") or {}
            telemetry = row.get("telemetry_stream") or []
            counterfactuals = row.get("counterfactuals") or []
            detection = row.get("detection") or {}
            reasoning = row.get("agent_reasoning") or {}
            execution = row.get("execution_summary") or {}
            response = row.get("response") or {}
            simulation = row.get("simulation") or {}

            self._validate_identity(event, event_ids, trace_ids, row_index, issues)
            self._validate_labels(event, row_index, issues, metrics)
            self._validate_telemetry(telemetry, detection, row_index, issues)
            self._validate_counterfactuals(counterfactuals, row_index, issues)

            if not reasoning.get("selected_plan"):
                issues.append({"severity": "high", "table": "events", "row": row_index, "message": "empty selected_plan"})
            if not reasoning.get("reasoning_trace_id"):
                issues.append({"severity": "high", "table": "events", "row": row_index, "message": "missing reasoning_trace_id"})
            if not isinstance(execution.get("resolved"), bool):
                issues.append({"severity": "high", "table": "events", "row": row_index, "message": "execution_summary.resolved must be boolean"})
            if not isinstance(execution.get("reward"), (int, float)):
                issues.append({"severity": "high", "table": "events", "row": row_index, "message": "execution_summary.reward must be numeric"})
            if not response.get("recommended_actions"):
                issues.append({"severity": "high", "table": "events", "row": row_index, "message": "empty recommended_actions"})
            if simulation.get("synthetic") is not True:
                issues.append({"severity": "high", "table": "events", "row": row_index, "message": "simulation.synthetic must be true"})

    @staticmethod
    def _validate_identity(
        event: JsonDict,
        event_ids: set[str],
        trace_ids: set[str],
        row_index: int,
        issues: list[JsonDict],
    ) -> None:
        event_id = event.get("id")
        trace_id = event.get("trace_id")
        if not event_id:
            issues.append({"severity": "high", "table": "events", "row": row_index, "message": "missing event.id"})
        elif event_id in event_ids:
            issues.append({"severity": "high", "table": "events", "row": row_index, "message": f"duplicate event.id: {event_id}"})
        else:
            event_ids.add(str(event_id))

        if not trace_id:
            issues.append({"severity": "high", "table": "events", "row": row_index, "message": "missing event.trace_id"})
        elif trace_id in trace_ids:
            issues.append({"severity": "high", "table": "events", "row": row_index, "message": f"duplicate event.trace_id: {trace_id}"})
        else:
            trace_ids.add(str(trace_id))

    @staticmethod
    def _validate_labels(event: JsonDict, row_index: int, issues: list[JsonDict], metrics: JsonDict) -> None:
        scenario = event.get("scenario")
        outcome = event.get("outcome")
        severity = event.get("severity")
        intensity = event.get("scenario_intensity")
        confidence = event.get("confidence")

        if scenario not in ALLOWED_SCENARIOS:
            issues.append({"severity": "high", "table": "events", "row": row_index, "message": "invalid event.scenario"})
        if outcome not in ALLOWED_OUTCOMES:
            issues.append({"severity": "high", "table": "events", "row": row_index, "message": "invalid event.outcome"})
        if severity not in ALLOWED_SEVERITIES:
            issues.append({"severity": "high", "table": "events", "row": row_index, "message": "invalid event.severity"})
        if intensity not in ALLOWED_INTENSITIES:
            issues.append({"severity": "high", "table": "events", "row": row_index, "message": "invalid event.scenario_intensity"})
        if not isinstance(confidence, (int, float)) or not 0.0 <= float(confidence) <= 1.0:
            issues.append({"severity": "high", "table": "events", "row": row_index, "message": "event.confidence must be between 0 and 1"})

        if scenario:
            metrics["scenarios"][scenario] = metrics["scenarios"].get(scenario, 0) + 1
        if outcome:
            metrics["outcomes"][outcome] = metrics["outcomes"].get(outcome, 0) + 1
        if severity:
            metrics["severities"][severity] = metrics["severities"].get(severity, 0) + 1
        if intensity:
            metrics["scenario_intensities"][intensity] = metrics["scenario_intensities"].get(intensity, 0) + 1

    @staticmethod
    def _validate_telemetry(telemetry: list[JsonDict], detection: JsonDict, row_index: int, issues: list[JsonDict]) -> None:
        if not isinstance(telemetry, list) or not telemetry:
            issues.append({"severity": "high", "table": "events", "row": row_index, "message": "empty telemetry_stream"})
            return

        timestamps = [event.get("timestamp") for event in telemetry if isinstance(event, dict)]
        if timestamps != sorted(timestamps):
            issues.append({"severity": "high", "table": "events", "row": row_index, "message": "telemetry timestamps are not sorted"})

        for event_index, event in enumerate(telemetry, start=1):
            if not isinstance(event, dict):
                issues.append({"severity": "high", "table": "events", "row": row_index, "message": f"telemetry event {event_index} is not an object"})
                continue
            if not event.get("event_name"):
                issues.append({"severity": "high", "table": "events", "row": row_index, "message": f"telemetry event {event_index} missing event_name"})
            signals = event.get("signals")
            if not isinstance(signals, dict) or not signals:
                issues.append({"severity": "high", "table": "events", "row": row_index, "message": f"telemetry event {event_index} missing signals"})

        evidence = detection.get("evidence_summary")
        if isinstance(evidence, dict):
            recomputed = _recompute_evidence(telemetry)
            if recomputed and recomputed != evidence:
                issues.append({"severity": "high", "table": "events", "row": row_index, "message": "detection evidence does not match telemetry"})

    @staticmethod
    def _validate_counterfactuals(counterfactuals: list[JsonDict], row_index: int, issues: list[JsonDict]) -> None:
        if not isinstance(counterfactuals, list) or not counterfactuals:
            issues.append({"severity": "high", "table": "events", "row": row_index, "message": "empty counterfactuals"})
            return
        rewards = [row.get("total_reward", 0.0) for row in counterfactuals if isinstance(row, dict)]
        if rewards != sorted(rewards, reverse=True):
            issues.append({"severity": "high", "table": "events", "row": row_index, "message": "counterfactuals are not sorted by total_reward"})

    @staticmethod
    def _count_parquet_rows(path: Path, issues: list[JsonDict]) -> int:
        if pq is None:
            issues.append({"severity": "medium", "table": "events", "message": "pyarrow not available; parquet row count skipped"})
            return 0
        try:
            return pq.ParquetFile(path).metadata.num_rows
        except Exception as exc:  # pragma: no cover - defensive against corrupt parquet
            issues.append({"severity": "high", "table": "events", "message": f"invalid parquet {path.name}: {exc}"})
            return 0


def _recompute_evidence(telemetry: list[JsonDict]) -> JsonDict:
    signal_rows = [event.get("signals", {}) for event in telemetry if isinstance(event, dict)]
    if not signal_rows:
        return {}
    try:
        return {
            "avg_power_load_pct": round(sum(row["power_load_pct"] for row in signal_rows) / len(signal_rows), 2),
            "avg_thermal_margin_c": round(sum(row["thermal_margin_c"] for row in signal_rows) / len(signal_rows), 2),
            "avg_latency_p95_ms": round(sum(row["latency_p95_ms"] for row in signal_rows) / len(signal_rows), 2),
            "avg_workload_backlog_pct": round(sum(row["workload_backlog_pct"] for row in signal_rows) / len(signal_rows), 2),
            "min_genset_fuel_hours": round(min(row["genset_fuel_hours"] for row in signal_rows), 2),
            "events_observed": len(telemetry),
        }
    except KeyError:
        return {}
