# -*- coding: utf-8 -*-
"""Локальная панель: дашборд, позиции, журнал, бэктест. Без CDN."""
from __future__ import annotations
import csv
import html
import io
import json
import secrets
import time
import math
import os
import socket
import statistics
import sys
import traceback
from datetime import datetime, timezone
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import parse_qs, quote, urlparse
from pathlib import Path

_ROOT = Path(__file__).resolve().parents[2]
if str(_ROOT) not in sys.path:
    sys.path.insert(0, str(_ROOT))

from app.bet import coupon, favorites, journal as bets, lines, liveodds, markets, odds as betmath
from app.core import killswitch
from app.ui import authviews, chartview, dash, events as events_view, overview, terminal
from app.core import accounts, ui_state
from app.core.guard import Guard
from app.core.identity import Identity
from app.data import depth, moex_catalog, okx, store, tape
from app.features import forecast
from app.ui import domviews
from app.learn import session as learn
from app.learn import store as learn_store
from app.memory import calibration

ROOT = Path(__file__).resolve().parents[2]
CONFIG = json.loads((ROOT / "config" / "app.json").read_text(encoding="utf-8"))
VERSION = CONFIG["version"]
STATE = ROOT / "data" / "state.json"
GUARD = Guard(ROOT)              # пароль и политика попыток; подменяется в тестах
SESSIONS: dict[str, float] = {}  # токен → момент истечения (12 ч)
SESSION_TTL = 12 * 3600


def _json(path: Path, default=None):
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return default


_BOT_HEALTH: dict[str, tuple[float, bool]] = {}


def _cloud_bot_ok(url: str, ttl: float = 60.0) -> bool:
    """Живость облачного бота по /health с кэшем: панель не должна ждать сеть."""
    import time as _t
    import urllib.request
    hit = _BOT_HEALTH.get(url)
    if hit and _t.time() - hit[0] < ttl:
        return hit[1]
    ok = False
    try:
        with urllib.request.urlopen(url.rstrip("/") + "/health", timeout=5) as r:
            ok = r.status == 200
    except Exception:                        # noqa: BLE001 — сеть
        ok = False
    _BOT_HEALTH[url] = (_t.time(), ok)
    return ok


def _probe(port: int, host: str = "127.0.0.1", timeout: float = 0.2) -> bool:
    """Живой ли сервис на порту: TCP-коннект, без «на память»."""
    try:
        with socket.create_connection((host, port), timeout=timeout):
            return True
    except OSError:
        return False


def _pid_alive(pid: int) -> bool:
    try:
        os.kill(pid, 0)
        return True
    except OSError:
        return False

CSS = """
:root{--bg:oklch(17.5% 0 0);--panel:oklch(23.5% 0 0);--panel2:oklch(27% 0 0);
--text:oklch(93% 0 0);--muted:oklch(68% 0 0);--line:oklch(32% 0 0);
--green:oklch(71% .19 148);--red:oklch(63% .24 31);--accent:oklch(55% .24 264);--gold:oklch(78% .15 85)}
body{margin:0;background:var(--bg);color:var(--text);font:17.5px/1.65 system-ui,sans-serif;
padding:0 38px 38px}
td,th,.v,.k,.num{font-variant-numeric:tabular-nums}
main{max-width:1240px;margin:0 auto;padding:38px 38px 46px}
table{font-size:15.5px}
h1{font-size:26px}
.card{padding:18px}
h1{font-size:28px;font-weight:650;letter-spacing:-.01em;margin:0 0 8px}
h2{font-size:22px}
h3{font-size:19px;margin:18px 0 8px}
.sub{color:var(--muted);font-size:15px;line-height:1.5;margin-bottom:18px}
nav{display:flex;gap:14px;margin-bottom:20px;flex-wrap:wrap;align-items:flex-start}
.navgroup{display:flex;gap:6px;align-items:center;flex-wrap:wrap}
.navlabel{font-size:11px;letter-spacing:.04em;text-transform:uppercase;color:oklch(58% .01 250);margin-right:2px}
nav a{color:var(--text);text-decoration:none;padding:7px 13px;border:1px solid var(--line);border-radius:8px;font-size:15px}
nav a.on{background:var(--panel)}
.grid{display:grid;grid-template-columns:repeat(auto-fit,minmax(180px,1fr));gap:16px}
.card{font-size:15.5px;background:var(--panel);border-radius:12px;padding:16px}
.k{color:var(--muted);font-size:13px}.v{font-size:26px;font-weight:600;margin-top:4px}
table{width:100%;border-collapse:collapse;font-size:14px}
th,td{text-align:left;padding:8px;border-bottom:1px solid var(--line)}
th{color:var(--muted);font-weight:500}
.strip{display:flex;gap:8px;flex-wrap:wrap;margin-bottom:16px}
.pill{font-size:13px;padding:5px 10px;border-radius:999px;border:1px solid var(--line);color:var(--muted)}
.tf{display:inline-block;padding:5px 10px;border:1px solid var(--line);border-radius:8px;
  color:var(--text);text-decoration:none;font-size:13px;margin:2px}
.tf.on{background:oklch(28% .01 250);font-weight:600}
.strip{display:flex;gap:6px;flex-wrap:wrap;margin:0 0 10px}
.pill.ok{color:oklch(80% .12 150);border-color:oklch(50% .08 150)}
.pill.crit{color:oklch(78% .16 25);border-color:oklch(55% .15 25)}
[data-tip]{position:relative;cursor:help}
[data-tip]:hover::after{content:attr(data-tip);position:absolute;left:0;top:110%;
background:oklch(20% .01 250);border:1px solid oklch(35% .01 250);border-radius:8px;
padding:8px 10px;font-size:12px;line-height:1.4;max-width:320px;z-index:60;color:oklch(92% .01 250)}
.empty{color:var(--muted);padding:24px;border:1px dashed var(--line);border-radius:12px}

.bottomnav{display:none}
.buy,.sell{font-weight:600}
@media (max-width: 900px){
  .bottomnav{display:flex;position:fixed;left:0;right:0;bottom:0;z-index:90;
    background:var(--panel);border-top:1px solid var(--line);padding:6px 4px;
    justify-content:space-around}
  .bottomnav a{color:var(--muted);text-decoration:none;font-size:11px;text-align:center;
    padding:4px 6px;border-radius:8px;flex:1}
  .bottomnav a.on{color:var(--text);background:var(--panel2, oklch(27% 0 0))}
  body{padding-bottom:56px}
}
@media (max-width: 640px){
  body{padding:0 16px 24px}
  main{padding:20px 0 24px !important}
  .content{padding:20px 16px 24px !important}
  .grid{grid-template-columns:1fr !important}
  main table, .content table{font-size:15px;display:block;max-width:100%;overflow-x:auto}
  .card, .mcard{min-width:0}
  table{width:100%}
  .content{margin-left:0 !important;padding:12px}
  .sidebar{display:none}
  .sideToggle{display:none}
}
"""


def _load_state() -> dict | None:
    """None = журнала нет. Это не «ноль позиций», а отсутствие данных."""
    return _json(STATE, None)


def status() -> dict:
    data = store.summary()
    st = _load_state()
    return {"project": "trade-portable", "version": VERSION, "state": "paper",
            "journal_available": st is not None,
            "positions": len(st.get("positions", [])) if st else None,
            "trades_today": (st or {}).get("trades_today") if st else None,
            "drawdown_pct": (st or {}).get("drawdown_pct") if st else None,
            "equity": (st or {}).get("equity") if st else None,
            "last_cycle": (st or {}).get("last_cycle") if st else None,
            "stop": killswitch.stopped(),
            "data_files": data["files"], "data_rows": data["rows"],
            "data_ts": data["last"], "checked": datetime.now(timezone.utc)
            .isoformat(timespec="minutes")}


def _redirect(handler, location: str, cookie: str = "") -> None:
    # Заголовки HTTP — только ASCII: кириллица в Location рвала соединение
    # (проверено: кнопки «ответ обучения» и пустая форма ставки давали RemoteDisconnected).
    handler.send_response(303)
    handler.send_header("Location", quote(location, safe="/?=&:+"))
    if cookie:
        handler.send_header("Set-Cookie", cookie)
    handler.send_header("Content-Length", "0")
    handler.end_headers()


def _cookies(handler) -> dict:
    raw = handler.headers.get("Cookie") or ""
    out = {}
    for part in raw.split(";"):
        if "=" in part:
            key, value = part.strip().split("=", 1)
            out[key] = value
    return out


def _authed(handler) -> bool:
    return _session_ok(_cookies(handler).get("tp_sid", ""))


def _new_session() -> str:
    token = secrets.token_hex(16)
    SESSIONS[token] = time.time() + SESSION_TTL
    return token


def _session_ok(token: str) -> bool:
    expires = SESSIONS.get(token or "")
    if not expires:
        return False
    if expires < time.time():
        SESSIONS.pop(token, None)
        return False
    return True


def _num(value, unit: str = "") -> str:
    return "нет данных" if value is None else f"{value}{unit}"


def _capital_line_disabled() -> str:
    """Капитал на каждой странице: тестовый и реальный раздельно, с переходом в настройки."""
    acc = accounts.load()
    paper = (_load_state() or {}).get("equity")
    real = acc["real"]
    real_txt = ("не подключён" if not real["connected"]
                else f"{real['balance']:,.0f} {real['currency']}".replace(",", " "))
    paper_txt = "нет данных" if paper is None else f"{paper:,.0f}".replace(",", " ")
    return (f'<div class="sub" style="margin:-4px 0 10px">капитал paper: <b>{paper_txt}</b> · '
            f'реальный: <b>{html.escape(real_txt)}</b> · '
            f'<a href="/settings?tab=trade">настроить</a></div>')


from app.ui.assets import (LEFT_CSS as _LEFT_CSS, sidebar_html as _sidebar_html,
                           SIDEBAR_TOGGLE as _SIDEBAR_TOGGLE)
from app.ui.market import MARKET_CSS as _MARKET_CSS


def _shell(title, active, body):
    s = status()
    stop_now = s["stop"]
    brain_now = "готов" if _probe(CONFIG["ports"]["brain"]) else "не поднят"
    bot_now = "нет данных"
    _bot_cfg = (CONFIG.get("bot") or {})
    if str(_bot_cfg.get("mode", "local")).lower() == "cloud" and _bot_cfg.get("url"):
        bot_now = "жив (облако)" if _cloud_bot_ok(str(_bot_cfg["url"])) else "облако не отвечает"
    else:
        _pid = ROOT / "logs" / "bot.pid"
        if _pid.exists():
            try:
                bot_now = ("жив" if _pid_alive(int(_pid.read_text(encoding="utf-8").strip()))
                           else "не отвечает")
            except ValueError:
                pass
    data_now = dash.msk(s["data_ts"]) if s.get("data_ts") else "нет"
    checked_now = dash.msk(s.get("checked"))
    return f"""<!doctype html><html lang="ru"><meta charset="utf-8">
<title>{title} — trade-portable</title><style>{CSS}{_LEFT_CSS}{_MARKET_CSS}</style>
{_SIDEBAR_TOGGLE}
{_sidebar_html(active)}
<main class="content">
<h1>{title}</h1>
<input type="checkbox" id="gstripChk" hidden>
<label for="gstripChk" class="pill" style="cursor:pointer;margin-bottom:8px">▾ статусы</label>
<div class="gstrip">
  <span class="pill {'crit' if stop_now else 'ok'}">торги: {'ОСТАНОВЛЕНЫ' if stop_now else 'разрешены'}</span>
  <span class="pill">мозг: {brain_now}</span>
  <span class="pill">бот: {bot_now}</span>
  <span class="pill">данные: {data_now}</span>
  <span class="pill">сводка: {checked_now}</span>
</div>
<nav class="bottomnav">
  <a href="/market" class="{'on' if active == '/market' else ''}">Рынок</a>
  <a href="/chart" class="{'on' if active == '/chart' else ''}">График</a>
  <a href="/events" class="{'on' if active == '/events' else ''}">Ставки</a>
  <a href="/positions" class="{'on' if active == '/positions' else ''}">Портфель</a>
  <a href="/settings" class="{'on' if active == '/settings' else ''}">Ещё</a>
</nav>
<div id="palette" style="display:none;position:fixed;inset:0;background:oklch(10% .01 250 / .75);
  z-index:120;align-items:flex-start;justify-content:center">
  <div style="margin-top:8vh;width:min(720px,92vw);background:oklch(22% .01 250);
    border:1px solid oklch(32% .01 250);border-radius:14px;padding:14px">
    <input id="pq" placeholder="Поиск: тикер или название (Ctrl+K)" autocomplete="off"
      style="width:100%;padding:12px;font-size:16px;background:oklch(17% .01 250);color:inherit;
      border:1px solid oklch(34% .01 250);border-radius:10px">
    <div id="pf" style="display:flex;gap:6px;flex-wrap:wrap;margin:10px 0 6px"></div>
    <div id="pr" style="max-height:46vh;overflow:auto"></div>
    <div style="display:flex;gap:10px;font-size:11.5px;color:oklch(60% .01 250);margin-top:8px">
      <span>↑↓ выбор</span><span>Enter — открыть</span><span>Esc — закрыть</span>
    </div>
  </div>
</div>
<script src="/static/palette.js"></script>
{body}</main>
</html>"""


def _capital_line_disabled() -> str:
    """Капитал на каждой странице: тестовый и реальный раздельно, с переходом в настройки."""
    acc = accounts.load()
    paper = (_load_state() or {}).get("equity")
    real = acc["real"]
    real_txt = ("не подключён" if not real["connected"]
                else f"{real['balance']:,.0f} {real['currency']}".replace(",", " "))
    paper_txt = "нет данных" if paper is None else f"{paper:,.0f}".replace(",", " ")
    return (f'<div class="sub" style="margin:-4px 0 10px">капитал paper: <b>{paper_txt}</b> · '
            f'реальный: <b>{html.escape(real_txt)}</b> · '
            f'<a href="/settings?tab=trade">настроить</a></div>')


def page_dashboard() -> str:
    s = status()
    st = _load_state() or {}
    acc = accounts.load()
    brain_ok = _probe(CONFIG["ports"]["brain"])
    # В облачном режиме бот живёт на хостинге, локального pid-файла нет:
    # проверяем его /health (кэш 60 с, чтобы панель не тормозила).
    bot_cfg = (CONFIG.get("bot") or {})
    bot_ok = False
    if str(bot_cfg.get("mode", "local")).lower() == "cloud" and bot_cfg.get("url"):
        bot_ok = _cloud_bot_ok(str(bot_cfg["url"]))
    else:
        pid_file = ROOT / "logs" / "bot.pid"
        if pid_file.exists():
            try:
                bot_ok = _pid_alive(int(pid_file.read_text(encoding="utf-8").strip()))
            except ValueError:
                bot_ok = False
    return overview.render({
        "status": s, "state": st, "deposit": (CONFIG.get("paper") or {}).get("deposit", 100000),
        "max_trades": CONFIG["limits"]["max_trades_per_day"],
        "max_dd": CONFIG["limits"]["max_total_drawdown_r"],
        "data_time": s.get("data_ts") and dash.msk(s["data_ts"]),
        "checked": dash.msk(s.get("checked")), "version": VERSION,
        "brain_ok": brain_ok, "bot_ok": bot_ok,
        "real_text": (f"{acc['real']['balance']:,.0f}".replace(",", " ") if acc["real"]["connected"]
                      else ("не подключён" if not acc["real"]["balance"] else
                            f"{acc['real']['balance']:,.0f}".replace(",", " ") + " (вручную)")),
        "real_currency": acc["real"].get("currency", "RUB")})
    # старая вёрстка оставлена ниже как резерв (не вызывается)


