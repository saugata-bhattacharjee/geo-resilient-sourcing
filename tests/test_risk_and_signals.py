from datetime import UTC, datetime
from pathlib import Path

import pandas as pd
import pytest
from pydantic import ValidationError

from geosourcing.contracts import RiskSignal
from geosourcing.risk import gpr_to_probability, hhi
from geosourcing.signals import FileDropProvider, apply_signals

ROOT = Path(__file__).resolve().parents[1]


def test_hhi_extremes():
    assert hhi(pd.Series([1.0])) == 10_000
    assert hhi(pd.Series([0.25] * 4)) == 2_500
    assert hhi(pd.Series([50.0, 50.0])) == 5_000


def test_gpr_mapping_is_monotone_and_bounded():
    scores = pd.Series({"CN": 300, "EU": 80, "JP": 120})
    p = gpr_to_probability(scores, 0.01, 0.10)
    assert p["CN"] == pytest.approx(0.10)
    assert p["EU"] == pytest.approx(0.01)
    assert p["EU"] < p["JP"] < p["CN"]


def test_example_signal_file_is_valid():
    signals = FileDropProvider(ROOT / "data" / "signals").fetch()
    assert signals and all(isinstance(s, RiskSignal) for s in signals)


def test_active_signal_raises_probability_only_while_active(inputs):
    s = RiskSignal(
        signal_id="t1",
        observed_at=datetime(2025, 10, 4, tzinfo=UTC),
        expires_at=datetime(2025, 11, 9, tzinfo=UTC),
        country="CN",
        category="export_control",
        severity=0.8,
        confidence=1.0,
        source="test",
    )
    i = inputs.codes.index("CN")
    during = apply_signals(inputs, [s], at=datetime(2025, 10, 20, tzinfo=UTC))
    after = apply_signals(inputs, [s], at=datetime(2025, 12, 1, tzinfo=UTC))
    assert during.p[i] > inputs.p[i]
    assert after.p[i] == inputs.p[i]


def test_bad_signal_is_rejected():
    with pytest.raises(ValidationError):
        RiskSignal(
            signal_id="bad",
            observed_at=datetime(2025, 1, 1, tzinfo=UTC),
            country="CN",
            category="export_control",
            severity=1.7,
            confidence=0.5,
            source="test",
        )


def _trade():
    rows = []
    for year, vals in {
        2024: {"CN": 50, "NL": 30, "TW": 20},
        2025: {"CN": 25, "NL": 25, "TW": 50},
    }.items():
        for p, v in vals.items():
            rows.append(
                {"period": str(year), "partner": p, "product": "8542", "group": "ic",
                 "indicator": "VALUE_IN_EUROS", "value": float(v)}
            )  # fmt: skip
    rows.append({"period": "2025", "partner": "EU27_2020_EXTRA", "product": "8542", "group": "ic",
                 "indicator": "VALUE_IN_EUROS", "value": 999.0})  # fmt: skip
    return pd.DataFrame(rows)


def test_exposure_shares_buckets_and_hhi():
    from geosourcing.risk import bucket, concentration, shares
    from geosourcing.risk.exposure import annual_values

    v = annual_values(_trade(), "ic")
    assert "EU27_2020_EXTRA" not in set(v.partner)  # aggregates are dropped
    assert bucket("NL") == "EU" and bucket("KR") == "Other" and bucket("TW") == "TW"
    s = shares(v, by="bucket").set_index(["year", "bucket"])["share"]
    assert s[(2025, "TW")] == pytest.approx(0.5)
    c = concentration(v).set_index("year")
    assert c.loc[2025, "hhi_all"] == pytest.approx(25**2 + 25**2 + 50**2)
    assert c.loc[2025, "hhi_extra_eu"] == pytest.approx((1 / 3) ** 2 * 1e4 + (2 / 3) ** 2 * 1e4)


def test_gpr_ratio_compares_each_country_with_its_own_past():
    from geosourcing.risk import gpr_ratio, scale_probability

    months = pd.date_range("2016-01-01", "2025-12-01", freq="MS")
    calm = pd.DataFrame({"month": months, "country": "US", "gpr": 5.0})
    rising = pd.DataFrame({"month": months, "country": "CN", "gpr": [1.0] * 108 + [2.0] * 12})
    r = gpr_ratio(pd.concat([calm, rising]))
    assert r["US"] == pytest.approx(1.0)  # high but steady: no change
    assert r["CN"] > 1.5  # low level, but rising
    p = scale_probability(pd.Series({"CN": 0.06, "US": 0.01}), r, cap=3.0)
    assert p["US"] == pytest.approx(0.01) and p["CN"] > 0.06
