# -*- coding: utf-8 -*-
"""Минимальный клиент Telegram Bot API на stdlib (заменяемо в тестах)."""
from __future__ import annotations
import json
import urllib.parse
import urllib.request


class TelegramAPI:
    def __init__(self, token: str, base: str = "https://api.telegram.org", timeout: float = 30):
        self.token = token
        self.base = base.rstrip("/")
        self.timeout = timeout

    def _call(self, method: str, payload: dict) -> dict:
        url = f"{self.base}/bot{self.token}/{method}"
        data = json.dumps(payload).encode()
        req = urllib.request.Request(url, data=data, headers={"Content-Type": "application/json"})
        with urllib.request.urlopen(req, timeout=self.timeout) as resp:
            return json.loads(resp.read().decode())

    def get_updates(self, offset: int | None = None, timeout: int = 25) -> list[dict]:
        payload = {"timeout": timeout}
        if offset is not None:
            payload["offset"] = offset
        return self._call("getUpdates", payload).get("result", [])

    def get_me(self) -> dict:
        return self._call("getMe", {}).get("result", {})

    def drop_webhook(self) -> dict:
        return self._call("deleteWebhook", {"drop_pending_updates": False})

    def send(self, chat_id: int, text: str, reply_markup: dict | None = None) -> dict:
        payload = {"chat_id": chat_id, "text": text[:4096], "parse_mode": "HTML",
                   "disable_web_page_preview": True}
        if reply_markup:
            payload["reply_markup"] = reply_markup
        return self._call("sendMessage", payload)

    def answer_callback(self, callback_id: str, text: str = "") -> dict:
        return self._call("answerCallbackQuery", {"callback_query_id": callback_id,
                                                  "text": text[:200]})