def _legacy_dashboard() -> str:
    s = status()
    st = _load_state() or {}
    brain = "готов" if _probe(CONFIG["ports"]["brain"]) else "не поднят"
    bot = "нет данных"
    pid_file = ROOT / "logs" / "bot.pid"
    if pid_file.exists():
        try:
            bot_pid = int(pid_file.read_text(encoding="utf-8").strip())
            bot = f"жив ({bot_pid})" if _pid_alive(bot_pid) else "не отвечает"
        except ValueError:
            pass
    body = dash.render({
        "stop": s["stop"], "positions": s["positions"],
        "trades_today": s["trades_today"], "drawdown_pct": s["drawdown_pct"],
        "equity": s["equity"], "journal": st.get("journal") or [],
        "equity_curve": st.get("equity_curve") or [],
        "drift": st.get("drift_report") or {},
        "hits": (st.get("protections") or {}).get("hits") or {},
        "data_ts": s["data_ts"], "data_rows": s["data_rows"],
        "checked": s["checked"], "brain": brain, "bot": bot,
        "limits": CONFIG["limits"],
        "deposit": (CONFIG.get("paper") or {}).get("deposit", 100000),
    })
    body += ('<div class="grid" style="margin-top:16px;grid-template-columns:repeat(auto-fit,minmax(220px,1fr))">'
             '<a class="card" href="/chart" style="text-decoration:none;color:inherit">'
             '<div class="k">Терминал</div><div class="v">График · стакан · заявка</div></a>'
             '<a class="card" href="/events" style="text-decoration:none;color:inherit">'
             '<div class="k">События</div><div class="v">Линия · купон</div></a>'
             '<a class="card" href="/journal" style="text-decoration:none;color:inherit">'
             '<div class="k">Журнал</div><div class="v">Сделки и P&L</div></a></div>')
    return _shell("Трейдинг — локальная панель", "/", body)


def _table(rows, cols):
    if not rows:
        return '<div class="empty">Нет данных: журнал пуст. Это не ноль, а отсутствие записей.</div>'
    head = "".join(f"<th>{c}</th>" for c in cols)
    body = "".join("<tr>" + "".join(f"<td>{r.get(c, '')}</td>" for c in cols) + "</tr>" for r in rows)
    return f"<table><tr>{head}</tr>{body}</table>"


def _tinvest_block() -> str:
    """Реальный портфель из Т-Инвестиций (read-only). Пусто = счёт пуст, это факт."""
    from app.data import tinvest
    summ = tinvest.summary()
    if "error" in summ:
        return (f'<div class="card" style="margin-top:14px"><div class="k">Реальный портфель '
                f'(Т-Инвестиции)</div><div class="sub">{html.escape(str(summ["error"]))}</div></div>')
    rows = "".join(
        f'<tr><td style="padding:4px 8px">{html.escape(str(p["ticker"]))}</td>'
        f'<td style="padding:4px 8px">{html.escape(str(p["name"]))}</td>'
        f'<td align="right" style="padding:4px 8px">{p["qty"]}</td>'
        f'<td align="right" style="padding:4px 8px">{p["price"]}</td></tr>' for p in summ["positions"])
    total_html = (f'<div style="font-size:22px;font-weight:700;margin-top:6px">'
                  f'{summ.get("total_rub", 0)} ₽</div>' if summ.get("total_rub") else "")
    positions_html = ('<table style="width:100%;border-collapse:collapse;margin-top:8px">'
                      '<tr><th align="left">тикер</th><th align="left">название</th>'
                      '<th align="right">кол-во</th><th align="right">цена</th></tr>'
                      + (rows or '<tr><td colspan=4 class="sub">позиций нет — счёт пуст</td></tr>')
                      + '</table>') if summ.get("positions") else         '<div class="sub" style="margin-top:6px">позиций нет — счёт пуст</div>'
    return (f'<div class="card" style="margin-top:14px">'
            f'<div class="k">Реальный портфель (Т-Инвестиции)</div>'
            f'<div class="sub">счета: {html.escape(", ".join(summ.get("accounts") or ["—"]))} · '
            f'источник: REST T-Invest API (read-only)</div>{total_html}{positions_html}</div>')


def page_positions() -> str:
    st = _load_state() or {}
    from app.data import tinvest
    block = _tinvest_block() if tinvest.token() else ""
    return _shell("Позиции", "/positions",
                  _table(st.get("positions", []), ["ticker", "entry", "stop", "target", "status"])
                  + block)


def page_journal() -> str:
    st = _load_state() or {}
    rows_all = st.get("journal") or []
    deals = len(rows_all)
    wins = sum(1 for r in rows_all if r.get("outcome") == 1)
    pnls = [float(r["pnl"]) for r in rows_all if isinstance(r.get("pnl"), (int, float))]
    total_pnl = round(sum(pnls), 2) if pnls else None
    kpi = (f'<div class="grid"><div class="card"><div class="k">Сделок</div><div class="v">{deals}</div></div>'
           f'<div class="card"><div class="k">Побед</div><div class="v">{wins}</div>'
           f'<div class="sub">hit {wins / deals:.1%}</div></div>' if deals else "")
    if deals:
        kpi += (f'<div class="card"><div class="k">Сумма P&L</div><div class="v">{_num(total_pnl, "%")}</div>'
                f'<div class="sub">по закрытым сделкам paper</div></div>'
                f'<div class="card"><div class="k">Последние 20</div>'
                f'<div class="v">{sum(1 for r in rows_all[-20:] if r.get("outcome") == 1)}</div>'
                f'<div class="sub">побед из {len(rows_all[-20:])}</div></div></div>')
    else:
        kpi = ('<div class="empty">Сделок нет: журнал пуст. Числа появятся после первого '
               'закрытого цикла — это не нулевая доходность.</div>')
    rows = []
    for row in st.get("journal", []):
        rows.append({**row, "почему": f'<a href="/why?ts={row.get("ts", "")}'
                                        f'&ticker={row.get("ticker", "")}">объяснить</a>'})
    if not rows:
        return _shell("Журнал решений", "/journal", kpi)
    body = _table(rows, ["ts", "ticker", "p", "outcome", "note", "почему"])
    body += '<div class="sub" style="margin-top:12px"><a href="/journal.csv">Скачать журнал CSV</a></div>'
    return _shell("Журнал решений", "/journal", kpi + body)


def page_why(ts: str = "", ticker: str = "") -> str:
    """Объяснение сделки мозгом — по факту из журнала, а не по «памяти» модели."""
    st = _load_state() or {}
    rows = [r for r in st.get("journal", [])
            if (not ticker or r.get("ticker") == ticker) and (not ts or r.get("ts") == ts)]
    if not rows:
        return _shell("Объяснение сделки", "/journal",
                      '<div class="empty">Такой сделки в журнале нет — объяснять нечего.</div>')
    trade = rows[-1]
    facts = ('<div class="card"><div class="k">'
             + html.escape(str(trade.get('ts', ''))) + ' · '
             + html.escape(str(trade.get('ticker', ''))) + '</div><div>'
             + f"p={trade.get('p')} · исход={trade.get('outcome')} · "
             + html.escape(str(trade.get('note', ''))) + '</div></div>')
    from app.llm import client as brain, rag
    try:
        res = brain.explain(trade, st, rag.search(str(trade.get("ticker", "")), k=3))
        facts += (f'<div class="card" style="margin-top:12px"><div class="k">мозг · '
                  f'{res["tok_s"]} ток/с</div><div style="margin-top:8px;white-space:pre-wrap">'
                  f'{html.escape(res["text"])}</div></div>')
    except brain.BrainError as exc:
        facts += (f'<div class="empty" style="margin-top:12px">Мозг не ответил: '
                  f'{html.escape(str(exc))} — факты сделки выше, они точные.</div>')
    return _shell("Почему так вышло", "/journal", facts)


def page_backtest(msg: str = "") -> str:
    cal = _json(ROOT / "data" / "calibration.json", None)
    duel = _json(ROOT / "data" / "duel.json", None)
    prot = _json(ROOT / "data" / "protections.json", None)
    body = f'<div class="sub">{html.escape(msg)}</div>' if msg else ""
    if cal:
        body += (f'<div class="sub">калибровка {dash.msk(cal.get("ts"))} · walk-forward 60/40 · '
                 f'издержки 0,10R уже внутри R-результата</div>')
        body += _table([{"сетап": k, "тест": v.get("n_test"), "hit": v.get("hit_test"),
                         "Brier": v.get("brier"), "ECE": v.get("ece"), "p": v.get("p_train")}
                        for k, v in (cal.get("runs") or {}).items()],
                       ["сетап", "тест", "hit", "Brier", "ECE", "p"])
    else:
        body += '<div class="empty">Калибровки нет: /calib → «Пересчитать на складе».</div>'
    if prot:
        body += '<div class="sub" style="margin-top:16px">защиты в бэктесте (тот же движок, что в live)</div>'
        body += _table([{"сетап": k, "событий": v.get("events"), "ожидание R": v.get("expectancy_R"),
                         "стоп-серия": (v.get("protections") or {}).get("hits", {}).get("StoplossGuard"),
                         "кулдаун": (v.get("protections") or {}).get("hits", {}).get("CooldownPeriod")}
                        for k, v in (prot.get("runs") or {}).items()],
                       ["сетап", "событий", "ожидание R", "стоп-серия", "кулдаун"])
    if duel:
        body += '<div class="sub" style="margin-top:16px">A/B: те же сигналы, другие выходы</div>'
        body += _table([{"сетап": k, "n": v.get("n"), "diff R": v.get("diff"),
                         "CI": f"{v.get('ci_low')} … {v.get('ci_high')}", "вердикт": v.get("verdict")}
                        for k, v in (duel.get("runs") or {}).items()],
                       ["сетап", "n", "diff R", "CI", "вердикт"])
    body += ('<form method="post" action="/backtest/run" style="margin:6px 0">'
             '<button style="padding:8px 14px">Пересчитать бэктест (paper + A/B)</button></form>')
    body += ('<div class="sub" style="margin-top:16px">Осторожно: Sharpe выше 2–3 в бэктесте '
             'почти всегда ошибка методологии, поэтому его здесь нет намеренно.</div>')
    return _shell("Бэктест", "/backtest", body)


def _svg_depth(book: dict) -> str:
    """Глубина рынка: накопленный объём бидов и асков. Цена — X, объём — Y."""
    w, h, pad = 720, 220, 28
    bids = sorted(book["bids"], key=lambda x: -x[0])
    asks = sorted(book["asks"], key=lambda x: x[0])
    if not bids or not asks:
        return ""
    cum_b, acc = [], 0.0
    for price, vol in bids:
        acc += vol
        cum_b.append((price, acc))
    cum_a, acc = [], 0.0
    for price, vol in asks:
        acc += vol
        cum_a.append((price, acc))
    prices = [p for p, _ in cum_b + cum_a]
    vols = [v for _, v in cum_b + cum_a]
    lo_p, hi_p = min(prices), max(prices)
    hi_v = max(vols) or 1.0

    def xy(price: float, vol: float) -> str:
        x = pad + (w - 2 * pad) * ((price - lo_p) / ((hi_p - lo_p) or 1.0))
        y = h - pad - (h - 2 * pad) * (vol / hi_v)
        return f"{x:.1f},{y:.1f}"

    bid_pts = " ".join(xy(p, v) for p, v in cum_b)
    ask_pts = " ".join(xy(p, v) for p, v in cum_a)
    mid_x = xy(book["mid"], 0).split(",")[0]
    return f'''<svg viewBox="0 0 {w} {h}" style="width:100%;height:auto;margin-top:12px" role="img">
<rect width="{w}" height="{h}" fill="oklch(23% .01 250)" rx="12"/>
<polyline points="{bid_pts}" fill="none" stroke="oklch(72% .13 150)" stroke-width="2"/>
<polyline points="{ask_pts}" fill="none" stroke="oklch(68% .15 25)" stroke-width="2"/>
<line x1="{mid_x}" y1="{pad}" x2="{mid_x}" y2="{h - pad}" stroke="oklch(45% .01 250)" stroke-dasharray="3 3"/>
<text x="{pad}" y="16" fill="oklch(65% .01 250)" font-size="12">биды — зелёный · аски — красный · объём накопленный</text>
</svg>'''


def page_dom(ticker: str = "") -> str:
    if ticker.upper() in CONFIG["tickers"]:
        return _shell(f"Стакан/лента: {ticker.upper()}", "/dom", domviews.stock_view(ticker.upper()))
    cfg = CONFIG.get("dom") or {}
    try:
        book = depth.fetch(cfg.get("pair", "XBTUSD"), int(cfg.get("depth", 8)))
    except depth.DepthError as exc:
        return _shell("Стакан", "/dom",
                      f'<div class="empty">{html.escape(str(exc))}.</div>')
    kpi = f'''<div class="grid">
<div class="card"><div class="k">Пара</div><div class="v">{book["pair"]}</div></div>
<div class="card"><div class="k">Спред, б.п.</div><div class="v">{book["spread_bp"]}</div></div>
<div class="card"><div class="k">Перевес объёма</div><div class="v">{depth.imbalance(book):+.2f}</div></div>
<div class="card"><div class="k">Источник</div><div class="v">{book["source"]}</div></div></div>'''
    chart = _svg_depth(book)
    asks = [{"цена": p, "объём": v} for p, v in book["asks"]][::-1]
    bids = [{"цена": p, "объём": v} for p, v in book["bids"]]
    price = ('<div class="card" style="margin-top:12px"><div class="k">Свечи 1ч (Kraken, '
             'публично, офлайн-бандл)</div><div id="candles" style="height:320px"></div>'
             '<div id="chart-note" class="sub"></div></div>'
             '<script src="/static/lightweight-charts.js"></script>'
             '<script>fetch("/api/ohlc").then(r=>r.json()).then(rows=>{'
             'const el=document.getElementById("candles"),note=document.getElementById("chart-note");'
             'if(!rows.length){note.textContent="Биржа не отдала свечи.";return;}'
             'const chart=LightweightCharts.createChart(el,{layout:{background:{color:"oklch(23% .01 250)"},'
             'textColor:"oklch(94% .01 250)"},grid:{vertLines:{color:"oklch(30% .01 250)"},'
             'horzLines:{color:"oklch(30% .01 250)"}},rightPriceScale:{borderColor:"oklch(30% .01 250)"},'
             'timeScale:{borderColor:"oklch(30% .01 250)"}});'
             'const s=chart.addCandlestickSeries({upColor:"oklch(72% .13 150)",downColor:"oklch(68% .15 25)",'
             'borderUpColor:"oklch(72% .13 150)",borderDownColor:"oklch(68% .15 25)",'
             'wickUpColor:"oklch(72% .13 150)",wickDownColor:"oklch(68% .15 25)"});'
             's.setData(rows);chart.timeScale().fitContent();'
             'note.textContent="свечей: "+rows.length+" · lightweight-charts 4.1.3 (локально)";'
             '}).catch(()=>{document.getElementById("chart-note").textContent="Свечи недоступны.";});</script>')
    body = kpi + chart + price + '<div class="grid" style="margin-top:16px;grid-template-columns:1fr 1fr">'
    body += '<div><div class="k">Аски (продавцы)</div>' + _table(asks, ["цена", "объём"]) + '</div>'
    body += '<div><div class="k">Биды (покупатели)</div>' + _table(bids, ["цена", "объём"]) + '</div></div>'
    body += (f'<div class="sub" style="margin-top:12px">снимок на {book["ts"]} UTC · '
             'MOEX-стакан без подписки ALGOPACK недоступен, поэтому панель работает на крипте '
             '(бесплатный публичный источник, без ключа).</div>')
    return _shell("Стакан (DOM)", "/dom", body)


