"""Step 4: helpers that turn optimiser output into readable tables."""

import pandas as pd
import pytest

from geosourcing.optimise.report import LEVEL_OF_VIEW, as_mix, compare, mix_change


def test_mix_change_in_points():
    t = mix_change(
        ["CN", "EU"], {"CN": "China", "EU": "EU"}, {"CN": 0.6, "EU": 0.4}, {"CN": 0.2, "EU": 0.8}
    )
    assert t.set_index("Region").loc["China", "Change (points)"] == pytest.approx(-40)
    assert t["Chosen mix"].sum() == pytest.approx(1)


def test_compare_relative_to_reference():
    s = pd.DataFrame(
        {
            "portfolio": ["ref", "new"],
            "expected_cost": [100.0, 102.0],
            "cvar": [400.0, 360.0],
            "p_shortage": [0.10, 0.08],
        }
    )
    d = compare(s, "ref", "new")
    assert d["expected_cost"] == pytest.approx(0.02)
    assert d["cvar"] == pytest.approx(-0.10)
    assert d["p_shortage_points"] == pytest.approx(-2)


def test_views_map_to_levels_and_mix_keeps_order():
    assert LEVEL_OF_VIEW == {"A": "low", "B": "base", "C": "high"}
    assert list(as_mix(["CN", "EU"], [0.3, 0.7])) == ["CN", "EU"]


def test_capacity_limits_are_respected(assumptions):
    from geosourcing.model import build_inputs
    from geosourcing.optimise import optimise_portfolio
    from geosourcing.scenarios import sample_outages

    m = build_inputs(assumptions)
    caps = m.max_share.copy()
    caps[m.codes.index("EU")] = 0.2
    m = m.with_values(max_share=caps)
    w = optimise_portfolio(m, sample_outages(m, 1000, 1), lam=1.0).weights
    assert w[m.codes.index("EU")] <= 0.2 + 1e-6
