# -*- coding: utf-8 -*-
"""Команды бота: интерфейс как в боте заявок (меню, карточки) + старый слой команд.

Новый слой отвечает за то, что видит владелец в Telegram: постоянное меню снизу,
цветные инлайн-кнопки, карточки инструмента/портфеля/алертов. Старые команды
(/cycle, /calib, /bet, /learn и т.д.) сохранены без изменений — на них опираются
тесты и панель, ломать их нельзя.
"""
from __future__ import annotations
import json
from pathlib import Path

from app.bot import actions, registry, ui, watch
from app.bot import alerts as bot_alerts
from app.learn import session as learn
from app.bet import journal as bets, odds as betmath

ROOT = Path(__file__).resolve().parents[2]
NL = chr(10)

TECH = NL.join(["", "<b>Технические команды</b>",
                "/cycle — прогнать paper-цикл", "/calib — калибровка",
                "/protections — срабатывания защит", "/drift — детекторы дрейфа",
                "/journal — журнал решений", "/why — объяснить последнюю сделку",
                "/lines — архив линий букмекеров", "/odds — EV и размер ставки",
                "/bet, /bets — журнал ставок (paper)", "/learn — режим обучения",
                "/instances — экземпляры",
                "/events — события дня и кэфы (Pinnacle/TheSportsDB)",
                "/moves — движение линии с прошлого снимка",
                "/stats — итоги журнала (win rate, P&L)", "/export — журнал в CSV",
                "/backup — копия данных проекта", "/id — chat id и id экземпляра",
                "/delete, /wipe, /update, /patch — обслуживание (с кодом)"])

HELP = ui.HELP + NL + TECH

MENU = ui.welcome_kb()


def _status_text() -> str:
    cfg = json.loads((ROOT / "config" / "app.json").read_text(encoding="utf-8"))
    return f"trade-portable v{cfg['version']} · режим paper · порт UI {cfg['ports']['ui']}"