def page_drift() -> str:
    st = _load_state() or {}
    rep = st.get("drift_report") or {}
    if not rep:
        return _shell("Дрейф", "/drift",
                      '<div class="empty">Детекторы ещё не получали данных: нужен хотя бы один '
                      'закрытый цикл с сделками (python tools/paper_cycle.py).</div>')
    event = st.get("drift_event") or {}
    body = f'''<div class="grid">
<div class="card"><div class="k">Наблюдений</div><div class="v">{rep.get("seen", 0)}</div></div>
<div class="card"><div class="k">Тревог</div><div class="v">{rep.get("alarms", 0)}</div></div>
<div class="card"><div class="k">Последняя</div><div class="v">{rep.get("detected_at") or "нет"}</div></div>
<div class="card"><div class="k">Голосов нужно</div><div class="v">{rep.get("votes", 2)} из 3</div></div></div>'''
    rows = [{"детектор": k, "срабатываний": v.get("срабатываний")}
            for k, v in (rep.get("detectors") or {}).items()]
    body += _table(rows, ["детектор", "срабатываний"])
    if event:
        body += (f'<div class="empty" style="margin-top:12px">Последняя тревога: {event.get("ts")} · '
                 f'детекторы: {", ".join(event.get("votes") or [])} · '
                 f'наблюдение {event.get("seen")}</div>')
    body += ('<div class="sub" style="margin-top:12px">Поток — исходы сделок (1 = убыток). '
             'Тревога означает: серия перестала быть похожа на базовую, пора перекалибровать. '
             'Сама по себе она ничего не покупает и не продаёт.</div>')
    return _shell("Дрейф", "/drift", body)


def page_news(digest: bool = False) -> str:
    from app.data import news as news_db
    rows = news_db.latest(15)
    if not rows:
        return _shell("Новости", "/news",
                      '<div class="empty">База пуста: python tools/news_fetch.py</div>')
    body = (f'<div class="sub">в базе {news_db.count()} новостей · последняя '
            f'{rows[0]["ts"][:16]} · источники: '
            f'{len({r["source"] for r in rows})}</div>')
    if digest:
        from app.llm import client as brain
        try:
            res = brain.ask("Перечисли 3–5 тем, которые есть только в этих заголовках. "
                                    "Формат: «N) тема — источник: заголовок дословно». "
                                    "Запрещено добавлять темы, которых нет в заголовках.",
                            rows[:10], _load_state() or {}, max_tokens=320)
            checked = brain.grounded_lines(res["text"], rows[:10])
            shown = checked["text"] or "модель не привязалась к заголовкам — текст отброшен"
            body += (f'<div class="card" style="margin-bottom:12px"><div class="k">дайджест мозга · '
                     f'{res["tok_s"]} ток/с · отброшено строк без опоры в данных: '
                     f'{checked["dropped"]}</div><div style="margin-top:8px;white-space:pre-wrap">'
                     f'{html.escape(shown)}</div></div>')
        except brain.BrainError as exc:
            body += f'<div class="empty">Мозг не ответил: {html.escape(str(exc))}</div>'
    body += '<form method="get" action="/news"><button name="digest" value="1" style="padding:8px 14px">Дайджест мозгом</button></form>'
    body += _table([{"ts": r["ts"][:16], "source": r["source"], "title": r["title"]} for r in rows],
                   ["ts", "source", "title"])
    return _shell("Новости", "/news", body)


def journal_csv() -> str:
    st = _load_state() or {}
    buf = io.StringIO()
    writer = csv.writer(buf, delimiter=";")
    writer.writerow(["ts", "ticker", "p", "outcome", "note"])
    for row in st.get("journal", []):
        writer.writerow([row.get("ts", ""), row.get("ticker", ""), row.get("p", ""),
                         row.get("outcome", ""), row.get("note", "")])
    return buf.getvalue()


def _symbol_options() -> str:
    """Полный каталог MOEX + крипта для выпадающего списка и поиска в терминале."""
    try:
        data = moex_catalog.build()
    except Exception:            # noqa: BLE001
        data = {}
    labels = {"stocks": "Акции MOEX", "currency": "Валюта", "index": "Индексы",
              "futures": "Фьючерсы"}
    parts = ['<optgroup label="Крипта (живой WS)">'
             '<option>BTCUSDT</option><option>ETHUSDT</option><option>SOLUSDT</option>'
             '<option>BNBUSDT</option><option>XRPUSDT</option></optgroup>']
    for key, label in labels.items():
        items = data.get(key) or []
        if not items:
            continue
        opts = "".join(f'<option value="{html.escape(i["symbol"])}">'
                       f'{html.escape(i["symbol"])} — {html.escape(i.get("name") or "")}</option>'
                       for i in items)
        parts.append(f'<optgroup label="{label}">{opts}</optgroup>')
    return "".join(parts)


def page_chart(ticker: str = "", tf: str = "") -> str:
    """Терминал v4 (canvas-рисование, алерты, DOM, лента) из static/terminal.html."""
    asset = ROOT / "app" / "ui" / "static" / "terminal.html"
    try:
        text = asset.read_text(encoding="utf-8")
        text = text.replace("<!--SYMBOLS-->", _symbol_options())
        from app.ui.assets import sidebar_items as _sidebar_items
        text = text.replace("<!--SIDEBAR-->", _sidebar_items("/chart"))
        if ticker:
            import re as _re
            text = _re.sub(r'let SYM="[^"]*"', f'let SYM="{ticker.upper()}"', text, count=1)
            text = _re.sub(r'let TF="[^"]*"', f'let TF="{tf or "1m"}"', text, count=1)
        return text
    except OSError:
        return _shell("График", "/chart",
                      '<div class="empty">Нет файла app/ui/static/terminal.html</div>')


def page_terminal(ticker: str = "", note: str = "") -> str:
    st = _load_state() or {}
    tick = (ticker or "").upper() or (CONFIG["tickers"][0] if CONFIG["tickers"] else "")
    book = ""
    if tick in CONFIG["tickers"]:
        try:
            rows = tape.trades(tick, limit=10)
            book = _table([{"время": r["time"], "цена": r["price"], "объём": r["qty"],
                            "сторона": "покупка" if r["side"].upper().startswith("B") else "продажа"}
                           for r in reversed(rows)], ["время", "цена", "объём", "сторона"]) if rows else                 '<div class="empty">Сделок нет: рынок закрыт (ISS отдаёт текущую сессию).</div>'
        except Exception:
            book = '<div class="empty">Лента недоступна: ISS не ответил.</div>'
    market_cfg = CONFIG.get("terminal") or {}
    items = ([{"sym": s, "market": "stock"} for s in market_cfg.get("stocks", CONFIG["tickers"])]
             + [{"sym": s, "market": "futures"} for s in market_cfg.get("futures", [])]
             + [{"sym": s, "market": "crypto"} for s in market_cfg.get("crypto", [])])
    body = terminal.render({
        "tickers": items, "ticker": tick,
        "positions": st.get("positions") or [], "equity": st.get("equity"),
        "drawdown": st.get("drawdown_pct"), "book_html": book, "order_note": note})
    return _shell("Терминал", "/terminal", body)


def page_events(sid: str, league: str = "", stake: float | None = None,
                top: bool = False) -> str:
    rows, source = [], ""
    try:
        rows = liveodds.live_moneyline(20)
        source = "Pinnacle (live)" if rows else ""
    except Exception:
        rows = []
    try:
        from app.bet import oddsapi
        extra = oddsapi.best_lines()
        if extra:
            seen = {(r["home"].lower(), r["away"].lower()) for r in rows}
            fresh = [r for r in extra if (r["home"].lower(), r["away"].lower()) not in seen]
            rows = (rows + fresh)[:40]
            source = (source + " + The Odds API") if source else "The Odds API"
    except Exception:                    # noqa: BLE001 — лимит/сеть
        pass
    if not rows:                      # фолбэк: наш архив закрывающих кэфов
        try:
            sample = lines.sample(12)
            rows = [{"start": f"{r['date']} 00:00", "league": r["league"],
                     "home": r["match"].split(" — ")[0], "away": r["match"].split(" — ")[-1],
                     "odds": [r["h"], r["d"], r["a"]]} for r in sample if r.get("h")]
            source = "архив football-data (live недоступен)"
        except Exception:
            rows = []
    hist_movers, hist_stats = [], {}
    try:
        from app.bet import history as odds_hist
        odds_hist.record(rows)                 # копим ряд «время → кэф» (только изменения)
        hist_movers = odds_hist.movers(24, 3.0, 6)
        for m in hist_movers:
            m["series"] = [round(v, 3) for _, v in odds_hist.series(m["event"], m["outcome"], 40)]
        hist_stats = odds_hist.stats()
    except Exception:                          # noqa: BLE001
        hist_movers, hist_stats = [], {}
    moves, moves_since = [], ""
    try:
        from app.bet import movement
        moves = movement.observe(rows)
        moves_since = movement.since()
    except Exception:                       # noqa: BLE001
        moves, moves_since = [], ""
    if top:
        from app.bet.feed import is_top
        rows = [r for r in rows if is_top(r.get("league", ""))]
    feed_events, live_rows = [], []
    try:
        from app.bet import feed as bet_feed
        feed_events = bet_feed.events()[:12]
        live_rows = bet_feed.livescore()[:8]
    except Exception:                       # noqa: BLE001 — сеть чужого сервиса
        feed_events, live_rows = [], []
    legs = coupon.legs(sid)
    total = coupon.total_odds(sid) if legs else 0.0
    payout = coupon.payout(sid, stake) if (legs and stake) else None
    return events_view.render({"events": rows, "league": league, "sid": sid,
                               "coupon": legs, "total_odds": total,
                               "stake": stake, "payout": payout, "source": source,
                               "feed_events": feed_events, "live": live_rows,
                               "moves": moves, "moves_since": moves_since, "top": top,
                               "hist_movers": hist_movers, "hist_stats": hist_stats})


def page_bets() -> str:
    st = bets.stats(ROOT / "data" / "bets.db")
    body = _table([{"n": st["n"], "settled": st["settled"], "wins": st["wins"],
                    "hit": st["hit"], "clv": st["clv_mean"], "ev": st["ev_mean"]}],
                  ["n", "settled", "wins", "hit", "clv", "ev"])
    body += '<div class="empty">Ставки — только информация: деньги не участвуют, 18+.</div>'
    line_sum = lines.summary()
    if line_sum["total"]:
        body += (f'<div class="sub" style="margin-top:16px">бесплатная линия: '
                 f'{line_sum["total"]} закрывающих коэффициентов '
                 f'(football-data.co.uk, без ключа)</div>')
        body += _table(lines.sample(8), ["league", "date", "match", "h", "d", "a", "book", "margin"])
    else:
        body += ('<div class="empty" style="margin-top:16px">Линии нет: '
                 'python tools/lines_fetch.py — скачает бесплатный архив коэффициентов.</div>')
    return _shell("Ставки (paper)", "/bets", body)


def _svg_cone(rows: list[tuple[float, float]], mean: float, sigma: float) -> str:
    """Накопленный R против коридора mean·n ± σ·√n: выход за коридор — сигнал деградации."""
    w, h, pad = 720, 240, 26
    values = [0.0]
    for i, (cum, _) in enumerate(rows, start=1):
        values += [cum, mean * i + sigma * math.sqrt(i), mean * i - sigma * math.sqrt(i)]
    lo, hi = min(values), max(values)
    span = (hi - lo) or 1.0

    def xy(i: int, v: float) -> str:
        x = pad + (w - 2 * pad) * (i / max(1, len(rows)))
        y = h - pad - (h - 2 * pad) * ((v - lo) / span)
        return f"{x:.1f},{y:.1f}"

    upper = " ".join(xy(i, mean * i + sigma * math.sqrt(i)) for i in range(1, len(rows) + 1))
    lower = " ".join(xy(i, mean * i - sigma * math.sqrt(i)) for i in range(len(rows), 0, -1))
    actual = " ".join(xy(i, cum) for i, (cum, _) in enumerate(rows, start=1))
    zero_y = xy(0, 0.0).split(",")[1]
    return f'''<svg viewBox="0 0 {w} {h}" style="width:100%;height:auto" role="img">
<rect width="{w}" height="{h}" fill="oklch(23% .01 250)" rx="12"/>
<polygon points="{upper} {lower}" fill="oklch(65% .01 250)" opacity="0.18"/>
<line x1="{pad}" y1="{zero_y}" x2="{w - pad}" y2="{zero_y}" stroke="oklch(40% .01 250)"/>
<polygon points="{upper} {lower}" fill="none" stroke="oklch(65% .01 250)" stroke-width="1"/>
<polyline points="{actual}" fill="none" stroke="oklch(78% .12 200)" stroke-width="2"/>
</svg>'''


def page_risk() -> str:
    st = _load_state() or {}
    rows_raw = (st.get("duel") or {}).get("rows") or []
    if len(rows_raw) < 3:
        n = len(rows_raw)
        return _shell("Риск-профиль", "/risk",
                      f'<div class="empty">Мало данных: {n} сделок. Коридор 1σ строится от 3, '
                      'средние — от 30. Сейчас это не «ноль», а отсутствие истории.</div>')
    rs = [float(a) for a, _ in rows_raw]
    mean = statistics.fmean(rs)
    sigma = statistics.stdev(rs) if len(rs) > 1 else 0.0
    cum, rows = 0.0, []
    for r in rs:
        cum += r
        rows.append((round(cum, 3), r))
    outside = sum(1 for i, (c, _) in enumerate(rows, start=1)
                  if abs(c - mean * i) > sigma * math.sqrt(i))
    body = f'''<div class="grid">
<div class="card"><div class="k">Сделок</div><div class="v">{len(rs)}</div></div>
<div class="card"><div class="k">Среднее, R</div><div class="v">{mean:+.3f}</div></div>
<div class="card"><div class="k">σ, R</div><div class="v">{sigma:.3f}</div></div>
<div class="card"><div class="k">Вне коридора 1σ</div><div class="v">{outside} из {len(rs)}</div></div></div>'''
    body += _svg_cone(rows, mean, sigma)
    body += ('<div class="sub" style="margin-top:10px">Синяя линия — накопленный R по '
             'фактическим сделкам, серый коридор — mean·n ± σ·√n. Выход за коридор '
             'означает, что серия перестала быть похожей на прежнюю (drift), а не «повезло».</div>')
    return _shell("Риск-профиль: коридор 1σ", "/risk", body)


def page_strategies() -> str:
    profiles = _json(ROOT / "config" / "profiles.json", {}) or {}
    if not profiles:
        return _shell("Стратегии", "/strategies",
                      '<div class="empty">config/profiles.json не читается — это дефект, а не «нет данных».</div>')
    cols = ["daily_stop_pct", "max_risk_per_trade_pct", "max_position_pct",
            "max_trades_per_day", "rr_min", "portfolio_heat_pct"]
    rows = [{"profile": k, **{c: v.get(c) for c in cols}} for k, v in profiles.items()]
    body = _table(rows, ["profile"] + cols)
    body += ('<div class="empty" style="margin-top:16px">Профиль — часть конфига: '
             'панель только читает. Смена профиля — правка config/profiles.json + рестарт, '
             'чтобы не было второго источника истины.</div>')
    return _shell("Стратегии и риск-профили", "/strategies", body)


