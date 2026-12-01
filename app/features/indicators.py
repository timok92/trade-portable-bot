# -*- coding: utf-8 -*-
"""Индикаторы без заглядывания: значение в i — только по барам <= i."""
from __future__ import annotations


def ema(values, period):
    if not values:
        return []
    k = 2 / (period + 1)
    out = [values[0]]
    for v in values[1:]:
        out.append(v * k + out[-1] * (1 - k))
    return out


def rsi(values, period=14):
    out = [None] * len(values)
    gains = losses = 0.0
    for i in range(1, len(values)):
        d = values[i] - values[i - 1]
        gains += max(d, 0.0)
        losses += max(-d, 0.0)
        if i >= period:
            out[i] = 100.0 if losses == 0 else 100 - 100 / (1 + (gains / period) / (losses / period))
            gains -= gains / period
            losses -= losses / period
    return out


def atr(bars, i, period=14):
    if i < 1:
        return 0.0
    trs = []
    for j in range(max(1, i - period + 1), i + 1):
        pc = bars[j - 1]["close"]
        trs.append(max(bars[j]["high"] - bars[j]["low"], abs(bars[j]["high"] - pc), abs(bars[j]["low"] - pc)))
    return sum(trs) / len(trs) if trs else 0.0


def donchian(bars, i, period=20):
    if i < period:
        return None
    window = bars[i - period:i]
    return max(b["high"] for b in window), min(b["low"] for b in window)


def regime(bars, i, period=50):
    if i < period:
        return "unknown"
    closes = [b["close"] for b in bars[i - period:i + 1]]
    span = (max(closes) - min(closes)) / closes[-1]
    if span < 0.03:
        return "range"
    return "trend_up" if closes[-1] > closes[0] else "trend_down"
