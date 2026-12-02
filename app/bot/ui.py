# -*- coding: utf-8 -*-
"""Интерфейс бота — по образцу бота заявок: Reply-меню, цветные инлайн-кнопки, карточки.

Правила, взятые из бота заявок (projects/orders-bot):
* главное меню — постоянная клавиатура снизу, кнопки с эмодзи и стилями Bot API 9.4;
* на /start — приветствие «кто я / что умею / что нажать» + инлайн-кнопки;
* каждая сущность — карточка с фиксированными полями (не «просто текст»);
* у каждой кнопки есть наблюдаемый эффект (0 мёртвых кнопок);
* суммы и цены — только из данных, без выдуманных балансов.
"""
from __future__ import annotations

from html import escape as _esc

NL = "\n"
TERMINAL_URL = "https://127.0.0.1:8791/chart"

WELCOME = (
    "<b>Trade Portable</b> — торговый терминал и бот.\n"
    "Котировки MOEX и крипта, прогноз по свечам, алерты, журнал и два капитала.\n\n"
    "Кнопки ниже — рабочие. Терминал с графиком и стаканом открывается на ПК: "
    f"{TERMINAL_URL}"
)


def _btn(text: str, style: str | None = None) -> dict:
    data = {"text": text}
    if style:
        data["style"] = style
    return data


def main_kb() -> dict:
    """Постоянное меню снизу — как «Новая заявка / Мои заявки» в боте заявок."""
    rows = [
        [_btn("📊 Котировки", "primary"), _btn("📈 Прогноз", "primary")],
        [_btn("🔔 Алерты"), _btn("📰 Новости")],
        [_btn("💼 Портфель"), _btn("🧪 Тест-капитал")],
        [_btn("⚙️ Настройки"), _btn("❓ Помощь")],
    ]
    return {"keyboard": rows, "resize_keyboard": True, "is_persistent": True}


def welcome_kb() -> dict:
    return {"inline_keyboard": [
        [_btn("📊 Котировки", "primary") | {"callback_data": "cmd:/quotes"},
         _btn("📈 Прогноз", "primary") | {"callback_data": "cmd:/forecast"}],
        [_btn("🔔 Мои алерты") | {"callback_data": "cmd:/alerts"},
         _btn("❓ Помощь") | {"callback_data": "cmd:/help"}],
    ]}


def tickers_kb(symbols: list[str], prefix: str = "/quote ") -> dict:
    rows, row = [], []
    for sym in symbols[:12]:
        row.append({"text": sym, "callback_data": f"cmd:{prefix}{sym}"})
        if len(row) == 3:
            rows.append(row)
            row = []
    if row:
        rows.append(row)
    return {"inline_keyboard": rows} if rows else {}


def _num(value: float | None, digits: int = 2) -> str:
    if value is None:
        return "—"
    text = f"{value:,.{digits}f}".replace(",", " ")
    return text


def _pct(value: float | None) -> str:
    if value is None:
        return "—"
    sign = "+" if value >= 0 else ""
    return f"{sign}{value:.2f}%"


def quote_card(item: dict, quote: dict | None) -> str:
    """Карточка инструмента: сразу видно, сколько стоит ОДНА штука."""
    sym = _esc(str(item.get("symbol", "")))
    name = _esc(str(item.get("name", "")))
    kinds = {"stock": "акция", "currency": "валюта", "futures": "фьючерс",
             "index": "индекс", "crypto": "крипта"}
    kind = kinds.get(item.get("market", ""), item.get("market", "—"))
    lot = item.get("lot") or 1
    price = (quote or {}).get("price")
    change = (quote or {}).get("change")
    lines = [f"<b>{sym}</b> · {name}", f"тип: {kind} · лот {lot} шт"]
    if price is None:
        lines += ["", "<i>цены нет: инструмент не отдаёт котировку прямо сейчас</i>"]
    else:
        lines += ["", f"1 шт = <b>{_num(price)} ₽</b>  ({_pct(change)} за день)"]
        if lot > 1:
            lines.append(f"лот {lot} шт = {_num(price * lot)} ₽")
        lines.append(_freshness(quote))
    lines += ["", "Ещё: /forecast " + str(item.get("symbol", "")),
              "Алерт: /alert " + str(item.get("symbol", "")) + " " + _num(price) + " above"]
    return NL.join(lines)


