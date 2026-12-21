"""From the disruption catalogue (config/disruptions.yaml) to the model's country risk numbers.

For each supplier region the model needs
  p_disruption         chance per year that our supply from the region is cut
  outage_weeks_median  typical length of a cut (lognormal median)
and, for all regions together, outage_sigma (spread of lengths).

Method (kept simple so it can be explained in the paper):
1. Each event counts with a weight for its scope (country 1.0, region 0.75,
   company 0.5): the chance that our own supplier was among those hit.
2. Yearly rate = (weighted events + 0.5) / years: the Jeffreys estimate for a
   Poisson rate, which gives a region with no events a small, non-zero rate.
   Chance per year p = 1 - exp(-rate). The range (low, high) is the 5% and 95%
   quantile of the Jeffreys posterior, Gamma(weighted events + 0.5, years).
3. Each event's length in "equivalent weeks of full cutoff" is
   stop_weeks + ramp_weeks x ramp_loss.
4. Outage length per region: the geometric mean of its events, shrunk towards the
   all-event geometric mean as if the all-event value were one more event (so a
   region with one event is not decided by that event alone; with none it is the
   all-event value). Spread sigma: standard deviation of log lengths, all events.
"""

from __future__ import annotations

import datetime as dt
from functools import lru_cache
from pathlib import Path

import numpy as np
import pandas as pd
import yaml
from pydantic import BaseModel, Field
from scipy import stats

from geosourcing.config import ROOT

CATALOGUE_FILE = ROOT / "config" / "disruptions.yaml"


class Source(BaseModel):
    title: str
    url: str


class Event(BaseModel):
    id: str
    name: str
    region: str
    start: dt.date
    cause: str
    scope: str
    chips: str = ""
    stop_weeks: float = Field(ge=0)
    ramp_weeks: float = Field(ge=0)
    ramp_loss: float = Field(default=0.5, ge=0, le=1)
    emdat: str | None = None
    sources: list[Source] = Field(min_length=1)

    @property
    def equivalent_weeks(self) -> float:
        return self.stop_weeks + self.ramp_weeks * self.ramp_loss


class Excluded(BaseModel):
    id: str
    name: str
    reason: str
    sources: list[Source] = []


class Catalogue(BaseModel):
    meta: dict
    events: list[Event]
    excluded: list[Excluded] = []

    @property
    def years(self) -> int:
        first, last = self.meta["window"]
        return int(last) - int(first) + 1

    @property
    def weights(self) -> dict[str, float]:
        return dict(self.meta["scope_weights"])

    def table(self) -> pd.DataFrame:
        rows = []
        for e in self.events:
            rows.append(
                {
                    **e.model_dump(exclude={"sources"}),
                    "equivalent_weeks": e.equivalent_weeks,
                    "weight": self.weights[e.scope],
                    "source": e.sources[0].title,
                    "source_url": e.sources[0].url,
                    "n_sources": len(e.sources),
                }
            )
        return pd.DataFrame(rows).sort_values("start").reset_index(drop=True)


@lru_cache(maxsize=4)
def _load(path: str) -> Catalogue:
    with open(path, encoding="utf-8") as f:
        return Catalogue.model_validate(yaml.safe_load(f))


def load_catalogue(path: Path = CATALOGUE_FILE) -> Catalogue:
    return _load(str(path))


def estimate(
    cat: Catalogue,
    codes: list[str],
    weights: dict[str, float] | None = None,
    quantiles: tuple[float, float] = (0.05, 0.95),
) -> pd.DataFrame:
    """Country risk numbers per region, with the inputs that produced them."""
    weights = weights or cat.weights
    ev = cat.table()
    ev = ev[ev["region"].isin(codes)].copy()
    ev["weight"] = ev["scope"].map(weights)
    logs = np.log(ev["equivalent_weeks"].clip(lower=0.5))
    pooled_mu, sigma = float(logs.mean()), float(logs.std(ddof=1))
    years = cat.years

    rows = []
    for code in codes:
        mine = ev[ev["region"] == code]
        k = float(mine["weight"].sum())
        shape = k + 0.5
        rate = shape / years
        lo_rate, hi_rate = (stats.gamma.ppf(q, shape, scale=1 / years) for q in quantiles)
        n = len(mine)
        mu = (np.log(mine["equivalent_weeks"].clip(lower=0.5)).sum() + pooled_mu) / (n + 1)
        half = sigma / np.sqrt(n + 1)
        rows.append(
            {
                "region": code,
                "events": n,
                "weighted_events": k,
                "rate_per_year": rate,
                "p": 1 - np.exp(-rate),
                "p_low": 1 - np.exp(-lo_rate),
                "p_high": 1 - np.exp(-hi_rate),
                "weeks_median": float(np.exp(mu)),
                "weeks_low": float(np.exp(mu - half)),
                "weeks_high": float(np.exp(mu + half)),
                "event_ids": ", ".join(mine["id"]),
            }
        )
    out = pd.DataFrame(rows).set_index("region")
    out.attrs.update({"sigma": sigma, "pooled_weeks": float(np.exp(pooled_mu)), "years": years})
    return out


def rounded(est: pd.DataFrame) -> dict[str, dict[str, float]]:
    """The values as written into assumptions.yaml (p to 3 decimals, weeks to 1)."""
    out = {}
    for code, r in est.iterrows():
        out[code] = {
            "p": round(r["p"], 3),
            "p_low": max(round(r["p_low"], 3), 0.001),  # keep a small non-zero floor
            "p_high": round(r["p_high"], 3),
            "weeks": round(r["weeks_median"], 1),
            "weeks_low": round(r["weeks_low"], 1),
            "weeks_high": round(r["weeks_high"], 1),
        }
    return out