def page_protections() -> str:
    rep = _json(ROOT / "data" / "protections.json", None)
    if not rep:
        return _shell("Защиты", "/protections",
                      '<div class="empty">Отчёта защит нет: прогоните tools/paper_run.py --store.</div>')
    rows = []
    for setup, run in (rep.get("runs") or {}).items():
        p = run.get("protections", {})
        rows.append({"setup": setup, "events": run.get("events"),
                     "expectancy_R": run.get("expectancy_R"),
                     "StoplossGuard": p.get("hits", {}).get("StoplossGuard"),
                     "Cooldown": p.get("hits", {}).get("CooldownPeriod"),
                     "LowProfit": p.get("hits", {}).get("LowProfitPairs"),
                     "MaxDD": p.get("hits", {}).get("MaxDrawdown")})
    body = f'<div class="sub">отчёт от {rep.get("ts", "нет даты")} · {rep.get("source", "")}</div>'
    body += _table(rows, ["setup", "events", "expectancy_R", "StoplossGuard",
                          "Cooldown", "LowProfit", "MaxDD"])
    body += ('<div class="empty" style="margin-top:16px">Столбцы — сколько сигналов '
             'заблокировано защитой. Пауза после серии стопов уменьшает число сделок — '
             'сравнивайте expectancy_R, а не количество.</div>')
    return _shell("Защиты: срабатывания", "/protections", body)


def page_control() -> str:
    s = status()
    st = _load_state() or {}
    bot_pid = None
    pid_file = ROOT / "logs" / "bot.pid"
    if pid_file.exists():
        try:
            bot_pid = int(pid_file.read_text(encoding="utf-8").strip())
        except ValueError:
            bot_pid = None
    rows = [
        {"what": "Kill-switch (data/STOP)",
         "value": "ОСТАНОВЛЕНО" if s["stop"] else "чисто",
         "source": "файл" if s["stop"] else "файла нет"},
        {"what": "Состояние торговли", "value": st.get("trading_state", "нет данных"),
         "source": "data/state.json" if s["journal_available"] else "журнала нет"},
        {"what": "Бот",
         "value": "pid " + str(bot_pid) + (" (жив)" if bot_pid and _pid_alive(bot_pid) else " (не найден)")
         if bot_pid else "нет данных", "source": "logs/bot.pid"},
        {"what": "Мозг " + str(CONFIG["ports"]["brain"]),
         "value": "слушает" if _probe(CONFIG["ports"]["brain"]) else "не поднят",
         "source": "TCP-проверка"},
        {"what": "Панель " + str(CONFIG["ports"]["ui"]), "value": "слушает", "source": "сам сервис"},
    ]
    body = _table(rows, ["what", "value", "source"])
    body += ('<div class="empty" style="margin-top:16px">Кнопок нет намеренно: kill-switch '
             'включается файлом data/STOP (команда бота /stop) — панель только показывает '
             'фактическое состояние и время проверки.</div>')
    return _shell("Управление", "/control", body)


def page_ai(query: str = "", ask: str = "") -> str:
    brain = CONFIG["brain"]
    model = ROOT / brain["model"]
    rag = ROOT / "data" / "news.db"
    rows = [
        {"what": "Сервер модели", "value": "слушает" if _probe(CONFIG["ports"]["brain"]) else "не поднят",
         "source": f"127.0.0.1:{CONFIG['ports']['brain']}"},
        {"what": "Файл модели", "value": "есть" if model.exists() else "нет файла",
         "source": brain["model"]},
        {"what": "Контекст", "value": str(brain["ctx"]), "source": "config/app.json"},
        {"what": "База новостей (RAG)",
         "value": (str(rag.stat().st_size) + " Б") if rag.exists() else "нет базы",
         "source": "data/news.db"},
    ]
    body = _table(rows, ["what", "value", "source"])
    if rag.exists():
        from app.data import news as news_db
        from app.llm.rag import search as rag_search
        body += f'<div class="sub" style="margin-top:16px">новостей в базе: {news_db.count()}'
        last = news_db.latest(1)
        body += f' · последняя: {(last[0]["ts"] if last else "нет")}</div>'
        body += ('<form method="get" action="/ai" style="margin:12px 0">'
                 '<input name="q" value="' + html.escape(query, quote=True) + '" '
                 'placeholder="поиск по новостям, например: дивиденды" style="padding:8px;width:38%;'
                 'background:oklch(23% .01 250);color:inherit;border:1px solid oklch(30% .01 250);'
                 'border-radius:8px"> <button style="padding:8px 14px">Найти</button>'
                 '</form>')
        body += ('<form method="get" action="/ai" style="margin:0 0 12px">'
                 '<input name="ask" value="' + html.escape(ask, quote=True) + '" '
                 'placeholder="вопрос к мозгу, например: что нового по санкциям?" '
                 'style="padding:8px;width:60%;background:oklch(23% .01 250);color:inherit;'
                 'border:1px solid oklch(30% .01 250);border-radius:8px"> '
                 '<button style="padding:8px 14px">Спросить</button></form>')
        if ask:
            from app.llm import client as brain
            rows_ctx = rag_search(ask, k=4)
            try:
                res = brain.ask(ask, rows_ctx, _load_state() or {})
                body += (f'<div class="card" style="margin-bottom:12px"><div class="k">мозг · '
                         f'{res["tokens"]} ток · {res["tok_s"]} ток/с · {res["seconds"]} с</div>'
                         f'<div style="margin-top:8px;white-space:pre-wrap">{html.escape(res["text"])}</div></div>')
            except brain.BrainError as exc:
                body += (f'<div class="empty">Мозг не ответил: {html.escape(str(exc))}. '
                         f'Мозг общий с Jarvis (порт 8090); поднимается START_BRAIN.bat.</div>')
        if query:
            hits = rag_search(query, k=5)
            if hits:
                body += _table([{"score": h["score"], "ts": h["ts"], "source": h["source"],
                                 "title": h["title"]} for h in hits],
                               ["score", "ts", "source", "title"])
            else:
                body += '<div class="empty">По запросу ничего: база есть, совпадений нет.</div>'
    body += ('<div class="empty" style="margin-top:16px">Роль модели: разбор новостей, '
             'объяснение решений ядра, диалог. Торговых решений LLM не принимает — '
             'вердикт выносит только risk.evaluate.</div>')
    return _shell("AI-панель", "/ai", body)


def page_duel() -> str:
    rep = _json(ROOT / "data" / "duel.json", None)
    if not rep:
        return _shell("A/B: champion и challenger", "/duel",
                      '<div class="empty">Отчёта нет: прогоните tools/duel_run.py --store.</div>')
    rows = []
    for setup, v in (rep.get("runs") or {}).items():
        rows.append({"setup": setup, "n": v.get("n"),
                     "champion_R": v.get("mean_champion"), "challenger_R": v.get("mean_challenger"),
                     "diff_R": v.get("diff"),
                     "CI": f"{v.get('ci_low')} … {v.get('ci_high')}",
                     "вердикт": v.get("verdict")})
    st = _load_state() or {}
    live = st.get("duel_verdict")
    head = ''
    if live:
        head = (f'<div class="sub">в цикле: n={live.get("n")} · '
                f'champion {live.get("mean_champion")}R · '
                f'challenger {live.get("mean_challenger")}R · '
                f'CI {live.get("ci_low")}…{live.get("ci_high")} · {live.get("verdict")}</div>')
    body = head + (f'<div class="sub">прогон от {rep.get("ts", "нет даты")} · '
                   f'издержки {rep.get("cost_r")}R · сигналы общие, выходы разные</div>')
    body += _table(rows, ["setup", "n", "champion_R", "challenger_R", "diff_R", "CI", "вердикт"])
    body += ('<div class="empty" style="margin-top:16px">Парная разница и её 95 % '
             'интервал: вердикт только при интервале целиком выше маржи и n ≥ 30; '
             'промоушен дополнительно требует PBO ≤ 0,2 и DSR ≥ 0,95.</div>')
    return _shell("A/B: champion и challenger", "/duel", body)


def _form(action: str, fields: list[tuple[str, str, str]], submit: str) -> str:
    inputs = "".join(
        f'<label style="display:block;margin-bottom:10px">{html.escape(label)}<br>'
        f'<input name="{name}" type="{kind}" {"required" if kind != "hidden" else ""} '
        f'style="padding:8px;width:60%;background:oklch(18% .01 250);color:inherit;'
        f'border:1px solid oklch(30% .01 250);border-radius:8px"></label>'
        for label, name, kind in fields if kind != "hidden")
    hidden = "".join(f'<input type="hidden" name="{n}" value="{html.escape(v)}">'
                     for n, v, k in ((f[1], f[2], f[0]) for f in fields) if k == "hidden")
    return (f'<form method="post" action="{action}" style="max-width:520px">{hidden}{inputs}'
            f'<button style="padding:9px 18px;margin-top:6px">{submit}</button></form>')


def page_setup(error: str = "") -> str:
    return authviews.setup(CSS, error)


PENDING_TOTP: dict[str, str] = {}


def page_login(error: str = "", locked: bool = False) -> str:
    return authviews.login(CSS, error, locked, show_code=bool(GUARD.totp_secret()))


def page_password(message: str = "") -> str:
    return authviews.password(CSS, message)


def page_learn(answered: str = "") -> str:
    items = learn.load_items(ROOT / "content" / "items.json")
    db = ROOT / "data" / "learn.db"
    reviews = learn_store.count_reviews("admin", path=db) if db.exists() else 0
    body = f'<div class="sub">режим обучения · ответов всего: {reviews} · карточек в наборе: {len(items)}</div>'
    if answered:
        body += f'<div class="empty">{html.escape(answered)}</div>'
    picked = learn.pick("admin", items, path=db) if items else []
    if not picked:
        return _shell("Обучение", "/learn",
                      body + '<div class="empty">На сегодня всё: новых нет, просроченных нет.</div>')
    item = picked[0]
    body += f'<div class="card"><div class="k">вопрос</div><div style="margin-top:6px">{html.escape(item["q"])}</div></div>'
    for i, option in enumerate(item["options"], start=1):
        body += (f'<form method="post" action="/learn/answer" style="margin-top:8px">'
                 f'<input type="hidden" name="item" value="{html.escape(item["id"])}">'
                 f'<input type="hidden" name="rating" value="{3 if i == item.get("answer", 1) else 1}">'
                 f'<button style="padding:8px 14px;width:100%;text-align:left">{i}) '
                 f'{html.escape(option)}</button></form>')
    body += ('<div class="sub" style="margin-top:12px">Верный ответ — карточка уходит на '
             'SRS-повтор; неверный — возвращается раньше. Шаги и удержание — в профиле FSRS.</div>')
    return _shell("Обучение", "/learn", body)


SPARKS: dict[str, tuple[float, list[float]]] = {}


def _spark_series(sym: str) -> list[float]:
    """24 точки (часы) по инструменту: крипта — Binance, остальное — MOEX ISS."""
    import time as _t
    hit = SPARKS.get(sym)
    if hit and _t.time() - hit[0] < 120:
        return hit[1]
    closes: list[float] = []
    try:
        if sym.endswith("USDT"):
            import json as _json
            import urllib.request as _u
            url = ("https://data-api.binance.vision/api/v3/klines?symbol=" + sym +
                   "&interval=1h&limit=24")
            with _u.urlopen(_u.Request(url, headers={"User-Agent": "trade-portable/0.4"}),
                            timeout=8) as r:
                raw = _json.loads(r.read() or "[]")
            closes = [float(k[4]) for k in raw]
        else:
            closes = [float(b["close"]) for b in chartview.bars(sym, "60", 24)]
    except Exception:                      # noqa: BLE001 — сеть/инструмент
        closes = []
    SPARKS[sym] = (_t.time(), closes)
    return closes


def page_market(tab: str = "popular") -> str:
    """Дашборд рынка: списки по рынкам, спарклайны, кнопки сделки."""
    from app.data import crypto, moex_catalog
    from app.ui import market as market_view
    items = {i["symbol"]: i for i in moex_catalog.all_items()}
    try:
        quotes = moex_catalog.quotes()
    except Exception:                      # noqa: BLE001
        quotes = {}

    def moex_row(sym: str) -> dict | None:
        item = items.get(sym)
        q = quotes.get(sym) or {}
        if not item or not q.get("price"):
            return None
        return {"symbol": sym, "name": item.get("name", sym), "price": q["price"],
                "change": q.get("change") or 0.0, "market": item.get("market")}

    rows: list[dict] = []
    if tab == "crypto":
        rows = crypto.tickers()
    elif tab == "popular":
        rows = [r for r in (moex_row(s) for s in market_view.POPULAR if s in items) if r]
        rows += crypto.tickers()[:(3 if rows else 5)]
        # плюс самые активные бумаги дня — чтобы «Популярное» не было куцым
        movers = [(sym, abs((quotes.get(sym) or {}).get("change") or 0))
                  for sym, it in items.items()
                  if it.get("market") == "stock" and quotes.get(sym)
                  and sym not in {r["symbol"] for r in rows}]
        movers.sort(key=lambda x: -x[1])
        for sym, _ in movers[:5]:
            row = moex_row(sym)
            if row:
                rows.append(row)
    elif tab == "indexes":
        rows = [r for r in (moex_row(s) for s, i in items.items() if i.get("market") == "index") if r]
    elif tab == "currency":
        # У MOEX разные коды на одну пару (USD000UTSTOM, CNYRUB_TOM, EURRUBF...).
        # Берём по одному живому инструменту на валюту; чего нет — честно не показываем.
        prefixes = ("USD", "EUR", "CNY", "GBP", "JPY")
        used = set()
        for pref in prefixes:
            for sym in quotes:
                if not sym.startswith(pref) or sym in used:
                    continue
                item = items.get(sym) or {}
                if item.get("market") not in ("currency", "futures", None):
                    continue
                q = quotes.get(sym) or {}
                if not q.get("price"):
                    continue
                rows.append({"symbol": sym, "name": item.get("name") or f"{pref}/RUB",
                             "price": q["price"], "change": q.get("change") or 0.0,
                             "market": "currency"})
                used.add(sym)
                break
    elif tab == "futures":
        syms = [s for s, i in items.items() if i.get("market") == "futures"][:20]
        rows = [r for r in (moex_row(s) for s in syms) if r]
    else:                                   # stocks
        pairs = [(s, (quotes.get(s) or {}).get("change") or 0)
                 for s, i in items.items() if i.get("market") == "stock" and quotes.get(s)]
        pairs.sort(key=lambda x: -abs(x[1]))
        rows = [r for r in (moex_row(s) for s, _ in pairs[:30]) if r]
    rows.sort(key=lambda r: -(r.get("change") or 0))
    body = market_view.render({"rows": rows[:30], "tab": tab})
    return _shell("Рынок", "/market", body)


def page_bookmarks(saved: str = "") -> str:
    from app.ui import extras
    rows = extras.bookmarks()
    note = f'<div class="empty">{html.escape(saved)}</div>' if saved else ""
    items = "".join(
        f'<div class="card" style="margin-bottom:8px"><div class="k">{html.escape(b["title"])}</div>'
        f'<div class="sub"><a href="{html.escape(b["url"])}">{html.escape(b["url"])}</a></div>'
        f'{(f"<div class=\'sub\'>{html.escape(b.get('note') or '')}</div>") if b.get("note") else ""}'
        f'<form method="post" action="/bookmarks/remove" style="margin-top:6px">'
        f'<input type="hidden" name="url" value="{html.escape(b["url"])}">'
        f'<button style="padding:4px 10px">Удалить</button></form></div>' for b in rows)
    body = (note + '<div class="card"><div class="k">Новая закладка</div>'
            '<form method="post" action="/bookmarks/add" style="margin-top:8px;display:flex;gap:8px;flex-wrap:wrap">'
            '<input name="title" placeholder="Название" style="padding:8px;flex:1;min-width:180px">'
            '<input name="url" placeholder="/chart?t=SBER или ссылка" style="padding:8px;flex:2;min-width:220px">'
            '<input name="note" placeholder="заметка" style="padding:8px;flex:1;min-width:160px">'
            '<button style="padding:8px 14px">Добавить</button></form></div>'
            f'<div style="margin-top:12px">{items or "<div class=\'empty\'>Пока пусто.</div>"}</div>')
    return _shell("Закладки", "/bookmarks", body)


