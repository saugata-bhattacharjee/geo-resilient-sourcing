"""Eurostat Comext: German chip imports by partner country.

Dataset DS-045409 (EU trade since 1988 by HS2-4-6 and CN8), served by the
Comext endpoint of Eurostat's Statistics API. Comext refuses unfiltered
downloads, so each request fixes reporter, product, flow and indicator.

Why six-digit codes for HS 8541: the four-digit heading 8541 also holds LEDs
and solar cells and modules (8541.40 until 2021; 8541.41 to 8541.49 from 2022).
In the first download (Dec 2026) solar dominated it: China's 8541 imports were
worth about EUR 12 per kg, the Netherlands' about EUR 3 per kg, against
EUR 400 to 1,300 per kg for real chips. We therefore download the chip
sub-headings one by one and leave out the photosensitive group.

Docs: https://ec.europa.eu/eurostat/web/user-guides/data-browser/api-data-access/api-getting-started/comext-database
"""

from __future__ import annotations

import pandas as pd
import requests

from geosourcing.ingest.jsonstat import jsonstat_to_frame
from geosourcing.ingest.store import save_raw, save_table

BASE = "https://ec.europa.eu/eurostat/api/comext/dissemination/statistics/1.0/data"
DATASET = "DS-045409"

# Discrete semiconductors without LEDs and solar (HS 2017 and HS 2022 codes;
# a code that did not exist in a year simply returns no values for it).
DISCRETES = {
    "854110": "Diodes (not photosensitive or LED)",
    "854121": "Transistors < 1 W",
    "854129": "Transistors >= 1 W",
    "854130": "Thyristors, diacs, triacs",
    "854150": "Other semiconductor devices (HS 2017)",
    "854151": "Semiconductor-based transducers (HS 2022)",
    "854159": "Other semiconductor devices (HS 2022)",
    "854160": "Mounted piezo-electric crystals",
    "854190": "Parts of 8541",
}
# Integrated circuits: the four-digit heading is clean.
ICS = {"8542": "Electronic integrated circuits"}
PRODUCTS = {**DISCRETES, **ICS}

# Used only if Comext refuses a request without a partner filter.
FALLBACK_PARTNERS = [
    "CN", "TW", "MY", "PH", "JP", "KR", "US", "SG", "TH", "VN", "IN", "HK",
    "NL", "FR", "IT", "AT", "IE", "CZ", "HU", "MT", "GB", "CH", "IL", "MX",
]  # fmt: skip
INDICATORS = ["VALUE_IN_EUROS", "QUANTITY_IN_100KG"]


def product_group(code: str) -> str:
    """'ic', 'discrete', 'photosensitive' (LEDs and solar, excluded) or
    'discrete_incl_pv' for the old four-digit 8541 download."""
    code = str(code)
    if code.startswith("8542"):
        return "ic"
    if code == "8541":
        return "discrete_incl_pv"
    if code.startswith("85414"):
        return "photosensitive"
    if code.startswith("8541"):
        return "discrete"
    return "other"


def build_params(
    product: str,
    indicator: str,
    freq: str = "A",
    reporter: str = "DE",
    flow: str = "1",
    partners: list[str] | None = None,
):
    """Query parameters. `partners=None` asks for every partner country."""
    params = [
        ("format", "JSON"),
        ("lang", "en"),
        ("freq", freq),
        ("reporter", reporter),
        ("product", product),
        ("flow", flow),  # 1 = imports
        ("indicators", indicator),
    ]
    params += [("partner", p) for p in partners or []]
    return params


def _get(params, timeout: int):
    resp = requests.get(f"{BASE}/{DATASET}", params=params, timeout=timeout)
    if resp.status_code != 200:
        raise RuntimeError(
            f"Comext answered {resp.status_code} for {resp.url}\n{resp.text[:500]}\n"
            "Open the URL in a browser to see Eurostat's message."
        )
    return resp.json()


def fetch(product: str, indicator: str, freq: str = "A", timeout: int = 180) -> pd.DataFrame:
    try:
        doc = _get(build_params(product, indicator, freq), timeout)
    except Exception as first:  # fall back to the fixed partner list
        print(f"   all partners refused for {product} ({first}); using the fixed list")
        doc = _get(build_params(product, indicator, freq, partners=FALLBACK_PARTNERS), timeout)
    save_raw("comext", f"{DATASET}_{product}_{indicator}_{freq}.json", doc)
    df = jsonstat_to_frame(doc, labels=True)
    df["indicator"] = indicator
    return df


def tidy(df: pd.DataFrame) -> pd.DataFrame:
    """Keep the useful columns and add the product group."""
    keep = [
        c
        for c in [
            "time",
            "reporter",
            "partner",
            "partner_label",
            "product",
            "flow",
            "indicator",
            "value",
        ]
        if c in df.columns
    ]
    out = df[keep].rename(columns={"time": "period"})
    out["product"] = out["product"].astype(str)
    out["group"] = out["product"].map(product_group)
    return out


def run(freq: str = "A") -> pd.DataFrame:
    """Download all products and indicators, save one clean table, return it."""
    frames = []
    for p in PRODUCTS:
        for ind in INDICATORS:
            print(f"   {p} {ind}", flush=True)
            frames.append(fetch(p, ind, freq))
    df = tidy(pd.concat(frames, ignore_index=True))
    save_table(df, f"comext_de_imports_{'annual' if freq == 'A' else 'monthly'}")
    return df
