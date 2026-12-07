"""Risk measures on a sample of yearly costs.

Both use the Rockafellar and Uryasev (2000) definitions, so the numbers the
dashboard shows match exactly what the optimiser minimises.
"""

from __future__ import annotations

import numpy as np


def value_at_risk(costs: np.ndarray, alpha: float = 0.95) -> np.ndarray:
    """Cost level that is exceeded in (1 - alpha) of the years. Works per column."""
    return np.quantile(costs, alpha, axis=0, method="inverted_cdf")


def cvar(costs: np.ndarray, alpha: float = 0.95) -> np.ndarray:
    """Conditional value at risk: average cost of the worst (1 - alpha) of years.

    CVaR = VaR + E[max(cost - VaR, 0)] / (1 - alpha)
    This equals the plain tail average when (1 - alpha) * n is a whole number,
    and handles ties at the VaR correctly otherwise.
    """
    var = value_at_risk(costs, alpha)
    excess = np.maximum(costs - var, 0.0)
    return var + excess.mean(axis=0) / (1 - alpha)
