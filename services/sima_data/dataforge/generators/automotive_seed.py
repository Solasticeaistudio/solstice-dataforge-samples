"""DataForge wrapper for the Hyperion Drive Automotive Seed generator."""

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


JsonDict = dict[str, Any]

SCHEMA_VERSION = "1.0.0-automotive"
REQUIRED_TOP_LEVEL = {
    "schema_version",
    "event",
    "vehicle_context",
    "perception_logic",
    "can_bus_telemetry",
    "detection_logic",
    "simulation",
}
ALLOWED_VEHICLES = {"EV_Sedan_Alpha", "Heavy_Duty_Truck", "Autonomous_Shuttle_V2"}
ALLOWED_DRIVE_MODES = {"autonomous", "autopilot_assisted", "manual_override"}
ALLOWED_FAILURE_CLASSES = {"Perception_Hallucination", "Sensor_Fusion_Conflict", "Mechanical_Latency_Failure"}
ALLOWED_SAFETY_CRITICALITY = {"low", "medium", "high", "critical"}
ALLOWED_OUTCOMES = {"collision_avoided", "emergency_braking_engaged", "near_miss", "minor_impact", "catastrophic_failure"}
ALLOWED_SENSORS = {"LiDAR_Front", "Camera_Left_30", "Radar_Long_Range", "Ultrasonic_Rear"}
ALLOWED_BUSES = {"CAN_0", "CAN_1", "ETH_INTERNAL"}
ALLOWED_CHAOS = {"Blinding_Glare", "Sensor_Ghosting", "Black_Ice", "Intermittent_CAN_Bus_Error"}
GENERATED_FILES = [
    "manifest.json",
    "README.md",
    "synthetic_data_statement.md",
    "data_dictionary.csv",
    "validation_report.md",
    "license.md",
]


def sima_data_root() -> Path:
    return Path(__file__).resolve().parents[2]


def _load_legacy_module(root: Path):
    script_path = root / "engines" / "dataset_engines" / "generate_automotive_seed.py"
    spec = importlib.util.spec_from_file_location("_solstice_automotive_seed_legacy_generator", script_path)
    if spec is None or spec.loader is None:
        raise RuntimeError(f"unable to load legacy Automotive Seed generator: {script_path}")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


