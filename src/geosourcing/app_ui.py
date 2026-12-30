"""Shared look and building blocks for the dashboard pages.

Every page follows the same shape, so a reader always knows where to look:
  1. hero: a step label, the page's question, and the answer in one sentence
  2. on pages with settings, a "Try it yourself" panel on the right of the hero
  3. three big numbers with a plain note under each
  4. one main chart, with a "how to read this" line and a takeaway box
  5. details folded into one "See the data" section (nothing is hidden, only tucked away)
  6. a link to the next step
"""

from __future__ import annotations

import html
from dataclasses import dataclass

import plotly.graph_objects as go
import streamlit as st
from streamlit.errors import StreamlitPageNotFoundError

# --- Colours -------------------------------------------------------------------------
# Deep navy for text, electric teal for the answer (the best mix), coral for risk.
INK = "#0B1F3A"  # headings and text
MUTED = "#5A6B82"  # notes
PAPER = "#F4F7FB"  # page background
CARD = "#FFFFFF"
LINE = "#DCE3EE"  # borders and grid lines
ACCENT = "#00A6A6"  # the one strong colour: the answer and the best mix
TODAY = "#3D5A80"  # today's mix
GOOD = "#0E9F6E"
WARN = "#FFB020"
BAD = "#FF5A5F"
SOFT = "#A9B6C8"  # everything in the background
NAVY_2 = "#13315C"

