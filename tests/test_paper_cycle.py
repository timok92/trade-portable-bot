# -*- coding: utf-8 -*-
"""Paper-цикл: открытие через гейт, закрытие по цели, журнал, состояние, kill-switch."""
from __future__ import annotations
import sys
from datetime import date, timedelta
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from app.core import journal_store, killswitch
from app.core.paper_cycle import run_cycle
from app.core.protections import Protections

PROFILE = {"rr_min": 1.5, "max_risk_per_trade_pct": 1.0, "stop_atr": 1.5,
           "horizon_bars": 10, "p_default": 0.6, "stop_limit": 3, "only_per_pair": True,
           "stop_window": 50, "pause_bars": 20, "cooldown_bars": 1,
           "max_drawdown_pct": 10.0, "low_profit_min_trades": 20, "low_profit_pct": 0.0}


def bars_until(last_close: float, last_high: float | None = None, n: int = 80) -> list[dict]:
    start = date(2026, 1, 1)
    out = []
    for i in range(n):
        close = 100.0
        out.append({"ticker": "SBER", "date": start + timedelta(days=i), "open": 100.0,
                    "high": 101.0, "low": 99.0, "close": close, "volume": 1000})
    out[-1].update({"close": last_close, "high": last_high or last_close + 1, "low": last_close - 1})
    return out


def test_cycle_opens_then_closes_by_target():
    bars = bars_until(105.0)
    state = run_cycle({"SBER": bars}, None, PROFILE, 100000.0, "2026-03-21T10:00:00+00:00")
    assert state["cycle"]["opened"] == 1 and len(state["positions"]) == 1
    pos = state["positions"][0]
    assert pos["stop"] < pos["entry"] < pos["target"]

    # следующий бар пробивает цель — позиция закрывается с прибылью
    bars2 = bars + [{"ticker": "SBER", "date": date(2026, 3, 22), "open": 105.0,
                     "high": pos["target"] + 5, "low": 105.0, "close": pos["target"] + 4,
                     "volume": 1000}]
    state2 = run_cycle({"SBER": bars2}, state, PROFILE, 100000.0, "2026-03-22T10:00:00+00:00")
    assert state2["cycle"]["closed"] == 1 and state2["positions"] == []
    assert state2["equity"] > 100000.0
    assert len(state2["journal"]) == 1 and state2["journal"][0]["outcome"] == 1
    assert state2["journal"][0]["note"] == "цель"


def test_cooldown_blocks_same_pair_next_bar():
    bars = bars_until(105.0)
    state = run_cycle({"SBER": bars}, None, PROFILE, 100000.0, "2026-03-21T10:00:00+00:00")
    pos = state["positions"][0]
    bars2 = bars + [{"ticker": "SBER", "date": date(2026, 3, 22), "open": 105.0,
                     "high": pos["target"] + 5, "low": 105.0, "close": pos["target"] + 4,
                     "volume": 1000}]
    state2 = run_cycle({"SBER": bars2}, state, PROFILE, 100000.0, "2026-03-22T10:00:00+00:00")
    bars3 = bars2 + [{"ticker": "SBER", "date": date(2026, 3, 23), "open": 106.0,
                      "high": 120.0, "low": 105.0, "close": 119.0, "volume": 5000}]
    state3 = run_cycle({"SBER": bars3}, state2, PROFILE, 100000.0, "2026-03-23T10:00:00+00:00")
    assert state3["cycle"]["opened"] == 0
    assert any("CooldownPeriod" in s for s in state3["cycle"]["skipped"])


def test_killswitch_stops_new_entries():
    killswitch.stop()
    try:
        state = run_cycle({"SBER": bars_until(105.0)}, None, PROFILE, 100000.0,
                          "2026-03-21T10:00:00+00:00")
    finally:
        killswitch.clear()
    assert state["cycle"]["opened"] == 0 and state["trading_state"] == "HALTED"
    assert any("kill-switch" in s for s in state["cycle"]["skipped"])


def test_duel_collects_pairs_on_close():
    bars = bars_until(105.0)
    state = run_cycle({"SBER": bars}, None, PROFILE, 100000.0, "2026-03-21T10:00:00+00:00")
    pos = state["positions"][0]
    bars2 = bars + [{"ticker": "SBER", "date": date(2026, 3, 22), "open": 105.0,
                     "high": pos["target"] + 5, "low": 105.0, "close": pos["target"] + 4,
                     "volume": 1000}]
    state2 = run_cycle({"SBER": bars2}, state, PROFILE, 100000.0, "2026-03-22T10:00:00+00:00")
    assert len(state2["duel"]["rows"]) == 1
    assert state2["duel_verdict"]["code"] == "insufficient"   # один сдел — не вердикт


def test_state_survives_roundtrip(tmp_path):
    guard = Protections(stop_limit=3)
    guard.on_fill("SBER", 0, 10, pnl_pct=-1.0, equity=99.0)
    restored = Protections.from_dict(guard.to_dict())
    assert restored.stops == guard.stops and restored.equity == guard.equity
    assert restored.report()["drawdown_pct"] == guard.report()["drawdown_pct"]

    path = tmp_path / "state.json"
    journal_store.save({"a": 1, "кириллица": "да"}, path)
    assert journal_store.load(path) == {"a": 1, "кириллица": "да"}
    assert not path.with_suffix(".json.tmp").exists()


def test_cycle_is_idempotent_on_same_bars():
    bars = bars_until(105.0)
    first = run_cycle({"SBER": bars}, None, PROFILE, 100000.0, "2026-03-21T10:00:00+00:00")
    second = run_cycle({"SBER": bars}, first, PROFILE, 100000.0, "2026-03-21T11:00:00+00:00")
    assert len(second["positions"]) == 1                      # дубль не открыт
    assert second["cycle"]["opened"] == 0
