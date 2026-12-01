# -*- coding: utf-8 -*-
"""PBO (CSCV, упрощённо): доля разбиений, где лучший в IS хуже медианы в OOS."""
from __future__ import annotations
import itertools
import statistics


def pbo(returns_by_config: list[list[float]], blocks: int = 8) -> dict:
    configs = [r for r in returns_by_config if len(r) >= blocks]
    if len(configs) < 2 or blocks % 2:
        return {"pbo": 1.0, "splits": 0, "note": "нужно >=2 конфигурации и чётное blocks"}
    n = min(len(r) for r in configs)
    size = n // blocks
    chunks = [[[r[i * size + k] for k in range(size)] for i in range(blocks)] for r in configs]
    splits = worse = 0
    half = blocks // 2
    for combo in itertools.combinations(range(blocks), half):
        is_idx, oos_idx = set(combo), set(range(blocks)) - set(combo)
        is_mean, oos_mean = [], []
        for cfg in chunks:
            is_mean.append(statistics.fmean([cfg[i][k] for i in is_idx for k in range(size)]))
            oos_mean.append(statistics.fmean([cfg[i][k] for i in oos_idx for k in range(size)]))
        best = max(range(len(is_mean)), key=lambda j: is_mean[j])
        rank = sorted(range(len(oos_mean)), key=lambda j: oos_mean[j]).index(best)
        splits += 1
        if rank < (len(oos_mean) - 1) / 2:
            worse += 1
    return {"pbo": round(worse / splits, 3) if splits else 1.0, "splits": splits}
