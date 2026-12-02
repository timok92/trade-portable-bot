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

BASE = "https://api.the-odds-api.com/v4"
UA = {"User-Agent": "trade-portable/0.3"}


def key() -> str:
    return (os.environ.get("ODDS_API_KEY") or "").strip()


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
