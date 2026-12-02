# -*- coding: utf-8 -*-
"""Главная (титульник) по образцу владельца: CSS оттуда, данные — наши.

Классы и раскладка образца сохранены (statusbar, kpis, cols, card, prot, foot),
но каждое число берётся из состояния, а не нарисовано руками.
"""
from __future__ import annotations
import html
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
SAMPLE = ROOT / "app" / "ui" / "static" / "overview.html"


def sample_css() -> str:
    try:
        text = SAMPLE.read_text(encoding="utf-8")
    except OSError:
        return ""
    match = re.search(r"<style>(.*?)</style>", text, re.S)
    return match.group(1) if match else ""


def _pill(kind: str, text: str, tip: str) -> str:
    return (f'<span class="chip {kind}" data-tip="{html.escape(tip)}">'
            f'<span class="dot {kind}"></span>{html.escape(text)}</span>')


def _prot(name: str, value: int, tip: str = "") -> str:
    cls = "fired" if value else "ok"
    label = f"срабатывал {value}" if value else "не срабатывал"
    return (f'<div class="prot"><span class="name">{html.escape(name)}</span>'
            f'<span class="state {cls}" data-tip="{html.escape(tip)}">{label}</span></div>')


def _spark(values: list[float]) -> str:
    if len(values) < 2:
        return ('<path class="series" d="M0,55 L460,55"/>'
                '<circle cx="456" cy="55" r="3" fill="#58a6ff"/>'
                '<text x="380" y="105">цикл 0</text>')
    lo, hi = min(values), max(values)
    span = (hi - lo) or 1.0
    pts = []
    for i, value in enumerate(values):
        x = 10 + 440 * i / (len(values) - 1)
        y = 98 - 86 * (value - lo) / span
        pts.append(f"{x:.0f},{y:.0f}")
    last_x, last_y = pts[-1].split(",")
    return (f'<path class="series" d="M{" L".join(pts)}"/>'
            f'<circle cx="{last_x}" cy="{last_y}" r="3" fill="#58a6ff"/>'
            f'<text x="4" y="16">{hi:.0f}</text><text x="4" y="88">{lo:.0f}</text>'
            f'<text x="380" y="105">цикл {len(values) - 1}</text>')


