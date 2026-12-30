"""Method: how the model works. Monte Carlo and CVaR in four steps.

Shown last in the app. It explains the method chapter of the paper with the real
engine, using the base assumptions (no GPR adjustment) so that the story years
stay the same between visits.

Every number on this page comes from the real engine (sample_outages,
portfolio_costs, cvar); `geosourcing.simulate.explain` only takes it apart.
"""

from __future__ import annotations

import numpy as np
import pandas as pd
import plotly.graph_objects as go
import streamlit as st

from geosourcing import app_ui as ui
from geosourcing.derive import load_model
from geosourcing.model import build_inputs
from geosourcing.scenarios import sample_outages
from geosourcing.simulate import cvar, portfolio_costs
from geosourcing.simulate.explain import (
    describe_year,
    find_story_seed,
    tail_summary,
    weeks_lost,
    year_breakdown,
)

st.set_page_config(page_title="How the model works", layout="wide")
ui.style()

INK, MUTED, ACCENT, GRID, NORMAL = ui.INK, ui.MUTED, ui.BAD, ui.LINE, ui.SOFT
SECOND = ui.ACCENT
N_YEARS, SHOW = 10_000, 20


def eur(x: float) -> str:
    sign = "−" if x < 0 else ""
    return f"{sign}€{abs(x) / 1e6:,.2f}M"


def layout(fig: go.Figure, height: int = 420, **kw) -> go.Figure:
    kw.setdefault("margin", dict(l=10, r=10, t=10, b=10))
    fig.update_layout(height=height, plot_bgcolor="white", **kw)
    fig.update_xaxes(gridcolor=GRID)
    fig.update_yaxes(gridcolor=GRID)
    return fig


@st.cache_data(show_spinner=False)
def story_seed() -> int:
    return find_story_seed(build_inputs(load_model(use_gpr=False)[0]), N_YEARS, SHOW)


@st.cache_data(show_spinner=False)
def simulate(seed: int):
    a = load_model(use_gpr=False)[0]
    m = build_inputs(a)
    return a, m, sample_outages(m, N_YEARS, seed)


# --- Controls -----------------------------------------------------------------
a0 = load_model(use_gpr=False)[0]
names = list(a0.portfolios)
if "seed" not in st.session_state:
    st.session_state.seed = story_seed()

hero_col, panel = ui.top()
with panel:
    name_a = st.selectbox(
        "Mix A", names, index=names.index("All China") if "All China" in names else 0
    )
    name_b = st.selectbox("Mix B (to compare in step 4)", names, index=len(names) - 1)
    alpha = st.select_slider(
        "Bad-case tail",
        [0.90, 0.95, 0.99],
        value=0.95,
        format_func=lambda x: f"worst {round((1 - x) * 100)}%",
    )
    c1, c2 = st.columns(2)
    if c1.button("Roll new years", width="stretch"):
        st.session_state.seed = int(np.random.default_rng().integers(1, 1_000_000))
    if c2.button("Story years", width="stretch"):
        st.session_state.seed = story_seed()
    st.caption(f"Dice seed: {st.session_state.seed}. The same seed always gives the same years.")

a, m, F = simulate(st.session_state.seed)
w_a, w_b = m.weights(a.portfolios[name_a]), m.weights(a.portfolios[name_b])
costs = portfolio_costs(m, F, np.vstack([w_a, w_b]))
tail_pct = round((1 - alpha) * 100)

with hero_col:
    ui.hero(
        "Behind the numbers · How the model works",
        "How does the model decide what a mix costs?",
        "It plays out thousands of possible years. In each, some countries are cut off for some weeks; "
        "the model prices that year for a mix, sorts all years from cheap to expensive, and looks at "
        "the <b>average year</b> and the <b>bad years</b>. The four tabs show each step with real numbers.",
    )
with hero_col:
    ui.how_to_read(
        "use the panel on the right to pick two mixes and roll new years. <b>Story years</b> shows a set of years "
        "chosen to include a China-only cutoff, so every step has something to show. This page uses the "
        "historical chances without today's tension, so the story years stay the same."
    )

t1, t2, t3, t4 = st.tabs(
    [
        "1 · Roll the dice",
        "2 · Cost of each year",
        f"3 · All {N_YEARS:,} years",
        "4 · Compare two mixes",
    ]
)

