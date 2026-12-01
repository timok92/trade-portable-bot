# -*- coding: utf-8 -*-
"""MOEX ISS: свечи. Правильный эндпоинт, пагинация, троттлинг, SSL с пометкой."""
from __future__ import annotations
import json
import ssl
import time
import urllib.error
import urllib.parse
import urllib.request

BASE = "https://iss.moex.com/iss"
PAGE = 500
_unverified_warned = False


def _get(url: str, timeout: float = 20) -> dict:
    global _unverified_warned
    try:
        with urllib.request.urlopen(url, timeout=timeout) as resp:
            return json.loads(resp.read().decode("utf-8"))
    except urllib.error.URLError as exc:
        if "CERTIFICATE" not in str(exc).upper():
            raise
        if not _unverified_warned:
            print("[SSL] сертификат ISS не проверен: повтор без проверки (пометка)")
            _unverified_warned = True
        ctx = ssl._create_unverified_context()
        with urllib.request.urlopen(url, timeout=timeout, context=ctx) as resp:
            return json.loads(resp.read().decode("utf-8"))


def candles_url(ticker: str, start: str, end: str, interval: int = 24, board: str = "TQBR") -> str:
    return (f"{BASE}/engines/stock/markets/shares/boards/{board}/securities/"
            f"{urllib.parse.quote(ticker)}/candles.json")


def fetch_candles(ticker: str, start: str, end: str, interval: int = 24,
                  board: str = "TQBR", throttle: float = 0.2) -> list[dict]:
    rows: list[dict] = []
    offset = 0
    while True:
        query = urllib.parse.urlencode({"from": start, "till": end,
                                        "interval": interval, "start": offset})
        data = _get(f"{candles_url(ticker, start, end, interval, board)}?{query}")
        block = data.get("candles") or {}
        cols = block.get("columns") or []
        chunk = block.get("data") or []
        for rec in chunk:
            row = dict(zip(cols, rec))
            rows.append({"date": row.get("begin"), "ticker": ticker,
                         "figi": "", "source": "moex_iss",
                         "open": row.get("open"), "high": row.get("high"),
                         "low": row.get("low"), "close": row.get("close"),
                         "volume": row.get("volume"), "turnover": row.get("value")})
        if len(chunk) < PAGE:
            break
        offset += PAGE
        time.sleep(throttle)
    return rows
