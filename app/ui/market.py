# -*- coding: utf-8 -*-
"""Дашборд рынка: табы рынков, карточки с спарклайнами, кнопки «Купить/Продать».

Один экран вместо трёх приложений: список → график → сделка.
Данные только настоящие: MOEX ISS (акции/валюта/фьючерсы/индексы), Binance (крипта).
Спарклайны строятся из свечей (кэш на сервере), а не рисуются «на глаз».
"""
from __future__ import annotations

import html

TABS = [
    ("popular", "Популярное"), ("stocks", "Акции"), ("crypto", "Крипта"),
    ("currency", "Валюта"), ("futures", "Фьючерсы"), ("indexes", "Индексы"),
]
POPULAR = ("SBER", "GAZP", "LKOH", "MTSS", "MGNT", "IMOEX", "RTSI",
           "BTCUSDT", "ETHUSDT", "SOLUSDT")


def _pct_color(change: float) -> str:
    return "var(--green)" if change >= 0 else "var(--red)"


def _fmt(value: float | None, digits: int = 2) -> str:
    if value is None:
        return "—"
    text = f"{value:,.{digits}f}".replace(",", " ")
    return text


FLAGS = {"USD": "🇺🇸", "EUR": "🇪🇺", "CNY": "🇨🇳", "GBP": "🇬🇧", "JPY": "🇯🇵",
         "RUB": "🇷🇺", "CHF": "🇨🇭", "TRY": "🇹🇷", "KZT": "🇰🇿", "BYN": "🇧🇾"}


def _icon(row: dict) -> str:
    """Флаг для валютных пар, буква — для остальных (внешние логотипы не тянем)."""
    sym = str(row.get("symbol", "")).upper()
    if str(row.get("market")) == "currency" or sym.endswith("RUB_TOM"):
        for code, flag in FLAGS.items():
            if sym.startswith(code):
                return flag
        return FLAGS["RUB"]
    return sym[:1] or "?"


def _card(row: dict) -> str:
    sym = html.escape(row.get("symbol", ""))
    name = html.escape(row.get("name", ""))
    price = _fmt(row.get("price"))
    change = float(row.get("change") or 0)
    color = _pct_color(change)
    letter = html.escape(_icon(row))
    return (
        f'<div class="mcard" data-symbol="{sym}">'
        f'<a class="mleft" href="/chart?t={sym}">'
        f'<span class="mico">{letter}</span>'
        f'<span class="mnames"><b>{sym}</b><span class="sub2">{name}</span></span>'
        f'</a>'
        f'<canvas class="mspark" width="110" height="34" data-symbol="{sym}"></canvas>'
        f'<span class="mprice"><b style="color:{color}">{price}</b>'
        f'<span style="color:{color};font-size:12px">{change:+.2f}%</span></span>'
        f'<span class="mact">'
        f'<a class="buy" href="/chart?t={sym}&side=buy">Купить</a>'
        f'<a class="sell" href="/chart?t={sym}&side=sell">Продать</a>'
        f'</span></div>')


def render(ctx: dict) -> str:
    rows = ctx.get("rows") or []
    tab = ctx.get("tab") or "popular"
    tabs_html = "".join(
        f'<a class="pill{" ok" if key == tab else ""}" href="/market?tab={key}">{label}</a>'
        for key, label in TABS)
    cards = "".join(_card(r) for r in rows) or '<div class="empty">Нет данных: источник не ответил.</div>'
    symbols = ",".join(r["symbol"] for r in rows[:24])
    script = (
        "<script>(function(){"
        f"var symbols='{symbols}'.split(',').filter(Boolean);if(!symbols.length)return;"
        "fetch('/api/sparks?symbols='+encodeURIComponent(symbols.join(',')))"
        ".then(function(r){return r.json()}).then(function(map){"
        "document.querySelectorAll('canvas.mspark').forEach(function(c){"
        "var d=map[c.dataset.symbol]||[];if(d.length<2)return;"
        "var x=c.getContext('2d'),mn=Math.min.apply(null,d),mx=Math.max.apply(null,d),s=(mx-mn)||1;"
        "var up=d[d.length-1]>=d[0];x.strokeStyle=up?'#00C853':'#FF3D00';x.lineWidth=1.6;x.beginPath();"
        "d.forEach(function(v,i){var px=i*(c.width-2)/(d.length-1)+1;"
        "var py=c.height-2-((v-mn)/s)*(c.height-4);i?x.lineTo(px,py):x.moveTo(px,py);});x.stroke();});"
        "}).catch(function(){});})();</script>")
    return (f'<div class="strip">{tabs_html}</div>'
            f'<div class="mlist">{cards}</div>{script}')


MARKET_CSS = """
.mlist{display:flex;flex-direction:column;gap:8px;margin-top:12px}
.mcard{display:grid;grid-template-columns:1fr 120px 160px 180px;align-items:center;gap:12px;
  background:var(--panel);border:1px solid var(--line);border-radius:12px;padding:10px 14px}
.mcard:hover{border-color:var(--accent)}
.mleft{display:flex;align-items:center;gap:10px;text-decoration:none;color:inherit;min-width:0}
.mico{width:30px;height:30px;border-radius:50%;background:var(--panel2, oklch(27% 0 0));
  display:flex;align-items:center;justify-content:center;font-weight:700;font-size:13px;flex:0 0 auto}
.mnames{display:flex;flex-direction:column;min-width:0}
.mnames b{font-size:16px}
.sub2{font-size:13px;color:var(--muted);white-space:nowrap;overflow:hidden;text-overflow:ellipsis}
.mprice{display:flex;flex-direction:column;text-align:right;font-variant-numeric:tabular-nums}
.mprice b{font-size:17px}
.mact{display:flex;gap:6px;justify-content:flex-end}
.mact a{padding:8px 14px;border-radius:8px;text-decoration:none;font-size:14.5px;color:#0b0e12;font-weight:600}
.mact .buy{background:var(--green)}
.mact .sell{background:var(--red)}
.mspark{align-self:center}
@media (max-width:900px){
  .mcard{grid-template-columns:1fr auto;row-gap:8px}
  .mspark{grid-column:2;grid-row:1}
  .mprice{grid-column:2;grid-row:2;align-items:flex-end}
  .mact{grid-column:1/3;grid-row:3;justify-content:stretch}
  .mact a{flex:1;text-align:center;padding:10px}
}
"""
