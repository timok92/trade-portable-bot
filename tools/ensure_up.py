# -*- coding: utf-8 -*-
"""Идемпотентный подъём сервисов: мозг, панель, бот. Один код для батника и сторожа.

Каждый шаг проверяет состояние и ничего не дублирует: порт занят — пропуск, бот жив —
пропуск. Возвращает строки отчёта, чтобы человек видел, что реально произошло.
"""
from __future__ import annotations
import json
import socket
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from app.core.process import alive           # noqa: E402

NO_WINDOW = 0x08000000
LOGS = ROOT / "logs"


def port_open(port: int, timeout: float = 0.3) -> bool:
    try:
        with socket.create_connection(("127.0.0.1", port), timeout=timeout):
            return True
    except OSError:
        return False


def _spawn(args: list[str], log_name: str) -> int:
    LOGS.mkdir(parents=True, exist_ok=True)
    out = (LOGS / log_name).open("a", encoding="utf-8")
    proc = subprocess.Popen([sys.executable, *args], cwd=str(ROOT), stdout=out,
                            stderr=subprocess.STDOUT, creationflags=NO_WINDOW)
    return proc.pid


def _cfg() -> dict:
    return json.loads((ROOT / "config" / "app.json").read_text(encoding="utf-8"))


def ensure_brain() -> str:
    port = int(_cfg()["ports"]["brain"])
    if port_open(port):
        return f"мозг: уже работает ({port})"
    engine = ROOT / "llama" / "llama-server.exe"
    model = ROOT / _cfg()["brain"]["model"]
    if not (engine.exists() and model.exists()):
        return "мозг: нет llama-server.exe или GGUF — пропущен"
    out = (LOGS / "brain.out").open("a", encoding="utf-8")
    proc = subprocess.Popen([str(engine), "-m", str(model), "--host", "127.0.0.1",
                             "--port", str(port), "-c", str(_cfg()["brain"]["ctx"]),
                             "-ngl", "99", "--no-webui"], cwd=str(ROOT), stdout=out,
                            stderr=subprocess.STDOUT, creationflags=NO_WINDOW)
    return f"мозг: запущен (pid {proc.pid}), модель грузится ~20 с"


def _code_newer() -> bool:
    stamp = LOGS / "ui.build"
    if not stamp.exists():
        return True
    built = stamp.stat().st_mtime
    newest = max((p.stat().st_mtime for p in (ROOT / "app").rglob("*.py")), default=0)
    return newest > built + 1


def ensure_ui() -> str:
    port = int(_cfg()["ports"]["ui"])
    if port_open(port) and _code_newer():
        import urllib.request
        # код новее процесса: старый сервер отвечает старой вёрсткой — перезапускаем
        try:
            subprocess.run(["powershell", "-NoProfile", "-Command",
                            "Get-NetTCPConnection -LocalPort %d -State Listen | "
                            "ForEach-Object { Stop-Process -Id $_.OwningProcess -Force }" % port],
                           capture_output=True, timeout=30)
        except Exception:
            pass
        for _ in range(20):
            if not port_open(port):
                break
            import time
            time.sleep(0.25)
        pid = _spawn(["app/ui/server.py"], "ui.out")
        return f"панель: перезапущена (код новее, pid {pid})"
    if port_open(port):
        return f"панель: уже работает ({port})"
    pid = _spawn(["app/ui/server.py"], "ui.out")
    return f"панель: запущена (pid {pid})"


def ensure_bot() -> str:
    pid_file = LOGS / "bot.pid"
    try:
        pid = int(pid_file.read_text(encoding="utf-8").strip())
    except (OSError, ValueError):
        pid = 0
    if pid and alive(pid):
        return f"бот: уже работает (pid {pid})"
    pid = _spawn(["app/bot/run.py"], "bot.out")
    return f"бот: запущен (pid {pid})"


def wait_ready(port: int, timeout: float = 60.0) -> bool:
    """Панель готова не в момент listen, а когда отдала 200 — ждём именно этого."""
    import time
    import urllib.error
    import urllib.request
    deadline = time.time() + timeout
    while time.time() < deadline:
        try:
            with urllib.request.urlopen(f"http://127.0.0.1:{port}/api/ping", timeout=2) as r:
                if r.status == 200:
                    return True
        except (OSError, urllib.error.URLError):
            time.sleep(0.5)
    return False


def ensure_all() -> list[str]:
    lines = [ensure_brain(), ensure_ui(), ensure_bot()]
    port = int(_cfg()["ports"]["ui"])
    lines.append("панель: отвечает 200" if wait_ready(port) else "панель: НЕ ответила за 60 с")
    return lines


if __name__ == "__main__":
    for line in ensure_all():
        print(line)
