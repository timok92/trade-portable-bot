# -*- coding: utf-8 -*-
"""Избранные события: файл в data/, чтобы не терять между запусками."""
from __future__ import annotations
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
PATH = ROOT / "data" / "favorites.json"


def load(path: Path | None = None) -> list[str]:
    try:
        return json.loads(Path(path or PATH).read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return []


def toggle(key: str, path: Path | None = None) -> list[str]:
    path = Path(path or PATH)
    items = load(path)
    items = [i for i in items if i != key] if key in items else items + [key]
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(items, ensure_ascii=False), encoding="utf-8")
    return items
