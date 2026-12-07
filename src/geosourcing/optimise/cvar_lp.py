"""CVaR portfolio optimisation (Rockafellar and Uryasev, 2000).

We choose shares w per country to minimise

    (1 - lam) * expected cost  +  lam * CVaR_alpha(cost)

over the simulated years. Rockafellar and Uryasev showed that, for a finite
set of scenarios, CVaR can be written with one extra number (zeta, which ends
up at the VaR) and one helper variable per year (u_s), which turns the problem
into a linear programme:

    minimise   (1 - lam) * mean_s(c_s) + lam * (zeta + sum_s u_s / ((1 - alpha) * S))
    subject to u_s >= c_s - zeta,  u_s >= 0
               c_s  = unit_cost . w + shortage_cost * z_s      (cost per unit of demand)
               z_s >= F_s . w - stock_share,  z_s >= 0          (shortfall share)
               sum_i w_i = 1,  0 <= w_i <= max_share_i

Sweeping lam from 0 (cheapest on average) to 1 (safest in the bad years)
traces the efficient frontier.
"""

from __future__ import annotations

from dataclasses import dataclass

import cvxpy as cp
import numpy as np
import pandas as pd

from geosourcing.model import WEEKS_PER_YEAR, ModelInputs
from geosourcing.simulate.engine import portfolio_costs
from geosourcing.simulate.metrics import cvar


@dataclass
class OptimisationResult:
    weights: np.ndarray
    expected_cost: float
    cvar: float
    lam: float
    status: str


def _solver() -> str | None:
    installed = cp.installed_solvers()
    for name in ("HIGHS", "CLARABEL", "ECOS", "SCS"):
        if name in installed:
            return name
    return None


def optimise_portfolio(
    m: ModelInputs,
    F: np.ndarray,
    lam: float = 0.5,
    alpha: float = 0.95,
    min_share: dict[str, float] | None = None,
) -> OptimisationResult:
    """Best portfolio for one risk weight `lam` (0 = cost only, 1 = CVaR only)."""
    if not 0 <= lam <= 1:
        raise ValueError("lam must be between 0 and 1")
    S, n = F.shape
    if n != m.n:
        raise ValueError("outage matrix and model disagree on the number of countries")

    w = cp.Variable(n, nonneg=True)
    z = cp.Variable(S, nonneg=True)
    u = cp.Variable(S, nonneg=True)
    zeta = cp.Variable()

    stock_share = m.stock_weeks / WEEKS_PER_YEAR
    c = m.unit_cost() @ w + m.shortage_cost * z  # cost per unit of demand, per year
    cvar_expr = zeta + cp.sum(u) / ((1 - alpha) * S)
    # A tiny weight on the other term breaks ties at lam = 0 or 1.
    eps = 1e-6
    objective = cp.Minimize((1 - lam + eps) * cp.sum(c) / S + (lam + eps) * cvar_expr)

    constraints = [
        z >= F @ w - stock_share,
        u >= c - zeta,
        cp.sum(w) == 1,
        w <= m.max_share,
    ]
    for code, share in (min_share or {}).items():
        constraints.append(w[m.codes.index(code)] >= share)

    prob = cp.Problem(objective, constraints)
    prob.solve(solver=_solver())
    if w.value is None:
        raise RuntimeError(f"optimisation failed: {prob.status}")

    weights = np.clip(w.value, 0, None)
    weights[weights < 1e-6] = 0.0
    weights = weights / weights.sum()
    costs = portfolio_costs(m, F, weights)[:, 0]
    return OptimisationResult(
        weights=weights,
        expected_cost=float(costs.mean()),
        cvar=float(cvar(costs, alpha)),
        lam=lam,
        status=prob.status,
    )


def efficient_frontier(
    m: ModelInputs,
    F: np.ndarray,
    alpha: float = 0.95,
    n_points: int = 11,
    min_share: dict[str, float] | None = None,
) -> pd.DataFrame:
    """Optimal portfolios for evenly spaced risk weights, one row per point."""
    rows = []
    for lam in np.linspace(0, 1, n_points):
        r = optimise_portfolio(m, F, lam=float(lam), alpha=alpha, min_share=min_share)
        row = {"lam": r.lam, "expected_cost": r.expected_cost, "cvar": r.cvar, "status": r.status}
        row.update({code: share for code, share in zip(m.codes, r.weights, strict=False)})
        rows.append(row)
    df = pd.DataFrame(rows)
    # Neighbouring risk weights often land on the same corner solution.
    return df.round({c: 4 for c in m.codes}).drop_duplicates(subset=m.codes).reset_index(drop=True)
