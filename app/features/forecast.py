# -*- coding: utf-8 -*-
"""Прогноз направления: прозрачная эвристика, а не «магия».

Считаем пять признаков по закрытым барам (без заглядывания вперёд) и складываем
их логистической функцией с фиксированными весами. Это НЕ обученная модель и не
гарантия: в ответе всегда отдаём компоненты, чтобы видно было, из чего сложился балл.
"""
from __future__ import annotations
import math

WEIGHTS = {"trend": 1.6, "position": 1.1, "momentum": 1.3, "rsi": -0.9, "volume": 0.5}


def _sma(values: list[float], n: int) -> float:
    chunk = values[-n:]
    return sum(chunk) / len(chunk) if chunk else 0.0


def _rsi(values: list[float], period: int = 14) -> float:
    if len(values) <= period:
        return 50.0
    gains = losses = 0.0
    for i in range(len(values) - period, len(values)):
        diff = values[i] - values[i - 1]
        gains += max(diff, 0.0)
        losses += max(-diff, 0.0)
    if losses == 0:
        return 100.0
    rs = (gains / period) / (losses / period)
    return 100 - 100 / (1 + rs)


def probability(bars: list[dict]) -> dict:
    closes = [float(b["close"]) for b in bars if b.get("close")]
    if len(closes) < 60:
        return {"ok": False, "reason": "нужно минимум 60 баров", "p_up": None}
    ma20, ma50 = _sma(closes, 20), _sma(closes, 50)
    last = closes[-1]
    trend = (ma20 - ma50) / ma50 if ma50 else 0.0
    position = (last - ma20) / ma20 if ma20 else 0.0
    momentum = (last - closes[-11]) / closes[-11] if len(closes) > 11 and closes[-11] else 0.0
    rsi = _rsi(closes)
    vols = [float(b.get("volume") or 0) for b in bars[-20:]]
    v_ratio = (vols[-1] / (sum(vols[:-1]) / max(1, len(vols) - 1))) if len(vols) > 2 and sum(vols[:-1]) else 1.0

    score = (WEIGHTS["trend"] * max(-1, min(1, trend * 12))
             + WEIGHTS["position"] * max(-1, min(1, position * 20))
             + WEIGHTS["momentum"] * max(-1, min(1, momentum * 15))
             + WEIGHTS["rsi"] * ((rsi - 50) / 50)
             + WEIGHTS["volume"] * max(-1, min(1, (v_ratio - 1))))
    p_up = 1 / (1 + math.exp(-score))
    parts = {
        "тренд MA20/MA50": round(trend * 100, 2),
        "цена к MA20, %": round(position * 100, 2),
        "импульс 10 баров, %": round(momentum * 100, 2),
        "RSI14": round(rsi, 1),
        "объём к среднему": round(v_ratio, 2),
    }
    return {"ok": True, "p_up": round(p_up, 3), "score": round(score, 3),
            "direction": "рост" if p_up >= 0.5 else "падение",
            "confidence": "низкая" if abs(p_up - 0.5) < 0.08 else
                          ("средняя" if abs(p_up - 0.5) < 0.18 else "выше средней"),
            "parts": parts,
            "note": "эвристика по 5 признакам, не обученная модель и не гарантия"}
