# -*- coding: utf-8 -*-
"""Экран стакана для акций: бесплатная замена закрытому DOM MOEX.

Стакан по акциям отдаётся только с подпиской ALGOPACK (проверено: ISS orderbook отвечает
HTML-входом). Поэтому показываем то, что реально доступно бесплатно: минутные свечи ISS
и ленту сделок с профилем объёма. Никаких нарисованных «бидов», которых нет.
"""
from __future__ import annotations
import html

from app.data import tape
from app.ui import dash


def _table(rows: list[dict], cols: list[str]) -> str:
    head = "".join(f"<th>{html.escape(c)}</th>" for c in cols)
    body = "".join("<tr>" + "".join(f"<td>{html.escape(str(r.get(c, '')))}</td>" for c in cols)
                   + "</tr>" for r in rows)
    return f"<table><tr>{head}</tr>{body}</table>"


def _chart(ticker: str) -> str:
    return ("<div class=\"card\" style=\"margin-top:12px\"><div class=\"k\">Минутные свечи ("
            + html.escape(ticker) + ", MOEX ISS)</div>"
            "<div id=\"candles\" style=\"height:320px\"></div>"
            "<div id=\"chart-note\" class=\"sub\"></div></div>"
            "<script src=\"/static/lightweight-charts.js\"></script>"
            "<script>fetch(\"/api/ohlc?symbol=" + html.escape(ticker) + "\")"
            ".then(r=>r.json()).then(rows=>{"
            "const el=document.getElementById('candles'),n=document.getElementById('chart-note');"
            "if(!rows.length){n.textContent='Свечей нет.';return;}"
            "const c=LightweightCharts.createChart(el,{layout:{background:{color:'oklch(23% .01 250)'},"
            "textColor:'oklch(94% .01 250)'},grid:{vertLines:{color:'oklch(30% .01 250)'},"
            "horzLines:{color:'oklch(30% .01 250)'}},rightPriceScale:{borderColor:'oklch(30% .01 250)'},"
            "timeScale:{borderColor:'oklch(30% .01 250)'}});"
            "const s=c.addCandlestickSeries({upColor:'oklch(72% .13 150)',downColor:'oklch(68% .15 25)',"
            "borderUpColor:'oklch(72% .13 150)',borderDownColor:'oklch(68% .15 25)'});"
            "s.setData(rows);c.timeScale().fitContent();"
            "n.textContent='свечей: '+rows.length;});</script>")


def stock_view(ticker: str) -> str:
    try:
        rows = tape.candles(ticker, "1", limit=300)
    except Exception:
        rows = []
    last = rows[-1]["close"] if rows else None
    try:
        trades = tape.trades(ticker, limit=60)
        stats = tape.stats(trades)
    except Exception:
        trades, stats = [], {"n": 0, "imbalance": 0.0, "profile": [], "buy": 0, "sell": 0}

    def num(value):
        return "нет данных" if value is None else value

    kpi = ("<div class=\"grid\">"
           f"<div class=\"card\"><div class=\"k\">Тикер</div><div class=\"v\">{html.escape(ticker)}</div></div>"
           f"<div class=\"card\"><div class=\"k\">Последняя цена</div><div class=\"v\">{num(last)}</div>"
           f"<div class=\"sub\">свечей 1м: {len(rows)}</div></div>"
           f"<div class=\"card\"><div class=\"k\">Сделок в ленте</div><div class=\"v\">{stats['n']}</div>"
           "<div class=\"sub\">"
           + (f"перевес покупок {stats['imbalance']:+.2f}" if stats["n"] else "рынок закрыт")
           + "</div></div>"
           "<div class=\"card\"><div class=\"k\">Источник</div><div class=\"v\">MOEX ISS</div>"
           "<div class=\"sub\">бесплатно, без ключа</div></div></div>")

    profile = dash.bars({f"{p:.2f}": int(q) for p, q in (stats["profile"] or [])})
    if trades:
        tape_table = _table(
            [{"время": t["time"], "цена": t["price"], "объём": t["qty"],
              "сторона": "покупка" if t["side"].upper().startswith("B") else "продажа"}
             for t in trades[::-1][:12]], ["время", "цена", "объём", "сторона"])
    else:
        tape_table = ('<div class="empty">Сделок нет: рынок закрыт или лента пуста '
                      '(ISS отдаёт только текущую сессию).</div>')

    return (kpi + _chart(ticker)
            + '<div class="grid" style="margin-top:16px;grid-template-columns:1.4fr 1fr">'
            + f'<div class="card"><div class="k">Лента сделок</div>{tape_table}</div>'
            + f'<div class="card"><div class="k">Профиль объёма по ценам</div>{profile}</div></div>'
            + '<div class="sub" style="margin-top:12px">Стакан по акциям MOEX закрыт подпиской '
              'ALGOPACK, поэтому здесь лента и свечи ISS. <a href="/dom">крипта (реальный стакан)</a></div>')
