# -*- coding: utf-8 -*-
"""Журнал ставок (paper): запись и сводка. Денег не касается."""
from __future__ import annotations
import sqlite3
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
DB = ROOT / "data" / "bets.db"


def _conn(path: Path = DB) -> sqlite3.Connection:
    Path(path).parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(path)
    conn.execute("""CREATE TABLE IF NOT EXISTS bets (
        id INTEGER PRIMARY KEY AUTOINCREMENT, ts TEXT, event TEXT, selection TEXT,
        odds REAL, fair_p REAL, ev REAL, stake REAL, close_odds REAL, close_fair REAL,
        clv REAL, result TEXT, mode TEXT)""")
    return conn


def add(path: Path = DB, **fields) -> int:
    fields.setdefault("ts", datetime.now(timezone.utc).isoformat(timespec="seconds"))
    fields.setdefault("mode", "paper")
    keys = ", ".join(fields)
    marks = ", ".join("?" for _ in fields)
    conn = _conn(path)
    cur = conn.execute(f"INSERT INTO bets ({keys}) VALUES ({marks})", tuple(fields.values()))
    conn.commit()
    return int(cur.lastrowid)


def close(bet_id: int, close_odds: float, close_fair: float, result: str, path: Path = DB) -> None:
    from app.bet.odds import clv as clv_calc
    conn = _conn(path)
    row = conn.execute("SELECT odds FROM bets WHERE id=?", (bet_id,)).fetchone()
    if not row:
        return
    conn.execute("UPDATE bets SET close_odds=?, close_fair=?, clv=?, result=? WHERE id=?",
                 (close_odds, close_fair, clv_calc(row[0], close_fair), result, bet_id))
    conn.commit()


def set_close(bet_id: int, close_odds: float, close_fair: float, path: Path = DB) -> None:
    """Заполняет закрывающий кэф и CLV, не выдумывая результат ставки."""
    from app.bet.odds import clv as clv_calc
    conn = _conn(path)
    row = conn.execute("SELECT odds FROM bets WHERE id=?", (bet_id,)).fetchone()
    if not row:
        return
    conn.execute("UPDATE bets SET close_odds=?, close_fair=?, clv=? WHERE id=?",
                 (close_odds, close_fair, clv_calc(row[0], close_fair), bet_id))
    conn.commit()


def stats(path: Path = DB) -> dict:
    conn = _conn(path)
    rows = conn.execute("SELECT ev, stake, clv, result FROM bets").fetchall()
    settled = [r for r in rows if r[3] in ("win", "lose")]
    wins = sum(1 for r in settled if r[3] == "win")
    clvs = [r[2] for r in rows if r[2] is not None]
    return {"n": len(rows), "settled": len(settled), "wins": wins,
            "hit": round(wins / len(settled), 3) if settled else None,
            "clv_mean": round(sum(clvs) / len(clvs), 2) if clvs else None,
            "ev_mean": round(sum(r[0] for r in rows if r[0] is not None) / len(rows), 4) if rows else None}


def open_bets(limit: int = 20, path: Path = DB) -> list[dict]:
    conn = _conn(path)
    conn.row_factory = __import__("sqlite3").Row
    try:
        rows = conn.execute(
            "SELECT id, ts, event, odds, fair_p, ev, stake, result FROM bets"
            " WHERE result IS NULL OR result = '' ORDER BY id DESC LIMIT ?", (limit,)
        ).fetchall()
        return [dict(r) for r in rows]
    finally:
        conn.close()


def pnl(path: Path = DB) -> float:
    """P&L журнала в единицах банка: win → stake*(odds-1), lose → −stake."""
    conn = _conn(path)
    rows = conn.execute("SELECT odds, stake, result FROM bets WHERE result IN ('win','lose')").fetchall()
    conn.close()
    total = 0.0
    for odds, stake, result in rows:
        stake = float(stake or 0)
        total += stake * (float(odds) - 1) if result == "win" else -stake
    return round(total, 4)
