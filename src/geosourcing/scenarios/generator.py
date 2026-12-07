"""Shock generator: random years of supply cutoffs.

Each simulated year, every country can be cut off on its own (an export ban, a
fire, a typhoon), and a bloc shock can cut off several countries at once (a
regional crisis). The length of a cutoff follows a lognormal distribution:
most are short, a few are very long.

Output: a matrix F with one row per simulated year and one column per country.
F[s, i] is the share of year s in which country i delivers nothing (0 to 1).
"""

from __future__ import annotations

import numpy as np

from geosourcing.model import WEEKS_PER_YEAR, ModelInputs


def _lognormal_weeks(rng: np.random.Generator, median: np.ndarray | float, sigma: float, size):
    return rng.lognormal(mean=np.log(median), sigma=sigma, size=size)


def sample_outages(m: ModelInputs, n_years: int, seed: int = 42) -> np.ndarray:
    """Sample `n_years` random years. Returns F with shape (n_years, n_countries).

    The same seed gives the same years, so every portfolio is compared on
    identical shocks ("common random numbers"); differences between portfolios
    then come from the portfolios, not from luck.
    """
    rng = np.random.default_rng(seed)
    shape = (n_years, m.n)

    # Country-level cutoffs, independent of each other.
    hit = rng.random(shape) < m.p
    weeks = np.where(hit, _lognormal_weeks(rng, m.median_weeks, m.sigma, shape), 0.0)

    # Bloc shocks: one draw per bloc and year, one shared length for all members.
    for b in m.blocs:
        bloc_hit = rng.random(n_years) < b.p
        bloc_weeks = np.where(
            bloc_hit, _lognormal_weeks(rng, b.median_weeks, m.sigma, n_years), 0.0
        )
        weeks[:, b.mask] = np.maximum(weeks[:, b.mask], bloc_weeks[:, None])

    return np.clip(weeks / WEEKS_PER_YEAR, 0.0, 1.0)


def replay_matrix(m: ModelInputs, outage_weeks: dict[str, float]) -> np.ndarray:
    """One deterministic year, e.g. the Nexperia shock: {'CN': 6}."""
    f = np.zeros((1, m.n))
    for code, weeks in outage_weeks.items():
        f[0, m.codes.index(code)] = min(weeks / WEEKS_PER_YEAR, 1.0)
    return f
