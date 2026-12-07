"""Import concentration (answers RQ1: how exposed is Germany to single countries?)."""

from __future__ import annotations

import pandas as pd


def import_shares(
    trade: pd.DataFrame, by: list[str] | None = None, value_col: str = "value"
) -> pd.DataFrame:
    """Share of each partner in total imports, within each group (e.g. year x product).

    `trade` needs a `partner` column and a value column.
    """
    by = by or []
    df = trade.copy()
    total = df.groupby(by)[value_col].transform("sum") if by else df[value_col].sum()
    df["share"] = df[value_col] / total
    return df


def hhi(shares: pd.Series) -> float:
    """Herfindahl-Hirschman index on the 0 to 10,000 scale.

    One country with 100% -> 10,000. Four equal countries -> 2,500.
    The US merger guidelines call markets above 1,800 highly concentrated.
    """
    s = shares.dropna()
    if s.empty:
        return float("nan")
    if s.max() <= 1.0 + 1e-9:
        s = s * 100
    return float((s**2).sum())
