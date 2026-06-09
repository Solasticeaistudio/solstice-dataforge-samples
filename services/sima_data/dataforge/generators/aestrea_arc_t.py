"""DataForge wrapper for the Aestrea ARC-T DeFi decision telemetry generator."""

from __future__ import annotations

import csv
import importlib.util
import json
import random
from datetime import datetime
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
    import pandas as pd  # type: ignore
except Exception:  # pragma: no cover - optional dependency boundary
    pd = None

try:
    import pyarrow.parquet as pq  # type: ignore
except Exception:  # pragma: no cover - optional dependency boundary
    pq = None


JsonDict = dict[str, Any]

REQUIRED_TOP_LEVEL = {
    "schema_version",
    "event",
    "risk_context",
    "agent_reasoning",
    "correlated_telemetry",
    "execution_summary",
    "genetic_optimizer_feedback",
}
SCHEMA_VERSION = "3.0.0-aestrea-arc-t"
ALLOWED_CHAINS = {"ethereum", "arbitrum", "optimism", "solana"}
ALLOWED_DECISION_OUTCOMES = {"alpha_captured", "risk_mitigated", "slippage_loss", "execution_failed"}
ALLOWED_VOLATILITY_REGIMES = {"calm", "elevated", "stress", "cascade"}
ALLOWED_LIQUIDITY_BANDS = {"deep", "normal", "thin", "fragile"}


def sima_data_root() -> Path:
    return Path(__file__).resolve().parents[2]


def _load_legacy_module(root: Path):
    script_path = root / "engines" / "dataset_engines" / "generate_aestrea_arc_t.py"
    spec = importlib.util.spec_from_file_location("_solstice_aestrea_legacy_generator", script_path)
    if spec is None or spec.loader is None:
        raise RuntimeError(f"unable to load legacy Aestrea generator: {script_path}")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


