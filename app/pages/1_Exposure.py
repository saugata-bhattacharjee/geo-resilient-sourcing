"""Step 1: where Germany's chips come from, how concentrated that is,
and how tense the supplier countries are (research question 1).

Reads the tables written by `uv run geosrc ingest all`.
"""

from __future__ import annotations

import pandas as pd
import plotly.graph_objects as go
import streamlit as st

from geosourcing import app_ui as ui
from geosourcing.ingest.comext import product_group
from geosourcing.ingest.gpr import with_country
from geosourcing.ingest.store import load_table
from geosourcing.risk import concentration, gpr_ratio, shares, with_eu
from geosourcing.risk.exposure import annual_values

st.set_page_config(page_title="1 · Where our chips come from", layout="wide")
ui.style()

INK, MUTED, ACCENT, GRID = "#14212E", "#5B6670", "#B04A08", "#E5E1D8"
BUCKET_COLOURS = {
    "CN": "#B04A08",
    "TW": "#8A5CB8",
    "MY": "#E08A2E",
    "PH": "#C24E6B",
    "JP": "#3A9C7A",
    "US": "#2F6DB5",
    "EU": "#14212E",
    "Other": "#9AA3AD",
}
NAMES = {
    "CN": "China", "TW": "Taiwan", "MY": "Malaysia", "PH": "Philippines", "JP": "Japan",
    "US": "United States", "EU": "EU member states", "Other": "Other countries",
    "NL": "Netherlands", "KR": "South Korea", "TH": "Thailand", "IE": "Ireland",
    "FR": "France", "SG": "Singapore", "MT": "Malta", "AT": "Austria", "HU": "Hungary",
    "CZ": "Czechia", "IT": "Italy", "VN": "Viet Nam", "HK": "Hong Kong", "IN": "India",
    "GB": "United Kingdom", "CH": "Switzerland", "IL": "Israel", "MX": "Mexico",
    "DE": "Germany", "BE": "Belgium", "ES": "Spain", "PL": "Poland",
}  # fmt: skip
GROUPS = {
    "discrete": "Discrete chips (HS 8541, without LEDs and solar)",
    "ic": "Integrated circuits (HS 8542)",
    "discrete_incl_pv": "HS 8541 incl. solar and LEDs (old download)",
}


def layout(fig: go.Figure, height: int = 380, **kw) -> go.Figure:
    return ui.chart(fig, height=height, **kw)


@st.cache_data(show_spinner=False)
def load():
    trade = load_table("comext_de_imports_annual")
    if trade is not None:
        trade = trade.assign(product=trade["product"].astype(str))
        if "group" not in trade.columns:
            trade = trade.assign(group=trade["product"].map(product_group))
    gpr = load_table("gpr_country_monthly")
    if gpr is not None:
        gpr = with_eu(with_country(gpr))
    ppi = load_table("ppi_pcu33443344")
    return trade, gpr, ppi


trade, gpr, ppi = load()

if trade is None:
    ui.hero("Step 1 of 4 · Where our chips come from", "Where do Germany's chips come from?", "")
    st.error("No trade data yet. Run `uv run geosrc ingest all` in the terminal, then reload.")
    st.stop()

# --- Controls ------------------------------------------------------------
available = [g for g in GROUPS if g in set(trade["group"])]
with st.sidebar:
    st.subheader("Settings")
    group = st.radio("Product", available, format_func=GROUPS.get)
    values = annual_values(trade, group)
    years = sorted(values["year"].unique())
    year = st.select_slider("Year", years, value=years[-1])
    start = st.select_slider("Charts start in", years, value=max(years[0], 2005))

by_bucket = shares(values, by="bucket")
by_partner = shares(values)
conc = concentration(values)
now = by_bucket[by_bucket["year"] == year].set_index("bucket")["share"]
c_now = conc.set_index("year").loc[year]
cn = by_bucket[by_bucket["bucket"] == "CN"].set_index("year")["share"]
cn_start = cn.get(start, cn.iloc[0])
top_region = now.drop("Other", errors="ignore").idxmax()
level = (
    "high" if c_now.hhi_extra_eu >= 1800 else "moderate" if c_now.hhi_extra_eu >= 1000 else "low"
)

ui.hero(
    "Step 1 of 4 · Where our chips come from",
    "Where do Germany's chips come from?",
    f"In {year}, <b>{now.get('CN', 0):.0%} of Germany's {('discrete chips' if group == 'discrete' else 'chip imports')} "
    f"came from China</b>, {now.get('CN', 0) / cn_start:.1f} times its share in {start}. "
    f"EU countries sent {c_now.eu_share:.0%}, but much of that is Asian chips passing through "
    f"European hubs. Outside the EU, supply is <b>{level}ly concentrated</b> on a few countries.",
)

