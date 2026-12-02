# -*- coding: utf-8 -*-
"""Регрессия интерфейса: heatmap, replay, палитра, сворачивание меню, реальный капитал."""
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def test_terminal_has_heat_replay_palette():
    html = (ROOT / "app" / "ui" / "static" / "terminal.html").read_text(encoding="utf-8")
    for marker in ('id="heat"', 'id="replayBtn"', "function renderHeat", "function startReplay",
                   'src="/static/palette.js"', 'id="palette"'):
        assert marker in html, f"пропало из терминала: {marker}"


def test_sidebar_toggle_is_shared_and_persisted():
    from app.ui.assets import SIDEBAR_TOGGLE
    assert 'for="sideChk"' in SIDEBAR_TOGGLE
    assert "tp_side" in SIDEBAR_TOGGLE
    assert "display:none !important" in __import__("app.ui.assets", fromlist=["LEFT_CSS"]).LEFT_CSS


def test_settings_page_has_real_capital_form():
    from app.ui import server
    page = server.page_settings("trade")
    assert 'name="real_balance"' in page and "Капитал" in page
