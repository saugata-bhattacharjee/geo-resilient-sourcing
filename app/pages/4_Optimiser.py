"""Optimiser: which mix of supplier regions is best, and what does safety cost?

Step 4 of the build plan. The same 10,000 simulated years are used for every
mix (common random numbers), so differences between mixes are real, not luck.
The optimiser is the CVaR linear programme of Rockafellar and Uryasev (2000) in
src/geosourcing/optimise/cvar_lp.py.
"""

from __future__ import annotations

import pandas as pd
import plotly.graph_objects as go
import streamlit as st

from geosourcing.derive import GERMANY_MIX, load_model
from geosourcing.model import build_inputs
from geosourcing.optimise import efficient_frontier, optimise_portfolio
from geosourcing.optimise.report import LEVEL_OF_VIEW, as_mix, compare, mix_change
from geosourcing.risk.costs import load_inputs
from geosourcing.scenarios import sample_outages
from geosourcing.simulate import summarise

st.set_page_config(page_title="Optimiser · Geo-resilient chip sourcing", layout="wide")

INK, MUTED, GRID, ACCENT, GREY = "#14212E", "#5B6670", "#E5E1D8", "#B04A08", "#B8BEC6"
CHOSEN = "Chosen mix"

a0, _ = load_model()
names = {c: a0.countries[c].name for c in a0.codes}
views = load_inputs()["shortage"]["views"]

# --- Settings ------------------------------------------------------------------------
with st.sidebar:
    st.header("Settings")
    view = st.radio(
        "Who pays when a missing chip stops the car plant?",
        ["A", "B", "C"],
        index=1,
        format_func=lambda v: {
            "A": "A: only we (Tier-1) lose our profit",
            "B": "B: we also pay the carmaker's loss (base)",
            "C": "C: the whole car's revenue is lost",
        }[v],
        help="Sets the cost of one missing chip. "
        + " ".join(f"{k}: {t}" for k, t in views.items()),
    )
    use_gpr = st.toggle("Include today's geopolitical tension (GPR)", value=True)
    tail = st.select_slider(
        "What counts as a bad year?", ["worst 10%", "worst 5%", "worst 1%"], value="worst 5%"
    )
    alpha = {"worst 10%": 0.90, "worst 5%": 0.95, "worst 1%": 0.99}[tail]
    n_years = st.select_slider("Simulated years", [2_000, 5_000, 10_000], value=10_000)
    with st.expander("Capacity limits (max share per region)"):
        st.caption("No region can supply more than this. Defaults from config/assumptions.yaml.")
        caps = {
            c: st.slider(
                names[c], 0, 100, int(round(a0.countries[c].max_share * 100)), 5, key=f"cap_{c}"
            )
            / 100
            for c in a0.codes
        }
    if sum(caps.values()) < 1:
        st.error("The limits add up to less than 100%: no mix can meet them.")
        st.stop()


@st.cache_resource(show_spinner="Simulating years…")
def setup(view: str, use_gpr: bool, n_years: int, caps: tuple):
    a, _ = load_model(use_gpr)
    m = build_inputs(a, {"buyer.shortage_cost_per_unit": LEVEL_OF_VIEW[view]})
    m = m.with_values(max_share=pd.Series(dict(caps)).reindex(a.codes).to_numpy())
    F = sample_outages(m, n_years, a.simulation.seed)
    return a, m, F


@st.cache_data(show_spinner="Finding the best mixes…")
def frontier(view, use_gpr, n_years, caps, alpha):
    _, m, F = setup(view, use_gpr, n_years, caps)
    return efficient_frontier(m, F, alpha, n_points=11)


@st.cache_data(show_spinner=False)
def best(view, use_gpr, n_years, caps, alpha, lam):
    _, m, F = setup(view, use_gpr, n_years, caps)
    return optimise_portfolio(m, F, lam=lam, alpha=alpha).weights


key = (view, use_gpr, n_years, tuple(sorted(caps.items())), alpha)
a, m, F = setup(*key[:4])
fr = frontier(*key)

st.title("Optimiser")
st.caption(
    "Which mix of supplier regions gives the lowest cost in normal years and in bad years? "
    f"Every mix below is tested on the same {n_years:,} simulated years. "
    f"Cost of a missing chip: €{m.shortage_cost:.2f} (view {view}); a bad year = the {tail} of years."
)

