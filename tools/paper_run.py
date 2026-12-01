# -*- coding: utf-8 -*-
"""Paper-прогон на истории ISS: Donchian 20, стоп 1.5 ATR, цель 3 ATR, горизонт N баров."""
from __future__ import annotations
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from app.data.loader import fetch_candles            # noqa: E402
from app.data.contract import enforce                 # noqa: E402
from app.data import store                            # noqa: E402
from app.features.indicators import atr, donchian     # noqa: E402
from app.core.paper import PaperBroker                # noqa: E402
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


def run(by, p=0.55, horizon=HORIZON):
    broker = PaperBroker()
    for ticker, bars in by.items():
        for i in range(60, len(bars) - horizon - 1):
            ch = donchian(bars, i, 20)
            if not ch:
                continue
            upper, _ = ch
            if bars[i]["close"] > upper:
                a = atr(bars, i, 14)
                if a <= 0:
                    continue
                entry = bars[i]["close"]
                broker.open(ticker, entry, entry - 1.5 * a, entry + 3 * a, f"{horizon}b", p)
    closed = 0
    for pos in broker.positions:
        bars = by[pos["ticker"]]
        idx = next((j for j, x in enumerate(bars) if x["close"] == pos["entry"]), None)
        if idx is None or idx + horizon >= len(bars):
            continue
        if broker.resolve(pos, bars[idx + horizon]["close"])["status"] == "closed":
            closed += 1
    pairs = [(j["p"], j["outcome"]) for j in broker.journal]
    return {"signals": len(broker.positions), "closed": closed,
            "hit_rate": round(sum(y for _, y in pairs) / len(pairs), 3) if pairs else None,
            "brier": brier(pairs), "ece": ece(pairs)}


if __name__ == "__main__":
    print(run(load()))
