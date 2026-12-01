#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Замер окружения: RAM, GPU/VRAM, профиль, диск, скорость ввода-вывода.

Пишет logs/env.json. Только stdlib, работает под 3.12 и 3.15.
Запуск: python tools/probe_env.py [--brief]
"""
from __future__ import annotations

import ctypes
import json
import os
import platform
import shutil
import socket
import subprocess
import sys
import time
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
LOGS = ROOT / "logs"

PROFILES = {
    "cuda8": "Qwen3.5-4B UD-Q4_K_XL 2.91 GB, -ngl all, ctx 8192",
    "vk16": "Qwen3.5-4B Q5_K_M 3.14 GB, Vulkan/iGPU",
    "cpu": "Qwen3.5-4B Q4_K_M 2.74 GB, -ngl 0",
}


def _ram() -> dict:
    if os.name != "nt":
        try:
            total = os.sysconf("SC_PAGE_SIZE") * os.sysconf("SC_PHYS_PAGES") / 1024 ** 3
            return {"total_gb": round(total, 2), "free_gb": None}
        except Exception:
            return {}
    class MS(ctypes.Structure):
        _fields_ = [
            ("dwLength", ctypes.c_ulong),
            ("dwMemoryLoad", ctypes.c_ulong),
            ("ullTotalPhys", ctypes.c_ulonglong),
            ("ullAvailPhys", ctypes.c_ulonglong),
            ("ullTotalPageFile", ctypes.c_ulonglong),
            ("ullAvailPageFile", ctypes.c_ulonglong),
            ("ullTotalVirtual", ctypes.c_ulonglong),
            ("ullAvailVirtual", ctypes.c_ulonglong),
            ("ullAvailExtendedVirtual", ctypes.c_ulonglong),
        ]
    m = MS()
    m.dwLength = ctypes.sizeof(MS)
    try:
        ctypes.windll.kernel32.GlobalMemoryStatusEx(ctypes.byref(m))
    except Exception:
        return {}
    return {"total_gb": round(m.ullTotalPhys / 1024 ** 3, 2),
            "free_gb": round(m.ullAvailPhys / 1024 ** 3, 2)}


def _nvidia() -> list:
    try:
        out = subprocess.run(
            ["nvidia-smi", "--query-gpu=name,memory.total",
             "--format=csv,noheader,nounits"],
            capture_output=True, text=True, timeout=20)
    except Exception:
        return []
    rows = []
    for line in out.stdout.strip().splitlines():
        if not line.strip():
            continue
        try:
            name, mb = [x.strip() for x in line.rsplit(",", 1)]
            rows.append({"name": name, "vram_gb": round(float(mb) / 1024, 2)})
        except ValueError:
            continue
    return rows


def _gpu_names() -> list:
    try:
        out = subprocess.run(["wmic", "path", "win32_VideoController", "get", "name"],
                             capture_output=True, text=True, timeout=20)
        return [ln.strip() for ln in out.stdout.splitlines()[1:] if ln.strip()]
    except Exception:
        return []


def _io(size_mb: int = 32) -> dict:
    """Скорость записи/чтения файла на носителе проекта (для флешки — критично)."""
    LOGS.mkdir(parents=True, exist_ok=True)
    path = LOGS / ".probe_io.tmp"
    buf = b"0" * (1024 * 1024)
    try:
        t0 = time.perf_counter()
        with open(path, "wb") as fh:
            for _ in range(size_mb):
                fh.write(buf)
            fh.flush()
            os.fsync(fh.fileno())
        write_s = time.perf_counter() - t0
        t0 = time.perf_counter()
        with open(path, "rb") as fh:
            while fh.read(1024 * 1024):
                pass
        read_s = time.perf_counter() - t0
        return {"write_mb_s": round(size_mb / write_s, 1),
                "read_mb_s": round(size_mb / read_s, 1),
                "size_mb": size_mb}
    except Exception as exc:
        return {"error": exc.__class__.__name__}
    finally:
        try:
            path.unlink()
        except OSError:
            pass


def _ports() -> dict:
    """Свободны ли наши порты: чужой сервис на 8790/8791 = конфликт, а не сюрприз."""
    result = {}
    for name, port in (("brain", 8790), ("ui", 8791)):
        with socket.socket() as sock:
            sock.settimeout(0.5)
            busy = sock.connect_ex(("127.0.0.1", port)) == 0
        result[name] = {"port": port, "free": not busy}
    return result


def _profile(nvidia: list, names: list) -> str:
    if any(g["vram_gb"] >= 7 for g in nvidia):
        return "cuda8"
    joined = " ".join(names).lower()
    if any(k in joined for k in ("radeon", "intel", "arc", "vega")):
        return "vk16"
    return "cpu"


def collect() -> dict:
    nvidia = _nvidia()
    names = [g["name"] for g in nvidia] + _gpu_names()
    try:
        du = shutil.disk_usage(str(ROOT))
        disk = {"free_gb": round(du.free / 1024 ** 3, 1),
                "total_gb": round(du.total / 1024 ** 3, 1)}
    except OSError:
        disk = {}
    profile = _profile(nvidia, names)
    return {
        "ts": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "os": f"{platform.system()} {platform.release()}",
        "python": platform.python_version(),
        "cpu_count": os.cpu_count(),
        "ram": _ram(),
        "gpu": nvidia or [{"name": n, "vram_gb": None} for n in names],
        "disk": disk,
        "io": _io(),
        "profile": profile,
        "profile_hint": PROFILES[profile],
        "ports": _ports(),
    }


def main() -> int:
    data = collect()
    LOGS.mkdir(parents=True, exist_ok=True)
    out = LOGS / "env.json"
    out.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")
    ram = data.get("ram", {})
    gpu = ", ".join(f"{g['name']} ({g['vram_gb']} GB)" if g.get("vram_gb")
                    else g["name"] for g in data["gpu"]) or "—"
    disk = data.get("disk", {})
    io = data.get("io", {})
    print(f"Python {data['python']} | {data['os']} | CPU {data['cpu_count']}")
    print(f"RAM: {ram.get('total_gb', '?')} GB (свободно {ram.get('free_gb', '?')})")
    print(f"GPU: {gpu}")
    print(f"Диск: свободно {disk.get('free_gb', '?')} GB из {disk.get('total_gb', '?')}")
    print(f"IO: запись {io.get('write_mb_s', '?')} МБ/с, чтение {io.get('read_mb_s', '?')} МБ/с")
    print(f"Профиль: {data['profile']} -> {data['profile_hint']}")
    busy = [f"{k}:{v['port']}" for k, v in data["ports"].items() if not v["free"]]
    print("Порты: " + ("заняты " + ", ".join(busy) if busy else "8790 и 8791 свободны"))
    print(f"Записано: {out}")
    if "--brief" in sys.argv:
        print("OK")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
