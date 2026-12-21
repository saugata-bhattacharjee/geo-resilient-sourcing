"""Small helpers that turn optimiser results into tables a reader can follow."""

from __future__ import annotations

import numpy as np
import pandas as pd

LEVEL_OF_VIEW = {"A": "low", "B": "base", "C": "high"}  # shortage cost per view (cost_inputs.yaml)


def as_mix(codes: list[str], weights: np.ndarray) -> dict[str, float]:
    return {c: float(w) for c, w in zip(codes, weights, strict=True)}


def mix_change(
    codes: list[str], names: dict[str, str], current: dict[str, float], best: dict[str, float]
) -> pd.DataFrame:
    """Share per region now and in the chosen mix, and the change in percentage points."""
    rows = []
    for c in codes:
        now, new = current.get(c, 0.0), best.get(c, 0.0)
        rows.append(
            {
                "Region": names[c],
                "Now": now,
                "Chosen mix": new,
                "Change (points)": (new - now) * 100,
            }
        )
    return pd.DataFrame(rows)


def compare(summary: pd.DataFrame, reference: str, chosen: str) -> dict[str, float]:
    """Relative change of the chosen mix against the reference, for the headline numbers."""
    ref = summary.set_index("portfolio").loc[reference]
    new = summary.set_index("portfolio").loc[chosen]
    return {
        "expected_cost": new["expected_cost"] / ref["expected_cost"] - 1,
        "cvar": new["cvar"] / ref["cvar"] - 1,
        "p_shortage_points": (new["p_shortage"] - ref["p_shortage"]) * 100,
    }