# --- Step 1: roll the dice -----------------------------------------------------
with t1:
    st.markdown(
        f"**Each row is one possible year.** For every country the computer rolls a die with its "
        f"cutoff chance. A coloured cell means that country delivered nothing for that many weeks. "
        f"These are the first {SHOW} of {N_YEARS:,} simulated years."
    )
    odds = " · ".join(f"{n} {p:.0%}" for n, p in zip(m.names, m.p, strict=False))
    st.caption(
        f"Chance of a cutoff per year: {odds}. Plus shared shocks: "
        + "; ".join(f"{b.name} {b.p:.1%}" for b in m.blocs)
        + "."
    )

    wl = weeks_lost(F, m, SHOW)
    raw = F[:SHOW] * 52
    text = np.where(raw > 0, np.vectorize(lambda v: f"{v:.0f} wk")(raw), "")
    fig = go.Figure(
        go.Heatmap(
            z=wl.values, x=wl.columns, y=wl.index, text=text, texttemplate="%{text}",
            colorscale=[[0, "#FFFFFF"], [0.001, "#FFD9DA"], [1, ACCENT]], zmin=0,
            zmax=max(26, float(wl.values.max())), showscale=False, xgap=3, ygap=3,
            hovertemplate="%{y} · %{x}: %{z:.1f} weeks without supply<extra></extra>",
        )
    )  # fmt: skip
    layout(fig, height=560, yaxis=dict(autorange="reversed"), xaxis=dict(side="top"))
    left, right = st.columns([3, 2])
    left.plotly_chart(fig, width="stretch")
    with right:
        st.markdown("**What happened in these years**")
        events = [(i, describe_year(F[i], m)) for i in range(SHOW)]
        events = [(i, d) for i, d in events if d]
        if events:
            for i, d in events:
                st.markdown(f"- **Year {i + 1}:** {d}")
        else:
            st.markdown("- Nothing: twenty calm years. Press *Roll new years*.")
        cn = m.codes.index("CN")
        st.markdown(
            f"**Across all {N_YEARS:,} years** China is cut off in "
            f"**{(F[:, cn] > 0).sum():,} years ({(F[:, cn] > 0).mean():.1%})**, close to its "
            f"{m.p[cn]:.0%} chance plus shared shocks. One roll tells us nothing; "
            f"thousands of rolls show the pattern."
        )

# --- Step 2: cost of each year -----------------------------------------------
with t2:
    yb = year_breakdown(m, F[:SHOW], w_a)
    st.markdown(
        f"**Portfolio A: {name_a}.** Every year we pay for the chips we buy (grey). In a cutoff year, "
        f"the chips the safety stock cannot cover are missing, and each one costs "
        f"€{m.shortage_cost:.2f} (orange)."
    )
    years = [f"Year {i + 1}" for i in range(SHOW)]
    fig = go.Figure()
    fig.add_trace(
        go.Bar(x=years, y=yb.buying_cost / 1e6, name="Buying the chips", marker_color=NORMAL)
    )
    fig.add_trace(
        go.Bar(x=years, y=yb.shortage_cost / 1e6, name="Missing chips", marker_color=ACCENT)
    )
    layout(
        fig,
        height=420,
        barmode="stack",
        yaxis_title="Cost of the year (€M)",
        legend=dict(orientation="h", y=-0.15),
    )
    st.plotly_chart(fig, width="stretch")

    worst = int(yb.total_cost.idxmax())
    r = yb.iloc[worst]
    if r.shortage_cost > 0:
        st.markdown(f"**How year {worst + 1} adds up ({name_a})**")
        st.dataframe(
            pd.DataFrame(
                {
                    "Step": ["Chips needed per year", "Chips lost in the cutoff", "Covered by safety stock",
                             "Chips missing", "Cost of buying", f"Missing chips × €{m.shortage_cost:.2f}",
                             "Cost of the year"],
                    "Value": [f"{m.demand:,.0f}", f"{r.chips_lost:,.0f}", f"{r.covered_by_stock:,.0f}",
                              f"{r.chips_short:,.0f}", eur(r.buying_cost), eur(r.shortage_cost),
                              eur(r.total_cost)],
                }
            ),
            hide_index=True, width="content",
        )  # fmt: skip
        st.caption(
            f"A normal year costs {eur(r.buying_cost)}. This one costs "
            f"{r.total_cost / r.buying_cost:.1f} times as much."
        )
    else:
        st.info(
            f"{name_a} had no shortage in these {SHOW} years. Press *Story years* or pick another portfolio."
        )

