# -*- coding: utf-8 -*-
"""История коэффициентов: ряд «время → кэф» по каждому событию и исходу.

Зачем: снимок «было → стало» показывает только последний шаг, а тренд линии — главный
сигнал (куда идёт умный рынок). Пишем в SQLite только изменения: не дублируем одинаковые
значения, поэтому база растёт медленно, даже если опрос идёт каждые 10 минут.

Источник пополнения — облачный бот: его `/health` дёргает keepalive каждые 10 минут,
значит история копится и при выключенном ПК.
"""
from __future__ import annotations

import sqlite3
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
DB = ROOT / "data" / "odds_history.db"
LABELS = ("1", "X", "2")

SCHEMA = """
CREATE TABLE IF NOT EXISTS odds_history(
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  ts INTEGER NOT NULL,
  event TEXT NOT NULL,
  outcome TEXT NOT NULL,
  book TEXT NOT NULL DEFAULT 'pinnacle',
  odd REAL NOT NULL);
CREATE INDEX IF NOT EXISTS idx_hist_event ON odds_history(event, outcome, ts);
"""


def _conn(path: Path = DB) -> sqlite3.Connection:
    Path(path).parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(path)
    conn.executescript(SCHEMA)
    # Миграция: старая таблица имела UNIQUE(event,outcome,book,ts) и теряла второе
    # изменение в ту же секунду (дефект 03.12.2026). Пересоздаём без ограничения.
    row = conn.execute("SELECT sql FROM sqlite_master WHERE name='odds_history'").fetchone()
    if row and row[0] and "UNIQUE(event, outcome, book, ts)" in row[0]:
        conn.executescript("""
ALTER TABLE odds_history RENAME TO odds_history_old;
CREATE TABLE odds_history(
  id INTEGER PRIMARY KEY AUTOINCREMENT, ts INTEGER NOT NULL, event TEXT NOT NULL,
  outcome TEXT NOT NULL, book TEXT NOT NULL DEFAULT 'pinnacle', odd REAL NOT NULL);
INSERT INTO odds_history(ts,event,outcome,book,odd)
  SELECT ts,event,outcome,book,odd FROM odds_history_old;
DROP TABLE odds_history_old;""")
    conn.commit()
    return conn


def record(rows: list[dict], path: Path = DB, book: str = "pinnacle") -> int:
    """Записывает изменения кэфов. Возвращает число новых точек."""
    now = int(time.time())
    added = 0
    conn = _conn(path)
    for r in rows:
        event = f'{r.get("home", "?")} — {r.get("away", "?")}'
        for i, odd in enumerate(r.get("odds") or []):
            if not odd or i >= len(LABELS):
                continue
            last = conn.execute(
                "SELECT odd FROM odds_history WHERE event=? AND outcome=? AND book=? "
                "ORDER BY ts DESC LIMIT 1", (event, LABELS[i], book)).fetchone()
            if last and abs(float(last[0]) - float(odd)) < 1e-9:
                continue                       # значение не изменилось — не пишем
            conn.execute("INSERT INTO odds_history(ts,event,outcome,book,odd) "
                         "VALUES(?,?,?,?,?)", (now, event, LABELS[i], book, float(odd)))
            added += 1
    conn.commit()
    conn.close()
    return added


def series(event: str, outcome: str, limit: int = 200, path: Path = DB) -> list[tuple[int, float]]:
    conn = _conn(path)
    rows = conn.execute(
        "SELECT ts, odd FROM odds_history WHERE event=? AND outcome=? ORDER BY ts DESC LIMIT ?",
        (event, outcome, limit)).fetchall()
    conn.close()
    return list(reversed(rows))


def movers(hours: int = 24, min_pct: float = 5.0, limit: int = 8,
           path: Path = DB) -> list[dict]:
    """Самые крупные движения за период: первый и последний кэф в окне."""
    since = int(time.time()) - hours * 3600
    conn = _conn(path)
    rows = conn.execute(
        "SELECT event, outcome, "
        "  (SELECT odd FROM odds_history h2 WHERE h2.event=h.event AND h2.outcome=h.outcome "
        "     AND h2.ts>=? ORDER BY ts ASC LIMIT 1) AS first, "
        "  (SELECT odd FROM odds_history h3 WHERE h3.event=h.event AND h3.outcome=h.outcome "
        "     AND h3.ts>=? ORDER BY ts DESC LIMIT 1) AS last, "
        "  MAX(ts) AS ts "
        "FROM odds_history h WHERE ts>=? GROUP BY event, outcome", (since, since, since)).fetchall()
    conn.close()
    out = []
    for event, outcome, first, last, ts in rows:
        if not first or not last or first == last:
            continue
        pct = (last / first - 1) * 100
        if abs(pct) < min_pct:
            continue
        out.append({"event": event, "outcome": outcome, "first": round(first, 3),
                    "last": round(last, 3), "pct": round(pct, 1), "ts": ts})
    out.sort(key=lambda m: -abs(m["pct"]))
    return out[:limit]


def stats(path: Path = DB) -> dict:
    conn = _conn(path)
    total = conn.execute("SELECT COUNT(*) FROM odds_history").fetchone()[0]
    events = conn.execute("SELECT COUNT(DISTINCT event) FROM odds_history").fetchone()[0]
    first = conn.execute("SELECT MIN(ts) FROM odds_history").fetchone()[0]
    conn.close()
    return {"points": total, "events": events, "since": first}
