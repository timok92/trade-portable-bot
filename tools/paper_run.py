# -*- coding: utf-8 -*-
"""Paper: Donchian 20, стоп 1.5 ATR, цель 3 ATR. p берётся из истории (walk-forward)."""
from __future__ import annotations
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from app.data.loader import fetch_candles            # noqa: E402
from app.data.contract import enforce                 # noqa: E402
from app.data import store                            # noqa: E402
from app.features.indicators import atr, donchian     # noqa: E402
from app.memory.calibration import brier, ece         # noqa: E402

TICKERS = ("SBER", "GAZP")
START, END = "2024-12-01", "2026-11-28"
HORIZON = 10


def load(tickers=TICKERS):
    rows = []
    for t in tickers:
        rows += enforce(fetch_candles(t, START, END), t)
    store.write(rows)
    by: dict[str, list] = {}
    for r in rows:
        by.setdefault(r["ticker"], []).append(r)
    for k in by:
        by[k].sort(key=lambda r: r["date"])
    return by


def events(by, horizon=HORIZON):
    out = []
    for ticker, bars in by.items():
        for i in range(60, len(bars) - horizon - 1):
            ch = donchian(bars, i, 20)
            if not ch:
                continue
            upper, _ = ch
            if bars[i]["close"] <= upper:
                continue
            a = atr(bars, i, 14)
            if a <= 0:
                continue
            entry = bars[i]["close"]
            target = entry + 3 * a
            outcome = 1 if bars[i + horizon]["close"] >= target else 0
            out.append({"t": bars[i]["date"], "ticker": ticker, "outcome": outcome})
    return out


def walk_forward_calibration(evs, split=0.6):
    evs = sorted(evs, key=lambda e: e["t"])
    cut = int(len(evs) * split)
    train, test = evs[:cut], evs[cut:]
    if not train or not test:
        return {"error": "мало событий"}
    hits = sum(e["outcome"] for e in train)
    p = round((hits + 1) / (len(train) + 2), 4)  # Laplace: не допускаем p=0
    pairs = [(p, e["outcome"]) for e in test]
    return {"n_train": len(train), "n_test": len(test), "p_train": p,
            "hit_test": round(sum(y for _, y in pairs) / len(pairs), 3) if pairs else None,
            "brier": brier(pairs), "ece": ece(pairs)}


if __name__ == "__main__":
    evs = events(load())
    print("событий:", len(evs))
    print(walk_forward_calibration(evs))
