"""Step 1: every number has a status, and the data links work."""

import pandas as pd
import pytest

from geosourcing.contracts import Param
from geosourcing.derive import GERMANY_MIX, apply_data, germany_mix, parameter_table


def _trade():
    rows = []
    for partner, value in {"CN": 30, "MY": 15, "NL": 20, "DE": 5, "TW": 10, "KR": 20}.items():
        rows.append(
            {
                "period": "2025",
                "partner": partner,
                "group": "discrete",
                "indicator": "VALUE_IN_EUROS",
                "value": value,
            }
        )
    return pd.DataFrame(rows)


def _gpr():
    months = pd.date_range("2016-12-01", "2026-11-01", freq="MS")
    out = []
    for c, recent in {"CN": 2.0, "JP": 1.0, "NL": 1.0}.items():
        for m in months:
            out.append({"month": m, "country": c, "gpr": recent if m.year == 2026 else 1.0})
    return pd.DataFrame(out)


def test_every_param_has_a_valid_status(assumptions):
    table = parameter_table(assumptions)
    assert len(table) == len(assumptions.params()) == 26
    assert set(table["status"]) <= {"From data", "From literature", "Our assumption", "Placeholder"}


def test_placeholder_source_forces_placeholder_status():
    p = Param(base=1.0, source="PLACEHOLDER: later", status="literature")
    assert p.is_placeholder


def test_germany_mix_rescales_over_model_regions():
    year, raw, mix, coverage = germany_mix(_trade(), ["CN", "MY", "EU"])
    assert year == 2025
    assert coverage == pytest.approx(0.70)  # CN 30 + MY 15 + EU (NL 20 + DE 5) of 100
    assert sum(mix.values()) == pytest.approx(1.0)
    assert mix["CN"] == pytest.approx(30 / 70, abs=1e-3)
    assert raw["Other"] == pytest.approx(0.20)  # KR is outside the model


def test_apply_data_adds_portfolio_and_scales_probabilities(assumptions):
    derived, links = apply_data(assumptions, _trade(), _gpr(), use_gpr=True)
    assert GERMANY_MIX in derived.portfolios
    cn_before = assumptions.countries["CN"].p_disruption.base
    assert derived.countries["CN"].p_disruption.base > cn_before  # tension doubled
    assert derived.countries["JP"].p_disruption.base == pytest.approx(
        assumptions.countries["JP"].p_disruption.base
    )
    off, _ = apply_data(assumptions, _trade(), _gpr(), use_gpr=False)
    assert off.countries["CN"].p_disruption.base == cn_before
    assert len(links.notes) == 2


def test_apply_data_without_files_returns_plain_assumptions(assumptions):
    derived, links = apply_data(assumptions)
    assert derived.portfolios == assumptions.portfolios
    assert links.notes == []
