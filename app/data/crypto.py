# -*- coding: utf-8 -*-
"""Крипта для дашборда: публичный REST Binance, без ключа.

Один запрос на символ (24hr ticker) с кэшем 60 секунд: цена, изменение за сутки,
объём. Это витрина для списка — график и стакан по-прежнему берутся из WebSocket.
"""
from __future__ import annotations

import json
import time
import urllib.request

# api.binance.com отдаёт 451 из ряда регионов (проверено 04.12.2026) — берём зеркало
# data-api.binance.vision, оно отдаёт те же публичные данные без ключа.
BASES = ("https://data-api.binance.vision/api/v3/ticker/24hr",
         "https://api.binance.com/api/v3/ticker/24hr")
UA = {"User-Agent": "trade-portable/0.4"}
TTL = 60.0
_CACHE: dict[str, tuple[float, dict]] = {}
DEFAULT = ("BTCUSDT", "ETHUSDT", "SOLUSDT", "BNBUSDT", "XRPUSDT")


def ticker(symbol: str, timeout: float = 8.0) -> dict | None:
    sym = (symbol or "").upper()
    hit = _CACHE.get(sym)
    if hit and time.time() - hit[0] < TTL:
        return hit[1]
    raw = None
    for base in BASES:
        try:
            with urllib.request.urlopen(f"{base}?symbol={sym}", timeout=timeout) as r:
                raw = json.loads(r.read() or "{}")
            break
        except Exception:                 # noqa: BLE001 — сеть/символ/регион
            raw = None
    if not raw:
        return None
    try:
        data = {
            "symbol": sym,
            "name": {"BTCUSDT": "Биткоин", "ETHUSDT": "Эфириум", "SOLUSDT": "Solana",
                     "BNBUSDT": "BNB", "XRPUSDT": "XRP"}.get(sym, sym),
            "price": float(raw.get("lastPrice") or 0),
            "change": float(raw.get("priceChangePercent") or 0),
            "volume": float(raw.get("quoteVolume") or 0),
            "market": "crypto",
        }
    except (TypeError, ValueError):
        return None
    _CACHE[sym] = (time.time(), data)
    return data


def tickers(symbols: tuple[str, ...] = DEFAULT) -> list[dict]:
    out = []
    for sym in symbols:
        row = ticker(sym)
        if row and row["price"] > 0:
            out.append(row)
    return out
