# -*- coding: utf-8 -*-
"""Сторож без прав администратора: проверяет бота и панель, поднимает мёртвое.

Работает как обычный процесс пользователя (автозапуск — HKCU\\...\\Run), поэтому
не требует schtasks/UAC. Один экземпляр: pid в logs/watchdog.pid. Каждая проверка
пишется строкой в logs/watchdog.log — по нему видно, что сторож не спал.
"""
from __future__ import annotations
import argparse
import json
import socket
import subprocess
import sys
import time
from datetime import datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
LOGS = ROOT / "logs"
PID = LOGS / "watchdog.pid"
LOG = LOGS / "watchdog.log"
NO_WINDOW = 0x08000000


from app.core.process import alive      # одна реализация проверки pid на весь проект


def port_open(port: int, host: str = "127.0.0.1", timeout: float = 0.3) -> bool:
    try:
        with socket.create_connection((host, port), timeout=timeout):
            return True
    except OSError:
        return False


def _cfg() -> dict:
    return json.loads((ROOT / "config" / "app.json").read_text(encoding="utf-8"))


def _alert_cloud_down(url: str, code: int) -> None:
    """Облако молчит — сказать владельцу в Telegram, но не чаще раза в 2 часа."""
    import json as _json
    stamp = LOGS / "cloud_alert.json"
    now = time.time()
    last = 0.0
    try:
        last = float(_json.loads(stamp.read_text(encoding="utf-8")).get("ts", 0))
    except (OSError, ValueError):
        pass
    if now - last < 7200:
        return
    try:
        from tools.health import notify
    except Exception:  # noqa: BLE001
        return
    text = "⚠️ бот в облаке не отвечает (HTTP " + str(code) + "): " + url + "/health"
    text += chr(10) + "Проверьте панель Render и keepalive в GitHub Actions."
    notify(text)
    stamp.write_text(_json.dumps({"ts": now}), encoding="utf-8")



def remote_health(url: str, timeout: float = 8.0) -> tuple[bool, int]:
    """Живость облачного бота: 200 на /health. ПК при этом может быть выключен."""
    import urllib.error
    import urllib.request
    try:
        with urllib.request.urlopen(url, timeout=timeout) as r:
            return r.status == 200, r.status
    except urllib.error.HTTPError as exc:
        return False, exc.code
    except Exception:
        return False, 0


def _read_pid(path: Path) -> int | None:
    try:
        return int(path.read_text(encoding="utf-8").strip())
    except (OSError, ValueError):
        return None


def _spawn(args: list[str], log_name: str) -> int:
    out = (LOGS / log_name).open("a", encoding="utf-8")
    proc = subprocess.Popen([sys.executable, *args], cwd=str(ROOT), stdout=out,
                            stderr=subprocess.STDOUT, creationflags=NO_WINDOW)
    return proc.pid


def brain_state(port: int, timeout: float = 1.0) -> str:
    """ready | loading | down. Порт может слушать, пока модель ещё грузится."""
    import json as _json
    import urllib.error
    import urllib.request
    try:
        with urllib.request.urlopen(f"http://127.0.0.1:{port}/health", timeout=timeout) as r:
            data = _json.loads(r.read())
        return "ready" if not data.get("error") else "loading"
    except urllib.error.HTTPError:
        return "loading"
    except (OSError, ValueError):
        return "down"


def news_stale(hours: float = 12.0) -> bool:
    """Новости старше N часов — пора обновить. Нет базы — тоже пора."""
    from datetime import datetime as _dt
    from app.data import news as news_db
    rows = news_db.latest(1)
    if not rows:
        return True
    try:
        stamp = _dt.fromisoformat(rows[0]["ts"].replace("Z", "+00:00"))
    except ValueError:
        return True
    now = _dt.now(stamp.tzinfo)
    return (now - stamp).total_seconds() / 3600.0 >= hours


def weekly_due(days: float = 7.0, path: Path | None = None) -> bool:
    """Отчёт защит/A/B старше недели — пора прогнать снова."""
    target = path or (ROOT / "data" / "protections.json")
    if not target.exists():
        return True
    return (time.time() - target.stat().st_mtime) > days * 86400


