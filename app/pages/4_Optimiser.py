"""Step 3: the best way to buy. Which mix of supplier regions, and what does safety cost?

The same simulated years price every mix (common random numbers), so differences are real.
The optimiser is the CVaR linear programme of Rockafellar and Uryasev (2000) in
src/geosourcing/optimise/cvar_lp.py; the headline defaults live in geosourcing/headline.py.
"""

from __future__ import annotations

import pandas as pd
import plotly.graph_objects as go
import streamlit as st

from geosourcing import app_ui as ui
from geosourcing.derive import GERMANY_MIX, load_model
from geosourcing.headline import BEST, compute
from geosourcing.model import build_inputs
from geosourcing.optimise import efficient_frontier
from geosourcing.optimise.report import LEVEL_OF_VIEW, mix_change
from geosourcing.risk.costs import load_inputs
from geosourcing.scenarios import sample_outages

st.set_page_config(page_title="3 · The best way to buy", layout="wide")
ui.style()

a0, _ = load_model()
codes = a0.codes
views = load_inputs()["shortage"]["views"]
CARE = {
    "Cheapest": 0.0,
    "Mostly cheap": 0.2,
    "Balanced": 0.4,
    "Careful (recommended)": 0.6,
    "Safest": 1.0,
}

# --- Advanced settings (sidebar) ----------------------------------------------------------
with st.sidebar:
    st.subheader("Advanced settings")
    view = st.radio(
        "Who pays when a missing chip stops the car plant?",
        ["A", "B", "C"],
        index=1,
        format_func=lambda v: {
            "A": "A · only we lose our profit",
            "B": "B · we also pay the carmaker's loss",
            "C": "C · a whole car's revenue is lost",
        }[v],
        help=" ".join(f"{k}: {t}." for k, t in views.items()),
    )
    use_gpr = st.toggle(
        "Count today's tension",
        value=True,
        help="Raises each region's cutoff chance by its current geopolitical tension.",
    )
    tail = st.select_slider(
        "A bad year is…", ["worst 10%", "worst 5%", "worst 1%"], value="worst 5%"
    )
    alpha = {"worst 10%": 0.90, "worst 5%": 0.95, "worst 1%": 0.99}[tail]
    n_years = st.select_slider("Simulated years", [2_000, 5_000, 10_000], value=10_000)
    with st.expander("Capacity limits"):
        st.caption("The most any region can supply. Defaults from config/assumptions.yaml.")
        caps = {
            c: st.slider(
                ui.region(c), 0, 100, int(round(a0.countries[c].max_share * 100)), 5, key=f"cap_{c}"
            )
            / 100
            for c in codes
        }
    if sum(caps.values()) < 1:
        st.error("The limits add up to less than 100%: no mix can meet them.")
        st.stop()

caps_key = tuple(sorted(caps.items()))


@st.cache_resource(show_spinner="Simulating years and finding the best mix…")
def result(view, use_gpr, n_years, alpha, lam, caps_key):
    return compute(view, use_gpr, n_years, alpha, lam, dict(caps_key))


@st.cache_data(show_spinner="Drawing the trade-off curve…")
def frontier(view, use_gpr, n_years, alpha, caps_key):
    a, _ = load_model(use_gpr)
    m = build_inputs(a, {"buyer.shortage_cost_per_unit": LEVEL_OF_VIEW[view]})
    m = m.with_values(max_share=pd.Series(dict(caps_key)).reindex(a.codes).to_numpy())
    return efficient_frontier(m, sample_outages(m, n_years, a.simulation.seed), alpha, n_points=11)


# --- The question and the choice ---------------------------------------------------------------
care_label = st.session_state.get("care", "Careful (recommended)")
h = result(view, use_gpr, n_years, alpha, CARE[care_label], caps_key)
now, best = h.row(GERMANY_MIX), h.row(BEST)
d_cost = best["expected_cost"] - now["expected_cost"]
d_cvar = best["cvar"] - now["cvar"]
change = mix_change(codes, {c: ui.region(c) for c in codes}, h.current_mix, h.best_mix)
biggest = change.loc[change["Change (points)"].abs().idxmax()]

ui.hero(
    "Step 3 of 4 · The best way to buy",
    "Which mix of countries should we buy from?",
    f"With a <b>{care_label.split(' (')[0].lower()}</b> buyer in mind, the best mix costs "
    f"{ui.eur_k(abs(d_cost))} {'more' if d_cost > 0 else 'less'} in a normal year than today's, "
    f"and <b>{ui.eur_k(abs(d_cvar))} {'less' if d_cvar < 0 else 'more'} in a bad year</b>. "
    f"The biggest change: {biggest['Region']} {biggest['Change (points)']:+.0f} percentage points.",
)

st.select_slider(
    "How careful should the buyer be?",
    options=list(CARE),
    value=care_label,
    key="care",
    help="Cheapest: only the normal year counts. Safest: only the bad years count. "
    "In between, both count (technically: the weight on CVaR in the objective).",
)

