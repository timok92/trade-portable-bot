# -*- coding: utf-8 -*-
"""Карточка актива: что это за бумага, история цены, новости.

Данные: MOEX ISS `/iss/securities/<SECID>.json` (описание эмитента и выпуска, без ключа),
свечи — своим загрузчиком (`app/ui/chartview.bars`). Кэш описания — 12 часов.
Никаких выдуманных «справедливых цен»: только факты из ISS и статистика по свечам.
"""
from __future__ import annotations

import json
import ssl
import time
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
CACHE_DIR = ROOT / "data" / "cache"
ISS = "https://iss.moex.com/iss/securities/{sym}.json?iss.meta=off&iss.only=description"
UA = {"User-Agent": "trade-portable/0.3"}
TTL = 12 * 3600

WANTED = {
    "NAME": "Название", "SHORTNAME": "Короткое имя", "ISIN": "ISIN",
    "ISSUESIZE": "Объём выпуска, шт", "ISSUEDATE": "Дата выпуска",
    "LISTLEVEL": "Уровень листинга", "TYPENAME": "Тип бумаги",
    "SECTYPE": "Категория", "REGISTRYNUMBER": "Рег. номер",
    "ISSUECAPITALIZATION": "Капитализация выпуска", "COUPONPERCENT": "Купон, %",
}


def description(symbol: str, timeout: float = 12.0) -> dict:
    """Поля описания из ISS. Если ISS молчит — пустой словарь (честно, без догадок)."""
    sym = (symbol or "").upper().strip()
    if not sym:
        return {}
    CACHE_DIR.mkdir(parents=True, exist_ok=True)
    cache = CACHE_DIR / f"iss_desc_{sym}.json"
    if cache.exists() and time.time() - cache.stat().st_mtime < TTL:
        try:
            return json.loads(cache.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError):
            pass
    ctx = ssl.create_default_context()
    ctx.check_hostname = False
    ctx.verify_mode = ssl.CERT_NONE          # у ISS бывает неполная цепочка (проверено 02.12.2026)
    try:
        req = urllib.request.Request(ISS.format(sym=sym), headers=UA)
        with urllib.request.urlopen(req, timeout=timeout, context=ctx) as r:
            raw = json.loads(r.read() or "{}")
    except Exception:                         # noqa: BLE001 — сеть/ISS
        return {}
    cols = raw.get("description", {}).get("columns") or []
    data = raw.get("description", {}).get("data") or []
    if "name" not in cols or "value" not in cols:
        return {}
    i_name, i_value = cols.index("name"), cols.index("value")
    out = {}
    for row in data:
        key = str(row[i_name]).upper()
        if key in WANTED:
            out[key] = str(row[i_value])
    if not out:
        return {}
    try:
        cache.write_text(json.dumps(out, ensure_ascii=False), encoding="utf-8")
    except OSError:
        pass
    return out


def labeled(desc: dict) -> list[tuple[str, str]]:
    """Пары «человеческое название → значение» в стабильном порядке."""
    return [(WANTED[k], desc[k]) for k in WANTED if k in desc]


def history(symbol: str, days: int = 250) -> dict:
    """Статистика по дневным свечам: изменение за 1/3/12 мес, максимум/минимум, объём."""
    from app.ui import chartview
    try:
        rows = chartview.bars(symbol, "1D", days)
    except Exception:                     # noqa: BLE001
        return {"bars": 0}
    if not rows:
        return {"bars": 0}
    close = [r["close"] for r in rows]
    last = close[-1]

    def change(n: int) -> float | None:
        if len(close) <= n:
            return None
        base = close[-1 - n]
        return round((last / base - 1) * 100, 2) if base else None

    vols = [r.get("volume") or 0 for r in rows[-20:]]
    return {
        "bars": len(rows),
        "last": round(last, 2),
        "change_1m": change(21),
        "change_3m": change(63),
        "change_1y": change(250),
        "high": round(max(r["high"] for r in rows), 2),
        "low": round(min(r["low"] for r in rows), 2),
        "avg_volume_20": round(sum(vols) / len(vols)) if vols else 0,
        "first_date": rows[0].get("time"),
        "last_date": rows[-1].get("time"),
    }
