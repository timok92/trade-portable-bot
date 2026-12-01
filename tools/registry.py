#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Проверка реестра правил: у каждого дублированного скилла есть источник,
лицензия, само правило и тест. Код 0/1. Запуск: python tools/registry.py --check
"""
from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
REGISTRY = ROOT / "docs" / "skills" / "registry.yaml"
REQUIRED = ("id", "module", "source", "license", "rule", "test", "synced")


def parse(path: Path) -> list[dict]:
    items: list[dict] = []
    cur: dict | None = None
    for raw in path.read_text(encoding="utf-8").splitlines():
        line = raw.strip()
        if not line or line.startswith("#"):
            continue
        if line.startswith("- "):
            if cur:
                items.append(cur)
            cur = {}
            line = line[2:]
        if cur is None:
            continue
        if ":" in line:
            key, value = line.split(":", 1)
            cur[key.strip()] = value.strip()
    if cur:
        items.append(cur)
    return items


def main() -> int:
    if not REGISTRY.exists():
        print(f"[FAIL] нет реестра: {REGISTRY}")
        return 1
    items = parse(REGISTRY)
    if not items:
        print("[FAIL] реестр пуст")
        return 1
    bad = 0
    for item in items:
        missing = [k for k in REQUIRED if not item.get(k)]
        label = item.get("id", "?")
        if missing:
            print(f"[FAIL] {label}: нет полей {', '.join(missing)}")
            bad += 1
        else:
            print(f"[ok]   {label}: {item['module']} <- {item['source']} ({item['license']})")
        if not item.get("commit"):
            print(f"[warn] {label}: commit не зафиксирован (заполнить при переносе правила)")
    print(f"ИТОГ: {len(items) - bad}/{len(items)} правил с полными данными")
    return 1 if bad else 0


if __name__ == "__main__":
    raise SystemExit(main())
