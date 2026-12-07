import numpy as np

from geosourcing.simulate.metrics import cvar, value_at_risk


def test_cvar_is_tail_average_when_tail_is_whole():
    costs = np.arange(1, 101, dtype=float)  # 1..100
    # worst 5% = 96..100, average 98
    assert cvar(costs, 0.95) == 98.0


def test_cvar_at_least_var_and_mean():
    rng = np.random.default_rng(0)
    costs = rng.lognormal(size=(5000, 3))
    assert np.all(cvar(costs) >= value_at_risk(costs))
    assert np.all(cvar(costs) >= costs.mean(axis=0))


def test_constant_cost_has_no_tail():
    costs = np.full(1000, 7.0)
    assert cvar(costs) == 7.0
