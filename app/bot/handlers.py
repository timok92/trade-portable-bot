# -*- coding: utf-8 -*-
"""Команды бота: только чтение и статус. Ключей брокера здесь нет."""
from __future__ import annotations
import json
from pathlib import Path

from app.bot import registry

ROOT = Path(__file__).resolve().parents[2]


def _status_text() -> str:
    cfg = json.loads((ROOT / "config" / "app.json").read_text(encoding="utf-8"))
    return (f"trade-portable v{cfg['version']} · режим paper · "
            f"порт UI {cfg['ports']['ui']}")


HELP = ("Команды:\n/status — версия и режим\n/instances — экземпляры\n"
        "/journal — журнал решений\n/help — справка")


def handle(update: dict) -> str | None:
    msg = update.get("message") or {}
    text = (msg.get("text") or "").strip()
    if not text:
        return None
    cmd = text.split()[0].split("@")[0].lower()
    if cmd in ("/start", "/help"):
        return HELP
    if cmd == "/status":
        return _status_text()
    if cmd == "/instances":
        return registry.list_text()
    if cmd == "/journal":
        state = ROOT / "data" / "state.json"
        if not state.exists():
            return "Журнал пуст."
        data = json.loads(state.read_text(encoding="utf-8"))
        rows = data.get("journal", [])
        return f"Записей в журнале: {len(rows)}" if rows else "Журнал пуст."
    return None
