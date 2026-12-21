"""Benchmarks from the Statista table: price per chip and the cost of a chip shortage.

These are the reference numbers that step 3 of the build plan uses to replace
placeholders. Each function returns a small table with the inputs shown, so the
calculation can be checked and quoted in the paper.
"""

from __future__ import annotations

import pandas as pd

from geosourcing.ingest.statista import MI_ID as MI


def _series(facts: pd.DataFrame, stat_id: str, contains: str = "") -> pd.Series:
    f = facts[(facts["stat_id"] == stat_id) & facts["series"].str.contains(contains, case=False)]
    if f["period"].duplicated().any():
        f = f.groupby("period", as_index=False)["value"].sum()
    return f.set_index("period")["value"].astype(float)


def price_per_chip(facts: pd.DataFrame) -> pd.DataFrame:
    """Average price of one discrete chip (USD), worked out several ways, by year.

    Only actual values are used: forecasts (a star in Statista, or a Market
    Insights year from the file's creation year on) are left out.

    mi_price          Market Insights price, as published (rounded to 2 decimals)
    mi_rev_per_unit   Market Insights revenue / volume (same source, not rounded)
    wsts_rev_per_unit WSTS revenue / Market Insights volume (cross-check, other revenue source)
    wsts_per_prismark WSTS revenue / Prismark shipments (older years, independent units)
    china_asp         average price in China (Prismark/SIA, rounded to 2 decimals)
    """
    facts = facts[~facts["forecast"].astype(bool)]
    mi_rev = _series(facts, MI, "revenue")
    mi_vol = _series(facts, MI, "volume")
    wsts = _series(facts, "266992")
    ships = _series(facts, "668696")  # summed over the five device types
    out = pd.DataFrame(
        {
            "mi_price": _series(facts, MI, "price"),
            "mi_rev_per_unit": mi_rev / mi_vol,
            "wsts_rev_per_unit": wsts / mi_vol,
            "wsts_per_prismark": wsts / ships,
            "china_asp": _series(facts, "684357"),
        }
    )
    return out.dropna(how="all").sort_index()


def china_price_ratio(prices: pd.DataFrame) -> pd.Series:
    """China's average price divided by the world average, in years with both."""
    both = prices.dropna(subset=["china_asp", "wsts_per_prismark"])
    return (both["china_asp"] / both["wsts_per_prismark"]).rename("china_vs_world")


def shortage_2021(facts: pd.DataFrame) -> dict[str, float]:
    """What the 2021 chip shortage cost carmakers, per lost vehicle (USD)."""
    loss = facts[facts["stat_id"] == "1280639"]
    sept = loss[loss["period"].str.startswith("September")]
    revenue = abs(float(sept[sept["series"].str.contains("Revenue")]["value"].iloc[0]))  # bn USD
    units = abs(float(sept[sept["series"].str.contains("Production")]["value"].iloc[0]))  # m units
    removed = _series(facts, "1288308")
    value_per_car = _series(facts, "753926")
    content = facts[facts["stat_id"] == "653017"].set_index("period")["value"]
    return {
        "revenue_loss_bn_usd": revenue,
        "vehicles_lost_m": units,
        "revenue_per_lost_vehicle_usd": revenue * 1e9 / (units * 1e6),
        "vehicles_removed_2021_m_motortrend": float(removed.get("2021", float("nan"))),
        "chip_value_per_car_usd_2016": float(value_per_car.get("2016", float("nan"))),
        "chip_value_ice_usd_2016": float(
            content.get("Internal combustion engine vehicle", float("nan"))
        ),
        "chip_value_bev_usd_2016": float(content.get("Pure electric vehicle", float("nan"))),
    }
