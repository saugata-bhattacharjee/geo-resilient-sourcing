"""Statista reader and benchmarks, on small files made like Statista's exports."""

import warnings

import pytest
from openpyxl import Workbook

from geosourcing.ingest import statista
from geosourcing.risk import benchmarks

warnings.filterwarnings("ignore", message="Workbook contains no default style")


def _chart(path, rows, about):
    wb = Workbook()
    data = wb.active
    data.title = "Data"
    for r in rows:
        data.append(r)
    info = wb.create_sheet("About this data")
    for k, v in about.items():
        info.append([k, v])
    wb.save(path)


def _market_insights(path):
    wb = Workbook()
    intro = wb.active
    intro.title = "Intro"
    intro.append(["Created:", "12/20/2026"])
    for sheet, values in {
        "Revenue": [30.0, 32.0, 50.0],
        "Volume": [400.0, 400.0, 420.0],
        "Price": [0.08, 0.08, 0.12],
    }.items():
        ws = wb.create_sheet(sheet)
        ws.append(["Market: ..."])
        ws.append([sheet.upper()])
        ws.append([None, "2024", "2025", "2026"])
        ws.append(["Total", *values])
        ws.append(["Most recent update:", "09/28/2026"])
    wb.save(path)


@pytest.fixture
def folder(tmp_path):
    _chart(
        tmp_path / "statista_684357_asp_discrete_china.xlsx",
        [["Average price in U.S. dollars"], ["2015", 0.04], ["2016*", 0.04]],
        {"Title": "China ASP", "Subheadline": "in U.S. dollars", "Sources": "Prismark"},
    )
    _chart(
        tmp_path / "statista_266992_discrete_revenue.xlsx",
        [["Revenue in billion U.S. dollars"], ["2015", 20.0], ["2025", 30.0]],
        {"Title": "WSTS revenue", "Source": "WSTS"},
    )
    _chart(
        tmp_path / "statista_668696_discrete_shipments.xlsx",
        [[None, "Diode", "Transistor"], ["2015", 300, 100]],
        {"Title": "Shipments", "Sources": "Prismark"},
    )
    _chart(
        tmp_path / "statista_1280639_shortage_loss_2021.xlsx",
        [[None, "Production loss", "Revenue loss"], ["September 2021 forecast", -7.7, -210]],
        {"Title": "AlixPartners", "Source": "AlixPartners"},
    )
    _market_insights(tmp_path / statista.MARKET_INSIGHTS_FILE)
    return tmp_path


def test_reader_finds_every_file_and_marks_forecasts(folder):
    facts = statista.tidy(folder)
    assert set(facts["stat_id"]) == {"684357", "266992", "668696", "1280639", statista.MI_ID}
    china = facts[facts["stat_id"] == "684357"].set_index("period")
    assert bool(china.loc["2016", "forecast"]) and not bool(china.loc["2015", "forecast"])
    mi = facts[facts["stat_id"] == statista.MI_ID]
    assert set(mi[mi["forecast"]]["period"]) == {"2026"}  # created in 2026
    assert facts["source"].ne("").all()


def test_price_per_chip_uses_actuals_only(folder):
    prices = benchmarks.price_per_chip(statista.tidy(folder))
    assert prices.loc["2025", "mi_rev_per_unit"] == pytest.approx(32 / 400)
    assert "2026" not in prices.index
    assert prices.loc["2015", "wsts_per_prismark"] == pytest.approx(20 / 400)
    assert benchmarks.china_price_ratio(prices)["2015"] == pytest.approx(0.04 / 0.05)


def test_shortage_cost_per_lost_vehicle(folder):
    s = benchmarks.shortage_2021(statista.tidy(folder))
    assert s["revenue_per_lost_vehicle_usd"] == pytest.approx(210e9 / 7.7e6)


def test_empty_folder_gives_empty_table(tmp_path):
    assert statista.tidy(tmp_path).empty


def test_star_on_a_value_marks_a_forecast(tmp_path):
    _chart(
        tmp_path / "statista_1032448_supplier_ebit_margin.xlsx",
        [["EBIT margin"], ["2023", 5.3], ["2024", "4.7*"]],
        {"Title": "Supplier EBIT margin", "Subheadline": "", "Sources": "Roland Berger"},
    )
    f = statista.tidy(tmp_path).set_index("period")
    assert f.loc["2024", "value"] == pytest.approx(4.7)
    assert bool(f.loc["2024", "forecast"]) and not bool(f.loc["2023", "forecast"])
    assert f.loc["2023", "unit"] == "EBIT margin"
