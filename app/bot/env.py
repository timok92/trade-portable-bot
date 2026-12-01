# -*- coding: utf-8 -*-
"""Секреты берём из .env бота Джарвиса, не копируя их в проект."""
from __future__ import annotations
import os
from pathlib import Path

JARVIS_ENV = Path(os.environ.get("JARVIS_ENV", r"C:\Projects\10-jarvis\tools\.env"))


def read_env(path: Path = JARVIS_ENV) -> dict[str, str]:
    values: dict[str, str] = {}
    if not Path(path).is_file():
        return values
    for line in Path(path).read_text(encoding="utf-8", errors="replace").splitlines():
        line = line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, value = line.split("=", 1)
        values[key.strip()] = value.strip().strip('"').strip("'")
    return values


def var(name: str, default: str = "", path: Path = JARVIS_ENV) -> str:
    return read_env(path).get(name) or os.environ.get(name, "").strip() or default


def token(path: Path = JARVIS_ENV) -> str:
    value = var("TELEGRAM_BOT_TOKEN", path=path)
    return value if ":" in value else ""


def allowed_ids(path: Path = JARVIS_ENV) -> set[int]:
    raw = var("TELEGRAM_ALLOWED_IDS", path=path).replace(";", ",").replace(" ", ",")
    return {int(p) for p in raw.split(",") if p.strip().lstrip("-").isdigit()}
