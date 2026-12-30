"""Step 2: how often supply breaks, and for how long.

The cutoff chances and lengths the model uses come from a catalogue of real automotive chip
disruptions (config/disruptions.yaml, estimated in risk/disruptions.py). EM-DAT shows how
exposed each region is to hazards, as a check on the catalogue.
"""

from __future__ import annotations

import pandas as pd
import plotly.graph_objects as go
import streamlit as st

from geosourcing import app_ui as ui
from geosourcing.derive import PROCESSED, load_model
from geosourcing.risk import disruptions
from geosourcing.risk.hazards import hazard_rates

st.set_page_config(page_title="2 · How often supply breaks", layout="wide")
ui.style()

CAUSE_COLOURS = {
    "natural": ui.TODAY,
    "industrial": ui.WARN,
    "pandemic": "#8B5CF6",
    "geopolitical": ui.BAD,
}
CAUSE_ICON = {"natural": "🌋", "industrial": "🔥", "pandemic": "🦠", "geopolitical": "🏛️"}
EMDAT_FILE = PROCESSED / "emdat_events.parquet"


@st.cache_data(show_spinner=False)
def loaded():
    base, _ = load_model(use_gpr=False)
    now, _ = load_model(use_gpr=True)
    cat = disruptions.load_catalogue()
    return base, now, cat, disruptions.estimate(cat, base.codes)


base, now, cat, est = loaded()
codes = base.codes
events = cat.table()
p_now = pd.Series({c: now.countries[c].p_disruption.base for c in codes})
lost = (p_now * est["weeks_median"]).sort_values(ascending=False)
most, longest = p_now.idxmax(), est["weeks_median"].idxmax()

ui.hero(
    "Step 2 of 4 · How often supply breaks",
    "How often is chip supply cut, and for how long?",
    f"Since 2011 we found <b>{len(events)} real cutoffs</b> of car-chip supply. "
    f"<b>{ui.REGION_NAMES[most]}</b> is cut most often (about {p_now[most]:.0%} a year with today's "
    f"tension), mostly by earthquakes and fires. China's cutoffs were fewer but its tension is "
    "above normal. A typical cutoff costs about six to eight weeks of chips.",
)


# --- One card per region -------------------------------------------------------------------
def tone(p: float) -> str:
    return "bad" if p >= 0.15 else "warn" if p >= 0.08 else "good"


ui.cards(
    [
        ui.Stat(
            ui.region(c),
            f"{p_now[c]:.0%}",
            f"chance per year · about {est.loc[c, 'weeks_median']:.0f} weeks each time · "
            f"{int(est.loc[c, 'events'])} event{'s' if est.loc[c, 'events'] != 1 else ''} since 2011",
            tone(p_now[c]),
        )
        for c in codes
    ],
    columns=3,
)
st.html(
    f"{ui.pill('15% or more a year', 'bad')}{ui.pill('8–15%', 'warn')}{ui.pill('under 8%', 'good')}"
    "<span style='color:#5A6B82;font-size:.85rem'> · chance that our supply from the country is cut "
    "in a year, with today's tension</span>"
)

# --- Main picture: the events -----------------------------------------------------------------
ui.section("Every cutoff since 2011", "Bigger bubble = longer cutoff. Hover for details.")
fig = go.Figure()
for cause, colour in CAUSE_COLOURS.items():
    e = events[events["cause"] == cause]
    if e.empty:
        continue
    fig.add_trace(go.Scatter(
        x=pd.to_datetime(e["start"]), y=[ui.region(r) for r in e["region"]], mode="markers+text",
        marker=dict(size=14 + 2.6 * e["equivalent_weeks"], color=colour, opacity=0.85,
                    line=dict(color="white", width=1.5)),
        text=[n.split(":")[0].replace(" earthquake and tsunami", " quake").replace(" earthquakes", " quake")
              .replace(" earthquake", " quake") for n in e["name"]],
        textposition="top center", textfont=dict(size=11, color=ui.MUTED),
        name=f"{CAUSE_ICON[cause]} {cause.capitalize()}", customdata=e[["name", "equivalent_weeks"]],
        hovertemplate="<b>%{customdata[0]}</b><br>%{x|%b %Y}<br>%{customdata[1]:.1f} weeks without chips<extra></extra>",
    ))  # fmt: skip
