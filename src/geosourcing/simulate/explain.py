"""Helpers for the teaching page "How the model works".

Nothing here changes the model. These functions take the engine's own results
apart so each step can be shown on screen: which countries were cut off in a
year, how that year's cost is built up, and how CVaR comes out of the ranked
years. The tests check that every number here matches `portfolio_costs` and
`cvar` exactly, so the demo shows the real model, not a toy copy.
"""

from __future__ import annotations

import numpy as np
import pandas as pd

from geosourcing.model import WEEKS_PER_YEAR, ModelInputs
from geosourcing.scenarios import sample_outages


def weeks_lost(F: np.ndarray, m: ModelInputs, n_rows: int = 20) -> pd.DataFrame:
    """Weeks without supply per country for the first `n_rows` years (Year 1, 2, ...)."""
    rows = np.round(F[:n_rows] * WEEKS_PER_YEAR, 1)
    return pd.DataFrame(rows, columns=m.names, index=[f"Year {i + 1}" for i in range(len(rows))])


def describe_year(F_row: np.ndarray, m: ModelInputs) -> str | None:
    """A one-line story for a year: which countries were cut off and why it may have
    happened (a bloc shock when every member of a bloc is cut off together)."""
    hit = F_row > 0
    if not hit.any():
        return None
    for b in sorted(m.blocs, key=lambda b: -int(b.mask.sum())):  # widest bloc first
        if hit[b.mask].all():
            weeks = F_row[b.mask].min() * WEEKS_PER_YEAR
            return f"{b.name}: {', '.join(np.array(m.names)[b.mask])} cut off together (at least {weeks:.0f} weeks)"
    parts = [
        f"{name} {w * WEEKS_PER_YEAR:.0f} weeks"
        for name, w in zip(m.names, F_row, strict=False)
        if w > 0
    ]
    return "Cut off: " + ", ".join(parts)


def year_breakdown(m: ModelInputs, F: np.ndarray, w: np.ndarray) -> pd.DataFrame:
    """How each year's cost is built for one portfolio `w` (shares per country)."""
    buying = m.demand * float(w @ m.unit_cost())
    lost = m.demand * (F @ w)
    covered = np.minimum(lost, m.buffer_units)
    shortfall = lost - covered
    shortage_cost = m.shortage_cost * shortfall
    return pd.DataFrame(
        {
            "buying_cost": buying,
            "chips_lost": lost,
            "covered_by_stock": covered,
            "chips_short": shortfall,
            "shortage_cost": shortage_cost,
            "total_cost": buying + shortage_cost,
        }
    )


def tail_summary(costs: np.ndarray, alpha: float = 0.95) -> dict[str, float]:
    """Average, VaR, CVaR and the plain average of the worst years, for one portfolio."""
    ranked = np.sort(costs)
    n_tail = int(round(len(ranked) * (1 - alpha)))
    var = float(np.quantile(costs, alpha, method="inverted_cdf"))
    return {
        "average": float(costs.mean()),
        "var": var,
        "n_tail": n_tail,
        "tail_average": float(ranked[-n_tail:].mean()),
        "worst": float(ranked[-1]),
    }


def find_story_seed(
    m: ModelInputs,
    n_years: int = 10_000,
    show: int = 20,
    candidates: range = range(1, 600),
) -> int:
    """A seed whose first `show` years tell a clear story for the live demo: China
    alone cut off once for at least 8 weeks, plus one other event (another country or
    a bloc shock). Falls back to any seed with a China-only cutoff."""
    cn = m.codes.index("CN") if "CN" in m.codes else 0
    fallback = None
    for seed in candidates:
        F = sample_outages(m, n_years, seed)[:show]
        hit = F > 0
        china_alone = hit[:, cn] & (hit.sum(axis=1) == 1)
        if china_alone.sum() != 1 or (F[china_alone, cn] * WEEKS_PER_YEAR).max() < 8:
            continue
        others = (hit.any(axis=1) & ~china_alone).sum()
        if others >= 1:
            return seed
        fallback = fallback or seed
    return fallback or candidates.start