def _freshness(quote: dict | None) -> str:
    ts = (quote or {}).get("ts") or (quote or {}).get("_ts")
    if not ts:
        return "<i>данные ISS, время не передано</i>"
    import datetime as _dt
    try:
        stamp = _dt.datetime.fromtimestamp(float(ts)).strftime("%H:%M:%S")
    except (TypeError, ValueError, OSError):
        return "<i>данные ISS</i>"
    return f"<i>данные на {stamp}</i>"


def quotes_card(symbols: list[str], items: dict[str, dict], quotes: dict[str, dict]) -> str:
    lines = ["<b>Котировки</b> — цена за 1 шт и изменение за день:"]
    for sym in symbols:
        item = items.get(sym) or {"symbol": sym, "name": sym}
        q = quotes.get(sym) or {}
        price, change = q.get("price"), q.get("change")
        if price is None:
            lines.append(f"• <b>{_esc(sym)}</b> — нет котировки")
            continue
        arrow = "🟢" if (change or 0) >= 0 else "🔴"
        lines.append(f"{arrow} <b>{_esc(sym)}</b> · {_num(price)} ₽ · {_pct(change)}")
    lines += ["", "Открыть карточку: /quote SBER · добавить: /add SYMBOL"]
    return NL.join(lines)


def forecast_card(sym: str, res: dict) -> str:
    if not res.get("ok"):
        return (f"<b>{_esc(sym)}</b>\nПрогноз не посчитан: {_esc(str(res.get('reason', 'нет данных')))}.\n"
                "Нужна история свечей — проверьте связь с ISS.")
    p = res.get("p_up") or 0
    side = "рост" if p >= 0.5 else "падение"
    confidence = abs(p - 0.5) * 2
    parts = res.get("parts") or {}
    lines = [f"<b>{_esc(sym)}</b> · прогноз по свечам",
             f"вероятность роста: <b>{p:.0%}</b> → ожидание: <b>{side}</b>",
             f"уверенность: {confidence:.0%} (это не гарантия)"]
    if parts:
        lines.append("")
        lines += [f"• {_esc(str(k))}: {v}" for k, v in list(parts.items())[:5]]
    lines += ["", "<i>модель: тренд MA20/MA50 + импульс + RSI + объём</i>"]
    return NL.join(lines)


def portfolio_card(state: dict, accounts: dict) -> str:
    equity = state.get("equity")
    positions = state.get("positions") or []
    journal = state.get("journal") or []
    paper = (accounts.get("paper") or {})
    real = (accounts.get("real") or {})
    lines = ["<b>Портфель</b>", f"тестовый капитал: <b>{_num(equity)} ₽</b>"]
    if real.get("connected"):
        lines.append(f"реальный капитал: <b>{_num(real.get('balance'))} ₽</b> (подключён)")
    else:
        lines.append("реальный капитал: <i>не подключён</i> — цифры не подставляются")
    lines += ["", f"открытых позиций: {len(positions)} · сделок в журнале: {len(journal)}"]
    for pos in positions[:5]:
        lines.append(f"• {_esc(str(pos.get('ticker', '')))}: вход {_num(pos.get('entry'))}, "
                     f"стоп {_num(pos.get('stop'))}, цель {_num(pos.get('target'))}")
    if not positions:
        lines.append("<i>позиций нет — это факт, а не ошибка</i>")
    lines.append("")
    lines.append(f"день {_esc(str(state.get('day', '—')))} · состояние: {_esc(str(state.get('trading_state', '—')))}")
    return NL.join(lines)


