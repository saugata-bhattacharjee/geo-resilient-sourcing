"""Caldara and Iacoviello Geopolitical Risk index, country-specific series.

Source page: https://www.matteoiacoviello.com/gpr.htm (CC BY; cite the site and
the download date). The monthly Excel file holds one column per country index;
we keep the recent country indexes (columns named GPRC_<ISO3>).

If the download URL changes, download the Excel file by hand from the source
page and run:  geosrc ingest gpr --file path/to/file.xls
"""

from __future__ import annotations

import io
import re
from pathlib import Path

import pandas as pd
import requests

from geosourcing.ingest.store import save_raw, save_table

URL = "https://www.matteoiacoviello.com/gpr_files/data_gpr_export.xls"
COUNTRY_COL = re.compile(r"^GPRC_([A-Z]{3})$")

# ISO3 (GPR file) -> ISO2 (Comext and the model). The GPR file covers 44
# countries; Malaysia, the Philippines and Taiwan are among them, Singapore is not.
ISO3_TO_ISO2 = {
    "ARG": "AR", "AUS": "AU", "BEL": "BE", "BRA": "BR", "CAN": "CA", "CHE": "CH",
    "CHL": "CL", "CHN": "CN", "COL": "CO", "DEU": "DE", "DNK": "DK", "EGY": "EG",
    "ESP": "ES", "FIN": "FI", "FRA": "FR", "GBR": "GB", "HKG": "HK", "HUN": "HU",
    "IDN": "ID", "IND": "IN", "ISR": "IL", "ITA": "IT", "JPN": "JP", "KOR": "KR",
    "MEX": "MX", "MYS": "MY", "NLD": "NL", "NOR": "NO", "PER": "PE", "PHL": "PH",
    "POL": "PL", "PRT": "PT", "RUS": "RU", "SAU": "SA", "SWE": "SE", "THA": "TH",
    "TUN": "TN", "TUR": "TR", "TWN": "TW", "UKR": "UA", "USA": "US", "VEN": "VE",
    "VNM": "VN", "ZAF": "ZA",
}  # fmt: skip


def parse(xls: bytes) -> pd.DataFrame:
    wide = pd.read_excel(io.BytesIO(xls))
    month_col = next(
        (c for c in wide.columns if str(c).lower() in {"month", "date"}), wide.columns[0]
    )
    country_cols = {
        c: COUNTRY_COL.match(str(c)).group(1) for c in wide.columns if COUNTRY_COL.match(str(c))
    }
    if not country_cols:
        raise ValueError(
            "No GPRC_<ISO3> columns found. Columns were:\n" + ", ".join(map(str, wide.columns))
        )
    long = wide[[month_col, *country_cols]].melt(
        id_vars=month_col, var_name="col", value_name="gpr"
    )
    long["country_iso3"] = long["col"].map(country_cols)
    long["month"] = pd.to_datetime(long[month_col])
    long["country"] = long["country_iso3"].map(ISO3_TO_ISO2)
    out = long.dropna(subset=["gpr"])[["month", "country", "country_iso3", "gpr"]]
    return out.reset_index(drop=True)


def with_country(gpr: pd.DataFrame) -> pd.DataFrame:
    """Add the ISO2 `country` column to a table saved by an older version."""
    if "country" not in gpr.columns:
        gpr = gpr.assign(country=gpr["country_iso3"].map(ISO3_TO_ISO2))
    return gpr


def run(file: str | Path | None = None, timeout: int = 120) -> pd.DataFrame:
    if file:
        content = Path(file).read_bytes()
    else:
        resp = requests.get(URL, timeout=timeout)
        resp.raise_for_status()
        content = resp.content
    save_raw("gpr", "data_gpr_export.xls", content)
    df = parse(content)
    save_table(df, "gpr_country_monthly")
    return df
