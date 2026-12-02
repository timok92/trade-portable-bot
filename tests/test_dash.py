# -*- coding: utf-8 -*-
"""Главный экран по v5.0: статус, KPI, два графика, честные пустые состояния."""
from __future__ import annotations
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from app.ui import dash


def ctx(**over):
    base = {"stop": False, "positions": 0, "trades_today": 0, "drawdown_pct": 0.0,
            "equity": 100000, "journal": [], "equity_curve": [], "drift": {},
            "hits": {}, "data_ts": "2026-11-27T00:00:00+00:00", "data_rows": 4544,
            "checked": "2026-12-02T00:30+00:00", "brain": "готов", "bot": "жив (1)",
            "limits": {"max_trades_per_day": 3, "max_total_drawdown_r": 10.0},
            "deposit": 100000}
    base.update(over)
    return base


def test_msk_is_three_hours_ahead():
    assert dash.msk("2026-12-02T00:00:00+00:00") == "02.12 03:00 MSK"
    assert dash.msk("") == "нет"


def test_status_strip_shows_stop_and_states():
    html = dash.render(ctx(stop=True))
    assert "ТОРГИ ОСТАНОВЛЕНЫ" in html and "торги разрешены" not in html
    html = dash.render(ctx())
    assert "дрейф: чисто" in html and "мозг: готов" in html and "сводка:" in html


def test_kpi_context_is_present():
    html = dash.render(ctx(equity=101500))
    assert "+1500" in html                       # дельта к депозиту, не просто число
    assert "из 3" in html and "лимит 10.0R" in html


def test_missing_data_is_not_zero():
    html = dash.render(ctx(equity=None, positions=None, trades_today=None, drawdown_pct=None))
    assert html.count("нет данных") >= 4
    assert "цикл ещё не писал состояние" in html


def test_spark_needs_two_points():
    assert "Мало точек" in dash.spark([])
    assert "Мало точек" in dash.spark([{"equity": 100000}])
    assert "<polyline" in dash.spark([{"equity": 1}, {"equity": 2}])


def test_bars_empty_state_is_honest():
    assert "ещё не срабатывали" in dash.bars({})
    html = dash.bars({"StoplossGuard": 3, "CooldownPeriod": 1})
    assert "StoplossGuard" in html and "width:210px" in html


def test_journal_table_renders_rows():
    html = dash.render(ctx(journal=[{"ts": "2026-12-02T00:00:00+00:00", "ticker": "SBER",
                                     "p": 0.6, "outcome": 1, "note": "цель"}]))
    assert "SBER" in html and "02.12 03:00 MSK" in html