class SolsticeAutomotiveSeedGenerator:
    """Standard wrapper around the Hyperion Drive automotive telemetry generator."""

    generator_id = "automotive-seed"
    domain = "robotics_physical_systems"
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
                    "description": "Package directory to create. Defaults to generated_packages/automotive_seed.",
                },
                "count": {
                    "type": "integer",
                    "minimum": 1,
                    "maximum": 1000000,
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
            },
        }

    def design(self, prompt: str, context: JsonDict | None = None) -> DatasetSpec:
        metadata = {"prompt": prompt}
        if context:
            metadata["context"] = context

        return DatasetSpec(
            dataset_id="automotive-seed",
            domain=self.domain,
            use_case="ADAS edge-case testing, vehicle telemetry analysis, safety-agent evaluation, and perception failure simulation.",
            description=(
                "A synthetic automotive telemetry environment with vehicle context, CAN-bus signal streams, "
                "perception logic failure chains, anomaly signatures, and safety outcome labels."
            ),
            entities=[
                EntitySpec("event", "Synthetic automotive safety event.", id_field="event.id"),
                EntitySpec("vehicle", "Vehicle model and VIN context.", id_field="vehicle_context.vin"),
                EntitySpec("can_bus_step", "Ordered CAN-bus telemetry observation."),
                EntitySpec("perception_failure", "Causal logic chain for ADAS failure class."),
            ],
            tables=[
                TableSpec(
                    name="events",
                    description="One row per automotive safety finding.",
                    fields=[
                        FieldSpec("event.id", "string", "Stable synthetic event ID."),
                        FieldSpec("event.safety_criticality", "category", "Safety criticality tier."),
                        FieldSpec("event.outcome", "category", "Terminal safety outcome."),
                        FieldSpec("vehicle_context.model", "category", "Vehicle platform."),
                        FieldSpec("perception_logic.failure_class", "category", "Failure archetype."),
                        FieldSpec("can_bus_telemetry", "array", "Ordered CAN-bus telemetry."),
                    ],
                )
            ],
            scenario_mix=ScenarioMixSpec(
                normal=0.15,
                edge=0.35,
                anomaly=0.3,
                failure=0.15,
                rare_events=["Black_Ice", "Intermittent_CAN_Bus_Error", "catastrophic_failure"],
            ),
            labels=[
                LabelSpec("event.safety_criticality", "category", "Safety criticality.", sorted(ALLOWED_SAFETY_CRITICALITY)),
                LabelSpec("event.outcome", "category", "Terminal outcome.", sorted(ALLOWED_OUTCOMES)),
                LabelSpec("perception_logic.failure_class", "category", "Failure class.", sorted(ALLOWED_FAILURE_CLASSES)),
            ],
            output_formats=["jsonl"],
            validation_profile="automotive_seed_event_standard",
            metadata=metadata,
        )

    def generate(self, config: JsonDict) -> GenerationResult:
        output_dir = Path(config.get("output_dir") or self.root / "generated_packages" / "automotive_seed")
        if not output_dir.is_absolute():
            output_dir = self.root / output_dir
        output_dir.mkdir(parents=True, exist_ok=True)

        events_dir = output_dir / "events"
        events_dir.mkdir(parents=True, exist_ok=True)
        self._clear_generated_outputs(output_dir, events_dir)

        count = int(config.get("count", 10000))
        seed = int(config.get("seed", 42))
        write_jsonl = bool(config.get("write_jsonl", True))
        if count < 1:
            raise ValueError("count must be at least 1")
        if not write_jsonl:
            raise ValueError("Automotive Seed requires JSONL output")

        legacy = _load_legacy_module(self.root)
        legacy.random.seed(seed)
        random.seed(seed)
        base_time = datetime(2026, 4, 12, 12, 0, 0)

        jsonl_path = events_dir / "automotive_seed.jsonl"
        with jsonl_path.open("w", encoding="utf-8") as handle:
            for index in range(count):
                record = legacy.generate_automotive_finding(index, base_time)
                handle.write(json.dumps(record) + "\n")

        summary = {"records_written": count, "seed": seed, "jsonl": write_jsonl}
        self._write_package_docs(output_dir, count, seed, summary)
        validation = self.validate(output_dir)
        self._write_validation_report(output_dir, validation)

        return GenerationResult(
            generator_id=self.generator_id,
            package_path=output_dir,
            manifest_path=output_dir / "manifest.json",
            data_paths=[jsonl_path],
            row_count=count,
            metadata={
                "count": count,
                "seed": seed,
                "write_jsonl": write_jsonl,
                "validation_valid": validation.valid,
                "generation_summary": summary,
            },
        )

    def validate(self, package_path: str | Path) -> ValidationReport:
        package = Path(package_path)
        events_dir = package / "events"
        issues: list[JsonDict] = []
        metrics: JsonDict = {
            "rows": {},
            "vehicle_models": {},
            "failure_classes": {},
            "outcomes": {},
            "safety_criticality": {},
            "chaos_profiles": {},
        }

        jsonl_path = events_dir / "automotive_seed.jsonl"
        if not events_dir.exists():
            issues.append({"severity": "high", "table": "events", "message": "missing events directory"})
        elif jsonl_path.exists():
            rows = self._read_jsonl(jsonl_path, issues)
            metrics["rows"]["jsonl"] = len(rows)
            self._validate_event_rows(rows, issues, metrics)
        else:
            issues.append({"severity": "high", "table": "events", "message": "missing events/automotive_seed.jsonl"})

        if not metrics["rows"].get("jsonl"):
            issues.append({"severity": "high", "table": "events", "message": "no event rows found"})

        return ValidationReport(valid=not any(issue["severity"] == "high" for issue in issues), issues=issues, metrics=metrics)

    def export(self, package_path: str | Path, format: str) -> ExportResult:
        if format != "jsonl":
            raise ValueError("Automotive Seed wrapper supports jsonl exports only")
        package = Path(package_path)
        return ExportResult(format="jsonl", output_path=package / "events" / "automotive_seed.jsonl", metadata={"generator_id": self.generator_id})

    @staticmethod
    def _clear_generated_outputs(package: Path, events_dir: Path) -> None:
        for filename in GENERATED_FILES:
            path = package / filename
            if path.exists() and path.is_file():
                path.unlink()
        for path in events_dir.glob("*.jsonl"):
            path.unlink()

    def _write_package_docs(self, package: Path, count: int, seed: int, summary: JsonDict) -> None:
        for folder in ("exports", "notebooks", "sdk", "sales"):
            (package / folder).mkdir(exist_ok=True)

        manifest = {
            "package_id": "automotive-seed-pack",
            "title": "Hyperion Drive Automotive Seed",
            "generator_id": self.generator_id,
            "generator_version": self.version,
            "synthetic": True,
            "events": {
                "jsonl": "events/automotive_seed.jsonl",
            },
            "config": {
                "count": count,
                "seed": seed,
                "write_jsonl": True,
            },
            "generation_summary": summary,
        }
        (package / "manifest.json").write_text(json.dumps(manifest, indent=2) + "\n", encoding="utf-8")

        readme = f"""# Hyperion Drive Automotive Seed

Synthetic ADAS and vehicle telemetry records for perception failure analysis, CAN-bus signal reasoning, safety-agent evaluation, and edge-case simulation.

## Contents

- `events/automotive_seed.jsonl`
- `data_dictionary.csv`
- `validation_report.md`
- `synthetic_data_statement.md`

## Generation Config

- Requested events: {count}
- Seed: {seed}
- JSONL: True

## Event Shape

Each event includes safety outcome labels, vehicle context, perception failure chain, ordered CAN-bus telemetry, anomaly signature, and synthetic simulation metadata.
"""
        (package / "README.md").write_text(readme, encoding="utf-8")

        statement = (
            "Solstice datasets are synthetic and generated for AI development, testing, "
            "simulation, analytics, and product demonstration. Automotive Seed does not contain "
            "real vehicle telemetry, real VINs, real crash records, real driver behavior, or "
            "proprietary ADAS fleet data.\n"
        )
        (package / "synthetic_data_statement.md").write_text("# Synthetic Data Statement\n\n" + statement, encoding="utf-8")
        (package / "license.md").write_text("# License\n\nDefault license: commercial terms or project-specific license.\n", encoding="utf-8")
        self._write_data_dictionary(package)

    def _write_data_dictionary(self, package: Path) -> None:
        rows = [
            ("event.id", "string", "Synthetic event identifier."),
            ("event.trace_id", "string", "Synthetic trace identifier."),
            ("event.timestamp", "datetime", "Event timestamp."),
            ("event.safety_criticality", "category", "Safety criticality tier."),
            ("event.outcome", "category", "Terminal safety outcome."),
            ("vehicle_context.model", "category", "Vehicle platform."),
            ("vehicle_context.vin", "string", "Synthetic VIN-like vehicle identifier."),
            ("vehicle_context.drive_mode", "category", "Driving control mode."),
            ("perception_logic.failure_class", "category", "Failure archetype."),
            ("perception_logic.causal_chain", "array", "Ordered causal steps."),
            ("perception_logic.reaction_time_ms", "integer", "Synthetic reaction time."),
            ("can_bus_telemetry", "array", "Ordered CAN-bus telemetry entries."),
            ("can_bus_telemetry.signals.wheel_speed_kph", "float", "Wheel speed signal."),
            ("can_bus_telemetry.signals.brake_pedal_pos", "float", "Brake pedal position."),
            ("can_bus_telemetry.signals.camera_confidence_pct", "integer", "Camera confidence."),
            ("can_bus_telemetry.signals.lidar_noise_pct", "integer", "LiDAR noise percentage."),
            ("can_bus_telemetry.signals.radar_distance_m", "float", "Radar distance."),
            ("detection_logic.anomaly_score", "float", "Synthetic anomaly score."),
            ("simulation.chaos_profile", "category", "Injected chaos profile."),
        ]
        with (package / "data_dictionary.csv").open("w", encoding="utf-8", newline="") as handle:
            writer = csv.writer(handle)
            writer.writerow(["field", "type", "description"])
            writer.writerows(rows)

    def _write_validation_report(self, package: Path, report: ValidationReport) -> None:
        lines = ["# Validation Report", "", f"Valid: {report.valid}", "", "## Metrics", ""]
        for key, value in report.metrics.get("rows", {}).items():
            lines.append(f"- {key}: {value} rows")
        for key, value in report.metrics.get("vehicle_models", {}).items():
            lines.append(f"- vehicle_model={key}: {value}")
        for key, value in report.metrics.get("failure_classes", {}).items():
            lines.append(f"- failure_class={key}: {value}")
        for key, value in report.metrics.get("outcomes", {}).items():
            lines.append(f"- outcome={key}: {value}")
        for key, value in report.metrics.get("safety_criticality", {}).items():
            lines.append(f"- safety_criticality={key}: {value}")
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
            vehicle = row.get("vehicle_context") or {}
            perception = row.get("perception_logic") or {}
            telemetry = row.get("can_bus_telemetry") or []
            detection = row.get("detection_logic") or {}
            simulation = row.get("simulation") or {}

            self._validate_identity(event, event_ids, trace_ids, row_index, issues)
            self._validate_labels(event, vehicle, perception, simulation, row_index, issues, metrics)
            self._validate_telemetry(telemetry, vehicle.get("vin"), row_index, issues)

            anomaly_score = detection.get("anomaly_score")
            if not isinstance(anomaly_score, (int, float)) or not 0.0 <= float(anomaly_score) <= 1.0:
                issues.append({"severity": "high", "table": "events", "row": row_index, "message": "detection_logic.anomaly_score must be between 0 and 1"})
            if simulation.get("synthetic") is not True:
                issues.append({"severity": "high", "table": "events", "row": row_index, "message": "simulation.synthetic must be true"})

    @staticmethod
    def _validate_identity(event: JsonDict, event_ids: set[str], trace_ids: set[str], row_index: int, issues: list[JsonDict]) -> None:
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
    def _validate_labels(
        event: JsonDict,
        vehicle: JsonDict,
        perception: JsonDict,
        simulation: JsonDict,
        row_index: int,
        issues: list[JsonDict],
        metrics: JsonDict,
    ) -> None:
        safety = event.get("safety_criticality")
        outcome = event.get("outcome")
        confidence = event.get("confidence")
        model = vehicle.get("model")
        drive_mode = vehicle.get("drive_mode")
        failure_class = perception.get("failure_class")
        chaos = simulation.get("chaos_profile")

        if safety not in ALLOWED_SAFETY_CRITICALITY:
            issues.append({"severity": "high", "table": "events", "row": row_index, "message": "invalid event.safety_criticality"})
        if outcome not in ALLOWED_OUTCOMES:
            issues.append({"severity": "high", "table": "events", "row": row_index, "message": "invalid event.outcome"})
        if not isinstance(confidence, (int, float)) or not 0.0 <= float(confidence) <= 1.0:
            issues.append({"severity": "high", "table": "events", "row": row_index, "message": "event.confidence must be between 0 and 1"})
        if model not in ALLOWED_VEHICLES:
            issues.append({"severity": "high", "table": "events", "row": row_index, "message": "invalid vehicle_context.model"})
        if drive_mode not in ALLOWED_DRIVE_MODES:
            issues.append({"severity": "high", "table": "events", "row": row_index, "message": "invalid vehicle_context.drive_mode"})
        if failure_class not in ALLOWED_FAILURE_CLASSES:
            issues.append({"severity": "high", "table": "events", "row": row_index, "message": "invalid perception_logic.failure_class"})
        if chaos not in ALLOWED_CHAOS:
            issues.append({"severity": "high", "table": "events", "row": row_index, "message": "invalid simulation.chaos_profile"})

        causal_chain = perception.get("causal_chain")
        if not isinstance(causal_chain, list) or not causal_chain:
            issues.append({"severity": "high", "table": "events", "row": row_index, "message": "empty perception_logic.causal_chain"})

        if model:
            metrics["vehicle_models"][model] = metrics["vehicle_models"].get(model, 0) + 1
        if failure_class:
            metrics["failure_classes"][failure_class] = metrics["failure_classes"].get(failure_class, 0) + 1
        if outcome:
            metrics["outcomes"][outcome] = metrics["outcomes"].get(outcome, 0) + 1
        if safety:
            metrics["safety_criticality"][safety] = metrics["safety_criticality"].get(safety, 0) + 1
        if chaos:
            metrics["chaos_profiles"][chaos] = metrics["chaos_profiles"].get(chaos, 0) + 1

    @staticmethod
    def _validate_telemetry(telemetry: list[JsonDict], vin: str | None, row_index: int, issues: list[JsonDict]) -> None:
        if not isinstance(telemetry, list) or not telemetry:
            issues.append({"severity": "high", "table": "events", "row": row_index, "message": "empty can_bus_telemetry"})
            return

        timestamps = [step.get("timestamp") for step in telemetry if isinstance(step, dict)]
        if timestamps != sorted(timestamps):
            issues.append({"severity": "high", "table": "events", "row": row_index, "message": "can_bus_telemetry timestamps are not sorted"})

        for step_index, step in enumerate(telemetry, start=1):
            if not isinstance(step, dict):
                issues.append({"severity": "high", "table": "events", "row": row_index, "message": f"telemetry step {step_index} is not an object"})
                continue
            if vin and step.get("vin") != vin:
                issues.append({"severity": "high", "table": "events", "row": row_index, "message": f"telemetry step {step_index} VIN mismatch"})
            if not step.get("event_name"):
                issues.append({"severity": "high", "table": "events", "row": row_index, "message": f"telemetry step {step_index} missing event_name"})
            if step.get("sensor_source") not in ALLOWED_SENSORS:
                issues.append({"severity": "high", "table": "events", "row": row_index, "message": f"telemetry step {step_index} invalid sensor_source"})
            if step.get("bus_id") not in ALLOWED_BUSES:
                issues.append({"severity": "high", "table": "events", "row": row_index, "message": f"telemetry step {step_index} invalid bus_id"})
            signals = step.get("signals")
            if not isinstance(signals, dict):
                issues.append({"severity": "high", "table": "events", "row": row_index, "message": f"telemetry step {step_index} missing signals"})
                continue
            _validate_signal_bounds(signals, row_index, step_index, issues)


def _validate_signal_bounds(signals: JsonDict, row_index: int, step_index: int, issues: list[JsonDict]) -> None:
    bounds = {
        "wheel_speed_kph": (0.0, 130.0),
        "brake_pedal_pos": (0.0, 100.0),
        "steering_angle_deg": (-25.0, 25.0),
        "sensor_health_pct": (50.0, 100.0),
        "camera_confidence_pct": (0.0, 100.0),
        "lidar_noise_pct": (0.0, 100.0),
        "radar_distance_m": (0.0, 220.0),
        "brake_pressure_bar": (20.0, 140.0),
        "traction_slip_pct": (0.0, 35.0),
    }
    for field_name, (lower, upper) in bounds.items():
        value = signals.get(field_name)
        if not isinstance(value, (int, float)) or not lower <= float(value) <= upper:
            issues.append(
                {
                    "severity": "high",
                    "table": "events",
                    "row": row_index,
                    "message": f"telemetry step {step_index} {field_name} out of bounds",
                }
            )
