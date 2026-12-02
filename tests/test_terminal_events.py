# -*- coding: utf-8 -*-
"""Терминал (эмитенты/график/портфель/тикет) и экран событий (блоки/купон/избранное)."""
from __future__ import annotations
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from app.bet import coupon, favorites
from app.ui import events as ev
from app.ui import terminal


def test_watchlist_shows_change(monkeypatch):
    bars = [{"open": 100.0, "close": 101.0, "high": 101.0, "low": 99.0},
            {"open": 101.0, "close": 105.0, "high": 105.0, "low": 100.0}]
    monkeypatch.setattr(terminal.tape, "candles", lambda *a, **k: bars)
    rows = terminal.watchlist(["SBER"])
    assert rows[0]["тикер"] == "SBER" and rows[0]["изм %"].startswith("+")


def test_watchlist_is_honest_when_market_closed(monkeypatch):
    monkeypatch.setattr(terminal.tape, "candles", lambda *a, **k: [])
    assert terminal.watchlist(["SBER"])[0]["цена"] == "нет данных"


def test_order_gate_rejects_bad_rr():
    verdict = terminal.check_order(
        {"ticker": "SBER", "entry": 100, "stop": 99, "target": 100.5, "p": 0.9, "odd": 0},
        {"rr_min": 1.5, "trades_today": 0, "drawdown_pct": 0, "losses_today": 0,
         "session_used": 0, "stops_in_window": 0, "cooldown": False})
    assert verdict["verdict"] == "FAIL" and verdict["rr"] < 1.5


def test_coupon_math_and_duplicates():
    coupon.clear("t")
    assert "добавлено" in coupon.add("t", "A — B", "1", 2.0)
    assert "добавлено" in coupon.add("t", "C — D", "X", 3.0)
    assert coupon.total_odds("t") == 6.0 and coupon.payout("t", 100) == 600.0
    assert "уже в купоне" in coupon.add("t", "A — B", "2", 1.5)
    assert coupon.remove("t", 0) == "выбор убран" and len(coupon.legs("t")) == 1
    assert coupon.clear("t") == "купон очищен"


def test_events_render_blocks_coupon_and_margin():
    rows = [{"start": "2026-12-05T20:00", "home": "A", "away": "B",
             "league": "Test League", "odds": [2.0, 3.5, 4.0]}]
    coupon.clear("s1")
    coupon.add("s1", "A — B", "1", 2.0)
    html = ev.render({"events": rows, "league": "", "sid": "s1",
                      "coupon": coupon.legs("s1"), "total_odds": coupon.total_odds("s1"),
                      "stake": 1000, "payout": coupon.payout("s1", 1000)})
    assert "Test League" in html and "Купон" in html and "маржа" in html
    assert "выплата" in html and "18+" in html


def test_favorites_toggle(tmp_path, monkeypatch):
    monkeypatch.setattr(favorites, "PATH", tmp_path / "fav.json")
    assert favorites.load() == []
    favorites.toggle("A — B")
    assert favorites.load() == ["A — B"]
    favorites.toggle("A — B")
    assert favorites.load() == []