def page_notifications() -> str:
    from app.ui import extras
    rows = extras.notifications(40)
    table = "".join(
        f'<tr><td style="color:var(--muted)">{dash.msk(r["ts"])}</td>'
        f'<td><span class="pill">{html.escape(r["kind"])}</span></td>'
        f'<td>{html.escape(r["text"][:160])}</td></tr>' for r in rows)
    body = ('<div class="sub">Всё, что уже произошло: алерты, сделки, сторож. '
            'Новых «пушей» нет — это журнал событий.</div>'
            '<table style="width:100%;border-collapse:collapse">'
            '<tr><th align="left">время</th><th align="left">тип</th><th align="left">событие</th></tr>'
            + (table or '<tr><td colspan=3 class="sub">событий нет</td></tr>') + '</table>')
    return _shell("Уведомления", "/notifications", body)


def page_picks() -> str:
    from app.ui import extras
    blocks = []
    for pack in extras.picks(5):
        rows = "".join(
            f'<tr><td><a href="/asset?symbol={html.escape(r["symbol"])}">{html.escape(r["symbol"])}</a></td>'
            f'<td>{html.escape(str(r.get("name", "")))}</td>'
            f'<td align="right">{r.get("price")}</td>'
            f'<td align="right">{r.get("momentum")}%</td>'
            f'<td align="right">{r.get("vol")}%</td></tr>'
            for r in pack["rows"])
        blocks.append(f'<div class="card" style="margin-bottom:12px"><div class="k">{pack["title"]}</div>'
                      f'<div class="sub">{pack["why"]}</div>'
                      '<table style="width:100%;border-collapse:collapse"><tr>'
                      '<th align="left">тикер</th><th align="left">название</th><th align="right">цена</th>'
                      '<th align="right">импульс 1м</th><th align="right">волат.</th></tr>'
                      + (rows or '<tr><td colspan=5 class="sub">нет данных</td></tr>') + '</table></div>')
    body = ('<div class="sub">Три корзины по эвристике (импульс, волатильность, последний дивиденд). '
            'Это не инвестиционная рекомендация и не обещание доходности.</div>' + "".join(blocks))
    return _shell("ИИ-портфели", "/picks", body)


def page_copy(message: str = "") -> str:
    from app.ui import extras
    st = extras.copy_stats()
    data = extras.copy_state()
    rows = "".join(
        f'<tr><td>{html.escape(str(r.get("ticker")))}</td>'
        f'<td align="right">{r.get("pnl_pct")}%</td>'
        f'<td style="color:var(--muted)">{dash.msk(r.get("ts"))}</td></tr>'
        for r in (data.get("copied") or [])[-15:][::-1])
    msg = f'<div class="empty">{html.escape(message)}</div>' if message else ""
    body = (msg + f'<div class="sub">Копирование собственных paper-сделок с множителем '
                  f'(сейчас ×{st["multiplier"]}). Чужих счетов и лицензий не требуется — '
                  'это зеркало вашего же журнала.</div>'
            f'<div class="grid" style="margin:12px 0"><div class="card"><div class="k">Скопировано</div>'
            f'<div class="v">{st["n"]}</div></div>'
            f'<div class="card"><div class="k">Суммарный P&L</div><div class="v">{st["pnl_pct"]}%</div></div>'
            f'<div class="card"><div class="k">Статус</div><div class="v">{"вкл" if data.get("on") else "выкл"}</div></div></div>'
            '<form method="post" action="/copy/sync" style="display:flex;gap:8px;align-items:end;flex-wrap:wrap">'
            f'<label class="sub">Множитель<br><input name="multiplier" type="number" step="0.1" min="0.1" max="5" '
            f'value="{st["multiplier"]}" style="padding:8px;width:110px"></label>'
            '<button style="padding:9px 16px">Синхронизировать сделки</button></form>'
            '<table style="width:100%;border-collapse:collapse;margin-top:12px">'
            '<tr><th align="left">тикер</th><th align="right">P&L с множителем</th><th align="left">когда</th></tr>'
            + (rows or '<tr><td colspan=3 class="sub">пока нечего копировать: в журнале нет закрытых сделок</td></tr>')
            + '</table>')
    return _shell("Копирование", "/copy", body)


def page_calendar() -> str:
    from app.ui import tools_pages
    return _shell("Календарь", "/calendar", tools_pages.render_calendar(tools_pages.dividends()))


def page_converter(amount: float = 100.0, src: str = "USD", dst: str = "RUB") -> str:
    from app.ui import tools_pages
    rates = tools_pages.cbr_rates()
    result = tools_pages.convert(amount, src, dst, rates)
    return _shell("Конвертер", "/converter",
                  tools_pages.render_converter(rates, amount, src, dst, result))


def page_trade(symbol: str = "") -> str:
    """Быстрая paper-торговля «вверх/вниз» со сроком."""
    from app.core import binary_paper as bp
    from app.ui import trade_page
    sym = (symbol or "SBER").strip().upper()
    equity = (_load_state() or {}).get("equity")
    body = trade_page.render(sym, bp.price(sym), bp.stats(), equity)
    return _shell(f"Торговля {sym}", "/trade", body)


def page_asset(symbol: str = "") -> str:
    """Карточка актива: описание из ISS, история по свечам, новости, совет ИИ."""
    from app.data import aliases, profile
    sym = chartview.normalize((symbol or "").strip().upper())
    item = moex_catalog.find(sym) or {}
    name = item.get("name") or sym
    desc = profile.description(sym)
    hist = profile.history(sym)
    rows = [(k, v) for k, v in profile.labeled(desc)]
    if not rows:
        rows = [("Название", name), ("Тип", item.get("type", "—")),
                ("Источник", "ISS не отдал описание — факты не выдумываем")]
    table = "".join(f'<tr><td style="padding:5px 10px;color:var(--muted)">{html.escape(k)}</td>'
                    f'<td style="padding:5px 10px">{html.escape(str(v))}</td></tr>'
                    for k, v in rows)
    spark = ""
    try:
        from app.ui import chartview as _cv
        closes = [r["close"] for r in _cv.bars(sym, "1D", 120)][-60:]
        if len(closes) > 5:
            spark = ('<div class="card" style="margin-top:12px"><div class="k">Цена, 60 дней</div>'
                     '<canvas id="assetSpark" width="600" height="90" style="width:100%;height:90px"></canvas>'
                     '<script>(function(){var d=' + str([round(c, 3) for c in closes]) + ';'
                     'var c=document.getElementById("assetSpark");if(!c||d.length<2)return;'
                     'var x=c.getContext("2d");var mn=Math.min.apply(null,d),mx=Math.max.apply(null,d);'
                     'var s=(mx-mn)||1;x.strokeStyle="#58a6ff";x.lineWidth=2;x.beginPath();'
                     'd.forEach(function(v,i){var px=i*(c.width-4)/(d.length-1)+2;'
                     'var py=c.height-2-((v-mn)/s)*(c.height-4);i?x.lineTo(px,py):x.moveTo(px,py);});'
                     'x.stroke();})();</script>'
                     f'<div class="sub">диапазон за период: {min(closes):.2f} – {max(closes):.2f}</div></div>')
    except Exception:                     # noqa: BLE001
        spark = ""
    kpis = ""
    if hist.get("bars"):
        def pct(v):
            if v is None:
                return "—"
            color = "var(--green)" if v >= 0 else "var(--red)"
            return f'<span style="color:{color}">{v:+.2f}%</span>'
        kpis = ('<div class="grid" style="margin-bottom:12px">'
                f'<div class="card"><div class="k">Цена</div><div class="v">{hist["last"]}</div></div>'
                f'<div class="card"><div class="k">1 месяц</div><div class="v">{pct(hist.get("change_1m"))}</div></div>'
                f'<div class="card"><div class="k">3 месяца</div><div class="v">{pct(hist.get("change_3m"))}</div></div>'
                f'<div class="card"><div class="k">Год</div><div class="v">{pct(hist.get("change_1y"))}</div></div>'
                f'<div class="card"><div class="k">Максимум / минимум</div>'
                f'<div class="v">{hist["high"]} / {hist["low"]}</div></div>'
                f'<div class="card"><div class="k">Свечей в истории</div><div class="v">{hist["bars"]}</div></div>'
                '</div>')
    body = (f'<div class="sub">Актив <b>{html.escape(name)}</b> · тикер {html.escape(sym)} · '
            f'источник описания: MOEX ISS</div>{kpis}{spark}'
            f'<div class="card"><div class="k">О бумаге</div>'
            f'<table style="border-collapse:collapse;margin-top:6px">{table}</table></div>'
            '<div class="card" style="margin-top:12px"><div class="k">Совет по активу</div>'
            '<div class="sub">правило по вероятности + разбор локального ИИ; новости — по тикеру</div>'
            f'<button id="adv" style="margin-top:8px;padding:7px 14px">Совет ИИ</button>'
            '<div id="advOut" style="margin-top:8px;white-space:pre-wrap"></div></div>'
            '<div class="card" style="margin-top:12px"><div class="k">Закладка</div>'
            '<form method="post" action="/bookmarks/add" style="margin-top:6px;display:flex;gap:8px;flex-wrap:wrap">'
            f'<input type="hidden" name="title" value="Актив {html.escape(sym)}">'
            f'<input type="hidden" name="url" value="/asset?symbol={html.escape(sym)}">'
            '<input name="note" placeholder="зачем сохранил" style="padding:8px;flex:1;min-width:180px">'
            '<button style="padding:8px 14px">Сохранить в закладки</button></form></div>'
            '<script>(function(){var b=document.getElementById("adv"),o=document.getElementById("advOut");'
            f'b.onclick=async function(){{o.textContent="ИИ думает…";'
            f'var r=await (await fetch("/api/advice?symbol={html.escape(sym)}&tf=1D")).json();'
            'o.innerHTML="<b>правило:</b> "+r.rule+"<br><br>"+r.text;};})();</script>')
    return _shell(f"Актив {sym}", "/asset", body)


def page_bet(message: str = "") -> str:
    stats = bets.stats(ROOT / "data" / "bets.db")
    try:
        from app.bet import oddsapi
        api_ok, api_why = oddsapi.available()
    except Exception:                    # noqa: BLE001
        api_ok, api_why = False, "модуль недоступен"
    body_top = (f'<div class="sub" style="margin-bottom:12px">источники линий: Pinnacle (без ключа) · '
                f'The Odds API: {"ключ задан" if api_ok else "нет ключа"}</div>')
    body = f'''<div class="grid">
<div class="card"><div class="k">Ставок в журнале</div><div class="v">{stats["n"]}</div></div>
<div class="card"><div class="k">Рассчитано</div><div class="v">{stats["settled"]}</div></div>
<div class="card"><div class="k">Побед</div><div class="v">{stats["wins"]}</div></div>
<div class="card"><div class="k">CLV средний</div><div class="v">{stats["clv_mean"]}</div></div></div>'''
    body = body_top + body
    if message:
        body += f'<div class="empty" style="margin-top:12px">{html.escape(message)}</div>'
    body += f'<div class="sub">P&L журнала: <b>{bets.pnl()}</b> банка · закрыто: {stats["settled"]}</div>'
    body += '<div class="sub" style="margin-top:12px">Ставка (информационно, деньги не участвуют)</div>'
    body += _form("/bet", [("Событие", "event", "text"), ("Коэффициент", "odds", "number"),
                            ("Наша вероятность (0–1)", "fair", "number")], "Посчитать и записать")
    body += ('<div class="sub" style="margin-top:10px">Гейт: EV ≥ +3 %, ставка = min(¼ Kelly, 2 % банка). '
             'Маржа букмекера считается только по полной линии — в архиве `/bets` ниже.</div>')
    line_sum = lines.summary()
    if line_sum["total"]:
        body += _table(lines.sample(5), ["league", "date", "match", "h", "d", "a", "book", "margin"])
    try:
        live = liveodds.live_moneyline(6)
        if live:
            body += ('<div class="sub" style="margin-top:16px">Живые кэфы: Pinnacle, гостевой '
                     'публичный API (без ключа, кэш 60 с) · 1 / X / 2</div>')
            body += _table([{"старт": m["start"].replace("T", " "), "лига": m["league"][:28],
                             "матч": f"{m['home']} — {m['away']}",
                             "1": m["odds"][0], "X": m["odds"][1] if len(m["odds"]) > 1 else "N/A",
                             "2": m["odds"][2] if len(m["odds"]) > 2 else "N/A"} for m in live],
                           ["старт", "лига", "матч", "1", "X", "2"])
    except Exception:
        body += ('<div class="empty" style="margin-top:16px">Живые кэфы недоступны: '
                 'нет ответа от Pinnacle.</div>')
    try:
        mkts = markets.fetch(5)
        body += ('<div class="sub" style="margin-top:16px">Прогнозные рынки (Polymarket, '
                 'публичное API — только информация)</div>')
        body += _table([{"рынок": m["question"][:70],
                         "P(да)": (f"{m['yes']:.0%}" if m["yes"] is not None else "N/A"),
                         "объём": m.get("volume")} for m in mkts],
                       ["рынок", "P(да)", "объём"])
    except Exception:
        body += ('<div class="empty" style="margin-top:16px">Прогнозные рынки недоступны: '
                 'нет ответа от публичного API.</div>')
    opened = bets.open_bets(10)
    if opened:
        body += '<div class="sub" style="margin-top:16px">Открытые ставки: отметьте результат</div>'
        rows = []
        for b in opened:
            form = (f'<form method="post" action="/bet/close" style="display:flex;gap:6px">'
                    f'<input type="hidden" name="id" value="{b["id"]}">'
                    f'<input name="close_fair" type="number" step="0.001" placeholder="закрыт. p" '
                    f'style="width:110px;padding:4px">'
                    f'<select name="result" style="padding:4px"><option value="win">победа</option>'
                    f'<option value="lose">проигрыш</option></select>'
                    f'<button style="padding:4px 10px">Закрыть</button></form>')
            rows.append({"id": b["id"], "событие": (b["event"] or "")[:34], "кэф": b["odds"],
                         "p": b["fair_p"], "ставка": b["stake"], "результат": form})
        body += _table(rows, ["id", "событие", "кэф", "p", "ставка", "результат"])
    body += '<div class="empty" style="margin-top:12px">18+. Деньги не участвуют: это журнал и математика.</div>'
    return _shell("Ставки (paper)", "/bet", body)


SETTINGS_TABS = [("charts", "Графики"), ("trade", "Торговля"),
                 ("security", "Безопасность"), ("notify", "Уведомления"), ("ai", "AI")]


