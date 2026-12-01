# -*- coding: utf-8 -*-
"""Реестр экземпляров: регистрация, heartbeat, список. Хранится локально."""
from __future__ import annotations
import json
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
REG = ROOT / "data" / "instances.json"


def _now() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def load(path: Path = REG) -> list[dict]:
    if Path(path).exists():
        return json.loads(Path(path).read_text(encoding="utf-8"))
    return []


def register(instance_id: str, version: str, source: str = "unknown",
             path: Path = REG) -> dict:
    items = load(path)
    for item in items:
        if item["instance_id"] == instance_id:
            item.update({"version": version, "last_seen": _now()})
            Path(path).write_text(json.dumps(items, ensure_ascii=False, indent=1), encoding="utf-8")
            return item
    item = {"instance_id": instance_id, "version": version, "source": source,
            "first_seen": _now(), "last_seen": _now()}
    items.append(item)
    Path(path).write_text(json.dumps(items, ensure_ascii=False, indent=1), encoding="utf-8")
    return item


def list_text(path: Path = REG) -> str:
    items = load(path)
    if not items:
        return "Экземпляров пока нет."
    lines = ["Экземпляры:"]
    for i, item in enumerate(items, 1):
        lines.append(f"{i}. {item['instance_id']} · v{item['version']} · {item['source']} · {item['last_seen']}")
    return "\n".join(lines)