ui.chart(fig, height=430, yaxis=dict(categoryorder="array", categoryarray=[ui.region(c) for c in reversed(codes)]),
         xaxis=dict(range=["2010-06-01", "2026-09-30"]))  # fmt: skip
st.plotly_chart(fig, width="stretch")
ui.how_to_read(
    "each bubble is one real event; its size is how many weeks of chips were lost (a slow restart "
    "counts in part). The Philippines and the EU have no recorded cutoff, so the model gives them "
    "the small chance any country gets."
)
ui.takeaway(
    "Risk is not only geopolitics. <b>Japan</b> had four cutoffs (earthquakes and a fire), "
    "<b>China</b> two (a lockdown and the Nexperia export ban), Malaysia and the US one each. "
    f"Weighing how often and how long, the most chips are lost per year from "
    f"<b>{ui.REGION_NAMES[lost.index[0]]}</b>, then {ui.REGION_NAMES[lost.index[1]]} and "
    f"{ui.REGION_NAMES[lost.index[2]]}."
)

# --- Details -------------------------------------------------------------------------------------
with ui.details():
    t1, t2, t3, t4, t5, t6 = st.tabs(
        [
            "📊 Numbers per country",
            "🗂️ The event list",
            "🌐 Shocks that hit many countries",
            "🌍 Disaster check (EM-DAT)",
            "🚫 Checked, not counted",
            "🛠️ Method",
        ]
    )
with t1:
    summary = pd.DataFrame(
        {
            "Country": [ui.region(c) for c in codes],
            "Events": est["events"].astype(int).values,
            "Chance per year (history)": est["p"].values,
            "Range (90%)": [
                f"{lo:.1%} – {hi:.1%}" for lo, hi in zip(est["p_low"], est["p_high"], strict=True)
            ],
            "With today's tension": p_now.values,
            "Weeks without chips": est["weeks_median"].values,
            "Weeks lost per year": (p_now * est["weeks_median"]).values,
        }
    )
    st.dataframe(
        summary.style.format(
            {
                "Chance per year (history)": "{:.1%}",
                "With today's tension": "{:.1%}",
                "Weeks without chips": "{:.1f}",
                "Weeks lost per year": "{:.2f}",
            }
        ),
        hide_index=True,
        width="stretch",
    )
    named = est.rename(index={c: ui.region(c) for c in codes})
    order = named.sort_values("p")
    fig = go.Figure()
    fig.add_trace(go.Bar(
        y=order.index, x=order["p"] * 100, orientation="h", marker_color=ui.SOFT, name="History 2011–2025",
        error_x=dict(type="data", symmetric=False, array=(order["p_high"] - order["p"]) * 100,
                     arrayminus=(order["p"] - order["p_low"]) * 100, color=ui.MUTED, thickness=1),
    ))  # fmt: skip
    fig.add_trace(go.Scatter(
        y=order.index, x=[p_now[c] * 100 for c in order.index.map({ui.region(c): c for c in codes})],
        mode="markers", marker=dict(color=ui.ACCENT, size=12, symbol="diamond"), name="With today's tension",
    ))  # fmt: skip
    ui.chart(fig, height=330, xaxis_title="% chance per year (line: 90% range)")
    st.plotly_chart(fig, width="stretch")
    st.caption(
        "Weeks lost per year = chance × weeks: one number to compare countries before safety stock. "
        "The range is wide because history is short: 8 events in 15 years."
    )
