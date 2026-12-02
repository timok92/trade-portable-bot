# -*- coding: utf-8 -*-
"""Главный экран по правилу v5.0: статус за 3 секунды, 5 KPI, 2 графика, 1 таблица.

Модуль чистый: получает готовый контекст и отдаёт HTML-тело. Поэтому его можно
тестировать без сервера и без файлов — и он не тянет за собой роутинг.
"""
from __future__ import annotations
import html
from datetime import datetime, timedelta, timezone


def msk(iso: str) -> str:
    """Время данных в МСК: без зоны число бесполезно (правило v5.0)."""
    if not iso:
        return "нет"
    try:
        stamp = datetime.fromisoformat(str(iso).replace("Z", "+00:00"))
        if stamp.tzinfo is None:
            stamp = stamp.replace(tzinfo=timezone.utc)
        return (stamp + timedelta(hours=3)).strftime("%d.%m %H:%M") + " MSK"
    except (ValueError, TypeError):
        return str(iso)[:16]


def _num(value, unit: str = "") -> str:
    return "нет данных" if value is None else f"{value}{unit}"


def _table(rows: list[dict], cols: list[str]) -> str:
    head = "".join(f"<th>{html.escape(c)}</th>" for c in cols)
    body = "".join("<tr>" + "".join(f"<td>{html.escape(str(r.get(c, '')))}</td>" for c in cols)
                   + "</tr>" for r in rows)
    return f"<table><tr>{head}</tr>{body}</table>"


def spark(points: list[dict], height: int = 120, aria: str = "капитал paper по циклам") -> str:
    vals = [p.get("equity") for p in points if isinstance(p.get("equity"), (int, float))]
    if len(vals) < 2:
        return ('<div class="empty">Мало точек для линии: нужен как минимум второй цикл '
                '(tools/paper_cycle.py). Это не ноль, а отсутствие истории.</div>')
    width, pad = 640, 18
    lo, hi = min(vals), max(vals)
    span = (hi - lo) or 1.0
    step = (width - 2 * pad) / (len(vals) - 1)
    pts = " ".join(
        f"{pad + i * step:.1f},{height - pad - (height - 2 * pad) * ((v - lo) / span):.1f}"
        for i, v in enumerate(vals))
    return (f'<svg viewBox="0 0 {width} {height}" style="width:100%;height:auto" role="img" '
            f'aria-label="{aria}">'
            f'<polyline points="{pts}" fill="none" stroke="oklch(78% .12 200)" stroke-width="2"/>'
            f'<text x="{pad}" y="13" fill="oklch(65% .01 250)" font-size="11">'
            f'{lo:.0f} … {vals[-1]:.0f}</text></svg>')


def bars(hits: dict) -> str:
    items = [(k, int(v)) for k, v in (hits or {}).items() if v]
    if not items:
        return ('<div class="empty">Защиты ещё не срабатывали: это отсутствие случаев, '
                'а не доказательство, что риск нулевой.</div>')
    top = max(v for _, v in items)
    return "".join(
        f'<div style="display:flex;align-items:center;gap:10px;margin:6px 0">'
        f'<span style="width:150px;color:oklch(65% .01 250);font-size:13px">{html.escape(k)}</span>'
        f'<span style="height:10px;border-radius:5px;background:oklch(68% .15 25);'
        f'width:{max(4, int(210 * v / top))}px"></span>'
        f'<span style="font-size:13px">{v}</span></div>'
        for k, v in sorted(items, key=lambda x: -x[1]))