# --- Step 3: all years, ranked ------------------------------------------------
with t3:
    c = costs[:, 0]
    s = tail_summary(c, alpha)
    ranked = np.sort(c)
    x = np.arange(1, len(ranked) + 1)
    cut = len(ranked) - s["n_tail"]
    st.markdown(
        f"**Line up all {N_YEARS:,} years from cheapest to most expensive.** Most years are calm "
        f"and cost the same. The shaded years on the right are the worst {tail_pct}% "
        f"({s['n_tail']:,} years). **CVaR is simply their average.**"
    )
    zoom3 = st.toggle("Zoom into the worst 10% of years", key="zoom3")
    k = st.columns(4)
    k[0].metric("Average year", eur(s["average"]))
    k[1].metric(f"VaR: where the worst {tail_pct}% begin", eur(s["var"]))
    k[2].metric(f"CVaR: average of the worst {tail_pct}%", eur(s["tail_average"]))
    k[3].metric("Single worst year", eur(s["worst"]))

    fig = go.Figure()
    fig.add_trace(
        go.Scatter(
            x=x[: cut + 1],
            y=ranked[: cut + 1] / 1e6,
            mode="lines",
            line=dict(color=INK, width=2),
            name="Normal years",
        )
    )
    fig.add_trace(
        go.Scatter(
            x=x[cut:],
            y=ranked[cut:] / 1e6,
            mode="lines",
            fill="tozeroy",
            line=dict(color=ACCENT, width=2),
            fillcolor="rgba(176,74,8,0.18)",
            name=f"Worst {tail_pct}%",
        )
    )
    for val, label, dash, col in [
        (s["average"], "Average", "dot", MUTED),
        (s["tail_average"], "CVaR = average of the shaded years", "solid", ACCENT),
    ]:
        fig.add_hline(
            y=val / 1e6,
            line=dict(color=col, width=1.5, dash=dash),
            annotation_text=f"{label}: {eur(val)}",
            annotation_position="top left",
        )
    fig.add_vline(
        x=cut,
        line=dict(color=MUTED, width=1, dash="dash"),
        annotation_text="VaR: the worst years start here",
        annotation_position="top left",
    )
    layout(
        fig,
        height=440,
        xaxis_title=f"Years ranked from cheapest (1) to most expensive ({N_YEARS:,})",
        yaxis_title="Cost of the year (€M)",
        showlegend=False,
        margin=dict(l=10, r=10, t=36, b=10),
    )
    if zoom3:
        fig.update_xaxes(range=[N_YEARS * 0.9, N_YEARS + 20])
    st.plotly_chart(fig, width="stretch")
    st.caption(
        f"Check: the plain average of the {s['n_tail']:,} shaded years is {eur(s['tail_average'])}; "
        f"the model's CVaR function gives {eur(float(cvar(c, alpha)))}. "
        "Same number: the optimiser minimises exactly this."
    )
    with st.expander("Why not just use the average?"):
        st.markdown(
            f"In {(c > s['average']).mean():.0%} of years the cost is *below* the average, so the "
            f"average sounds safe. But a buyer has to survive the bad year. CVaR answers: "
            f"*if this is one of the worst {tail_pct}% of years, what do we pay on average?*"
        )

# --- Step 4: compare two portfolios on the same years ---------------------------
with t4:
    sa, sb = tail_summary(costs[:, 0], alpha), tail_summary(costs[:, 1], alpha)
    st.markdown(
        f"**Same {N_YEARS:,} years, same bad luck, two different mixes.** Any difference comes from "
        "the mix, not from the dice."
    )
    zoom4 = st.toggle("Zoom into the worst 10% of years", key="zoom4")
    fig = go.Figure()
    for i, (nm, col) in enumerate([(name_a, INK), (name_b, SECOND)]):
        rk = np.sort(costs[:, i])
        fig.add_trace(
            go.Scatter(
                x=np.arange(1, N_YEARS + 1),
                y=rk / 1e6,
                mode="lines",
                name=nm,
                line=dict(color=col, width=2.5),
            )
        )
    fig.add_vrect(
        x0=N_YEARS - sa["n_tail"],
        x1=N_YEARS,
        fillcolor="rgba(176,74,8,0.10)",
        line_width=0,
        annotation_text=f"worst {tail_pct}%",
        annotation_position="top left",
    )
    layout(
        fig,
        height=420,
        xaxis_title="Years ranked from cheapest to most expensive",
        yaxis_title="Cost of the year (€M)",
        legend=dict(orientation="h", y=-0.2),
    )
    if zoom4:
        fig.update_xaxes(range=[N_YEARS * 0.9, N_YEARS + 20])
    st.plotly_chart(fig, width="stretch")

    table = pd.DataFrame(
        {
            "": ["Average year", f"CVaR (worst {tail_pct}%)", "Years with missing chips", "Single worst year"],
            name_a: [eur(sa["average"]), eur(sa["tail_average"]),
                     f"{(year_breakdown(m, F, w_a).chips_short > 0).mean():.1%}", eur(sa["worst"])],
            name_b: [eur(sb["average"]), eur(sb["tail_average"]),
                     f"{(year_breakdown(m, F, w_b).chips_short > 0).mean():.1%}", eur(sb["worst"])],
        }
    )  # fmt: skip
    st.dataframe(table, hide_index=True, width="content")

    d_avg = sb["average"] - sa["average"]
    d_cvar = sb["tail_average"] - sa["tail_average"]
    verb = "more" if d_avg > 0 else "less"
    st.markdown(
        f"**Reading:** {name_b} costs {eur(abs(d_avg))} {verb} in an average year "
        f"({d_avg / sa['average']:+.1%}) and changes the bad-year cost by {eur(d_cvar)} "
        f"({d_cvar / sa['tail_average']:+.0%}). "
        + (
            "Paying a little more on average buys a lot of protection in bad years: that is the "
            "trade-off the optimiser maps on the Home page."
            if d_avg > 0 > d_cvar
            else "Here one mix is better on both counts, so there is no trade-off to discuss: "
            "it depends on the assumptions, which is why we test them."
        )
    )

ui.glossary()
ui.next_step(
    "pages/0_Start.py",
    "Back to the start",
    back=("pages/2_Data_and_sources.py", "Sources & numbers"),
)
