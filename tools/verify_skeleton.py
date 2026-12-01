#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Проверка каркаса: структура, ASCII-имена, кодировки, отсутствие секретов.

Код 0 — всё в порядке, 1 — есть блокеры. Запуск: python tools/verify_skeleton.py
"""
from __future__ import annotations

import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]

REQUIRED_DIRS = [
    "app", "app/data", "app/features", "app/core", "app/validate",
    "app/llm", "app/memory", "app/ui",
    "config", "docs", "docs/skills", "keys", "logs",
    "models", "runtime", "specs", "tests", "tools", "data",
]
REQUIRED_FILES = [
    "README.md", ".gitignore", "START.bat",
    "config/app.json", "config/profiles.json",
    "tools/probe_env.py", "tools/verify_skeleton.py", "tools/registry.py",
    "docs/skills/registry.yaml", "keys/README.md",
]
TEXT_SUFFIX = {".md", ".py", ".yaml", ".yml", ".json", ".txt", ".bat", ".cfg", ".toml"}
SECRET = re.compile(
    r"(?i)(api[_-]?key|secret|token|password)\s*[:=]\s*['\"]?([A-Za-z0-9_\-\.]{20,})")
PRIVATE = re.compile(r"-----BEGIN [A-Z ]*PRIVATE KEY-----")

failures: list[str] = []
notes: list[str] = []


def check_structure() -> None:
    for rel in REQUIRED_DIRS:
        if not (ROOT / rel).is_dir():
            failures.append(f"нет папки: {rel}")
    for rel in REQUIRED_FILES:
        if not (ROOT / rel).is_file():
            failures.append(f"нет файла: {rel}")


def iter_files():
    for path in ROOT.rglob("*"):
        if ".git" in path.parts:
            continue
        if path.is_file():
            yield path


def check_ascii() -> None:
    for path in iter_files():
        rel = path.relative_to(ROOT).as_posix()
        try:
            rel.encode("ascii")
        except UnicodeEncodeError:
            failures.append(f"не ASCII имя: {rel}")


def check_encodings() -> None:
    for path in iter_files():
        if path.suffix.lower() not in TEXT_SUFFIX:
            continue
        raw = path.read_bytes()
        rel = path.relative_to(ROOT).as_posix()
        if path.suffix.lower() == ".bat":
            try:
                raw.decode("ascii")
            except UnicodeDecodeError:
                failures.append(f".bat не ASCII: {rel}")
            continue
        try:
            raw.decode("utf-8-sig")
        except UnicodeDecodeError:
            failures.append(f"не UTF-8: {rel}")


def check_secrets() -> None:
    for path in iter_files():
        if path.suffix.lower() not in TEXT_SUFFIX:
            continue
        rel = path.relative_to(ROOT).as_posix()
        if rel.startswith("keys/"):
            continue
        text = path.read_text(encoding="utf-8", errors="ignore")
        if SECRET.search(text):
            failures.append(f"похоже на секрет: {rel}")
        if PRIVATE.search(text):
            failures.append(f"приватный ключ в репозитории: {rel}")


def check_junk() -> None:
    for path in iter_files():
        if path.suffix == ".pyc" or "__pycache__" in path.parts:
            notes.append(f"мусор: {path.relative_to(ROOT).as_posix()}")


def main() -> int:
    check_structure()
    check_ascii()
    check_encodings()
    check_secrets()
    check_junk()
    for note in notes:
        print(f"[warn] {note}")
    for item in failures:
        print(f"[FAIL] {item}")
    if failures:
        print(f"ИТОГ: {len(failures)} блокер(ов)")
        return 1
    print(f"ИТОГ: ok ({len(REQUIRED_DIRS)} папок, {len(REQUIRED_FILES)} файлов, "
          f"ASCII, UTF-8, секретов нет)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
