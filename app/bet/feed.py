# -*- coding: utf-8 -*-
"""События, счёт и трансляции — TheSportsDB, бесплатный тестовый ключ «123».

Проверено живьём 03.12.2026:
  * `eventsday.php?d=YYYY-MM-DD&s=Soccer` → 200, события дня с временем, лигой и стадионом;
  * `livescore.php?s=Soccer` → 200, идущие матчи со счётом и статусом;
  * старый ключ «3» отключён владельцем сервиса (403), новый тестовый — «123».

Кэш на диске 10 минут: чужой сервер не долбим, страница открывается мгновенно.
"""
from __future__ import annotations

import json
import time
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
CACHE_DIR = ROOT / "data" / "cache"
BASE = "https://www.thesportsdb.com/api/v1/json"
KEY = "123"                      # публичный тестовый ключ; премиум-ключ подставляется сюда же
UA = {"User-Agent": "trade-portable/0.3"}
TTL = 600.0


def _get(path: str, timeout: float = 15.0, key: str | None = None) -> dict:
    """GET с дисковым кэшем на TTL секунд. Сеть — только когда кэш устарел."""
    CACHE_DIR.mkdir(parents=True, exist_ok=True)
    k = key or KEY
    name = path.strip("/").replace("/", "_").replace("?", "_").replace("&", "_").replace("=", "-")
    cache = CACHE_DIR / f"tsdb_{name}.json"
    if cache.exists() and time.time() - cache.stat().st_mtime < TTL:
        try:
            return json.loads(cache.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError):
            pass
    url = f"{BASE}/{k}/{path.lstrip('/')}"
    with urllib.request.urlopen(urllib.request.Request(url, headers=UA), timeout=timeout) as r:
        data = json.loads(r.read() or "{}")
    try:
        cache.write_text(json.dumps(data), encoding="utf-8")
    except OSError:
        pass
    return data


def events(date: str | None = None, sport: str = "Soccer", timeout: float = 15.0) -> list[dict]:
    """События на дату (по умолчанию сегодня): время, лига, коман­ды, стадион, трансляция."""
    day = date or time.strftime("%Y-%m-%d")
    raw = _get(f"eventsday.php?d={day}&s={sport}", timeout=timeout)
    out = []
    for e in (raw.get("events") or []):
        out.append({
            "id": e.get("idEvent") or "",
            "start": (e.get("strTimestamp") or e.get("dateEvent") or "")[:16].replace("T", " "),
            "league": (e.get("strLeague") or "").strip(),
            "home": (e.get("strHomeTeam") or e.get("strEvent") or "?").strip(),
            "away": (e.get("strAwayTeam") or "").strip(),
            "venue": (e.get("strVenue") or "").strip(),
            "tv": (e.get("strTVStation") or "").strip(),
            "status": (e.get("strStatus") or "").strip(),
        })
    out.sort(key=lambda x: x["start"])
    return out


def livescore(sport: str = "Soccer", timeout: float = 15.0) -> list[dict]:
    """Идущие матчи: счёт и статус. Пусто — значит сейчас никто не играет (это факт, не ошибка)."""
    raw = _get(f"livescore.php?s={sport}", timeout=timeout)
    rows = []
    for e in (raw.get("livescore") or []):
        rows.append({
            "id": e.get("idLiveScore") or e.get("idEvent") or "",
            "league": (e.get("strLeague") or "").strip(),
            "home": (e.get("strHomeTeam") or "").strip(),
            "away": (e.get("strAwayTeam") or "").strip(),
            "score": f'{e.get("intHomeScore") or 0}:{e.get("intAwayScore") or 0}',
            "status": (e.get("strStatus") or "").strip(),
            "time": (e.get("strEventTime") or "").strip(),
        })
    return rows


# Топ-лиги: по ним фильтр «только главное», чтобы не листать экзотику.
TOP_LEAGUES = (
    "Serie A", "Premier League", "La Liga", "Bundesliga", "Ligue 1",
    "Champions League", "Europa League", "Conference League",
    "Российская Премьер-Лига", "UEFA Nations League", "World Cup",
)


def is_top(league: str) -> bool:
    low = (league or "").lower()
    return any(t.lower() in low for t in TOP_LEAGUES)
