"""Generator registry loader for DataForge."""

from __future__ import annotations

import json
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Iterable


JsonDict = dict[str, Any]


def default_registry_path() -> Path:
    return Path(__file__).resolve().parents[1] / "registry" / "generator_registry.json"


@dataclass(frozen=True)
class GeneratorRegistry:
    """Read-only helper around `registry/generator_registry.json`."""

    path: Path
    payload: JsonDict

    @classmethod
    def load(cls, path: str | Path | None = None) -> "GeneratorRegistry":
        registry_path = Path(path) if path is not None else default_registry_path()
        with registry_path.open("r", encoding="utf-8") as handle:
            payload = json.load(handle)
        return cls(path=registry_path, payload=payload)

    @property
    def schema_version(self) -> str:
        return str(self.payload.get("schema_version", ""))

    def generators(self) -> list[JsonDict]:
        return list(self.payload.get("generators", []))

    def ids(self) -> list[str]:
        return [str(generator.get("generator_id")) for generator in self.generators()]

    def get(self, generator_id: str) -> JsonDict:
        for generator in self.generators():
            legacy_ids = generator.get("legacy_ids", [])
            if generator.get("generator_id") == generator_id or generator_id in legacy_ids:
                return generator
        raise KeyError(f"unknown generator_id: {generator_id}")

    def by_family(self, family: str) -> list[JsonDict]:
        return [generator for generator in self.generators() if generator.get("family") == family]

    def by_domain(self, domain: str) -> list[JsonDict]:
        needle = domain.lower()
        return [
            generator
            for generator in self.generators()
            if needle in [str(value).lower() for value in generator.get("domains", [])]
        ]

    def public_candidates(self) -> list[JsonDict]:
        return [
            generator
            for generator in self.generators()
            if generator.get("maturity") in {"public_sample", "candidate", "production_candidate"}
        ]

    def source_paths(self) -> Iterable[Path]:
        root = self.path.parents[1]
        for generator in self.generators():
            source_path = generator.get("source", {}).get("path")
            if source_path:
                yield root / str(source_path)


def load_default_registry() -> GeneratorRegistry:
    return GeneratorRegistry.load()
