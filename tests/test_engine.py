import numpy as np
import pytest

from geosourcing.scenarios import replay_matrix, sample_outages
from geosourcing.simulate import portfolio_costs, summarise


def test_outages_are_shares_of_a_year(outages, inputs):
    assert outages.shape == (4000, inputs.n)
    assert outages.min() >= 0 and outages.max() <= 1


def test_same_seed_same_years(inputs):
    a = sample_outages(inputs, 500, seed=1)
    b = sample_outages(inputs, 500, seed=1)
    assert np.array_equal(a, b)


def test_hit_rate_close_to_assumed_probability(inputs):
    F = sample_outages(inputs.with_values(blocs=[]), 50_000, seed=3)
    observed = (F > 0).mean(axis=0)
    assert np.allclose(observed, inputs.p, atol=0.005)


def test_no_outage_costs_only_buying(inputs):
    F = np.zeros((10, inputs.n))
    w = inputs.weights({"EU": 1.0})
    costs = portfolio_costs(inputs, F, w)
    expected = inputs.demand * inputs.unit_cost()[inputs.codes.index("EU")]
    assert np.allclose(costs, expected)


def test_outage_shorter_than_stock_costs_nothing_extra(inputs):
    weeks = inputs.stock_weeks - 1
    F = replay_matrix(inputs, {"CN": weeks})
    w = inputs.weights({"CN": 1.0})
    buying = inputs.demand * inputs.unit_cost()[inputs.codes.index("CN")]
    assert portfolio_costs(inputs, F, w)[0, 0] == pytest.approx(buying)


def test_diversifying_lowers_nexperia_replay_cost(assumptions, inputs):
    F = replay_matrix(inputs, assumptions.replays["nexperia_2025"].outage_weeks)
    all_cn = portfolio_costs(inputs, F, inputs.weights({"CN": 1.0}))[0, 0]
    mixed = portfolio_costs(inputs, F, inputs.weights({"CN": 0.5, "EU": 0.5}))[0, 0]
    assert mixed < all_cn


def test_summary_has_one_row_per_portfolio(assumptions, inputs, outages):
    df = summarise(inputs, outages, assumptions.portfolios)
    assert list(df["portfolio"]) == list(assumptions.portfolios)
    assert (df["cvar"] >= df["expected_cost"]).all()


def test_explain_helpers_match_the_engine():
    """The teaching page must show the real model: same costs, same CVaR."""
    from geosourcing.config import load_assumptions
    from geosourcing.model import build_inputs
    from geosourcing.scenarios import sample_outages
    from geosourcing.simulate import cvar, portfolio_costs
    from geosourcing.simulate.explain import (
        describe_year,
        find_story_seed,
        tail_summary,
        year_breakdown,
    )

    a = load_assumptions()
    m = build_inputs(a)
    seed = find_story_seed(m, 2_000, candidates=range(1, 200))
    F = sample_outages(m, 2_000, seed)
    w = m.weights(a.portfolios["All China"])
    c = portfolio_costs(m, F, w)[:, 0]
    assert np.allclose(year_breakdown(m, F, w).total_cost, c)
    s = tail_summary(c, 0.95)
    assert s["n_tail"] == 100
    assert s["tail_average"] == pytest.approx(float(cvar(c, 0.95)), rel=1e-9)
    assert any(describe_year(F[i], m) for i in range(20))  # the story years have an event
