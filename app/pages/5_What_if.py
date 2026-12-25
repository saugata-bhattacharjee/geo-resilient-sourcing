"""Step 4: what if? Stress tests and sensitivity.

Does the advice from step 3 still hold when things go worse than expected, or when our
numbers are wrong? Logic in src/geosourcing/analysis/whatif.py.
"""

from __future__ import annotations

import pandas as pd
import plotly.graph_objects as go
import streamlit as st

from geosourcing import app_ui as ui
from geosourcing.analysis import whatif
from geosourcing.derive import GERMANY_MIX
from geosourcing.headline import compute

st.set_page_config(page_title="4 · What if?", layout="wide")
ui.style()

N_YEARS = 10_000
MIX_COLOURS = {
    GERMANY_MIX: ui.INK,
    "All China": "#C9B9A6",
    "China + EU": "#8FA3B5",
    "Friend-shored mix": "#3A9C7A",
    "Best mix": ui.ACCENT,
}


@st.cache_data(show_spinner=False)
def stress():
    h = compute()
    a, m = whatif.base_model()
    mixes = {**a.portfolios, "Best mix": h.best_mix}
    return whatif.stress_table(m, mixes), whatif.stress_tests(), h


@st.cache_data(show_spinner=False, persist="disk")
def checks(n_years: int):
    return whatif.sensitivity(n_years=n_years)


table, tests, h = stress()
with st.spinner(
    "Re-running the model 57 times with one number changed each time. The first time takes about a minute…"
):
    sens = checks(N_YEARS)
codes = list(h.best_mix)
base = sens[sens["side"] == "base"].iloc[0]
others = sens[sens["side"] != "base"]
wins = int((others["saving"] > 0).sum())
rob = whatif.robustness(sens, codes)
VIEWS = "Cost of a missing chip (views A / C)"
full = whatif.tornado(sens, "germany_cvar", top=50)
view_swing = full.loc[VIEWS]
torn = full.drop(index=VIEWS).head(10)
cn_today = h.current_mix.get("CN", 0)
_, m0 = whatif.base_model()
cover = m0.stock_weeks / cn_today
long_cut = table.loc["Nexperia, but six months"]

ui.hero(
    "Step 4 of 4 · What if?",
    "Does the best mix still win when things go worse than expected?",
    f"Yes, in direction. We re-ran the model <b>{len(others)} times</b>, each time with one number "
    f"set to its low or high value, and the best mix beat today's mix in a bad year in "
    f"<b>{wins} of {len(others)}</b> runs. How much to buy from each country moves, so the exact "
    "shares are a guide, not a rule. The one case where spreading does not help is a shock that "
    "hits every country at once.",
)

ui.cards(
    [
        ui.Stat("Best mix still safer", f"{wins} of {len(others)}",
                "runs with one number changed", "good" if wins == len(others) else "warn"),
        ui.Stat("Saving in a bad year", f"{others['saving'].min():.0%} – {others['saving'].max():.0%}",
                f"against today's mix (base case {base['saving']:.0%})", "accent"),
        ui.Stat("China in the best mix", f"{rob.loc['CN', 'low']:.0%} – {rob.loc['CN', 'high']:.0%}",
                f"over all runs (base case {rob.loc['CN', 'base']:.0%}, today {cn_today:.0%})", "warn"),
        ui.Stat("Six-month China cutoff", ui.eur_m(long_cut[GERMANY_MIX]),
                f"today's mix · best mix {ui.eur_m(long_cut['Best mix'])} · "
                f"all China {ui.eur_m(long_cut['All China'])}", "bad"),
    ]
)  # fmt: skip

# --- 1. Stress years ----------------------------------------------------------------------------
ui.section(
    "1 · Seven bad years, replayed",
    "What one year would cost if this exact event happened. Hover for the details.",
)
shown = st.multiselect(
    "Mixes to show", list(table.columns), default=[GERMANY_MIX, "All China", "Best mix"]
)
fig = go.Figure()
for mix in shown:
    fig.add_trace(go.Bar(
        y=table.index, x=table[mix] / 1e6, orientation="h", name=mix,
        marker_color=MIX_COLOURS.get(mix, ui.MUTED),
        text=[f"€{v / 1e6:.1f}M" for v in table[mix]], textposition="outside",
        customdata=[t.basis for t in tests],
        hovertemplate="<b>%{y}</b><br>" + mix + ": €%{x:.2f}M<br>%{customdata}<extra></extra>",
    ))  # fmt: skip
