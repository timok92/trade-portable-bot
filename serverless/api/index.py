# -*- coding: utf-8 -*-
"""Точка входа для Vercel: тот же бот, но как serverless-функция.

Никакой второй копии логики: адаптер вызывает `tools/bot_webhook.py` (reply/path_ok),
поэтому команды, алерты и проверки — те же, что в облачном сервере.

Проверка подлинности: заголовок `X-Telegram-Bot-Api-Secret-Token`
(секрет выводится из токена бота, см. tools/bot_webhook.tg_secret).
"""
from __future__ import annotations

import json
import os
import sys
from http.server import BaseHTTPRequestHandler

import shutil
import tempfile

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
# /var/task только для чтения, а приложение пишет keys/, data/, logs/.
# Поэтому один раз копируем себя в /tmp (там запись разрешена) и работаем оттуда.
RUN = os.path.join(tempfile.gettempdir(), "trade-portable-run")
if not os.path.isdir(RUN):
    try:
        shutil.copytree(ROOT, RUN)
    except Exception:                      # noqa: BLE001 — если копия уже есть
        pass
for path in (RUN, ROOT):
    if os.path.isdir(path) and path not in sys.path:
        sys.path.insert(0, path)


class handler(BaseHTTPRequestHandler):          # noqa: N801 — требует Vercel
    def do_GET(self):                           # noqa: N802
        if "diag" in self.path:
            import glob
            return self._send({"ok": True, "root": ROOT, "cwd": os.getcwd(),
                               "app_dir": os.path.isdir(os.path.join(ROOT, "app")),
                               "tools_dir": os.path.isdir(os.path.join(ROOT, "tools")),
                               "files": len(glob.glob(os.path.join(ROOT, "**"), recursive=True)),
                               "token_env": bool(os.environ.get("TELEGRAM_BOT_TOKEN"))})
        if self.path.startswith("/health") or self.path.startswith("/api/index"):
            return self._send({"ok": True, "mode": "vercel"})
        self._send({"ok": False, "reason": "not found"}, 404)

    def do_POST(self):                          # noqa: N802
        from tools.bot_webhook import reply, tg_secret
        length = int(self.headers.get("Content-Length") or 0)
        raw = self.rfile.read(length) if length else b"{}"
        header_secret = self.headers.get("X-Telegram-Bot-Api-Secret-Token") or ""
        if not header_secret or header_secret != tg_secret():
            return self._send({"ok": False, "reason": "forbidden"}, 403)
        try:
            update = json.loads(raw or b"{}")
        except json.JSONDecodeError:
            update = {}
        try:
            code, state = reply(update)
        except Exception as exc:                 # noqa: BLE001 — показываем причину в ответе
            import traceback
            return self._send({"ok": False, "error": f"{type(exc).__name__}: {exc}",
                               "tb": traceback.format_exc()[-900:]}, 500)
        self._send({"ok": code == 200, "state": state}, code)

    def _send(self, data: dict, code: int = 200) -> None:
        body = json.dumps(data).encode()
        self.send_response(code)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)
