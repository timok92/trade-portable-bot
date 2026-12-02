# -*- coding: utf-8 -*-
"""График: свечи, спарклайны, метки сделок, уровни/алерты, гейт заявки."""
from __future__ import annotations
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from app.core import ui_state
from app.ui import chartview

PREFS = {"symbol": "SBER", "tf": "1", "kind": "candles", "lot": 1,
         "ind": {"sma20": True}, "lines": [], "alerts": []}
ROWS = [{"time": 100, "open": 1.0, "high": 2.0, "low": 0.5, "close": 1.5},
        {"time": 200, "open": 1.5, "high": 2.5, "low": 1.0, "close": 2.0}]


def test_tf_mapping_per_market():
    assert chartview.TF_STOCK["60"] == "60" and chartview.TF_CRYPTO["1D"] == "1D"
    assert chartview.TF_STOCK["5"] == "10"      # ISS не отдаёт 5м, берём 10м


def test_render_has_all_zones():
    html = chartview.render({"symbol": "SBER", "tf": "1", "rows": ROWS, "watch": [],
                            "prefs": PREFS})
    for marker in ("id='chart'", "Watchlist", "BUY market", "Cancel all", "Reverse",
                   "Заявка", "Горячие клавиши", "статусбар" if False else "источник:"):
        assert marker in html, marker
    assert "subscribeClick" in html           # уровни ставятся кликом


def test_spark_and_watch(monkeypatch):
    monkeypatch.setattr(chartview, "bars", lambda *a, **k: ROWS)
    rows = chartview.watch_rows([{"sym": "SBER", "market": "stock"}])
    assert rows[0]["price"] == "2.00" and rows[0]["change"].startswith("+")
    assert "<svg" in rows[0]["spark"]


def test_marker_times_map_to_nearest_bar():
    journal = [{"ts": "1970-01-01T00:03:20+00:00", "ticker": "SBER", "outcome": 1}]
    marks = chartview.marker_times(journal, ROWS)
    assert marks and marks[0]["time"] in (100, 200) and marks[0]["side"] == "buy"


def test_lines_and_alerts_roundtrip(tmp_path, monkeypatch):
    monkeypatch.setattr(ui_state, "PATH", tmp_path / "ui.json")
    ui_state.add_line(101.5, "SBER")
    ui_state.add_alert("SBER", 105, "above")
    data = ui_state.load()
    assert data["lines"][0]["price"] == 101.5 and data["alerts"][0]["dir"] == "above"
    ui_state.remove_line("SBER", 101.5)
    assert ui_state.load()["lines"] == []
    fired = ui_state.check_alerts({"SBER": 106})
    assert fired and fired[0]["fired"] is True


def test_intents_cancel_all(tmp_path, monkeypatch):
    monkeypatch.setattr(ui_state, "INTENTS", tmp_path / "intents.json")
    ui_state.add_intent({"symbol": "SBER", "side": "buy"})
    assert ui_state.clear_intents() == 1
    assert ui_state.clear_intents() == 0