def paper_card(state: dict) -> str:
    curve = state.get("equity_curve") or []
    last = curve[-1].get("equity") if curve and isinstance(curve[-1], dict) else state.get("equity")
    start = curve[0].get("equity") if curve and isinstance(curve[0], dict) else None
    delta = (last - start) if (last and start) else None
    lines = ["<b>Тестовый капитал</b> (paper)",
             f"сейчас: <b>{_num(last)} ₽</b>"]
    if delta is not None:
        lines.append(f"с начала кривой: {_pct(delta / start * 100 if start else None)}")
    lines += [f"сделок сегодня: {state.get('trades_today', 0)}",
              f"просадка: {_num(state.get('drawdown_pct'))}%"]
    lines += ["", "<i>реальные деньги не затрагиваются: ордера в боте не отправляются на биржу</i>"]
    return NL.join(lines)


def alerts_card(rows: list[dict], quotes: dict[str, dict]) -> str:
    if not rows:
        return ("<b>Алерты</b>\nПока пусто.\n\n"
                "Поставить: <code>/alert SBER 320 above</code> — сообщу, когда цена "
                "поднимется выше 320 ₽.\nПроверка идёт при каждом обращении к боту "
                "и раз в ~10 минут по пингу.")
    lines = ["<b>Алерты</b> — сработавшие снимаются автоматически:"]
    for row in rows[:12]:
        sym, level, side = row["symbol"], row["level"], row["side"]
        price = (quotes.get(sym) or {}).get("price")
        arrow = "↑" if side == "above" else "↓"
        now = f"сейчас {_num(price)} ₽" if price is not None else "цены нет"
        lines.append(f"#{row['id']} <b>{_esc(sym)}</b> {arrow} {_num(level)} ₽ · {now}")
    lines += ["", "Снять: /unalert ID"]
    return NL.join(lines)


def news_card(rows: list[dict], topic: str = "") -> str:
    head = f"<b>Новости</b>{(' по запросу «' + _esc(topic) + '»') if topic else ' — последние'}"
    if not rows:
        return head + "\nпусто: база новостей ещё не наполнена"
    lines = [head]
    for row in rows[:6]:
        ts = str(row.get("ts", ""))[:16].replace("T", " ")
        lines.append(f"• {ts} · {_esc(str(row.get('source', '')))}\n  {_esc(str(row.get('title', '')))}")
    lines += ["", "Разбор по активу: /news SBER · вопрос ИИ: /ai что с рынком"]
    return NL.join(lines)


def settings_card(watch: list[str], accounts: dict) -> str:
    real = accounts.get("real") or {}
    lines = ["<b>Настройки</b>",
             "список наблюдения: " + (", ".join(watch) if watch else "пуст"),
             "добавить / убрать: /add SBER, /del SBER",
             "",
             f"реальный капитал: {'подключён' if real.get('connected') else 'не подключён'} — "
             "задаётся вручную: /real 100000",
             "тестовый капитал ведёт движок: /paper"]
    return NL.join(lines)


HELP = NL.join([
    "<b>Что я умею</b>",
    "📊 Котировки — цена за 1 шт и % за день по списку наблюдения",
    "📈 Прогноз — вероятность движения по свечам (MA/RSI/объём)",
    "🔔 Алерты — уведомление при пересечении уровня",
    "📰 Новости — свежие записи базы + поиск по активу",
    "💼 Портфель — тестовый и реальный капитал раздельно",
    "🧪 Тест-капитал — кривая paper-счёта",
    "⚙️ Настройки — список наблюдения и реальный капитал",
    "",
    "<b>Команды</b>",
    "/quote SBER — карточка инструмента",
    "/quotes — список наблюдения",
    "/forecast SBER — прогноз",
    "/alert SBER 320 above | below — поставить алерт",
    "/alerts, /unalert 3 — список и снятие",
    "/news [запрос] — новости",
    "/ai вопрос — разбор по базе новостей (локальный мозг на ПК)",
    "/add SBER, /del SBER — список наблюдения",
    "/paper, /portfolio — капиталы",
    "/real 100000 — задать реальный капитал вручную",
    "/status — версия, режим, свежесть данных",
    "/help — эта справка",
])
