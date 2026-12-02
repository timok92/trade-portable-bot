# -*- coding: utf-8 -*-
"""Самопроверка бота без сети — как `bot.py --selftest` у бота заявок.

Проверяем то, что видит владелец: меню, карточки, алерты, список наблюдения,
формат разметки. Ничего не отправляем в Telegram и не трогаем данные проекта:
всё в временном каталоге.
"""
from __future__ import annotations

import json
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from app.bot import alerts, handlers, ui, watch   # noqa: E402


def _upd(text: str) -> dict:
    return {"update_id": 1, "message": {"chat": {"id": 1}, "text": text}}


def run() -> int:
    checks: list[tuple[str, bool, str]] = []

    def check(name: str, ok: bool, detail: str = "") -> None:
        checks.append((name, bool(ok), detail))

    menu = ui.main_kb()
    labels = [b["text"] for row in menu["keyboard"] for b in row]
    check("меню: 8 кнопок", len(labels) == 8, ", ".join(labels))
    check("меню: клавиатура снизу (resize+persistent)",
          bool(menu.get("resize_keyboard")) and bool(menu.get("is_persistent")))
    check("0 мёртвых кнопок", all(lbl in handlers.BUTTONS for lbl in labels),
          ", ".join(lbl for lbl in labels if lbl not in handlers.BUTTONS) or "все привязаны")

    with tempfile.TemporaryDirectory() as tmp:
        base = Path(tmp)
        (base / "config").mkdir()
        (base / "config" / "app.json").write_text(
            json.dumps({"version": "test", "ports": {"ui": 8791}, "tickers": ["SBER"]}),
            encoding="utf-8")

        start = handlers.handle(_upd("/start"), root=base)
        check("/start: текст", isinstance(start, dict) and "Trade Portable" in start["text"])
        check("/start: инлайн-кнопки", isinstance(start, dict) and
              len(start["markup"]["inline_keyboard"]) >= 2)

        for label in labels:
            reply = handlers.handle(_upd(label), root=base)
            ok = isinstance(reply, dict) and bool(reply.get("text")) and bool(reply.get("markup"))
            check(f"кнопка «{label}» отвечает", ok)

        help_reply = handlers.handle(_upd("/help"), root=base)
        check("/help: команды перечислены",
              isinstance(help_reply, dict) and all(c in help_reply["text"]
                                                   for c in ("/quote", "/alert", "/paper")))

        card = handlers.handle(_upd("/quote SBER"), root=base)
        check("карточка: цена за 1 шт видна",
              isinstance(card, dict) and ("1 шт" in card["text"] or "цены нет" in card["text"]))

        watch.add("GAZP", base / "data" / "watchlist.json")
        check("watchlist: добавление", "GAZP" in watch.load(base / "data" / "watchlist.json"))
        watch.remove("GAZP", base / "data" / "watchlist.json")
        check("watchlist: удаление", "GAZP" not in watch.load(base / "data" / "watchlist.json"))

        row = alerts.add("SBER", 100.0, "above", base / "data" / "bot_alerts.json")
        check("алерт: создан с id", row["id"] == 1)
        fired = alerts.check({"SBER": {"price": 150.0}}, base / "data" / "bot_alerts.json")
        check("алерт: сработал и снят",
              len(fired) == 1 and not alerts.rows(base / "data" / "bot_alerts.json"))
        check("алерт: текст уведомления", "SBER" in alerts.text_for(fired[0]))

        # команды-маршруты: текст команды должен отвечать, а не теряться (был мёртвый /settings)
        for cmd in ("/status", "/settings", "/quotes", "/alerts", "/news", "/portfolio", "/paper",
                    "/stats", "/export", "/id", "/backup", "/events", "/moves"):
            reply = handlers.handle(_upd(cmd), root=base)
            text = reply.get("text") if isinstance(reply, dict) else (reply or "")
            check(f"команда {cmd} отвечает", len((text or "").strip()) > 10)

        unknown = handlers.handle(_upd("ыыыыы"), root=base)
        check("неизвестный текст: нет падения", unknown is None or isinstance(unknown, (str, dict)))

    from app.core import accounts
    acc = accounts.load()
    check("капиталы: тестовый и реальный разделены",
          any(k in acc for k in ("test", "paper")), f"ключи: {sorted(acc)}")

    failed = [c for c in checks if not c[1]]
    for name, ok, detail in checks:
        print(("OK   " if ok else "FAIL ") + name + (f" — {detail}" if detail and not ok else ""))
    print(f"\nитог: {len(checks) - len(failed)}/{len(checks)} проверок пройдено")
    return 0 if not failed else 1


if __name__ == "__main__":
    raise SystemExit(run())
