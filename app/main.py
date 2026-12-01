# -*- coding: utf-8 -*-
"""Единая точка входа: run | status | selftest | stop."""
from __future__ import annotations
import argparse, json, signal, sys, time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from app.core import killswitch, ports        # noqa: E402
from app.core.identity import Identity          # noqa: E402
from app.core import updater                      # noqa: E402
from app.core.log import log                   # noqa: E402

CONFIG = ROOT / "config" / "app.json"


def load_config() -> dict:
    return json.loads(CONFIG.read_text(encoding="utf-8"))


def cmd_status() -> int:
    cfg = load_config()
    print(f"windows-порт: {cfg['ports']}")
    print(f"остановлен: {killswitch.stopped()}")
    print(f"логи: {ROOT / 'logs' / 'app.jsonl'}")
    return 0


def cmd_selftest() -> int:
    ok = True
    cfg = load_config()
    checks = [
        ("конфиг читается", isinstance(cfg, dict) and "ports" in cfg),
        ("папки на месте", all((ROOT / d).is_dir() for d in ("app", "config", "data", "logs", "models", "tests", "tools"))),
        ("порты проверяются", isinstance(ports.busy(cfg["ports"]), list)),
        ("killswitch переключается", (killswitch.stop(), killswitch.stopped(), killswitch.clear())[1]),
        ("идентичность экземпляра", bool(Identity().ensure().get("instance_id"))),
    ]
    for name, passed in checks:
        print(f"[{'ok' if passed else 'FAIL'}] {name}")
        ok = ok and bool(passed)
    log("selftest", ok=ok)
    return 0 if ok else 1


def cmd_run() -> int:
    if updater.should_rollback(ROOT):
        print("два неудачных старта подряд — откат на .bak")
        updater.rollback(ROOT)
    updater.boot_mark(ROOT)
    cfg = load_config()
    busy = ports.busy(cfg["ports"])
    if busy:
        print(f"порты заняты: {', '.join(busy)} — отказ")
        return 2
    running = True

    def _stop(signum, frame):
        nonlocal running
        running = False

    signal.signal(signal.SIGINT, _stop)
    signal.signal(signal.SIGTERM, _stop)
    updater.boot_mark(ROOT, ok=True)
    log("start", ports=cfg["ports"])
    n = 0
    while running and not killswitch.stopped():
        n += 1
        if n % 30 == 0:
            log("heartbeat", ticks=n)
        time.sleep(1)
    log("shutdown", ticks=n, reason="stop" if killswitch.stopped() else "signal")
    print("остановлено")
    return 0


def main() -> int:
    ap = argparse.ArgumentParser(prog="trade-portable")
    ap.add_argument("cmd", nargs="?", default="status",
                    choices=["run", "status", "selftest", "stop"])
    args = ap.parse_args()
    if args.cmd == "run":
        return cmd_run()
    if args.cmd == "selftest":
        return cmd_selftest()
    if args.cmd == "stop":
        print(killswitch.stop())
        return 0
    return cmd_status()


if __name__ == "__main__":
    raise SystemExit(main())
