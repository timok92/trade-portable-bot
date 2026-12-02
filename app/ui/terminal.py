# -*- coding: utf-8 -*-
"""Терминал: раскладка как в FinamTrade (видео 37c25bc7…): эмитенты · график · стакан · портфель.

Слева — список эмитентов с ценой и изменением, в центре — график и лента/стакан,
справа — информационная панель портфеля, снизу — тикет ордера с гейтом риска.
Всё на бесплатных данных: MOEX ISS (свечи/лента) и Kraken (крипта).
"""
from __future__ import annotations
import html

from app.core.risk import evaluate
from app.data import tape


def _num(value, digits: int = 2) -> str:
    return "нет данных" if value is None else f"{value:.{digits}f}"


def _one(item: dict) -> list[dict]:
    sym, market = item["sym"], item.get("market", "stock")
    try:
        if market == "crypto":
            from app.data import okx
            return okx.candles(sym, "1m", 120)
        if market == "futures":
            return tape.futures(sym, "1", 120)
        return tape.candles(sym, "1", limit=120)
    except Exception:
        return []


def watchlist(items: list[dict] | list[str]) -> list[dict]:
    from concurrent.futures import ThreadPoolExecutor
    norm = [i if isinstance(i, dict) else {"sym": i, "market": "stock"} for i in items]
    with ThreadPoolExecutor(max_workers=min(6, max(1, len(norm)))) as pool:
        loaded = list(pool.map(_one, norm))
    rows = []
    for item, bars in zip(norm, loaded):
        ticker = item["sym"]
        if not bars:
            rows.append({"тикер": ticker, "рынок": item.get("market", "stock"),
                         "цена": "нет данных", "изм %": "нет данных", "баров": 0})
            continue
        first, last = bars[0]["open"], bars[-1]["close"]
        change = (last - first) / first * 100 if first else 0.0
        rows.append({"тикер": ticker, "рынок": item.get("market", "stock"),
                     "цена": _num(last), "изм %": f"{change:+.2f}", "баров": len(bars)})
    return rows


