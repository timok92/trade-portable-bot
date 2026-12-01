# -*- coding: utf-8 -*-
"""Protections: серия стопов, кулдаун, просадка по equity, убыточная пара, связка с risk."""
from __future__ import annotations
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from app.core.protections import Protections
from app.core.risk import evaluate


def order(ticker="SBER", p=0.7, odd=2.0):
    return {"ticker": ticker, "entry": 100.0, "stop": 98.0, "target": 104.0, "p": p, "odd": odd}


def test_stoploss_guard_pauses_after_three_stops():
    g = Protections(stop_limit=3, stop_window=50, pause_bars=20)
    for step in (10, 20, 30):
        g.on_fill("SBER", 0, step)
    ok, why = g.allow("SBER", 31)
    assert not ok and why == "StoplossGuard"
    assert g.allow("SBER", 51)[0]      # пауза 30+20 истекла
    assert g.hits["StoplossGuard"] == 1 and g.fired["StoplossGuard"] == 1


def test_stops_are_per_pair_by_default():
    g = Protections(stop_limit=3, stop_window=50)
    for step in (10, 20, 30):
        g.on_fill("SBER", 0, step)
    assert g.allow("GAZP", 31)[0]      # чужая пара не наказана
    assert g.stops_in_window(31, "GAZP") == 0


def test_cooldown_blocks_only_same_pair():
    g = Protections(cooldown_bars=5)
    g.on_fill("SBER", 1, 100)
    assert g.allow("SBER", 103) == (False, "CooldownPeriod")
    assert g.allow("GAZP", 103)[0]


def test_max_drawdown_uses_equity_and_pauses():
    g = Protections(max_drawdown_pct=10.0, pause_bars=10)
    g.on_fill("SBER", 1, 10, equity=100.0)
    g.on_fill("SBER", 1, 20, equity=89.0)        # -11 % от пика
    assert g.drawdown_pct() > 10
    assert not g.allow("SBER", 25)[0]
    assert g.hits["MaxDrawdown"] >= 1


def test_low_profit_pair_locks_after_enough_trades():
    g = Protections(low_profit_min_trades=3, low_profit_pct=0.0)
    for step in (10, 20, 30):
        g.on_fill("MTSS", 1, step, pnl_pct=-0.5)   # убыточные выходы без серии стопов
    assert "MTSS" in g.locked
    assert g.allow("MTSS", 40) == (False, "LowProfitPairs")
    assert g.allow("SBER", 40)[0]


def test_snapshot_feeds_risk_gate():
    g = Protections(low_profit_min_trades=1, low_profit_pct=0.0)
    g.on_fill("SBER", 0, 10, pnl_pct=-1.0)
    state = {"rr_min": 1.5, **g.snapshot(11, "SBER")}
    verdict = evaluate(order(), state)
    assert verdict["verdict"] == "FAIL"
    assert any("LowProfitPairs" in r for r in verdict["reasons"])
    # та же пара в вотчлисте, но гейт по ней чист — вердикт PASS
    clean = {"rr_min": 1.5, **g.snapshot(11, "GAZP")}
    assert evaluate(order("GAZP"), clean)["verdict"] == "PASS"


def test_report_shape():
    g = Protections()
    g.on_fill("SBER", 1, 5)
    rep = g.report()
    assert rep["trades"] == 1 and set(rep["fired"]) == set(rep["hits"]) == {
        "StoplossGuard", "CooldownPeriod", "LowProfitPairs", "MaxDrawdown"}
