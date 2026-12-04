# -*- coding: utf-8 -*-
"""Календарь событий и конвертер валют — два инструмента командного центра.

Календарь: встроенный виджет TradingView (бесплатный, с атрибуцией) — единственный
доступный без ключа источник макро-событий; своё — дивиденды MOEX из ISS.
Конвертер: официальные курсы ЦБ РФ (cbr-xml-daily.ru — зеркало данных ЦБ).
"""
from __future__ import annotations

import html
import json
import time
import urllib.request

CBR_URL = "https://www.cbr-xml-daily.ru/daily_json.js"
UA = {"User-Agent": "trade-portable/0.4"}
_CBR: dict[str, tuple[float, dict]] = {}
TTL = 3600.0

CALENDAR_WIDGET = """
<iframe src="https://www.tradingview-widget.com/embed-widget/events/?locale=ru#%7B%22colorTheme%22%3A%22dark%22%2C%22isTransparent%22%3Afalse%2C%22width%22%3A%22100%25%22%2C%22height%22%3A%22600%22%2C%22importanceFilter%22%3A%220%2C1%22%7D"
  style="width:100%;height:600px;border:0;border-radius:12px" loading="lazy"
  title="Экономический календарь TradingView"></iframe>"""


def cbr_rates(timeout: float = 10.0) -> dict:
    """Курсы ЦБ: {'USD': {'value': 78.1, 'name': 'Доллар США'}, ...} + 'date'."""
    hit = _CBR.get("rates")
    if hit and time.time() - hit[0] < TTL:
        return hit[1]
    try:
        with urllib.request.urlopen(urllib.request.Request(CBR_URL, headers=UA),
                                    timeout=timeout) as r:
            raw = json.loads(r.read() or "{}")
    except Exception:                      # noqa: BLE001 — сеть
        return {}
    out = {"date": raw.get("Date", "")[:10], "rates": {"RUB": {"value": 1.0, "name": "Российский рубль"}}}
    for code, row in (raw.get("Valute") or {}).items():
        try:
            out["rates"][code] = {"value": float(row["Value"]) / float(row.get("Nominal") or 1),
                                  "name": row.get("Name", code)}
        except (KeyError, TypeError, ValueError, ZeroDivisionError):
            continue
    _CBR["rates"] = (time.time(), out)
    return out


def convert(amount: float, src: str, dst: str, rates: dict | None = None) -> float | None:
    data = rates or cbr_rates()
    table = data.get("rates") or {}
    if not table:
        return None
    src, dst = src.upper(), dst.upper()
    rub = {"RUB": 1.0}
    for code, row in table.items():
        rub[code] = float(row["value"])
    if src not in rub or dst not in rub:
        return None
    return round(float(amount) * rub[src] / rub[dst], 4)


def dividends(limit: int = 12, timeout: float = 12.0) -> list[dict]:
    """Дивиденды по популярным бумагам из ISS (бесплатно, без ключа)."""
    import ssl
    syms = ("SBER", "GAZP", "LKOH", "MTSS", "MGNT", "TATN", "ROSN", "NVTK")
    ctx = ssl.create_default_context()
    ctx.check_hostname = False
    ctx.verify_mode = ssl.CERT_NONE
    out = []
    for sym in syms:
        try:
            url = (f"https://iss.moex.com/iss/securities/{sym}/dividends.json"
                   "?iss.meta=off&iss.only=dividends")
            with urllib.request.urlopen(urllib.request.Request(url, headers=UA),
                                        timeout=timeout, context=ctx) as r:
                raw = json.loads(r.read() or "{}")
            cols = raw.get("dividends", {}).get("columns") or []
            rows = raw.get("dividends", {}).get("data") or []
            if "value" not in cols:
                continue
            i_val, i_date = cols.index("value"), cols.index("registryclosedate")
            for row in rows[-2:]:
                out.append({"symbol": sym, "value": row[i_val], "date": str(row[i_date])[:10]})
        except Exception:                  # noqa: BLE001 — сеть/нет дивидендов
            continue
    out.sort(key=lambda r: r["date"], reverse=True)
    return out[:limit]


def render_calendar(divs: list[dict]) -> str:
    rows = "".join(
        f'<tr><td style="padding:4px 8px">{html.escape(str(d["date"]))}</td>'
        f'<td style="padding:4px 8px">{html.escape(d["symbol"])}</td>'
        f'<td style="padding:4px 8px">{d["value"]}</td></tr>' for d in divs)
    div_block = ('<div class="card" style="margin-top:14px"><div class="k">Дивиденды MOEX</div>'
                 '<div class="sub">источник: ISS, выплаты по последним закрытиям реестра</div>'
                 '<table style="width:100%;border-collapse:collapse">'
                 '<tr><th align="left">дата</th><th align="left">тикер</th><th align="left">на акцию</th></tr>'
                 + (rows or '<tr><td colspan=3 class="sub">ISS не отдаёт дивиденды по публичному '
                            'эндпоинту (проверено 04.12.2026) — данные не выдумываем</td></tr>')
                 + '</table></div>')
    return ('<div class="sub">Макро-события (важность высокая и средняя) — виджет TradingView; '
            'данные внешние, требуют интернета.</div>'
            + CALENDAR_WIDGET + div_block)


def render_converter(rate: dict, amount: float, src: str, dst: str, result: float | None) -> str:
    table = rate.get("rates") or {}
    opts = "".join(f'<option value="{c}"{" selected" if c == src else ""}>{c} — {html.escape(r["name"][:28])}</option>'
                   for c, r in sorted(table.items()))
    opts2 = "".join(f'<option value="{c}"{" selected" if c == dst else ""}>{c} — {html.escape(r["name"][:28])}</option>'
                    for c, r in sorted(table.items()))
    res = f"{result:,.4f}".replace(",", " ") if result is not None else "—"
    quick = " ".join(
        f'<a class="pill" href="/converter?amount={amount}&src=RUB&dst={c}">RUB → {c}</a>'
        f'<a class="pill" href="/converter?amount={amount}&src={c}&dst=RUB">{c} → RUB</a>'
        for c in ("USD", "EUR", "CNY"))
    return (f'<div class="sub">Официальные курсы ЦБ РФ на {html.escape(rate.get("date") or "—")}</div>'
            f'<div style="display:flex;gap:6px;flex-wrap:wrap;margin-bottom:10px">{quick}</div>'
            '<form method="get" action="/converter" style="display:flex;gap:8px;flex-wrap:wrap;align-items:end">'
            f'<label class="sub">Сумма<br><input name="amount" type="number" step="0.01" value="{amount}" '
            'style="padding:8px;width:140px"></label>'
            f'<label class="sub">Из<br><select name="src" style="padding:8px">{opts}</select></label>'
            f'<label class="sub">В<br><select name="dst" style="padding:8px">{opts2}</select></label>'
            '<button style="padding:9px 16px">Пересчитать</button></form>'
            f'<div class="card" style="margin-top:12px"><div class="k">Результат</div>'
            f'<div style="font-size:26px;font-weight:700">{res} {html.escape(dst)}</div>'
            f'<div class="sub">{amount} {html.escape(src)} по курсу ЦБ</div></div>')
