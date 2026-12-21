"""How often hazards that can stop chip plants hit each supplier region (EM-DAT).

This is context for the cutoff chances, not an input: a disaster is not a chip
outage (Taal 2020 stopped no chip plant), and the biggest chip outage on record,
the Renesas fire of 2021, is too small to be in EM-DAT. The Country Risk page
shows both so the reader can judge the catalogue against the hazards.
"""

from __future__ import annotations

import pandas as pd

HAZARD_GROUPS = {
    "Earthquake": "Earthquake",
    "Storm": "Storm (typhoon, hurricane, winter storm)",
    "Flood": "Flood",
    "Extreme temperature": "Extreme heat or cold",
    "Volcanic activity": "Volcano",
    "Fire (Industrial)": "Industrial fire or explosion",
    "Explosion (Industrial)": "Industrial fire or explosion",
    "Industrial accident (General)": "Industrial fire or explosion",
    "Collapse (Industrial)": "Industrial fire or explosion",
}


def major(df: pd.DataFrame) -> pd.Series:
    """A major event: at least 100,000 people affected or 100 deaths (EM-DAT's own scale)."""
    return (df["affected"].fillna(0) >= 100_000) | (df["deaths"].fillna(0) >= 100)


def hazard_rates(
    df: pd.DataFrame, regions: list[str], window: tuple[int, int] = (2011, 2025)
) -> pd.DataFrame:
    """Chip-relevant hazards per year, by region and hazard group, plus major events."""
    first, last = window
    years = last - first + 1
    d = df[df["year"].between(first, last) & df["region"].isin(regions)].copy()
    d["hazard"] = d["type"].map(HAZARD_GROUPS)
    d = d[d["hazard"].notna()]
    table = pd.crosstab(d["region"], d["hazard"]).reindex(regions, fill_value=0) / years
    table["All chip-relevant hazards"] = table.sum(axis=1)
    big = d[major(d)]
    table["Major ones (>=100k affected or >=100 deaths)"] = (
        big.groupby("region").size().reindex(regions, fill_value=0) / years
    )
    return table
