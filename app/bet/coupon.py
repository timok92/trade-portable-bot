# -*- coding: utf-8 -*-
"""Купон: сессионный список выборов, перемножение кэфов, расчёт выплаты.

Купон живёт в памяти процесса и привязан к сессии панели: это «черновик», а не ставка.
Деньги не участвуют; запись в журнал — только через /bet с гейтом EV.
"""
from __future__ import annotations
COUPONS: dict[str, list[dict]] = {}
MAX_LEGS = 12


def legs(sid: str) -> list[dict]:
    return COUPONS.setdefault(sid, [])


def add(sid: str, event: str, outcome: str, odd: float) -> str:
    items = legs(sid)
    if len(items) >= MAX_LEGS:
        return f"в купоне уже {MAX_LEGS} выборов — больше не берём"
    if any(i["event"] == event for i in items):
        return "это событие уже в купоне: один матч — один выбор"
    if not (1.01 <= odd <= 1000):
        return "кэф вне допустимого диапазона"
    items.append({"event": event, "outcome": outcome, "odd": odd})
    return f"добавлено: {event} · {outcome} @ {odd}"


def remove(sid: str, index: int) -> str:
    items = legs(sid)
    if 0 <= index < len(items):
        items.pop(index)
        return "выбор убран"
    return "такого выбора нет"


def clear(sid: str) -> str:
    COUPONS[sid] = []
    return "купон очищен"


def total_odds(sid: str) -> float:
    total = 1.0
    for item in legs(sid):
        total *= float(item["odd"])
    return round(total, 3)


def payout(sid: str, stake: float) -> float:
    return round(total_odds(sid) * stake, 2)
