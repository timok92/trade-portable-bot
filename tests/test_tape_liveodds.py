# -*- coding: utf-8 -*-
"""Лента ISS вместо закрытого стакана + живые кэфы Pinnacle без ключа."""
from __future__ import annotations
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from app.bet import liveodds
from app.data import tape

TRADES = {"trades": {"columns": ["TRADENO", "TRADETIME", "SECID", "PRICE", "QUANTITY",
                                 "PERIOD", "VALUE", "BOARDID", "SYSTIME", "BUYSELL"],
                     "data": [[1, "10:00:01", "SBER", 288.5, 10, "T", 1, "TQBR", "", "B"],
                              [2, "10:00:02", "SBER", 288.6, 30, "T", 1, "TQBR", "", "S"],
                              [3, "10:00:03", "SBER", 288.4, 20, "T", 1, "TQBR", "", "B"]]}}

CANDLES = {"candles": {"columns": ["open", "close", "high", "low", "value", "volume",
                                   "begin", "end"],
                       "data": [[288.55, 288.69, 288.69, 288.55, 100, 10,
                                 "2026-11-27 10:00:00", "2026-11-27 10:00:59"],
                                [288.7, 288.8, 288.9, 288.6, 100, 12,
                                 "2026-11-27 10:01:00", "2026-11-27 10:01:59"]]}}


def test_trades_parse_and_stats(monkeypatch):
    monkeypatch.setattr(tape, "_get", lambda *a, **k: TRADES)
    rows = tape.trades("SBER", limit=10)
    assert len(rows) == 3 and rows[0]["price"] == 288.5
    st = tape.stats(rows)
    assert st["n"] == 3 and st["last"] == 288.4
    assert st["buy"] == 30 and st["sell"] == 30 and st["imbalance"] == 0.0
    assert st["profile"] and len(st["profile"]) <= 6


def test_candles_parse_to_utc_epoch(monkeypatch):
    monkeypatch.setattr(tape, "_get", lambda *a, **k: CANDLES)
    rows = tape.candles("SBER", "1", limit=10)
    assert len(rows) == 2
    assert rows[0]["open"] == 288.55 and rows[0]["close"] == 288.69
    assert isinstance(rows[0]["time"], int) and rows[0]["time"] > 1_700_000_000


def test_candles_empty_returns_empty(monkeypatch):
    monkeypatch.setattr(tape, "_get", lambda *a, **k: {"candles": {"columns": [], "data": []}})
    assert tape.candles("SBER", "1") == []


def test_american_to_decimal():
    assert liveodds.american_to_decimal(627) == 7.27
    assert liveodds.american_to_decimal(-973) == 1.103
    assert liveodds.american_to_decimal(100) == 2.0


def test_live_moneyline_filters_and_maps(monkeypatch):
    matchups = [{"id": 1, "type": "matchup", "startTime": "2026-12-05T20:00:00Z",
                 "league": {"name": "Test League"},
                 "participants": [{"name": "A", "alignment": "home"},
                                  {"name": "B", "alignment": "away"}]}]
    markets = [{"matchupId": 1, "period": 0, "key": "s;0;m",
                "prices": [{"price": 150}, {"price": -180}]},
               {"matchupId": 1, "period": 1, "key": "s;1;m",
                "prices": [{"price": 150}, {"price": -180}]}]
    monkeypatch.setattr(liveodds, "_get", lambda path, **k: matchups if "matchups" in path else markets)
    liveodds.CACHE.clear()
    rows = liveodds.live_moneyline(5)
    assert len(rows) == 1 and rows[0]["home"] == "A" and rows[0]["away"] == "B"
    assert rows[0]["odds"][0] == 2.5 and rows[0]["league"] == "Test League"