def check_once(fix: bool = True) -> list[str]:
    """Возвращает список событий. fix=False — только диагностика (для панели/тестов)."""
    LOGS.mkdir(parents=True, exist_ok=True)
    events: list[str] = []
    stamp = datetime.now().isoformat(timespec="seconds")

    bot_cfg = (_cfg().get("bot") or {})
    cloud = str(bot_cfg.get("mode", "local")).lower() == "cloud"
    cloud_url = str(bot_cfg.get("url", "")).rstrip("/")
    bot_pid = _read_pid(LOGS / "bot.pid")
    if cloud and cloud_url:
        ok, code = remote_health(cloud_url + "/health")
        events.append(f"бот (облако): {'ok' if ok else 'нет ответа ' + str(code)}")
        if not ok:
            _alert_cloud_down(cloud_url, code)
    elif bot_pid and alive(bot_pid):
        events.append(f"бот: жив (pid {bot_pid})")
    elif not fix:
        events.append("бот: не запущен")
    elif fix:
        pid = _spawn(["app/bot/run.py"], "bot.out")
        events.append(f"бот: поднят (pid {pid})")

    news_stamp = LOGS / "news_fetch.stamp"
    if news_stale() and fix:
        last = news_stamp.stat().st_mtime if news_stamp.exists() else 0
        if time.time() - last > 3600:          # не чаще раза в час, даже если фид падает
            news_stamp.write_text(datetime.now().isoformat(timespec="seconds"), encoding="utf-8")
            pid = _spawn(["tools/news_fetch.py"], "news.out")
            events.append(f"новости: обновление запущено (pid {pid})")
        else:
            events.append("новости: ждём следующей попытки (час не прошёл)")
    elif news_stale():
        events.append("новости: устарели")

    if weekly_due() and fix:
        pid = _spawn(["tools/weekly.py"], "weekly.out")
        events.append(f"недельный прогон: запущен (pid {pid})")
    elif weekly_due():
        events.append("недельный прогон: пора")

    cfg = _cfg()
    brain_port = int(cfg["ports"]["brain"])
    state = brain_state(brain_port) if port_open(brain_port) else "down"
    if state == "ready":
        events.append(f"мозг: готов ({brain_port})")
    elif state == "loading":
        events.append(f"мозг: загружается ({brain_port})")
    elif fix:
        engine = ROOT / cfg["brain"].get("engine", "llama/llama-server.exe")
        model = ROOT / cfg["brain"]["model"]
        if engine.exists() and model.exists():
            out = (LOGS / "brain.out").open("a", encoding="utf-8")
            proc = subprocess.Popen(
                [str(engine), "-m", str(model), "--host", "127.0.0.1",
                 "--port", str(brain_port), "-c", str(cfg["brain"]["ctx"]),
                 "-ngl", "99", "--no-webui"],
                cwd=str(ROOT), stdout=out, stderr=subprocess.STDOUT,
                creationflags=NO_WINDOW)
            events.append(f"мозг: поднят (pid {proc.pid})")
        else:
            events.append("мозг: не поднят — нет файла движка или модели")
    else:
        events.append("мозг: не слушает")

    ui_port = int(cfg["ports"]["ui"])
    if port_open(ui_port):
        events.append(f"панель: слушает {ui_port}")
    elif fix:
        pid = _spawn(["app/ui/server.py"], "ui.out")
        events.append(f"панель: поднята (pid {pid}, порт {ui_port})")
    else:
        events.append(f"панель: не слушает {ui_port}")

    with LOG.open("a", encoding="utf-8") as fh:
        fh.write(f"{stamp} | " + " · ".join(events) + "\n")
    return events


def main() -> int:
    ap = argparse.ArgumentParser(prog="watchdog")
    ap.add_argument("--once", action="store_true", help="одна проверка (без правки)")
    ap.add_argument("--loop", type=int, default=0, metavar="SEC", help="проверять каждые SEC секунд")
    args = ap.parse_args()

    if args.once:
        for line in check_once(fix=False):
            print(line)
        return 0

    LOGS.mkdir(parents=True, exist_ok=True)
    other = _read_pid(PID)
    if other and other != os_pid() and alive(other):
        print(f"сторож уже работает: pid {other}")
        return 0
    PID.write_text(str(os_pid()), encoding="utf-8")
    interval = args.loop or 300
    try:
        while True:
            check_once(fix=True)
            time.sleep(interval)
    except KeyboardInterrupt:
        return 0
    finally:
        PID.unlink(missing_ok=True)


def os_pid() -> int:
    import os
    return os.getpid()


if __name__ == "__main__":
    raise SystemExit(main())
