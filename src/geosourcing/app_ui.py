"""Shared look and building blocks for the dashboard pages.

Every page follows the same shape, so a reader always knows where to look:
  1. hero: a step label, the page's question, and the answer in one sentence
  2. stat cards: three or four big numbers with a plain note under each
  3. one main chart, with a "how to read this" line
  4. a takeaway box: what this means for the buyer
  5. details in tabs: tables, method, sources (nothing is hidden, only tucked away)
  6. a link to the next step
"""

from __future__ import annotations

import html
from dataclasses import dataclass

import plotly.graph_objects as go
import streamlit as st
from streamlit.errors import StreamlitPageNotFoundError

# --- Colours -------------------------------------------------------------------------
INK = "#14212E"
MUTED = "#5B6670"
PAPER = "#F7F5F0"
CARD = "#FFFFFF"
LINE = "#E5E1D8"
ACCENT = "#B04A08"  # the one strong colour: the answer, the chosen mix, China in the story
GOOD = "#3A7D5C"
WARN = "#C08A1E"
BAD = "#B5452F"
SOFT = "#B8BEC6"

REGION_NAMES = {
    "CN": "China", "MY": "Malaysia", "PH": "Philippines", "JP": "Japan",
    "EU": "European Union", "US": "United States", "TW": "Taiwan", "Other": "Other countries",
}  # fmt: skip
REGION_FLAGS = {
    "CN": "🇨🇳", "MY": "🇲🇾", "PH": "🇵🇭", "JP": "🇯🇵", "EU": "🇪🇺", "US": "🇺🇸", "TW": "🇹🇼", "Other": "🌐",
}  # fmt: skip

# Plain words for the technical terms, shown as tooltips and in the glossary.
GLOSSARY = {
    "Bad-year cost": "The average cost of the worst years (by default the worst 5 in 100). "
    "Technical name: CVaR, conditional value at risk.",
    "Average year": "What a typical year costs on average over all simulated years. "
    "Technical name: expected cost.",
    "Cutoff": "A period in which no chips arrive from a region (a lockdown, a fire, an export ban).",
    "Weeks without chips": "How long a cutoff lasts, counted as weeks of full stop. A slow "
    "restart counts in part. Technical name: equivalent weeks.",
    "Today's tension": "How much more geopolitical risk a country shows in the news now than "
    "in its own last 10 years (GPR index, Caldara and Iacoviello).",
    "Best possible mixes": "Mixes where nothing is both cheaper on average and safer in bad "
    "years. Technical name: efficient frontier.",
    "Concentration": "How much depends on a few countries. Technical name: HHI, from 0 "
    "(spread out) to 10,000 (one country).",
    "Safety stock": "Chips kept in the warehouse to bridge a cutoff.",
    "Line stop": "The car plant stops because a part is missing.",
}

CSS = f"""
<style>
@import url('https://fonts.googleapis.com/css2?family=Inter:wght@400;500;600;700&family=Space+Grotesk:wght@500;600;700&display=swap');
html, body, [class*="css"], .stMarkdown, .stText {{ font-family: 'Inter', system-ui, sans-serif; }}
h1, h2, h3, .gs-title, .gs-value {{ font-family: 'Space Grotesk', 'Inter', system-ui, sans-serif !important; }}
.block-container {{ padding-top: 4.2rem; max-width: 1240px; }}
.gs-kicker {{ font-size: .78rem; letter-spacing: .12em; text-transform: uppercase; color: {ACCENT};
  font-weight: 700; margin-bottom: .35rem; }}
.gs-title {{ font-size: 2.35rem; line-height: 1.12; color: {INK}; font-weight: 700; margin: 0 0 .6rem 0; }}
.gs-answer {{ font-size: 1.18rem; line-height: 1.55; color: {INK}; max-width: 62rem; margin-bottom: 1.2rem; }}
.gs-answer b {{ color: {ACCENT}; }}
.gs-cards {{ display: grid; gap: .9rem; margin: .4rem 0 1.4rem 0; }}
.gs-card {{ background: {CARD}; border: 1px solid {LINE}; border-radius: 14px; padding: 1rem 1.1rem .9rem;
  box-shadow: 0 1px 2px rgba(20,33,46,.04); }}
.gs-card .gs-label {{ font-size: .82rem; color: {MUTED}; font-weight: 600; text-transform: uppercase;
  letter-spacing: .05em; }}
.gs-card .gs-value {{ font-size: 2.05rem; font-weight: 700; color: {INK}; line-height: 1.15; margin: .25rem 0; }}
.gs-card .gs-note {{ font-size: .9rem; color: {MUTED}; line-height: 1.4; }}
.gs-card.accent {{ border-top: 4px solid {ACCENT}; }}
.gs-card.good {{ border-top: 4px solid {GOOD}; }}
.gs-card.warn {{ border-top: 4px solid {WARN}; }}
.gs-card.bad {{ border-top: 4px solid {BAD}; }}
.gs-card.plain {{ border-top: 4px solid {LINE}; }}
.gs-take {{ background: #FFF6EF; border-left: 5px solid {ACCENT}; border-radius: 10px;
  padding: .9rem 1.1rem; margin: .6rem 0 1.2rem 0; color: {INK}; font-size: 1.02rem; line-height: 1.5; }}
.gs-take .gs-take-head {{ font-weight: 700; color: {ACCENT}; margin-bottom: .2rem; }}
.gs-read {{ font-size: .9rem; color: {MUTED}; background: #EFECE5; border-radius: 8px; padding: .55rem .8rem;
  margin: -.2rem 0 1rem 0; }}
.gs-read b {{ color: {INK}; }}
.gs-section {{ font-family: 'Space Grotesk', 'Inter', sans-serif; font-size: 1.45rem; font-weight: 700;
  color: {INK}; margin: 1.6rem 0 .15rem 0; }}
.gs-sub {{ color: {MUTED}; font-size: .98rem; margin-bottom: .7rem; }}
.gs-step {{ background: {CARD}; border: 1px solid {LINE}; border-radius: 14px; padding: 1.1rem 1.2rem; height: 100%; }}
.gs-step .gs-step-no {{ font-family: 'Space Grotesk', sans-serif; font-size: 1.9rem; font-weight: 700; color: {ACCENT}; }}
.gs-step .gs-step-title {{ font-weight: 700; font-size: 1.12rem; color: {INK}; margin: .1rem 0 .35rem 0; }}
.gs-step .gs-step-text {{ color: {MUTED}; font-size: .95rem; line-height: 1.45; }}
.gs-pill {{ display: inline-block; padding: .15rem .6rem; border-radius: 999px; font-size: .78rem;
  font-weight: 600; margin-right: .3rem; }}
.gs-pill.good {{ background: #E3F1EA; color: {GOOD}; }}
.gs-pill.warn {{ background: #F8EED9; color: #8A6212; }}
.gs-pill.bad {{ background: #F6E1DC; color: {BAD}; }}
.gs-footer {{ margin-top: 2rem; padding-top: 1rem; border-top: 1px solid {LINE}; }}
div[data-testid="stTabs"] button p {{ font-weight: 600; }}
</style>
"""