# --- Step 1: choose how careful ---------------------------------------------------------
st.subheader("1 · How careful do you want to be?")
care = st.slider(
    "Weight on bad years (0% = only the average year counts, 100% = only the bad years count)",
    0,
    100,
    60,
    10,
)
lam = care / 100
w = best(*key, lam)
chosen_mix = as_mix(m.codes, w)
portfolios = {**a.portfolios, CHOSEN: chosen_mix}
summary = summarise(m, F, portfolios, alpha)
delta = compare(summary, GERMANY_MIX, CHOSEN)
row = summary.set_index("portfolio").loc[CHOSEN]

k1, k2, k3 = st.columns(3)
k1.metric(
    "Average year",
    f"€{row['expected_cost'] / 1e6:.2f}M",
    f"{delta['expected_cost']:+.1%} vs Germany 2025",
    delta_color="inverse",
)
k2.metric(
    "Bad year (CVaR)",
    f"€{row['cvar'] / 1e6:.2f}M",
    f"{delta['cvar']:+.1%} vs Germany 2025",
    delta_color="inverse",
)
k3.metric(
    "Years with a shortage",
    f"{row['p_shortage']:.1%}",
    f"{delta['p_shortage_points']:+.1f} points vs Germany 2025",
    delta_color="inverse",
)

left, right = st.columns([1.15, 1])
with left:
    fig = go.Figure()
    fig.add_trace(
        go.Scatter(
            x=fr["expected_cost"] / 1e6,
            y=fr["cvar"] / 1e6,
            mode="lines+markers",
            line=dict(color=INK, width=2),
            marker=dict(size=6, color=INK),
            name="Best possible mixes (frontier)",
            customdata=(fr["lam"] * 100).round(),
            hovertemplate="weight %{customdata}%<br>"
            "average €%{x:.2f}M<br>bad year €%{y:.2f}M<extra></extra>",
        )
    )
    named = summary[summary["portfolio"] != CHOSEN]
    fig.add_trace(
        go.Scatter(
            x=named["expected_cost"] / 1e6,
            y=named["cvar"] / 1e6,
            mode="markers+text",
            marker=dict(size=11, color=GREY, line=dict(color=INK, width=1)),
            text=named["portfolio"],
            textposition="top center",
            name="Named mixes",
        )
    )
    fig.add_trace(
        go.Scatter(
            x=[row["expected_cost"] / 1e6],
            y=[row["cvar"] / 1e6],
            mode="markers",
            marker=dict(size=16, color=ACCENT, symbol="star"),
            name=f"Chosen mix ({care}%)",
        )
    )
    fig.update_layout(
        height=430,
        margin=dict(l=10, r=10, t=30, b=10),
        plot_bgcolor="white",
        title=dict(
            text="Average year against bad year (both in € million per year)", font=dict(size=14)
        ),
        xaxis_title="Average yearly cost (€M) → cheaper to the left",
        yaxis_title="Bad-year cost, CVaR (€M) → safer lower down",
        legend=dict(orientation="h", y=-0.22),
    )
    fig.update_xaxes(gridcolor=GRID)
    fig.update_yaxes(gridcolor=GRID)
    st.plotly_chart(fig, width="stretch")
    st.caption(
        "Every mix on the black line is 'efficient': no other mix is both cheaper on average and "
        "safer in bad years. A grey dot above the line can be improved on both counts."
    )

with right:
    change = mix_change(m.codes, names, a.portfolios[GERMANY_MIX], chosen_mix)
    fig2 = go.Figure()
    fig2.add_trace(
        go.Bar(
            y=change["Region"],
            x=change["Now"] * 100,
            orientation="h",
            name="Germany 2025 (actual)",
            marker_color=GREY,
        )
    )
    fig2.add_trace(
        go.Bar(
            y=change["Region"],
            x=change["Chosen mix"] * 100,
            orientation="h",
            name="Chosen mix",
            marker_color=ACCENT,
        )
    )
    caps_pct = [caps[c] * 100 for c in m.codes]
    fig2.add_trace(
        go.Scatter(
            y=change["Region"],
            x=caps_pct,
            mode="markers",
            name="Capacity limit",
            marker=dict(symbol="line-ns-open", size=18, color=MUTED),
        )
    )
    fig2.update_layout(
        barmode="group",
        height=430,
        margin=dict(l=10, r=10, t=30, b=10),
        plot_bgcolor="white",
        title=dict(text="Where to buy: now and in the chosen mix", font=dict(size=14)),
        xaxis_title="Share of chips bought (%)",
        yaxis=dict(autorange="reversed"),
        legend=dict(orientation="h", y=-0.22),
    )
    fig2.update_xaxes(gridcolor=GRID)
    st.plotly_chart(fig2, width="stretch")

