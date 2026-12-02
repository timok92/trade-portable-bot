# -*- coding: utf-8 -*-
"""Здоровье бота одной командой — как health.py у бота заявок.

Проверяет то, что определяет «бот живой и честный»:
  * облачный webhook отвечает 200 на /health;
  * Telegram знает адрес webhook, очередь пуста, ошибок доставки нет;
  * локальная панель слушает порт (если ПК включён);
  * последняя запись сторожа свежая;
  * файл капиталов не битый.

    python tools/health.py            # отчёт + код возврата (0 — всё зелёное)
    python tools/health.py --notify   # дополнительно написать в Telegram, если есть провал
"""
from __future__ import annotations

import argparse
import json
import socket
import sys
import time
import urllib.request
from datetime import datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
STATE = ROOT / "logs" / "health-state.json"


def cfg() -> dict:
    return json.loads((ROOT / "config" / "app.json").read_text(encoding="utf-8"))


def port_open(port: int, host: str = "127.0.0.1", timeout: float = 0.3) -> bool:
    try:
        with socket.create_connection((host, port), timeout=timeout):
            return True
    except OSError:
        return False


def _get_json(url: str, timeout: float = 10.0) -> dict | None:
    try:
        with urllib.request.urlopen(url, timeout=timeout) as r:
            return json.loads(r.read().decode() or "{}")
    except Exception:  # noqa: BLE001 — сеть, DNS, таймаут
        return None


def checks() -> list[tuple[str, bool, str]]:
    out: list[tuple[str, bool, str]] = []
    c = cfg()
    bot = c.get("bot") or {}
    url = str(bot.get("url", "")).rstrip("/")
    mode = str(bot.get("mode", "local"))

    if mode == "cloud" and url:
        body = _get_json(url + "/health")
        out.append(("облако: /health", bool(body and body.get("ok")), url))
        from app.bot import env as bot_env
        info = _get_json(f"https://api.telegram.org/bot{bot_env.token()}/getWebhookInfo")
        res = (info or {}).get("result") or {}
        out.append(("telegram: webhook стоит", bool(res.get("url")), res.get("url") or "пусто"))
        out.append(("telegram: очередь пуста", res.get("pending_update_count", 0) == 0,
                    str(res.get("pending_update_count"))))
        err = res.get("last_error_message")
        err_ts = res.get("last_error_date") or 0
        # старую ошибку (передеплой, холодный старт) не считаем текущей: важно только свежее
        fresh_err = bool(err) and (time.time() - err_ts) < 1800
        out.append(("telegram: ошибок доставки нет", not fresh_err,
                    (str(err) + f" ({int((time.time() - err_ts) / 60)} мин назад)") if err else ""))
    else:
        from app.core.process import alive
        pid_file = ROOT / "logs" / "bot.pid"
        pid = None
        try:
            pid = int(pid_file.read_text(encoding="utf-8").strip())
        except (OSError, ValueError):
            pass
        out.append(("бот локальный: процесс", bool(pid and alive(pid)), str(pid)))

    ui_port = int(c["ports"]["ui"])
    out.append((f"панель {ui_port}", port_open(ui_port), "не слушает — это нормально, если открываете по ярлыку"))

    log = ROOT / "logs" / "watchdog.log"
    if log.exists():
        age_min = int((time.time() - log.stat().st_mtime) / 60)
        out.append(("сторож: свежесть", age_min <= 60, f"последняя запись {age_min} мин назад"))
    else:
        out.append(("сторож: свежесть", False, "logs/watchdog.log нет"))

    try:
        acc = json.loads((ROOT / "data" / "accounts.json").read_text(encoding="utf-8")) \
            if (ROOT / "data" / "accounts.json").exists() else {}
        out.append(("капиталы: файл читается", isinstance(acc, dict), str(sorted(acc)[:4])))
    except Exception as exc:  # noqa: BLE001
        out.append(("капиталы: файл читается", False, str(exc)[:60]))
    return out


def notify(text: str) -> None:
    from app.bot import env as bot_env
    ids = sorted(bot_env.allowed_ids())
    if not ids or not bot_env.token():
        return
    body = json.dumps({"chat_id": ids[0], "text": text,
                       "disable_web_page_preview": True}).encode()
    req = urllib.request.Request(f"https://api.telegram.org/bot{bot_env.token()}/sendMessage",
                                 data=body, headers={"Content-Type": "application/json"})
    try:
        urllib.request.urlopen(req, timeout=15).read()
    except Exception:  # noqa: BLE001
        pass


def main() -> int:
    ap = argparse.ArgumentParser(prog="health")
    ap.add_argument("--notify", action="store_true", help="написать в Telegram при провале")
    ap.add_argument("--quiet", action="store_true", help="только провалы")
    args = ap.parse_args()

    rows = checks()
    bad = [r for r in rows if not r[1]]
    for name, ok, detail in rows:
        if ok and args.quiet:
            continue
        print(("OK   " if ok else "FAIL ") + name + (f" — {detail}" if detail else ""))
    print(f"\nитог: {len(rows) - len(bad)}/{len(rows)} ок · {datetime.now():%Y-%m-%d %H:%M}")

    STATE.parent.mkdir(parents=True, exist_ok=True)
    STATE.write_text(json.dumps({"ts": time.time(), "failed": [r[0] for r in bad]},
                                ensure_ascii=False), encoding="utf-8")
    if bad and args.notify:
        notify("⚠️ trade-portable health:\n" + "\n".join(f"• {n} — {d}" for n, _, d in bad))
    return 0 if not bad else 1


if __name__ == "__main__":
    raise SystemExit(main())