def page_screener(market: str = "", order: str = "change",
                  min_price: str = "", max_price: str = "") -> str:
    """Скринер как в Т-Инвестициях: рынок, диапазон цены, сортировка, переход в график."""
    RU = {"stock": "акция", "currency": "валюта", "futures": "фьючерс",
          "index": "индекс", "crypto": "крипта"}
    try:
        items = moex_catalog.all_items()
        quotes = moex_catalog.quotes()
    except Exception:
        items, quotes = [], {}
    rows = []
    for item in items:
        quote = quotes.get(item["symbol"]) or {}
        price, change = quote.get("price"), quote.get("change")
        if price is None:
            continue
        if market and item.get("market") != market:
            continue
        try:
            if min_price and price < float(min_price):
                continue
            if max_price and price > float(max_price):
                continue
        except ValueError:
            pass
        rows.append({"symbol": item["symbol"], "name": item.get("name") or "",
                     "market": item.get("market"), "price": price, "change": change})
    if order == "price":
        rows.sort(key=lambda r: -r["price"])
    elif order == "name":
        rows.sort(key=lambda r: r["symbol"])
    else:
        rows.sort(key=lambda r: -(r["change"] or 0))
    tabs = "".join(
        f'<a class="tf{" on" if (market == key or (not market and not key)) else ""}" '
        f'href="/screener?market={key}&order={order}">{label}</a>'
        for key, label in (("", "Все"), ("stock", "Акции"), ("currency", "Валюта"),
                           ("futures", "Фьючерсы"), ("index", "Индексы")))
    orders = "".join(
        f'<a class="tf{" on" if order == key else ""}" '
        f'href="/screener?market={market}&order={key}">{label}</a>'
        for key, label in (("change", "по %"), ("price", "по цене"), ("name", "по тикеру")))
    form = ('<form method="get" action="/screener" style="margin:8px 0">'
            f'<input type="hidden" name="market" value="{html.escape(market)}">'
            f'<input type="hidden" name="order" value="{html.escape(order)}">'
            'Цена от <input name="min_price" type="number" step="0.01" '
            f'value="{html.escape(min_price)}" style="padding:6px;width:110px"> '
            'до <input name="max_price" type="number" step="0.01" '
            f'value="{html.escape(max_price)}" style="padding:6px;width:110px"> '
            '<button style="padding:7px 14px">Применить</button></form>')
    body = f'<div class="strip">{tabs}</div><div class="strip">{orders}</div>' + form
    body += f'<div class="sub">найдено: {len(rows)} инструментов с ценой</div>'
    body += _table([{"тикер": r["symbol"], "название": r["name"][:42],
                     "рынок": RU.get(r["market"], r["market"]), "цена": r["price"],
                     "изм %": (f'{r["change"]:+.2f}' if r["change"] is not None else "—"),
                     "график": f'<a href="/chart?t={r["symbol"]}&tf=1">открыть</a>'}
                    for r in rows[:60]],
                   ["тикер", "название", "рынок", "цена", "изм %", "график"])
    return _shell("Скринер", "/screener", body)


def page_settings(tab: str = "charts", saved: str = "") -> str:
    prefs = ui_state.load()
    tab = tab if tab in {k for k, _ in SETTINGS_TABS} else "charts"
    tabs = "".join(f'<a class="tf{" on" if key == tab else ""}" href="/settings?tab={key}">{label}</a>'
                   for key, label in SETTINGS_TABS)
    body = f'<div class="strip">{tabs}</div>'
    if saved:
        body += f'<div class="empty">{html.escape(saved)}</div>'
    if tab == "charts":
        body += _form("/settings", [
            ("Тип графика (candles / line)", "chart_type", "text"),
            ("Таймфрейм по умолчанию (1/5/15/60/1D)", "tf", "text"),
            ("Символ по умолчанию", "symbol", "text"),
        ], "Сохранить")
        body += (f'<div class="sub">сейчас: тип {html.escape(str(prefs.get("kind")))} · '
                 f'таймфрейм {html.escape(str(prefs.get("tf")))} · '
                 f'символ {html.escape(str(prefs.get("symbol")))}</div>')
    elif tab == "trade":
        body += _form("/settings", [("Лот по умолчанию", "lot", "number")], "Сохранить")
        body += ('<div class="sub">Гейт риска отключить нельзя: он в ядре, а не в настройках. '
                 'Дневной лимит — в профиле (calm 3 %, aggressive 5 %).</div>')
        acc = accounts.load()
        real = acc.get("real") or {}
        paper = acc.get("paper") or {}
        style = ('padding:8px;width:60%;background:oklch(18% .01 250);color:inherit;'
                 'border:1px solid oklch(30% .01 250);border-radius:8px')
        body += ('<h3 style="margin-top:18px">Капитал</h3>'
                 '<div class="sub" style="margin-bottom:8px">'
                 f'тестовый (paper): <b>{paper.get("balance") if paper.get("balance") is not None else "—"} ₽</b> · '
                 'ведётся движком, вручную не правится</div>'
                 f'<form method="post" action="/settings" style="max-width:520px">'
                 '<input type="hidden" name="tab" value="trade">'
                 '<label style="display:block;margin-bottom:10px">Реальный баланс, ₽ (вручную, '
                 'пока нет брокерского коннекта)<br>'
                 f'<input name="real_balance" type="number" step="0.01" min="0" value="{real.get("balance", 0)}" style="{style}">'
                 '</label>'
                 '<label style="display:block;margin-bottom:10px">Валюта<br>'
                 f'<input name="real_currency" type="text" value="{html.escape(str(real.get("currency", "RUB")))}" style="{style}">'
                 '</label>'
                 '<label style="display:block;margin-bottom:10px">'
                 f'<input type="checkbox" name="real_connected" value="1" {"checked" if real.get("connected") else ""}> '
                 'брокерский коннект подключён (галочка = реальный счёт активен)</label>'
                 '<button style="padding:9px 18px">Сохранить капитал</button></form>'
                 f'<div class="sub">состояние: {"подключён" if real.get("connected") else "не подключён"} · '
                 'бот меняет это же значение командой /real &lt;сумма&gt;</div>')
    elif tab == "security":
        secret = GUARD.totp_secret()
        state = "включена" if secret else "выключена"
        body += (f'<h3 style="margin-top:8px">Двухфакторный вход</h3>'
                 f'<div class="sub">Сейчас: <b>{state}</b>. Код считается локально '
                 '(TOTP, 6 цифр, 30 с), интернет не нужен.</div>')
        if secret:
            body += ('<form method="post" action="/2fa/disable" style="margin-top:10px">'
                     '<label class="sub">Код из приложения<br>'
                     '<input name="code" inputmode="numeric" style="padding:8px;width:140px"></label> '
                     '<button style="padding:9px 16px">Отключить 2FA</button></form>')
        else:
            body += ('<form method="post" action="/2fa/start" style="margin-top:10px">'
                     '<button style="padding:9px 16px">Включить 2FA</button></form>')
        body += ('<div class="sub" style="margin-top:12px">2FA добавляется к входу в панель.</div>')
    elif tab == "notify":
        body += ('<div class="sub">Алерты графика живут в терминале (localStorage). '
                 'Телеграм-уведомления шлёт бот — токен и получатель в keys/keys.env.</div>')
    else:
        body += (f'<div class="sub">Мозг: {html.escape(CONFIG["brain"]["model"])} · '
                 f'ctx {CONFIG["brain"]["ctx"]} · порт {CONFIG["ports"]["brain"]}</div>')
        body += '<div class="sub">Проверка: /ai?ask=что нового по рынку</div>'
    return _shell("Настройки", "/settings", body)


def page_calib(message: str = "") -> str:
    data = _json(ROOT / "data" / "calibration.json", None)
    if not data:
        body = '<div class="empty">Прогона нет: нажмите «Пересчитать» или запустите tools/calibrate.py.</div>'
    else:
        rows = [{"сетап": k, "сделок": v.get("n_test"), "hit": v.get("hit_test"),
                 "Brier": v.get("brier"), "ECE": v.get("ece"), "p": v.get("p_train")}
                for k, v in (data.get("runs") or {}).items()]
        body = (f'<div class="sub">прогон {data.get("ts", "")[:16]} · ECE ≤ 0,05 — '
                'калибровка приемлема; больше — вероятности врёт</div>')
        body += _table(rows, ["сетап", "сделок", "hit", "Brier", "ECE", "p"])
    if message:
        body += f'<div class="empty" style="margin-top:12px">{html.escape(message)}</div>'
    body += ('<form method="post" action="/calib/run" style="margin-top:14px">'
             '<button style="padding:9px 18px">Пересчитать на складе</button></form>')
    body += ('<div class="sub" style="margin-top:10px">Калибровка — это не «подгонка под '
             'прошлое»: p учится на прошлом, проверяется на будущем (walk-forward 60/40).</div>')
    return _shell("Калибровка", "/calib", body)


page = page_dashboard  # обратная совместимость


