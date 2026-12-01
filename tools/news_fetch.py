# -*- coding: utf-8 -*-
"""Сбор новостей: config/news.json → RSS/Atom → data/news.db (дедуп по ссылке)."""
from __future__ import annotations
import argparse
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from app.data import news                              # noqa: E402


def main() -> int:
    ap = argparse.ArgumentParser(prog="news_fetch")
    ap.add_argument("--limit", type=int, default=0, help="сколько записей брать с фида")
    ap.add_argument("--only", default="", help="подстрока имени источника")
    args = ap.parse_args()

    cfg = json.loads((ROOT / "config" / "news.json").read_text(encoding="utf-8"))
    limit = args.limit or int(cfg.get("limit_per_feed", 60))
    total = {"added": 0, "skipped": 0, "errors": []}
    for feed in cfg["feeds"]:
        if args.only and args.only.lower() not in feed["name"].lower():
            continue
        try:
            items = news.fetch(feed)[:limit]
        except Exception as exc:                        # сеть/формат: фид пропускаем, остальные живы
            total["errors"].append(f"{feed['name']}: {type(exc).__name__}")
            continue
        res = news.store(items)
        total["added"] += res["added"]
        total["skipped"] += res["skipped"]
        print(f"{feed['name']}: получено {len(items)}, новых {res['added']}")
    print(f"итого новых {total['added']}, дублей {total['skipped']}, в базе {news.count()}")
    if total["errors"]:
        print("ошибки:", "; ".join(total["errors"]))
    return 0 if total["added"] or news.count() else 1


if __name__ == "__main__":
    raise SystemExit(main())
