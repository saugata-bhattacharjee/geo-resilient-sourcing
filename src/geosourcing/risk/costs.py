"""From config/cost_inputs.yaml to the model's money numbers (step 3).

  price of a chip from country c (EUR) = world price per discrete chip (USD)
                                         x China's price vs the world
                                         x automotive premium
                                         x cost index of c (China = 1)
                                         / USD per EUR

  cost of a missing chip (EUR) = loss per car not built (USD) / chips per car / USD per EUR
      view A: loss per car = supplier EBIT margin x revenue per car
      view B: loss per car = (supplier + carmaker EBIT margin) x revenue per car   <- base case
      view C: loss per car = revenue per car (all output lost)

The base case uses the base of every input; low and high take each input at the
end that makes the result low or high, so the range is wide on purpose.
"""

from __future__ import annotations

from dataclasses import dataclass

import yaml

from geosourcing.config import ROOT

COST_FILE = ROOT / "config" / "cost_inputs.yaml"


def load_inputs(path=COST_FILE) -> dict:
    with open(path, encoding="utf-8") as f:
        return yaml.safe_load(f)


@dataclass
class Triple:
    base: float
    low: float
    high: float

    def rounded(self, digits: int) -> Triple:
        return Triple(round(self.base, digits), round(self.low, digits), round(self.high, digits))


def _v(item: dict, key: str) -> float:
    return float(item.get(key, item["base"]))


def china_price(inp: dict) -> Triple:
    p, fx = inp["price"], inp["fx"]["usd_per_eur"]["base"]

    def price(which: str) -> float:
        return (
            _v(p["world_asp_usd"], which)
            * _v(p["china_vs_world"], which)
            * _v(p["automotive_premium"], which)
            / fx
        )

    return Triple(price("base"), price("low"), price("high"))


def country_prices(inp: dict, codes: list[str]) -> dict[str, Triple]:
    """Each country: China price x its cost index. Base and range of the index only,
    so the countries' prices keep their order; the China price's own range is
    tested separately in the sensitivity analysis."""
    cn = china_price(inp).base
    idx = inp["price"]["cost_index"]
    out = {}
    for c in codes:
        if c == "CN":
            out[c] = china_price(inp)
        else:
            out[c] = Triple(cn * idx[c]["base"], cn * idx[c]["low"], cn * idx[c]["high"])
    return out


def loss_per_car_usd(inp: dict, view: str) -> float:
    s = inp["shortage"]
    revenue = s["revenue_per_lost_car_usd"]["base"]
    supplier, oem = s["supplier_ebit_margin"]["base"], s["oem_ebit_margin"]["base"]
    return {
        "A": supplier * revenue,
        "B": (supplier + oem) * revenue,
        "C": revenue,
    }[view]


def shortage_cost(inp: dict) -> Triple:
    """Cost of one missing chip in EUR: base = the chosen view, low = A, high = C."""
    s, fx = inp["shortage"], inp["fx"]["usd_per_eur"]["base"]
    per_chip = {v: loss_per_car_usd(inp, v) / s["chips_per_car"]["base"] / fx for v in "ABC"}
    return Triple(per_chip[s["view"]], per_chip["A"], per_chip["C"])


def stock(inp: dict) -> dict[str, Triple]:
    st = inp["stock"]
    return {k: Triple(*(float(st[k][x]) for x in ("base", "low", "high"))) for k in st}


def summary(inp: dict, codes: list[str]) -> dict:
    """Every derived number, rounded as written into assumptions.yaml."""
    return {
        "prices": {c: t.rounded(3) for c, t in country_prices(inp, codes).items()},
        "shortage": shortage_cost(inp).rounded(2),
        **{k: t for k, t in stock(inp).items()},
    }
