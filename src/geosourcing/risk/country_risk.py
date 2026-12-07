"""From the Geopolitical Risk index to a yearly cutoff probability.

The GPR index (Caldara and Iacoviello, 2022) counts newspaper articles about
geopolitical tension that mention a country. It is not a probability, so the
model needs a documented rule to turn it into one.

What the first real download showed (Dec 2026). Ranking countries against EACH
OTHER (`gpr_to_probability`, version 0) gives nonsense: the United States has by
far the highest index (it is named in most conflict news as an actor), so the
rank rule made the US the riskiest supplier and Malaysia the safest. The index
measures how much a country is in the news, not how likely it is to stop
exporting chips. The rank rule is kept only so the paper can show why it fails.

Version 1 (`gpr_ratio` + `scale_probability`) compares each country with ITS
OWN history instead:

    ratio_i = average GPR over the last 12 months / average over the last 10 years
    p_i     = p_base_i * clip(ratio_i, floor, cap) ** beta

The level p_base_i stays a sourced assumption (export bans, disasters, the
Nexperia case); the index only says whether tension around that country is
above or below its normal. beta, floor and cap go through the sensitivity
analysis.
"""

from __future__ import annotations

import pandas as pd

from geosourcing.risk.exposure import EU27


def recent_gpr(gpr: pd.DataFrame, window: int = 12) -> pd.Series:
    """Average index over the last `window` months, per country.

    `gpr` is the long table from `ingest.gpr`: columns month, country, gpr.
    """
    latest = gpr["month"].max()
    cutoff = latest - pd.DateOffset(months=window - 1)
    recent = gpr[gpr["month"] >= cutoff]
    return recent.groupby("country")["gpr"].mean()


def gpr_to_probability(scores: pd.Series, p_min: float = 0.01, p_max: float = 0.10) -> pd.Series:
    """Version 0, REJECTED after the data check (see module text). Maps scores to
    probabilities between p_min and p_max by percentile rank across countries."""
    if not 0 <= p_min <= p_max <= 1:
        raise ValueError("need 0 <= p_min <= p_max <= 1")
    if len(scores) == 1:
        return pd.Series(p_max, index=scores.index)
    rank = (scores.rank(method="average") - 1) / (len(scores) - 1)
    return p_min + (p_max - p_min) * rank


def with_eu(gpr: pd.DataFrame) -> pd.DataFrame:
    """Add an 'EU' series: the monthly average of the EU members in the file."""
    members = gpr[gpr["country"].isin(EU27)]
    eu = members.groupby("month", as_index=False)["gpr"].mean().assign(country="EU")
    return pd.concat([gpr[["month", "country", "gpr"]], eu], ignore_index=True)


def gpr_ratio(gpr: pd.DataFrame, recent_months: int = 12, baseline_years: int = 10) -> pd.Series:
    """Recent average divided by the long-run average, per country (1 = normal)."""
    latest = gpr["month"].max()
    recent = gpr[gpr["month"] > latest - pd.DateOffset(months=recent_months)]
    base = gpr[gpr["month"] > latest - pd.DateOffset(years=baseline_years)]
    return recent.groupby("country")["gpr"].mean() / base.groupby("country")["gpr"].mean()


def scale_probability(
    p_base: pd.Series,
    ratio: pd.Series,
    beta: float = 1.0,
    floor: float = 0.5,
    cap: float = 3.0,
) -> pd.Series:
    """Raise or lower each base probability by its own tension ratio."""
    if not 0 < floor <= 1 <= cap:
        raise ValueError("need 0 < floor <= 1 <= cap")
    r = ratio.reindex(p_base.index).fillna(1.0).clip(floor, cap)
    return (p_base * r**beta).clip(0, 1)
