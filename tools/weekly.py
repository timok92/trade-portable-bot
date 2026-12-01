# -*- coding: utf-8 -*-
"""Недельный прогон: paper (защиты) + A/B. Запускается сторожем, не человеком."""
from __future__ import annotations
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def run(script: str, *args: str) -> int:
    cmd = [sys.executable, str(ROOT / "tools" / script), *args]
    res = subprocess.run(cmd, cwd=str(ROOT), capture_output=True, text=True,
                         encoding="utf-8", errors="replace", timeout=900)
    tail = (res.stdout or res.stderr or "").strip().splitlines()[-1:]
    print(f"{script}: код {res.returncode} · {tail[0] if tail else 'без вывода'}")
    return res.returncode


def main() -> int:
    bad = run("paper_run.py", "--store")
    bad += run("duel_run.py", "--store")
    return 0 if bad == 0 else 1


if __name__ == "__main__":
    raise SystemExit(main())
