"""DataForge wrapper for the Frontier Robotics task-execution generator."""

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

SCHEMA_VERSION = "1.0.0-frontier-robotics"
REQUIRED_TOP_LEVEL = {
    "schema_version",
    "episode",
    "robot",
    "environment",
    "instruction",
    "trajectory",
    "counterfactuals",
    "agent_reasoning",
    "metrics",
    "delta_runtime",
    "simulation",
}
ALLOWED_SPLITS = {"train", "validation", "test"}
ALLOWED_DIFFICULTIES = {"easy", "medium", "hard"}
ALLOWED_TASK_FAMILIES = {"pick_place", "drawer_manipulation", "insertion", "deformable_manipulation"}
ALLOWED_ROBOT_PLATFORMS = {"franka_panda", "ur5e_mobile", "aloha_bimanual"}
GENERATED_FILES = [
    "frontier_robotics_dataset.jsonl",
    "frontier_robotics_dataset.parquet",
    "audit_report.json",
    "manifest.json",
    "frontier_source_manifest.json",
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
    script_path = root / "engines" / "dataset_engines" / "generate_frontier_robotics_dataset.py"
    spec = importlib.util.spec_from_file_location("_solstice_frontier_robotics_legacy_generator", script_path)
    if spec is None or spec.loader is None:
        raise RuntimeError(f"unable to load legacy Frontier Robotics generator: {script_path}")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


class SolsticeFrontierRoboticsGenerator:
    """Standard wrapper around the Frontier Robotics embodied-agent generator."""

    generator_id = "frontier-robotics"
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
                    "description": "Package directory to create. Defaults to generated_packages/frontier_robotics.",
                },
                "count": {
                    "type": "integer",
                    "minimum": 1,
                    "maximum": 250000,
                    "default": 1000,
                },
                "seed": {
                    "type": "integer",
                    "default": 42,
                },
                "write_jsonl": {
                    "type": "boolean",
                    "default": True,
                    "description": "Frontier Robotics always emits JSONL; false is rejected.",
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
            dataset_id="frontier-robotics",
            domain=self.domain,
            use_case="Embodied-agent evaluation, robotics task execution, recovery planning, and physical-world reasoning.",
            description=(
                "A synthetic robotics operating environment with task episodes, robot context, "
                "trajectory telemetry, counterfactual plans, reasoning traces, and outcome labels."
            ),
            entities=[
                EntitySpec("episode", "Synthetic task episode.", id_field="episode.episode_id"),
                EntitySpec("robot", "Robot platform and sensor profile.", id_field="robot.platform"),
                EntitySpec("trajectory_step", "Step-level observation, action, reward, and label telemetry."),
                EntitySpec("counterfactual_plan", "Alternative branch considered by the planner."),
            ],
            tables=[
                TableSpec(
                    name="episodes",
                    description="One row per robot task episode.",
                    fields=[
                        FieldSpec("episode.episode_id", "string", "Stable synthetic episode ID."),
                        FieldSpec("episode.trace_id", "string", "Reasoning trace ID."),
                        FieldSpec("episode.task_family", "category", "Robotics task family."),
                        FieldSpec("robot.platform", "category", "Robot platform."),
                        FieldSpec("metrics.success", "boolean", "Terminal task success label."),
                        FieldSpec("trajectory", "array", "Ordered step-level telemetry."),
                    ],
                )
            ],
            scenario_mix=ScenarioMixSpec(
                normal=0.3,
                edge=0.25,
                anomaly=0.15,
                failure=0.25,
                rare_events=["collision_guard", "slip_detected", "misalignment", "timeout"],
            ),
            labels=[
                LabelSpec("episode.task_family", "category", "Task family.", sorted(ALLOWED_TASK_FAMILIES)),
                LabelSpec("robot.platform", "category", "Robot platform.", sorted(ALLOWED_ROBOT_PLATFORMS)),
                LabelSpec("metrics.success", "boolean", "Terminal outcome.", [True, False]),
            ],
            output_formats=["jsonl", "parquet"],
            validation_profile="frontier_robotics_episode_standard",
            metadata=metadata,
        )

    def generate(self, config: JsonDict) -> GenerationResult:
        output_dir = Path(config.get("output_dir") or self.root / "generated_packages" / "frontier_robotics")
        if not output_dir.is_absolute():
            output_dir = self.root / output_dir
        output_dir.mkdir(parents=True, exist_ok=True)
        self._clear_generated_outputs(output_dir)

        count = int(config.get("count", 1000))
        seed = int(config.get("seed", 42))
        write_jsonl = bool(config.get("write_jsonl", True))
        write_parquet = bool(config.get("write_parquet", True))
        if count < 1:
            raise ValueError("count must be at least 1")
        if not write_jsonl:
            raise ValueError("Frontier Robotics requires JSONL output")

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

        jsonl_path = output_dir / "frontier_robotics_dataset.jsonl"
        parquet_path = output_dir / "frontier_robotics_dataset.parquet"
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
            "splits": {},
            "task_families": {},
            "robot_platforms": {},
            "outcomes": {},
        }

        jsonl_path = package / "frontier_robotics_dataset.jsonl"
        jsonl_rows = []
        if jsonl_path.exists():
            jsonl_rows = self._read_jsonl(jsonl_path, issues)
            metrics["rows"]["jsonl"] = len(jsonl_rows)
            self._validate_episode_rows(jsonl_rows, issues, metrics)
        else:
            issues.append({"severity": "high", "table": "episodes", "message": "missing frontier_robotics_dataset.jsonl"})

        parquet_path = package / "frontier_robotics_dataset.parquet"
        if parquet_path.exists():
            parquet_rows = self._count_parquet_rows(parquet_path, issues)
            metrics["rows"]["parquet"] = parquet_rows
            if jsonl_rows and parquet_rows != len(jsonl_rows):
                issues.append(
                    {
                        "severity": "high",
                        "table": "episodes",
                        "message": f"JSONL rows ({len(jsonl_rows)}) do not match Parquet rows ({parquet_rows})",
                    }
                )

        if not jsonl_rows:
            issues.append({"severity": "high", "table": "episodes", "message": "no episode rows found"})

        return ValidationReport(valid=not any(issue["severity"] == "high" for issue in issues), issues=issues, metrics=metrics)

    def export(self, package_path: str | Path, format: str) -> ExportResult:
        package = Path(package_path)
        if format == "jsonl":
            output_path = package / "frontier_robotics_dataset.jsonl"
        elif format == "parquet":
            output_path = package / "frontier_robotics_dataset.parquet"
        else:
            raise ValueError("Frontier Robotics wrapper supports jsonl and parquet exports")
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
        (package / "frontier_source_manifest.json").write_text(
            json.dumps(source_manifest, indent=2) + "\n",
            encoding="utf-8",
        )

        jsonl_path = package / "frontier_robotics_dataset.jsonl"
        parquet_path = package / "frontier_robotics_dataset.parquet"
        manifest = {
            "package_id": "frontier-robotics-pack",
            "title": "Frontier Robotics Task Execution",
            "generator_id": self.generator_id,
            "generator_version": self.version,
            "synthetic": True,
            "episodes": {
                "jsonl": "frontier_robotics_dataset.jsonl" if jsonl_path.exists() else None,
                "parquet": "frontier_robotics_dataset.parquet" if parquet_path.exists() else None,
            },
            "quality_artifacts": {
                "audit_report": "audit_report.json",
                "flight_recorder": "flight_recorder.json",
                "source_manifest": "frontier_source_manifest.json",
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

        readme = f"""# Frontier Robotics Task Execution

Synthetic embodied-agent task episodes for robotics evaluation, task planning, manipulation recovery, counterfactual reasoning, and physical-system demos.

## Contents

- `frontier_robotics_dataset.jsonl`
- `frontier_robotics_dataset.parquet` when Parquet output is enabled and available
- `audit_report.json`
- `frontier_source_manifest.json`
- `DATASET_CARD.md`
- `SCHEMA.md`
- `PRIMARY_USE_CASES.md`
- `data_dictionary.csv`
- `validation_report.md`
- `synthetic_data_statement.md`

## Generation Config

- Requested episodes: {count}
- Seed: {seed}
- JSONL: {write_jsonl}
- Parquet requested: {write_parquet}

## Episode Shape

Each episode includes robot profile, environment context, natural-language instruction, ordered trajectory steps, counterfactual planner branches, agent reasoning metadata, terminal metrics, and SIMA delta-runtime telemetry.
"""
        (package / "README.md").write_text(readme, encoding="utf-8")

        statement = (
            "Solstice datasets are synthetic and generated for AI development, testing, "
            "simulation, analytics, and product demonstration. Frontier Robotics episodes do not "
            "contain real robot logs, real facility telemetry, real operator activity, or "
            "proprietary robotics fleet records.\n"
        )
        (package / "synthetic_data_statement.md").write_text("# Synthetic Data Statement\n\n" + statement, encoding="utf-8")
        (package / "license.md").write_text("# License\n\nDefault license: commercial terms or project-specific license.\n", encoding="utf-8")
        self._write_data_dictionary(package)

    def _write_data_dictionary(self, package: Path) -> None:
        rows = [
            ("episode.episode_id", "string", "Synthetic episode identifier."),
            ("episode.trace_id", "string", "Reasoning trace identifier."),
            ("episode.timestamp", "datetime", "Synthetic episode timestamp."),
            ("episode.split", "category", "Dataset split."),
            ("episode.task_family", "category", "Robotics task family."),
            ("episode.task_name", "category", "Concrete task name."),
            ("episode.difficulty", "category", "Difficulty tier."),
            ("episode.success", "boolean", "Terminal success label."),
            ("robot.platform", "category", "Robot platform."),
            ("robot.embodiment", "category", "Robot embodiment class."),
            ("robot.sensors", "array", "Available sensor modalities."),
            ("environment.scene", "category", "Synthetic scene."),
            ("instruction.language", "string", "Natural-language task instruction."),
            ("trajectory", "array", "Ordered step telemetry with observation, action, reward, labels, and done state."),
            ("counterfactuals", "array", "Alternative planner branches with rewards."),
            ("agent_reasoning.phenotype", "category", "Reasoning phenotype selected for the episode."),
            ("metrics.success", "boolean", "Terminal task success label."),
            ("metrics.episode_length", "integer", "Number of trajectory steps."),
            ("metrics.path_efficiency", "float", "Modeled path-efficiency score."),
            ("metrics.failure_reason", "category", "Failure mode when unsuccessful."),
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
        for key, value in report.metrics.get("splits", {}).items():
            lines.append(f"- split={key}: {value}")
        for key, value in report.metrics.get("task_families", {}).items():
            lines.append(f"- task_family={key}: {value}")
        for key, value in report.metrics.get("robot_platforms", {}).items():
            lines.append(f"- robot_platform={key}: {value}")
        for key, value in report.metrics.get("outcomes", {}).items():
            lines.append(f"- outcome={key}: {value}")
        lines.extend(["", "## Issues", ""])
        if report.issues:
            for issue in report.issues:
                lines.append(f"- [{issue['severity']}] {issue.get('table', 'episodes')}: {issue['message']}")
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
                    issues.append({"severity": "high", "table": "episodes", "row": line_number, "message": f"invalid JSONL: {exc}"})
        return rows

    def _validate_episode_rows(self, rows: list[JsonDict], issues: list[JsonDict], metrics: JsonDict) -> None:
        episode_ids: set[str] = set()
        trace_ids: set[str] = set()
        for row_index, row in enumerate(rows, start=1):
            missing = REQUIRED_TOP_LEVEL - row.keys()
            for field_name in sorted(missing):
                issues.append({"severity": "high", "table": "episodes", "row": row_index, "message": f"missing field: {field_name}"})

            if row.get("schema_version") != SCHEMA_VERSION:
                issues.append({"severity": "high", "table": "episodes", "row": row_index, "message": "invalid schema_version"})

            episode = row.get("episode") or {}
            robot = row.get("robot") or {}
            trajectory = row.get("trajectory") or []
            counterfactuals = row.get("counterfactuals") or []
            reasoning = row.get("agent_reasoning") or {}
            episode_metrics = row.get("metrics") or {}
            simulation = row.get("simulation") or {}

            self._validate_episode_identity(episode, episode_ids, trace_ids, row_index, issues)
            self._validate_categorical_fields(episode, robot, row_index, issues, metrics)
            self._validate_trajectory(trajectory, episode_metrics, row_index, issues)
            self._validate_counterfactuals(counterfactuals, row_index, issues)

            if episode.get("success") != episode_metrics.get("success"):
                issues.append({"severity": "high", "table": "episodes", "row": row_index, "message": "episode success does not match metrics success"})
            if simulation.get("synthetic") is not True:
                issues.append({"severity": "high", "table": "episodes", "row": row_index, "message": "simulation.synthetic must be true"})
            if not reasoning.get("selected_plan"):
                issues.append({"severity": "high", "table": "episodes", "row": row_index, "message": "empty selected_plan"})
            if not reasoning.get("reasoning_trace_id"):
                issues.append({"severity": "high", "table": "episodes", "row": row_index, "message": "missing reasoning_trace_id"})

            outcome = "success" if bool(episode.get("success")) else "failure"
            metrics["outcomes"][outcome] = metrics["outcomes"].get(outcome, 0) + 1

    @staticmethod
    def _validate_episode_identity(
        episode: JsonDict,
        episode_ids: set[str],
        trace_ids: set[str],
        row_index: int,
        issues: list[JsonDict],
    ) -> None:
        episode_id = episode.get("episode_id")
        trace_id = episode.get("trace_id")
        if not episode_id:
            issues.append({"severity": "high", "table": "episodes", "row": row_index, "message": "missing episode.episode_id"})
        elif episode_id in episode_ids:
            issues.append({"severity": "high", "table": "episodes", "row": row_index, "message": f"duplicate episode_id: {episode_id}"})
        else:
            episode_ids.add(str(episode_id))

        if not trace_id:
            issues.append({"severity": "high", "table": "episodes", "row": row_index, "message": "missing episode.trace_id"})
        elif trace_id in trace_ids:
            issues.append({"severity": "high", "table": "episodes", "row": row_index, "message": f"duplicate trace_id: {trace_id}"})
        else:
            trace_ids.add(str(trace_id))

    @staticmethod
    def _validate_categorical_fields(
        episode: JsonDict,
        robot: JsonDict,
        row_index: int,
        issues: list[JsonDict],
        metrics: JsonDict,
    ) -> None:
        split = episode.get("split")
        task_family = episode.get("task_family")
        difficulty = episode.get("difficulty")
        platform = robot.get("platform")
        sensors = robot.get("sensors")
        dof = robot.get("dof")

        if split not in ALLOWED_SPLITS:
            issues.append({"severity": "high", "table": "episodes", "row": row_index, "message": "invalid episode.split"})
        if task_family not in ALLOWED_TASK_FAMILIES:
            issues.append({"severity": "high", "table": "episodes", "row": row_index, "message": "invalid episode.task_family"})
        if difficulty not in ALLOWED_DIFFICULTIES:
            issues.append({"severity": "high", "table": "episodes", "row": row_index, "message": "invalid episode.difficulty"})
        if platform not in ALLOWED_ROBOT_PLATFORMS:
            issues.append({"severity": "high", "table": "episodes", "row": row_index, "message": "invalid robot.platform"})
        if not isinstance(sensors, list) or not sensors:
            issues.append({"severity": "high", "table": "episodes", "row": row_index, "message": "robot.sensors must be a non-empty list"})
        if not isinstance(dof, int) or dof <= 0:
            issues.append({"severity": "high", "table": "episodes", "row": row_index, "message": "robot.dof must be a positive integer"})

        if split:
            metrics["splits"][split] = metrics["splits"].get(split, 0) + 1
        if task_family:
            metrics["task_families"][task_family] = metrics["task_families"].get(task_family, 0) + 1
        if platform:
            metrics["robot_platforms"][platform] = metrics["robot_platforms"].get(platform, 0) + 1

    @staticmethod
    def _validate_trajectory(
        trajectory: list[JsonDict],
        episode_metrics: JsonDict,
        row_index: int,
        issues: list[JsonDict],
    ) -> None:
        if not isinstance(trajectory, list) or not trajectory:
            issues.append({"severity": "high", "table": "episodes", "row": row_index, "message": "empty trajectory"})
            return
        expected_length = episode_metrics.get("episode_length")
        if expected_length != len(trajectory):
            issues.append({"severity": "high", "table": "episodes", "row": row_index, "message": "trajectory length does not match metrics.episode_length"})

        timestamps = [step.get("timestamp") for step in trajectory if isinstance(step, dict)]
        if timestamps != sorted(timestamps):
            issues.append({"severity": "high", "table": "episodes", "row": row_index, "message": "trajectory timestamps are not sorted"})

        for step_index, step in enumerate(trajectory, start=1):
            if not isinstance(step, dict):
                issues.append({"severity": "high", "table": "episodes", "row": row_index, "message": f"trajectory step {step_index} is not an object"})
                continue
            for field_name in ("observation", "action", "reward", "done", "labels"):
                if field_name not in step:
                    issues.append({"severity": "high", "table": "episodes", "row": row_index, "message": f"trajectory step {step_index} missing {field_name}"})

    @staticmethod
    def _validate_counterfactuals(counterfactuals: list[JsonDict], row_index: int, issues: list[JsonDict]) -> None:
        if not isinstance(counterfactuals, list) or not counterfactuals:
            issues.append({"severity": "high", "table": "episodes", "row": row_index, "message": "empty counterfactuals"})
            return
        rewards = [row.get("total_reward", 0.0) for row in counterfactuals if isinstance(row, dict)]
        if rewards != sorted(rewards, reverse=True):
            issues.append({"severity": "high", "table": "episodes", "row": row_index, "message": "counterfactuals are not sorted by total_reward"})

    @staticmethod
    def _count_parquet_rows(path: Path, issues: list[JsonDict]) -> int:
        if pq is None:
            issues.append({"severity": "medium", "table": "episodes", "message": "pyarrow not available; parquet row count skipped"})
            return 0
        try:
            return pq.ParquetFile(path).metadata.num_rows
        except Exception as exc:  # pragma: no cover - defensive against corrupt parquet
            issues.append({"severity": "high", "table": "episodes", "message": f"invalid parquet {path.name}: {exc}"})
            return 0
