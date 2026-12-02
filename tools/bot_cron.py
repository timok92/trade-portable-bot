# -*- coding: utf-8 -*-
"""Один проход бота: забрать накопленные апдейты, ответить, выйти (для cron/Actions).

Так бот работает без постоянно включённого сервера: Telegram хранит апдейты 24 часа,
а планировщик раз в 5 минут их разбирает. Для мгновенных ответов нужен вебхук-хостинг.
"""
from __future__ import annotations
import json
import sys
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from app.bot import env as bot_env            # noqa: E402
from app.bot.handlers import handle           # noqa: E402

OFFSET = ROOT / "data" / "bot_offset.json"


def call(token: str, method: str, payload: dict | None = None):
    body = json.dumps(payload or {}).encode()
    req = urllib.request.Request(f"https://api.telegram.org/bot{token}/{method}",
                                 data=body, headers={"Content-Type": "application/json"})
    with urllib.request.urlopen(req, timeout=30) as resp:
        return json.loads(resp.read())


def main() -> int:
    token = bot_env.token()
    if not token:
        print("нет TELEGRAM_BOT_TOKEN")
        return 1
    try:
        offset = json.loads(OFFSET.read_text(encoding="utf-8")).get("offset")
    except (OSError, json.JSONDecodeError):
        offset = None
    updates = call(token, "getUpdates", {"offset": offset, "timeout": 0}).get("result") or []
    allowed = bot_env.allowed_ids()
    answered = 0
    for upd in updates:
        offset = upd["update_id"] + 1
        msg = upd.get("message") or {}
        chat = (msg.get("chat") or {}).get("id")
        text = (msg.get("text") or "")
        if chat is None or (allowed and chat not in allowed):
            continue
        reply = handle(upd) or "нет ответа"
        if text.startswith("/"):
            call(token, "sendMessage", {"chat_id": chat, "text": reply[:4096]})
            answered += 1
    if updates:
        OFFSET.parent.mkdir(parents=True, exist_ok=True)
        OFFSET.write_text(json.dumps({"offset": offset}), encoding="utf-8")
    print(f"апдейтов: {len(updates)}, ответов: {answered}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
