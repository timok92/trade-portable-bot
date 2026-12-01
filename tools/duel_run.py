# -*- coding: utf-8 -*-
"""A/B-прогон: одни и те же сигналы, два выхода. Пишет data/duel.json для панели."""
from __future__ import annotations
import json
import sys
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "tools"))

import paper_run as pr                                  # noqa: E402
from app.core.champion import Duel                      # noqa: E402
from app.features.indicators import atr                 # noqa: E402

HORIZON = pr.HORIZON
COST_R = 0.10          # издержки: комиссия + проскальзывание, в R (≈ 0,2 % при стопе 2 %)
VARIANTS = {"champion": (1.5, 3.0), "challenger": (1.0, 1.5)}


def outcome_r(bars, i: int, stop_mult: float, target_mult: float, horizon: int = HORIZON) -> float:
    """R-результат сделки: выход по стопу/цели или по закрытию горизонта, минус издержки."""
    a = atr(bars, i, 14)
    if a <= 0:
        return 0.0
    entry = bars[i]["close"]
    stop, target = entry - stop_mult * a, entry + target_mult * a
    last = i + horizon
    for j in range(i + 1, last + 1):
        if bars[j]["low"] <= stop:
            return round(-1.0 - COST_R, 4)
        if bars[j]["high"] >= target:
            return round(target_mult / stop_mult - COST_R, 4)
    return round((bars[last]["close"] - entry) / (stop_mult * a) - COST_R, 4)


def run(bars_by_ticker: dict, setup: str = "breakout") -> Duel:
    (a_name, a_params), (b_name, b_params) = VARIANTS.items()
    duel = Duel(a_name, b_name)
    for ticker, bars in bars_by_ticker.items():
        closes = [b["close"] for b in bars]
        rsi_vals = pr.rsi(closes, 14)
        for i in range(60, len(bars) - HORIZON - 1):
            if not pr.signal(bars, i, setup, rsi_vals):
                continue
            duel.observe(outcome_r(bars, i, *a_params), outcome_r(bars, i, *b_params))
    return duel


if __name__ == "__main__":
    by = pr.load_from_store() if "--store" in sys.argv else pr.load()
    if not by:
        raise SystemExit("склад пуст: сначала python -m app.data.loader")
    report = {}
    for setup in pr.SETUPS:
        duel = run(by, setup)
        report[setup] = duel.verdict()
        print(setup, report[setup])
    out = ROOT / "data" / "duel.json"
    out.write_text(json.dumps({"ts": datetime.now(timezone.utc).isoformat(timespec="seconds"),
                               "variants": VARIANTS, "cost_r": COST_R, "runs": report},
                              ensure_ascii=False, indent=1), encoding="utf-8")
    print("отчёт:", out.relative_to(ROOT))
