"""Every dashboard page opens without an error.

On GitHub (and on Streamlit Cloud) the licensed Statista and EM-DAT tables do not
exist, so this also checks that the online version works without them. Locally,
with the tables present, it checks the full version.
"""

from pathlib import Path

import pytest
from streamlit.testing.v1 import AppTest

PAGES = sorted(p.name for p in (Path(__file__).parents[1] / "app" / "pages").glob("*.py"))


@pytest.mark.parametrize("page", PAGES)
def test_page_opens(page):
    at = AppTest.from_file(f"../app/pages/{page}", default_timeout=600).run()
    assert not at.exception, [e.message for e in at.exception]


def test_menu_lists_every_page():
    home = (Path(__file__).parents[1] / "app" / "Home.py").read_text()
    for page in PAGES:
        assert f"pages/{page}" in home, f"{page} is not in the menu"