def render(ctx: dict) -> str:
    tickers = ctx.get("tickers") or []
    rows = watchlist(tickers)
    left = "".join(
        f'<a href="/terminal?t={html.escape(r["тикер"])}" style="display:flex;justify-content:space-between;'
        f'padding:8px 10px;border-bottom:1px solid oklch(30% .01 250);color:inherit;'
        f'text-decoration:none"><b>{html.escape(r["тикер"])}</b>'
        f'<span class="sub" style="font-size:10px;margin:0 4px">{html.escape(str(r["рынок"]))}</span>'
        f'<span>{html.escape(str(r["цена"]))} '
        f'<span style="color:{"oklch(75% .12 150)" if str(r["изм %"]).startswith("+") else "oklch(70% .15 25)"}">'
        f'{html.escape(str(r["изм %"]))}%</span></span></a>'
        for r in rows)

    positions = ctx.get("positions") or []
    pos_html = "".join(
        f'<tr><td>{html.escape(str(p.get("ticker")))}</td><td>{p.get("entry")}</td>'
        f'<td>{p.get("stop")}</td><td>{p.get("target")}</td></tr>' for p in positions) or (
        '<tr><td colspan="4" style="color:oklch(65% .01 250)">Позиций нет — это не ноль капитала, '
        'а отсутствие открытых сделок.</td></tr>')

    ticker = html.escape(ctx.get("ticker") or (tickers[0] if tickers else ""))
    chart = ('<div id="tv" style="height:360px"></div><div id="tv-note" class="sub"></div>'
             '<script src="/static/lightweight-charts.js"></script>'
             '<script>fetch("/api/ohlc?symbol=' + ticker + '").then(r=>r.json()).then(rows=>{'
             'const el=document.getElementById("tv"),n=document.getElementById("tv-note");'
             'if(!rows.length){n.textContent="Нет свечей: рынок закрыт.";return;}'
             'const c=LightweightCharts.createChart(el,{layout:{background:{color:"oklch(23% .01 250)"},'
             'textColor:"oklch(94% .01 250)"},grid:{vertLines:{color:"oklch(30% .01 250)"},'
             'horzLines:{color:"oklch(30% .01 250)"}},rightPriceScale:{borderColor:"oklch(30% .01 250)"},'
             'timeScale:{borderColor:"oklch(30% .01 250)"}});'
             'const s=c.addCandlestickSeries({upColor:"oklch(72% .13 150)",downColor:"oklch(68% .15 25)",'
             'borderUpColor:"oklch(72% .13 150)",borderDownColor:"oklch(68% .15 25)"});'
             's.setData(rows);'
             'fetch("/api/ind?symbol=' + ticker + '").then(r=>r.json()).then(ind=>{'
             'for (const pair of [["sma20","oklch(75% .12 200)"],["sma50","oklch(70% .12 60)"]]) {'
             'const line=c.addLineSeries({color:pair[1],lineWidth:1,priceLineVisible:false});'
             'line.setData(ind[pair[0]]||[]);}'
             '}).catch(()=>{});'
             'c.timeScale().fitContent();'
             'n.textContent="свечей 1м: "+rows.length+" · SMA20/50 · "+new Date(rows.at(-1).time*1000)'
             '.toLocaleString("ru-RU",{timeZone:"Europe/Moscow"})+" MSK";});</script>')

    book = ctx.get("book_html") or (
        '<div class="empty">Стакан недоступен: по акциям MOEX он закрыт подпиской, '
        'по крипте нажмите «Стакан» в меню.</div>')

    ticket = (f'<form method="post" action="/order" style="display:flex;gap:8px;flex-wrap:wrap;'
              f'align-items:end">'
              f'<input type="hidden" name="ticker" value="{ticker}">'
              f'<label class="sub">Направление<br><select name="side" style="padding:8px">'
              f'<option value="buy">покупка</option><option value="sell">продажа</option></select></label>'
              f'<label class="sub">Вход<br><input name="entry" type="number" step="0.01" required '
              f'style="padding:8px;width:110px"></label>'
              f'<label class="sub">Стоп<br><input name="stop" type="number" step="0.01" required '
              f'style="padding:8px;width:110px"></label>'
              f'<label class="sub">Цель<br><input name="target" type="number" step="0.01" required '
              f'style="padding:8px;width:110px"></label>'
              f'<label class="sub">p (0–1)<br><input name="p" type="number" step="0.01" min="0" max="1" '
              f'value="0.6" style="padding:8px;width:90px"></label>'
              f'<button style="padding:9px 16px">Проверить риск</button></form>'
              f'<div class="sub" style="margin-top:8px">{html.escape(ctx.get("order_note", ""))}</div>')

    return ('<div class="grid" style="grid-template-columns:220px 1fr 260px;align-items:start">'
            f'<div class="card" style="padding:0"><div class="k" style="padding:10px">'
            f'Эмитенты</div>{left}</div>'
            f'<div class="card"><div class="k">График · {ticker}</div>{chart}</div>'
            '<div class="card"><div class="k">Портфель (paper)</div>'
            f'<div class="sub">капитал: {_num(ctx.get("equity"))} · просадка: '
            f'{_num(ctx.get("drawdown"), 2)}%</div>'
            f'<table style="margin-top:8px"><tr><th>тикер</th><th>вход</th><th>стоп</th><th>цель</th></tr>'
            f'{pos_html}</table></div></div>'
            '<div class="grid" style="grid-template-columns:1fr 1fr;margin-top:16px">'
            f'<div class="card"><div class="k">Стакан / лента</div>{book}</div>'
            f'<div class="card"><div class="k">Ордер: гейт риска</div>{ticket}</div></div>')


def check_order(order: dict, state: dict) -> dict:
    """Единый гейт: тикет не имеет права обойти risk.evaluate."""
    return evaluate(order, state)


def sma(bars: list[dict], period: int) -> list[dict]:
    """Простое скользящее среднее по close: без заглядывания вперёд (окно — прошлое)."""
    out, window = [], []
    for bar in bars:
        window.append(float(bar["close"]))
        if len(window) > period:
            window.pop(0)
        if len(window) == period:
            out.append({"time": bar["time"], "value": round(sum(window) / period, 4)})
    return out
