"""Turn validated assumptions into the plain arrays the engine works with.

Keeping this step separate means the simulator and optimiser never read YAML:
the sensitivity analysis can change one number here and rerun everything.
"""

from __future__ import annotations

from dataclasses import dataclass, field, replace

import numpy as np

from geosourcing.config import Level, value
from geosourcing.contracts import Assumptions

WEEKS_PER_YEAR = 52.0


@dataclass(frozen=True)
class BlocInputs:
    key: str
    name: str
    mask: np.ndarray  # bool, one entry per country
    p: float
    median_weeks: float


@dataclass(frozen=True)
class ModelInputs:
    codes: list[str]
    names: list[str]
    price: np.ndarray  # EUR per unit, per country
    p: np.ndarray  # yearly cutoff probability, per country
    median_weeks: np.ndarray  # median outage length, per country
    max_share: np.ndarray
    demand: float
    stock_weeks: float
    holding_rate: float
    shortage_cost: float
    sigma: float
    blocs: list[BlocInputs] = field(default_factory=list)

    @property
    def n(self) -> int:
        return len(self.codes)

    @property
    def buffer_units(self) -> float:
        """Units held as safety stock."""
        return self.demand * self.stock_weeks / WEEKS_PER_YEAR

    def unit_cost(self) -> np.ndarray:
        """Price plus the yearly cost of holding the safety stock, per unit bought."""
        return self.price * (1 + self.stock_weeks / WEEKS_PER_YEAR * self.holding_rate)

    def weights(self, mix: dict[str, float]) -> np.ndarray:
        """Turn {'CN': 0.5, 'EU': 0.5} into a weight vector in model order."""
        w = np.zeros(self.n)
        for code, share in mix.items():
            w[self.codes.index(code)] = share
        return w

    def with_values(self, **changes) -> ModelInputs:
        return replace(self, **changes)


def build_inputs(a: Assumptions, levels: dict[str, Level] | None = None) -> ModelInputs:
    """Build model arrays. `levels` can switch single assumptions to low/high,
    e.g. {"countries.CN.p_disruption": "high"} for the sensitivity analysis."""
    levels = levels or {}

    def lv(path: str) -> Level:
        return levels.get(path, "base")

    codes = a.codes
    countries = [a.countries[c] for c in codes]
    blocs = [
        BlocInputs(
            key=k,
            name=b.name,
            mask=np.array([c in b.members for c in codes]),
            p=value(b.p_disruption, lv(f"blocs.{k}.p_disruption")),
            median_weeks=value(b.outage_weeks_median, lv(f"blocs.{k}.outage_weeks_median")),
        )
        for k, b in a.blocs.items()
    ]
    return ModelInputs(
        codes=codes,
        names=[c.name for c in countries],
        price=np.array(
            [
                value(c.price, lv(f"countries.{k}.price"))
                for k, c in zip(codes, countries, strict=False)
            ]
        ),
        p=np.array(
            [
                value(c.p_disruption, lv(f"countries.{k}.p_disruption"))
                for k, c in zip(codes, countries, strict=False)
            ]
        ),
        median_weeks=np.array(
            [
                value(c.outage_weeks_median, lv(f"countries.{k}.outage_weeks_median"))
                for k, c in zip(codes, countries, strict=False)
            ]
        ),
        max_share=np.array([c.max_share for c in countries]),
        demand=a.buyer.demand_units,
        stock_weeks=value(a.buyer.safety_stock_weeks, lv("buyer.safety_stock_weeks")),
        holding_rate=value(a.buyer.holding_cost_rate, lv("buyer.holding_cost_rate")),
        shortage_cost=value(a.buyer.shortage_cost_per_unit, lv("buyer.shortage_cost_per_unit")),
        sigma=value(a.buyer.outage_sigma, lv("buyer.outage_sigma")),
        blocs=blocs,
    )
