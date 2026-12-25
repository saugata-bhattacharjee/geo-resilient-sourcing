"""Step 5: stress tests and sensitivity."""

import pandas as pd
import pytest

from geosourcing.analysis import whatif
from geosourcing.derive import GERMANY_MIX


@pytest.fixture(scope="module")
def model():
    return whatif.base_model()


def test_stress_tests_take_real_event_lengths():
    tests = {t.key: t for t in whatif.stress_tests()}
    assert tests["nexperia"].weeks == {"CN": 6.9}
    assert tests["tohoku"].weeks == {"JP": 20.2}
    assert set(tests["east_asia"].weeks) == {"CN", "MY", "PH", "JP"}


def test_stress_table_shape_and_order(model):
    a, m = model
    t = whatif.stress_table(m, a.portfolios)
    assert list(t.columns) == list(a.portfolios)
    assert len(t) == len(whatif.stress_tests())
    long_cut = t.loc["Nexperia, but six months"]
    # Depending fully on China is the worst case when China is cut off for six months.
    assert long_cut.idxmax() == "All China"
    # A longer cutoff never costs less than a shorter one.
    assert (t.loc["Nexperia, but six months"] >= t.loc["Nexperia 2025 again"]).all()


def test_safety_stock_absorbs_a_short_partial_cut(model):
    a, m = model
    t = whatif.stress_table(m, {GERMANY_MIX: a.portfolios[GERMANY_MIX]})
    # 3 weeks of stock covers China's 27% share for about 11 weeks, so 6.9 weeks cost nothing extra.
    assert t.loc["Nexperia 2025 again", GERMANY_MIX] == pytest.approx(
        t[GERMANY_MIX].min(), rel=1e-9
    )


def test_sigma_follows_its_level():
    _, lo = whatif.base_model(levels={"buyer.outage_sigma": "low"})
    _, hi = whatif.base_model(levels={"buyer.outage_sigma": "high"})
    assert lo.sigma < hi.sigma


@pytest.fixture(scope="module")
def sens():
    return whatif.sensitivity(n_years=800)


def test_sensitivity_has_every_run(sens, model):
    a, _ = model
    ranged = [p for p, v in a.params().items() if v.low is not None and v.high is not None]
    assert (sens["side"] == "base").sum() == 1
    assert len(sens) == 1 + 2 * len(ranged) + 4
    shares = sens[[c for c in sens.columns if c.startswith("best_") and c != "best_cvar"
                   and c != "best_expected"]].sum(axis=1)  # fmt: skip
    assert shares.round(6).eq(1).all()


def test_tornado_sorted_by_swing(sens):
    t = whatif.tornado(sens, top=5)
    assert len(t) == 5
    assert t["swing"].is_monotonic_decreasing
    # A dearer missing chip makes the bad year dearer.
    assert t.loc["Cost of a missing chip (views A / C)", "high"] > 0


def test_robustness_brackets_base(sens, model):
    a, _ = model
    r = whatif.robustness(sens, a.codes)
    assert isinstance(r, pd.DataFrame)
    assert ((r["low"] <= r["base"] + 1e-9) & (r["base"] <= r["high"] + 1e-9)).all()
