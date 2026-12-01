# -*- coding: utf-8 -*-
"""Команды бота: статус, экземпляры, журнал, управление с кодом."""
from __future__ import annotations
import json
from pathlib import Path

from app.bot import actions, registry

ROOT = Path(__file__).resolve().parents[2]
NL = chr(10)


def _status_text() -> str:
    cfg = json.loads((ROOT / "config" / "app.json").read_text(encoding="utf-8"))
    return f"trade-portable v{cfg['version']} · режим paper · порт UI {cfg['ports']['ui']}"


HELP = NL.join(["Команды:", "/status — версия и режим", "/instances — экземпляры",
                "/journal — журнал решений", "/delete, /wipe, /update, /patch — управление",
                "/help — справка"])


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
    if cmd == "/status":
        return _status_text()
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
    if cmd == "/journal":
        state = base / "data" / "state.json"
        if not state.exists():
            return "Журнал пуст."
        rows = json.loads(state.read_text(encoding="utf-8")).get("journal", [])
        return f"Записей в журнале: {len(rows)}" if rows else "Журнал пуст."
    return None
