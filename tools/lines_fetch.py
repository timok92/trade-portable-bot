# -*- coding: utf-8 -*-
"""Бесплатная линия: football-data.co.uk → data/bets.db (таблица odds_lines)."""
from __future__ import annotations
import argparse
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from app.bet import lines  # noqa: E402

DEFAULT_DIVS = ("E0", "E1", "D1", "I1", "SP1", "F1")


def main() -> int:
    ap = argparse.ArgumentParser(prog="lines_fetch")
    ap.add_argument("--season", default="2425")
    ap.add_argument("--divs", default=",".join(DEFAULT_DIVS))
    args = ap.parse_args()
    total = {"added": 0, "skipped": 0, "errors": []}
    for div in [d.strip() for d in args.divs.split(",") if d.strip()]:
        try:
            rows = lines.fetch(args.season, div)
        except Exception as exc:
            total["errors"].append(f"{div}: {type(exc).__name__}")
            continue
        res = lines.store(rows)
        total["added"] += res["added"]
        total["skipped"] += res["skipped"]
        print(f"{div}: строк {len(rows)}, новых {res['added']}")
    st = lines.summary()
    print(f"всего в базе: {st['total']}")
    if total["errors"]:
        print("ошибки:", "; ".join(total["errors"]))
    return 0 if st["total"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
