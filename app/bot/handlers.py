# -*- coding: utf-8 -*-
"""Команды бота: статус, экземпляры, журнал, управление с кодом."""
from __future__ import annotations
import json
from pathlib import Path

from app.bot import actions, registry
from app.learn import session as learn
from app.bet import journal as bets, odds as betmath

ROOT = Path(__file__).resolve().parents[2]
NL = chr(10)


def _status_text() -> str:
    cfg = json.loads((ROOT / "config" / "app.json").read_text(encoding="utf-8"))
    return f"trade-portable v{cfg['version']} · режим paper · порт UI {cfg['ports']['ui']}"


MENU = {
    "inline_keyboard": [
        [{"text": "Дашборд", "callback_data": "cmd:/status"},
         {"text": "Цикл", "callback_data": "cmd:/cycle"}],
        [{"text": "Обучение", "callback_data": "cmd:/learn"},
         {"text": "Ставки", "callback_data": "cmd:/lines"}],
        [{"text": "Защиты", "callback_data": "cmd:/protections"},
         {"text": "Дрейф", "callback_data": "cmd:/drift"}],
        [{"text": "Новости", "callback_data": "cmd:/news рынок"},
         {"text": "Помощь", "callback_data": "cmd:/help"}],
    ]
}

HELP = NL.join(["Команды:", "/status — версия и режим", "/cycle — прогнать paper-цикл",
                "/learn — режим обучения", "/calib — калибровка", "/bet — журнал ставок",
                "/news <запрос> — поиск по базе новостей (RAG)",
                "/ai <вопрос> — спросить локальный мозг (с цитатами из базы)",
                "/protections — срабатывания защит + A/B",
                "/drift — детекторы дрейфа (PH/ADWIN/EDDM)",
                "/why — объяснить последнюю сделку",
                "/lines — линия букмекеров (бесплатный архив)",
                "/instances — экземпляры", "/journal — журнал решений",
                "/delete, /wipe, /update, /patch — управление", "/help — справка"])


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


def _items(base: Path):
    return learn.load_items(base / "content" / "items.json")


def _current_path(base: Path) -> Path:
    return base / "data" / "learn_current.json"


def _learn_start(base: Path, user: int) -> str:
    items = _items(base)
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
    item = next((i for i in _items(base) if i["id"] == cur["item"]), None)
    if not item:
        return "Вопрос не найден."
    ok = (choice - 1) == item["correct"]
    learn.answer(str(user), item["id"], 3 if ok else 1, path=base / "data" / "learn.db")
    path.unlink()
    return ("Верно. " if ok else "Неверно. ") + item["why"]


def handle(update: dict, root: Path | None = None) -> str | None:
    base = Path(root or ROOT)
    msg = update.get("message") or {}
    text = (msg.get("text") or "").strip()
    if not text:
        return None
    parts = text.split()
    cmd = parts[0].split("@")[0].lower()
    if cmd in ("/start", "/help"):
        return HELP
    if cmd == "/menu":
        return "Меню ниже"
    if cmd == "/calib":
        path = base / "data" / "calibration.json"
        if not path.exists():
            return "Калибровки нет: откройте /calib в панели и нажмите «Пересчитать»."
        data = json.loads(path.read_text(encoding="utf-8"))
        runs = data.get("runs") or {}
        return NL.join([f"калибровка {data.get('ts', '')[:16]}"] +
                       [f"{k}: ECE {v.get('ece')} · Brier {v.get('brier')}" for k, v in runs.items()])
    if cmd == "/status":
        return _status_text()
    if cmd == "/cycle":
        return _run_cycle(base)
    if cmd == "/news":
        query = " ".join(parts[1:]).strip()
        if not query:
            return "формат: /news дивиденды лукойл"
        from app.data import news as news_db
        from app.llm.rag import search as rag_search
        hits = rag_search(query, k=3)
        if not hits:
            return f"По запросу ничего не нашлось (в базе {news_db.count()} новостей)."
        return NL.join(f"{h['ts'][:16]} · {h['source']} · {h['title']}" for h in hits)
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
        parts = [f"отчёт {data.get('ts', '')[:16]}"]
        for setup, run in (data.get("runs") or {}).items():
            hits = (run.get("protections") or {}).get("hits") or {}
            parts.append(f"{setup}: стоп-серия {hits.get('StoplossGuard', 0)}, "
                         f"кулдаун {hits.get('CooldownPeriod', 0)}, "
                         f"убыт. пара {hits.get('LowProfitPairs', 0)} · "
                         f"ожидание {run.get('expectancy_R')}R")
        state = base / "data" / "state.json"
        if state.exists():
            duel = json.loads(state.read_text(encoding="utf-8")).get("duel_verdict") or {}
            if duel:
                parts.append(f"A/B в цикле: n={duel.get('n')} · {duel.get('verdict')}")
        return NL.join(parts)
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
        return f"Ответов всего: {store.count_reviews(str(msg.get('chat', {}).get('id', 0)), path=base / 'data' / 'learn.db')}"
    if cmd == "/journal":
        state = base / "data" / "state.json"
        if not state.exists():
            return "Журнал пуст."
        rows = json.loads(state.read_text(encoding="utf-8")).get("journal", [])
        return f"Записей в журнале: {len(rows)}" if rows else "Журнал пуст."
    return None
