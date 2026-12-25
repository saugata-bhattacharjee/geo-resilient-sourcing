"""Data & Sources: every model number, where it comes from, and what the data changed.

This page is the audit trail for the paper. A reader (or the professor) can see
for each of the model's numbers whether it is computed from data, taken from the
literature, our own assumption, or still a placeholder.
"""

from __future__ import annotations

import pandas as pd
import plotly.graph_objects as go
import streamlit as st

from geosourcing import app_ui as ui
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
from geosourcing.risk import benchmarks, costs

st.set_page_config(page_title="Sources & numbers", layout="wide")
ui.style()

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

n_sourced = int(table["status"].ne("Placeholder").sum())
counts = table["status"].value_counts().reindex(STATUS_LABELS.values(), fill_value=0)
ui.hero(
    "Behind the numbers · Sources & numbers",
    "Can we trust these numbers?",
    f"<b>{int(counts['From data'] + counts['From literature'])} of {len(table)} model numbers</b> "
    "come from data, studies or official reports; the other "
    f"{int(counts['Our assumption'])} are our own stated assumptions. Every number has a low and a "
    "high value that the sensitivity analysis tests, and every source is listed below.",
)
ui.cards(
    [
        ui.Stat(
            "From data or studies",
            str(int(counts["From data"] + counts["From literature"])),
            "official statistics, company reports, peer-reviewed papers",
            "good",
        ),
        ui.Stat(
            "Our stated assumptions",
            str(int(counts["Our assumption"])),
            "judgement calls, each with a low and a high value",
            "warn",
        ),
        ui.Stat(
            "Still open",
            str(int(counts["Placeholder"])),
            "numbers without a source yet",
            "good" if counts["Placeholder"] == 0 else "bad",
        ),
        ui.Stat(
            "Datasets read by code",
            "6",
            "Eurostat, GPR, BLS/FRED, Statista, EM-DAT, ECB rates",
            "plain",
        ),
    ]
)
ui.takeaway(
    "Nothing in the model is a free guess: each number shows where it comes from. The weakest "
    "points are stated openly (the automotive price premium, the scope weights, the Philippines' "
    "missing cutoff record) and are the first things the sensitivity analysis varies.",
    head="In short",
)
ui.section("The details")
tabs = st.tabs(
    [
        "📚 Every number",
        "🗄️ Datasets",
        "🔁 What the data changes",
        "💶 How the money numbers are built",
        "📈 Statista benchmarks",
        "📖 References",
    ]
)

with tabs[0]:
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


with tabs[1]:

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
                "latest period": latest(STATISTA_FILE, "period")
                if STATISTA_FILE.exists()
                else "local only",
            },
        ]
    )
    st.dataframe(datasets, hide_index=True, width="stretch")
    st.caption(
        "Refresh the open datasets with `uv run geosrc ingest all`. Statista files are saved by hand "
        "in data/raw/statista/ and read with `uv run geosrc ingest statista`."
    )


with tabs[2]:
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
                "Switch it off on the page The best way to buy (sidebar)."
            )
        else:
            st.info("GPR data not found. Run `uv run geosrc ingest gpr`.")


with tabs[3]:
    inp = costs.load_inputs()
    cn = costs.china_price(inp)
    sc = costs.shortage_cost(inp)
    fx = inp["fx"]["usd_per_eur"]["base"]
    pr, sh = inp["price"], inp["shortage"]
    m1, m2 = st.columns(2)
    m1.metric(
        "Price of one car-grade discrete chip from China",
        f"€{cn.base:.3f}",
        help=f"Range €{cn.low:.3f} – €{cn.high:.3f}",
    )
    m2.metric(
        "Cost of one missing chip (view B)",
        f"€{sc.base:.2f}",
        help=f"Range €{sc.low:.2f} (view A) – €{sc.high:.2f} (view C)",
    )
    left, right = st.columns(2)
    with left:
        st.markdown(
            f"""
    **Price per chip**

    | Input | Value | Source |
    |---|---|---|
    | World price per discrete chip, 2025 | ${pr["world_asp_usd"]["base"]:.3f} | Statista Market Insights |
    | × China vs world | {pr["china_vs_world"]["base"]:.3f} | Statista (Prismark/SIA, WSTS) |
    | × automotive premium | {pr["automotive_premium"]["base"]:.1f} | Promwad (2025), lower end |
    | ÷ USD per EUR | {fx:.4f} | ECB, average 2025 |
    | **= China price** | **€{cn.base:.3f}** | other countries × cost index |
    """
        )
    with right:
        rows = "".join(
            f"| {v}{' (base)' if v == sh['view'] else ''} | {sh['views'][v].split(':')[0]} | "
            f"${costs.loss_per_car_usd(inp, v):,.0f} | €{costs.loss_per_car_usd(inp, v) / sh['chips_per_car']['base'] / fx:.2f} |\n"
            for v in "ABC"
        )
        st.markdown(
            "**Cost of a missing chip** = loss per car not built ÷ "
            f"{sh['chips_per_car']['base']:,} chips per car ÷ {fx:.2f}\n\n"
            "| View | Whose loss | Loss per car | Per chip |\n|---|---|---|---|\n" + rows
        )
    st.caption(
        f"Revenue per car not built: ${sh['revenue_per_lost_car_usd']['base']:,} (AlixPartners, 2021). "
        f"EBIT margins 2022–2024: carmakers {sh['oem_ebit_margin']['base']:.1%}, suppliers "
        f"{sh['supplier_ebit_margin']['base']:.2%} (Bain). Chips per car: about 1,400–1,500 (SEMI); "
        "counting all chips, not only discrete ones, is cautious. All inputs and sources: "
        "config/cost_inputs.yaml."
    )


with tabs[4]:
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
            "🔒 **Licensed data, shown in the local version only.** These Statista tables come "
            "through the SRH library licence, so they are not published online. The values the "
            "model takes from them are listed with their sources in the *Every number* tab. "
            "To see the tables locally: save the files in data/raw/statista/ and run "
            "`uv run geosrc ingest statista`."
        )


with tabs[5]:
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
    - Marani, M., Katul, G. G., Pan, W. K. and Parolari, A. J. (2021). Intensity and frequency of
      extreme novel epidemics. *PNAS*, 118(35), e2105482118. Pandemic-type shock.
    - EM-DAT, CRED / UCLouvain, Brussels (2026). The international disaster database, public table.
    - Siemens (2024). *The True Cost of Downtime 2024.* Cost of an idle car plant.
    - ACEA (16 Oct 2025). Press release on Nexperia chip stocks; S&P Global Mobility (23 Oct 2025).
    - Disruption catalogue sources: config/disruptions.yaml (company press releases and news).
    - Rockafellar, R. T. and Uryasev, S. (2000). Optimization of conditional value-at-risk.
      *Journal of Risk*, 2(3), 21–41. CVaR optimisation.
    - US Bureau of Labor Statistics. Producer Price Index by Industry: Semiconductor and Related
      Device Manufacturing (PCU33443344), retrieved from FRED, Federal Reserve Bank of St. Louis.
    """
    )


ui.glossary()
ui.next_step(
    "pages/9_Method.py",
    "How the model works",
    back=("pages/5_What_if.py", "Step 4 · What if?"),
)
