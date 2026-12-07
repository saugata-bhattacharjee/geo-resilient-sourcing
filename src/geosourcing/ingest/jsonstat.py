"""Parse JSON-stat 2.0, the format Eurostat's Statistics API returns."""

from __future__ import annotations

import numpy as np
import pandas as pd


def _codes_in_order(category: dict) -> list[str]:
    index = category.get("index")
    if index is None:  # a single category may come without an index
        return list(category.get("label", {}))
    if isinstance(index, list):
        return index
    return [code for code, _ in sorted(index.items(), key=lambda kv: kv[1])]


def jsonstat_to_frame(doc: dict, labels: bool = False) -> pd.DataFrame:
    """Turn a JSON-stat 2.0 dataset into a long table: one column per dimension plus `value`.

    Missing cells (not in `value`) are dropped. With `labels=True`, a
    `<dimension>_label` column is added for each dimension.
    """
    dims: list[str] = doc["id"]
    sizes: list[int] = doc["size"]
    codes = [_codes_in_order(doc["dimension"][d]["category"]) for d in dims]

    raw = doc.get("value", {})
    if isinstance(raw, list):
        flat = np.array([i for i, v in enumerate(raw) if v is not None], dtype=int)
        vals = np.array([v for v in raw if v is not None], dtype=float)
    else:
        flat = np.array([int(k) for k in raw], dtype=int)
        vals = np.array(list(raw.values()), dtype=float)

    if flat.size == 0:
        return pd.DataFrame(columns=[*dims, "value"])

    positions = np.unravel_index(flat, sizes)
    df = pd.DataFrame(
        {
            d: np.asarray(c, dtype=object)[pos]
            for d, c, pos in zip(dims, codes, positions, strict=False)
        }
    )
    df["value"] = vals
    if labels:
        for d in dims:
            lab = doc["dimension"][d]["category"].get("label", {})
            df[f"{d}_label"] = df[d].map(lab)
    return df