class SolsticeAestreaArcTGenerator:
    """Standard wrapper around the Aestrea ARC-T DeFi trace generator."""

    generator_id = "aestrea-arc-t"
    domain = "finance_defi"
    version = "3.0.0"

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
                    "description": "Package directory to create. Defaults to generated_packages/aestrea_arc_t.",
                },
                "count": {
                    "type": "integer",
                    "minimum": 1,
                    "maximum": 2500000,
                    "default": 100000,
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
            dataset_id="aestrea-arc-t",
            domain=self.domain,
            use_case="DeFi execution risk, trading-agent evaluation, risk response, and protocol telemetry analytics.",
            description=(
                "A synthetic DeFi decision telemetry environment with chain, protocol, market state, "
                "agent reasoning, execution summary, PnL outcome, and optimizer feedback."
            ),
            entities=[
                EntitySpec("event", "Risk-to-execution event.", id_field="event.id"),
                EntitySpec("protocol", "Synthetic protocol context."),
                EntitySpec("asset", "Impacted synthetic asset."),
                EntitySpec("agent_strategy", "Winning and executed strategy context."),
            ],
            tables=[
                TableSpec(
                    name="events",
                    description="One row per DeFi decision telemetry event.",
                    fields=[
                        FieldSpec("event.id", "string", "Stable synthetic event ID."),
                        FieldSpec("event.trace_id", "string", "Trace ID for correlated telemetry."),
                        FieldSpec("risk_context.chain", "category", "Blockchain network."),
                        FieldSpec("risk_context.protocol", "category", "Protocol under stress."),
                        FieldSpec("event.decision_outcome", "category", "Outcome label."),
                        FieldSpec("event.pnl_delta_usd", "decimal", "Synthetic PnL delta."),
                    ],
                )
            ],
            scenario_mix=ScenarioMixSpec(
                normal=0.2,
                edge=0.25,
                anomaly=0.3,
                failure=0.2,
                rare_events=["oracle_staleness", "whale_dump", "governance_attack", "bridge_congestion"],
            ),
            labels=[
                LabelSpec("event.decision_outcome", "category", "Terminal outcome.", sorted(ALLOWED_DECISION_OUTCOMES)),
                LabelSpec("risk_context.chain", "category", "Execution chain.", sorted(ALLOWED_CHAINS)),
                LabelSpec("agent_reasoning.winning_strategy", "category", "Best branch strategy."),
            ],
            output_formats=["jsonl", "parquet"],
            validation_profile="aestrea_arc_t_standard",
            metadata=metadata,
        )

    def generate(self, config: JsonDict) -> GenerationResult:
        output_dir = Path(config.get("output_dir") or self.root / "generated_packages" / "aestrea_arc_t")
        if not output_dir.is_absolute():
            output_dir = self.root / output_dir
        output_dir.mkdir(parents=True, exist_ok=True)

        events_dir = output_dir / "events"
        events_dir.mkdir(parents=True, exist_ok=True)
        self._clear_event_outputs(events_dir)

        count = int(config.get("count", 100000))
        seed = int(config.get("seed", 42))
        write_jsonl = bool(config.get("write_jsonl", True))
        write_parquet = bool(config.get("write_parquet", True))
        if not write_jsonl and not write_parquet:
            raise ValueError("at least one output format must be enabled")

        legacy = _load_legacy_module(self.root)
        legacy.random.seed(seed)
        random.seed(seed)
        base_time = datetime(2026, 4, 12)
        records = [legacy.generate_arc_t_finding(index, base_time) for index in range(count)]

        jsonl_path = events_dir / "aestrea_arc_t.jsonl"
        if write_jsonl:
            with jsonl_path.open("w", encoding="utf-8") as handle:
                for record in records:
                    handle.write(json.dumps(record) + "\n")

        if write_parquet:
            self._write_parquet(events_dir, records)

        summary = {
            "records_written": len(records),
            "seed": seed,
            "jsonl": write_jsonl,
            "parquet": write_parquet,
        }
        self._write_package_docs(output_dir, count, seed, write_jsonl, write_parquet, summary)
        validation = self.validate(output_dir)
        self._write_validation_report(output_dir, validation)

        data_paths = []
        if jsonl_path.exists():
            data_paths.append(jsonl_path)
        data_paths.extend(sorted(events_dir.glob("chain=*/part-0.parquet")))

        return GenerationResult(
            generator_id=self.generator_id,
            package_path=output_dir,
            manifest_path=output_dir / "manifest.json",
            data_paths=data_paths,
            row_count=len(records),
            metadata={
                "count": count,
                "seed": seed,
                "write_jsonl": write_jsonl,
                "write_parquet": write_parquet,
                "validation_valid": validation.valid,
                "generation_summary": summary,
            },
        )

    def validate(self, package_path: str | Path) -> ValidationReport:
        package = Path(package_path)
        events_dir = package / "events"
        issues: list[JsonDict] = []
        metrics: JsonDict = {"rows": {}, "chains": {}, "decision_outcomes": {}}

        if not events_dir.exists():
            return ValidationReport(
                valid=False,
                issues=[{"severity": "high", "table": "events", "message": "missing events directory"}],
                metrics=metrics,
            )

        jsonl_path = events_dir / "aestrea_arc_t.jsonl"
        jsonl_rows = []
        if jsonl_path.exists():
            jsonl_rows = self._read_jsonl(jsonl_path, issues)
            metrics["rows"]["jsonl"] = len(jsonl_rows)
            self._validate_event_rows(jsonl_rows, issues, metrics)

        parquet_paths = sorted(events_dir.glob("chain=*/part-0.parquet"))
        if parquet_paths:
            parquet_rows = self._count_parquet_rows(parquet_paths, issues)
            metrics["rows"]["parquet"] = parquet_rows
            if jsonl_rows and parquet_rows != len(jsonl_rows):
                issues.append(
                    {
                        "severity": "high",
                        "table": "events",
                        "message": f"JSONL rows ({len(jsonl_rows)}) do not match Parquet rows ({parquet_rows})",
                    }
                )

        if not jsonl_rows and not parquet_paths:
            issues.append({"severity": "high", "table": "events", "message": "no JSONL or Parquet event outputs found"})

        return ValidationReport(valid=not any(issue["severity"] == "high" for issue in issues), issues=issues, metrics=metrics)

    def export(self, package_path: str | Path, format: str) -> ExportResult:
        package = Path(package_path)
        if format == "jsonl":
            output_path = package / "events" / "aestrea_arc_t.jsonl"
        elif format == "parquet":
            output_path = package / "events"
        else:
            raise ValueError("Aestrea ARC-T wrapper supports jsonl and parquet exports")
        return ExportResult(format=format, output_path=output_path, metadata={"generator_id": self.generator_id})

    @staticmethod
    def _clear_event_outputs(events_dir: Path) -> None:
        for jsonl_path in events_dir.glob("*.jsonl"):
            jsonl_path.unlink()
        for partition in events_dir.glob("chain=*"):
            if partition.is_dir():
                for parquet_path in partition.glob("*.parquet"):
                    parquet_path.unlink()
                try:
                    partition.rmdir()
                except OSError:
                    pass

    def _write_parquet(self, events_dir: Path, records: list[JsonDict]) -> None:
        if pd is None:
            raise ValueError("pandas is required for Aestrea Parquet export")

        flat_rows = [self._flatten_record(record) for record in records]
        frame = pd.DataFrame(flat_rows)
        for chain, partition in frame.groupby("chain"):
            chain_dir = events_dir / f"chain={chain}"
            chain_dir.mkdir(parents=True, exist_ok=True)
            partition.to_parquet(chain_dir / "part-0.parquet", engine="pyarrow", index=False)

    @staticmethod
    def _flatten_record(record: JsonDict) -> JsonDict:
        event = record["event"]
        risk_context = record["risk_context"]
        market_state = risk_context["market_state"]
        reasoning = record["agent_reasoning"]
        execution = record["execution_summary"]
        feedback = record["genetic_optimizer_feedback"]
        return {
            "schema_version": record["schema_version"],
            "event_id": event["id"],
            "trace_id": event["trace_id"],
            "timestamp": event["timestamp"],
            "decision_outcome": event["decision_outcome"],
            "pnl_delta_usd": event["pnl_delta_usd"],
            "trigger": risk_context["trigger"],
            "protocol": risk_context["protocol"],
            "chain": risk_context["chain"],
            "impacted_asset": risk_context["impacted_asset"],
            "severity": market_state["severity"],
            "volatility_regime": market_state["volatility_regime"],
            "liquidity_band": market_state["liquidity_band"],
            "oracle_age_sec": market_state["oracle_age_sec"],
            "venue_divergence_bps": market_state["venue_divergence_bps"],
            "estimated_price_impact_bps": market_state["estimated_price_impact_bps"],
            "order_notional_usd": market_state["order_notional_usd"],
            "liquidity_usd": market_state["liquidity_usd"],
            "volatility_1h_bps": market_state["volatility_1h_bps"],
            "bridge_delay_sec": market_state["bridge_delay_sec"],
            "open_interest_delta_pct": market_state["open_interest_delta_pct"],
            "engine": reasoning["engine"],
            "mcts_branches": reasoning["mcts_branches"],
            "winning_strategy": reasoning["winning_strategy"],
            "confidence_score": reasoning["confidence_score"],
            "execution_strategy": execution["strategy"],
            "total_execution_ms": execution["total_execution_ms"],
            "total_gas_usd": execution["total_gas_usd"],
            "avg_slippage_bps": execution["avg_slippage_bps"],
            "venue_hops": execution["venue_hops"],
            "telemetry_steps": len(record["correlated_telemetry"]),
            "parameter_drift": feedback["parameter_drift"],
            "fitness_score_update": feedback["fitness_score_update"],
        }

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
            "package_id": "aestrea-arc-t",
            "title": "Aestrea ARC-T DeFi Decision Telemetry",
            "generator_id": self.generator_id,
            "generator_version": self.version,
            "synthetic": True,
            "events": {
                "jsonl": "events/aestrea_arc_t.jsonl" if write_jsonl else None,
                "parquet_partitions": "events/chain=<chain>/part-0.parquet" if write_parquet else None,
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

        readme = f"""# Aestrea ARC-T DeFi Decision Telemetry

Synthetic risk-to-execution telemetry for DeFi trading-agent evaluation, protocol-risk demos, anomaly analysis, and decision intelligence workflows.

## Contents

- `events/aestrea_arc_t.jsonl` when JSONL output is enabled
- `events/chain=<chain>/part-0.parquet` when Parquet output is enabled
- `data_dictionary.csv`
- `validation_report.md`
- `synthetic_data_statement.md`

## Generation Config

- Requested events: {count}
- Seed: {seed}
- JSONL: {write_jsonl}
- Parquet: {write_parquet}

## Event Shape

Each event includes chain/protocol risk context, market state, correlated telemetry, agent strategy, execution summary, PnL delta, terminal decision outcome, and optimizer feedback.
"""
        (package / "README.md").write_text(readme, encoding="utf-8")

        statement = (
            "Solstice datasets are synthetic and generated for AI development, testing, "
            "simulation, analytics, and product demonstration. Aestrea ARC-T does not contain "
            "real trades, real wallets, real customer transactions, real exchange data, or "
            "proprietary financial records.\n"
        )
        (package / "synthetic_data_statement.md").write_text("# Synthetic Data Statement\n\n" + statement, encoding="utf-8")
        (package / "license.md").write_text("# License\n\nDefault license: commercial terms or project-specific license.\n", encoding="utf-8")
        self._write_data_dictionary(package)

    def _write_data_dictionary(self, package: Path) -> None:
        rows = [
            ("event.id", "string", "Synthetic event identifier."),
            ("event.trace_id", "string", "Trace identifier for correlated telemetry."),
            ("event.timestamp", "datetime", "Synthetic event timestamp."),
            ("event.decision_outcome", "category", "Terminal outcome label."),
            ("event.pnl_delta_usd", "decimal", "Synthetic PnL delta."),
            ("risk_context.trigger", "category", "Risk scenario trigger."),
            ("risk_context.protocol", "category", "Protocol under stress."),
            ("risk_context.chain", "category", "Blockchain network."),
            ("risk_context.impacted_asset", "category", "Asset affected by the scenario."),
            ("risk_context.market_state.severity", "float", "Modeled risk severity between 0 and 1."),
            ("risk_context.market_state.volatility_regime", "category", "Market volatility regime."),
            ("risk_context.market_state.liquidity_band", "category", "Liquidity regime."),
            ("agent_reasoning.winning_strategy", "category", "Best strategy found by the simulated agent."),
            ("agent_reasoning.confidence_score", "float", "Strategy confidence score."),
            ("execution_summary.strategy", "category", "Executed strategy."),
            ("execution_summary.total_execution_ms", "integer", "Total synthetic execution latency."),
            ("execution_summary.avg_slippage_bps", "integer", "Average modeled slippage."),
            ("correlated_telemetry", "array", "Step-level telemetry sequence."),
        ]
        with (package / "data_dictionary.csv").open("w", encoding="utf-8", newline="") as handle:
            writer = csv.writer(handle)
            writer.writerow(["field", "type", "description"])
            writer.writerows(rows)

    def _write_validation_report(self, package: Path, report: ValidationReport) -> None:
        lines = ["# Validation Report", "", f"Valid: {report.valid}", "", "## Metrics", ""]
        for key, value in report.metrics.get("rows", {}).items():
            lines.append(f"- {key}: {value} rows")
        for key, value in report.metrics.get("chains", {}).items():
            lines.append(f"- chain={key}: {value}")
        for key, value in report.metrics.get("decision_outcomes", {}).items():
            lines.append(f"- decision_outcome={key}: {value}")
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
            risk_context = row.get("risk_context") or {}
            market_state = risk_context.get("market_state") or {}
            reasoning = row.get("agent_reasoning") or {}
            execution = row.get("execution_summary") or {}
            telemetry = row.get("correlated_telemetry") or []

            event_id = event.get("id")
            trace_id = event.get("trace_id")
            if event_id in event_ids:
                issues.append({"severity": "high", "table": "events", "row": row_index, "message": f"duplicate event.id: {event_id}"})
            if trace_id in trace_ids:
                issues.append({"severity": "high", "table": "events", "row": row_index, "message": f"duplicate event.trace_id: {trace_id}"})
            if event_id:
                event_ids.add(event_id)
            if trace_id:
                trace_ids.add(trace_id)

            chain = risk_context.get("chain")
            outcome = event.get("decision_outcome")
            if chain not in ALLOWED_CHAINS:
                issues.append({"severity": "high", "table": "events", "row": row_index, "message": "invalid risk_context.chain"})
            if outcome not in ALLOWED_DECISION_OUTCOMES:
                issues.append({"severity": "high", "table": "events", "row": row_index, "message": "invalid event.decision_outcome"})
            if market_state.get("volatility_regime") not in ALLOWED_VOLATILITY_REGIMES:
                issues.append({"severity": "high", "table": "events", "row": row_index, "message": "invalid volatility_regime"})
            if market_state.get("liquidity_band") not in ALLOWED_LIQUIDITY_BANDS:
                issues.append({"severity": "high", "table": "events", "row": row_index, "message": "invalid liquidity_band"})
            severity = market_state.get("severity")
            if not isinstance(severity, (int, float)) or not 0.0 <= float(severity) <= 1.0:
                issues.append({"severity": "high", "table": "events", "row": row_index, "message": "severity must be between 0 and 1"})
            if event.get("pnl_delta_usd") is None:
                issues.append({"severity": "high", "table": "events", "row": row_index, "message": "missing pnl_delta_usd"})
            if not telemetry:
                issues.append({"severity": "high", "table": "events", "row": row_index, "message": "empty correlated_telemetry"})
            if not reasoning.get("winning_strategy"):
                issues.append({"severity": "high", "table": "events", "row": row_index, "message": "missing winning_strategy"})
            if not execution.get("strategy"):
                issues.append({"severity": "high", "table": "events", "row": row_index, "message": "missing execution strategy"})

            if chain:
                metrics["chains"][chain] = metrics["chains"].get(chain, 0) + 1
            if outcome:
                metrics["decision_outcomes"][outcome] = metrics["decision_outcomes"].get(outcome, 0) + 1

    @staticmethod
    def _count_parquet_rows(paths: list[Path], issues: list[JsonDict]) -> int:
        if pq is None:
            issues.append({"severity": "medium", "table": "events", "message": "pyarrow not available; parquet row count skipped"})
            return 0
        row_count = 0
        for path in paths:
            try:
                row_count += pq.ParquetFile(path).metadata.num_rows
            except Exception as exc:  # pragma: no cover - defensive against corrupt parquet
                issues.append({"severity": "high", "table": "events", "message": f"invalid parquet {path.name}: {exc}"})
        return row_count
