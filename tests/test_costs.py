"""Step 3: the money numbers come from config/cost_inputs.yaml by a fixed formula."""

import pytest

from geosourcing.risk import costs


@pytest.fixture(scope="module")
def inp():
    return costs.load_inputs()


def test_china_price_formula(inp):
    p = inp["price"]
    expected = (
        p["world_asp_usd"]["base"]
        * p["china_vs_world"]["base"]
        * p["automotive_premium"]["base"]
        / inp["fx"]["usd_per_eur"]["base"]
    )
    t = costs.china_price(inp)
    assert t.base == pytest.approx(expected)
    assert t.low < t.base < t.high


def test_shortage_views_are_ordered_and_b_is_base(inp):
    a, b, c = (costs.loss_per_car_usd(inp, v) for v in "ABC")
    assert a < b < c
    t = costs.shortage_cost(inp)
    assert inp["shortage"]["view"] == "B"
    assert t.low < t.base < t.high


def test_assumptions_file_matches_cost_inputs(inp, assumptions):
    s = costs.summary(inp, assumptions.codes)
    for code, t in s["prices"].items():
        price = assumptions.countries[code].price
        assert (price.base, price.low, price.high) == pytest.approx((t.base, t.low, t.high)), code
    b = assumptions.buyer
    assert b.shortage_cost_per_unit.base == pytest.approx(s["shortage"].base)
    assert b.safety_stock_weeks.base == pytest.approx(s["safety_stock_weeks"].base)
    assert b.holding_cost_rate.base == pytest.approx(s["holding_cost_rate"].base)


def test_no_placeholders_left(assumptions):
    assert assumptions.placeholders() == []