st.dataframe(
    change.style.format({"Now": "{:.0%}", "Chosen mix": "{:.0%}", "Change (points)": "{:+.0f}"}),
    hide_index=True,
    width="stretch",
)

# --- Step 2: the full menu ----------------------------------------------------------------
st.subheader("2 · The full menu: what each level of care costs")
menu = fr.copy()
menu.insert(0, "Weight on bad years", (menu["lam"] * 100).round().astype(int).astype(str) + "%")
menu["Average year (€M)"] = menu["expected_cost"] / 1e6
menu["Bad year (€M)"] = menu["cvar"] / 1e6
menu = menu.rename(columns=names)[
    ["Weight on bad years", "Average year (€M)", "Bad year (€M)", *[names[c] for c in m.codes]]
]
st.dataframe(
    menu.style.format(
        {
            "Average year (€M)": "{:.2f}",
            "Bad year (€M)": "{:.2f}",
            **{names[c]: "{:.0%}" for c in m.codes},
        }
    ),
    hide_index=True,
    width="stretch",
)
cheapest, safest = fr.iloc[0], fr.iloc[-1]
st.caption(
    f"From the cheapest mix to the safest one, the average year rises by "
    f"{safest['expected_cost'] / cheapest['expected_cost'] - 1:.1%} while the bad year falls by "
    f"{1 - safest['cvar'] / cheapest['cvar']:.0%}. Rows that would repeat the same mix are left out."
)

# --- Step 3: what changes the answer ----------------------------------------------------------
st.subheader("3 · Does the answer depend on who pays for a line stop?")
rows = []
for v in "ABC":
    wv = best(v, use_gpr, n_years, key[3], alpha, lam)
    cost_v = setup(v, use_gpr, n_years, key[3])[1].shortage_cost
    rows.append(
        {
            "View": v,
            "Cost of a missing chip": cost_v,
            **{names[c]: s for c, s in zip(m.codes, wv, strict=True)},
        }
    )
by_view = pd.DataFrame(rows)
st.dataframe(
    by_view.style.format(
        {"Cost of a missing chip": "€{:.2f}", **{names[c]: "{:.0%}" for c in m.codes}}
    ),
    hide_index=True,
    width="stretch",
)
st.caption(
    f"Best mix at a {care}% weight on bad years, for each view. The cheaper a missing chip is for "
    "us, the more the optimiser buys from the cheapest region; when we carry the carmaker's loss "
    "too, it spreads purchases to avoid long cutoffs."
)

# --- Plain-words explanation ----------------------------------------------------------------
with st.expander("How the optimiser works, in plain words"):
    st.markdown(
        f"""
1. **Same years for everyone.** The model rolls {n_years:,} possible years once: in each year
   some regions are cut off for some weeks. Every mix is priced on exactly these years, so a
   difference between two mixes is never luck.
2. **Price of one year for a mix.** Chips bought × price, plus holding a {m.stock_weeks:.0f}-week
   safety stock, plus €{m.shortage_cost:.2f} for every chip that is missing once the stock runs out.
3. **Two scores per mix.** The *average year* (expected cost) and the *bad year* (CVaR): the
   average cost of the {tail} of years.
4. **The optimiser** searches all possible shares (each between 0% and its capacity limit, adding
   up to 100%) for the lowest of: (1 − weight) × average year + weight × bad year. The slider sets
   the weight. This search is a linear programme (Rockafellar and Uryasev, 2000), solved exactly.
5. **The frontier** is the best mix for every weight from 0% to 100%. Moving along it, you trade a
   slightly higher average year for a much lower bad year, until the extra safety becomes expensive.
"""
    )
