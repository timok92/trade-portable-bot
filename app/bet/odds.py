# -*- coding: utf-8 -*-
"""Ставки — только информация: девиг, EV, Kelly, CLV, гейты. Денег нет."""
from __future__ import annotations

MIN_EV = 0.03
MAX_MARGIN = 0.08
MAX_STAKE = 0.02
MIN_ECE = 0.05


def devig(odds: list[float]) -> list[float]:
    if any(o <= 1.0 for o in odds):
        raise ValueError("коэффициенты должны быть > 1")
    inv = [1 / o for o in odds]
    total = sum(inv)
    return [round(x / total, 4) for x in inv]


def margin(odds: list[float]) -> float:
    return round(sum(1 / o for o in odds) - 1, 4)


def ev(prob: float, odd: float) -> float:
    return round(prob * (odd - 1) - (1 - prob), 4)


def kelly_quarter(prob: float, odd: float, cap: float = MAX_STAKE) -> float:
    edge = prob * odd - 1
    return round(min(0.25 * edge / (odd - 1), cap), 4) if edge > 0 and odd > 1 else 0.0


def clv(entry_odds: float, close_fair: float) -> float:
    return round((entry_odds / close_fair - 1) * 100, 2) if close_fair else 0.0


def decide(prob: float, odd: float, market_odds: list[float], ece: float = 0.0,
           clv_pred: float = 0.0) -> dict:
    reasons = []
    m = margin(market_odds)
    if m > MAX_MARGIN:
        reasons.append(f"маржа {m:.1%} > 8%")
    e = ev(prob, odd)
    if e < MIN_EV:
        reasons.append(f"EV {e:+.1%} < +3%")
    if ece > MIN_ECE:
        reasons.append("ECE сегмента > 0,05")
    if clv_pred < 0:
        reasons.append("CLV_pred < 0")
    return {"verdict": "PASS" if not reasons else "FAIL", "reasons": reasons,
            "ev": e, "margin": m, "stake_pct": kelly_quarter(prob, odd)}
