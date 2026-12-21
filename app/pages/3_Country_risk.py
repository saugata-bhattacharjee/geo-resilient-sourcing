"""Country Risk: how often each supplier region cut chip supply, and for how long.

Step 2 of the build plan. The cutoff chances and outage lengths the model uses
come from a catalogue of real automotive chip disruptions (config/disruptions.yaml).
EM-DAT shows how exposed each region is to natural and industrial hazards, as a
check on the catalogue.
"""

from __future__ import annotations

import pandas as pd
import plotly.graph_objects as go
import streamlit as st

from geosourcing.derive import PROCESSED, load_model
from geosourcing.risk import disruptions
from geosourcing.risk.hazards import hazard_rates

st.set_page_config(page_title="Country Risk · Geo-resilient chip sourcing", layout="wide")

INK, MUTED, GRID, ACCENT = "#14212E", "#5B6670", "#E5E1D8", "#B04A08"
CAUSE_COLOURS = {
    "natural": "#2F6DB5",
    "industrial": "#C08A1E",
    "pandemic": "#7A8694",
    "geopolitical": ACCENT,
}
EMDAT_FILE = PROCESSED / "emdat_events.parquet"


@st.cache_data(show_spinner=False)
def loaded():
    base, _ = load_model(use_gpr=False)
    now, links = load_model(use_gpr=True)
    cat = disruptions.load_catalogue()
    est = disruptions.estimate(cat, base.codes)
    return base, now, links, cat, est


base, now, links, cat, est = loaded()
names = {c: base.countries[c].name for c in base.codes}
events = cat.table()

st.title("Country Risk")
st.caption(
    f"How often each supplier region cut automotive chip supply in {cat.meta['window'][0]}–"
    f"{cat.meta['window'][1]}, and for how long. {len(events)} sourced events; "
    f"{len(cat.excluded)} more were checked and left out (listed at the end)."
)

# --- Summary per region ------------------------------------------------------------
summary = pd.DataFrame(
    {
        "Region": [names[c] for c in base.codes],
        "Events": est["events"].astype(int).values,
        "Chance per year": est["p"].values,
        "Range (90%)": [
            f"{lo:.1%} – {hi:.1%}" for lo, hi in zip(est["p_low"], est["p_high"], strict=True)
        ],
        "With current tension (GPR)": [now.countries[c].p_disruption.base for c in base.codes],
        "Outage, equivalent weeks": est["weeks_median"].values,
        "Expected weeks lost per year": (est["p"] * est["weeks_median"]).values,
    }
)
st.subheader("What history says about each region")
st.dataframe(
    summary.style.format(
        {
            "Chance per year": "{:.1%}",
            "With current tension (GPR)": "{:.1%}",
            "Outage, equivalent weeks": "{:.1f}",
            "Expected weeks lost per year": "{:.2f}",
        }
    ),
    hide_index=True,
    width="stretch",
)
st.caption(
    "**Chance per year**: that our supply from the region is cut, from the weighted number of "
    "events (see Method below). **With current tension**: the same, scaled by each region's "
    "recent GPR against its own 10-year average; this is what the model uses by default. "
    "**Equivalent weeks**: a cut of full supply that loses as many chips as the real stop plus "
    "slow restart. **Expected weeks lost per year** = chance × weeks: one number to compare "
    "regions before safety stock."
)

left, right = st.columns([1, 1])
with left:
    fig = go.Figure()
    named = est.rename(index=names)
    order = summary.sort_values("Chance per year")
    rng = named.reindex(order["Region"])
    fig.add_trace(
        go.Bar(
            y=order["Region"],
            x=order["Chance per year"] * 100,
            orientation="h",
            marker_color="#B8BEC6",
            name="History (2011–2025)",
            error_x=dict(
                type="data",
                symmetric=False,
                array=(rng["p_high"] - rng["p"]).values * 100,
                arrayminus=(rng["p"] - rng["p_low"]).values * 100,
                color=MUTED,
                thickness=1,
            ),
        )
    )
    fig.add_trace(
        go.Scatter(
            y=order["Region"],
            x=order["With current tension (GPR)"] * 100,
            mode="markers",
            marker=dict(color=ACCENT, size=11, symbol="diamond"),
            name="With current tension (used by the model)",
        )
    )
    fig.update_layout(
        height=340,
        margin=dict(l=10, r=10, t=30, b=10),
        plot_bgcolor="white",
        title=dict(text="Chance per year that supply is cut", font=dict(size=14)),
        xaxis_title="% per year (bar: history; line: 90% range)",
        legend=dict(orientation="h", y=-0.25),
    )
    fig.update_xaxes(gridcolor=GRID)
    st.plotly_chart(fig, width="stretch")

with right:
    fig = go.Figure()
    for cause, colour in CAUSE_COLOURS.items():
        e = events[events["cause"] == cause]
        if e.empty:
            continue
        fig.add_trace(
            go.Scatter(
                x=pd.to_datetime(e["start"]),
                y=[names[r] for r in e["region"]],
                mode="markers",
                marker=dict(
                    size=8 + 2.2 * e["equivalent_weeks"],
                    color=colour,
                    opacity=0.85,
                    line=dict(color="white", width=1),
                ),
                name=cause.capitalize(),
                text=e["name"],
                customdata=e["equivalent_weeks"],
                hovertemplate="%{text}<br>%{x|%b %Y}<br>%{customdata:.1f} equivalent weeks<extra></extra>",
            )
        )
    fig.update_layout(
        height=340,
        margin=dict(l=10, r=10, t=30, b=10),
        plot_bgcolor="white",
        title=dict(text="The events (size = equivalent weeks)", font=dict(size=14)),
        yaxis=dict(categoryorder="array", categoryarray=[names[c] for c in reversed(base.codes)]),
        legend=dict(orientation="h", y=-0.25),
    )
    fig.update_xaxes(gridcolor=GRID, range=["2010-07-01", "2026-06-30"])
    st.plotly_chart(fig, width="stretch")

