# -*- coding: utf-8 -*-
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def run(*args):
    return subprocess.run([sys.executable, str(ROOT / "app" / "main.py"), *args],
                          capture_output=True, text=True, encoding="utf-8")


def test_selftest():
    r = run("selftest")
    assert r.returncode == 0, r.stdout + r.stderr


def test_stop_flag():
    r = run("stop")
    assert r.returncode == 0
    stop = ROOT / "data" / "STOP"
    assert stop.exists()
    stop.unlink()