ui.chart(fig, height=520, barmode="group", yaxis=dict(autorange="reversed"),
         xaxis=dict(title="Cost of that year (€M)", range=[0, table[shown].max().max() / 1e6 * 1.13 if shown else 1]))  # fmt: skip
st.plotly_chart(fig, width="stretch")
ui.how_to_read(
    f"each group is one bad year. A normal year costs about "
    f"{ui.eur_m(table[GERMANY_MIX].min())} for today's mix; anything above that is the damage "
    "from missing chips. The lengths of the real events come from our catalogue (step 2)."
)
ui.takeaway(
    "<b>Short, one-country cutoffs are absorbed by the safety stock</b>: "
    f"{m0.stock_weeks:g} weeks of stock covers China's {cn_today:.0%} share for about "
    f"{cover:.0f} weeks, so Nexperia 2025 would barely have hurt today's mix. The danger is a <b>long</b> cutoff in a country we depend on: six months without China "
    f"costs today's mix {ui.eur_m(long_cut[GERMANY_MIX])} and the best mix "
    f"{ui.eur_m(long_cut['Best mix'])}. Against a <b>pandemic</b> that hits everyone at once, "
    "no mix helps; only more stock does."
)

# --- 2. What drives the risk --------------------------------------------------------------------
ui.section(
    "2 · Which numbers matter most?",
    "How much today's bad-year cost moves when one number goes to its low or high value.",
)
names = list(reversed(torn.index))
fig = go.Figure()
for side, colour, label in (("low", "#2F6DB5", "Number at its low value"),
                            ("high", ui.ACCENT, "Number at its high value")):  # fmt: skip
    fig.add_trace(go.Bar(
        y=names, x=torn.loc[names, side] / 1e6, orientation="h", name=label, marker_color=colour,
        hovertemplate="%{y}<br>%{x:+.2f} €M<extra>" + label + "</extra>",
    ))  # fmt: skip
ui.chart(fig, height=470, barmode="overlay",
         xaxis=dict(title=f"Change in today's bad year (€M), base {ui.eur_m(base['germany_cvar'])}",
                    zeroline=True, zerolinecolor=ui.MUTED))  # fmt: skip
st.plotly_chart(fig, width="stretch")
ui.how_to_read(
    "this is a <b>tornado chart</b>: the widest bars at the top are the numbers our result depends "
    "on most. Blue is the number at the low end of its range, orange at the high end. A bar to the "
    "right makes a bad year dearer."
)
ui.takeaway(
    "By far the biggest unknown is <b>what a missing chip really costs</b>, which is not in the chart "
    f"because it would dwarf the rest: with view A today's bad year is {ui.eur_m(abs(view_swing['low']), 1)} "
    f"lower, with view C {ui.eur_m(view_swing['high'], 1)} higher (who pays for a line stop, see "
    "step 3). Next come the rare shocks that hit many countries at once and the "
    "amount of safety stock. These are where better data would help most, and they are the "
    "first things to agree with a carmaker in a supply contract.",
    head="Where to look first",
)

# --- 3. Does the advice survive? ----------------------------------------------------------------
ui.section(
    "3 · Does the advice survive?",
    "The share of each country in the best mix: the dot is the base case, the bar shows the "
    "lowest and highest share over every run.",
)
order = rob.sort_values("base")
fig = go.Figure()
fig.add_trace(go.Bar(
    y=[ui.region(c) for c in order.index], x=(order["high"] - order["low"]) * 100,
    base=order["low"] * 100, orientation="h", marker_color="#E7DFD3", name="Range over all runs",
    hovertemplate="%{y}: %{base:.0f}% to %{x:.0f} points more<extra></extra>",
))  # fmt: skip
fig.add_trace(go.Scatter(
    y=[ui.region(c) for c in order.index], x=order["base"] * 100, mode="markers+text",
    marker=dict(size=14, color=ui.ACCENT), text=[f"{v:.0%}" for v in order["base"]],
    textposition="top center", name="Base case",
))  # fmt: skip
ui.chart(fig, height=380, xaxis=dict(title="Share of chips bought (%)", range=[0, 65]))
st.plotly_chart(fig, width="stretch")
ui.how_to_read(
    "a short bar means the advice for that country hardly changes, whatever we assume. A long "
    "bar means the share depends on numbers we are unsure about."
)
less_china = int((others["best_CN"] < h.current_mix.get("CN", 0)).sum())
eu_first = int((others[[f"best_{c}" for c in codes]].idxmax(axis=1) == "best_EU").sum())
ui.takeaway(
    f"The <b>direction</b> holds: in <b>{less_china} of {len(others)}</b> runs the best mix buys less "
    f"from China than today's mix ({cn_today:.0%} of the six regions), and in {eu_first} the EU is its largest "
    "source. The <b>size</b> of each share depends on our assumptions, above all on China's and "
    "the EU's cutoff risk and on China's price. A buyer should read the best mix as 'move this "
    "way', not as exact percentages.",
)

