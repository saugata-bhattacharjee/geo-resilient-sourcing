"""US producer price index for semiconductors, via FRED (no key needed for CSV).

Default series: PCU33443344, "Producer Price Index by Industry: Semiconductor
and Related Device Manufacturing". Check the series on fred.stlouisfed.org on
the first pull and cite it with the download date.
"""

from __future__ import annotations

import io

import pandas as pd
import requests

from geosourcing.ingest.store import save_raw, save_table

SERIES = "PCU33443344"
URL = "https://fred.stlouisfed.org/graph/fredgraph.csv"


def run(series: str = SERIES, timeout: int = 60) -> pd.DataFrame:
    resp = requests.get(URL, params={"id": series}, timeout=timeout)
    resp.raise_for_status()
    save_raw("fred", f"{series}.csv", resp.content)
    df = pd.read_csv(io.BytesIO(resp.content))
    df.columns = ["date", "value"]
    df["date"] = pd.to_datetime(df["date"])
    df["value"] = pd.to_numeric(df["value"], errors="coerce")
    df["series"] = series
    df = df.dropna(subset=["value"])
    save_table(df, f"ppi_{series.lower()}")
    return df
