# -*- coding: utf-8 -*-
"""Заполнить закрывающие кэфы и CLV по архиву football-data (без ключа).

    python tools/clv_fill.py

Печатает: сколько ставок получило закрытие, сколько пропущено и почему (нет пары
«команда — команда» в архиве или не указан исход). Ничего не выдумывает.
"""
from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from app.bet import clv  # noqa: E402


def main() -> int:
    res = clv.fill()
    print(f"заполнено: {res['filled']} · пропущено: {res['skipped']} · ждали закрытия: {res['pending']}")
    if res["skipped"]:
        print("причина пропусков: нет пары в архиве линий или не указан исход (1/X/2)")
    return 0 if res["filled"] or not res["pending"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
