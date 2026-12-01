# -*- coding: utf-8 -*-
"""Калибровка по горизонтам: Brier/ECE, фактор знаний, авто-откат."""
from __future__ import annotations

MIN_N = 10
ROLLBACK_DELTA = 0.02


def brier(pairs):
    return round(sum((p - y) ** 2 for p, y in pairs) / len(pairs), 4) if pairs else 0.0


def ece(pairs, bins: int = 5):
    if not pairs:
        return 0.0
    total = len(pairs)
    err = 0.0
    for b in range(bins):
        chunk = [(p, y) for p, y in pairs if min(int(p * bins), bins - 1) == b]
        if chunk:
            err += len(chunk) / total * abs(sum(p for p, _ in chunk) / len(chunk)
                                            - sum(y for _, y in chunk) / len(chunk))
    return round(err, 4)


def knowledge_factor(pairs, min_n: int = MIN_N, lo: float = 0.2, hi: float = 1.2) -> float:
    """factor = (точность − 0,5)/средняя |p − 0,5|; при n < min_n — 1.0."""
    if len(pairs) < min_n:
        return 1.0
    acc = sum(y for _, y in pairs) / len(pairs)
    dev = sum(abs(p - 0.5) for p, _ in pairs) / len(pairs)
    if dev == 0:
        return 1.0
    return round(min(hi, max(lo, (acc - 0.5) / dev)), 4)


def apply_factor(p: float, factor: float) -> float:
    return round(min(0.99, max(0.01, 0.5 + (p - 0.5) * factor)), 4)


def by_horizon(entries) -> dict:
    out: dict[str, list] = {}
    for e in entries:
        out.setdefault(e["horizon"], []).append((e["p"], e["outcome"]))
    return out


def should_rollback(brier_before: float, brier_after: float, delta: float = ROLLBACK_DELTA) -> bool:
    return (brier_after - brier_before) > delta
