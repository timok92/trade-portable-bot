# -*- coding: utf-8 -*-
"""Курсы ЦБ РФ: бесплатный XML, без ключа. Нужен там, где ISS не даёт свечи.

Причина: EUR/RUB на MOEX не торгуется (санкционные ограничения), ISS отдаёт 0 строк
по всем вариантам SECID (проверено 02.12.2026). Официальный курс ЦБ доступен одним
запросом на весь диапазон — это честная дневная серия, но без объёма и без интрадей.
"""
from __future__ import annotations
import urllib.request
from datetime import date, datetime, timedelta, timezone
from xml.etree import ElementTree as ET

BASE = "https://www.cbr.ru/scripts/XML_dynamic.asp"
UA = {"User-Agent": "trade-portable/0.2"}
# VAL_NM_RQ — внутренние коды ЦБ
CODES = {"EUR": "R01239", "USD": "R01238", "CNY": "R01375", "GBP": "R01035",
         "JPY": "R01820", "CHF": "R01775", "TRY": "R01700", "KZT": "R01335"}
SYMBOL_MAP = {"EUR_RUB__TOM": "EUR", "EUR_RUB__TOD": "EUR", "EUR000TODTOM": "EUR",
              "USD000UTSTOM": "USD", "CNYRUB_TOM": "CNY", "CNY000000TOD": "CNY"}


def _get(url: str, timeout: float = 20.0) -> bytes:
    req = urllib.request.Request(url, headers=UA)
    with urllib.request.urlopen(req, timeout=timeout) as r:
        return r.read()


def daily(code: str, days: int = 400) -> list[dict]:
    """Дневные значения валюты к рублю: [{time, open, high, low, close, volume}]."""
    val = CODES.get(code.upper())
    if not val:
        return []
    till = date.today()
    since = till - timedelta(days=days)
    url = (f"{BASE}?date_req1={since.strftime('%d/%m/%Y')}"
           f"&date_req2={till.strftime('%d/%m/%Y')}&VAL_NM_RQ={val}")
    try:
        root = ET.fromstring(_get(url))
    except (OSError, ET.ParseError):
        return []
    out = []
    for rec in root.findall("Record"):
        raw_date, raw_value = rec.get("Date", ""), rec.findtext("Value", "")
        try:
            day = datetime.strptime(raw_date, "%d.%m.%Y").date()
            value = float(raw_value.replace(",", "."))
        except (ValueError, AttributeError):
            continue
        stamp = int(datetime(day.year, day.month, day.day,
                             tzinfo=timezone(timedelta(hours=3))).timestamp())
        out.append({"time": stamp, "open": value, "high": value, "low": value,
                    "close": value, "volume": 0})
    return out


def for_symbol(symbol: str, days: int = 400) -> list[dict]:
    code = SYMBOL_MAP.get(symbol.upper())
    if not code:
        if symbol.upper().startswith("EUR"):
            code = "EUR"
        elif symbol.upper().startswith("USD"):
            code = "USD"
        elif symbol.upper().startswith("CNY"):
            code = "CNY"
    return daily(code, days) if code else []
