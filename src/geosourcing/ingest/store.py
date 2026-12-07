"""Local storage: raw downloads, clean Parquet tables and a DuckDB catalogue."""

from __future__ import annotations

import json
from datetime import date
from pathlib import Path

import duckdb
import pandas as pd

from geosourcing.config import DATA_DIR

RAW = DATA_DIR / "raw"
PROCESSED = DATA_DIR / "processed"
DB_PATH = DATA_DIR / "geosourcing.duckdb"


def save_raw(source: str, name: str, content: bytes | dict) -> Path:
    """Keep the exact downloaded file, dated, so every figure can be traced back."""
    folder = RAW / source / date.today().isoformat()
    folder.mkdir(parents=True, exist_ok=True)
    path = folder / name
    if isinstance(content, dict):
        path.write_text(json.dumps(content), encoding="utf-8")
    else:
        path.write_bytes(content)
    return path


def save_table(df: pd.DataFrame, name: str) -> Path:
    PROCESSED.mkdir(parents=True, exist_ok=True)
    path = PROCESSED / f"{name}.parquet"
    df.to_parquet(path, index=False)
    return path


def load_table(name: str) -> pd.DataFrame | None:
    path = PROCESSED / f"{name}.parquet"
    return pd.read_parquet(path) if path.exists() else None


def refresh_catalogue() -> list[str]:
    """Expose every Parquet table as a DuckDB view, for SQL in notebooks or the app."""
    names = sorted(p.stem for p in PROCESSED.glob("*.parquet"))
    with duckdb.connect(str(DB_PATH)) as con:
        for n in names:
            con.execute(
                f"CREATE OR REPLACE VIEW {n} AS SELECT * FROM read_parquet('{PROCESSED / n}.parquet')"
            )
    return names
