"""Monte Carlo engine: the yearly cost of a sourcing portfolio in every simulated year.

Cost in year s for portfolio w (shares per country, summing to 1):

    buying       = demand * sum_i w_i * price_i * (1 + stock_weeks/52 * holding_rate)
    lost units   = demand * sum_i w_i * F[s, i]
    shortfall    = max(lost units - safety stock, 0)
    total cost   = buying + shortage_cost * shortfall

Simplifications in v0 (listed in docs/how-it-works.md, refined in sprint 2):
the buyer still pays for units it did not receive, the other suppliers cannot
ramp up during a cutoff, and safety stock is used once per year.
"""

from __future__ import annotations

import numpy as np
import pandas as pd

from geosourcing.model import ModelInputs
from geosourcing.simulate.metrics import cvar, value_at_risk


def portfolio_costs(m: ModelInputs, F: np.ndarray, W: np.ndarray) -> np.ndarray:
    """Yearly cost for each simulated year and portfolio.

    F: (n_years, n_countries) outage shares from `sample_outages`.
    W: (n_portfolios, n_countries) or (n_countries,) portfolio weights.
    Returns (n_years, n_portfolios).
    """
    W = np.atleast_2d(W)
    if W.shape[1] != m.n:
        raise ValueError(f"portfolio has {W.shape[1]} countries, model has {m.n}")
    buying = m.demand * (W @ m.unit_cost())  # (k,)
    lost = m.demand * (F @ W.T)  # (S, k)
    shortfall = np.maximum(lost - m.buffer_units, 0.0)
    return buying[None, :] + m.shortage_cost * shortfall


def summarise(
    m: ModelInputs, F: np.ndarray, portfolios: dict[str, dict[str, float]], alpha: float = 0.95
) -> pd.DataFrame:
    """Expected cost, VaR, CVaR and the chance of any shortage, per named portfolio."""
    names = list(portfolios)
    W = np.vstack([m.weights(portfolios[n]) for n in names])
    costs = portfolio_costs(m, F, W)
    lost = m.demand * (F @ W.T)
    return pd.DataFrame(
        {
            "portfolio": names,
            "expected_cost": costs.mean(axis=0),
            "var": value_at_risk(costs, alpha),
            "cvar": cvar(costs, alpha),
            "p_shortage": (lost > m.buffer_units).mean(axis=0),
        }
    )
