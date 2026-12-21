"""Data & Sources: every model number, where it comes from, and what the data changed.

This page is the audit trail for the paper. A reader (or the professor) can see
for each of the model's numbers whether it is computed from data, taken from the
literature, our own assumption, or still a placeholder.
"""

from __future__ import annotations

import pandas as pd
import plotly.graph_objects as go
import streamlit as st

from geosourcing.config import load_assumptions
from geosourcing.contracts import STATUS_LABELS
from geosourcing.derive import (
    COMEXT_FILE,
    GERMANY_MIX,
    GPR_FILE,
    PROCESSED,
    load_model,
    parameter_table,
)
from geosourcing.risk import benchmarks

st.set_page_config(page_title="Data & Sources · Geo-resilient chip sourcing", layout="wide")

INK, MUTED, GRID = "#14212E", "#5B6670", "#E5E1D8"
STATUS_COLOURS = {
    "From data": "#3A7D5C",
    "From literature": "#2F6DB5",
    "Our assumption": "#C08A1E",
    "Placeholder": "#B5452F",
}
BUCKET_NAMES = {
    "EU": "European Union",
    "CN": "China",
    "MY": "Malaysia",
    "JP": "Japan",
    "PH": "Philippines",
    "US": "United States",
    "TW": "Taiwan",
    "Other": "Other countries",
}


@st.cache_data(show_spinner=False)
def loaded():
    base = load_assumptions()
    derived, links = load_model(use_gpr=True)
    return base, derived, links


base, derived, links = loaded()
table = parameter_table(base)

st.title("Data & Sources")
st.caption(
    "Every number the model uses, where it comes from, and what the downloaded data changes. "
    "This page is the audit trail behind the paper."
)

# --- Progress -------------------------------------------------------------------
counts = table["status"].value_counts().reindex(STATUS_LABELS.values(), fill_value=0)
done = int(counts.drop("Placeholder").sum())
st.subheader(f"{done} of {len(table)} model numbers have a source")
st.progress(done / len(table))
cols = st.columns(4)
for col, (label, n) in zip(cols, counts.items(), strict=True):
    col.metric(label, int(n))
st.caption(
    "None of the 26 base numbers is computed from data yet, but the data already adds two inputs "
    "on top of them (see *What the data changes* below): Germany's actual supplier mix and the "
    "tension scaling of the cutoff chances. "
    "**From data**: computed from a downloaded dataset. **From literature**: a cited study. "
    "**Our assumption**: our judgement, stated and tested in the sensitivity analysis. "
    "**Placeholder**: not sourced yet; steps 2 and 3 of the build plan replace these."
)

# --- Datasets -------------------------------------------------------------------
st.subheader("Datasets the app downloads")


def latest(path, col: str) -> str:
    if not path.exists():
        return "not downloaded"
    d = pd.read_parquet(path, columns=[col])[col]
    return str(d.max())[:10]


ppi_file = PROCESSED / "ppi_pcu33443344.parquet"
STATISTA_FILE = PROCESSED / "statista_facts.parquet"
datasets = pd.DataFrame(
    [
        {
            "dataset": "Eurostat Comext DS-045409: German imports by partner",
            "used for": "Exposure page; Germany's actual 2025 supplier mix",
            "licence": "Open (Eurostat reuse policy)",
            "latest period": latest(COMEXT_FILE, "period"),
        },
        {
            "dataset": "Geopolitical Risk index, country level (Caldara and Iacoviello, 2022)",
            "used for": "Scaling each country's cutoff chance by current tension",
            "licence": "Open, free for research",
            "latest period": latest(GPR_FILE, "month"),
        },
        {
            "dataset": "US producer price index, semiconductors (BLS, series PCU33443344, via FRED)",
            "used for": "Price trend check (step 3)",
            "licence": "Open (US government)",
            "latest period": latest(ppi_file, "date"),
        },
        {
            "dataset": "Statista (SRH licence): chip prices, chip value per car, 2021 shortage losses",
            "used for": "Price per chip and cost of a missing chip (step 3)",
            "licence": "Licensed: stays on this computer, never committed",
            "latest period": latest(STATISTA_FILE, "period"),
        },
    ]
)
st.dataframe(datasets, hide_index=True, width="stretch")
st.caption(
    "Refresh the open datasets with `uv run geosrc ingest all`. Statista files are saved by hand "
    "in data/raw/statista/ and read with `uv run geosrc ingest statista`."
)

