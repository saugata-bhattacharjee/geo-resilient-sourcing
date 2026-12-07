import numpy as np
import pytest

from geosourcing.optimise import efficient_frontier, optimise_portfolio
from geosourcing.simulate import portfolio_costs
from geosourcing.simulate.metrics import cvar


@pytest.fixture(scope="module")
def small(outages):
    return outages[:2000]


def test_weights_are_valid(inputs, small):
    r = optimise_portfolio(inputs, small, lam=0.5)
    assert r.weights.sum() == pytest.approx(1.0)
    assert np.all(r.weights >= 0)
    assert np.all(r.weights <= inputs.max_share + 1e-6)


def test_lp_cvar_matches_engine(inputs, small):
    r = optimise_portfolio(inputs, small, lam=1.0)
    costs = portfolio_costs(inputs, small, r.weights)[:, 0]
    assert r.cvar == pytest.approx(cvar(costs), rel=1e-6)


def test_cvar_optimum_beats_named_portfolios(assumptions, inputs, small):
    best = optimise_portfolio(inputs, small, lam=1.0).cvar
    for mix in assumptions.portfolios.values():
        costs = portfolio_costs(inputs, small, inputs.weights(mix))[:, 0]
        assert best <= cvar(costs) + 1e-6


def test_frontier_trades_cost_for_risk(inputs, small):
    fr = efficient_frontier(inputs, small, n_points=5)
    assert fr["expected_cost"].is_monotonic_increasing
    assert fr["cvar"].iloc[-1] <= fr["cvar"].iloc[0]


def test_minimum_share_is_respected(inputs, small):
    r = optimise_portfolio(inputs, small, lam=0.0, min_share={"EU": 0.25})
    assert r.weights[inputs.codes.index("EU")] >= 0.25 - 1e-6
