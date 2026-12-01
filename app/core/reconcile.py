# -*- coding: utf-8 -*-
"""Сверка локального состояния с брокером: расхождение = HALTED."""
from __future__ import annotations


def reconcile(local: dict[str, float], broker: dict[str, float],
              tolerance: float = 1e-9) -> dict:
    symbols = set(local) | set(broker)
    diffs = {s: round(local.get(s, 0.0) - broker.get(s, 0.0), 9) for s in symbols}
    bad = {s: d for s, d in diffs.items() if abs(d) > tolerance}
    return {"ok": not bad, "diffs": bad}