def style() -> None:
    """Load the fonts and styles. Call once at the top of every page."""
    st.html(CSS)


def hero(step: str, question: str, answer: str) -> None:
    """Step label, the page's question as the title, and the answer in one sentence.
    `answer` may contain <b>…</b> for the key phrase."""
    st.html(
        f'<div class="gs-kicker">{html.escape(step)}</div>'
        f'<div class="gs-title">{html.escape(question)}</div>'
        f'<div class="gs-answer">{answer}</div>'
    )


@dataclass
class Stat:
    label: str
    value: str
    note: str = ""
    tone: str = "plain"  # accent | good | warn | bad | plain


def cards(stats: list[Stat], columns: int | None = None) -> None:
    n = columns or len(stats)
    body = "".join(
        f'<div class="gs-card {s.tone}"><div class="gs-label">{html.escape(s.label)}</div>'
        f'<div class="gs-value">{html.escape(s.value)}</div>'
        f'<div class="gs-note">{s.note}</div></div>'
        for s in stats
    )
    st.html(
        f'<div class="gs-cards" style="grid-template-columns: repeat({n}, minmax(0, 1fr));">{body}</div>'
    )


def takeaway(text: str, head: str = "What this means for the buyer") -> None:
    st.html(f'<div class="gs-take"><div class="gs-take-head">{html.escape(head)}</div>{text}</div>')


def how_to_read(text: str) -> None:
    st.html(f'<div class="gs-read"><b>How to read this:</b> {text}</div>')


def section(title: str, sub: str = "") -> None:
    st.html(
        f'<div class="gs-section">{html.escape(title)}</div>'
        + (f'<div class="gs-sub">{sub}</div>' if sub else "")
    )


def step_card(number: str, title: str, text: str) -> None:
    st.html(
        f'<div class="gs-step"><div class="gs-step-no">{html.escape(number)}</div>'
        f'<div class="gs-step-title">{html.escape(title)}</div>'
        f'<div class="gs-step-text">{text}</div></div>'
    )


def pill(text: str, tone: str) -> str:
    return f'<span class="gs-pill {tone}">{html.escape(text)}</span>'


def link(page: str, label: str, where=None) -> None:
    """A link to another page of the menu. When a page runs on its own (tests, or
    `streamlit run` on the page file) the menu does not exist, so show plain text."""
    where = where or st
    try:
        where.page_link(page, label=label)
    except StreamlitPageNotFoundError:
        where.markdown(f"*{label}*")


def next_step(page: str, label: str, back: tuple[str, str] | None = None) -> None:
    st.html('<div class="gs-footer"></div>')
    cols = st.columns(2)
    if back:
        link(back[0], f"← {back[1]}", cols[0])
    link(page, f"{label} →", cols[1])


def glossary() -> None:
    with st.expander("📖 Glossary: the words on this page in plain language"):
        for term, meaning in GLOSSARY.items():
            st.markdown(f"**{term}**: {meaning}")


def chart(fig: go.Figure, height: int = 420, **layout) -> go.Figure:
    """Calm chart style: white plot, light grid, legend below, readable fonts."""
    layout.setdefault("margin", dict(l=10, r=10, t=36, b=10))
    layout.setdefault("legend", dict(orientation="h", y=-0.18, x=0))
    fig.update_layout(
        height=height,
        plot_bgcolor="white",
        paper_bgcolor="rgba(0,0,0,0)",
        font=dict(family="Inter, system-ui, sans-serif", size=13, color=INK),
        title_font=dict(family="Space Grotesk, Inter, sans-serif", size=16),
        hoverlabel=dict(font_family="Inter, sans-serif"),
        **layout,
    )
    fig.update_xaxes(gridcolor=LINE, zeroline=False)
    fig.update_yaxes(gridcolor=LINE, zeroline=False)
    return fig


def eur_m(x: float, digits: int = 2) -> str:
    return f"€{x / 1e6:,.{digits}f}M"


def eur_k(x: float) -> str:
    return f"€{x / 1e3:,.0f}k"


def region(code: str) -> str:
    return f"{REGION_FLAGS.get(code, '')} {REGION_NAMES.get(code, code)}".strip()