# ------------------------------------------------------------------ данные UI
def _state(base: Path) -> dict:
    path = base / "data" / "state.json"
    if path.exists():
        try:
            return json.loads(path.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            pass
    return {}


def _accounts() -> dict:
    from app.core import accounts
    return accounts.load()


def _quotes() -> dict:
    from app.data import moex_catalog
    try:
        return moex_catalog.quotes()
    except Exception:                                   # noqa: BLE001 — сеть ISS
        return {}


def _watchlist(base: Path) -> list[str]:
    return watch.load(base / "data" / "watchlist.json")


def _items(symbols: list[str]) -> dict:
    from app.data import moex_catalog
    out = {}
    for sym in symbols:
        out[sym] = moex_catalog.find(sym) or {"symbol": sym, "name": sym}
    return out


# ------------------------------------------------------------------ ответы меню
def _quote_reply(base: Path, symbol: str) -> dict:
    from app.data import moex_catalog
    sym = (symbol or "").strip().upper()
    item = moex_catalog.find(sym)
    if not item:
        hits = moex_catalog.search(sym, limit=1)
        item = hits[0] if hits else None
    if not item:
        return {"text": f"Не нашёл «{sym}». Попробуйте /quote сбер или /quote SBER",
                "markup": ui.main_kb()}
    sym = item["symbol"]
    quotes = _quotes()
    return {"text": ui.quote_card(item, quotes.get(sym)), "markup": ui.main_kb()}


def _quotes_reply(base: Path, _arg: str = "") -> dict:
    symbols = _watchlist(base)
    return {"text": ui.quotes_card(symbols, _items(symbols), _quotes()),
            "markup": ui.tickers_kb(symbols)}


def _forecast_reply(base: Path, symbol: str = "") -> dict:
    import datetime as dt
    from app.data import loader
    from app.features import forecast
    symbols = _watchlist(base)
    sym = (symbol or "").strip().upper() or (symbols[0] if symbols else "SBER")
    end = dt.date.today()
    start = end - dt.timedelta(days=180)
    try:
        bars = loader.fetch_candles(sym, start.isoformat(), end.isoformat(), interval=24)
    except Exception as exc:                            # noqa: BLE001 — сеть
        return {"text": f"<b>{sym}</b>{NL}Свечи не загрузились: {type(exc).__name__}. "
                        f"Проверьте связь с ISS и повторите.", "markup": ui.main_kb()}
    return {"text": ui.forecast_card(sym, forecast.probability(bars)), "markup": ui.main_kb()}


def _alerts_reply(base: Path, _arg: str = "") -> dict:
    return {"text": ui.alerts_card(bot_alerts.rows(base / "data" / "bot_alerts.json"), _quotes()),
            "markup": ui.main_kb()}


def _news_reply(base: Path, query: str = "") -> dict:
    from app.data import news as news_db
    if query:
        from app.llm.rag import search as rag_search
        return {"text": ui.news_card(rag_search(query, k=6), query), "markup": ui.main_kb()}
    return {"text": ui.news_card(news_db.latest(6)), "markup": ui.main_kb()}


def _portfolio_reply(base: Path, _arg: str = "") -> dict:
    return {"text": ui.portfolio_card(_state(base), _accounts()), "markup": ui.main_kb()}


def _paper_reply(base: Path, _arg: str = "") -> dict:
    return {"text": ui.paper_card(_state(base)), "markup": ui.main_kb()}


def _settings_reply(base: Path, _arg: str = "") -> dict:
    return {"text": ui.settings_card(_watchlist(base), _accounts()), "markup": ui.main_kb()}


def _help_reply(_base: Path, _arg: str = "") -> dict:
    return {"text": HELP, "markup": ui.main_kb()}


BUTTONS = {
    "📊 Котировки": _quotes_reply,
    "📈 Прогноз": _forecast_reply,
    "🔔 Алерты": _alerts_reply,
    "📰 Новости": _news_reply,
    "💼 Портфель": _portfolio_reply,
    "🧪 Тест-капитал": _paper_reply,
    "⚙️ Настройки": _settings_reply,
    "❓ Помощь": _help_reply,
}


def _status(base: Path) -> dict:
    import time as _time
    cfg = json.loads((base / "config" / "app.json").read_text(encoding="utf-8"))
    quotes = _quotes()
    ts = quotes.get("_ts") or 0
    age = int(_time.time() - ts) if ts else None
    if age is None:
        fresh = "нет данных"
    elif age < 120:
        fresh = f"{age} c назад"
    else:
        fresh = f"{age // 60} мин назад — данные старые"
    state = _state(base)
    return {"text": (f"<b>trade-portable</b> v{cfg['version']}{NL}"
                     f"режим: paper · порт UI {cfg['ports']['ui']}{NL}"
                     f"котировки ISS: {fresh}{NL}"
                     f"капитал (тест): {state.get('equity', '—')} ₽{NL}"
                     f"наблюдение: {', '.join(_watchlist(base))}"),
            "markup": ui.main_kb()}


def _set_real(base: Path, raw: str) -> dict:
    from app.core import accounts
    try:
        value = float(raw.replace(" ", "").replace(",", "."))
    except ValueError:
        return {"text": "формат: /real 100000", "markup": ui.main_kb()}
    data = accounts.load()
    data.setdefault("real", {})["balance"] = value
    data["real"]["connected"] = True
    data["real"]["note"] = "задано вручную владельцем"
    accounts.save(data)
    shown = f"{value:,.2f}".replace(",", " ")
    return {"text": f"реальный капитал записан: {shown} ₽ (вручную, не с брокера)",
            "markup": ui.main_kb()}


# ------------------------------------------------------------- старые команды
def _run_cycle(base: Path) -> str:
    """Цикл гоняет отдельный интерпретатор: у бота и у конвейера могут быть разные venv."""
    import subprocess
    try:
        res = subprocess.run(["python", str(base / "tools" / "paper_cycle.py")],
                             capture_output=True, text=True, timeout=180, cwd=str(base))
    except (OSError, subprocess.TimeoutExpired) as exc:
        return f"цикл не запустился: {type(exc).__name__}"
    lines = [ln for ln in (res.stdout or res.stderr or "").strip().splitlines() if ln]
    if not lines:
        return "цикл без вывода: смотрите logs/"
    return NL.join(lines[:3])


def _items_learn(base: Path):
    return learn.load_items(base / "content" / "items.json")


def _current_path(base: Path) -> Path:
    return base / "data" / "learn_current.json"


def _learn_start(base: Path, user: int) -> str:
    items = _items_learn(base)
    if not items:
        return "Контент не найден."
    picked = learn.pick(str(user), items, path=base / "data" / "learn.db")
    if not picked:
        return "На сегодня всё: новых нет, просроченных нет."
    item = picked[0]
    _current_path(base).write_text(json.dumps({"user": user, "item": item["id"]}), encoding="utf-8")
    opts = NL.join(f"{i + 1}) {o}" for i, o in enumerate(item["options"]))
    return item["q"] + NL + opts + NL + "ответ: /answer номер"


def _answer(base: Path, user: int, choice: int) -> str:
    path = _current_path(base)
    if not path.exists():
        return "Нет активного вопроса: /learn"
    cur = json.loads(path.read_text(encoding="utf-8"))
    if cur.get("user") != user:
        return "Это вопрос другого пользователя."
    item = next((i for i in _items_learn(base) if i["id"] == cur["item"]), None)
    if not item:
        return "Вопрос не найден."
    ok = (choice - 1) == item["correct"]
    learn.answer(str(user), item["id"], 3 if ok else 1, path=base / "data" / "learn.db")
    path.unlink()
    return ("Верно. " if ok else "Неверно. ") + item["why"]


def _legacy(update: dict, root: Path | None = None) -> str | None:
    base = Path(root or ROOT)
    msg = update.get("message") or {}
    text = (msg.get("text") or "").strip()
    if not text:
        return None
    parts = text.split()
    cmd = parts[0].split("@")[0].lower()
    if cmd == "/calib":
        path = base / "data" / "calibration.json"
        if not path.exists():
            return "Калибровки нет: откройте /calib в панели и нажмите «Пересчитать»."
        data = json.loads(path.read_text(encoding="utf-8"))
        runs = data.get("runs") or {}
        return NL.join([f"калибровка {data.get('ts', '')[:16]}"] +
                       [f"{k}: ECE {v.get('ece')} · Brier {v.get('brier')}" for k, v in runs.items()])
    if cmd == "/cycle":
        return _run_cycle(base)
    if cmd == "/ai":
        question = " ".join(parts[1:]).strip()
        if not question:
            return "формат: /ai что нового по санкциям?"
        from app.llm import client as brain, rag
        state = json.loads((base / "data" / "state.json").read_text(encoding="utf-8")) \
            if (base / "data" / "state.json").exists() else {}
        try:
            res = brain.ask(question, rag.search(question, k=4), state, max_tokens=280)
        except brain.BrainError as exc:
            return f"Мозг не ответил: {exc}. Запуск: START_BRAIN.bat"
        return f"{res['text']}{NL}({res['tok_s']} ток/с)"
    if cmd == "/protections":
        path = base / "data" / "protections.json"
        if not path.exists():
            return "Отчёта защит нет: запустите /cycle или tools/weekly.py"
        data = json.loads(path.read_text(encoding="utf-8"))
        rows = [f"отчёт {data.get('ts', '')[:16]}"]
        for setup, run in (data.get("runs") or {}).items():
            hits = (run.get("protections") or {}).get("hits") or {}
            rows.append(f"{setup}: стоп-серия {hits.get('StoplossGuard', 0)}, "
                        f"кулдаун {hits.get('CooldownPeriod', 0)}, "
                        f"убыт. пара {hits.get('LowProfitPairs', 0)} · "
                        f"ожидание {run.get('expectancy_R')}R")
        state = base / "data" / "state.json"
        if state.exists():
            duel = json.loads(state.read_text(encoding="utf-8")).get("duel_verdict") or {}
            if duel:
                rows.append(f"A/B в цикле: n={duel.get('n')} · {duel.get('verdict')}")
        return NL.join(rows)
    if cmd == "/drift":
        state = base / "data" / "state.json"
        if not state.exists():
            return "Детекторы ещё не получали данных: нужен цикл со сделками."
        rep = json.loads(state.read_text(encoding="utf-8")).get("drift_report") or {}
        if not rep:
            return "Детекторы ещё не получали данных: нужен цикл со сделками."
        dets = rep.get("detectors") or {}
        return (f"наблюдений {rep.get('seen', 0)} · тревог {rep.get('alarms', 0)}\n"
                + " · ".join(f"{k}: {v.get('срабатываний')}" for k, v in dets.items())
                + (f"\nпоследняя: {rep.get('detected_at')}" if rep.get("detected_at") else ""))
    if cmd == "/why":
        state = base / "data" / "state.json"
        if not state.exists():
            return "Журнал пуст: объяснять нечего."
        rows = json.loads(state.read_text(encoding="utf-8")).get("journal") or []
        if not rows:
            return "Журнал пуст: объяснять нечего."
        trade = rows[-1]
        from app.llm import client as brain, rag
        try:
            res = brain.explain(trade, {}, rag.search(str(trade.get("ticker", "")), k=3))
        except brain.BrainError as exc:
            return f"Мозг не ответил: {exc}. Сделка: {trade}"
        return f"{trade.get('ticker')} · p={trade.get('p')} · исход={trade.get('outcome')}{NL}{res['text']}"
    if cmd == "/lines":
        from app.bet import lines
        st = lines.summary(base / "data" / "bets.db")
        if not st["total"]:
            return "Линии нет: python tools/lines_fetch.py"
        rows = lines.sample(3, base / "data" / "bets.db")
        head = f"в базе {st['total']} коэффициентов (бесплатный архив)"
        body = NL.join(f"{r['date']} {r['match']} {r['h']}/{r['d']}/{r['a']} "
                       f"({r['book']}, маржа {r['margin']:.1%})" for r in rows)
        return head + NL + body
    if cmd == "/instances":
        return registry.list_text(base / "data" / "instances.json")
    if cmd in ("/delete", "/wipe", "/update", "/patch"):
        kind = cmd[1:]
        if len(parts) == 1:
            return actions.preview(base, kind)
        if len(parts) >= 3 and parts[1] == "confirm":
            return actions.confirm(base, parts[2])["text"]
        req = actions.request(base, kind)
        return req["text"] + NL + "подтвердить: " + cmd + " confirm " + req["code"]
    if cmd == "/odds" and len(parts) >= 4:
        try:
            prob, odd = float(parts[1]), float(parts[2])
            market = [float(x) for x in parts[3:]]
        except ValueError:
            return "формат: /odds <p> <кэф> <кэф1> <кэф2> [кэф3]"
        res = betmath.decide(prob, odd, market)
        return (f"{res['verdict']} · EV {res['ev']:+.1%} · маржа {res['margin']:.1%} · "
                f"ставка {res['stake_pct']:.1%}" + ("" if not res["reasons"] else NL + "; ".join(res["reasons"])))
    if cmd == "/bet" and len(parts) >= 5:
        try:
            bid = bets.add(path=base / "data" / "bets.db",
                           event=" ".join(parts[1:-3]), odds=float(parts[-3]),
                           fair_p=float(parts[-2]), ev=betmath.ev(float(parts[-2]), float(parts[-3])),
                           stake=betmath.kelly_quarter(float(parts[-2]), float(parts[-3])))
        except ValueError:
            return "формат: /bet <событие> <кэф> <fair_p> <p>"
        return f"записано в журнал, id={bid} (paper)"
    if cmd == "/bets":
        st = bets.stats(base / "data" / "bets.db")
        return (f"ставок: {st['n']}, рассчитано: {st['settled']}, побед: {st['wins']}, "
                f"hit: {st['hit']}, CLV: {st['clv_mean']}")
    if cmd == "/learn":
        return _learn_start(base, msg.get("chat", {}).get("id", 0))
    if cmd == "/answer" and len(parts) > 1 and parts[1].isdigit():
        return _answer(base, msg.get("chat", {}).get("id", 0), int(parts[1]))
    if cmd == "/progress":
        from app.learn import store
        return (f"Ответов всего: "
                f"{store.count_reviews(str(msg.get('chat', {}).get('id', 0)), path=base / 'data' / 'learn.db')}")
    if cmd == "/journal":
        state = base / "data" / "state.json"
        if not state.exists():
            return "Журнал пуст."
        rows = json.loads(state.read_text(encoding="utf-8")).get("journal", [])
        return f"Записей в журнале: {len(rows)}" if rows else "Журнал пуст."
    if cmd == "/events":
        return _events_reply()
    if cmd == "/moves":
        return _moves_reply()
    if cmd == "/stats":
        return _stats(base)
    if cmd == "/export":
        return _export(base)
    if cmd == "/backup":
        return _backup(base)
    if cmd == "/id":
        chat = msg.get("chat", {}).get("id", 0)
        from app.core.identity import Identity
        ident = Identity(base).ensure()
        return {"text": f"chat id: <code>{chat}</code>" + NL +
                        f"экземпляр: <code>{ident.get('instance_id', '—')}</code>",
                "markup": ui.main_kb()}
    return None


def _events_reply() -> dict:
    """События и кэфы в боте: живые линии Pinnacle + счёт TheSportsDB (кэш 10 минут)."""
    lines = ["<b>События и кэфы</b>"]
    try:
        from app.bet import liveodds
        rows = liveodds.live_moneyline(6)
    except Exception:                                     # noqa: BLE001
        rows = []
    if rows:
        for r in rows:
            o = r.get("odds") or []
            odds = " · ".join(f"{lab} {v}" for lab, v in zip(("1", "X", "2"), o))
            lines.append(f"• {r['home']} — {r['away']}" if False else
                         f"• {r.get('start', '')[-5:]} <b>{r['home']}</b> — {r['away']} · {odds}")
    else:
        lines.append("линии Pinnacle сейчас не отвечают")
    try:
        from app.bet import feed
        live = feed.livescore()[:4]
        if live:
            lines.append("")
            lines.append("<b>Идут сейчас</b>")
            for e in live:
                lines.append(f"• {e['home']} — {e['away']} <b>{e['score']}</b> ({e['status']})")
    except Exception:                                     # noqa: BLE001
        pass
    lines.append("")
    lines.append("<i>черновик для анализа, не ставка; 18+</i>")
    return {"text": NL.join(lines), "markup": ui.main_kb()}


def _moves_reply() -> dict:
    """Движение линии: что изменилось с прошлого снимка сильнее 4 %."""
    try:
        from app.bet import liveodds, movement
        rows = liveodds.live_moneyline(40)
        moves = movement.observe(rows)
        since = movement.since()
    except Exception:                                     # noqa: BLE001
        return {"text": "линии недоступны — источник не ответил", "markup": ui.main_kb()}
    if not moves:
        return {"text": "Движения сильнее 4 % нет. Снимок обновлён — /moves через пару минут "
                        "покажет разницу.", "markup": ui.main_kb()}
    lines = ["<b>Движение линии</b>", f"<i>с прошлого снимка ({since}), порог 4 %</i>"]
    for m in moves[:8]:
        arrow = "▼" if m["pct"] < 0 else "▲"
        lines.append(f"{arrow} {m['event']} · {m['outcome']}: {m['from']} → {m['to']} "
                     f"({m['pct']:+.1f}%)")
    return {"text": NL.join(lines), "markup": ui.main_kb()}


def _stats(base: Path) -> dict:
    """Итоги журнала — как /stats в боте заявок: числа, а не «всё хорошо»."""
    state = base / "data" / "state.json"
    rows = []
    if state.exists():
        rows = json.loads(state.read_text(encoding="utf-8")).get("journal") or []
    if not rows:
        return {"text": "Журнал пуст — сделок ещё не было. /cycle прогонит paper-цикл.",
                "markup": ui.main_kb()}
    wins = sum(1 for r in rows if r.get("outcome") == 1)
    pnls = [float(r.get("pnl_pct") or 0.0) for r in rows]
    total = sum(pnls)
    best = max(pnls) if pnls else 0.0
    worst = min(pnls) if pnls else 0.0
    tops: dict[str, int] = {}
    for r in rows:
        key = r.get("ticker", "?")
        tops[key] = tops.get(key, 0) + 1
    top = ", ".join(f"{k}×{v}" for k, v in sorted(tops.items(), key=lambda x: -x[1])[:5])
    text = NL.join([
        "<b>Статистика журнала</b>",
        f"сделок: {len(rows)} · прибыльных: {wins} ({wins / len(rows) * 100:.0f}%)",
        f"суммарный P&L: {total:+.2f}% · лучшая {best:+.2f}% · худшая {worst:+.2f}%",
        f"чаще всего: {top}",
        "<i>paper-режим: это симуляция, не реальные деньги</i>",
    ])
    return {"text": text, "markup": ui.main_kb()}



def _export(base: Path) -> dict:
    """Журнал в CSV — как /export в боте заявок."""
    import csv
    from datetime import datetime
    state = base / "data" / "state.json"
    rows = []
    if state.exists():
        rows = json.loads(state.read_text(encoding="utf-8")).get("journal") or []
    if not rows:
        return {"text": "Журнал пуст — выгружать нечего.", "markup": ui.main_kb()}
    out_dir = base / "data" / "exports"
    out_dir.mkdir(parents=True, exist_ok=True)
    path = out_dir / f"journal-{datetime.now():%Y%m%d-%H%M}.csv"
    fields = sorted({k for r in rows for k in r})
    with path.open("w", encoding="utf-8-sig", newline="") as fh:
        writer = csv.DictWriter(fh, fieldnames=fields)
        writer.writeheader()
        writer.writerows(rows)
    return {"text": f"Выгружено {len(rows)} записей: <code>{path}</code>", "markup": ui.main_kb()}


def _backup(base: Path) -> dict:
    """Копия данных проекта — как /backup в боте заявок (без облака, только свои файлы)."""
    import shutil
    from datetime import datetime
    src = base / "data"
    dst = base / "backups" / f"data-{datetime.now():%Y%m%d-%H%M}"
    dst.mkdir(parents=True, exist_ok=True)
    files = 0
    total = 0
    for item in src.iterdir():
        if item.is_file() and item.suffix in (".json", ".db", ".csv"):
            shutil.copy2(item, dst / item.name)
            files += 1
            total += item.stat().st_size
    return {"text": f"Копия: {files} файлов, {total / 1024:.0f} КБ → <code>{dst}</code>",
            "markup": ui.main_kb()}


# ------------------------------------------------------------------ вход
def handle(update: dict, root: Path | None = None):
    """str — старый формат ответа; dict {"text", "markup"} — новый интерфейс."""
    base = Path(root or ROOT)
    if update.get("_callback"):                       # нажатие инлайн-кнопки
        update = {"message": {"chat": {"id": update.get("chat") or 0},
                              "text": str(update["_callback"])}}
    msg = update.get("message") or {}
    text = (msg.get("text") or "").strip()
    if not text:
        return None

    if text in BUTTONS:
        return BUTTONS[text](base)

    parts = text.split()
    cmd = parts[0].split("@")[0].lower()
    arg = " ".join(parts[1:]).strip()

    if cmd in ("/start", "/menu"):
        return {"text": ui.WELCOME, "markup": ui.welcome_kb()}
    if cmd == "/help":
        return {"text": HELP, "markup": ui.main_kb()}
    if cmd == "/status":
        return _status(base)
    if cmd == "/quote":
        return _quote_reply(base, arg) if arg else _quotes_reply(base)
    if cmd == "/quotes":
        return _quotes_reply(base)
    if cmd == "/forecast":
        return _forecast_reply(base, arg)
    if cmd == "/alerts":
        return _alerts_reply(base)
    if cmd == "/alert" and arg:
        bits = arg.split()
        try:
            level = float(bits[1].replace(",", "."))
        except (IndexError, ValueError):
            return {"text": "формат: /alert SBER 320 above (или below)", "markup": ui.main_kb()}
        side = bits[2].lower() if len(bits) > 2 else "above"
        row = bot_alerts.add(bits[0], level, side, base / "data" / "bot_alerts.json")
        arrow = "выше" if side == "above" else "ниже"
        return {"text": f"Алерт #{row['id']}: {row['symbol']} {arrow} {level} ₽. "
                        f"Сообщу, когда сработает.", "markup": ui.main_kb()}
    if cmd == "/unalert" and arg.isdigit():
        ok = bot_alerts.remove(int(arg), base / "data" / "bot_alerts.json")
        return {"text": "снял алерт" if ok else "такого алерта нет", "markup": ui.main_kb()}
    if cmd == "/news":
        return _news_reply(base, arg)
    if cmd == "/add" and arg:
        return {"text": f"в списке: {', '.join(watch.add(arg.split()[0], base / 'data' / 'watchlist.json'))}",
                "markup": ui.main_kb()}
    if cmd == "/del" and arg:
        return {"text": f"в списке: {', '.join(watch.remove(arg.split()[0], base / 'data' / 'watchlist.json'))}",
                "markup": ui.main_kb()}
    if cmd in ("/portfolio", "/positions"):
        return _portfolio_reply(base)
    if cmd == "/paper":
        return _paper_reply(base)
    if cmd in ("/settings", "/config"):
        return _settings_reply(base)
    if cmd in ("/watch", "/watchlist"):
        return _quotes_reply(base)
    if cmd == "/real" and arg:
        return _set_real(base, arg)

    legacy = _legacy(update, root)
    if legacy:
        return legacy

    from app.data import moex_catalog
    hits = moex_catalog.search(text, limit=1)
    if hits:
        return _quote_reply(base, hits[0]["symbol"])
    return None
