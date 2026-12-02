# -*- coding: utf-8 -*-
"""Cron-режим бота: забирает накопленные апдейты и отвечает, без сервера."""
from __future__ import annotations
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from tools import bot_cron


def test_cron_processes_updates(monkeypatch, tmp_path):
    sent = []

    class Fake:
        @staticmethod
        def call(token, method, payload=None):
            if method == "getUpdates":
                return {"result": [{"update_id": 5, "message": {
                    "chat": {"id": 1}, "text": "/status"}}]}
            sent.append((method, payload))
            return {"ok": True}

    monkeypatch.setattr(bot_cron, "call", Fake.call)
    monkeypatch.setattr(bot_cron, "OFFSET", tmp_path / "offset.json")
    monkeypatch.setattr(bot_cron.bot_env, "token", lambda *a, **k: "1:2")
    monkeypatch.setattr(bot_cron.bot_env, "allowed_ids", lambda *a, **k: {1})
    monkeypatch.setattr(bot_cron, "handle", lambda upd: "ответ")
    assert bot_cron.main() == 0
    assert sent and sent[0][0] == "sendMessage"
    assert json.loads((tmp_path / "offset.json").read_text())["offset"] == 6