def render(ctx: dict) -> str:
    limits = ctx.get("limits") or {}
    drift = ctx.get("drift") or {}
    alarms = int(drift.get("alarms") or 0)
    stop = bool(ctx.get("stop"))
    state_pill = ("crit", "ТОРГИ ОСТАНОВЛЕНЫ") if stop else ("ok", "торги разрешены")
    drift_pill = ("crit", f"дрейф: тревог {alarms}") if alarms else ("ok", "дрейф: чисто")
    strip = (f'<div class="strip">'
             f'<span class="pill {state_pill[0]}">{state_pill[1]}</span>'
             f'<span class="pill {drift_pill[0]}">{drift_pill[1]}</span>'
             f'<span class="pill">мозг: {html.escape(ctx.get("brain", "нет данных"))}</span>'
             f'<span class="pill">бот: {html.escape(ctx.get("bot", "нет данных"))}</span>'
             f'<span class="pill">данные: {msk(ctx.get("data_ts"))}</span>'
             f'<span class="pill">сводка: {msk(ctx.get("checked"))}</span></div>')

    equity = ctx.get("equity")
    deposit = float(ctx.get("deposit") or 100000)
    delta = (equity - deposit) if isinstance(equity, (int, float)) else None
    delta_text = (f"к депозиту {delta:+.0f}" if delta is not None
                  else "цикл ещё не писал состояние")
    kpi = f'''<div class="grid">
<div class="card" data-tip="Капитал в режиме paper. Дельта считается к стартовому депозиту 100 000.">
  <div class="k">Капитал (paper)</div><div class="v">{_num(equity)}</div>
  <div class="sub">{delta_text}</div></div>
<div class="card" data-tip="Сколько позиций держим сейчас. Лимит сделок в день — в подписи.">
  <div class="k">Открытых позиций</div><div class="v">{_num(ctx.get("positions"))}</div>
  <div class="sub">сделок в день: {_num(ctx.get("trades_today"))} из {limits.get("max_trades_per_day", "—")}</div></div>
<div class="card"><div class="k">Просадка</div><div class="v">{_num(ctx.get("drawdown_pct"), "%")}</div>
  <div class="sub">лимит {limits.get("max_total_drawdown_r", "—")}R</div></div>
<div class="card" data-tip="Дрейф стратегии: сколько раз детекторы решили, что ряд перестал быть похож на базовый.">
  <div class="k">Тревог дрейфа</div><div class="v">{alarms}</div>
  <div class="sub">{("последняя " + msk(drift.get("detected_at", ""))) if alarms else "наблюдений " + str(drift.get("seen", 0))}</div></div>
<div class="card" data-tip="Сколько баров лежит в локальном складе. Свежесть — в статус-баре выше.">
  <div class="k">Баров данных</div><div class="v">{_num(ctx.get("data_rows"))}</div>
  <div class="sub">последний бар {msk(ctx.get("data_ts"))}</div></div></div>'''

    journal = (ctx.get("journal") or [])[-5:][::-1]
    if journal:
        rows = [{"время": msk(r.get("ts", "")), "тикер": r.get("ticker"), "p": r.get("p"),
                 "исход": r.get("outcome"), "причина": r.get("note")} for r in journal]
        table = _table(rows, ["время", "тикер", "p", "исход", "причина"])
    else:
        table = ('<div class="empty">Сделок пока нет: журнал пуст. Это не «всё хорошо» и не '
                 'ноль — просто цикл не открывал позиций.</div>')

    charts = (f'<div class="grid" style="margin-top:16px;grid-template-columns:1.4fr 1fr">'
              f'<div class="card"><div class="k">Капитал по циклам</div>'
              f'{spark(ctx.get("equity_curve") or [])}</div>'
              f'<div class="card"><div class="k">Защиты: срабатывания</div>'
              f'{bars(ctx.get("hits") or {})}</div></div>')
    comps = (f'<div class="card" style="margin-top:16px"><div class="k">Состояние компонентов</div>'
             f'<div style="display:flex;gap:16px;flex-wrap:wrap;margin-top:8px">'
             f'<span class="pill {"ok" if ctx.get("brain") == "готов" else "crit"}">'
             f'мозг: {html.escape(str(ctx.get("brain")))}</span>'
             f'<span class="pill {"ok" if str(ctx.get("bot", "")).startswith("жив") else "crit"}">'
             f'бот: {html.escape(str(ctx.get("bot")))}</span>'
             f'<span class="pill">данные: {msk(ctx.get("data_ts"))}</span>'
             f'<span class="pill">kill-switch: {"сработал" if stop else "не сработал"}</span>'
             f'</div></div>')
    clock = ("<script>setInterval(function(){var e=document.getElementById('clock');"
             "if(e){e.textContent=new Date().toLocaleTimeString('ru-RU',"
             "{timeZone:'Europe/Moscow'})+' MSK';}},1000);</script>")
    return (strip + '<div class="sub" id="clock" style="margin:-6px 0 12px"></div>' + clock
            + kpi + charts + comps +
            f'<div class="card" style="margin-top:16px"><div class="k">Последние сделки</div>'
            f'{table}</div>')
