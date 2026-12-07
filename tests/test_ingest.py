import pandas as pd

from geosourcing.ingest.comext import build_params
from geosourcing.ingest.jsonstat import jsonstat_to_frame

# A tiny JSON-stat 2.0 document shaped like a Comext answer: 2 partners x 2 years.
DOC = {
    "version": "2.0",
    "class": "dataset",
    "id": ["freq", "reporter", "partner", "product", "time"],
    "size": [1, 1, 2, 1, 2],
    "dimension": {
        "freq": {"category": {"index": {"A": 0}, "label": {"A": "Annual"}}},
        "reporter": {"category": {"index": {"DE": 0}, "label": {"DE": "Germany"}}},
        "partner": {
            "category": {"index": {"CN": 0, "MY": 1}, "label": {"CN": "China", "MY": "Malaysia"}}
        },
        "product": {"category": {"index": {"8541": 0}}},
        "time": {"category": {"index": {"2023": 0, "2024": 1}}},
    },
    "value": {"0": 100.0, "1": 120.0, "3": 55.0},  # MY 2023 missing
}


def test_jsonstat_long_table():
    df = jsonstat_to_frame(DOC, labels=True)
    assert len(df) == 3
    row = df[(df.partner == "MY") & (df.time == "2024")].iloc[0]
    assert row.value == 55.0
    assert row.partner_label == "Malaysia"


def test_jsonstat_list_values():
    doc = dict(DOC, value=[1.0, None, 3.0, 4.0])
    df = jsonstat_to_frame(doc)
    assert list(df.value) == [1.0, 3.0, 4.0]


def test_comext_query_is_filtered():
    params = dict(build_params("8541", "VALUE_IN_EUROS"))
    for key in ("reporter", "product", "flow", "indicators", "freq"):
        assert key in params
    assert isinstance(pd.DataFrame(build_params("8541", "VALUE_IN_EUROS")), pd.DataFrame)


def test_product_groups_leave_out_solar_and_leds():
    from geosourcing.ingest.comext import DISCRETES, product_group

    assert product_group("8542") == "ic"
    assert product_group("854121") == "discrete"
    assert product_group("854143") == "photosensitive"  # solar modules (HS 2022)
    assert product_group("8541") == "discrete_incl_pv"
    assert not any(code.startswith("85414") for code in DISCRETES)


def test_comext_query_without_partner_asks_for_all():
    params = build_params("854121", "VALUE_IN_EUROS")
    assert not any(k == "partner" for k, _ in params)
    params = build_params("854121", "VALUE_IN_EUROS", partners=["CN", "MY"])
    assert [v for k, v in params if k == "partner"] == ["CN", "MY"]


def test_gpr_codes_map_to_model_codes():
    from geosourcing.ingest.gpr import ISO3_TO_ISO2, with_country

    assert ISO3_TO_ISO2["CHN"] == "CN" and ISO3_TO_ISO2["TWN"] == "TW"
    old = pd.DataFrame({"country_iso3": ["MYS", "PHL"], "gpr": [0.1, 0.2]})
    assert list(with_country(old)["country"]) == ["MY", "PH"]