with t2:
    view = events[
        [
            "start",
            "name",
            "region",
            "cause",
            "scope",
            "chips",
            "stop_weeks",
            "ramp_weeks",
            "ramp_loss",
            "equivalent_weeks",
            "emdat",
            "source_url",
            "n_sources",
        ]
    ].copy()
    view["region"] = view["region"].map(ui.region)
    st.dataframe(
        view,
        hide_index=True,
        width="stretch",
        column_config={
            "start": st.column_config.DateColumn("start", format="MMM YYYY"),
            "chips": st.column_config.TextColumn("what was hit", width="large"),
            "stop_weeks": st.column_config.NumberColumn("full stop (weeks)", format="%.1f"),
            "ramp_weeks": st.column_config.NumberColumn("slow restart (weeks)", format="%.1f"),
            "ramp_loss": st.column_config.NumberColumn("missing during restart", format="%.1f"),
            "equivalent_weeks": st.column_config.NumberColumn("weeks without chips", format="%.1f"),
            "emdat": st.column_config.TextColumn("EM-DAT no."),
            "source_url": st.column_config.LinkColumn("first source", display_text="open"),
            "n_sources": st.column_config.NumberColumn("sources"),
        },
    )
    st.caption(
        "Weeks without chips = full stop + slow restart × share missing during the restart. Scope "
        "weights: a whole country 1.0, a region 0.75, one company 0.5 (the chance that our own "
        "supplier was hit; our assumption, tested in the sensitivity analysis). All sources: "
        "config/disruptions.yaml."
    )
with t3:
    blocs = pd.DataFrame(
        [
            {
                "Shock": b.name,
                "Countries": ", ".join(ui.REGION_NAMES[m] for m in b.members),
                "Chance per year": b.p_disruption.base,
                "Weeks without chips": b.outage_weeks_median.base,
                "Status": b.p_disruption.status,
                "Source": b.p_disruption.source,
            }
            for b in base.blocs.values()
        ]
    )
    st.dataframe(
        blocs.style.format({"Chance per year": "{:.1%}", "Weeks without chips": "{:.0f}"}),
        hide_index=True,
        width="stretch",
        column_config={"Source": st.column_config.TextColumn(width="large")},
    )
    st.caption(
        "These hit several countries at once, so spreading purchases helps less against them."
    )
with t4:
    if EMDAT_FILE.exists():
        rates = hazard_rates(pd.read_parquet(EMDAT_FILE), codes, tuple(cat.meta["window"]))
        rates.index = [ui.region(c) for c in rates.index]
        st.dataframe(rates.style.format("{:.2f}"), width="stretch")
        st.caption(
            "Disasters per year, 2011–2025 (EM-DAT, CRED / UCLouvain; the EU is 27 countries). A "
            "disaster is not a chip cutoff: the Philippines has about seven major disasters a year "
            "but no recorded chip cutoff, while the Renesas fire of 2021 is too small to be in EM-DAT. "
            "So this is a check, not an input."
        )
    else:
        st.info(
            "🔒 **Licensed data, shown in the local version only.** EM-DAT (CRED / UCLouvain) is "
            "free for non-commercial use but may not be republished, so this check is not online. "
            "It is a cross-check only: no model number depends on it. To see it locally: save the "
            "file in data/raw/emdat/ and run `uv run geosrc ingest emdat`."
        )
with t5:
    for x in cat.excluded:
        st.markdown(f"**{x.name}**: {x.reason}")
with t6:
    st.markdown(
        f"""
1. **Weight** each event by how much of the country it hit: country 1.0, region 0.75, company 0.5.
2. **Chance per year**: rate = (weighted events + 0.5) / {cat.years} years, chance = 1 − e^(−rate).
   The 0.5 (Jeffreys) gives a country with no events a small chance instead of zero.
3. **Weeks without chips** per event = full stop + slow restart × share missing.
4. **Typical length** per country: the average (geometric) of its events, pulled towards the
   all-event value ({est.attrs["pooled_weeks"]:.1f} weeks). Spread: {est.attrs["sigma"]:.2f}.
5. **Today's tension** then scales the chance by the country's recent GPR against its own
   10-year average.

Code: `src/geosourcing/risk/disruptions.py`. A test checks that config/assumptions.yaml matches.
"""
    )

ui.glossary()
ui.next_step(
    "pages/4_Optimiser.py",
    "Step 3 · The best way to buy",
    back=("pages/1_Exposure.py", "Step 1 · Where our chips come from"),
)
