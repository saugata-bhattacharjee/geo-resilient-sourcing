"""Statista downloads (SRH licence): from the XLSX files in data/raw/statista/ to one tidy table.

Statista files cannot be downloaded by code, so this adapter reads the files a
person saved by hand (see data/raw/statista/README.md). Each normal Statista
chart export has a "Data" sheet and an "About this data" sheet; the Market
Insights export has one sheet per indicator (Revenue, Volume, Price, ...).

Output: data/processed/statista_facts.parquet, one row per number, with
stat_id, title, series, period, value, unit, forecast flag, original source,
source link and release date, so every figure in the paper can be traced.
The table stays on this computer: Statista content is licensed and git ignores it.
"""

from __future__ import annotations

import re
from pathlib import Path

import pandas as pd

from geosourcing.ingest.store import RAW, save_table

FOLDER = RAW / "statista"
MARKET_INSIGHTS_FILE = "statista_discrete_market_insights.xlsx"
MI_ID = "market_insights_discrete"
MI_SHEETS = {"Revenue": "billion USD", "Volume": "billion units", "Price": "USD per unit"}


def _about(path: Path) -> dict[str, str]:
    """The 'About this data' sheet as a dict (Title, Source(s), Source link, ...)."""
    sheet = pd.read_excel(path, sheet_name="About this data", header=None)
    out = {}
    for _, row in sheet.iterrows():
        if pd.notna(row.iloc[0]) and len(row) > 1 and pd.notna(row.iloc[1]):
            out[str(row.iloc[0]).strip()] = str(row.iloc[1]).strip()
    return out


def _period(label) -> tuple[str, bool]:
    """'2016*' -> ('2016', True): a star marks a forecast in Statista exports."""
    if isinstance(label, float) and label.is_integer():
        label = int(label)  # Excel may store a year as 2015.0
    text = str(label).strip()
    return text.rstrip("*").strip(), text.endswith("*")


def read_chart(path: Path) -> pd.DataFrame:
    """One Statista chart export: a 'Data' sheet with labels in the first column."""
    about = _about(path)
    data = pd.read_excel(path, sheet_name="Data", header=None)
    data = data.dropna(how="all").dropna(axis=1, how="all").reset_index(drop=True)
    # a value like "4.7*" is a forecast: strip the star and remember it
    starred = data.iloc[:, 1:].apply(lambda col: col.astype(str).str.strip().str.endswith("*"))
    values = data.iloc[:, 1:].apply(
        lambda col: pd.to_numeric(col.astype(str).str.strip().str.rstrip("*"), errors="coerce")
    )
    body = data[values.notna().any(axis=1)]
    header_rows = data[values.notna().sum(axis=1) == 0]
    # the unit or series line is a header row with text in the first column
    texts = [str(x) for x in header_rows.iloc[:, 0] if pd.notna(x)]
    unit = texts[-1] if texts else ""
    names = [str(x) for x in data.iloc[0, 1:]] if data.iloc[0, 1:].notna().any() else []
    if not unit and len([n for n in names if n != "nan"]) == 1:
        unit = next(n for n in names if n != "nan")  # one series: its name says what it is
    rows = []
    for i, r in body.iterrows():
        period, forecast = _period(r.iloc[0])
        for j, v in enumerate(values.loc[i]):
            if pd.isna(v):
                continue
            series = names[j] if j < len(names) and names[j] != "nan" else unit
            rows.append(
                {
                    "period": period,
                    "series": series,
                    "value": float(v),
                    "forecast": forecast or bool(starred.loc[i].iloc[j]),
                }
            )
    df = pd.DataFrame(rows)
    stat_id = re.search(r"statista_(\d+)_", path.name)
    df["stat_id"] = stat_id.group(1) if stat_id else path.stem
    df["unit"] = about.get("Subheadline") or unit
    df["title"] = about.get("Title", "")
    df["source"] = about.get("Source", about.get("Sources", ""))
    df["source_link"] = about.get("Source link", "")
    df["release"] = about.get("Source release date", "")
    df["file"] = path.name
    return df


def _created_year(path: Path) -> int | None:
    """Year the Market Insights file was made; that year and later are estimates."""
    intro = pd.read_excel(path, sheet_name="Intro", header=None)
    hit = intro[intro.iloc[:, 0].astype(str).str.startswith("Created")]
    if hit.empty:
        return None
    found = re.search(r"(\d{4})", str(hit.iloc[0, 1]))
    return int(found.group(1)) if found else None


def read_market_insights(path: Path) -> pd.DataFrame:
    """Market Insights export: Revenue, Volume and Price rows by year.

    Market Insights marks no forecasts, so the year the file was created and all
    later years are flagged as forecasts here.
    """
    created = _created_year(path)
    rows = []
    for sheet, unit in MI_SHEETS.items():
        raw = pd.read_excel(path, sheet_name=sheet, header=None)
        years_row = raw[raw.iloc[:, 0].isna() & raw.iloc[:, 1:].notna().any(axis=1)].index
        if len(years_row) == 0:
            continue
        years = raw.loc[years_row[0], 1:]
        values = raw.loc[years_row[0] + 1, 1:]
        updated = raw[raw.iloc[:, 0].astype(str).str.startswith("Most recent update")]
        for year, value in zip(years, values, strict=False):
            if pd.notna(year) and pd.notna(value):
                rows.append(
                    {
                        "period": str(year).split(".")[0],
                        "series": f"Discrete semiconductors worldwide: {sheet.lower()}",
                        "value": float(value),
                        "forecast": created is not None and int(float(year)) >= created,
                        "unit": unit,
                        "release": str(updated.iloc[0, 1]) if len(updated) else "",
                    }
                )
    df = pd.DataFrame(rows)
    df["stat_id"] = MI_ID
    df["title"] = "Discrete Semiconductors - Worldwide (Statista Market Insights)"
    df["source"] = "Statista Market Insights"
    df["source_link"] = (
        "https://www.statista.com/outlook/tmo/semiconductors/discrete-semiconductors/worldwide/"
    )
    df["file"] = path.name
    return df


COLUMNS = [
    "stat_id",
    "title",
    "series",
    "period",
    "value",
    "unit",
    "forecast",
    "source",
    "source_link",
    "release",
    "file",
]


def tidy(folder: Path = FOLDER) -> pd.DataFrame:
    """Every Statista file in the folder as one table (empty if there are none)."""
    frames = []
    for path in sorted(folder.glob("statista_*.xlsx")):
        if path.name == MARKET_INSIGHTS_FILE:
            frames.append(read_market_insights(path))
        else:
            frames.append(read_chart(path))
    if not frames:
        return pd.DataFrame(columns=COLUMNS)
    return pd.concat(frames, ignore_index=True)[COLUMNS]


def run(folder: Path = FOLDER) -> pd.DataFrame:
    df = tidy(folder)
    if df.empty:
        raise FileNotFoundError(
            f"No Statista files in {folder}. Save them as described in {folder / 'README.md'}."
        )
    save_table(df, "statista_facts")
    return df