if group == "discrete_incl_pv":
    st.warning(
        "This table is the old four-digit download. HS 8541 also holds solar modules and LEDs, "
        "which dominate imports from China and the Netherlands. Run `uv run geosrc ingest comext` "
        "again to get the chip-only codes.",
        icon="⚠️",
    )
n_partners = values["partner"].nunique()
if n_partners <= 30:
    st.info(
        f"Shares are of the {n_partners} partner countries downloaded, not of all of Germany's "
        "imports. 'Other countries' means the other downloaded partners.",
        icon="ℹ️",
    )

ui.cards(
    [
        ui.Stat("From China", f"{now.get('CN', 0):.0%}", f"{cn_start:.0%} in {start}", "accent"),
        ui.Stat(
            "Sent from EU countries",
            f"{c_now.eu_share:.0%}",
            "includes Asian chips routed through EU hubs",
            "plain",
        ),
        ui.Stat(
            "From Taiwan",
            f"{now.get('TW', 0):.1%}",
            "small for discrete chips; much larger for processors" if group == "discrete" else "",
            "plain",
        ),
        ui.Stat(
            "Concentration outside the EU",
            level.capitalize(),
            f"HHI {c_now.hhi_extra_eu:,.0f} of 10,000 (1,800+ counts as high)",
            "bad" if level == "high" else "warn" if level == "moderate" else "good",
        ),
    ]
)

# --- Main picture ---------------------------------------------------------------------------
ui.section(
    "How the picture changed", f"Share of import value by supplier region, {start}–{years[-1]}."
)
fig = go.Figure()
d = by_bucket[by_bucket["year"] >= start]
for b, colour in BUCKET_COLOURS.items():
    s = d[d["bucket"] == b]
    if s.empty:
        continue
    focus = b in ("CN", "EU")
    fig.add_trace(
        go.Scatter(
            x=s["year"], y=s["share"] * 100, name=NAMES[b], mode="lines",
            line=dict(color=colour if focus else colour, width=4 if focus else 1.5),
            opacity=1 if focus else 0.55,
        )
    )  # fmt: skip
last = d[d["year"] == d["year"].max()].set_index("bucket")["share"]
if "CN" in last:
    fig.add_annotation(
        x=d["year"].max(),
        y=last["CN"] * 100,
        text=f"China {last['CN']:.0%}",
        showarrow=False,
        xanchor="left",
        xshift=8,
        font=dict(color=ACCENT, size=13),
    )
layout(
    fig, height=420, yaxis_title="Share of import value (%)", margin=dict(l=10, r=80, t=20, b=10)
)
st.plotly_chart(fig, width="stretch")
ui.how_to_read(
    "each line is one supplier region's share of what Germany paid for imported chips. China (thick, "
    "orange) and EU countries (thick, dark) are highlighted; the thin lines are the rest."
)
ui.takeaway(
    "A German Tier-1 depends on China for more than a quarter of its discrete chips, a share that "
    "has more than doubled. If China stops exports, as it did for Nexperia in October 2025, "
    "there is no quick replacement: qualifying a new chip supplier takes months. That is why "
    "step 2 asks how often such cutoffs happen."
)

# --- Details ----------------------------------------------------------------------------------
ui.section("The details")
t1, t2, t3, t4, t5 = st.tabs(
    [
        "🏆 Largest partner countries",
        "🎯 How concentrated?",
        "🌡️ Today's tension",
        "💲 Chip prices",
        "⚠️ Limits of the data",
    ]
)

with t1:
    st.markdown(f"**Largest partners in {year}**")
    top = by_partner[by_partner["year"] == year].nlargest(12, "share").iloc[::-1]
    eurostat_names = (
        trade.drop_duplicates("partner")
        .set_index("partner")["partner_label"]
        .str.split(" \\(")
        .str[0]
        if "partner_label" in trade.columns
        else pd.Series(dtype=str)
    )
    labels = top["partner"].map(lambda p: NAMES.get(p) or eurostat_names.get(p, p))
    fig = go.Figure(
        go.Bar(
            x=top["share"] * 100, y=labels, orientation="h",
            marker_color=[BUCKET_COLOURS.get(p, "#9AA3AD") for p in top["partner"]],
            text=[f"{s:.1%}  ·  €{v / 1e9:.2f}bn" for s, v in zip(top["share"], top["value"], strict=False)],
            textposition="outside",
        )
    )  # fmt: skip
    layout(
        fig,
        xaxis_title="Share (%)",
        xaxis=dict(range=[0, top["share"].max() * 100 * 1.45]),
        showlegend=False,
    )
    st.plotly_chart(fig, width="stretch")
    st.caption(f"{year}, by value in euros. Colours as in the main chart; grey = other countries.")

