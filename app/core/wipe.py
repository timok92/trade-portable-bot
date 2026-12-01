# -*- coding: utf-8 -*-
"""Удаление программы: whitelist путей, dry-run, маркер wiping, helper из %TEMP%."""
from __future__ import annotations
import os
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

PROGRAM = ["app", "config", "docs", "keys", "models", "runtime", "specs", "tests",
           "tools", "README.md", "START.bat"]
KEEP_ON_DELETE = {"data", "logs"}
NOTE = "ЕСЛИ-НАШЛИ.txt"


def plan(root: Path, mode: str = "program", extra: str | None = None) -> list[Path]:
    root = Path(root).resolve()
    if mode == "path":
        target = (root / (extra or "")).resolve()
        if root not in target.parents and target != root:
            raise ValueError("путь вне папки установки — отказ")
        return [target]
    items = [root / name for name in PROGRAM]
    if mode == "all":
        items += [root / "data", root / "logs"]
    return [p for p in items if p.exists()]


def execute(root: Path, mode: str = "program", extra: str | None = None,
            dry_run: bool = False) -> dict:
    root = Path(root)
    targets = plan(root, mode, extra)
    if dry_run:
        return {"dry_run": True, "targets": [str(p) for p in targets]}
    marker = root / "data" / ".wiping"
    marker.parent.mkdir(parents=True, exist_ok=True)
    marker.write_text(mode, encoding="utf-8")
    removed = 0
    for path in targets:
        if path.is_dir():
            shutil.rmtree(path, ignore_errors=True)
        else:
            path.unlink(missing_ok=True)
        removed += 1
    (root / NOTE).write_text("Программа удалена. Контакт владельца: см. бот.\n", encoding="utf-8")
    marker.unlink(missing_ok=True)
    return {"dry_run": False, "removed": removed}


def spawn_helper(root: Path, mode: str = "program") -> str:
    """Копия helper в %TEMP%: удалить работающую папку изнутри нельзя."""
    root = Path(root).resolve()
    helper = Path(tempfile.gettempdir()) / "trade_wipe.py"
    helper.write_text(
        "import sys, time\n"
        "sys.path.insert(0, r'%s')\n"
        "from app.core.wipe import execute\n"
        "time.sleep(2)\n"
        "print(execute(r'%s', mode='%s'))\n" % (root, root, mode),
        encoding="utf-8")
    flags = 0x00000008 | 0x00000200 if os.name == "nt" else 0
    subprocess.Popen([sys.executable, str(helper)], creationflags=flags,
                     stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    return str(helper)
