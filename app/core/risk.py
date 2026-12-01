# -*- coding: utf-8 -*-
"""Риск-ядро: пороги, сайзинг, protections. Единая точка evaluate()."""
from __future__ import annotations

MIN_RR_STRICT = 2.0
MIN_RR_BASE = 1.5
MIN_CONFIDENCE = 0.55
DAILY_MAX_TRADES = 3
MAX_DAILY_LOSSES = 2
MAX_TOTAL_DRAWDOWN_R = 10.0
MAX_STAKE = 0.02
SESSION_CAP = 0.06


def rr(entry: float, stop: float, target: float) -> float:
    risk = abs(entry - stop)
    return round(abs(target - entry) / risk, 3) if risk else 0.0


def rr_ok(entry, stop, target, minimum: float = MIN_RR_BASE) -> dict:
    value = rr(entry, stop, target)
    return {"ok": value >= minimum, "rr": value, "min": minimum}


def confidence_ok(probability: float, minimum: float = MIN_CONFIDENCE) -> bool:
    return probability >= minimum


def kelly_quarter(prob: float, odd: float, cap: float = MAX_STAKE) -> float:
    edge = prob * odd - 1.0
    if edge <= 0 or odd <= 1.0:
        return 0.0
    return round(min(0.25 * edge / (odd - 1.0), cap), 4)


def position_qty(deposit: float, risk_pct: float, entry: float, stop: float) -> int:
    per_unit = abs(entry - stop)
    if per_unit <= 0 or entry <= 0:
        return 0
    return int((deposit * risk_pct) / per_unit)


def daily_stop_hit(day_pnl_pct: float, limit_pct: float) -> bool:
    return day_pnl_pct <= -abs(limit_pct)


def stoploss_guard(stops_in_window: int, limit: int = 3) -> bool:
    return stops_in_window >= limit


def max_drawdown_guard(drawdown_pct: float, limit_pct: float = 10.0) -> bool:
    return drawdown_pct >= abs(limit_pct)


def cooldown(last_exit_ts: float, now_ts: float, minutes: float = 60) -> bool:
    return (now_ts - last_exit_ts) < minutes * 60


def low_profit_pair(pair_pnl_pct: float, trades: int, min_profit: float = 0.0,
                    min_trades: int = 2) -> bool:
    return trades >= min_trades and pair_pnl_pct < min_profit


def evaluate(order: dict, state: dict) -> dict:
    """Единый гейт. Обойти нельзя: все проверки здесь, возврат PASS/FAIL."""
    reasons: list[str] = []
    entry, stop, target = order["entry"], order["stop"], order["target"]
    if not rr_ok(entry, stop, target, state.get("rr_min", MIN_RR_BASE))["ok"]:
        reasons.append("R:R ниже порога")
    if not confidence_ok(order.get("p", 0.0), state.get("min_confidence", MIN_CONFIDENCE)):
        reasons.append("уверенность ниже порога")
    if state.get("trades_today", 0) >= state.get("max_trades_per_day", DAILY_MAX_TRADES):
        reasons.append("лимит сделок в день")
    if state.get("losses_today", 0) >= MAX_DAILY_LOSSES:
        reasons.append("два убытка — стоп дня")
    if state.get("drawdown_pct", 0.0) >= MAX_TOTAL_DRAWDOWN_R:
        reasons.append("просадка 10R")
    if state.get("stops_in_window", 0) >= 3:
        reasons.append("StoplossGuard: серия стопов")
    if state.get("cooldown", False):
        reasons.append("CooldownPeriod: пара остывает")
    if state.get("pair_locked"):
        reasons.append(f"LowProfitPairs: пара заперта ({order.get('ticker', '?')})")
    if state.get("protections_paused"):
        reasons.append("Protections: пауза новых входов")
    stake = kelly_quarter(order.get("p", 0.0), order.get("odd", 0.0))
    if state.get("session_used", 0.0) + stake > SESSION_CAP:
        reasons.append("сессия больше 6 % банка")
        stake = 0.0
    if order.get("duplicate"):
        reasons.append("дубликат ордера")
    return {"verdict": "PASS" if not reasons else "FAIL", "reasons": reasons,
            "stake_pct": stake, "rr": rr(entry, stop, target)}
