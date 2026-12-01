# -*- coding: utf-8 -*-
"""Состояние цикла на диске: атомарная запись (tmp + replace), чтение с дефолтом.

Один файл — один источник истины: брокер, защиты, журнал и сводка для панели
живут вместе, иначе панель начнёт показывать одно, а движок считать другое.
"""
from __future__ import annotations
import json
import os
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
STATE = ROOT / "data" / "state.json"


def load(path: Path | None = None) -> dict | None:
    path = Path(path or STATE)
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return None
    return data if isinstance(data, dict) else None


def save(data: dict, path: Path | None = None) -> Path:
    """Пишем во временный файл и подменяем: панель не должна читать половину JSON."""
    path = Path(path or STATE)
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(path.suffix + ".tmp")
    tmp.write_text(json.dumps(data, ensure_ascii=False, indent=1, default=str),
                   encoding="utf-8")
    os.replace(tmp, path)
    return path