ui.cards(
    [
        ui.Stat(
            "Normal year",
            ui.eur_m(best["expected_cost"]),
            f"{d_cost / now['expected_cost']:+.1%} vs today's mix ({ui.eur_m(now['expected_cost'])})",
            "plain",
        ),
        ui.Stat(
            "Bad year",
            ui.eur_m(best["cvar"]),
            f"{d_cvar / now['cvar']:+.1%} vs today's mix ({ui.eur_m(now['cvar'])})",
            "good" if d_cvar < 0 else "warn",
        ),
        ui.Stat(
            "Years with missing chips",
            f"1 in {1 / best['p_shortage']:.0f}",
            f"today's mix: 1 in {1 / now['p_shortage']:.0f} years",
            "good" if best["p_shortage"] < now["p_shortage"] else "warn",
        ),
        ui.Stat(
            "Cost of one missing chip",
            f"€{h.shortage_cost:.2f}",
            f"view {view}: {views[view].split(':')[0].lower()}",
            "plain",
        ),
    ]
)

# --- Main picture: what to change -------------------------------------------------------------
ui.section(
    "What to change", "Today's supplier mix next to the best mix, and the change per country."
)
left, right = st.columns([1, 1])
with left:
    order = change.sort_values("Change (points)")
    fig = go.Figure(
        go.Bar(
            x=order["Change (points)"], y=order["Region"], orientation="h",
            marker_color=[ui.INK if v > 0 else ui.ACCENT for v in order["Change (points)"]],
            text=[f"{v:+.0f}" for v in order["Change (points)"]], textposition="outside",
        )
    )  # fmt: skip
    lim = order["Change (points)"].abs().max() * 1.3
    ui.chart(
        fig,
        height=360,
        title="Buy more (dark) or less (orange), in percentage points",
        xaxis=dict(range=[-lim, lim], zeroline=True, zerolinecolor=ui.MUTED),
        showlegend=False,
    )
    st.plotly_chart(fig, width="stretch")
with right:
    fig = go.Figure()
    palette = ["#B04A08", "#E08A2E", "#C24E6B", "#3A9C7A", "#14212E", "#2F6DB5"]
    for c, colour in zip(codes, palette, strict=False):
        vals = [h.current_mix.get(c, 0) * 100, h.best_mix.get(c, 0) * 100]
        fig.add_trace(go.Bar(
            y=["Today", "Best mix"], x=vals, orientation="h", name=ui.REGION_NAMES[c],
            marker_color=colour, text=[f"{v:.0f}%" if v >= 5 else "" for v in vals],
            textposition="inside", insidetextfont=dict(color="white"),
        ))  # fmt: skip
    ui.chart(
        fig,
        height=360,
        barmode="stack",
        title="Share of chips bought from each country",
        xaxis=dict(range=[0, 100], title="%"),
        yaxis=dict(autorange="reversed"),
    )
    st.plotly_chart(fig, width="stretch")
ui.how_to_read(
    "left, the change per country: dark bars mean buy more, orange bars buy less. Right, the whole "
    "basket today and in the best mix. Each mix stays within the capacity limits in the sidebar."
)
ui.takeaway(
    f"Most of the gain comes from <b>spreading purchases</b>: no single country should be able to "
    f"stop production for long. Today's mix already avoids the worst (all-China: "
    f"{ui.eur_m(h.row('All China')['cvar'])} in a bad year). The best mix buys more from "
    "countries with fewer or shorter cutoffs. Caution: the Philippines has no recorded chip cutoff, "
    "which may partly be under-reporting, so its share should be read with care."
)

# --- Details ---------------------------------------------------------------------------------
ui.section("The details")
t1, t2, t3, t4, t5 = st.tabs(
    [
        "📈 The trade-off curve",
        "🧾 All options",
        "⚖️ Who pays for a line stop?",
        "🏷️ Every mix compared",
        "🛠️ How it works",
    ]
)
with t1:
    fr = frontier(view, use_gpr, n_years, alpha, caps_key)
    fig = go.Figure()
    fig.add_trace(go.Scatter(
        x=fr["expected_cost"] / 1e6, y=fr["cvar"] / 1e6, mode="lines+markers",
        line=dict(color=ui.INK, width=2), marker=dict(size=6), name="Best possible mixes",
    ))  # fmt: skip
    named = h.summary[h.summary["portfolio"] != BEST]
    fig.add_trace(go.Scatter(
        x=named["expected_cost"] / 1e6, y=named["cvar"] / 1e6, mode="markers+text",
        marker=dict(size=11, color=ui.SOFT, line=dict(color=ui.INK, width=1)), text=named["portfolio"],
        textposition=[{"Germany 2025 (actual)": "top left", "Friend-shored mix": "bottom right"}
                      .get(p, "top center") for p in named["portfolio"]],
        name="Named mixes",
    ))  # fmt: skip
    fig.add_trace(go.Scatter(
        x=[best["expected_cost"] / 1e6], y=[best["cvar"] / 1e6], mode="markers",
        marker=dict(size=17, color=ui.ACCENT, symbol="star"), name=f"Best mix ({care_label})",
    ))  # fmt: skip
    ui.chart(
        fig,
        height=440,
        xaxis_title="Normal year (€M) → cheaper to the left",
        yaxis_title="Bad year (€M) → safer lower down",
    )
    st.plotly_chart(fig, width="stretch")
    ui.how_to_read(
        "every point on the black line is a <b>best possible mix</b>: nothing is both cheaper in a "
        "normal year and safer in a bad year. A grey dot above the line can be improved on both. "
        "Moving right along the line buys safety; it gets expensive once the line turns flat."
    )
