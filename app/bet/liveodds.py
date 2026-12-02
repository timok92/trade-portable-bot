# -*- coding: utf-8 -*-
"""Живые кэфы без ключа: гостевой JSON Pinnacle (тот же, что отдаёт их сайт).

Проверено 02.12.2026: /sports, /matchups, /markets/straight — 200. Цены встроены в
markets/straight (американский формат), имена — в matchups. Фильтр: period=0 и
key «s;0;m» (moneyline, основное время). Кэш 60 с, чтобы не долбить чужой сервер.
"""
from __future__ import annotations
import json
import time
import urllib.request

BASE = "https://guest.api.arcadia.pinnacle.com/0.1"
SPORT_FOOTBALL = 29
UA = {"User-Agent": "Mozilla/5.0", "Accept": "application/json"}
CACHE: dict[str, tuple[float, object]] = {}
TTL = 60.0
DISK_TTL = 600.0
CACHE_DIR = None


def _disk_path(path: str):
    from pathlib import Path
    folder = Path(CACHE_DIR) if CACHE_DIR else Path(__file__).resolve().parents[2] / "data" / "cache"
    folder.mkdir(parents=True, exist_ok=True)
    return folder / (path.strip("/").replace("/", "_") + ".json")


def _get(path: str, timeout: float = 15.0):
    hit = CACHE.get(path)
    if hit and time.time() - hit[0] < TTL:
        return hit[1]
    disk = _disk_path(path)
    if disk.exists() and time.time() - disk.stat().st_mtime < DISK_TTL:
        data = json.loads(disk.read_text(encoding="utf-8"))
        CACHE[path] = (time.time(), data)
        return data
    req = urllib.request.Request(BASE + path, headers=UA)
    with urllib.request.urlopen(req, timeout=timeout) as r:
        data = json.loads(r.read())
    CACHE[path] = (time.time(), data)
    try:
        _disk_path(path).write_text(json.dumps(data), encoding="utf-8")
    except OSError:
        pass
    return data


def american_to_decimal(price: int | float) -> float:
    price = float(price)
    if price > 0:
        return round(1 + price / 100.0, 3)
    if price < 0:
        return round(1 + 100.0 / abs(price), 3)
    return 0.0


def _names(matchup: dict) -> tuple[str, str]:
    parts = matchup.get("participants") or []
    home = next((p.get("name") for p in parts if p.get("alignment") == "home"), "")
    away = next((p.get("name") for p in parts if p.get("alignment") == "away"), "")
    return home or "?", away or "?"


def live_moneyline(limit: int = 8, sport: int = SPORT_FOOTBALL) -> list[dict]:
    """Возвращает ближайшие матчи с десятичными кэфами 1/X/2 (если они есть)."""
    matchups = {m["id"]: m for m in _get(f"/sports/{sport}/matchups")}
    markets = [m for m in _get(f"/sports/{sport}/markets/straight")
               if m.get("period") == 0 and str(m.get("key", "")).startswith("s;0;m")]
    rows = []
    for m in markets:
        mu = matchups.get(m.get("matchupId"))
        if not mu or mu.get("type") != "matchup":
            continue
        # Pinnacle отдаёт цены в произвольном порядке, исход задаётся полем designation.
        # Раньше брали prices[:3] как есть — 1/X/2 были перепутаны (проверено 03.12.2026).
        by_des = {str(p.get("designation") or ""): p.get("price")
                  for p in (m.get("prices") or [])}
        ordered = [by_des.get("home"), by_des.get("draw"), by_des.get("away")]
        if any(v is None for v in ordered):
            ordered = [p.get("price") for p in (m.get("prices") or [])][:3]
        prices = [v for v in ordered if v]
        if len(prices) < 2:
            continue
        home, away = _names(mu)
        rows.append({"start": (mu.get("startTime") or "")[:16], "home": home, "away": away,
                     "odds": [american_to_decimal(p) for p in prices[:3]],
                     "league": (mu.get("league") or {}).get("name", "")})
        if len(rows) >= limit:
            break
    return rows
