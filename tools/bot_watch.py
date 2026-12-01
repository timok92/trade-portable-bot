# -*- coding: utf-8 -*-
"""Сторож бота: если процесс мёртв — поднять снова. Запуск из планировщика раз в 5 минут."""
from __future__ import annotations
import ctypes
import subprocess
from ctypes import wintypes
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
PID = ROOT / "logs" / "bot.pid"


def alive(pid: int) -> bool:
    kernel32 = ctypes.windll.kernel32
    handle = kernel32.OpenProcess(0x1000, False, pid)
    if not handle:
        return False
    try:
        code = wintypes.DWORD()
        kernel32.GetExitCodeProcess(handle, ctypes.byref(code))
        return code.value == 259
    finally:
        kernel32.CloseHandle(handle)


def main() -> int:
    pid = int(PID.read_text(encoding="utf-8").strip()) if PID.exists() else 0
    if pid and alive(pid):
        print("бот жив:", pid)
        return 0
    subprocess.run(["cscript", "//nologo", str(ROOT / "START_BOT.vbs")],
                   cwd=str(ROOT), capture_output=True)
    print("бот перезапущен")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
