"""Geo-resilient sourcing dashboard, page 1: portfolio comparison and frontier.

Run locally:  uv run streamlit run app/Home.py
"""

from __future__ import annotations

import numpy as np
import pandas as pd
import plotly.graph_objects as go
import streamlit as st

from geosourcing.derive import load_model
from geosourcing.model import build_inputs
from geosourcing.optimise import efficient_frontier
from geosourcing.scenarios import replay_matrix, sample_outages
from geosourcing.simulate import portfolio_costs, summarise

st.set_page_config(page_title="Geo-resilient chip sourcing", layout="wide")

INK, MUTED, ACCENT = "#14212E", "#5B6670", "#B04A08"
SERIES = ["#B04A08", "#14212E", "#7A8694", "#4F7A6B"]  # Germany actual first, in the accent


def fmt_eur(x: float) -> str:
    return f"€{x / 1e6:,.2f}M"


@st.cache_data(show_spinner=False)
def run_model(
    n_years: int, seed: int, stock_weeks: float, shortage_cost: float, alpha: float, use_gpr: bool
):
    a, _ = load_model(use_gpr)
    m = build_inputs(a).with_values(stock_weeks=stock_weeks, shortage_cost=shortage_cost)
    F = sample_outages(m, n_years, seed)
    summary = summarise(m, F, a.portfolios, alpha)
    W = np.vstack([m.weights(mix) for mix in a.portfolios.values()])
    costs = portfolio_costs(m, F, W)
    frontier = efficient_frontier(m, F, alpha, n_points=9)
    replay = a.replays["nexperia_2025"]
    replay_costs = portfolio_costs(m, replay_matrix(m, replay.outage_weeks), W)[0]
    return a, m, summary, costs, frontier, replay_costs


a0, _ = load_model()
buyer = a0.buyer

with st.sidebar:
    st.header("Assumptions")
    stock_weeks = st.slider(
        "Safety stock (weeks of demand)",
        float(buyer.safety_stock_weeks.low),
        float(buyer.safety_stock_weeks.high),
        float(buyer.safety_stock_weeks.base),
        0.5,
    )
    shortage_cost = st.slider(
        "Cost per missing chip (€)",
        float(buyer.shortage_cost_per_unit.low),
        float(buyer.shortage_cost_per_unit.high),
        float(buyer.shortage_cost_per_unit.base),
        0.5,
        help="Net cost when a chip is missing, after spot buying. The most uncertain input.",
    )
    alpha = st.select_slider("Bad-case tail (CVaR level)", [0.90, 0.95, 0.99], value=0.95)
    n_years = st.select_slider("Simulated years", [2_000, 5_000, 10_000], value=5_000)
    use_gpr = st.toggle(
        "Adjust for current geopolitical tension (GPR)",
        value=a0.gpr_link.enabled,
        help="Scales each country's yearly cutoff chance by its recent GPR index "
        "against its own 10-year average. See the Data & Sources page.",
    )
    st.caption(f"Assumption file version {a0.meta.get('version')}")

st.title("Geo-resilient sourcing for automotive chips")
st.caption(f"{a0.meta.get('chip_category')} · {a0.meta.get('buyer')}")

n_placeholder, n_total = len(a0.placeholders()), len(a0.params())
if not n_placeholder:
    st.caption(
        f"All {n_total} model numbers have a source or a stated assumption "
        "(see Data & Sources). The ranges are tested in the sensitivity analysis."
    )
elif n_placeholder:
    st.warning(
        f"Work in progress: {n_placeholder} of {n_total} model numbers are still placeholders, "
        "so the costs below are not results yet. The Data & Sources page shows which.",
        icon="⚠️",
    )

with st.spinner("Simulating years and solving the optimiser…"):
    a, m, summary, costs, frontier, replay_costs = run_model(
        n_years, a0.simulation.seed, stock_weeks, shortage_cost, alpha, use_gpr
    )

tail_pct = int(round((1 - alpha) * 100))

# --- KPI row: one card per named portfolio -------------------------------
st.subheader("Named portfolios")
cols = st.columns(len(summary))
for col, (_, r) in zip(cols, summary.iterrows(), strict=False):
    with col:
        st.markdown(f"**{r.portfolio}**")
        st.metric("Expected yearly cost", fmt_eur(r.expected_cost))
        st.metric(f"Bad-case cost (CVaR, worst {tail_pct}%)", fmt_eur(r.cvar))
        st.caption(f"Shortage in {r.p_shortage:.1%} of simulated years")

left, right = st.columns(2)

