# -*- coding: utf-8 -*-
"""Бот в режиме webhook: живёт на любом бесплатном хостинге, ПК не нужен.

Зачем два режима: long polling работает только пока включён ПК, а бот заявок должен
отвечать всегда. Здесь — обычный HTTP-сервер на stdlib: Telegram сам шлёт сюда апдейты.
Локальный ПК при этом остаётся исполнителем торговых команд: если его данные устарели,
бот честно пишет «сервер офлайн», а не показывает старые цифры.

Запуск локально:   python tools/bot_webhook.py --port 8080 --secret s3cr3t
Поставить webhook: python tools/bot_webhook.py --set-webhook https://host/tg/s3cr3t
"""
from __future__ import annotations
import argparse
import json
import os
import sys
import urllib.request
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from app.bot import env as bot_env            # noqa: E402
from app.bot.handlers import handle           # noqa: E402


def secret() -> str:
    return os.environ.get("BOT_WEBHOOK_SECRET") or "change-me"


def tg_secret() -> str:
    """Секрет заголовка Telegram: производный от токена бота.

    Так секрет не нужно хранить в репозитории и не нужно читать из панели хостинга:
    Telegram присылает его в X-Telegram-Bot-Api-Secret-Token, мы сравниваем.
    """
    import hashlib
    tok = bot_env.token() or ""
    return hashlib.sha256(f"tg-hook:{tok}".encode()).hexdigest()[:32]


def path_ok(path: str, headers) -> bool:
    if path.startswith(f"/tg/{secret()}"):
        return True
    if path.rstrip("/") in ("/tg", "/tg/hook"):
        return (headers.get("X-Telegram-Bot-Api-Secret-Token") or "") == tg_secret()
    return False


def reply(update: dict) -> tuple[int, str]:
    msg = update.get("message") or {}
    chat = (msg.get("chat") or {}).get("id")
    if chat is None:
        call = update.get("callback_query") or {}
        chat = ((call.get("message") or {}).get("chat") or {}).get("id")
        if call:
            text = (call.get("data") or "").removeprefix("cmd:")
            update = {"message": {"chat": {"id": chat}, "text": text}}
    if chat is None:
        return 200, "ignored"
    allowed = bot_env.allowed_ids()
    if allowed and chat not in allowed:
        return 200, "ignored"
    text = handle(update) or "нет ответа"
    token = bot_env.token()
    if token:
        body = json.dumps({"chat_id": chat, "text": text[:4096],
                           "disable_web_page_preview": True}).encode()
        req = urllib.request.Request(f"https://api.telegram.org/bot{token}/sendMessage",
                                     data=body, headers={"Content-Type": "application/json"})
        try:
            urllib.request.urlopen(req, timeout=15).read()
        except Exception:
            return 500, "telegram error"
    return 200, "ok"


class Handler(BaseHTTPRequestHandler):
    def _send(self, code: int, text: str) -> None:
        body = text.encode()
        self.send_response(code)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def do_GET(self):                                   # noqa: N802
        if self.path.startswith("/health"):
            return self._send(200, json.dumps({"ok": True, "mode": "webhook"}))
        self._send(404, "{}")

    def do_POST(self):                                  # noqa: N802
        if not path_ok(self.path, self.headers):
            return self._send(403, "{}")
        length = int(self.headers.get("Content-Length") or 0)
        raw = self.rfile.read(length) if length else b"{}"
        try:
            update = json.loads(raw)
        except json.JSONDecodeError:
            return self._send(200, json.dumps({"ok": False}))
        code, state = reply(update)
        self._send(code, json.dumps({"ok": code == 200, "state": state}))

    def log_message(self, *args):
        pass


def set_webhook(url: str) -> None:
    token = bot_env.token()
    if not token:
        raise SystemExit("нет TELEGRAM_BOT_TOKEN")
    body = json.dumps({"url": url, "allowed_updates": ["message", "callback_query"],
                       "secret_token": tg_secret()}).encode()
    req = urllib.request.Request(f"https://api.telegram.org/bot{token}/setWebhook",
                                 data=body, headers={"Content-Type": "application/json"})
    print(urllib.request.urlopen(req, timeout=20).read().decode())


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--port", type=int, default=int(os.environ.get("PORT", "8080")))
    ap.add_argument("--secret", default=secret())
    ap.add_argument("--set-webhook", metavar="URL")
    args = ap.parse_args()
    os.environ["BOT_WEBHOOK_SECRET"] = args.secret
    if args.set_webhook:
        return set_webhook(args.set_webhook) or 0
    srv = ThreadingHTTPServer(("0.0.0.0", args.port), Handler)
    print(f"webhook: http://0.0.0.0:{args.port}/tg/{args.secret}/  (health: /health)")
    srv.serve_forever()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