st.info(
    "**Reading this:** Japan has the most events (four earthquakes and fires), but most were "
    "short. China has fewer but longer ones (Shanghai 2022, Nexperia 2025), and its current "
    "tension is above normal. The Philippines and the EU have no recorded event, so they get "
    "the small rate the method gives any region with none.",
    icon="💡",
)

# --- Catalogue ------------------------------------------------------------------------
st.subheader("The disruption catalogue")
cat_view = events[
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
cat_view["region"] = cat_view["region"].map(names)
st.dataframe(
    cat_view,
    hide_index=True,
    width="stretch",
    column_config={
        "start": st.column_config.DateColumn("start", format="MMM YYYY"),
        "chips": st.column_config.TextColumn("what was hit", width="large"),
        "stop_weeks": st.column_config.NumberColumn("stop (weeks)", format="%.1f"),
        "ramp_weeks": st.column_config.NumberColumn("ramp (weeks)", format="%.1f"),
        "ramp_loss": st.column_config.NumberColumn("loss in ramp", format="%.0f%%"),
        "equivalent_weeks": st.column_config.NumberColumn("equivalent weeks", format="%.1f"),
        "emdat": st.column_config.TextColumn("EM-DAT no."),
        "source_url": st.column_config.LinkColumn("first source", display_text="open"),
        "n_sources": st.column_config.NumberColumn("sources"),
    },
)
st.caption(
    "Every event and its sources are in config/disruptions.yaml. Equivalent weeks = stop + ramp × "
    "loss in ramp. Scope weights: country 1.0, region 0.75, company 0.5 (the chance that our own "
    "supplier was among those hit; our assumption, tested in the sensitivity analysis)."
)

# --- Shared shocks ------------------------------------------------------------------------
st.subheader("Shocks that hit several regions at once")
blocs = pd.DataFrame(
    [
        {
            "Shock": b.name,
            "Regions": ", ".join(b.members),
            "Chance per year": b.p_disruption.base,
            "Equivalent weeks": b.outage_weeks_median.base,
            "Status": b.p_disruption.status,
            "Source": b.p_disruption.source,
        }
        for b in base.blocs.values()
    ]
)
st.dataframe(
    blocs.style.format({"Chance per year": "{:.1%}", "Equivalent weeks": "{:.0f}"}),
    hide_index=True,
    width="stretch",
    column_config={"Source": st.column_config.TextColumn(width="large")},
)

# --- Hazards (EM-DAT) ----------------------------------------------------------------------
st.subheader("Hazard exposure (EM-DAT), as a check")
if EMDAT_FILE.exists():
    rates = hazard_rates(pd.read_parquet(EMDAT_FILE), base.codes, tuple(cat.meta["window"]))
    rates.index = [names[c] for c in rates.index]
    st.dataframe(rates.style.format("{:.2f}"), width="stretch")
    st.caption(
        "Disasters per year, 2011–2025 (EM-DAT, CRED / UCLouvain; the EU is 27 countries "
        "together). A disaster is not a chip outage: the Philippines has about seven major "
        "disasters a year but no chip outage in the catalogue, and the Renesas fire of 2021, one "
        "of the costliest chip outages, is too small to be in EM-DAT. So hazards are shown as a "
        "check, not used as an input. Possible reasons for the gap: robust plants, or outages "
        "there are reported less in English-language news."
    )
else:
    st.info(
        "No EM-DAT table on this computer. Save the file in data/raw/emdat/ and run "
        "`uv run geosrc ingest emdat`. (EM-DAT is for non-commercial use and never committed, "
        "so the online version does not show this part.)"
    )

# --- Excluded and method ------------------------------------------------------------------
with st.expander(f"Checked but not counted ({len(cat.excluded)})"):
    for x in cat.excluded:
        st.markdown(f"**{x.name}**: {x.reason}")

with st.expander("Method"):
    st.markdown(
        f"""
1. **Weight** each event by its scope: country 1.0, region 0.75, company 0.5.
2. **Rate per year** = (weighted events + 0.5) / {cat.years} years. The 0.5 is the Jeffreys
   estimate for a rare-event (Poisson) rate: a region with no events still gets a small rate
   rather than zero. Chance per year = 1 − e^(−rate); the range is the 5% and 95% quantile.
3. **Equivalent weeks** per event = stop weeks + ramp weeks × share missing during the ramp.
4. **Outage length** per region = geometric mean of its events' equivalent weeks, pulled towards
   the all-event value ({est.attrs["pooled_weeks"]:.1f} weeks) as if that were one more event.
   Spread (lognormal sigma) = {est.attrs["sigma"]:.2f}, from all events.
5. **Current tension**: the chance is then scaled by the region's recent GPR against its own
   10-year average (switch off on the Overview page).

Code: `src/geosourcing/risk/disruptions.py`. A test checks that the numbers in
`config/assumptions.yaml` are exactly the ones this method gives.
"""
    )