# --- Details ------------------------------------------------------------------------------------
ui.section("The details")
t1, t2, t3, t4, t5 = st.tabs(
    ["🧾 Every run", "🌪️ The seven bad years", "🇵🇭 The Philippines check", "🧮 Stress table",
     "🛠️ Method"]
)  # fmt: skip
with t1:
    tab = sens.copy()
    tab["Side"] = tab["side"].map({"low": "low", "high": "high", "base": "—"})
    tab["Today: bad year"] = tab["germany_cvar"].map(ui.eur_m)
    tab["Best mix: bad year"] = tab["best_cvar"].map(ui.eur_m)
    tab["Saving"] = tab["saving"]
    for c in codes:
        tab[ui.REGION_NAMES[c]] = tab[f"best_{c}"]
    cols = ["number", "Side", "Today: bad year", "Best mix: bad year", "Saving",
            *[ui.REGION_NAMES[c] for c in codes]]  # fmt: skip
    st.dataframe(
        tab[cols]
        .rename(columns={"number": "Number changed"})
        .style.format({"Saving": "{:.1%}", **{ui.REGION_NAMES[c]: "{:.0%}" for c in codes}}),
        hide_index=True,
        width="stretch",
        height=520,
    )
    st.caption(
        "Each row changes one number to the low or high end of the range in "
        "config/assumptions.yaml (see Sources & numbers) and keeps all others at their base value. "
        "The cost of a missing chip uses views A (low) and C (high). The last four rows are "
        "special checks. All runs use the same random years."
    )
with t2:
    st.dataframe(
        pd.DataFrame({"Bad year": [t.name for t in tests],
                      "Countries and weeks without chips": [
                          ", ".join(f"{ui.REGION_NAMES[c]} {w:g}" for c, w in t.weeks.items())
                          for t in tests],
                      "Basis": [t.basis for t in tests]}),
        hide_index=True, width="stretch",
    )  # fmt: skip
with t3:
    ph = sens.set_index("number")
    row = ph.loc["Philippines as risky as Malaysia"]
    st.markdown(
        f"""
The Philippines has **no recorded chip cutoff** since 2011, so the model gives it the small
chance any country gets. That may be under-reporting. We therefore gave the Philippines
**Malaysia's cutoff chance** and re-ran the model.

* Philippines share in the best mix: **{base["best_PH"]:.0%} → {row["best_PH"]:.0%}**
* Best mix still safer than today: **{"yes" if row["saving"] > 0 else "no"}**
  (saving {row["saving"]:.1%} instead of {base["saving"]:.1%})

So the advice does not depend on the Philippines being safe; the model simply moves that
share to other countries.
"""
    )
with t4:
    st.dataframe((table / 1e6).style.format("€{:.2f}M"), width="stretch")
with t5:
    st.markdown(
        f"""
1. **Stress years** set fixed weeks without chips for some countries and price that one year
   for each mix (same cost formula as everywhere: buying + stock + missing chips).
2. **One-at-a-time sensitivity.** Every number with a low and a high value is moved to each end
   in turn, with all others at base. For each run we compute today's bad year and re-optimise the
   best mix (weight on bad years 60%, the 'Careful' setting), on {N_YEARS:,} simulated years
   with the same random numbers.
3. **Special checks:** today's tension (GPR) switched off; the Philippines as risky as Malaysia;
   single-company events weighed 0.25 or 1.0 instead of 0.5 when counting cutoffs.
4. **Limits.** One number at a time misses combinations (two numbers wrong together); the ranges
   are our stated ranges, not true probabilities.

Code: `src/geosourcing/analysis/whatif.py`.
"""
    )

ui.glossary()
ui.next_step(
    "pages/2_Data_and_sources.py",
    "Can we trust these numbers? Sources & numbers",
    back=("pages/4_Optimiser.py", "Step 3 · The best way to buy"),
)