def render(ctx: dict) -> str:
    status = ctx.get("status") or {}
    state = ctx.get("state") or {}
    equity = state.get("equity")
    deposit = float(ctx.get("deposit") or 100000)
    delta = (equity - deposit) if isinstance(equity, (int, float)) else None
    drift = state.get("drift_report") or {}
    alarms, seen = int(drift.get("alarms") or 0), int(drift.get("seen") or 0)
    hits = (state.get("protections") or {}).get("hits") or {}
    journal = (state.get("journal") or [])[-5:][::-1]
    curve = [p.get("equity") for p in (state.get("equity_curve") or [])
             if isinstance(p.get("equity"), (int, float))]

    def num(value, unit=""):
        return "нет данных" if value is None else f"{value}{unit}"

    def money(value):
        return "нет данных" if value is None else "{:,.1f}".format(value).replace(",", " ")

    brain_ok, bot_ok = bool(ctx.get("brain_ok")), bool(ctx.get("bot_ok"))
    pills = (_pill("err" if status.get("stop") else "ok",
                   "ТОРГИ ОСТАНОВЛЕНЫ" if status.get("stop") else "торги разрешены",
                   "Kill-switch: файл data/STOP останавливает торговлю целиком.")
             + _pill("err" if alarms else "ok",
                     f"дрейф: {'тревог ' + str(alarms) if alarms else 'чисто'}",
                     "Согласованная тревога детекторов PH/ADWIN/EDDM на потоке исходов.")
             + _pill("ok" if brain_ok else "err",
                     "мозг: " + ("готов" if brain_ok else "не поднят"),
                     "Локальная модель на 8790. Не поднят — ИИ недоступен, торговля работает.")
             + _pill("ok" if bot_ok else "err",
                     "бот: " + ("жив" if bot_ok else "не отвечает"),
                     "Телеграм-бот. Не отвечает — команды не доходят, панель работает."))

    kpis = (
        f'<div class="kpis">'
        f'<div class="kpi" data-tip="Тестовый капитал (paper): ведётся движком, реальные деньги не участвуют.">'
        f'<div class="label">Капитал (paper) <span class="hint">?</span></div>'
        f'<div class="value">{money(equity)}</div>'
        f'<div class="sub">к депозиту: <span style="color:var(--dim2)">'
        f'{("{:+.0f}".format(delta)) if delta is not None else "—"}</span></div></div>'
        f'<div class="kpi" data-tip="Реального капитала нет: брокерский коннект не подключён — это факт, а не ноль на угад.">'
        f'<div class="label">Капитал (реальный) <span class="hint">?</span></div>'
        f'<div class="value muted">{html.escape(str(ctx.get("real_text") or "не подключён"))}</div>'
        f'<div class="sub">валюта {html.escape(str(ctx.get("real_currency") or "RUB"))}</div></div>'
        f'<div class="kpi" data-tip="Сколько позиций держим и сколько входов осталось на день.">'
        f'<div class="label">Открытых позиций <span class="hint">?</span></div>'
        f'<div class="value muted">{num(status.get("positions"))}</div>'
        f'<div class="sub">сделок в день: {num(status.get("trades_today"))} из {ctx.get("max_trades")}</div></div>'
        f'<div class="kpi" data-tip="Просадка от максимума капитала; лимит — стоп-условие.">'
        f'<div class="label">Просадка <span class="hint">?</span></div>'
        f'<div class="value {"green" if not status.get("drawdown_pct") else "amber"}">'
        f'{num(status.get("drawdown_pct"), "%")}</div>'
        f'<div class="sub">лимит {ctx.get("max_dd")}R</div></div>'
        f'<div class="kpi" data-tip="Тревоги дрейфа и наблюдения; 0 наблюдений не равно «дрейфа нет».">'
        f'<div class="label">Тревог дрейфа <span class="hint">?</span></div>'
        f'<div class="value">{alarms}</div><div class="sub">наблюдений {seen}</div></div>'
        f'<div class="kpi" data-tip="Объём локальной истории и время последнего бара.">'
        f'<div class="label">Баров данных <span class="hint">?</span></div>'
        f'<div class="value">{num(status.get("data_rows"))}</div>'
        f'<div class="sub">последний бар {html.escape(str(ctx.get("data_time") or "—"))}</div></div></div>')

    prot_block = (_prot("StoplossGuard (серия стопов)", int(hits.get("StoplossGuard") or 0),
                        "Пауза после серии стопов по паре.")
                  + _prot("CooldownPeriod", int(hits.get("CooldownPeriod") or 0),
                          "Пауза после выхода, чтобы не входить в шум.")
                  + _prot("LowProfitPairs", int(hits.get("LowProfitPairs") or 0),
                          "Пара с отрицательным результатом блокируется.")
                  + _prot("MaxDrawdown", int(hits.get("MaxDrawdown") or 0),
                          "Просадка выше лимита — новые входы запрещены."))

    if journal:
        trades = "".join(
            f'<div class="prot"><span class="name">{html.escape(str(j.get("ticker")))} · '
            f'{html.escape(str(j.get("note") or ""))}</span>'
            f'<span class="state {"ok" if j.get("outcome") == 1 else "fired"}">'
            f'{"+" if j.get("outcome") == 1 else "−"}{html.escape(str(j.get("pnl") or ""))}</span></div>'
            for j in journal)
    else:
        trades = ('<div class="empty"><div class="ico">🗒️</div><div>'
                  '<div class="t">Сделок пока нет: журнал пуст.</div>'
                  '<div class="d">Это не «всё хорошо» и не ноль — цикл не открывал позиций.</div>'
                  '<a class="btn" href="/journal">Открыть журнал →</a></div></div>')

    def line(name: str, ok: bool, good: str, bad: str) -> str:
        cls = "ok" if ok else "fired"
        return (f'<div class="prot"><span class="name">{html.escape(name)}</span>'
                f'<span class="state {cls}">{html.escape(good if ok else bad)}</span></div>')

    comps = (line("Мозг (локальная модель)", brain_ok, "готов", "не поднят")
             + line("Бот-исполнитель", bot_ok, "жив", "не отвечает")
             + line("Kill-switch", not status.get("stop"), "не сработал", "сработал")
             + line("Данные", bool(status.get("data_rows")), "склад читается", "склад пуст"))

    links = [("Обзор", "/"), ("Терминал", "/chart"), ("Стакан/лента", "/dom"),
             ("Дрейф", "/drift"), ("Риск", "/risk"), ("AI", "/ai"),
             ("Позиции", "/positions"), ("Журнал", "/journal"), ("Бэктест", "/backtest"),
             ("Защиты", "/protections"), ("Профили", "/strategies"), ("A/B", "/duel"),
             ("События", "/events"), ("Ставки и линия", "/bet"), ("Обучение", "/learn"),
             ("Калибровка", "/calib"), ("Настройки", "/settings"), ("Состояние", "/control")]
    side = "".join(f'<a class="item{" active" if href == "/" else ""}" href="{href}">{name}</a>'
                   for name, href in links)

    side_js = ("<script>(function(){var s=document.getElementById('side'),"
               "b=document.getElementById('sideToggle');"
               "if(localStorage.getItem('side')==='off'){s.style.display='none';}"
               "b.onclick=function(){var h=s.style.display==='none';"
               "s.style.display=h?'block':'none';"
               "localStorage.setItem('side',h?'on':'off');};})();</script>")
    cur_range = ("{} … {}".format(min(curve), curve[-1])) if curve else "нет точек"
    css = sample_css()
    return f"""<!DOCTYPE html><html lang="ru"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<meta name="app" content="trade-portable">
<title>Трейдинг — локальная панель · Обзор</title><style>{css}</style></head>
<body>
<div class="statusbar">
  <span class="brand">Трейдинг — локальная панель</span>
  <span>v{html.escape(str(ctx.get("version")))} · режим paper</span>{pills}
  <span data-tip="Свежесть рыночных данных.">данные: {html.escape(str(ctx.get("data_time") or "—"))}</span>
  <span data-tip="Когда сформирована сводка.">сводка: {html.escape(str(ctx.get("checked") or "—"))}</span>
  <span style="margin-left:auto" id="clock"></span>
</div>
<div class="layout">
<input type="checkbox" id="navToggle" hidden>
<label for="navToggle" title="Свернуть/развернуть меню" style="position:fixed;top:6px;left:8px;z-index:70;background:#1c2129;border:1px solid #2b313a;color:#d7dce4;border-radius:8px;padding:2px 9px;cursor:pointer;font-size:12px">☰</label>
<style>#navToggle:checked ~ .layout .sidebar{{display:none}}</style>
<nav class="sidebar" id="side"><div class="group">Обзор</div>{side}
  <div class="group">Сессия</div>
  <form method="post" action="/logout" style="margin:0">
    <button class="item" style="width:100%;text-align:left;background:none;border:none;
      color:var(--red);cursor:pointer;padding:6px 14px">Выйти</button></form>
</nav>
<main>
  <h1>Обзор</h1>
  <div class="subtitle">версия <b>{html.escape(str(ctx.get("version")))}</b> · режим <b>paper</b> ·
    данные: <b>{num(status.get("data_rows"))} строк</b>, последний бар
    <b>{html.escape(str(ctx.get("data_time") or "—"))}</b> · сводка на
    <b>{html.escape(str(ctx.get("checked") or "—"))}</b></div>
  {kpis}
  <div class="cols">
    <div class="card"><h3>Капитал по циклам</h3><div class="body">
      <div style="display:flex;gap:16px;margin-bottom:10px;font-size:12.5px;color:var(--dim)">
        <span>{cur_range}</span>
        <span style="margin-left:auto">циклов пройдено: <b>{max(0, len(curve) - 1)}</b></span></div>
      <svg class="spark" viewBox="0 0 460 110" width="100%" height="110" aria-label="Капитал по циклам">
        <line class="grid" x1="0" y1="20" x2="460" y2="20"/>
        <line class="grid" x1="0" y1="55" x2="460" y2="55"/>
        <line class="grid" x1="0" y1="90" x2="460" y2="90"/>{_spark(curve)}</svg>
    </div></div>
    <div class="card"><h3>Защиты: срабатывания</h3><div class="body">{prot_block}
      <p style="margin-top:12px;font-size:12.5px">Ноль срабатываний — отсутствие случаев,
      а не доказательство нулевого риска.</p></div></div>
    <div class="card"><h3>Последние сделки</h3><div class="body">{trades}</div></div>
    <div class="card"><h3>Состояние компонентов</h3><div class="body">{comps}</div></div>
  </div>
  <div class="foot"><span>Последняя сводка: {html.escape(str(ctx.get("checked") or "—"))}</span>
    <span>Данные: {num(status.get("data_rows"))} бара</span><span>Режим: paper</span>
    <span><a href="/chart">терминал</a> · <a href="/settings">настройки</a></span></div>
</main></div>
<script>function tick(){{document.getElementById('clock').textContent=
  new Date().toLocaleTimeString('ru-RU',{{timeZone:'Europe/Moscow'}})+' MSK';}}
tick();setInterval(tick,1000);</script>""" + side_js
