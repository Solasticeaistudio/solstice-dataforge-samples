"""Standardized DataForge generator wrappers."""

from __future__ import annotations

import importlib
from pathlib import Path
from typing import Any

from .aestrea_arc_t import SolsticeAestreaArcTGenerator
from .automotive_seed import SolsticeAutomotiveSeedGenerator
from .frontier_multiverse import SolsticeFrontierMultiverseGenerator
from .frontier_robotics import SolsticeFrontierRoboticsGenerator
from .nemesis_cyber import SolsticeNemesisCyberGenerator
from .saas_growth import SolsticeSaaSGrowthGenerator


def build_generator(generator_entry: dict[str, Any], root: str | Path | None = None):
    """Instantiate the standardized wrapper declared by a registry entry."""

    wrapper_path = generator_entry.get("wrapper")
    if not wrapper_path:
        generator_id = generator_entry.get("generator_id", "<unknown>")
        raise ValueError(f"generator has no standardized wrapper yet: {generator_id}")

    module_name, class_name = str(wrapper_path).rsplit(".", 1)
    module = importlib.import_module(module_name)
    wrapper_cls = getattr(module, class_name)
    return wrapper_cls(root=root)


__all__ = [
    "SolsticeAestreaArcTGenerator",
    "SolsticeAutomotiveSeedGenerator",
    "SolsticeFrontierMultiverseGenerator",
    "SolsticeFrontierRoboticsGenerator",
    "SolsticeNemesisCyberGenerator",
    "SolsticeSaaSGrowthGenerator",
    "build_generator",
]
