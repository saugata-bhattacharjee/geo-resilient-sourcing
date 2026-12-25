"""Step 5: what if? Stress tests and sensitivity analysis.

Stress tests replay one specific bad year (a real event or a plausible worse one)
for every mix. The sensitivity analysis moves one number at a time to its low and
high value and asks two questions:
  1. How much does the bad-year cost of today's German mix move? (what drives risk)
  2. Does the recommendation survive? (the best mix's China share and its saving)
All runs use the same random numbers (same seed), so only the changed number differs.
"""

from __future__ import annotations

from dataclasses import dataclass

import numpy as np
import pandas as pd

from geosourcing.derive import GERMANY_MIX, load_model
from geosourcing.model import ModelInputs, build_inputs
from geosourcing.optimise import optimise_portfolio
from geosourcing.optimise.report import LEVEL_OF_VIEW, as_mix
from geosourcing.risk import disruptions
from geosourcing.scenarios import replay_matrix, sample_outages
from geosourcing.simulate import portfolio_costs, summarise

BEST = "Best mix"


@dataclass(frozen=True)
class StressTest:
    key: str
    name: str
    weeks: dict[str, float]
    basis: str


def _weeks(event_id: str) -> float:
    t = disruptions.load_catalogue().table().set_index("id")
    return round(float(t.loc[event_id, "equivalent_weeks"]), 1)


ALL = ["CN", "MY", "PH", "JP", "EU", "US"]
EAST_ASIA = ["CN", "MY", "PH", "JP"]


def stress_tests() -> list[StressTest]:
    """The stress years. Real events take their length from the disruption catalogue."""
    nex, toh, mal, tex = (
        _weeks(e)
        for e in ("nexperia-2025", "tohoku-2011", "malaysia-lockdown-2021", "texas-freeze-2021")
    )
    return [
        StressTest("nexperia", "Nexperia 2025 again", {"CN": nex},
                   f"China's export ban on Nexperia, Oct-Nov 2025: {nex} weeks without chips (catalogue)"),
        StressTest("nexperia_long", "Nexperia, but six months", {"CN": 26},
                   "The same export ban, unresolved for half a year (our worse case)"),
        StressTest("tohoku", "Japan earthquake like 2011", {"JP": toh},
                   f"Tohoku 2011: {toh} weeks without chips from Renesas Naka (catalogue)"),
        StressTest("malaysia", "Malaysia lockdown like 2021", {"MY": mal},
                   f"COVID-19 third wave, June-Sept 2021: {mal} weeks (catalogue)"),
        StressTest("texas", "US freeze like Texas 2021", {"US": tex},
                   f"Texas winter storm, Feb 2021: {tex} weeks (catalogue)"),
        StressTest("pandemic", "Pandemic first wave", dict.fromkeys(ALL, 8.0),
                   "Every region cut for 8 weeks, like early 2020 (our assumption for the shared shock)"),
        StressTest("east_asia", "East Asia crisis (blockade)", dict.fromkeys(EAST_ASIA, 26.0),
                   "China, Malaysia, the Philippines and Japan cut for six months (stress scenario)"),
    ]  # fmt: skip


def base_model(view: str = "B", use_gpr: bool = True, levels: dict | None = None):
    a, _ = load_model(use_gpr)
    lv = {"buyer.shortage_cost_per_unit": LEVEL_OF_VIEW[view], **(levels or {})}
    return a, build_inputs(a, lv)


def stress_table(
    m: ModelInputs, mixes: dict[str, dict[str, float]], tests: list[StressTest] | None = None
) -> pd.DataFrame:
    """Cost of each stress year (rows) for each mix (columns), in EUR."""
    tests = tests or stress_tests()
    W = np.vstack([m.weights(mix) for mix in mixes.values()])
    rows = {t.name: portfolio_costs(m, replay_matrix(m, t.weeks), W)[0] for t in tests}
    return pd.DataFrame(rows, index=list(mixes)).T


def evaluate(
    m: ModelInputs,
    current: dict[str, float],
    n_years: int,
    seed: int,
    alpha: float = 0.95,
    lam: float = 0.6,
) -> dict[str, float]:
    """Headline numbers for one version of the model."""
    F = sample_outages(m, n_years, seed)
    best = as_mix(m.codes, optimise_portfolio(m, F, lam=lam, alpha=alpha).weights)
    s = summarise(m, F, {GERMANY_MIX: current, BEST: best}, alpha).set_index("portfolio")
    return {
        "germany_cvar": s.loc[GERMANY_MIX, "cvar"],
        "germany_expected": s.loc[GERMANY_MIX, "expected_cost"],
        "best_cvar": s.loc[BEST, "cvar"],
        "best_expected": s.loc[BEST, "expected_cost"],
        "saving": 1 - s.loc[BEST, "cvar"] / s.loc[GERMANY_MIX, "cvar"],
        **{f"best_{c}": best.get(c, 0.0) for c in m.codes},
    }  # fmt: skip


