# -*- coding: utf-8 -*-
"""Бесплатная линия коэффициентов: football-data.co.uk (CSV, без ключа).

Что это даёт: закрывающие коэффициенты букмекеров (Bet365, Pinnacle, среднее) по
завершённым матчам. Из них считается маржа, калибровка «рыночная вероятность против
нашей» и CLV — без денег и без API-ключей. Живые линии (in-play) требуют платного
источника; здесь этого нет, и это написано прямо, а не замаскировано.
"""
from __future__ import annotations
import csv
import io
import sqlite3
import urllib.request
from datetime import datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
DB = ROOT / "data" / "bets.db"
BASE = "https://www.football-data.co.uk/mmz4281"
UA = {"User-Agent": "trade-portable/0.2"}
SCHEMA = """
CREATE TABLE IF NOT EXISTS odds_lines(
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  league TEXT, season TEXT, date TEXT, home TEXT, away TEXT,
  h REAL, d REAL, a REAL, book TEXT,
  UNIQUE(league, season, date, home, away, book));
"""


def _conn(path: Path = DB) -> sqlite3.Connection:
    Path(path).parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(path)
    conn.executescript(SCHEMA)
    return conn


def _pick(row: dict, names: tuple[str, ...]) -> tuple[float, float, float] | None:
    for prefix in names:
        try:
            h, d, a = (float(row[f"{prefix}H"]), float(row[f"{prefix}D"]), float(row[f"{prefix}A"]))
        except (KeyError, ValueError):
            continue
        if min(h, d, a) > 1.0:
            return h, d, a
    return None


def parse_csv(text: str, league: str, season: str) -> list[dict]:
    rows = []
    for row in csv.DictReader(io.StringIO(text)):
        date = (row.get("Date") or "").strip()
        home, away = (row.get("HomeTeam") or "").strip(), (row.get("AwayTeam") or "").strip()
        if not (date and home and away):
            continue
        try:
            iso = datetime.strptime(date, "%d/%m/%Y").date().isoformat()
        except ValueError:
            try:
                iso = datetime.strptime(date, "%d/%m/%y").date().isoformat()
            except ValueError:
                continue
        for book, names in (("bet365", ("B365",)), ("pinnacle", ("PS", "P")),
                            ("avg", ("Avg", "B365"))):
            odds = _pick(row, names)
            if not odds:
                continue
            rows.append({"league": league, "season": season, "date": iso, "home": home,
                         "away": away, "h": odds[0], "d": odds[1], "a": odds[2], "book": book})
    return rows


def fetch(season: str = "2425", div: str = "E0", timeout: float = 20.0) -> list[dict]:
    url = f"{BASE}/{season}/{div}.csv"
    with urllib.request.urlopen(urllib.request.Request(url, headers=UA), timeout=timeout) as r:
        text = r.read().decode("utf-8-sig", errors="replace")
    return parse_csv(text, div, season)


def store(rows: list[dict], path: Path = DB) -> dict:
    conn = _conn(path)
    added = 0
    try:
        for r in rows:
            cur = conn.execute(
                "INSERT OR IGNORE INTO odds_lines(league, season, date, home, away, h, d, a, book)"
                " VALUES (?,?,?,?,?,?,?,?,?)",
                (r["league"], r["season"], r["date"], r["home"], r["away"],
                 r["h"], r["d"], r["a"], r["book"]))
            added += cur.rowcount
        conn.commit()
    finally:
        conn.close()
    return {"added": added, "skipped": len(rows) - added}


def margin(h: float, d: float, a: float) -> float:
    """Маржа букмекера: сумма обратных коэффициентов минус 1 (в долях)."""
    return round(1 / h + 1 / d + 1 / a - 1, 4)


def summary(path: Path = DB) -> dict:
    conn = _conn(path)
    try:
        rows = conn.execute(
            "SELECT league, book, COUNT(*), MIN(date), MAX(date) FROM odds_lines"
            " GROUP BY league, book ORDER BY COUNT(*) DESC").fetchall()
        total = conn.execute("SELECT COUNT(*) FROM odds_lines").fetchone()[0]
    finally:
        conn.close()
    return {"total": total,
            "groups": [{"league": g[0], "book": g[1], "n": g[2], "from": g[3], "to": g[4]}
                       for g in rows]}


def sample(limit: int = 10, path: Path = DB) -> list[dict]:
    conn = _conn(path)
    try:
        rows = conn.execute(
            "SELECT league, date, home, away, h, d, a, book FROM odds_lines"
            " ORDER BY date DESC LIMIT ?", (limit,)).fetchall()
    finally:
        conn.close()
    return [{"league": r[0], "date": r[1], "match": f"{r[2]} — {r[3]}",
             "h": r[4], "d": r[5], "a": r[6], "book": r[7],
             "margin": margin(r[4], r[5], r[6])} for r in rows]
