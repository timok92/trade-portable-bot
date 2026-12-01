# -*- coding: utf-8 -*-
"""Champion/challenger: парное сравнение двух вариантов на ОДНИХ сигналах.

Считаются R-результаты по каждой сделке в обоих вариантах (парно), затем
средняя разница и её 95 % интервал. Решение — только когда интервал целиком
выше/ниже маржи, иначе «разницы не доказано». Это защита от «понравилось, берём»:
один и тот же сигнал оценивается двумя выходами, поэтому шум рынка вычитается.
"""
from __future__ import annotations
import math
import statistics

MIN_TRADES = 30          # порог плана: меньше — статистики нет
MARGIN_R = 0.0           # минимальный выигрыш в R, который считаем улучшением
Z = 1.96                 # 95 %


class Duel:
    """Пара «champion / challenger». Живёт в памяти прогона, в файл пишется отчёт."""

    def __init__(self, champion: str, challenger: str, min_trades: int = MIN_TRADES,
                 margin_r: float = MARGIN_R, z: float = Z) -> None:
        self.champion, self.challenger = champion, challenger
        self.min_trades, self.margin_r, self.z = min_trades, margin_r, z
        self.rows: list[tuple[float, float]] = []

    def observe(self, r_champion: float, r_challenger: float) -> None:
        self.rows.append((float(r_champion), float(r_challenger)))

    def to_dict(self) -> dict:
        return {"champion": self.champion, "challenger": self.challenger,
                "min_trades": self.min_trades, "margin_r": self.margin_r,
                "rows": self.rows[-2000:]}

    @classmethod
    def from_dict(cls, data: dict | None) -> "Duel":
        data = data or {}
        duel = cls(str(data.get("champion") or "champion"),
                   str(data.get("challenger") or "challenger"),
                   int(data.get("min_trades") or MIN_TRADES),
                   float(data.get("margin_r") or MARGIN_R))
        duel.rows = [(float(a), float(b)) for a, b in (data.get("rows") or [])]
        return duel

    def stats(self) -> dict:
        n = len(self.rows)
        if n == 0:
            return {"n": 0, "mean_champion": 0.0, "mean_challenger": 0.0,
                    "diff": 0.0, "ci_low": 0.0, "ci_high": 0.0, "wins": 0, "se": 0.0}
        diffs = [b - a for a, b in self.rows]
        mean_a = statistics.fmean(a for a, _ in self.rows)
        mean_b = statistics.fmean(b for _, b in self.rows)
        mean_d = statistics.fmean(diffs)
        se = statistics.stdev(diffs) / math.sqrt(n) if n > 1 else 0.0
        return {"n": n, "mean_champion": round(mean_a, 4), "mean_challenger": round(mean_b, 4),
                "diff": round(mean_d, 4), "ci_low": round(mean_d - self.z * se, 4),
                "ci_high": round(mean_d + self.z * se, 4),
                "wins": sum(1 for d in diffs if d > 0), "se": round(se, 4)}

    def verdict(self) -> dict:
        s = self.stats()
        if s["n"] < self.min_trades:
            text, code = f"мало данных: {s['n']} сделок при пороге {self.min_trades}", "insufficient"
        elif s["ci_low"] > self.margin_r:
            text, code = "challenger лучше: интервал разницы выше маржи", "promote"
        elif s["ci_high"] < -self.margin_r:
            text, code = "champion лучше: интервал разницы ниже маржи", "keep"
        else:
            text, code = "разницы не доказано: интервал накрывает ноль", "inconclusive"
        return {**s, "verdict": text, "code": code,
                "champion": self.champion, "challenger": self.challenger,
                "margin_r": self.margin_r,
                "note": "промоушен дополнительно требует PBO <= 0,2 и DSR >= 0,95 (validate/)"}