# --- Frontier ------------------------------------------------------------
with left:
    st.subheader("Cost against bad-case risk")
    fig = go.Figure()
    fig.add_trace(
        go.Scatter(
            x=frontier.expected_cost / 1e6,
            y=frontier.cvar / 1e6,
            mode="lines+markers",
            name="Efficient frontier",
            line=dict(color=INK, width=2, dash="dash"),
            marker=dict(size=7, color=INK),
            customdata=frontier[m.codes].to_numpy(),
            hovertemplate="Expected €%{x:.2f}M<br>CVaR €%{y:.2f}M<extra>optimal mix</extra>",
        )
    )
    for i, (_, r) in enumerate(summary.iterrows()):
        fig.add_trace(
            go.Scatter(
                x=[r.expected_cost / 1e6],
                y=[r.cvar / 1e6],
                mode="markers+text",
                name=r.portfolio,
                text=[r.portfolio],
                textposition="top center",
                marker=dict(size=13, color=SERIES[i % len(SERIES)]),
                hovertemplate="Expected €%{x:.2f}M<br>CVaR €%{y:.2f}M<extra>%{text}</extra>",
            )
        )
    fig.update_layout(
        xaxis_title="Expected yearly cost (€M)",
        yaxis_title=f"CVaR, worst {tail_pct}% of years (€M)",
        height=430,
        margin=dict(l=10, r=10, t=10, b=10),
        showlegend=False,
        plot_bgcolor="white",
    )
    fig.update_xaxes(gridcolor="#E5E1D8")
    fig.update_yaxes(gridcolor="#E5E1D8")
    st.plotly_chart(fig, width="stretch")
    st.caption(
        "Points above the dashed line are beaten by an optimal mix that is cheaper, safer, or both."
    )

# --- Frontier mixes ----------------------------------------------------------
with right:
    st.subheader("What the optimal mixes buy")
    mix = frontier[m.codes].copy()
    mix.index = [f"{lam:.2f}" for lam in frontier["lam"]]
    fig2 = go.Figure()
    palette = ["#2F6DB5", "#E08A2E", "#3A9C7A", "#8A5CB8", "#C24E6B", "#6B7A8F"]
    for i, code in enumerate(m.codes):
        if mix[code].max() > 0:
            fig2.add_trace(
                go.Bar(
                    name=a.countries[code].name,
                    x=mix.index,
                    y=mix[code] * 100,
                    marker_color=palette[i % len(palette)],
                )
            )
    fig2.update_layout(
        barmode="stack",
        height=430,
        margin=dict(l=10, r=10, t=10, b=10),
        xaxis_title="Weight on bad-case risk (0 = cheapest, 1 = safest)",
        yaxis_title="Share of volume (%)",
        legend=dict(orientation="h", y=-0.25),
        plot_bgcolor="white",
    )
    st.plotly_chart(fig2, width="stretch")

# --- Distribution and replay ---------------------------------------------
left2, right2 = st.columns(2)
with left2:
    st.subheader("Cost in the worst years")
    fig3 = go.Figure()
    for i, name in enumerate(summary.portfolio):
        tail = np.sort(costs[:, i])[-int(len(costs) * (1 - alpha)) :]
        fig3.add_trace(
            go.Box(x=tail / 1e6, name=name, marker_color=SERIES[i % len(SERIES)], boxmean=True)
        )
    fig3.update_layout(
        height=320,
        margin=dict(l=10, r=10, t=10, b=10),
        showlegend=False,
        xaxis_title=f"Yearly cost in the worst {tail_pct}% of years (€M)",
        plot_bgcolor="white",
    )
    st.plotly_chart(fig3, width="stretch")

with right2:
    replay = a.replays["nexperia_2025"]
    st.subheader("Replay: " + replay.name)
    rep = pd.DataFrame({"portfolio": list(a.portfolios), "cost": replay_costs})
    fig4 = go.Figure(
        go.Bar(
            x=rep.cost / 1e6,
            y=rep.portfolio,
            orientation="h",
            marker_color=[SERIES[i % len(SERIES)] for i in range(len(rep))],
            text=[fmt_eur(c) for c in rep.cost],
            textposition="outside",
        )
    )
    fig4.update_layout(
        height=320,
        margin=dict(l=10, r=40, t=10, b=10),
        xaxis_title="Cost of that year (€M)",
        plot_bgcolor="white",
        yaxis=dict(autorange="reversed"),
        xaxis=dict(range=[0, rep.cost.max() / 1e6 * 1.3]),
    )
    st.plotly_chart(fig4, width="stretch")
    st.caption(f"{replay.description} Source: {replay.source}.")

st.page_link("pages/2_Data_and_sources.py", label="Every number, its source and its status →")
