"""Start here: the question, the answer and the way through the dashboard, in plain words."""

from __future__ import annotations

import pandas as pd
import plotly.graph_objects as go
import streamlit as st

from geosourcing import app_ui as ui
from geosourcing.derive import COMEXT_FILE, GERMANY_MIX, load_model
from geosourcing.headline import BEST, compute
from geosourcing.risk.exposure import annual_values, shares

st.set_page_config(page_title="Start · Chip sourcing for a German Tier-1", layout="wide")
ui.style()


@st.cache_resource(show_spinner="Simulating 10,000 years…")
def headline():
    return compute()


@st.cache_data(show_spinner=False)
def china_share() -> pd.Series | None:
    if not COMEXT_FILE.exists():
        return None
    s = shares(annual_values(pd.read_parquet(COMEXT_FILE), "discrete"), by="bucket")
    return s[s["bucket"] == "CN"].set_index("year")["share"]


h = headline()
a, _ = load_model()
now, best = h.row(GERMANY_MIX), h.row(BEST)
cn = china_share()
cvar_change = best["cvar"] / now["cvar"] - 1
cost_change = best["expected_cost"] / now["expected_cost"] - 1
move = (h.current_mix.get("CN", 0) - h.best_mix.get("CN", 0)) * 100
gain = sorted(h.best_mix, key=lambda c: h.current_mix.get(c, 0) - h.best_mix[c])[:2]
gain = [("the " if c in ("PH", "US", "EU") else "") + ui.REGION_NAMES[c] for c in gain]

ui.hero(
    "Start here · Strategic Sourcing and Purchasing, SRH Cologne",
    "Where should a German car-parts maker buy its chips?",
    "Germany's current supplier mix is <b>far safer than buying everything from China</b>, but it "
    f"can be improved: moving about {move:.0f} percentage points away from China, mainly to "
    f"{gain[0]} and {gain[1]}, cuts the cost of a bad year by <b>{-cvar_change:.0%}</b> for about "
    f"{cost_change:.0%} more in a normal year.",
)

ui.cards(
    [
        ui.Stat(
            "Chips from China",
            f"{cn.iloc[-1]:.0%}" if cn is not None else "27%",
            f"of Germany's discrete-chip imports in {int(cn.index[-1]) if cn is not None else 2025}"
            + (
                f", up from {cn.loc[2005]:.0%} in 2005"
                if cn is not None and 2005 in cn.index
                else ""
            ),
            "bad",
        ),
        ui.Stat(
            "A bad year, today's mix",
            ui.eur_m(now["cvar"]),
            "average cost of the worst 5 in 100 years for a buyer of 10 million chips a year",
            "today",
        ),
        ui.Stat(
            "A bad year, best mix",
            ui.eur_m(best["cvar"]),
            f"{cvar_change:+.0%} in bad years, {cost_change:+.1%} in a normal year",
            "accent",
        ),
    ]
)

ui.built_with(
    [
        "🐍 Python",
        "🎲 Monte Carlo simulation (10,000 years)",
        "📐 Optimisation (CVaR linear programme)",
        "🌍 Open data: Eurostat, GPR index, EM-DAT",
        "📊 Streamlit + Plotly dashboard",
        f"✅ {len(a.params()) - len(a.placeholders())} of {len(a.params())} inputs sourced",
        "🧪 68 automated tests on GitHub",
    ]
)

# --- The story ------------------------------------------------------------------------
ui.section("The story in four steps", "Read them in order; each page starts with its answer.")
c1, c2, c3, c4 = st.columns(4)
with c1:
    ui.step_card(
        "1",
        "Where our chips come from",
        "Germany's imports by country since 2005, and how concentrated they are. "
        "China's share has more than doubled.",
    )
    ui.link("pages/1_Exposure.py", "Open step 1 →")
with c2:
    ui.step_card(
        "2",
        "How often supply breaks",
        "Eight real chip disruptions since 2011, from earthquakes to export bans, turned into "
        "a chance per year and a length for each region.",
    )
    ui.link("pages/3_Country_risk.py", "Open step 2 →")
with c3:
    ui.step_card(
        "3",
        "The best way to buy",
        "10,000 simulated years decide which mix of regions is cheapest in normal years and "
        "safest in bad ones. You set how careful to be.",
    )
    ui.link("pages/4_Optimiser.py", "Open step 3 →")
with c4:
    ui.step_card(
        "4",
        "What if?",
        "Seven bad years replayed, and every number pushed to its low and high value: does the "
        "advice still hold?",
    )
    ui.link("pages/5_What_if.py", "Open step 4 →")

# --- A real test -------------------------------------------------------------------------
ui.section(
    "A real test: what would autumn 2025 have cost?",
    f"{h.replay_name}: China's export ban cut Nexperia chips for about seven weeks.",
)
left, right = st.columns([1.3, 1])
with left:
    order = h.replay.sort_values()
    colours = [ui.MIX_COLOURS.get(n, ui.SOFT) for n in order.index]
    fig = go.Figure(
        go.Bar(
            x=order.values / 1e6, y=order.index, orientation="h", marker_color=colours,
            text=[ui.eur_m(v) for v in order.values], textposition="outside",
        )
    )  # fmt: skip
    ui.chart(fig, height=300, xaxis_title="Cost of that year (€ million)",
             xaxis=dict(range=[0, order.max() / 1e6 * 1.25]), showlegend=False,
             margin=dict(l=10, r=10, t=10, b=10))  # fmt: skip
    st.plotly_chart(fig, width="stretch")
with right:
    ui.takeaway(
        f"Buying everything from China would have made autumn 2025 cost "
        f"<b>{ui.eur_m(h.replay['All China'])}</b>, almost twice as much as today's mix "
        f"({ui.eur_m(h.replay[GERMANY_MIX])}). A six-week cutoff is short enough for three weeks "
        "of safety stock to absorb half of it, so today's mix does slightly better than the best "
        f"mix here ({ui.eur_m(h.replay[BEST])}). The best mix pays off in the rarer, longer cutoffs "
        "(an earthquake like 2011, a regional crisis).",
        head="What this shows",
    )

# --- How the model thinks ---------------------------------------------------------------------
ui.section("How the model thinks, in 30 seconds")
s1, s2, s3, s4 = st.columns(4)
with s1:
    ui.step_card(
        "🎲",
        "Roll the dice",
        "For each of 10,000 possible years, decide which regions are cut off and for how long.",
    )
with s2:
    ui.step_card(
        "💶",
        "Price the year",
        "Chips bought × price, plus the safety stock, plus €"
        f"{h.shortage_cost:.2f} for every missing chip.",
    )
with s3:
    ui.step_card(
        "📊",
        "Rank the years",
        "Sort the 10,000 years from cheap to expensive. The worst 5% are the bad years.",
    )
with s4:
    ui.step_card(
        "⚖️", "Compare mixes", "Price every mix on the same years, so a difference is never luck."
    )
ui.link("pages/9_Method.py", "See it happen, step by step →")

ui.glossary()
st.caption(
    "Group seminar paper, Strategic Sourcing and Purchasing (Prof. Dr. Fadi Mohsen), SRH University "
    "of Applied Sciences Cologne. Data: Eurostat Comext, GPR index, EM-DAT, Statista (SRH licence), "
    "company reports. Every number and source: Sources & numbers."
)