with t2:
    st.markdown("**Concentration over time (HHI: 0 = spread out, 10,000 = one country)**")
    d = conc[conc["year"] >= start]
    fig = go.Figure()
    fig.add_trace(
        go.Scatter(
            x=d["year"],
            y=d["hhi_extra_eu"],
            name="Non-EU partners only",
            line=dict(color=ACCENT, width=3),
        )
    )
    fig.add_trace(
        go.Scatter(
            x=d["year"],
            y=d["hhi_all"],
            name="All partners",
            line=dict(color=INK, width=1.5, dash="dash"),
        )
    )
    fig.add_hline(
        y=1800,
        line=dict(color=MUTED, width=1, dash="dot"),
        annotation_text="1,800",
        annotation_position="top left",
    )
    layout(fig, yaxis_title="HHI (0 to 10,000)")
    st.plotly_chart(fig, width="stretch")
    st.caption(
        "The dotted line marks 1,800, the 'highly concentrated' threshold in the 2023 US "
        "merger guidelines; a reference point, not a rule for supply markets."
    )

with t3:
    st.markdown("**Geopolitical tension now, against each country's own normal**")
    if gpr is None:
        st.info("No GPR data yet. Run `uv run geosrc ingest gpr`.")
    else:
        ratio = gpr_ratio(gpr).reindex(["CN", "TW", "MY", "PH", "JP", "US", "EU"]).dropna()
        fig = go.Figure(
            go.Bar(
                x=[NAMES[c] for c in ratio.index], y=ratio.values,
                marker_color=[BUCKET_COLOURS[c] for c in ratio.index],
                text=[f"{r:.2f}" for r in ratio.values], textposition="outside",
            )
        )  # fmt: skip
        fig.add_hline(y=1, line=dict(color=MUTED, width=1, dash="dot"))
        layout(
            fig,
            yaxis_title="Last 12 months ÷ 10-year average",
            yaxis=dict(range=[0, ratio.max() * 1.25]),
        )
        st.plotly_chart(fig, width="stretch")
        st.caption(
            f"Above 1: more tension than usual. Data up to {gpr['month'].max():%B %Y}. "
            "This ratio scales each country's base cutoff chance; it is not a probability."
        )

with t4:
    if ppi is None:
        st.info("No price data yet. Run `uv run geosrc ingest ppi`.")
    else:
        st.markdown("**Semiconductor producer prices (US PPI, Dec 1984 = 100)**")
        p = ppi[ppi["date"] >= pd.Timestamp(f"{start}-01-01")]
        fig = go.Figure(go.Scatter(x=p["date"], y=p["value"], line=dict(color=INK, width=2)))
        layout(fig, height=300, yaxis_title="Index")
        st.plotly_chart(fig, width="stretch")
        last = ppi.iloc[-1]
        dec = ppi[ppi["date"] == pd.Timestamp(f"{last.date.year - 1}-12-01")]
        if not dec.empty:
            change = last.value / dec.value.iloc[0] - 1
            st.caption(
                f"{last.date:%B %Y}: {last.value:.1f}, {change:+.0%} since December "
                f"{last.date.year - 1}. US producer prices, used as a trend signal only."
            )

with t5:
    st.markdown(
        "- **Origin versus consignment.** For non-EU partners Comext records the country of origin; "
        "for EU partners, the member state the goods came from. Chips 'from the Netherlands' "
        "include Asian chips routed through Dutch hubs, so the EU share overstates European production.\n"
        "- **Value, not volume.** Shares use euros. Quantities are in 100 kg, which compares "
        "product mixes, not numbers of chips.\n"
        "- **The GPR index counts news, not risk.** Ranking countries against each other made the "
        "US the riskiest supplier, so the model only uses each country's change against its own past.\n"
        "- **Tier-1 view.** These are imports into Germany as a whole, a proxy for the exposure of "
        "the Tier-1 supplier in our case, not its own purchase data."
    )

ui.glossary()
ui.next_step(
    "pages/3_Country_risk.py",
    "Step 2 · How often supply breaks",
    back=("pages/0_Start.py", "Start here"),
)
