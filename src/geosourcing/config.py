"""Load and override model assumptions."""

from __future__ import annotations

from pathlib import Path
from typing import Literal

import yaml

from geosourcing.contracts import Assumptions

ROOT = Path(__file__).resolve().parents[2]
DEFAULT_ASSUMPTIONS = ROOT / "config" / "assumptions.yaml"
DATA_DIR = ROOT / "data"

Level = Literal["base", "low", "high"]


def load_assumptions(path: str | Path = DEFAULT_ASSUMPTIONS) -> Assumptions:
    """Read the YAML file and validate it against the contracts."""
    with open(path, encoding="utf-8") as f:
        raw = yaml.safe_load(f)
    return Assumptions.model_validate(raw)


def value(param, level: Level = "base") -> float:
    """Return a parameter at the base, low or high level (falls back to base)."""
    v = getattr(param, level)
    return param.base if v is None else v
