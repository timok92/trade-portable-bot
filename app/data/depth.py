# -*- coding: utf-8 -*-
"""Стакан (DOM) из бесплатного источника. Для акций MOEX стакан закрыт (подписка).

Проверено 02.12.2026: Binance 451 (юридический блок), Bybit 403, MOEX ISS orderbook
отдаёт HTML входа, а не данные. Kraken/OKX/KuCoin/Coinbase отдают публичный стакан
без ключа. Берём Kraken как один источник — меньше расхождений, и он же годится как
эталон для сверки.
"""
from __future__ import annotations
import json
import ssl
import urllib.error
import urllib.request
from datetime import datetime, timezone

UA = {"User-Agent": "trade-portable/0.2"}


class DepthError(RuntimeError):
    pass


def _get(url: str, timeout: float = 10.0) -> dict:
    try:
        with urllib.request.urlopen(urllib.request.Request(url, headers=UA), timeout=timeout) as r:
            return json.loads(r.read())
    except ssl.SSLError:
        ctx = ssl._create_unverified_context()
        with urllib.request.urlopen(urllib.request.Request(url, headers=UA), timeout=timeout,
                                    context=ctx) as r:
            return json.loads(r.read())


def kraken(pair: str = "XBTUSD", count: int = 10, timeout: float = 10.0) -> dict:
    data = _get(f"https://api.kraken.com/0/public/Depth?pair={pair}&count={count}", timeout)
    if data.get("error"):
        raise DepthError("kraken: " + "; ".join(data["error"])[:120])
    result = data.get("result") or {}
    if not result:
        raise DepthError("kraken: пустой ответ")
    key = next(iter(result))
    book = result[key]
    bids = [(float(p), float(v)) for p, v, *_ in book.get("bids", [])]
    asks = [(float(p), float(v)) for p, v, *_ in book.get("asks", [])]
    return normalize(pair, bids, asks, "kraken")


def normalize(pair: str, bids: list, asks: list, source: str) -> dict:
    best_bid = max((p for p, _ in bids), default=0.0)
    best_ask = min((p for p, _ in asks), default=0.0)
    spread = round(best_ask - best_bid, 8) if best_bid and best_ask else 0.0
    mid = round((best_ask + best_bid) / 2, 8) if best_bid and best_ask else 0.0
    return {"pair": pair, "source": source, "bids": bids, "asks": asks,
            "best_bid": best_bid, "best_ask": best_ask, "spread": spread, "mid": mid,
            "spread_bp": round(spread / mid * 10000, 2) if mid else 0.0,
            "ts": datetime.now(timezone.utc).isoformat(timespec="seconds")}


def fetch(pair: str = "XBTUSD", count: int = 10) -> dict:
    if pair.upper().startswith(("SBER", "GAZP", "LKOH", "MTSS", "MGNT")):
        raise DepthError("стакан MOEX закрыт без подписки ALGOPACK — бесплатного источника нет")
    return kraken(pair, count)


def imbalance(book: dict) -> float:
    """Перевес объёма: (bid−ask)/(bid+ask) по топ-уровням. 0 — баланс."""
    b = sum(v for _, v in book["bids"]) or 0.0
    a = sum(v for _, v in book["asks"]) or 0.0
    return round((b - a) / (b + a), 4) if (a + b) else 0.0


def ohlc(pair: str = "XBTUSD", interval: int = 60, count: int = 72) -> list[tuple[str, float]]:
    """Свечи с публичного API биржи (Kraken), без ключа. Возвращает [(utc, close)]."""
    from datetime import datetime as _dt, timezone as _tz
    data = _get(f"https://api.kraken.com/0/public/OHLC?pair={pair}&interval={interval}")
    if data.get("error"):
        raise DepthError("ohlc: " + "; ".join(data["error"])[:100])
    result = data.get("result") or {}
    key = next((k for k in result if k != "last"), None)
    if not key:
        raise DepthError("ohlc: пустой ответ")
    rows = result[key][-count:]
    return [(_dt.fromtimestamp(int(r[0]), _tz.utc).isoformat(timespec="minutes"), float(r[4]))
            for r in rows]


def ohlc_rows(pair: str = "XBTUSD", interval: int = 60, count: int = 96) -> list[dict]:
    """Свечи объектами для графика: time — секунды UTC (формат lightweight-charts)."""
    data = _get(f"https://api.kraken.com/0/public/OHLC?pair={pair}&interval={interval}")
    if data.get("error"):
        raise DepthError("ohlc: " + "; ".join(data["error"])[:100])
    result = data.get("result") or {}
    key = next((k for k in result if k != "last"), None)
    if not key:
        raise DepthError("ohlc: пустой ответ")
    return [{"time": int(r[0]), "open": float(r[1]), "high": float(r[2]),
             "low": float(r[3]), "close": float(r[4])} for r in result[key][-count:]]
