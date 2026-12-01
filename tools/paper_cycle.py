# -*- coding: utf-8 -*-
"""Цикл paper на диске: свечи из склада → run_cycle → data/state.json.

Запускается вручную, из бота (/cycle) или сторожем. Сеть не нужна: берём то, что
уже скачано, поэтому цикл детерминирован и повторяем.
"""
from __future__ import annotations
import argparse
import json
import sys
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from app.core import journal_store                     # noqa: E402
from app.core.paper_cycle import run_cycle             # noqa: E402
from app.data import store                             # noqa: E402


def load_bars(limit: int = 400) -> dict:
    by: dict[str, list[dict]] = {}
    for row in store.read_all():
        by.setdefault(row["ticker"], []).append(row)
    for ticker in by:
        by[ticker].sort(key=lambda r: str(r["date"]))
        by[ticker] = by[ticker][-limit:]
    return by


def main() -> int:
    ap = argparse.ArgumentParser(prog="paper_cycle")
    ap.add_argument("--profile", default="calm")
    ap.add_argument("--deposit", type=float, default=None)
    ap.add_argument("--dry-run", action="store_true", help="посчитать, но не писать состояние")
    args = ap.parse_args()

    cfg = json.loads((ROOT / "config" / "app.json").read_text(encoding="utf-8"))
    profiles = json.loads((ROOT / "config" / "profiles.json").read_text(encoding="utf-8"))
    if args.profile not in profiles:
        raise SystemExit(f"нет профиля {args.profile}; есть: {', '.join(profiles)}")
    deposit = args.deposit or float((cfg.get("paper") or {}).get("deposit", 100000))
    bars = load_bars()
    if not bars:
        raise SystemExit("склад пуст: сначала python -m app.data.loader")

    now = datetime.now(timezone.utc).isoformat(timespec="seconds")
    state = run_cycle(bars, journal_store.load(), profiles[args.profile], deposit, now)
    if not args.dry_run:
        journal_store.save(state)
    c = state["cycle"]
    print(f"цикл {now}: открыто {c['opened']} · закрыто {c['closed']} · "
          f"открытых {len(state['positions'])} · equity {state['equity']:.2f} · "
          f"просадка {state['drawdown_pct']}%")
    if c["skipped"]:
        print("пропуски:", ", ".join(c["skipped"][:8]))
    print("состояние:", "не записано (dry-run)" if args.dry_run else "data/state.json")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
