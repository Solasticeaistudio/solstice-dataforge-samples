"""Shared DataForge contracts.

These classes are intentionally small and dependency-free. They define the
objects that DataForge, generator wrappers, the future SDK, and API routes can
share before each legacy generator has been fully refactored.
"""

from __future__ import annotations

from dataclasses import asdict, dataclass, field
from pathlib import Path
from typing import Any, Protocol


JsonDict = dict[str, Any]


@dataclass(frozen=True)
class FieldSpec:
    name: str
    dtype: str
    description: str = ""
    required: bool = True
    examples: list[Any] = field(default_factory=list)
    constraints: JsonDict = field(default_factory=dict)

    def as_dict(self) -> JsonDict:
        return asdict(self)


@dataclass(frozen=True)
class EntitySpec:
    name: str
    description: str = ""
    id_field: str | None = None
    fields: list[FieldSpec] = field(default_factory=list)

    def as_dict(self) -> JsonDict:
        return asdict(self)


@dataclass(frozen=True)
class TableSpec:
    name: str
    description: str = ""
    entity: str | None = None
    fields: list[FieldSpec] = field(default_factory=list)
    row_target: int | None = None

    def as_dict(self) -> JsonDict:
        return asdict(self)


@dataclass(frozen=True)
class RelationshipSpec:
    name: str
    from_table: str
    from_field: str
    to_table: str
    to_field: str
    relationship_type: str = "many_to_one"
    required: bool = True

    def as_dict(self) -> JsonDict:
        return asdict(self)


@dataclass(frozen=True)
class ScenarioMixSpec:
    normal: float = 0.7
    edge: float = 0.15
    anomaly: float = 0.1
    failure: float = 0.05
    rare_events: list[str] = field(default_factory=list)

    def as_dict(self) -> JsonDict:
        return asdict(self)


@dataclass(frozen=True)
class LabelSpec:
    name: str
    dtype: str
    description: str = ""
    allowed_values: list[Any] = field(default_factory=list)

    def as_dict(self) -> JsonDict:
        return asdict(self)


@dataclass(frozen=True)
class DatasetSpec:
    """Formal plan for a generated dataset or synthetic operating environment."""

    dataset_id: str
    domain: str
    use_case: str
    description: str = ""
    entities: list[EntitySpec] = field(default_factory=list)
    tables: list[TableSpec] = field(default_factory=list)
    relationships: list[RelationshipSpec] = field(default_factory=list)
    scenario_mix: ScenarioMixSpec = field(default_factory=ScenarioMixSpec)
    labels: list[LabelSpec] = field(default_factory=list)
    output_formats: list[str] = field(default_factory=lambda: ["csv", "jsonl", "parquet"])
    validation_profile: str = "standard"
    metadata: JsonDict = field(default_factory=dict)

    def as_dict(self) -> JsonDict:
        return asdict(self)


@dataclass(frozen=True)
class GeneratorManifest:
    generator_id: str
    name: str
    domain: str
    version: str
    description: str
    source_path: str
    maturity: str
    supported_outputs: list[str]
    sample_prompts: list[str] = field(default_factory=list)
    capabilities: JsonDict = field(default_factory=dict)

    def as_dict(self) -> JsonDict:
        return asdict(self)


@dataclass(frozen=True)
class GenerationResult:
    generator_id: str
    package_path: Path
    manifest_path: Path | None = None
    data_paths: list[Path] = field(default_factory=list)
    row_count: int | None = None
    metadata: JsonDict = field(default_factory=dict)

    def as_dict(self) -> JsonDict:
        payload = asdict(self)
        payload["package_path"] = str(self.package_path)
        payload["manifest_path"] = str(self.manifest_path) if self.manifest_path else None
        payload["data_paths"] = [str(path) for path in self.data_paths]
        return payload


@dataclass(frozen=True)
class ValidationReport:
    valid: bool
    issues: list[JsonDict] = field(default_factory=list)
    metrics: JsonDict = field(default_factory=dict)
    report_path: Path | None = None

    def as_dict(self) -> JsonDict:
        payload = asdict(self)
        payload["report_path"] = str(self.report_path) if self.report_path else None
        return payload


@dataclass(frozen=True)
class ExportResult:
    format: str
    output_path: Path
    metadata: JsonDict = field(default_factory=dict)

    def as_dict(self) -> JsonDict:
        payload = asdict(self)
        payload["output_path"] = str(self.output_path)
        return payload


class SolsticeGenerator(Protocol):
    """Protocol every standardized generator wrapper should implement."""

    generator_id: str
    domain: str
    version: str

    def describe(self) -> GeneratorManifest:
        ...

    def config_schema(self) -> JsonDict:
        ...

    def design(self, prompt: str, context: JsonDict | None = None) -> DatasetSpec:
        ...

    def generate(self, config: JsonDict) -> GenerationResult:
        ...

    def validate(self, package_path: str | Path) -> ValidationReport:
        ...

    def export(self, package_path: str | Path, format: str) -> ExportResult:
        ...
