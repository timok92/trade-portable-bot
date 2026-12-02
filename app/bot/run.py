# -*- coding: utf-8 -*-
"""Long polling: offset, фильтр allowed_ids, регистрация экземпляра при старте."""
from __future__ import annotations
import json
import sys
from pathlib import Path

_ROOT = Path(__file__).resolve().parents[2]
if str(_ROOT) not in sys.path:
    sys.path.insert(0, str(_ROOT))

from app.bot import env as bot_env, registry
from app.bot.handlers import MENU, handle
from app.core.identity import Identity

ROOT = Path(__file__).resolve().parents[2]
OFFSET = ROOT / "data" / "bot_offset.json"


class BotRunner:
    def __init__(self, api, allowed_ids=(), root: Path = ROOT) -> None:
        self.api = api
        self.allowed = set(allowed_ids)
        self.root = Path(root)
        self.offset = self._load_offset()

    def _load_offset(self) -> int | None:
        path = self.root / "data" / "bot_offset.json"
        if path.exists():
            return int(json.loads(path.read_text(encoding="utf-8")).get("offset", 0)) or None
        return None

    def _save_offset(self, offset: int) -> None:
        path = self.root / "data" / "bot_offset.json"
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(json.dumps({"offset": offset}), encoding="utf-8")

    def register_self(self, version: str = "0.0.0", source: str = "local") -> dict:
        ident = Identity(self.root).ensure()
        return registry.register(ident["instance_id"], version, source,
                                 path=self.root / "data" / "instances.json")

    def poll_once(self) -> int:
        updates = self.api.get_updates(self.offset, timeout=0)
        for upd in updates:
            self.offset = upd["update_id"] + 1
            # кнопки меню приходят как callback_query, а не как текст
            call = upd.get("callback_query")
            if call:
                chat_id = (call.get("message") or {}).get("chat", {}).get("id")
                if chat_id is None or (self.allowed and chat_id not in self.allowed):
                    continue
                text = (call.get("data") or "").removeprefix("cmd:")
                reply = handle({"message": {"chat": {"id": chat_id}, "text": text}})
                if reply:
                    body = reply.get("text", "") if isinstance(reply, dict) else str(reply)
                    markup = reply.get("markup") if isinstance(reply, dict) else None
                    if body:
                        self.api.send(chat_id, body, markup)
                try:
                    self.api.answer_callback(call.get("id", ""))
                except Exception:
                    pass
                continue
            chat_id = (upd.get("message") or {}).get("chat", {}).get("id")
            if chat_id is None:
                continue
            if self.allowed and chat_id not in self.allowed:
                continue
            reply = handle(upd)
            if reply:
                markup = reply.get("markup") if isinstance(reply, dict) else None
                text = reply.get("text", "") if isinstance(reply, dict) else str(reply)
                if text:
                    self.api.send(chat_id, text, markup)
        if updates:
            self._save_offset(self.offset)
        return len(updates)


def main(argv=None) -> int:
    import argparse
    import os
    ap = argparse.ArgumentParser(prog="trade_bot")
    ap.add_argument("--send", metavar="TEXT")
    ap.add_argument("--doctor", action="store_true")
    ap.add_argument("--selftest", action="store_true", help="проверка кнопок и маршрутов без сети")
    args = ap.parse_args(argv)
    if args.selftest:
        from tools import bot_selftest
        return bot_selftest.run()
    if args.doctor:
        print("token:", bool(bot_env.token()), "| allowed:", len(bot_env.allowed_ids()))
        return 0
    if args.send:
        from app.bot.client import TelegramAPI
        ids = sorted(bot_env.allowed_ids())
        if not ids or not bot_env.token():
            print("нет получателя или токена")
            return 1
        TelegramAPI(bot_env.token()).send(ids[0], args.send)
        print("отправлено")
        return 0
    cfg_file = ROOT / "config" / "app.json"
    try:
        bot_cfg = json.loads(cfg_file.read_text(encoding="utf-8")).get("bot") or {}
    except Exception:
        bot_cfg = {}
    if str(bot_cfg.get("mode", "local")).lower() == "cloud":
        # long polling и webhook несовместимы: Telegram отдаёт апдейты только одному.
        # В облаке webhook уже стоит, локальный поллер его сносил (проверено 03.12.2026).
        print(f"бот работает в облаке: {bot_cfg.get('url', '')} — локальный поллер не нужен")
        return 0
    pid_file = ROOT / "logs" / "bot.pid"
    pid_file.parent.mkdir(parents=True, exist_ok=True)
    lock_file = ROOT / "logs" / "bot.lock"
    from app.core.process import alive
    # Атомарный захват: проверка «файл есть» + запись НЕ атомарны — два старта проскакивали
    # одновременно и оба падали на 409 (проверено 02.12.2026). O_EXCL закрывает окно гонки.
    for attempt in (1, 2):
        try:
            fd = os.open(lock_file, os.O_CREAT | os.O_EXCL | os.O_WRONLY)
            os.write(fd, str(os.getpid()).encode())
            os.close(fd)
            break
        except FileExistsError:
            try:
                owner = int(lock_file.read_text(encoding="utf-8").strip())
            except (OSError, ValueError):
                owner = 0
            if owner and owner != os.getpid() and alive(owner):
                print(f"бот уже запущен (pid {owner}) — второй экземпляр не нужен")
                return 0
            lock_file.unlink(missing_ok=True)          # замок от мёртвого процесса
            if attempt == 2:
                print("не удалось взять замок бота")
                return 1

    token = bot_env.token()
    if not token:
        print("нет TELEGRAM_BOT_TOKEN (tools/.env Джарвиса) — бот не запущен")
        return 1
    from app.bot.client import TelegramAPI
    api = TelegramAPI(token)
    try:
        api.drop_webhook()
        me = api.get_me()
        print("бот:", me.get("username"), "| id:", me.get("id"))
    except Exception as exc:
        print("telegram недоступен:", exc.__class__.__name__)
        return 2
    runner = BotRunner(api, bot_env.allowed_ids())
    runner.register_self()
    # если между запусками была пауза больше 10 минут — предупреждаем владельца
    stamp = ROOT / "logs" / "bot.last"
    import time as _time
    gap = (_time.time() - stamp.stat().st_mtime) / 60 if stamp.exists() else 0
    stamp.parent.mkdir(parents=True, exist_ok=True)
    stamp.write_text(str(int(_time.time())), encoding="utf-8")
    if 10 < gap < 24 * 60:
        ids = sorted(bot_env.allowed_ids())
        if ids:
            try:
                api.send(ids[0], f"⚠ ПК был выключен {int(gap)} мин. "
                                 "Сейчас разберу накопленные команды и отвечу.")
            except Exception:
                pass
    pid_file.write_text(str(os.getpid()), encoding="utf-8")
    print("бот запущен", flush=True)
    import time
    try:
        while True:
            try:
                runner.poll_once()
            except Exception as exc:                 # сеть/409/таймаут: бот не должен умирать
                print(f"поллинг: ошибка {type(exc).__name__} — пауза 10 с", flush=True)
                time.sleep(10)
    finally:
        lock_file.unlink(missing_ok=True)


if __name__ == "__main__":
    raise SystemExit(main())
