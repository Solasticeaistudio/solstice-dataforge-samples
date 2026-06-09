"""DataForge contracts and registry helpers for SIMA data generators."""

from .contracts import (
    DatasetSpec,
    EntitySpec,
    ExportResult,
    FieldSpec,
    GenerationResult,
    GeneratorManifest,
    LabelSpec,
    RelationshipSpec,
    ScenarioMixSpec,
    SolsticeGenerator,
    TableSpec,
    ValidationReport,
)
from .registry import GeneratorRegistry, load_default_registry
from .jobs import DataForgeJobStore, default_jobs_path
from .package_validator import catalog_dataforge_packages, score_dataforge_package, validate_dataforge_package
from .doctor import run_dataforge_doctor
from .generators import (
    SolsticeAestreaArcTGenerator,
    SolsticeAutomotiveSeedGenerator,
    SolsticeFrontierMultiverseGenerator,
    SolsticeFrontierRoboticsGenerator,
    SolsticeNemesisCyberGenerator,
    SolsticeSaaSGrowthGenerator,
    build_generator,
)

__all__ = [
    "DatasetSpec",
    "DataForgeJobStore",
    "EntitySpec",
    "ExportResult",
    "FieldSpec",
    "GenerationResult",
    "GeneratorManifest",
    "GeneratorRegistry",
    "LabelSpec",
    "RelationshipSpec",
    "run_dataforge_doctor",
    "ScenarioMixSpec",
    "SolsticeGenerator",
    "SolsticeAestreaArcTGenerator",
    "SolsticeAutomotiveSeedGenerator",
    "SolsticeFrontierMultiverseGenerator",
    "SolsticeFrontierRoboticsGenerator",
    "SolsticeNemesisCyberGenerator",
    "SolsticeSaaSGrowthGenerator",
    "TableSpec",
    "ValidationReport",
    "build_generator",
    "catalog_dataforge_packages",
    "default_jobs_path",
    "load_default_registry",
    "score_dataforge_package",
    "validate_dataforge_package",
]
