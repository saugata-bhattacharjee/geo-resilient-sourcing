"""The headline results shown on the Start page and the Optimiser page.

One function, one set of defaults, so both pages always show the same numbers:
view B for the cost of a missing chip, today's tension on, 10,000 years, the
worst 5% as the bad year, and a 60% weight on bad years for the best mix.
"""

from __future__ import annotations

from dataclasses import dataclass

import numpy as np
import pandas as pd

from geosourcing.derive import GERMANY_MIX, load_model
from geosourcing.model import build_inputs
from geosourcing.optimise import optimise_portfolio
from geosourcing.optimise.report import LEVEL_OF_VIEW, as_mix
from geosourcing.scenarios import replay_matrix, sample_outages
from geosourcing.simulate import portfolio_costs, summarise

BEST = "Best mix"
DEFAULTS = dict(view="B", use_gpr=True, n_years=10_000, alpha=0.95, lam=0.6)


@dataclass
class Headline:
    summary: pd.DataFrame  # one row per mix, including the best mix
    best_mix: dict[str, float]
    current_mix: dict[str, float]
    replay: pd.Series  # cost of the Nexperia 2025 year per mix
    replay_name: str
    shortage_cost: float
    n_years: int
    alpha: float

    def row(self, name: str) -> pd.Series:
        return self.summary.set_index("portfolio").loc[name]


def compute(
    view: str = "B",
    use_gpr: bool = True,
    n_years: int = 10_000,
    alpha: float = 0.95,
    lam: float = 0.6,
    max_share: dict[str, float] | None = None,
) -> Headline:
    a, _ = load_model(use_gpr)
    m = build_inputs(a, {"buyer.shortage_cost_per_unit": LEVEL_OF_VIEW[view]})
    if max_share:
        m = m.with_values(max_share=np.array([max_share[c] for c in m.codes]))
    F = sample_outages(m, n_years, a.simulation.seed)
    best = as_mix(m.codes, optimise_portfolio(m, F, lam=lam, alpha=alpha).weights)
    portfolios = {**a.portfolios, BEST: best}
    summary = summarise(m, F, portfolios, alpha)
    replay = next(iter(a.replays.values()))
    W = np.vstack([m.weights(mix) for mix in portfolios.values()])
    replay_costs = portfolio_costs(m, replay_matrix(m, replay.outage_weeks), W)[0]
    return Headline(
        summary=summary,
        best_mix=best,
        current_mix=a.portfolios.get(GERMANY_MIX, {}),
        replay=pd.Series(replay_costs, index=list(portfolios)),
        replay_name=replay.name,
        shortage_cost=m.shortage_cost,
        n_years=n_years,
        alpha=alpha,
    )
