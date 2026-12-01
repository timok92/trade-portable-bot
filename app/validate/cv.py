# -*- coding: utf-8 -*-
"""Walk-forward с purge и embargo: тест не пересекается с обучением."""
from __future__ import annotations


def walk_forward(n: int, train: int, test: int, embargo: int = 1, step: int | None = None):
    """Возвращает список (train_idx, test_idx) с разрывом >= embargo."""
    step = step or test
    folds = []
    start = 0
    while start + train + embargo + test <= n:
        train_idx = list(range(start, start + train))
        test_start = start + train + embargo
        test_idx = list(range(test_start, test_start + test))
        folds.append((train_idx, test_idx))
        start += step
    return folds


def purge_overlap(folds) -> list[str]:
    """Проверка: ни один тестовый индекс не входит в обучение."""
    bad = []
    for k, (tr, te) in enumerate(folds):
        if set(tr) & set(te):
            bad.append(f"фолд {k}: пересечение {len(set(tr) & set(te))}")
    return bad
