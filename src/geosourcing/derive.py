"""From downloaded data to model inputs: the link between steps 1 and 2 of the app.

The YAML file holds what cannot be computed (sourced or assumed numbers). This
module adds what CAN be computed from the data in data/processed:

1. "Germany 2025 (actual)": Germany's real supplier mix for discrete chips
   (Eurostat Comext), as a fourth portfolio. Taiwan and "Other" countries are not
   model regions, so the mix is rescaled over the six model regions and the share
   that was dropped is reported as `coverage`.
2. GPR-adjusted cutoff probabilities: each country's base probability times its
   current tension ratio (recent GPR against its own 10-year average), see
   `geosourcing.risk.country_risk`.

`load_model()` is what the dashboard calls. Without data files (for example in
CI) it falls back to the plain YAML, so the app and the tests always run.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path

import pandas as pd

from geosourcing.config import DATA_DIR, load_assumptions
from geosourcing.contracts import STATUS_LABELS, Assumptions, Param
from geosourcing.risk import country_risk
from geosourcing.risk.exposure import annual_values, shares

PROCESSED = DATA_DIR / "processed"
COMEXT_FILE = PROCESSED / "comext_de_imports_annual.parquet"
GPR_FILE = PROCESSED / "gpr_country_monthly.parquet"
GERMANY_MIX = "Germany 2025 (actual)"


@dataclass
class DataLinks:
    """What the data changed, for the Data & Sources page."""

    mix_year: int | None = None
    mix_raw: pd.Series | None = None  # shares of all buckets, incl. TW and Other
    mix_model: dict[str, float] = field(default_factory=dict)
    coverage: float | None = None  # share of imports covered by the model regions
    gpr_month: pd.Timestamp | None = None
    gpr_ratio: pd.Series | None = None
    p_before: dict[str, float] = field(default_factory=dict)
    p_after: dict[str, float] = field(default_factory=dict)
    notes: list[str] = field(default_factory=list)


def germany_mix(
    trade: pd.DataFrame, codes: list[str], year: int | None = None, group: str = "discrete"
) -> tuple[int, pd.Series, dict[str, float], float]:
    """Germany's import shares by model region for one year (default: latest).

    Returns (year, shares of every bucket, mix over model codes summing to 1,
    coverage = share of imports that falls into the model codes).
    """
    v = annual_values(trade, group)
    year = int(v["year"].max()) if year is None else int(year)
    s = shares(v[v["year"] == year], by="bucket").set_index("bucket")["share"]
    s = s.sort_values(ascending=False)
    covered = s.reindex(codes).fillna(0.0)
    coverage = float(covered.sum())
    if coverage <= 0:
        raise ValueError(f"no imports from the model regions in {year}")
    mix = {c: round(float(x / coverage), 4) for c, x in covered.items() if x > 0}
    # make the rounded shares sum to exactly 1
    biggest = max(mix, key=mix.get)
    mix[biggest] = round(mix[biggest] + 1 - sum(mix.values()), 4)
    return year, s, mix, coverage


def _scaled(param: Param, factor: float) -> Param:
    """The same parameter with base, low and high multiplied (kept within [0, 1])."""

    def f(x):
        return None if x is None else min(1.0, x * factor)

    note = f"{param.source} | x{factor:.2f} for current geopolitical tension (GPR)"
    return param.model_copy(
        update={"base": f(param.base), "low": f(param.low), "high": f(param.high), "source": note}
    )


def apply_data(
    a: Assumptions,
    trade: pd.DataFrame | None = None,
    gpr: pd.DataFrame | None = None,
    use_gpr: bool | None = None,
) -> tuple[Assumptions, DataLinks]:
    """Return a copy of the assumptions with the data-derived parts added."""
    links = DataLinks()
    portfolios = dict(a.portfolios)
    countries = dict(a.countries)

    if trade is not None:
        year, raw, mix, coverage = germany_mix(trade, a.codes)
        links.mix_year, links.mix_raw, links.mix_model, links.coverage = year, raw, mix, coverage
        portfolios = {GERMANY_MIX: mix, **portfolios}
        dropped = ", ".join(f"{k} {v:.1%}" for k, v in raw.items() if k not in a.codes)
        links.notes.append(
            f"Germany's {year} mix covers {coverage:.1%} of discrete-chip imports; "
            f"rescaled to 100% after leaving out regions outside the model ({dropped})."
        )

    use_gpr = a.gpr_link.enabled if use_gpr is None else use_gpr
    if gpr is not None:
        g = country_risk.with_eu(gpr)
        ratio = country_risk.gpr_ratio(g, a.gpr_link.recent_months, a.gpr_link.baseline_years)
        links.gpr_month = pd.Timestamp(gpr["month"].max())
        links.gpr_ratio = ratio
        p_base = pd.Series({c: a.countries[c].p_disruption.base for c in a.codes})
        p_new = country_risk.scale_probability(
            p_base, ratio, a.gpr_link.beta, a.gpr_link.floor, a.gpr_link.cap
        )
        links.p_before = p_base.to_dict()
        links.p_after = p_new.to_dict()
        if use_gpr:
            for c in a.codes:
                factor = float(p_new[c] / p_base[c]) if p_base[c] else 1.0
                countries[c] = countries[c].model_copy(
                    update={"p_disruption": _scaled(countries[c].p_disruption, factor)}
                )
            links.notes.append(
                f"Cutoff probabilities scaled by GPR tension up to {links.gpr_month:%b %Y} "
                f"(beta {a.gpr_link.beta}, limits {a.gpr_link.floor}-{a.gpr_link.cap})."
            )

    meta = {**a.meta, "data_links": links.notes}
    derived = a.model_copy(update={"portfolios": portfolios, "countries": countries, "meta": meta})
    return Assumptions.model_validate(derived.model_dump()), links


def _read(path: Path) -> pd.DataFrame | None:
    return pd.read_parquet(path) if path.exists() else None


def load_model(use_gpr: bool | None = None) -> tuple[Assumptions, DataLinks]:
    """Assumptions plus everything the downloaded data can add (if the files exist)."""
    from geosourcing.ingest.gpr import with_country

    a = load_assumptions()
    trade = _read(COMEXT_FILE)
    gpr = _read(GPR_FILE)
    if gpr is not None and "country" not in gpr:
        gpr = with_country(gpr)
    return apply_data(a, trade, gpr, use_gpr)


def parameter_table(a: Assumptions) -> pd.DataFrame:
    """One row per model number: what it is, its value and range, status and source."""
    rows = []
    for path, p in a.params().items():
        section, key, *rest = path.split(".")
        if section == "countries":
            subject = a.countries[key].name
        elif section == "blocs":
            subject = a.blocs[key].name
        else:
            subject = "Buyer"
        rows.append(
            {
                "path": path,
                "group": {"buyer": "Buyer", "countries": "Country", "blocs": "Shared shock"}[
                    section
                ],
                "subject": subject,
                "parameter": (rest[0] if rest else key).replace("_", " "),
                "base": p.base,
                "low": p.low,
                "high": p.high,
                "unit": p.unit,
                "status": STATUS_LABELS[p.status],
                "source": p.source,
            }
        )
    return pd.DataFrame(rows)
