# -*- coding: utf-8 -*-
"""Два капитала: тестовый (paper) и реальный. Разделены жёстко, один файл.

paper меняется движком (state.json -> equity), real — только вручную владельцем или
брокерским коннектом, которого пока нет. Поэтому real по умолчанию 0 и connected=false:
показывать «0» как факт — честнее, чем подставлять туда тестовые деньги.
"""
from __future__ import annotations
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
PATH = ROOT / "data" / "accounts.json"
DEFAULTS = {"paper": {"balance": None, "note": "ведётся движком в state.json"},
            "real": {"balance": 0.0, "currency": "RUB", "connected": False,
                     "note": "брокерский коннект не подключён; значение правится вручную"}}


def load(path: Path | None = None) -> dict:
    path = Path(path or PATH)
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        data = {}
    out = json.loads(json.dumps(DEFAULTS))
    for key in ("paper", "real"):
        out[key].update(data.get(key) or {})
    return out


def save(data: dict, path: Path | None = None) -> dict:
    path = Path(path or PATH)
    current = load(path)
    for key in ("paper", "real"):
        if key in data:
            current[key].update({k: v for k, v in data[key].items() if k in current[key]})
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(current, ensure_ascii=False, indent=1), encoding="utf-8")
    return current
