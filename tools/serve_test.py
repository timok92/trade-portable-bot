# -*- coding: utf-8 -*-
"""Сервер для проверки вёрстки в headless-браузере: без пароля, только локально.

Это НЕ боевой запуск: гейт входа отключается в памяти процесса (ui._authed),
файлы проекта и пароль владельца не меняются. Порт по умолчанию 8897.
"""
from __future__ import annotations
import argparse
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from app.core.guard import Guard      # noqa: E402
from app.ui import server as ui       # noqa: E402


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--port", type=int, default=8897)
    args = ap.parse_args()
    ui.GUARD = Guard(Path(tempfile.mkdtemp()))
    ui.GUARD.set_password("auditpass1")
    ui._authed = lambda handler: True          # только для скриншотов
    ui.SESSIONS["test"] = 9e9
    srv = ui.serve(args.port)
    print(f"test server: http://127.0.0.1:{args.port}/")
    srv.serve_forever()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
