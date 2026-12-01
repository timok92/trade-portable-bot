# -*- coding: utf-8 -*-
"""Снятие блокировки/счётчика. Только на оригинальном экземпляре."""
from __future__ import annotations
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from app.core.identity import Identity  # noqa: E402


def main() -> int:
    ident = Identity()
    lic = ident.ensure()
    if lic.get("kind") != "original":
        print("отказ: это не оригинал — сброс доступен только на оригинальном устройстве")
        return 1
    state = ROOT / "data" / "security.json"
    if state.exists():
        data = json.loads(state.read_text(encoding="utf-8"))
        data.update({"attempts": 0, "locked": False})
        state.write_text(json.dumps(data, ensure_ascii=False), encoding="utf-8")
    print("сброшено")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
