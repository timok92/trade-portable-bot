# -*- coding: utf-8 -*-
"""Paper: два сетапа на одном конвейере. p — из истории (walk-forward + Laplace)."""
from __future__ import annotations
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from app.data.loader import fetch_candles            # noqa: E402
from app.data.contract import enforce                 # noqa: E402
from app.data import store                            # noqa: E402
from app.features.indicators import atr, donchian, regime, rsi  # noqa: E402
import json                                            # noqa: E402
from datetime import datetime, timezone                # noqa: E402

from app.core.protections import Protections          # noqa: E402
from app.memory.calibration import brier, ece         # noqa: E402

TICKERS = ("SBER", "GAZP", "LKOH", "MTSS", "MGNT")
START, END = "2023-12-01", "2026-11-28"
HORIZON = 10
SETUPS = {"breakout": (1.5, 3.0), "meanrev": (1.0, 1.5), "breakout_vol": (1.5, 3.0)}


def load(tickers=TICKERS):
    rows = []
    for t in tickers:
        rows += enforce(fetch_candles(t, START, END), t)
    store.write(rows)
    by = {}
    for r in rows:
        by.setdefault(r["ticker"], []).append(r)
    for k in by:
        by[k].sort(key=lambda r: r["date"])
    return by


def load_from_store(tickers=TICKERS):
    """Тот же конвейер без сети: берёт уже скачанные партиции (--store)."""
    by: dict[str, list[dict]] = {}
    for r in store.read_all():
        if r.get("ticker") in tickers:
            by.setdefault(r["ticker"], []).append(r)
    for k in by:
        by[k].sort(key=lambda r: str(r["date"]))
    return by


def signal(bars, i, setup, rsi_vals):
    ch = donchian(bars, i, 20)
    if not ch:
        return False
    upper, lower = ch
    if setup == "breakout":
        return bars[i]["close"] > upper
    if setup == "breakout_vol":
        vols = [b["volume"] for b in bars[max(0, i - 20):i]]
        avg_vol = sum(vols) / len(vols) if vols else 0
        return (bars[i]["close"] > upper and avg_vol > 0
                and bars[i]["volume"] > 1.5 * avg_vol and regime(bars, i, 50) == "trend_up")
    return bars[i]["close"] < lower and (rsi_vals[i] or 100) < 30


def simulate(by, setup="breakout", horizon=HORIZON, protections=False):
    stop_mult, target_mult = SETUPS[setup]
    out = []
    guard = Protections() if protections else None
    for ticker, bars in by.items():
        closes = [b["close"] for b in bars]
        rsi_vals = rsi(closes, 14)
        for i in range(60, len(bars) - horizon - 1):
            if not signal(bars, i, setup, rsi_vals):
                continue
            # защиты проверяются только на реальном сигнале: счётчики считают блокировки
            if guard is not None and not guard.allow(ticker, i)[0]:
                continue
            a = atr(bars, i, 14)
            if a <= 0:
                continue
            entry = bars[i]["close"]
            stop, target = entry - stop_mult * a, entry + target_mult * a
            outcome, exit_i = 0, i + horizon
            for j in range(i + 1, i + horizon + 1):
                if bars[j]["low"] <= stop:
                    outcome, exit_i = 0, j
                    break
                if bars[j]["high"] >= target:
                    outcome, exit_i = 1, j
                    break
            if guard is not None:
                move = (bars[exit_i]["close"] - entry) / entry * 100.0
                guard.on_fill(ticker, outcome, exit_i, pnl_pct=move)
            out.append({"t": bars[i]["date"], "ticker": ticker, "outcome": outcome})
    if guard is not None:
        out.append({"_protections": guard.report()})
    return out


def walk_forward_calibration(evs, split=0.6):
    evs = sorted((e for e in evs if "t" in e), key=lambda e: str(e["t"]))
    cut = int(len(evs) * split)
    train, test = evs[:cut], evs[cut:]
    if not train or not test:
        return {"error": "мало событий"}
    hits = sum(e["outcome"] for e in train)
    p = round((hits + 1) / (len(train) + 2), 4)
    pairs = [(p, e["outcome"]) for e in test]
    hit = sum(y for _, y in pairs) / len(pairs)
    return {"n_train": len(train), "n_test": len(test), "p_train": p,
            "hit_test": round(hit, 3), "brier": brier(pairs), "ece": ece(pairs)}


def expectancy(hit, rr, cost_r=0.10):
    """Ожидание в R за сделку: hit*rr - (1-hit) - издержки (0.10R ≈ 0,2 % при стопе 2 %)."""
    return round(hit * rr - (1 - hit) - cost_r, 3)


if __name__ == "__main__":
    by = load_from_store() if "--store" in sys.argv else load()
    if not by:
        raise SystemExit("склад пуст: сначала python -m app.data.loader")
    report: dict = {}
    for setup in SETUPS:
        for name, prot in (("без защит", False), ("с защитами", True)):
            evs = simulate(by, setup=setup, protections=prot)
            res = walk_forward_calibration(evs)
            rr = SETUPS[setup][1] / SETUPS[setup][0]
            res["rr"] = round(rr, 2)
            res["expectancy_R"] = expectancy(res.get("hit_test", 0), rr)
            prot = next((e["_protections"] for e in evs if "_protections" in e), None)
            if prot:
                res["protections"] = prot["hits"]
            print(setup, name, "событий:", len([e for e in evs if "t" in e]), res)
            if prot:
                report[setup] = {"protections": prot, "expectancy_R": res["expectancy_R"],
                                 "events": len([e for e in evs if "t" in e])}
    out = ROOT / "data" / "protections.json"
    out.write_text(json.dumps({"ts": datetime.now(timezone.utc).isoformat(timespec="seconds"),
                               "source": "tools/paper_run.py --store", "runs": report},
                              ensure_ascii=False, indent=1), encoding="utf-8")
    print("отчёт защит:", out.relative_to(ROOT))
