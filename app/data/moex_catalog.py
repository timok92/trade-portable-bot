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
             "market": "stock", "board": "TQBR", "lot": r.get("LOTSIZE") or 1,
             "currency": r.get("CURRENCYID") or "RUB"} for r in rows if r.get("SECID")]


CUR_NAMES = {"USD": "Доллар США / рубль", "EUR": "Евро / рубль", "CNY": "Юань / рубль",
             "GBP": "Фунт / рубль", "JPY": "Иена / рубль", "CHF": "Франк / рубль",
             "TRY": "Лира / рубль", "KZT": "Тенге / рубль", "BYN": "Белорусский рубль",
             "HKD": "Гонконгский доллар / рубль", "INR": "Рупия / рубль",
             "AMD": "Драм / рубль", "AED": "Дирхам / рубль"}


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
        code = next((c for c in CUR_NAMES if sid.startswith(c)), "")
        human = CUR_NAMES.get(code, r.get("SHORTNAME") or sid)
        out.append({"symbol": sid, "name": f"{human} ({sid})", "market": "currency",
                    "board": r.get("BOARDID") or "CETS", "lot": r.get("LOTSIZE") or 1,
                    "currency": r.get("CURRENCYID") or "RUB"})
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
                         "board": "RFUD", "until": r.get("LASTTRADEDATE") or ""})
    keep.sort(key=lambda x: (x.get("until") or "9999", x["symbol"].lower()))
    return keep[:60]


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


TRANS = {"а":"a","б":"b","в":"v","г":"g","д":"d","е":"e","ё":"e","ж":"zh","з":"z",
         "и":"i","й":"y","к":"k","л":"l","м":"m","н":"n","о":"o","п":"p","р":"r",
         "с":"s","т":"t","у":"u","ф":"f","х":"h","ц":"c","ч":"ch","ш":"sh","щ":"sch",
         "ъ":"","ы":"y","ь":"","э":"e","ю":"yu","я":"ya"}


def translit(text: str) -> str:
    return "".join(TRANS.get(ch, ch) for ch in (text or "").lower())


def _score(item: dict, q: str, q_lat: str) -> int:
    sym = (item.get("symbol") or "").lower()
    name = (item.get("name") or "").lower()
    if sym == q:
        return 100
    if item.get("market") == "futures" and sym.startswith(q):
        return 95
    if sym.startswith(q):
        return 90
    if item.get("market") in ("currency", "futures") and name.startswith(q):
        return 92
    if q_lat and sym.startswith(q_lat):
        return 85
    if q and name.startswith(q):
        return 80
    if q and any(word.startswith(q) for word in name.split()):
        return 70
    if q_lat and translit(name).startswith(q_lat):
        return 65
    if q and q in name:
        return 55
    if q_lat and q_lat in translit(name):
        return 45
    if item.get("market") == "futures" and sym[:2] == q[:2] and len(q) <= 3:
        return 60
    if q and q in sym:
        return 40
    return 0


def search(query: str, limit: int = 20) -> list[dict]:
    q = (query or "").strip().lower()
    if not q:
        return []
    q_lat = translit(q)
    scored = []
    for item in all_items():
        score = _score(item, q, q_lat)
        if score:
            scored.append((score, item))
    priority = {"currency": 3, "futures": 3, "index": 2, "stock": 1, "crypto": 1}
    scored.sort(key=lambda pair: (-pair[0], -priority.get(pair[1].get("market"), 0),
                                  pair[1].get("until") or "9999", pair[1]["symbol"]))
    return [item for _, item in scored[:limit]]


def find(symbol: str) -> dict | None:
    sym = (symbol or "").lower()
    for item in all_items():
        if item["symbol"].lower() == sym:
            return item
    if "-" in symbol:
        return {"symbol": symbol, "name": symbol, "market": "crypto"}
    return None


_QUOTES: dict = {}


def quotes(ttl: float = 15.0) -> dict[str, dict]:
    """Цена и % за день одним запросом на рынок (как в списке Т-Инвестиций)."""
    import time as _time
    if _QUOTES and _time.time() - _QUOTES.get("_ts", 0) < ttl:
        return _QUOTES
    out: dict[str, dict] = {"_ts": _time.time()}
    sources = (("stock", f"{ISS}/engines/stock/markets/shares/boards/TQBR/securities.json?iss.meta=off"),
               ("currency", f"{ISS}/engines/currency/markets/selt/securities.json?iss.meta=off"),
               ("futures", f"{ISS}/engines/futures/markets/forts/securities.json?iss.meta=off"))
    for market, url in sources:
        try:
            data = tape._get(url)
        except Exception:
            continue
        sec = (data.get("securities") or {})
        s_cols = sec.get("columns") or []
        s_idx = {c: i for i, c in enumerate(s_cols)}
        prev_map = {}
        if "SECID" in s_idx and "PREVPRICE" in s_idx:
            for row in sec.get("data") or []:
                prev_map[row[s_idx["SECID"]]] = row[s_idx["PREVPRICE"]]
        md = (data.get("marketdata") or {})
        cols = md.get("columns") or []
        idx = {c: i for i, c in enumerate(cols)}
        if "SECID" not in idx or "LAST" not in idx:
            continue
        for row in md.get("data") or []:
            sid = row[idx["SECID"]]
            last = row[idx["LAST"]]
            prev = prev_map.get(sid)
            if not isinstance(last, (int, float)) or not last:
                continue
            change = ((last - prev) / prev * 100) if isinstance(prev, (int, float)) and prev else 0.0
            out[sid] = {"price": round(float(last), 4), "change": round(change, 2),
                        "market": market}
    _QUOTES.clear()
    _QUOTES.update(out)
    return out
