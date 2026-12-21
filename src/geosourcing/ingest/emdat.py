"""EM-DAT (CRED / UCLouvain): from the downloaded XLSX to a local table of disasters.

EM-DAT is free for non-commercial use after registration, so it cannot be
downloaded by code: the file is saved by hand in data/raw/emdat/ (see the README
there). The table made here stays on this computer; git ignores it.

Output: data/processed/emdat_events.parquet, one row per disaster and country,
with the model region ("CN", "EU", ...) or "other".
"""

from __future__ import annotations

from pathlib import Path

import pandas as pd

from geosourcing.ingest.store import RAW, save_table
from geosourcing.risk.exposure import EU27

FOLDER = RAW / "emdat"
ISO3_TO_REGION = {"CHN": "CN", "MYS": "MY", "PHL": "PH", "JPN": "JP", "USA": "US", "TWN": "TW"}
ISO2_FROM_ISO3 = {  # EU members, ISO3 -> ISO2, to match exposure.EU27
    "AUT": "AT",
    "BEL": "BE",
    "BGR": "BG",
    "HRV": "HR",
    "CYP": "CY",
    "CZE": "CZ",
    "DNK": "DK",
    "EST": "EE",
    "FIN": "FI",
    "FRA": "FR",
    "DEU": "DE",
    "GRC": "GR",
    "HUN": "HU",
    "IRL": "IE",
    "ITA": "IT",
    "LVA": "LV",
    "LTU": "LT",
    "LUX": "LU",
    "MLT": "MT",
    "NLD": "NL",
    "POL": "PL",
    "PRT": "PT",
    "ROU": "RO",
    "SVK": "SK",
    "SVN": "SI",
    "ESP": "ES",
    "SWE": "SE",
}
COLUMNS = {
    "DisNo.": "disno",
    "Disaster Group": "group",
    "Disaster Type": "type",
    "Disaster Subtype": "subtype",
    "ISO": "iso3",
    "Country": "country",
    "Location": "location",
    "Start Year": "year",
    "Start Month": "month",
    "Start Day": "day",
    "Total Deaths": "deaths",
    "Total Affected": "affected",
    "Total Damage, Adjusted ('000 US$)": "damage_adj_kusd",
}


def region_of(iso3: str) -> str:
    if iso3 in ISO3_TO_REGION:
        return ISO3_TO_REGION[iso3]
    if ISO2_FROM_ISO3.get(iso3) in EU27:
        return "EU"
    return "other"


def latest_file(folder: Path = FOLDER) -> Path:
    files = sorted(folder.glob("*.xlsx"), key=lambda p: p.stat().st_mtime)
    if not files:
        raise FileNotFoundError(f"No EM-DAT file in {folder}. See {folder / 'README.md'}.")
    return files[-1]


def tidy(path: Path) -> pd.DataFrame:
    raw = pd.read_excel(path, sheet_name="EM-DAT Data")
    df = raw[list(COLUMNS)].rename(columns=COLUMNS)
    df["region"] = df["iso3"].map(region_of)
    for col in ("year", "month", "day", "deaths", "affected", "damage_adj_kusd"):
        df[col] = pd.to_numeric(df[col], errors="coerce")
    return df


def run(folder: Path = FOLDER) -> pd.DataFrame:
    df = tidy(latest_file(folder))
    save_table(df, "emdat_events")
    return df
