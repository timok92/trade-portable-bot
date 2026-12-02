# -*- coding: utf-8 -*-
"""OKX публичные данные: свечи и тикеры без ключа. Проверено 02.12.2026 — 200.

Бинанс отвечает 451, Bybit 403 (проверено), поэтому из крупных бесплатных крипто-бирж
остаются OKX и Kraken: Kraken — стакан, OKX — свечи и тикеры.
"""
from __future__ import annotations
import json
import urllib.request
from datetime import datetime, timezone

BASE = "https://www.okx.com/api/v5"
UA = {"User-Agent": "trade-portable/0.2"}


def _get(path: str, timeout: float = 12.0) -> list:
    req = urllib.request.Request(BASE + path, headers=UA)
    with urllib.request.urlopen(req, timeout=timeout) as r:
        data = json.loads(r.read())
    if str(data.get("code")) != "0":
        raise RuntimeError(f"okx: {data.get('msg') or data.get('code')}")
    return data.get("data") or []


def candles(symbol: str = "BTC-USDT", bar: str = "1m", limit: int = 200) -> list[dict]:
    rows = _get(f"/market/candles?instId={symbol}&bar={bar}&limit={limit}")
    out = []
    for r in rows:
        try:
            out.append({"time": int(int(r[0]) // 1000), "open": float(r[1]),
                        "high": float(r[2]), "low": float(r[3]), "close": float(r[4])})
        except (ValueError, IndexError):
            continue
    return sorted(out, key=lambda x: x["time"])


def last_prices(symbols: list[str]) -> dict[str, float]:
    rows = _get("/market/tickers?instType=SPOT")
    wanted = {s.upper(): None for s in symbols}
    for r in rows:
        inst = (r.get("instId") or "").upper()
        if inst in wanted:
            try:
                wanted[inst] = float(r["last"])
            except (KeyError, ValueError):
                pass
    return {k: v for k, v in wanted.items() if v is not None}
