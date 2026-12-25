"""Entry point: the guided menu of the dashboard.

Run with `uv run streamlit run app/Home.py`. The menu tells the story in order:
start here, then three steps, then the background pages.
"""

import streamlit as st

st.set_page_config(
    page_title="Chip sourcing for a German Tier-1",
    page_icon="🔌",
    layout="wide",
    initial_sidebar_state="expanded",
)

pages = {
    "": [
        st.Page("pages/0_Start.py", title="Start here", icon=":material/home:", default=True),
    ],
    "The story": [
        st.Page(
            "pages/1_Exposure.py", title="1 · Where our chips come from", icon=":material/public:"
        ),
        st.Page(
            "pages/3_Country_risk.py",
            title="2 · How often supply breaks",
            icon=":material/warning:",
        ),
        st.Page("pages/4_Optimiser.py", title="3 · The best way to buy", icon=":material/tune:"),
        st.Page("pages/5_What_if.py", title="4 · What if?", icon=":material/bolt:"),
    ],
    "Behind the numbers": [
        st.Page("pages/9_Method.py", title="How the model works", icon=":material/casino:"),
        st.Page(
            "pages/2_Data_and_sources.py", title="Sources & numbers", icon=":material/fact_check:"
        ),
    ],
}
st.navigation(pages).run()