with t2:
    menu = fr.copy()
    menu.insert(0, "Weight on bad years", (menu["lam"] * 100).round().astype(int).astype(str) + "%")
    menu["Normal year (€M)"] = menu["expected_cost"] / 1e6
    menu["Bad year (€M)"] = menu["cvar"] / 1e6
    menu = menu.rename(columns=ui.REGION_NAMES)[
        [
            "Weight on bad years",
            "Normal year (€M)",
            "Bad year (€M)",
            *[ui.REGION_NAMES[c] for c in codes],
        ]
    ]
    st.dataframe(
        menu.style.format(
            {
                "Normal year (€M)": "{:.2f}",
                "Bad year (€M)": "{:.2f}",
                **{ui.REGION_NAMES[c]: "{:.0%}" for c in codes},
            }
        ),
        hide_index=True,
        width="stretch",
    )
    cheapest, safest = fr.iloc[0], fr.iloc[-1]
    st.caption(
        f"From the cheapest to the safest mix, a normal year rises by "
        f"{safest['expected_cost'] / cheapest['expected_cost'] - 1:.1%} and a bad year falls by "
        f"{1 - safest['cvar'] / cheapest['cvar']:.0%}. Most of the safety comes in the first steps."
    )
with t3:
    rows = []
    for v in "ABC":
        hv = result(v, use_gpr, n_years, alpha, CARE[care_label], caps_key)
        rows.append(
            {
                "View": f"{v} · {views[v].split(':')[0]}",
                "Cost of a missing chip": hv.shortage_cost,
                **{ui.REGION_NAMES[c]: hv.best_mix[c] for c in codes},
            }
        )
    st.dataframe(
        pd.DataFrame(rows).style.format(
            {"Cost of a missing chip": "€{:.2f}", **{ui.REGION_NAMES[c]: "{:.0%}" for c in codes}}
        ),
        hide_index=True,
        width="stretch",
    )
    ui.takeaway(
        "The more a line stop costs <b>us</b>, the more the best mix moves away from China. "
        "Supply contracts that pass the carmaker's loss on to the supplier push suppliers "
        "towards more resilient sourcing.",
        head="Why it matters",
    )
with t4:
    tab = h.summary.copy()
    tab["Normal year"] = tab["expected_cost"].map(ui.eur_m)
    tab["Bad year"] = tab["cvar"].map(ui.eur_m)
    tab["Years with missing chips"] = tab["p_shortage"].map(lambda p: f"1 in {1 / p:.0f}")
    tab["Nexperia 2025 replay"] = tab["portfolio"].map(h.replay).map(ui.eur_m)
    st.dataframe(
        tab[
            [
                "portfolio",
                "Normal year",
                "Bad year",
                "Years with missing chips",
                "Nexperia 2025 replay",
            ]
        ].rename(columns={"portfolio": "Mix"}),
        hide_index=True,
        width="stretch",
    )
    st.caption(f"Bad year = average of the {tail} of {n_years:,} simulated years (CVaR).")
with t5:
    st.markdown(
        f"""
1. **Same years for every mix.** The model rolls {n_years:,} possible years once. In each,
   some countries are cut off for some weeks. Every mix is priced on exactly these years.
2. **Price of one year.** Chips × price, plus keeping the safety stock, plus
   €{h.shortage_cost:.2f} for every chip still missing once the stock is used up.
3. **Two scores per mix.** The *normal year* (average) and the *bad year* (the average of the
   {tail} of years; technically CVaR).
4. **The search.** The optimiser tries every split between the countries (within the capacity
   limits) for the lowest (1 − w) × normal year + w × bad year, where w is how careful the buyer
   is. It is a linear programme (Rockafellar and Uryasev, 2000) and finds the exact best split.
5. **The trade-off curve** is the best split for every w from 0 to 1.

Code: `src/geosourcing/optimise/cvar_lp.py`. See it step by step on *How the model works*.
"""
    )

ui.glossary()
ui.next_step(
    "pages/5_What_if.py",
    "Step 4 · What if things go worse?",
    back=("pages/3_Country_risk.py", "Step 2 · How often supply breaks"),
)
