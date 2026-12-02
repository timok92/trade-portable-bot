# -*- coding: utf-8 -*-
"""Лента сделок MOEX — бесплатная замена закрытому стакану.

Проверено 02.12.2026: `iss.moex.com/.../trades.json` отдаёт JSON без ключа,
а `orderbook.json` — HTML-страницу входа (нужна подписка ALGOPACK). Поэтому для акций
показываем ленту, профиль объёма по ценам и перевес покупок/продаж — это реальные данные,
а не рисунок «стакана».
"""
from __future__ import annotations
import json
import time
import ssl
import urllib.error
import urllib.request

BASE = "https://iss.moex.com/iss/engines/stock/markets/shares/boards"
UA = {"User-Agent": "trade-portable/0.2"}
FIELDS = ("TRADETIME", "PRICE", "QUANTITY", "BUYSELL")


_CACHE: dict[str, tuple[float, dict]] = {}
_LAST = [0.0]


def _get(url: str, timeout: float = 15.0) -> dict:
    """ISS: лимит 10 запросов/с. Кэш 15 с + пауза между вызовами + один повтор."""
    hit = _CACHE.get(url)
    if hit and time.time() - hit[0] < 15:
        return hit[1]
    wait = 0.12 - (time.time() - _LAST[0])
    if wait > 0:
        time.sleep(wait)
    req = urllib.request.Request(url, headers=UA)
    ctx = ssl._create_unverified_context()
    last_err = None
    for attempt in (1, 2):
        try:
            _LAST[0] = time.time()
            with urllib.request.urlopen(req, timeout=timeout, context=ctx) as r:
                data = json.loads(r.read())
            _CACHE[url] = (time.time(), data)
            return data
        except Exception as exc:                  # сеть/лимит/сертификат — пауза и повтор
            last_err = exc
            time.sleep(1.2 * attempt)
    raise last_err


def trades(ticker: str, board: str = "TQBR", limit: int = 100) -> list[dict]:
    data = _get(f"{BASE}/{board}/securities/{ticker}/trades.json?iss.meta=off&limit={limit}")
    block = data.get("trades") or {}
    cols = block.get("columns") or []
    rows = block.get("data") or []
    idx = {name: cols.index(name) for name in FIELDS if name in cols}
    if "PRICE" not in idx or "QUANTITY" not in idx:
        return []
    out = []
    for row in rows[-limit:]:
        try:
            out.append({"time": row[idx.get("TRADETIME", 0)] if "TRADETIME" in idx else "",
                        "price": float(row[idx["PRICE"]]),
                        "qty": float(row[idx["QUANTITY"]]),
                        "side": (row[idx.get("BUYSELL", -1)]
                                 if "BUYSELL" in idx else "") or ""})
        except (TypeError, ValueError):
            continue
    return out


def stats(rows: list[dict], buckets: int = 6) -> dict:
    if not rows:
        return {"n": 0, "last": None, "buy": 0.0, "sell": 0.0, "imbalance": 0.0,
                "profile": []}
    buy = sum(r["qty"] for r in rows if r["side"].upper().startswith("B"))
    sell = sum(r["qty"] for r in rows if r["side"].upper().startswith("S"))
    total = buy + sell
    prices = [r["price"] for r in rows]
    step = (max(prices) - min(prices)) / buckets if len(set(prices)) > 1 else 0.0
    prof: dict[float, float] = {}
    for r in rows:
        level = round((r["price"] - min(prices)) / step) if step else 0
        price_key = round(min(prices) + level * step, 4)
        prof[price_key] = round(prof.get(price_key, 0.0) + r["qty"], 2)
    top = sorted(prof.items(), key=lambda kv: -kv[1])[:buckets]
    return {"n": len(rows), "last": prices[-1], "buy": round(buy, 2), "sell": round(sell, 2),
            "imbalance": round((buy - sell) / total, 3) if total else 0.0,
            "profile": top}


def iss_candles(secid: str, engine: str = "stock", market: str = "shares",
                board: str = "TQBR", interval: str = "1", limit: int = 300) -> list[dict]:
    """Свечи ISS для акций и фьючерсов. У FORTS нет boards-сегмента — путь другой."""
    from datetime import datetime, timedelta, timezone
    horizon = {"1": 6, "10": 12, "60": 120, "24": 420}.get(str(interval), 12)
    today = (datetime.now(timezone.utc) + timedelta(hours=3)).date()
    prefix = f"https://iss.moex.com/iss/engines/{engine}/markets/{market}"
    if engine != "futures" and board:
        prefix += f"/boards/{board}"
    # Один запрос сразу с нужной глубиной: иначе дневной интервал отдаёт единственный бар «сегодня»
    starts = [today - timedelta(days=horizon), today - timedelta(days=2 * horizon)]
    for start_day in starts:
        data = _get(f"{prefix}/securities/{secid}/candles.json?iss.meta=off"
                    f"&interval={interval}&from={start_day.isoformat()}")
        rows = (data.get("candles") or {}).get("data") or []
        if not rows:
            continue
        out = []
        for r in rows[-limit:]:
            try:
                begin = datetime.strptime(r[6], "%Y-%m-%d %H:%M:%S")
            except (ValueError, IndexError):
                continue
            stamp = int(begin.replace(tzinfo=timezone(timedelta(hours=3))).timestamp())
            vol = float(r[5]) if len(r) > 5 and isinstance(r[5], (int, float)) else 0.0
            out.append({"time": stamp, "open": float(r[0]), "high": float(r[2]),
                        "low": float(r[3]), "close": float(r[1]), "volume": vol})
        return out
    return []


def candles(ticker: str, interval: str = "1", board: str = "TQBR",
            limit: int = 300) -> list[dict]:
    """Акции MOEX (TQBR) — тонкая обёртка над iss_candles."""
    return iss_candles(ticker, "stock", "shares", board, interval, limit)


def futures(ticker: str, interval: str = "1", limit: int = 300) -> list[dict]:
    """Фьючерсы FORTS (Si, RTS…): бесплатные минутные свечи ISS."""
    return iss_candles(ticker, "futures", "forts", "RFUD", interval, limit)
