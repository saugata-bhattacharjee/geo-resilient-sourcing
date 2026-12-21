"""Step 2: the disruption catalogue, the estimates from it, and the EM-DAT hazard table."""

import numpy as np
import pandas as pd
import pytest

from geosourcing.ingest.emdat import region_of
from geosourcing.risk import disruptions as d
from geosourcing.risk.hazards import hazard_rates


@pytest.fixture(scope="module")
def cat():
    return d.load_catalogue()


def test_every_event_has_a_source_and_a_model_region(cat, assumptions):
    assert len(cat.events) >= 8
    for e in cat.events:
        assert e.sources and all(s.url.startswith("http") for s in e.sources), e.id
        assert e.region in assumptions.codes, e.id
        assert cat.meta["window"][0] <= e.start.year <= cat.meta["window"][1], e.id
    assert all(x.reason for x in cat.excluded)


def test_equivalent_weeks_is_stop_plus_lost_part_of_ramp(cat):
    tohoku = next(e for e in cat.events if e.id == "tohoku-2011")
    assert tohoku.equivalent_weeks == pytest.approx(11.7 + 17.0 * 0.5)


def test_region_without_events_gets_jeffreys_rate(cat, assumptions):
    est = d.estimate(cat, assumptions.codes)
    assert est.loc["EU", "events"] == 0
    assert est.loc["EU", "rate_per_year"] == pytest.approx(0.5 / cat.years)
    assert est.loc["EU", "weeks_median"] == pytest.approx(est.attrs["pooled_weeks"])
    assert (est["p_low"] < est["p"]).all() and (est["p"] < est["p_high"]).all()


def test_higher_company_weight_raises_japan(cat, assumptions):
    low = d.estimate(cat, assumptions.codes, {**cat.weights, "company": 0.25})
    high = d.estimate(cat, assumptions.codes, {**cat.weights, "company": 1.0})
    assert low.loc["JP", "p"] < high.loc["JP", "p"]
    assert low.loc["EU", "p"] == pytest.approx(high.loc["EU", "p"])


def test_assumptions_file_matches_the_catalogue(cat, assumptions):
    """The numbers in assumptions.yaml must be the ones the catalogue gives."""
    est = d.estimate(cat, assumptions.codes)
    for code, v in d.rounded(est).items():
        c = assumptions.countries[code]
        assert c.p_disruption.base == pytest.approx(v["p"]), code
        assert c.outage_weeks_median.base == pytest.approx(v["weeks"]), code
        assert c.p_disruption.status == "literature"
    assert assumptions.buyer.outage_sigma.base == pytest.approx(est.attrs["sigma"], abs=0.01)


def test_emdat_regions_and_hazard_rates():
    assert region_of("JPN") == "JP" and region_of("DEU") == "EU" and region_of("BRA") == "other"
    df = pd.DataFrame(
        {
            "year": [2012, 2013, 2030, 2014],
            "region": ["JP", "JP", "JP", "EU"],
            "type": ["Earthquake", "Fire (Industrial)", "Earthquake", "Road"],
            "affected": [200_000, 10, np.nan, 5],
            "deaths": [1, 0, 0, 0],
        }
    )
    t = hazard_rates(df, ["JP", "EU"])
    assert t.loc["JP", "All chip-relevant hazards"] == pytest.approx(2 / 15)  # 2030 is outside
    assert t.loc["JP", "Major ones (>=100k affected or >=100 deaths)"] == pytest.approx(1 / 15)
    assert t.loc["EU", "All chip-relevant hazards"] == 0  # a road accident does not count
