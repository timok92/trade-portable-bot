# -*- coding: utf-8 -*-
"""CLV: сравнение взятого кэфа с закрывающим (football-data.co.uk, без ключа).

CLV (closing line value) — единственный честный показатель качества ставки без денег:
если мы брали 2.10, а линия закрылась 1.95 — мы были правы (CLV +7,7 %). Обратное —
рынок ушёл против нас. Здесь только заполнение и расчёт, никаких «прогнозов».
"""
from __future__ import annotations

import sqlite3
from pathlib import Path

from app.bet import odds as oddslib

ROOT = Path(__file__).resolve().parents[2]
DB = ROOT / "data" / "bets.db"
INDEX = {"1": 0, "home": 0, "x": 1, "draw": 1, "2": 2, "away": 2}


def _norm(name: str) -> str:
    return (name or "").lower().replace(".", "").replace("-", " ").strip()


def _teams(event: str) -> tuple[str, str]:
    for sep in (" — ", " - ", " vs ", " v "):
        if sep in event:
            left, right = event.split(sep, 1)
            return _norm(left), _norm(right)
    return _norm(event), ""


def _same(a: str, b: str) -> bool:
    a, b = _norm(a), _norm(b)
    if not a or not b:
        return False
    return a == b or a.startswith(b) or b.startswith(a) or a.split()[0] == b.split()[0]


def find_line(event: str, lines_rows: list[dict]) -> dict | None:
    home, away = _teams(event)
    for row in lines_rows:
        if _same(home, row.get("home", "")) and _same(away, row.get("away", "")):
            return row
    return None


def fill(db: Path = DB, lines_limit: int = 2000) -> dict:
    """Заполняет close_odds/close_fair/clv для ставок, у которых есть пара в архиве линий."""
    from app.bet import lines, journal
    rows = lines.sample(lines_limit)
    conn = sqlite3.connect(db)
    conn.row_factory = sqlite3.Row
    pending = conn.execute(
        "SELECT id, event, selection, odds FROM bets WHERE close_odds IS NULL").fetchall()
    filled = skipped = 0
    for bet in pending:
        line = find_line(bet["event"], rows)
        idx = INDEX.get(str(bet["selection"] or "").lower())
        if not line or idx is None:
            skipped += 1
            continue
        prices = [line["h"], line["d"], line["a"]]
        if any(not p or p <= 1.0 for p in prices):
            skipped += 1
            continue
        fair = oddslib.devig(prices)
        journal.set_close(int(bet["id"]), float(prices[idx]), float(fair[idx]), path=db)
        filled += 1
    conn.close()
    return {"filled": filled, "skipped": skipped, "pending": len(pending)}
