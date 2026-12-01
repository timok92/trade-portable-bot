# -*- coding: utf-8 -*-
"""Прогресс обучения в SQLite: карточки и журнал ответов."""
from __future__ import annotations
import json
import sqlite3
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
DB = ROOT / "data" / "learn.db"


def _conn(path: Path = DB) -> sqlite3.Connection:
    path.parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(path)
    conn.execute("CREATE TABLE IF NOT EXISTS cards (user TEXT, item TEXT, state TEXT, "
                 "PRIMARY KEY (user, item))")
    conn.execute("CREATE TABLE IF NOT EXISTS reviews (user TEXT, item TEXT, rating INTEGER, "
                 "ts TEXT)")
    return conn


def get_card(user: str, item: str, path: Path = DB) -> dict | None:
    row = _conn(path).execute("SELECT state FROM cards WHERE user=? AND item=?",
                              (user, item)).fetchone()
    return json.loads(row[0]) if row else None


def put_card(user: str, item: str, state: dict, path: Path = DB) -> None:
    conn = _conn(path)
    conn.execute("INSERT OR REPLACE INTO cards VALUES (?,?,?)",
                 (user, item, json.dumps(state)))
    conn.commit()


def log_review(user: str, item: str, rating: int, path: Path = DB) -> None:
    conn = _conn(path)
    conn.execute("INSERT INTO reviews VALUES (?,?,?,?)",
                 (user, item, rating, datetime.now(timezone.utc).isoformat(timespec="seconds")))
    conn.commit()


def count_reviews(user: str, item: str | None = None, path: Path = DB) -> int:
    conn = _conn(path)
    if item is None:
        return conn.execute("SELECT COUNT(*) FROM reviews WHERE user=?", (user,)).fetchone()[0]
    return conn.execute("SELECT COUNT(*) FROM reviews WHERE user=? AND item=?",
                        (user, item)).fetchone()[0]