def _scaled_p(m: ModelInputs, factors: dict[str, float]) -> ModelInputs:
    p = m.p.copy()
    for c, f in factors.items():
        p[m.codes.index(c)] = min(1.0, p[m.codes.index(c)] * f)
    return m.with_values(p=p)


def special_cases(view: str = "B") -> list[tuple[str, str, ModelInputs]]:
    """Checks that are not a single low/high number: (label, side, model)."""
    a, m = base_model(view)
    _, m_hist = base_model(view, use_gpr=False)
    cat = disruptions.load_catalogue()
    est = disruptions.estimate(cat, a.codes)
    out = [("Today's tension (GPR) switched off", "low", m_hist)]
    ph_like_my = m.p.copy()
    ph_like_my[m.codes.index("PH")] = m.p[m.codes.index("MY")]
    out.append(("Philippines as risky as Malaysia", "high", m.with_values(p=ph_like_my)))
    for w, side in ((0.25, "low"), (1.0, "high")):
        alt = disruptions.estimate(cat, a.codes, {**cat.weights, "company": w})
        out.append((f"Single-company events weigh {w:g} (base 0.5)", side,
                    _scaled_p(m, (alt["p"] / est["p"]).to_dict())))  # fmt: skip
    return out


PLAIN = {
    "safety stock weeks": "Safety stock (weeks)",
    "holding cost rate": "Cost of holding stock",
    "shortage cost per unit": "Cost of a missing chip (views A / C)",
    "outage sigma": "Spread of cutoff lengths",
    "price": "price",
    "p disruption": "chance of a cutoff",
    "outage weeks median": "length of a cutoff",
}


def label(path: str, a) -> str:
    section, key, *rest = path.split(".")
    field = (rest[0] if rest else key).replace("_", " ")
    if section == "buyer":
        return PLAIN.get(field, field)
    subject = a.countries[key].name if section == "countries" else a.blocs[key].name
    return f"{subject}: {PLAIN.get(field, field)}"


def sensitivity(
    view: str = "B", n_years: int = 10_000, alpha: float = 0.95, lam: float = 0.6, progress=None
) -> pd.DataFrame:
    """One row per number and side (low/high), plus the special cases, plus the base."""
    a, m0 = base_model(view)
    current = a.portfolios[GERMANY_MIX]
    seed = a.simulation.seed
    rows = [{"number": "Base case", "path": "base", "side": "base",
             **evaluate(m0, current, n_years, seed, alpha, lam)}]  # fmt: skip
    params = {p: v for p, v in a.params().items() if v.low is not None and v.high is not None}
    params.pop("buyer.shortage_cost_per_unit", None)  # the A / C views, run below
    jobs = [(p, s) for p in params for s in ("low", "high")]
    jobs += [("buyer.shortage_cost_per_unit", s) for s in ("low", "high")]
    total = len(jobs) + 4
    for i, (path, side) in enumerate(jobs):
        if path == "buyer.shortage_cost_per_unit":
            _, m = base_model("A" if side == "low" else "C")
        else:
            _, m = base_model(view, levels={path: side})
        rows.append({"number": label(path, a), "path": path, "side": side,
                     **evaluate(m, current, n_years, seed, alpha, lam)})  # fmt: skip
        if progress:
            progress((i + 1) / total)
    for j, (name, side, m) in enumerate(special_cases(view)):
        rows.append({"number": name, "path": "special", "side": side,
                     **evaluate(m, current, n_years, seed, alpha, lam)})  # fmt: skip
        if progress:
            progress((len(jobs) + j + 1) / total)
    return pd.DataFrame(rows)


def tornado(sens: pd.DataFrame, column: str = "germany_cvar", top: int = 12) -> pd.DataFrame:
    """Low and high result per number, as a change against the base, largest swing first."""
    base = sens.loc[sens["side"] == "base", column].iloc[0]
    d = sens[sens["side"] != "base"].copy()
    d["change"] = d[column] - base
    wide = d.pivot_table(index="number", columns="side", values="change", aggfunc="first")
    wide = wide.reindex(columns=["low", "high"])
    wide["swing"] = wide.abs().max(axis=1)
    return wide.sort_values("swing", ascending=False).head(top)


def robustness(sens: pd.DataFrame, codes: list[str]) -> pd.DataFrame:
    """Per country: the best mix's share in the base case, and its lowest and highest
    share over all the checks."""
    base = sens[sens["side"] == "base"].iloc[0]
    rest = sens[sens["side"] != "base"]
    return pd.DataFrame(
        {
            "base": [base[f"best_{c}"] for c in codes],
            "low": [rest[f"best_{c}"].min() for c in codes],
            "high": [rest[f"best_{c}"].max() for c in codes],
        },
        index=codes,
    )