class Handler(BaseHTTPRequestHandler):
    def do_GET(self):
        path = self.path.split("?")[0]
        if path.startswith("/static/"):
            asset = ROOT / "app" / "ui" / "static" / Path(path).name
            if not asset.exists():
                self.send_response(404)
                self.send_header("Content-Length", "0")
                self.end_headers()
                return
            data = asset.read_bytes()
            self.send_response(200)
            self.send_header("Content-Type", "application/javascript; charset=utf-8")
            self.send_header("Cache-Control", "public, max-age=86400")
            self.send_header("Content-Length", str(len(data)))
            self.end_headers()
            self.wfile.write(data)
            return
        if path.startswith("/api/") and _authed(self):
            qs = parse_qs(urlparse(self.path).query)
            symbol = (qs.get("symbol", [""])[0] or "").upper()
            if path == "/api/status":
                return self._json(status())
            if path == "/api/accounts":
                acc = accounts.load()
                acc["paper"] = {"balance": (_load_state() or {}).get("equity"),
                                "note": "ведётся движком"}
                return self._json(acc)
            if path == "/api/search":
                q = qs.get("q", [""])[0]
                return self._json(moex_catalog.search(q, 20))
            if path == "/api/instruments":
                rows = moex_catalog.all_items()
                try:
                    quotes = moex_catalog.quotes()
                except Exception:
                    quotes = {}
                for row in rows:
                    quote = quotes.get(row["symbol"]) or {}
                    row["price"] = quote.get("price")
                    row["change"] = quote.get("change")
                return self._json(rows)
            if path == "/api/news":
                # Поиск и фильтры: symbol (по активу), q (подстрока), hours (свежесть),
                # scope=all (вся лента). Посторонние новости не подставляем: пусто = пусто.
                from datetime import datetime, timedelta, timezone
                from app.data import news as news_db
                sym = (qs.get("symbol", [""])[0] or "").upper()
                from app.data.topics import TOPICS, normalize
                q = normalize((qs.get("q", [""])[0] or "").strip())
                topic = (qs.get("topic", [""])[0] or "").lower()
                scope = (qs.get("scope", ["asset"])[0] or "asset").lower()
                hours_raw = (qs.get("hours", ["0"])[0] or "0")
                hours = int(hours_raw) if hours_raw.isdigit() else 0
                rows_all = news_db.latest(1000)   # вся база: старое тоже должно находиться
                if hours:
                    cut = (datetime.now(timezone.utc) - timedelta(hours=hours)).isoformat()
                    rows_all = [r for r in rows_all if str(r.get("ts", "")) >= cut[:19]]
                if topic and topic in TOPICS:
                    keys = TOPICS[topic]
                    # только заголовки + ранжирование по числу попаданий темы
                    def _hits(row):
                        title = normalize(str(row.get("title", "")))
                        return sum(1 for k in keys if k in title)
                    scored = [(r, _hits(r)) for r in rows_all]
                    scored = [pair for pair in scored if pair[1] > 0]
                    scored.sort(key=lambda pair: -pair[1])
                    rows_all = [r for r, _ in scored]
                if q:
                    titled = [r for r in rows_all if q in normalize(str(r.get("title", "")))]
                    rows_all = titled or [r for r in rows_all
                                          if q in normalize(str(r.get("body", "")))]
                if scope == "asset" and sym:
                    from app.data.aliases import words_for
                    item = moex_catalog.find(sym) or {}
                    words = words_for(sym, item.get("name") or "") or [sym]
                    def _hit(row, fields):
                        text = " ".join(str(row.get(f, "")) for f in fields).lower()
                        return any(w.lower() in text for w in words)
                    titled = [r for r in rows_all if _hit(r, ("title",))]
                    # для актива — только заголовок: упоминание в теле даёт случайные темы
                    rows_all = titled
                return self._json([{"ts": r.get("ts", ""), "source": r.get("source", ""),
                                    "title": r.get("title", ""), "url": r.get("url", "")}
                                   for r in rows_all[:8]])
            if path == "/api/asset_ai":
                from app.data import news as news_db
                from app.llm import client as brain
                sym = (qs.get("symbol", [""])[0] or "").upper()
                item = moex_catalog.find(sym) or {}
                words = [sym] + ([w for w in (item.get("name") or "").split() if len(w) > 3])
                rows_all = news_db.latest(300)
                hits = [r for r in rows_all
                        if any(w.lower() in (r.get("title", "") + " " + r.get("body", "")).lower()
                               for w in words)][:6]
                try:
                    res = brain.ask(f"Кратко: что происходит с {sym} по этим новостям? "
                                    "Только факты из контекста, без прогнозов цен.", hits,
                                    _load_state() or {}, max_tokens=280)
                    checked = brain.grounded_lines(res["text"], hits)
                    return self._json({"ok": True, "text": checked["text"],
                                       "dropped": checked["dropped"], "tok_s": res["tok_s"],
                                       "news": len(hits)})
                except brain.BrainError as exc:
                    return self._json({"ok": False, "reason": str(exc)})
            if path == "/api/asset-news":
                sym = (qs.get("symbol", [""])[0] or "").upper()
                AKA = {"SBER": ["сбер"], "SBERP": ["сбер"], "GAZP": ["газпром"],
                       "LKOH": ["лукойл"], "MTSS": ["мтс"], "MGNT": ["магнит"],
                       "BTC": ["биткоин", "bitcoin"], "ETH": ["эфир", "ethereum"],
                       "SOL": ["solana"], "BNB": ["binance"], "XRP": ["ripple", "xrp"],
                       "USD": ["доллар", "usd"], "EUR": ["евро", "eur"],
                       "CNY": ["юань", "cny"], "SI": ["доллар", "фьючерс"]}
                base = sym.replace("USDT", "").replace("-USDT", "")
                keys = AKA.get(base, [])
                if not keys:
                    item = moex_catalog.find(sym) or {}
                    name = (item.get("name") or "").split("(")[0].strip().lower()
                    if name and name != sym.lower():
                        keys = [name.split()[0]]
                try:
                    from app.llm import rag
                    hits = rag.search(" ".join(keys) or sym, k=12) if keys else []
                except Exception:
                    hits = []
                def in_title(row: dict) -> bool:
                    title = (row.get("title") or "").lower()
                    return any((k in title) if len(k) > 3 else (k in title.split()) for k in keys)

                def in_body(row: dict) -> bool:
                    text = ((row.get("title") or "") + " " + (row.get("body") or "")).lower()
                    return any(k in text for k in keys)

                titled = [h for h in hits if in_title(h)]
                rows = (titled or [h for h in hits if in_body(h)])[:6]
                return self._json([{"ts": h.get("ts", ""), "source": h.get("source", ""),
                                    "title": h.get("title", ""), "url": h.get("url", "")}
                                   for h in rows])
            if path == "/api/asset-analyze":
                sym = (qs.get("symbol", [""])[0] or "").upper()
                item = moex_catalog.find(sym) or {}
                try:
                    from app.llm import client as brain, rag
                    hits = rag.search(f"{item.get('name') or sym} {sym}", k=5)
                    res = brain.ask(f"Что происходит с {item.get('name') or sym} ({sym})? "
                                    f"Только факты из контекста, без прогнозов цен.",
                                    hits, _load_state() or {}, max_tokens=260)
                    return self._json({"ok": True, "text": res["text"], "tok_s": res["tok_s"],
                                       "sources": [h.get("title", "") for h in hits]})
                except Exception as exc:      # noqa: BLE001
                    return self._json({"ok": False, "reason": type(exc).__name__})
            if path == "/api/tinvest/summary" and _authed(self):
                from app.data import tinvest
                return self._json(tinvest.summary())
            if path == "/api/ask":
                q = (qs.get("q", [""])[0] or "").strip()
                sym = (qs.get("symbol", [""])[0] or "").upper()
                if not q:
                    return self._json({"ok": False, "reason": "пустой вопрос"})
                from app.data import aliases, moex_catalog, news as news_db
                item = moex_catalog.find(sym) or {}
                words = aliases.words_for(sym, item.get("name") or "")
                hits = [r for r in news_db.latest(1000)
                        if any(w in str(r.get("title", "")).lower() for w in words)][:5]
                try:
                    from app.llm import client as brain
                    ctx_titles = "; ".join(h.get("title", "") for h in hits[:5]) or "новостей нет"
                    prompt = "".join([
                        "Вопрос: ", str(q), chr(10),
                        "Актив: ", str(item.get("name") or sym or "—"), chr(10),
                        "Свежие новости: ", ctx_titles, chr(10),
                        "Ответь по фактам из новостей, коротко (до 120 слов). "
                        "Если данных нет — так и скажи.",
                    ])
                    res = brain.ask(prompt, hits, _load_state() or {}, max_tokens=420)
                    return self._json({"ok": True, "text": res["text"],
                                       "tok_s": res.get("tok_s"),
                                       "sources": [h.get("title", "") for h in hits]})
                except Exception as exc:            # noqa: BLE001 — мозг не поднят
                    return self._json({"ok": False,
                                       "reason": f"мозг недоступен: {type(exc).__name__}"})
            if path == "/api/advice":
                # Совет по активу: правило по вероятности + разбор локального ИИ.
                # Правило и модель показываются раздельно — это не «единая истина».
                sym = chartview.normalize((qs.get("symbol", [""])[0] or "").upper())
                tf = qs.get("tf", ["1D"])[0]
                rows = chartview.bars(sym, tf, 240)
                f = forecast.probability(rows)
                p_up = float(f.get("p_up") or 0.5)
                if p_up >= 0.6:
                    rule = "лонг: вероятность роста выше 60 %"
                elif p_up <= 0.4:
                    rule = "избегать/шорт-риск: вероятность роста ниже 40 %"
                else:
                    rule = "наблюдать: сигнала нет (40–60 %)"
                from app.data import aliases, news as news_db   # moex_catalog — модульный
                item = moex_catalog.find(sym) or {}
                words = aliases.words_for(sym, item.get("name") or "")
                hits = [r for r in news_db.latest(1000)
                        if any(w in str(r.get("title", "")).lower() for w in words)][:6] if words else []
                state = _load_state() or {}
                question = (
                    f"Актив {item.get('name') or sym} ({sym}). Вероятность роста по свечам "
                    f"{p_up:.0%}, признаки: {f.get('parts')}. Свежие новости: "
                    + "; ".join(h.get("title", "") for h in hits[:4])
                    + ". Ответь как риск-менеджер, кратко: 1) что делать сейчас "
                      "(покупать / держать / избегать / ждать) 2) три причины 3) два риска "
                      "4) что отменит этот вывод. Без обещаний доходности."
                )
                try:
                    from app.llm import client as brain
                    res = brain.ask(question, hits, state, max_tokens=320)
                    text, tok_s = res["text"], res.get("tok_s")
                except Exception as exc:            # noqa: BLE001 — мозг не поднят
                    text, tok_s = f"мозг недоступен: {type(exc).__name__}", None
                return self._json({"ok": True, "symbol": sym, "p_up": round(p_up, 3),
                                   "rule": rule, "confidence": f.get("confidence"),
                                   "text": text, "tok_s": tok_s,
                                   "sources": [h.get("title", "") for h in hits]})
            if path == "/api/forecast":
                sym = chartview.normalize((qs.get("symbol", [""])[0] or "").upper())
                tf_raw = qs.get("tf", ["1D"])[0]
                tf_norm = {"1m": "1", "5m": "5", "15m": "15", "1h": "60",
                           "4h": "60", "1d": "1D"}.get(tf_raw, tf_raw)
                try:
                    rows = chartview.bars(sym, tf_norm, 200)
                    return self._json(forecast.probability(rows))
                except Exception as exc:      # noqa: BLE001
                    return self._json({"ok": False, "reason": type(exc).__name__})
            if path == "/api/bars":
                symbol = chartview.normalize(symbol)
                tf_raw = qs.get("tf", ["1"])[0]
                tf_norm = {"1m": "1", "5m": "5", "15m": "15", "1h": "60",
                           "4h": "60", "1d": "1D"}.get(tf_raw, tf_raw)
                try:
                    payload = chartview.bars(symbol, tf_norm, 300)
                except Exception:
                    payload = []
                return self._json(payload)
            if path == "/api/marks":
                try:
                    bars = chartview.bars(symbol, qs.get("tf", ["1"])[0], 300)
                    payload = chartview.marker_times((_load_state() or {}).get("journal") or [], bars)
                except Exception:
                    payload = []
                return self._json(payload)
            if path == "/api/depth":
                try:
                    return self._json(depth.fetch(symbol or
                                                  (CONFIG.get("dom") or {}).get("pair", "XBTUSD"), 10))
                except depth.DepthError:
                    return self._json({"bids": [], "asks": [], "note": "нет источника"})
        if path == "/api/ind" and _authed(self):
            qs = parse_qs(urlparse(self.path).query)
            symbol = (qs.get("symbol", [""])[0] or "").upper()
            try:
                bars = (tape.candles(symbol, "1", limit=300) if symbol in CONFIG["tickers"]
                        else depth.ohlc_rows(symbol or
                                             (CONFIG.get("dom") or {}).get("pair", "XBTUSD"), 60, 96))
                body = json.dumps({"sma20": terminal.sma(bars, 20),
                                   "sma50": terminal.sma(bars, 50)}).encode()
            except Exception:
                body = b'{"sma20": [], "sma50": []}'
            self.send_response(200)
            self.send_header("Content-Type", "application/json")
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)
            return
        if path == "/api/ohlc" and _authed(self):
            qs = parse_qs(urlparse(self.path).query)
            symbol = (qs.get("symbol", [""])[0] or "").upper()
            try:
                futures = {(s or "").upper()
                           for s in ((CONFIG.get("terminal") or {}).get("futures") or [])}
                if "-" in symbol:
                    rows = okx.candles(symbol, "1m", 300)
                elif symbol in futures:
                    rows = tape.futures(symbol, "1", 300)
                elif symbol in CONFIG["tickers"]:
                    rows = tape.candles(symbol, "1", limit=300)
                else:
                    rows = depth.ohlc_rows(
                        symbol or (CONFIG.get("dom") or {}).get("pair", "XBTUSD"), 60, 96)
                body = json.dumps(rows).encode()
            except Exception:
                body = b"[]"
            self.send_response(200)
            self.send_header("Content-Type", "application/json")
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)
            return
        if path == "/api/ping":
            body = b'{"ok": true}'
            self.send_response(200)
            self.send_header("Content-Type", "application/json")
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)
            return
        # Первый запуск: без пароля в приложение не попасть — только на /setup
        if not GUARD.has_password():
            if path != "/setup":
                return _redirect(self, "/setup")
            body = page_setup().encode()
            self.send_response(200)
            self.send_header("Content-Type", "text/html; charset=utf-8")
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)
            return
        if not _authed(self):
            if path != "/login":
                return _redirect(self, "/login")
            body = page_login(locked=GUARD.is_locked()).encode()
            self.send_response(200)
            self.send_header("Content-Type", "text/html; charset=utf-8")
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)
            return
        routes = {"/": page_dashboard, "/positions": page_positions,
                  "/journal": page_journal, "/backtest": page_backtest,
                  "/strategies": page_strategies, "/protections": page_protections,
                  "/control": page_control, "/risk": page_risk, "/dom": page_dom,
                  "/why": page_why, "/news": page_news, "/drift": page_drift,
                  "/learn": page_learn, "/bet": page_bet, "/calib": page_calib,
                  "/ai": page_ai,
                  "/duel": page_duel, "/bets": page_bets}
        if path == "/chart":
            params = parse_qs(urlparse(self.path).query)
            body = page_chart(params.get("t", [""])[0], params.get("tf", [""])[0]).encode()
            self._send_html(body)
            return
        if path == "/terminal":
            return _redirect(self, "/chart")
        if path == "/bookmarks":
            params = parse_qs(urlparse(self.path).query)
            self._send_html(page_bookmarks(params.get("saved", [""])[0]).encode())
            return
        if path == "/notifications":
            self._send_html(page_notifications().encode())
            return
        if path == "/picks":
            self._send_html(page_picks().encode())
            return
        if path == "/copy":
            params = parse_qs(urlparse(self.path).query)
            self._send_html(page_copy(params.get("msg", [""])[0]).encode())
            return
        if path == "/calendar":
            self._send_html(page_calendar().encode())
            return
        if path == "/converter":
            params = parse_qs(urlparse(self.path).query)
            try:
                amount = float(params.get("amount", ["100"])[0] or 100)
            except ValueError:
                amount = 100.0
            self._send_html(page_converter(amount,
                                           (params.get("src", ["USD"])[0] or "USD").upper(),
                                           (params.get("dst", ["RUB"])[0] or "RUB").upper()).encode())
            return
        if path == "/trade":
            params = parse_qs(urlparse(self.path).query)
            self._send_html(page_trade(params.get("symbol", [""])[0]).encode())
            return
        if path == "/market":
            params = parse_qs(urlparse(self.path).query)
            self._send_html(page_market(params.get("tab", ["popular"])[0]).encode())
            return
        if path == "/api/binary/list" and _authed(self):
            from app.core import binary_paper as bp
            sym = (qs.get("symbol", [""])[0] or "SBER").upper()
            return self._json({"trades": bp.list_trades(20), "price": bp.price(sym),
                               "stats": bp.stats()})
        if path == "/api/sparks" and _authed(self):
            syms = [x.strip().upper() for x in (qs.get("symbols", [""])[0] or "").split(",") if x.strip()]
            from concurrent.futures import ThreadPoolExecutor
            out: dict[str, list[float]] = {}
            with ThreadPoolExecutor(max_workers=8) as pool:
                for sym, series in zip(syms[:24], pool.map(_spark_series, syms[:24])):
                    if series:
                        out[sym] = [round(v, 4) for v in series[-24:]]
            return self._json(out)
        if path == "/asset":
            params = parse_qs(urlparse(self.path).query)
            self._send_html(page_asset(params.get("symbol", [""])[0]).encode())
            return
        if path == "/events":
            params = parse_qs(urlparse(self.path).query)
            stake_raw = params.get("stake", [""])[0]
            stake = float(stake_raw) if stake_raw.replace(".", "", 1).isdigit() else None
            sid = _cookies(self).get("tp_sid", "")
            # без общего каркаса страница шла без меню и стилей (дефект 03.12.2026)
            body = _shell("События", "/events",
                          page_events(sid, params.get("league", [""])[0], stake,
                                      top=params.get("top", [""])[0] == "1")).encode()
            self._send_html(body)
            return
        if path == "/dom" and "?" in self.path:
            params = parse_qs(urlparse(self.path).query)
            body = page_dom(params.get("t", [""])[0]).encode()
            self.send_response(200)
            self.send_header("Content-Type", "text/html; charset=utf-8")
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)
            return
        if path.startswith("/api/") and _authed(self):
            if path == "/api/line":
                ui_state.add_line(float(data.get("price", 0)), data.get("symbol", ""))
                return self._json({"ok": True})
            if path == "/api/line/clear":
                ui_state.clear_lines(data.get("symbol", ""))
                return self._json({"ok": True})
            if path == "/api/alert":
                ui_state.add_alert(data.get("symbol", ""), float(data.get("price", 0)),
                                   data.get("dir", "above"))
                return self._json({"ok": True})
            if path == "/api/prefs":
                return self._json(ui_state.save({k: v for k, v in data.items() if k in ui_state.DEFAULTS}))
            if path == "/api/trade":
                st = _load_state() or {}
                price = float(data.get("price") or 0)
                stop = float(data.get("stop") or 0)
                target = float(data.get("target") or 0)
                qty = float(data.get("qty") or 0)
                if not (price and stop and target):
                    return self._json({"verdict": "FAIL", "reasons": ["нужны цена, стоп и цель"]})
                order = {"ticker": data.get("symbol", ""), "entry": price, "stop": stop,
                         "target": target, "p": float(data.get("p") or 0.6), "odd": 0.0}
                verdict = terminal.check_order(order, {
                    "rr_min": CONFIG["limits"]["rr_min"],
                    "trades_today": st.get("trades_today") or 0,
                    "drawdown_pct": st.get("drawdown_pct") or 0.0, "losses_today": 0,
                    "session_used": 0.0, "stops_in_window": 0, "cooldown": False})
                if verdict["verdict"] == "PASS":
                    ui_state.add_intent({"symbol": order["ticker"], "side": data.get("side", "buy"),
                                         "price": price, "qty": qty, "stop": stop, "target": target})
                return self._json(verdict)
                return self._json({"cleared": ui_state.clear_intents()})
            return self._json({"ok": False, "error": "неизвестный api"})
        if path == "/line/remove":
            ui_state.remove_line(form.get("symbol", ""), float(form.get("price", "0") or 0))
            return _redirect(self, "/chart?t=" + form.get("symbol", ""))
        if path == "/password":
            params = parse_qs(urlparse(self.path).query)
            body = page_password(params.get("msg", [""])[0]).encode()
            self.send_response(200)
            self.send_header("Content-Type", "text/html; charset=utf-8")
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)
            return
        if path == "/screener":
            params = parse_qs(urlparse(self.path).query)
            body = page_screener(params.get("market", [""])[0], params.get("order", ["change"])[0],
                                 params.get("min_price", [""])[0],
                                 params.get("max_price", [""])[0]).encode()
            self._send_html(body)
            return
        if path == "/settings":
            params = parse_qs(urlparse(self.path).query)
            body = page_settings(params.get("tab", ["charts"])[0],
                                 params.get("saved", [""])[0]).encode()
            self.send_response(200)
            self.send_header("Content-Type", "text/html; charset=utf-8")
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)
            return
        if path in ("/learn", "/bet", "/calib"):   # не startswith: "/bet" ловит "/bets"
            params = parse_qs(urlparse(self.path).query)
            msg = params.get("msg", [""])[0]
            page_fn = {"/learn": page_learn, "/bet": page_bet, "/calib": page_calib}[path]
            body = page_fn(msg).encode()
            self.send_response(200)
            self.send_header("Content-Type", "text/html; charset=utf-8")
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)
            return
        if self.path.startswith("/journal.csv"):
            body = journal_csv().encode("utf-8-sig")
            self.send_response(200)
            self.send_header("Content-Type", "text/csv; charset=utf-8")
            self.send_header("Content-Disposition",
                             'attachment; filename="trade-journal.csv"')
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)
            return
        if self.path.startswith("/news"):
            params = parse_qs(urlparse(self.path).query)
            body = page_news(bool(params.get("digest", [""])[0])).encode()
            ctype = "text/html; charset=utf-8"
        elif self.path.startswith("/why"):
            params = parse_qs(urlparse(self.path).query)
            body = page_why(params.get("ts", [""])[0], params.get("ticker", [""])[0]).encode()
            ctype = "text/html; charset=utf-8"
        elif self.path.startswith("/ai"):
            params = parse_qs(urlparse(self.path).query)
            body = page_ai(params.get("q", [""])[0], params.get("ask", [""])[0]).encode()
            ctype = "text/html; charset=utf-8"
        elif self.path.startswith("/api/status"):
            body = json.dumps(status(), ensure_ascii=False).encode()
            ctype = "application/json; charset=utf-8"
        elif path in routes:            # path без ?query: иначе редирект с msg давал 404
            try:
                body = routes[path]().encode()
            except Exception:
                # панель не имеет права отдавать пустой ответ: причина видна и в UI, и в логе
                err = traceback.format_exc()
                print(f"[ui] {self.path}: {err}", file=sys.stderr, flush=True)
                body = ("<pre>Ошибка страницы:\n" + err.replace("&", "&amp;").replace("<", "&lt;")
                        + "</pre>").encode()
                self.send_response(500)
                self.send_header("Content-Type", "text/html; charset=utf-8")
                self.send_header("Content-Length", str(len(body)))
                self.end_headers()
                self.wfile.write(body)
                return
            ctype = "text/html; charset=utf-8"
        else:
            self.send_response(404)
            self.send_header("Content-Length", "0")
            self.end_headers()
            return
        self.send_response(200)
        self.send_header("Content-Type", ctype)
        if ctype.startswith("text/html"):
            self.send_header("Cache-Control", "no-store, must-revalidate")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def do_POST(self):
        length = int(self.headers.get("Content-Length") or 0)
        raw = self.rfile.read(length).decode("utf-8") if length else ""
        is_json = "application/json" in (self.headers.get("Content-Type") or "")
        try:
            data = json.loads(raw) if (is_json and raw) else {}
        except json.JSONDecodeError:
            data = {}
        form = {k: v[0] for k, v in parse_qs(raw).items()} if not is_json else {}
        path = self.path.split("?")[0]

        if path == "/setup":
            password, repeat = form.get("password", ""), form.get("repeat", "")
            if len(password) < 8:
                return self._html(page_setup("Пароль короче 8 символов"))
            if password != repeat:
                return self._html(page_setup("Пароли не совпадают"))
            GUARD.set_password(password)
            Identity(ROOT).ensure()
            token = _new_session()
            return _redirect(self, "/", f"tp_sid={token}; Path=/; HttpOnly; SameSite=Strict")

        if path == "/reset":
            host = (self.client_address or ("",))[0]
            if host not in ("127.0.0.1", "::1", "localhost"):
                return self._html(page_login("Сброс возможен только с этого ПК"))
            GUARD.state_path.unlink(missing_ok=True)   # тот же путь, что читает Guard
            SESSIONS.clear()
            return _redirect(self, "/setup")
        if path == "/login":
            if GUARD.is_locked():
                return self._html(page_login(locked=True))
            res = GUARD.check(form.get("password", ""))
            if res["action"] == "ok":
                from app.core import totp
                secret = GUARD.totp_secret()
                if secret and not totp.verify(secret, form.get("code", "")):
                    return self._html(page_login("Пароль верный, но нужен код 2FA."))
                token = _new_session()
                return _redirect(self, "/", f"tp_sid={token}; Path=/; HttpOnly; SameSite=Strict")
            if res["action"] in ("block", "wipe"):
                return self._html(page_login(locked=True))
            if res["action"] == "alert":
                self._alert_owner(res["attempts"])
                return self._html(page_login(f"Неверный пароль. Попыток: {res['attempts']}. "
                                             "При 7 доступ блокируется, в бот ушла тревога."))
            return self._html(page_login(f"Неверный пароль. Попыток: {res['attempts']}."))

        if not _authed(self):
            return _redirect(self, "/login")

        if path == "/logout":
            SESSIONS.pop(_cookies(self).get("tp_sid", ""), None)
            return _redirect(self, "/login", "tp_sid=; Path=/; Max-Age=0")

        sid = _cookies(self).get("tp_sid", "")
        if path == "/order":
            st = _load_state() or {}
            try:
                entry = float(form.get("entry", "0"))
                stop = float(form.get("stop", "0"))
                target = float(form.get("target", "0"))
                prob = float(form.get("p", "0"))
            except ValueError:
                return _redirect(self, f"/terminal?msg=числа не распознаны")
            order = {"ticker": form.get("ticker", ""), "entry": entry, "stop": stop,
                     "target": target, "p": prob, "odd": 0.0}
            gate_state = {"rr_min": CONFIG["limits"]["rr_min"],
                          "trades_today": st.get("trades_today") or 0,
                          "drawdown_pct": st.get("drawdown_pct") or 0.0,
                          "losses_today": 0, "session_used": 0.0,
                          "stops_in_window": 0, "cooldown": False}
            verdict = terminal.check_order(order, gate_state)
            msg = ("PASS" if verdict["verdict"] == "PASS" else "FAIL: " + "; ".join(verdict["reasons"]))
            if verdict["verdict"] == "PASS":
                msg += f" · R:R {verdict['rr']} · ставка {verdict['stake_pct']}"
            return _redirect(self, f"/terminal?t={order['ticker']}&msg={msg}")

        if path.startswith("/coupon/"):
            action = path.rsplit("/", 1)[-1]
            if action == "add":
                note = coupon.add(sid, form.get("event", ""), form.get("outcome", ""),
                                  float(form.get("odd", "0") or 0))
            elif action == "remove":
                note = coupon.remove(sid, int(form.get("index", "-1") or -1))
            elif action == "clear":
                note = coupon.clear(sid)
            else:
                note = "неизвестное действие"
            stake = form.get("stake", "")
            return _redirect(self, f"/events?msg={note}" + (f"&stake={stake}" if stake else ""))

        if path == "/fav":
            favorites.toggle(form.get("key", ""))
            return _redirect(self, "/events")

        if path.startswith("/api/") and _authed(self):
            if path == "/api/line":
                ui_state.add_line(float(data.get("price", 0)), data.get("symbol", ""))
                return self._json({"ok": True})
            if path == "/api/line/clear":
                ui_state.clear_lines(data.get("symbol", ""))
                return self._json({"ok": True})
            if path == "/api/alert":
                ui_state.add_alert(data.get("symbol", ""), float(data.get("price", 0)),
                                   data.get("dir", "above"))
                return self._json({"ok": True})
            if path == "/api/prefs":
                return self._json(ui_state.save({k: v for k, v in data.items() if k in ui_state.DEFAULTS}))
            if path == "/api/trade":
                st = _load_state() or {}
                price = float(data.get("price") or 0)
                stop = float(data.get("stop") or 0)
                target = float(data.get("target") or 0)
                qty = float(data.get("qty") or 0)
                if not (price and stop and target):
                    return self._json({"verdict": "FAIL", "reasons": ["нужны цена, стоп и цель"]})
                order = {"ticker": data.get("symbol", ""), "entry": price, "stop": stop,
                         "target": target, "p": float(data.get("p") or 0.6), "odd": 0.0}
                verdict = terminal.check_order(order, {
                    "rr_min": CONFIG["limits"]["rr_min"],
                    "trades_today": st.get("trades_today") or 0,
                    "drawdown_pct": st.get("drawdown_pct") or 0.0, "losses_today": 0,
                    "session_used": 0.0, "stops_in_window": 0, "cooldown": False})
                if verdict["verdict"] == "PASS":
                    ui_state.add_intent({"symbol": order["ticker"], "side": data.get("side", "buy"),
                                         "price": price, "qty": qty, "stop": stop, "target": target})
                return self._json(verdict)
            if path == "/api/cancel_all":
                return self._json({"cleared": ui_state.clear_intents()})
            if path == "/api/binary/open":
                from app.core import binary_paper as bp
                res = bp.open_trade(str(data.get("symbol", "SBER")),
                                    str(data.get("side", "up")),
                                    float(data.get("amount") or 0),
                                    int(data.get("secs") or 60))
                return self._json(res)
            return self._json({"ok": False, "error": "неизвестный api"})
        if path == "/line/remove":
            ui_state.remove_line(form.get("symbol", ""), float(form.get("price", "0") or 0))
            return _redirect(self, "/chart?t=" + form.get("symbol", ""))
        if path == "/settings":
            data = {}
            if form.get("chart_type"):
                data["kind"] = "line" if form["chart_type"].startswith("line") else "candles"
            if form.get("tf"):
                data["tf"] = form["tf"]
            if form.get("symbol"):
                data["symbol"] = form["symbol"].upper()
            if form.get("lot", "").isdigit():
                data["lot"] = int(form["lot"])
            real = {}
            if form.get("real_balance"):
                try:
                    real["balance"] = float(form["real_balance"])
                except ValueError:
                    pass
            if form.get("real_currency"):
                real["currency"] = form["real_currency"].upper()[:8]
            if form.get("real_connected"):
                real["connected"] = True
            if real:
                accounts.save({"real": real})
            ui_state.save(data)
            return _redirect(self, "/settings?tab=" + form.get("tab", "charts") + "&saved=сохранено")
        if path == "/bookmarks/add":
            from app.ui import extras
            extras.add_bookmark(form.get("title", ""), form.get("url", ""), form.get("note", ""))
            return _redirect(self, "/bookmarks?saved=добавлено")
        if path == "/bookmarks/remove":
            from app.ui import extras
            extras.remove_bookmark(form.get("url", ""))
            return _redirect(self, "/bookmarks?saved=удалено")
        if path == "/copy/sync":
            from app.ui import extras
            try:
                mult = float(form.get("multiplier") or 1)
            except ValueError:
                mult = 1.0
            extras.copy_sync(multiplier=mult)
            return _redirect(self, "/copy?msg=синхронизировано")
        if path == "/2fa/start":
            from app.core import totp
            secret = totp.new_secret()
            sid = _cookies(self).get("tp_sid", "")
            PENDING_TOTP[sid] = secret
            body = ('<div class="card"><div class="k">Включение 2FA</div>'
                    '<div class="sub">1) Добавьте секрет в приложение-аутентификатор.</div>'
                    f'<div style="font-family:monospace;font-size:15px;margin:8px 0">{secret}</div>'
                    f'<div class="sub" style="word-break:break-all">{totp.provisioning_uri(secret)}</div>'
                    '<div class="sub">2) Введите текущий код, чтобы подтвердить.</div>'
                    '<form method="post" action="/2fa/confirm" style="margin-top:8px">'
                    '<input name="code" inputmode="numeric" style="padding:8px;width:140px"> '
                    '<button style="padding:9px 16px">Подтвердить</button></form></div>')
            return self._html(_shell("2FA", "/settings", body))
        if path == "/2fa/confirm":
            from app.core import totp
            sid = _cookies(self).get("tp_sid", "")
            secret = PENDING_TOTP.get(sid, "")
            if secret and totp.verify(secret, form.get("code", "")):
                GUARD.set_totp(secret)
                PENDING_TOTP.pop(sid, None)
                return _redirect(self, "/settings?tab=security&saved=2FA включена")
            return self._html(_shell("2FA", "/settings",
                                     '<div class="empty">Код не подошёл.</div>'))
        if path == "/2fa/disable":
            from app.core import totp
            secret = GUARD.totp_secret()
            if secret and totp.verify(secret, form.get("code", "")):
                GUARD.clear_totp()
                return _redirect(self, "/settings?tab=security&saved=2FA отключена")
            return self._html(_shell("2FA", "/settings",
                                     '<div class="empty">Код не подошёл — 2FA не отключена.</div>'))
        if path == "/password":
            current, new, repeat = (form.get("current", ""), form.get("password", ""),
                                    form.get("repeat", ""))
            if len(new) < 8:
                return self._html(page_password("Новый пароль короче 8 символов"))
            if new != repeat:
                return self._html(page_password("Новые пароли не совпадают"))
            if not GUARD.check(current)["action"] == "ok":
                return self._html(page_password("Текущий пароль неверный"))
            GUARD.set_password(new)
            return self._redirect_home()
        if path == "/learn/answer":
            res = learn.answer("admin", form.get("item", ""), int(form.get("rating", "1")),
                               path=ROOT / "data" / "learn.db")
            label = "верно" if int(form.get("rating", "1")) >= 3 else "ошибка"
            return _redirect(self, f"/learn?msg={label}")

        if path == "/backtest/run":
            import subprocess, sys as _sys
            subprocess.Popen([_sys.executable, str(ROOT / "tools" / "weekly.py")],
                             cwd=str(ROOT), stdout=subprocess.DEVNULL,
                             stderr=subprocess.DEVNULL)
            return _redirect(self, "/backtest?msg=пересчёт запущен, обновите через минуту")
        if path == "/bet/close":
            try:
                bid = int(form.get("id", "0"))
                fair = float(form.get("close_fair") or 0)
                result = form.get("result", "win")
            except ValueError:
                return _redirect(self, "/bet?msg=неверные данные закрытия")
            bets.close(bid, 0.0, fair, result, path=ROOT / "data" / "bets.db")
            return _redirect(self, "/bet?msg=ставка закрыта, CLV посчитан")
        if path == "/bet":
            try:
                event = form.get("event", "").strip()
                odd = float(form.get("odds", "0"))
                fair = float(form.get("fair", "0"))
            except ValueError:
                return _redirect(self, "/bet?msg=числа+не+распознаны")
            if not event or not (1.01 <= odd <= 100) or not (0 < fair < 1):
                return _redirect(self, "/bet?msg=проверьте+поля")
            ev = betmath.ev(fair, odd)
            stake = betmath.kelly_quarter(fair, odd)
            if ev >= 0.03 and stake > 0:
                bets.add(path=ROOT / "data" / "bets.db", event=event, odds=odd,
                         fair_p=fair, ev=ev, stake=stake)
                msg = f"записано: EV {ev:+.1%}, ставка {stake:.1%} банка"
            else:
                msg = f"не записано: EV {ev:+.1%} ниже порога +3 % или ставка нулевая"
            return _redirect(self, "/bet?msg=" + msg)

        if path == "/calib/run":
            import subprocess
            import sys as _sys
            subprocess.Popen([_sys.executable, str(ROOT / "tools" / "calibrate.py")],
                             cwd=str(ROOT), stdout=subprocess.DEVNULL,
                             stderr=subprocess.DEVNULL)
            return _redirect(self, "/calib?msg=пересчёт запущен, обновите через минуту")

        return _redirect(self, "/")

    def _redirect_home(self) -> None:
        _redirect(self, "/?msg=пароль обновлён")

    def _json(self, payload) -> None:
        body = json.dumps(payload, ensure_ascii=False).encode()
        self.send_response(200)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def _send_html(self, body: bytes) -> None:
        self.send_response(200)
        self.send_header("Content-Type", "text/html; charset=utf-8")
        self.send_header("Cache-Control", "no-store, must-revalidate")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def _html(self, text: str) -> None:
        body = text.encode()
        self.send_response(200)
        self.send_header("Content-Type", "text/html; charset=utf-8")
        self.send_header("Cache-Control", "no-store, must-revalidate")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def _alert_owner(self, attempts: int) -> None:
        try:
            from app.bot import env as bot_env
            from app.bot.client import TelegramAPI
            token, ids = bot_env.token(), sorted(bot_env.allowed_ids())
            if token and ids:
                TelegramAPI(token).send(ids[0], f"⚠️ trade-portable: {attempts} неверных попыток "
                                                f"входа. Следующие 2 — блокировка.")
        except Exception:
            pass

    def log_message(self, *args):
        pass


def serve(port: int = 8791, host: str = "127.0.0.1") -> ThreadingHTTPServer:
    try:                       # отметка сборки: по ней ensure_up видит устаревший процесс
        (ROOT / "logs" / "ui.build").write_text(str(int(__import__("time").time())),
                                                encoding="utf-8")
    except OSError:
        pass
    return ThreadingHTTPServer((host, port), Handler)


if __name__ == "__main__":
    # порт переопределяется: копии на одном ПК не должны драться за 8791
    srv = serve(int(os.environ.get("TRADE_UI_PORT") or CONFIG["ports"]["ui"]))
    print(f"панель: http://127.0.0.1:{srv.server_address[1]}/", flush=True)
    srv.serve_forever()
