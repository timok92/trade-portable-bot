# -*- coding: utf-8 -*-
"""Стакан (Kraken) и бесплатная линия: нормализация, маржа, дедуп, честный отказ MOEX."""
from __future__ import annotations
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from app.bet import lines
from app.data import depth

CSV = """Div,Date,HomeTeam,AwayTeam,B365H,B365D,B365A,PSH,PSD,PSA,AvgH,AvgD,AvgA
E0,01/12/2024,Arsenal,Chelsea,1.80,3.60,4.50,1.85,3.70,4.60,1.82,3.65,4.55
E0,08/12/2024,Spurs,Everton,2.10,3.40,3.60,,,,,,
"""


def test_moex_stock_dom_is_refused_honestly():
    try:
        depth.fetch("SBER")
        raise AssertionError("должно быть DepthError")
    except depth.DepthError as exc:
        assert "ALGOPACK" in str(exc)


def test_normalize_and_imbalance():
    book = depth.normalize("XBTUSD", [(100.0, 2.0), (99.0, 1.0)], [(101.0, 0.5), (102.0, 0.5)], "test")
    assert book["best_bid"] == 100.0 and book["best_ask"] == 101.0
    assert book["spread"] == 1.0 and book["spread_bp"] == round(1 / 100.5 * 10000, 2)
    assert depth.imbalance(book) == round((3.0 - 1.0) / 4.0, 4)


def test_parse_csv_reads_books_and_dates():
    rows = lines.parse_csv(CSV, "E0", "2425")
    assert {r["book"] for r in rows} == {"bet365", "pinnacle", "avg"}
    bet365 = [r for r in rows if r["book"] == "bet365"]
    assert len(bet365) == 2 and bet365[0]["date"] == "2024-12-01" and bet365[0]["h"] == 1.8


def test_missing_odds_are_skipped():
    rows = lines.parse_csv(CSV, "E0", "2425")
    second = [r for r in rows if r["home"] == "Spurs"]
    assert {r["book"] for r in second} == {"bet365", "avg"}     # Pinnacle пуст → его нет


def test_store_dedups(tmp_path):
    db = tmp_path / "bets.db"
    rows = lines.parse_csv(CSV, "E0", "2425")
    first, second = lines.store(rows, db), lines.store(rows, db)
    assert first["added"] == len(rows) and second["added"] == 0
    assert lines.summary(db)["total"] == len(rows)


def test_margin_math():
    assert lines.margin(2.0, 4.0, 4.0) == round(1 / 2 + 1 / 4 + 1 / 4 - 1, 4)
    assert lines.margin(3.0, 3.0, 3.0) == 0.0        # ровно три исхода с нулевой маржой


def test_ohlc_parses_kraken_rows(monkeypatch):
    payload = {"error": [], "result": {"XXBTZUSD": [
        [1793577600, "1", "2", "0.5", "1.5", "1.6", "10", 5],
        [1793581200, "1.5", "2.5", "1", "2.0", "2.1", "11", 6]], "last": 1793581200}}
    monkeypatch.setattr(depth, "_get", lambda *a, **k: payload)
    rows = depth.ohlc("XBTUSD", 60, 5)
    assert len(rows) == 2 and rows[-1][1] == 2.0 and rows[-1][0].endswith("+00:00")
