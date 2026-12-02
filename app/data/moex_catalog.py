# -*- coding: utf-8 -*-
"""Каталог реальных инструментов MOEX: акции, валюта, индексы, фьючерсы.

Источник — официальный ISS (бесплатно), имена — русские из SHORTNAME.
Кэш 12 часов в data/instruments.json: список меняется редко, а лимит ISS — 10 запросов/с.
"""
from __future__ import annotations
import json
import time
from pathlib import Path

from app.data import tape

ROOT = Path(__file__).resolve().parents[2]
CACHE = ROOT / "data" / "instruments.json"
TTL = 12 * 3600
ISS = "https://iss.moex.com/iss"
KEEP_INDEX = ("IMOEX", "RTSI", "MOEXBC", "MOEXOG", "MOEXFN", "MOEXMM", "MOEXIT", "MOEXCN")


def _rows(url: str) -> list[dict]:
    data = tape._get(url)
    block = data.get("securities") or {}
    cols = block.get("columns") or []
    out = []
    for row in block.get("data") or []:
        out.append({c: row[i] for i, c in enumerate(cols) if i < len(row)})
    return out


def _stocks() -> list[dict]:
    rows = _rows(f"{ISS}/engines/stock/markets/shares/boards/TQBR/securities.json?iss.meta=off")
    return [{"symbol": r.get("SECID"), "name": r.get("SHORTNAME") or r.get("SECID"),
             "market": "stock", "board": "TQBR"} for r in rows if r.get("SECID")]


def _currency() -> list[dict]:
    rows = _rows(f"{ISS}/engines/currency/markets/selt/securities.json?iss.meta=off")
    out = []
    for r in rows:
        sid = str(r.get("SECID") or "")
        main = sid.startswith(("USD", "EUR", "CNY", "GBP", "CHF", "JPY", "HKD",
                               "TRY", "INR", "KZT", "BYN", "AMD", "AED"))
        if not (sid.endswith(("TOM", "TOD")) and ("RUB" in sid or main)):
            continue
        if r.get("BOARDID") not in ("CETS", None) and r.get("BOARDID") != "CETS":
            continue
        out.append({"symbol": sid, "name": r.get("SHORTNAME") or sid, "market": "currency",
                    "board": r.get("BOARDID") or "CETS"})
    return out


def _index() -> list[dict]:
    rows = _rows(f"{ISS}/engines/stock/markets/index/securities.json?iss.meta=off")
    out = []
    for r in rows:
        sid = str(r.get("SECID") or "")
        if sid in KEEP_INDEX:
            out.append({"symbol": sid, "name": r.get("SHORTNAME") or sid, "market": "index",
                        "board": r.get("BOARDID") or "SNDX"})
    return out


def _futures() -> list[dict]:
    rows = _rows(f"{ISS}/engines/futures/markets/forts/securities.json?iss.meta=off")
    keep = []
    for r in rows:
        sid = str(r.get("SECID") or "")
        if sid[:2] in ("Si", "RT", "BR", "NG", "GD", "MX", "SR"):
            keep.append({"symbol": sid, "name": r.get("SHORTNAME") or sid, "market": "futures",
                         "board": "RFUD"})
    keep.sort(key=lambda x: x["symbol"])
    return keep[:14]


def build(force: bool = False) -> dict:
    if not force and CACHE.exists() and time.time() - CACHE.stat().st_mtime < TTL:
        try:
            return json.loads(CACHE.read_text(encoding="utf-8"))
        except json.JSONDecodeError:
            pass
    catalog = {"built": time.strftime("%Y-%m-%dT%H:%M:%S"),
               "stocks": _stocks(), "currency": _currency(),
               "index": _index(), "futures": _futures()}
    CACHE.parent.mkdir(parents=True, exist_ok=True)
    CACHE.write_text(json.dumps(catalog, ensure_ascii=False, indent=1), encoding="utf-8")
    return catalog


def all_items() -> list[dict]:
    data = build()
    items = []
    for key in ("stocks", "currency", "index", "futures"):
        items += data.get(key) or []
    return items


def search(query: str, limit: int = 20) -> list[dict]:
    q = (query or "").strip().lower()
    if not q:
        return []
    items = all_items()
    exact = [i for i in items if i["symbol"].lower() == q]
    starts = [i for i in items if i["symbol"].lower().startswith(q) and i not in exact]
    names = [i for i in items if q in (i.get("name") or "").lower()
             and i not in exact and i not in starts]
    return (exact + starts + names)[:limit]


def find(symbol: str) -> dict | None:
    sym = (symbol or "").lower()
    for item in all_items():
        if item["symbol"].lower() == sym:
            return item
    if "-" in symbol:
        return {"symbol": symbol, "name": symbol, "market": "crypto"}
    return None
