# -*- coding: utf-8 -*-
"""Kill switch файлом: есть data/STOP — работа прекращается."""
from __future__ import annotations
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
STOP = ROOT / "data" / "STOP"


def stopped() -> bool:
    return STOP.exists()


def stop() -> Path:
    STOP.parent.mkdir(parents=True, exist_ok=True)
    STOP.write_text("stop\n", encoding="utf-8")
    return STOP


def clear() -> None:
    STOP.unlink(missing_ok=True)
