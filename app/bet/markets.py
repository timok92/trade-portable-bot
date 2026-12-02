# -*- coding: utf-8 -*-
"""Прогнозные рынки Polymarket: публичное API, без ключа. Только информация."""

from __future__ import annotations
import json
import urllib.request

UA = {"User-Agent": "trade-portable/0.2"}
URL = "https://gamma-api.polymarket.com/markets?limit={limit}&active=true&closed=false"


def _get(url: str, timeout: float = 12.0):
    with urllib.request.urlopen(urllib.request.Request(url, headers=UA), timeout=timeout) as r:
        return json.loads(r.read())


def fetch(limit: int = 5, timeout: float = 12.0) -> list[dict]:
    raw = _get(URL.format(limit=limit), timeout)
    out = []
    for m in raw[:limit]:
        prices = m.get("outcomePrices")
        try:
            yes = float(json.loads(prices)[0]) if isinstance(prices, str) else None
        except (ValueError, IndexError, TypeError):
            yes = None
        out.append({"question": m.get("question", ""), "yes": yes,
                    "volume": m.get("volume"), "slug": m.get("slug", "")})
    return out
