# -*- coding: utf-8 -*-
"""Экран событий как в разборе PARI: тематические блоки, фильтры, избранное, купон.

Источник — живые кэфы Pinnacle (гостевой публичный API). Маржа каждого события считается
из 1/X/2 честно: сумма обратных кэфов минус 1. Никаких «ставок в один клик» — только
черновик купона и расчёт.
"""
from __future__ import annotations
import html

from app.bet import favorites


def _margin(odds: list[float]) -> str:
    try:
        return f"{sum(1 / o for o in odds[:3]) - 1:+.1%}"
    except ZeroDivisionError:
        return "N/A"


def render(ctx: dict) -> str:
    events = ctx.get("events") or []
    sid = ctx.get("sid") or ""
    league_filter = ctx.get("league") or ""
    favs = set(favorites.load())
    coupon = ctx.get("coupon") or []
    total = ctx.get("total_odds") or 0.0

    leagues = sorted({e["league"] for e in events if e.get("league")})
    top_on = bool(ctx.get("top"))
    chips = [f'<a class="pill{" ok" if top_on else ""}" href="/events?top=1">топ-лиги</a>']
    if top_on or league_filter:                     # «все» нужно только когда фильтр включён
        chips.append('<a class="pill" href="/events">все</a>')
    chips += [
        f'<a class="pill{" ok" if league_filter == lg else ""}" '
        f'href="/events?league={html.escape(lg)}">{html.escape(lg)}</a>' for lg in leagues[:8]]

    cards = []
    for e in events:
        if league_filter and e.get("league") != league_filter:
            continue
        key = f'{e["home"]} — {e["away"]}'
        star = "★" if key in favs else "☆"
        odds = e.get("odds") or []
        buttons = ""
        for i, label in enumerate(("1", "X", "2")):
            if i < len(odds):
                buttons += (
                    f'<form method="post" action="/coupon/add" style="display:inline">'
                    f'<input type="hidden" name="event" value="{html.escape(key)}">'
                    f'<input type="hidden" name="outcome" value="{label}">'
                    f'<input type="hidden" name="odd" value="{odds[i]}">'
                    f'<button style="padding:8px 14px;margin-right:6px">'
                    f'{label} <b>{odds[i]}</b></button></form>')
        cards.append(
            f'<div class="card" style="margin-bottom:10px">'
            f'<div style="display:flex;justify-content:space-between;gap:12px;align-items:center">'
            f'<div><div class="sub">{html.escape(e.get("start", "").replace("T", " "))} · '
            f'{html.escape(e.get("league", ""))}</div>'
            f'<div style="font-size:16px">{html.escape(key)}</div></div>'
            f'<div style="display:flex;gap:6px;align-items:center">'
            f'<form method="post" action="/fav"><input type="hidden" name="key" '
            f'value="{html.escape(key)}"><button title="в избранное" style="padding:6px 10px">'
            f'{star}</button></form>'
            f'<span class="pill">маржа {_margin(odds)}</span></div></div>'
            f'<div style="margin-top:10px">{buttons}</div></div>')

    legs_html = "".join(
        f'<div style="display:flex;justify-content:space-between;gap:8px;padding:6px 0;'
        f'border-bottom:1px solid oklch(30% .01 250)">'
        f'<span style="font-size:13px">{html.escape(c["event"])}<br>'
        f'<span class="sub">{html.escape(c["outcome"])} @ {c["odd"]}</span></span>'
        f'<form method="post" action="/coupon/remove"><input type="hidden" name="index" '
        f'value="{i}"><button style="padding:4px 10px">×</button></form></div>'
        for i, c in enumerate(coupon)) or '<div class="sub">Купон пуст: добавьте исход кнопками 1/X/2.</div>'

    coupon_sum = (f'<div class="sub">выборов: {len(coupon)} · итоговый кэф '
                  f'<b>{total:.2f}</b> · вероятность по кэфу {1 / total:.1%}</div>'
                  if coupon else "")
    coupon_form = (f'<form method="post" action="/coupon/stake" style="margin-top:10px">'
                   f'<label class="sub">Банк для расчёта<br>'
                   f'<input name="stake" type="number" step="10" value="1000" '
                   f'style="padding:8px;width:120px"></label> '
                   f'<button style="padding:9px 14px">Посчитать</button></form>'
                   if coupon else "")
    payout = ctx.get("payout")
    payout_html = (f'<div class="sub" style="margin-top:8px">выплата при {ctx.get("stake")}: '
                   f'<b>{payout}</b></div>' if payout else "")

    hist = ctx.get("hist_movers") or []
    hist_stats = ctx.get("hist_stats") or {}
    hist_html = ""
    if hist:
        cards = []
        for m in hist:
            pts = m.get("series") or []
            data = ",".join(str(x) for x in pts)
            color = "var(--red)" if m["pct"] < 0 else "var(--green)"
            cards.append(
                f'<div style="display:flex;align-items:center;gap:10px;padding:6px 0;'
                f'border-bottom:1px solid var(--border)">'
                f'<span style="flex:1;font-size:12px">{html.escape(m["event"])} · {m["outcome"]}</span>'
                f'<canvas width="90" height="24" data-series="{data}" class="spark"></canvas>'
                f'<span style="font-size:12px;color:var(--muted)">{m["first"]}→{m["last"]}</span>'
                f'<b style="font-size:12px;color:{color}">{m["pct"]:+.1f}%</b></div>')
        hist_html = ('<div class="card" style="margin-top:14px">'
                     '<div class="k">Движение линии за 24 часа</div>'
                     f'<div class="sub">точек истории: {hist_stats.get("points", 0)} · '
                     f'событий: {hist_stats.get("events", 0)} · источник: Pinnacle + The Odds API</div>'
                     + "".join(cards) +
                     '<script>(function(){document.querySelectorAll("canvas.spark").forEach(function(c){'
                     'var d=(c.dataset.series||"").split(",").filter(Boolean).map(Number);'
                     'if(d.length<2)return;var x=c.getContext("2d");var mn=Math.min.apply(null,d),'
                     'mx=Math.max.apply(null,d);var s=(mx-mn)||1;x.strokeStyle="#58a6ff";x.lineWidth=1.5;'
                     'x.beginPath();d.forEach(function(v,i){var px=i*(c.width-2)/(d.length-1)+1;'
                     'var py=c.height-1-((v-mn)/s)*(c.height-2);i?x.lineTo(px,py):x.moveTo(px,py);});'
                     'x.stroke();});})();</script></div>')
    moves = ctx.get("moves") or []
    moves_html = ""
    if moves:
        chips = "".join(
            f'<span class="pill {'crit' if m["pct"] < 0 else 'ok'}">'
            f'{html.escape(m["event"])} · {m["outcome"]} {m["from"]}→{m["to"]} '
            f'({m["pct"]:+.1f}%)</span> ' for m in moves[:6])
        moves_html = (f'<div class="sub" style="margin:6px 0">движение линии с прошлого снимка '
                      f'({html.escape(ctx.get("moves_since") or "")}):</div>'
                      f'<div style="margin-bottom:10px">{chips}</div>')
    src = ctx.get("source") or ""
    head = f'<div class="sub">источник: {html.escape(src)}</div>' if src else ""

    feed_events = ctx.get("feed_events") or []
    live = ctx.get("live") or []
    feed_html = ""
    if feed_events or live:
        def _row(*cells):
            return "<tr>" + "".join(f'<td style="padding:5px 10px">{c}</td>' for c in cells) + "</tr>"

        blocks = []
        if live:
            rows = "".join(
                _row(html.escape(str(e.get("status") or "")),
                     html.escape(f'{e.get("home", "")} — {e.get("away", "")}'),
                     f'<b>{html.escape(str(e.get("score", "")))}</b>',
                     html.escape(str(e.get("league", ""))))
                for e in live)
            blocks.append('<div style="margin-top:10px"><b>Идут сейчас</b>'
                          '<table style="width:100%;border-collapse:collapse">' + rows + '</table></div>')
        if feed_events:
            rows = "".join(
                _row(html.escape((e.get("start") or "")[-5:] or "—"),
                     html.escape(str(e.get("league", ""))),
                     html.escape(f'{e.get("home", "")} — {e.get("away", "")}'),
                     html.escape(str(e.get("tv") or "—")),
                     html.escape(str(e.get("venue") or "—")))
                for e in feed_events)
            blocks.append('<div style="margin-top:10px"><b>Сегодня по расписанию</b>'
                          '<table style="width:100%;border-collapse:collapse">'
                          '<tr><th align="left">время</th><th align="left">лига</th>'
                          '<th align="left">матч</th><th align="left">трансляция</th>'
                          '<th align="left">стадион</th></tr>' + rows + '</table></div>')
        feed_html = ('<div class="card" style="margin-top:14px">'
                     '<div class="k">События и трансляции</div>'
                     '<div class="sub">TheSportsDB · без ключа · кэш 10 минут</div>'
                     + "".join(blocks) + '</div>')
    return (head + moves_html + '<div class="strip">' + "".join(chips) + '</div>'
            '<div class="grid" style="grid-template-columns:1fr 320px;align-items:start">'
            f'<div>{"".join(cards) or "<div class=\'empty\'>Событий нет: источник не ответил.</div>"}</div>'
            '<div class="card"><div class="k">Купон</div>'
            f'{legs_html}{coupon_sum}{coupon_form}{payout_html}'
            '<div class="sub" style="margin-top:10px">Это черновик, не ставка. Деньги не участвуют, '
            '18+. Журнал с EV — на странице «Ставки».</div>'
            '<form method="post" action="/coupon/clear" style="margin-top:8px">'
            '<button style="padding:6px 12px">Очистить</button></form></div></div>' + hist_html + feed_html)