# --- What the data changes --------------------------------------------------------
st.subheader("What the data changes in the model")
left, right = st.columns(2)

with left:
    st.markdown(f"**1. Germany's actual supplier mix ({links.mix_year or 'no data'})**")
    if links.mix_raw is not None:
        raw = links.mix_raw.rename("share of imports").to_frame()
        raw.index = [BUCKET_NAMES.get(k, k) for k in raw.index]
        model = pd.Series(links.mix_model)
        model.index = [BUCKET_NAMES.get(k, k) for k in model.index]
        raw["share in the model"] = model.reindex(raw.index)
        fig = go.Figure()
        fig.add_trace(
            go.Bar(
                y=raw.index,
                x=raw["share of imports"] * 100,
                orientation="h",
                name="Share of imports",
                marker_color="#B8BEC6",
            )
        )
        fig.add_trace(
            go.Bar(
                y=raw.index,
                x=raw["share in the model"] * 100,
                orientation="h",
                name="Rescaled for the model",
                marker_color="#B04A08",
            )
        )
        fig.update_layout(
            barmode="group",
            height=360,
            margin=dict(l=10, r=10, t=10, b=10),
            plot_bgcolor="white",
            xaxis_title="Share of German discrete-chip imports (%)",
            yaxis=dict(autorange="reversed"),
            legend=dict(orientation="h", y=-0.2),
        )
        fig.update_xaxes(gridcolor=GRID)
        st.plotly_chart(fig, width="stretch")
        st.caption(
            f"Becomes the portfolio **{GERMANY_MIX}**. The six model regions cover "
            f"{links.coverage:.1%} of imports; Taiwan and other countries are left out and the "
            "rest is rescaled to 100%. Caution: for EU partners Comext records the country the "
            "goods were sent from, so the EU share includes Asian chips routed through EU hubs."
        )
    else:
        st.info("Comext data not found. Run `uv run geosrc ingest comext`.")

with right:
    month = f"{links.gpr_month:%B %Y}" if links.gpr_month is not None else "no data"
    st.markdown(f"**2. Current geopolitical tension (GPR, up to {month})**")
    if links.gpr_ratio is not None:
        g = pd.DataFrame(
            {
                "tension ratio": links.gpr_ratio.reindex(base.codes),
                "cutoff chance before": pd.Series(links.p_before),
                "cutoff chance after": pd.Series(links.p_after),
            }
        )
        g.index = [base.countries[c].name for c in g.index]
        g["change"] = g["cutoff chance after"] / g["cutoff chance before"] - 1
        st.dataframe(
            g.style.format(
                {
                    "tension ratio": "{:.2f}",
                    "cutoff chance before": "{:.1%}",
                    "cutoff chance after": "{:.1%}",
                    "change": "{:+.0%}",
                }
            ),
            width="stretch",
        )
        gl = base.gpr_link
        st.caption(
            "Tension ratio = average GPR of the last "
            f"{gl.recent_months} months ÷ the country's own {gl.baseline_years}-year average "
            "(1.00 = normal). Cutoff chance after = before × ratio, limited to "
            f"{gl.floor}–{gl.cap}. The 'before' values are still placeholders (step 2). "
            "The index counts news coverage, so the US scores high as an actor in conflicts; "
            "that is why the effect is limited and tested in the sensitivity analysis. "
            "Switch it off on the Overview page."
        )
    else:
        st.info("GPR data not found. Run `uv run geosrc ingest gpr`.")

