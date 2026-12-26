"""The "Clear and leave" button is on her page and says what it does not do (2026-12-26).

The behaviour itself (wipe, Back, idle, late answers) was checked in a real browser, not here.
"""
from pathlib import Path

STATIC = Path(__file__).resolve().parent.parent / "inference" / "static"


def test_her_page_loads_the_button_after_its_settings():
    html = (STATIC / "index.html").read_text(encoding="utf-8")
    assert html.index("window.CODETTE_LEAVE") < html.index('src="leave.js"')
    assert 'class="header-right"' in html and "mount: '.header-right'" in html
    assert "stay saved" in html and "browser history" in html


def test_leaving_wipes_the_page_and_takes_its_place_in_history():
    js = (STATIC / "leave.js").read_text(encoding="utf-8")
    assert "location.replace(NEUTRAL)" in js and "'no-referrer'" in js
    assert "'pagehide'" in js and "e.persisted" in js
