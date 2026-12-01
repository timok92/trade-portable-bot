# -*- coding: utf-8 -*-
"""Метрики честности: Sharpe, DSR, PBO, Brier, ECE. Без scipy."""
from __future__ import annotations
import math


def _mean(xs: list[float]) -> float:
    return sum(xs) / len(xs) if xs else 0.0


def _std(xs: list[float]) -> float:
    if len(xs) < 2:
        return 0.0
    m = _mean(xs)
    return math.sqrt(sum((x - m) ** 2 for x in xs) / (len(xs) - 1))


def norm_cdf(z: float) -> float:
    return 0.5 * (1.0 + math.erf(z / math.sqrt(2.0)))


def sharpe(returns: list[float]) -> float:
    sd = _std(returns)
    return _mean(returns) / sd if sd else 0.0


def deflated_sharpe(observed_sr: float, n_trials: int, sr_std: float, n_obs: int,
                    skew: float = 0.0, kurtosis: float = 3.0) -> float:
    """Bailey & de Prado: per-period Sharpe; возвращает вероятность, что скилл реален."""
    if n_trials < 1 or n_obs < 2 or sr_std <= 0:
        return 0.0
    e = 0.5772
    e_max = sr_std * ((1 - e) * _ppf(1 - 1 / n_trials) + e * _ppf(1 - 1 / (n_trials * math.e)))
    se = math.sqrt((1 - skew * observed_sr + (kurtosis - 1) / 4 * observed_sr ** 2) / (n_obs - 1))
    return round(norm_cdf((observed_sr - e_max) / se), 4) if se else 0.0


def _ppf(p: float) -> float:
    """Обратная нормаль через бисекцию (precision 1e-6)."""
    lo, hi = -8.0, 8.0
    for _ in range(60):
        mid = (lo + hi) / 2
        if norm_cdf(mid) < p:
            lo = mid
        else:
            hi = mid
    return (lo + hi) / 2


def brier(pairs: list[tuple[float, int]]) -> float:
    return round(_mean([(p - y) ** 2 for p, y in pairs]), 4) if pairs else 0.0


def ece(pairs: list[tuple[float, int]], bins: int = 5) -> float:
    if not pairs:
        return 0.0
    total = len(pairs)
    err = 0.0
    for b in range(bins):
        chunk = [(p, y) for p, y in pairs if min(int(p * bins), bins - 1) == b]
        if chunk:
            err += len(chunk) / total * abs(_mean([p for p, _ in chunk]) - _mean([y for _, y in chunk]))
    return round(err, 4)