# --- Statista benchmarks ---------------------------------------------------------------
st.subheader("Benchmarks from Statista (inputs for step 3)")
if STATISTA_FILE.exists():
    facts = pd.read_parquet(STATISTA_FILE)
    prices = benchmarks.price_per_chip(facts)
    ratio = benchmarks.china_price_ratio(prices)
    shortage = benchmarks.shortage_2021(facts)
    c1, c2, c3 = st.columns(3)
    latest_year = prices["mi_rev_per_unit"].dropna().index.max()
    c1.metric(
        f"World price per discrete chip, {latest_year}",
        f"${prices.loc[latest_year, 'mi_rev_per_unit']:.3f}",
        help="Statista Market Insights revenue ÷ volume (actual years only).",
    )
    c2.metric(
        "China price vs world average",
        f"{ratio.mean():.2f}×",
        help=f"Average over {', '.join(ratio.index)}: China ASP (Prismark/SIA) ÷ WSTS revenue "
        "per Prismark unit. China prices are rounded to 2 decimals, so this is ±10%.",
    )
    c3.metric(
        "Carmaker revenue lost per car not built, 2021",
        f"${shortage['revenue_per_lost_vehicle_usd']:,.0f}",
        help=f"AlixPartners: ${shortage['revenue_loss_bn_usd']:.0f}bn lost for "
        f"{shortage['vehicles_lost_m']:.1f}m vehicles. Revenue, not profit.",
    )
    st.dataframe(
        prices.rename(
            columns={
                "mi_price": "Market Insights price",
                "mi_rev_per_unit": "MI revenue ÷ volume",
                "wsts_rev_per_unit": "WSTS revenue ÷ MI volume",
                "wsts_per_prismark": "WSTS revenue ÷ Prismark units",
                "china_asp": "China price (Prismark)",
            }
        ).style.format("{:.3f}", na_rep="–"),
        width="stretch",
    )
    st.caption(
        "Price of one discrete chip in US dollars, actual years only (forecasts left out). "
        "These are averages over all discrete chips; automotive-grade parts cost more, which "
        f"step 3 has to account for. Chip value per car: ${shortage['chip_value_per_car_usd_2016']:.0f} "
        f"(2016, Credit Suisse); combustion car ${shortage['chip_value_ice_usd_2016']:.0f}, "
        f"electric car ${shortage['chip_value_bev_usd_2016']:.0f} (Infineon, 2016)."
    )
else:
    st.info(
        "No Statista table on this computer. Save the files in data/raw/statista/ and run "
        "`uv run geosrc ingest statista`. (The files are licensed and never committed, so the "
        "online version of the app does not show this part.)"
    )

# --- Parameter register -------------------------------------------------------------
st.subheader("Parameter register")
f1, f2 = st.columns(2)
status_pick = f1.multiselect("Status", list(STATUS_LABELS.values()), default=[])
group_pick = f2.multiselect("Group", sorted(table["group"].unique()), default=[])
view = table
if status_pick:
    view = view[view["status"].isin(status_pick)]
if group_pick:
    view = view[view["group"].isin(group_pick)]


def colour_status(v: str) -> str:
    c = STATUS_COLOURS.get(v)
    return f"color: white; background-color: {c}; font-weight: 600" if c else ""


st.dataframe(
    view.drop(columns="path").style.map(colour_status, subset=["status"]),
    hide_index=True,
    width="stretch",
    column_config={
        "base": st.column_config.NumberColumn("base", format="%.3f"),
        "low": st.column_config.NumberColumn("low", format="%.3f"),
        "high": st.column_config.NumberColumn("high", format="%.3f"),
        "source": st.column_config.TextColumn("source", width="large"),
    },
)
st.caption(
    "Values are the ones in config/assumptions.yaml, before the GPR adjustment. "
    "Low and high are the range for the sensitivity analysis."
)
st.download_button(
    "Download the register as CSV (for the paper's appendix)",
    table.to_csv(index=False).encode("utf-8"),
    file_name="parameter_register.csv",
    mime="text/csv",
)

# --- References ----------------------------------------------------------------------
st.subheader("References used so far")
st.markdown(
    """
- Boston Consulting Group and Semiconductor Industry Association (2020). *Government Incentives
  and US Competitiveness in Semiconductor Manufacturing.* Cost gap between fab locations.
- Caldara, D. and Iacoviello, M. (2022). Measuring geopolitical risk. *American Economic Review*,
  112(4), 1194–1225. Country GPR index.
- Eurostat (2026). *EU trade since 1988 by HS2-4-6 and CN8* (DS-045409), Comext database.
- Statista (2026), via SRH licence: Market Insights *Discrete Semiconductors – Worldwide*;
  WSTS discrete revenue (ID 266992); Prismark/SIA China ASP (684357) and shipments (668696);
  AlixPartners 2021 shortage loss (1280639); MotorTrend vehicles removed (1288308);
  Credit Suisse chip value per car (753926); Infineon content by vehicle type (653017).
- Rockafellar, R. T. and Uryasev, S. (2000). Optimization of conditional value-at-risk.
  *Journal of Risk*, 2(3), 21–41. CVaR optimisation.
- US Bureau of Labor Statistics. Producer Price Index by Industry: Semiconductor and Related
  Device Manufacturing (PCU33443344), retrieved from FRED, Federal Reserve Bank of St. Louis.
"""
)
