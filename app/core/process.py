# -*- coding: utf-8 -*-
"""Живость процесса по pid — одна реализация на весь проект (бот, сторож, панель)."""
from __future__ import annotations
import ctypes
import os
from ctypes import wintypes

STILL_ACTIVE = 259


def alive(pid: int) -> bool:
    if not pid or pid == os.getpid():
        return bool(pid)
    kernel32 = ctypes.windll.kernel32
    handle = kernel32.OpenProcess(0x1000, False, int(pid))
    if not handle:
        return False
    try:
        code = wintypes.DWORD()
        kernel32.GetExitCodeProcess(handle, ctypes.byref(code))
        return code.value == STILL_ACTIVE
    finally:
        kernel32.CloseHandle(handle)