REGION_COLOURS = {
    "CN": "#FF5A5F", "MY": "#FFB020", "PH": "#8B5CF6", "JP": "#F472B6",
    "EU": "#00A6A6", "US": "#3D5A80", "TW": "#F59E0B", "Other": "#A9B6C8",
}  # fmt: skip
MIX_COLOURS = {
    "Germany 2025 (actual)": TODAY, "All China": BAD, "China + EU": SOFT,
    "Friend-shored mix": "#8B5CF6", "Best mix": ACCENT,
}  # fmt: skip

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
.block-container {{ padding-top: 4.6rem; max-width: 1280px; }}
/* hero banner */
.gs-hero {{ background: linear-gradient(120deg, {INK} 0%, {NAVY_2} 70%, #0E4D64 100%); border-radius: 20px;
  padding: 1.6rem 1.8rem 1.5rem; color: #fff; box-shadow: 0 10px 30px rgba(11,31,58,.18); height: 100%; }}
.gs-kicker {{ font-size: .76rem; letter-spacing: .14em; text-transform: uppercase; color: #5EEAD4;
  font-weight: 700; margin-bottom: .45rem; }}
.gs-title {{ font-size: 2.2rem; line-height: 1.12; color: #fff; font-weight: 700; margin: 0 0 .7rem 0; }}
.gs-answer {{ font-size: 1.12rem; line-height: 1.55; color: #DCE6F5; max-width: 60rem; }}
.gs-answer b {{ color: #5EEAD4; }}
/* number cards */
.gs-cards {{ display: grid; gap: 1rem; margin: 1.2rem 0 1.2rem 0; }}
.gs-card {{ background: {CARD}; border: 1px solid {LINE}; border-radius: 16px; padding: 1rem 1.15rem .95rem;
  box-shadow: 0 2px 10px rgba(11,31,58,.05); position: relative; overflow: hidden; }}
.gs-card:before {{ content: ""; position: absolute; left: 0; top: 0; bottom: 0; width: 6px; background: {LINE}; }}
.gs-card .gs-label {{ font-size: .8rem; color: {MUTED}; font-weight: 700; text-transform: uppercase;
  letter-spacing: .06em; }}
.gs-card .gs-value {{ font-size: 2.1rem; font-weight: 700; color: {INK}; line-height: 1.15; margin: .3rem 0 .2rem; }}
.gs-card .gs-note {{ font-size: .92rem; color: {MUTED}; line-height: 1.4; }}
.gs-card.accent:before {{ background: {ACCENT}; }} .gs-card.accent .gs-value {{ color: #008C8C; }}
.gs-card.good:before {{ background: {GOOD}; }} .gs-card.good .gs-value {{ color: {GOOD}; }}
.gs-card.warn:before {{ background: {WARN}; }} .gs-card.warn .gs-value {{ color: #B7791F; }}
.gs-card.bad:before {{ background: {BAD}; }} .gs-card.bad .gs-value {{ color: #E03E44; }}
.gs-card.today:before {{ background: {TODAY}; }} .gs-card.today .gs-value {{ color: {TODAY}; }}
/* takeaway and plain-words boxes */
.gs-take {{ background: #E6F7F7; border-left: 6px solid {ACCENT}; border-radius: 14px;
  padding: 1rem 1.2rem; margin: .6rem 0 1.2rem 0; color: {INK}; font-size: 1.02rem; line-height: 1.55; }}
.gs-take .gs-take-head {{ font-weight: 700; color: #007C7C; margin-bottom: .25rem; }}
.gs-read {{ font-size: .92rem; color: {MUTED}; background: #EAF0F7; border-radius: 10px; padding: .6rem .85rem;
  margin: -.2rem 0 1rem 0; }}
.gs-read b {{ color: {INK}; }}
.gs-section {{ font-family: 'Space Grotesk', 'Inter', sans-serif; font-size: 1.5rem; font-weight: 700;
  color: {INK}; margin: 1.8rem 0 .15rem 0; }}
.gs-sub {{ color: {MUTED}; font-size: 1rem; margin-bottom: .7rem; }}
/* step cards on the start page */
.gs-step {{ background: {CARD}; border: 1px solid {LINE}; border-radius: 16px; padding: 1.1rem 1.2rem; height: 100%;
  box-shadow: 0 2px 10px rgba(11,31,58,.05); }}
.gs-step .gs-step-no {{ display: inline-flex; align-items: center; justify-content: center; width: 2.4rem; height: 2.4rem;
  border-radius: 12px; background: #E6F7F7; font-family: 'Space Grotesk', sans-serif; font-size: 1.3rem;
  font-weight: 700; color: #007C7C; }}
.gs-step .gs-step-title {{ font-weight: 700; font-size: 1.1rem; color: {INK}; margin: .55rem 0 .35rem 0; }}
.gs-step .gs-step-text {{ color: {MUTED}; font-size: .95rem; line-height: 1.45; }}
.gs-pill {{ display: inline-block; padding: .2rem .7rem; border-radius: 999px; font-size: .8rem;
  font-weight: 600; margin: 0 .35rem .35rem 0; }}
.gs-pill.good {{ background: #DDF5EC; color: {GOOD}; }}
.gs-pill.warn {{ background: #FFF1D6; color: #9A6510; }}
.gs-pill.bad {{ background: #FFE3E4; color: #C9353B; }}
.gs-pill.tech {{ background: #E6F7F7; color: #007C7C; border: 1px solid #B5E6E6; }}
/* the control panel on the right */
.st-key-gs-panel {{ background: {CARD}; border: 1px solid {LINE}; border-top: 5px solid {ACCENT};
  border-radius: 16px; padding: 1rem 1.1rem 1.1rem; box-shadow: 0 6px 20px rgba(11,31,58,.08); }}
.gs-panel-head {{ font-family: 'Space Grotesk', sans-serif; font-weight: 700; font-size: 1.1rem; color: {INK}; }}
.gs-panel-sub {{ color: {MUTED}; font-size: .86rem; margin: .1rem 0 .4rem 0; }}
.gs-footer {{ margin-top: 2rem; padding-top: 1rem; border-top: 1px solid {LINE}; }}
div[data-testid="stTabs"] button p {{ font-weight: 600; }}
div[data-testid="stExpander"] details {{ border-radius: 14px; border-color: {LINE}; background: {CARD}; }}
div[data-testid="stExpander"] summary p {{ font-weight: 700; color: {INK}; }}
</style>
"""


def style() -> None:
    """Load the fonts and styles. Call once at the top of every page."""
    st.html(CSS)


def hero(step: str, question: str, answer: str) -> None:
    """Step label, the page's question as the title, and the answer in one sentence.
    `answer` may contain <b>…</b> for the key phrase."""
    st.html(
        f'<div class="gs-hero"><div class="gs-kicker">{html.escape(step)}</div>'
        f'<div class="gs-title">{html.escape(question)}</div>'
        f'<div class="gs-answer">{answer}</div></div>'
    )


def top(panel: bool = True):
    """The page head: the hero on the left and, if `panel`, the control panel on the right.
    Returns (hero column, panel container or None)."""
    if not panel:
        return st.container(), None
    left, right = st.columns([2.35, 1], gap="medium")
    with right:
        box = st.container(key="gs-panel")
        box.html(
            '<div class="gs-panel-head">🎛️ Try it yourself</div>'
            '<div class="gs-panel-sub">Change a setting and the whole page updates.</div>'
        )
    return left, box


def details(label: str = "🔎 See the data, the method and the sources"):
    """Everything a specialist wants, folded away so the page stays simple."""
    st.html('<div style="height:.6rem"></div>')
    return st.expander(label, expanded=False)


def built_with(items: list[str]) -> None:
    st.html("".join(pill(i, "tech") for i in items))


@dataclass
class Stat:
    label: str
    value: str
    note: str = ""
    tone: str = "plain"  # accent | good | warn | bad | today | plain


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
    """Clean chart style: white plot, light grid, legend below, readable fonts."""
    layout.setdefault("margin", dict(l=10, r=10, t=36, b=10))
    layout.setdefault("legend", dict(orientation="h", y=-0.18, x=0))
    fig.update_layout(
        height=height,
        plot_bgcolor="white",
        paper_bgcolor="rgba(0,0,0,0)",
        font=dict(family="Inter, system-ui, sans-serif", size=13, color=INK),
        title_font=dict(family="Space Grotesk, Inter, sans-serif", size=16),
        hoverlabel=dict(font_family="Inter, sans-serif"),
        colorway=[ACCENT, TODAY, BAD, WARN, "#8B5CF6", "#F472B6", SOFT],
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
