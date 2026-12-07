"""Import exposure (research question 1): who supplies Germany, and how concentrated is it?

Works on the Comext table saved by `geosourcing.ingest.comext` (columns period,
partner, product, group, indicator, value).

Two cautions the paper must state:
- For partners outside the EU, Comext records the country of ORIGIN; for EU
  partners it records the member state the goods were SENT from. Imports "from
  the Netherlands" therefore include Asian chips passing through Dutch hubs.
- Quantities are in 100 kg, so euro-per-kg unit values compare product mixes,
  not the price of one chip.
"""

from __future__ import annotations

import pandas as pd

from geosourcing.risk.concentration import hhi

EU27 = {
    "AT", "BE", "BG", "CY", "CZ", "DE", "DK", "EE", "ES", "FI", "FR", "GR", "EL", "HR",
    "HU", "IE", "IT", "LT", "LU", "LV", "MT", "NL", "PL", "PT", "RO", "SE", "SI", "SK",
}  # fmt: skip
MODEL_COUNTRIES = ("CN", "MY", "PH", "JP", "US")


def is_country(code: str) -> bool:
    """Two-letter partner codes are countries; longer codes are Comext aggregates."""
    return isinstance(code, str) and len(code) == 2 and code.isalpha()


def bucket(partner: str, keep: tuple[str, ...] = MODEL_COUNTRIES + ("TW",)) -> str:
    """Map a partner to the model's supply buckets: a kept country, EU, or Other."""
    if partner in keep:
        return partner
    if partner in EU27:
        return "EU"
    return "Other"


def annual_values(
    trade: pd.DataFrame, group: str, indicator: str = "VALUE_IN_EUROS"
) -> pd.DataFrame:
    """Value per year and partner for one product group, countries only."""
    t = trade[(trade["group"] == group) & (trade["indicator"] == indicator)]
    t = t[t["partner"].map(is_country)]
    t = t.assign(year=t["period"].astype(str).str[:4].astype(int))
    return t.groupby(["year", "partner"], as_index=False)["value"].sum()


def shares(values: pd.DataFrame, by: str = "partner") -> pd.DataFrame:
    """Share of each partner (or bucket) in each year's total."""
    v = values if by == "partner" else values.assign(**{by: values["partner"].map(bucket)})
    g = v.groupby(["year", by], as_index=False)["value"].sum()
    g["share"] = g["value"] / g.groupby("year")["value"].transform("sum")
    return g


def concentration(values: pd.DataFrame) -> pd.DataFrame:
    """HHI per year: over all partners, and over non-EU partners only."""
    rows = []
    for year, v in values.groupby("year"):
        total = v["value"].sum()
        extra = v[~v["partner"].isin(EU27)]
        rows.append(
            {
                "year": year,
                "hhi_all": hhi(v["value"] / total) if total else float("nan"),
                "hhi_extra_eu": hhi(extra["value"] / extra["value"].sum())
                if extra["value"].sum()
                else float("nan"),
                "eu_share": v.loc[v["partner"].isin(EU27), "value"].sum() / total
                if total
                else float("nan"),
            }
        )
    return pd.DataFrame(rows)


def unit_values(trade: pd.DataFrame, group: str, year: int) -> pd.DataFrame:
    """Euros per kg by partner in one year (value / quantity)."""
    v = annual_values(trade, group, "VALUE_IN_EUROS")
    q = annual_values(trade, group, "QUANTITY_IN_100KG")
    m = v.merge(q, on=["year", "partner"], suffixes=("", "_100kg"))
    m = m[(m["year"] == year) & (m["value_100kg"] > 0)]
    return m.assign(eur_per_kg=m["value"] / (m["value_100kg"] * 100))
