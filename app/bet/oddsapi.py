# -*- coding: utf-8 -*-
"""The Odds API — единственный источник, где нужен личный бесплатный ключ.

Бесплатный тариф: 500 запросов в месяц, ключ выдаётся после регистрации на the-odds-api.com.
Пока ключа нет — модуль честно говорит «нет ключа», а не подсовывает выдуманные линии.
Ключ читается из окружения `ODDS_API_KEY` (в файле deploy/keys.env, в git не попадает).
"""
from __future__ import annotations

import json
import os
import urllib.request
from pathlib import Path

BASE = "https://api.the-odds-api.com/v4"
UA = {"User-Agent": "trade-portable/0.3"}


ROOT = Path(__file__).resolve().parents[2]


def key() -> str:
    """Ключ: переменная окружения, иначе deploy/keys.env (файл в .gitignore)."""
    env = (os.environ.get("ODDS_API_KEY") or "").strip()
    if env:
        return env
    path = ROOT / "deploy" / "keys.env"
    try:
        for line in path.read_text(encoding="utf-8", errors="replace").splitlines():
            if line.strip().startswith("ODDS_API_KEY="):
                return line.split("=", 1)[1].strip().strip('"').strip("'")
    except OSError:
        pass
    return ""


def available() -> tuple[bool, str]:
    if not key():
        return False, ("ключ не задан: регистрация на the-odds-api.com даёт 500 запросов/мес бесплатно")
    return True, "ключ задан"


def sports(timeout: float = 12.0) -> list[dict]:
    ok, _ = available()
    if not ok:
        return []
    url = f"{BASE}/sports/?apiKey={key()}"
    with urllib.request.urlopen(urllib.request.Request(url, headers=UA), timeout=timeout) as r:
        return json.loads(r.read() or "[]")


def odds(sport: str = "soccer_epl", regions: str = "eu", markets: str = "h2h",
         timeout: float = 12.0) -> list[dict]:
    ok, _ = available()
    if not ok:
        return []
    url = (f"{BASE}/sports/{sport}/odds/?apiKey={key()}"
           f"&regions={regions}&markets={markets}&oddsFormat=decimal")
    with urllib.request.urlopen(urllib.request.Request(url, headers=UA), timeout=timeout) as r:
        return json.loads(r.read() or "[]")


# ---- рабочий слой: кэш и слияние в наш формат строк ----
CACHE_DIR = ROOT / "data" / "cache"
CACHE_TTL = 1800.0                      # линия меняется медленно; 500 запросов/мес бережём
SPORTS = (
    ("soccer_epl", "Англия. Премьер-лига"),
    ("soccer_italy_serie_a", "Италия. Серия A"),
    ("soccer_spain_la_liga", "Испания. Ла Лига"),
    ("soccer_germany_bundesliga", "Германия. Бундеслига"),
    ("soccer_france_ligue_one", "Франция. Лига 1"),
    ("soccer_uefa_champs_league", "Лига чемпионов"),
)


def _cached(sport: str, timeout: float = 12.0) -> list[dict]:
    import time
    CACHE_DIR.mkdir(parents=True, exist_ok=True)
    path = CACHE_DIR / f"oddsapi_{sport}.json"
    if path.exists() and time.time() - path.stat().st_mtime < CACHE_TTL:
        try:
            return json.loads(path.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError):
            pass
    data = odds(sport, timeout=timeout)
    try:
        path.write_text(json.dumps(data), encoding="utf-8")
    except OSError:
        pass
    return data


def best_lines(sports: tuple = SPORTS, timeout: float = 12.0) -> list[dict]:
    """Лучшая цена по каждому исходу среди букмекеров → строки нашего формата."""
    if not key():
        return []
    rows: list[dict] = []
    for sport, title in sports:
        try:
            events = _cached(sport, timeout)
        except Exception:                # noqa: BLE001 — сеть/лимит
            continue
        for ev in events:
            best = {"home": 0.0, "draw": 0.0, "away": 0.0}
            for book in ev.get("bookmakers") or []:
                for market in book.get("markets") or []:
                    if market.get("key") != "h2h":
                        continue
                    for out in market.get("outcomes") or []:
                        name = str(out.get("name", "")).lower()
                        price = float(out.get("price") or 0)
                        if name == str(ev.get("home_team", "")).lower():
                            best["home"] = max(best["home"], price)
                        elif name == str(ev.get("away_team", "")).lower():
                            best["away"] = max(best["away"], price)
                        elif name == "draw":
                            best["draw"] = max(best["draw"], price)
            odds3 = [best["home"], best["draw"], best["away"]]
            if sum(1 for o in odds3 if o > 1.0) < 2:
                continue
            rows.append({
                "start": str(ev.get("commence_time", ""))[:16].replace("T", " "),
                "home": ev.get("home_team", "?"), "away": ev.get("away_team", "?"),
                "odds": odds3, "league": title,
            })
    rows.sort(key=lambda r: r["start"])
    return rows
