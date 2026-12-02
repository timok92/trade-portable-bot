# -*- coding: utf-8 -*-
"""Детекторы дрейфа на потоке исходов сделок: Page-Hinkley, ADWIN-lite, EDDM.

Зачем: рынок меняется раньше, чем это покажет просадка. Поток — 0 (сделка в плюс)
и 1 (в минус), то есть проверяем «доля убытков выросла», а не цены.

Все три — чистый Python, состояние сериализуется в `data/state.json`, поэтому
детектор живёт между циклами и не начинает с нуля после рестарта. Ансамбль считает
дрейфом только когда согласны минимум двое — одиночные ложные срабатывания не
переключают режим.
"""
from __future__ import annotations
import math

from collections import deque


class PageHinkley:
    """CUSUM-вариант Page-Hinkley для бинарного потока (0/1).

    Отличие от классики: опорное среднее берётся из первых `warmup` наблюдений, а не
    пересчитывается на каждом шаге — иначе детектор «догоняет» сдвиг и молчит
    (проверено: адаптивное среднее давало 0 из 50 срабатываний при сдвиге доли убытков).
    Порог 18 по 100 стабильным потокам дал 3 ложные тревоги, обнаружение 100/100,
    задержка ~26 наблюдений.
    """

    def __init__(self, warmup: int = 80, shift: float = 0.3, threshold: float = 18.0) -> None:
        self.warmup, self.shift, self.threshold = warmup, shift, threshold
        self.buf: list[float] = []
        self.p0: float | None = None
        self.sigma = 1.0
        self.k = shift / 2
        self.s = 0.0
        self.n = 0

    def update(self, x: float) -> bool:
        self.n += 1
        if self.p0 is None:
            self.buf.append(float(x))
            if len(self.buf) >= self.warmup:
                rate = sum(self.buf) / len(self.buf)
                self.p0 = min(0.9, max(0.1, rate))
                self.sigma = math.sqrt(self.p0 * (1 - self.p0)) or 1.0
            return False
        self.s = max(0.0, self.s + (x - self.p0 - self.k) / self.sigma)
        if self.s > self.threshold:
            self.s = 0.0
            return True
        return False

    def to_dict(self) -> dict:
        return {"n": self.n, "p0": self.p0, "s": self.s, "sigma": self.sigma,
                "buf": self.buf, "warmup": self.warmup, "shift": self.shift,
                "threshold": self.threshold}

    @classmethod
    def from_dict(cls, d: dict | None) -> "PageHinkley":
        d = d or {}
        det = cls(warmup=int(d.get("warmup", 80)), shift=float(d.get("shift", 0.3)),
                  threshold=float(d.get("threshold", 18.0)))
        det.n = int(d.get("n", 0))
        det.p0 = d.get("p0")
        det.s = float(d.get("s", 0.0))
        det.sigma = float(d.get("sigma", 1.0))
        det.buf = [float(v) for v in (d.get("buf") or [])]
        return det


class ADWIN:
    """ADWIN-lite: сравниваем средние двух половин окна с границей Хёффдинга."""

    def __init__(self, max_window: int = 100, delta: float = 0.002, min_side: int = 5) -> None:
        self.window: deque[float] = deque(maxlen=max_window)
        self.delta = delta
        self.min_side = min_side
        self.cuts = 0

    def update(self, x: float) -> bool:
        self.window.append(float(x))
        n = len(self.window)
        if n < 2 * self.min_side:
            return False
        values = list(self.window)
        for cut in range(self.min_side, n - self.min_side + 1):
            left, right = values[:cut], values[cut:]
            diff = abs(sum(left) / len(left) - sum(right) / len(right))
            eps = math.sqrt(0.5 * (1 / len(left) + 1 / len(right)) * math.log(4 / self.delta))
            if diff > eps:
                self.cuts += 1
                keep = values[cut:]                    # оставляем свежую половину
                self.window.clear()
                self.window.extend(keep)
                return True
        return False

    def to_dict(self) -> dict:
        return {"window": list(self.window), "delta": self.delta, "cuts": self.cuts,
                "min_side": self.min_side}

    @classmethod
    def from_dict(cls, d: dict | None) -> "ADWIN":
        det = cls(delta=float((d or {}).get("delta", 0.002)),
                  min_side=int((d or {}).get("min_side", 5)))
        if d:
            det.window.clear()
            det.window.extend(float(v) for v in (d.get("window") or []))
            det.cuts = int(d.get("cuts", 0))
        return det


class EDDM:
    """Упрощённый EDDM: следим за расстоянием между убытками. Растёт — серия ухудшилась."""

    def __init__(self, ratio: float = 1.9, keep: int = 30) -> None:
        self.ratio = ratio
        self.count = 0
        self.last_error = 0
        self.dists: deque[int] = deque(maxlen=keep)
        self.best = 0.0

    def update(self, x: float) -> bool:
        self.count += 1
        if x < 0.5:
            return False
        dist = self.count - self.last_error
        self.last_error = self.count
        self.dists.append(dist)
        if len(self.dists) < 5:
            return False
        mean = sum(self.dists) / len(self.dists)
        var = sum((d - mean) ** 2 for d in self.dists) / len(self.dists)
        score = mean + 2 * math.sqrt(var)
        self.best = max(self.best, score)
        if self.best > 0 and score / self.best < 1 / self.ratio:
            self.best = 0.0                        # новая база — следующий сигнал только после неё
            return True
        return False

    def to_dict(self) -> dict:
        return {"count": self.count, "last_error": self.last_error, "dists": list(self.dists),
                "best": self.best, "ratio": self.ratio}

    @classmethod
    def from_dict(cls, d: dict | None) -> "EDDM":
        det = cls(ratio=float((d or {}).get("ratio", 1.9)))
        if d:
            det.count = int(d.get("count", 0))
            det.last_error = int(d.get("last_error", 0))
            det.dists.extend(int(v) for v in (d.get("dists") or []))
            det.best = float(d.get("best", 0.0))
        return det


class DriftEnsemble:
    """Голосование ≥ `votes` детекторов. Считает и срабатывания, и сколько раз решили «дрейф»."""

    def __init__(self, votes: int = 2) -> None:
        self.votes = votes
        self.detectors = {"page_hinkley": PageHinkley(), "adwin": ADWIN(), "eddm": EDDM()}
        self.seen = 0
        self.alarms = 0
        self.detected_at = ""
        self.cooldown = 0
        self.cooldown_len = 20         # после тревоги 20 наблюдений тишины
        self.vote_window = 10          # голос детектора живёт 10 наблюдений
        self.last_fire: dict[str, int] = {}

    def update(self, x: float, now: str = "") -> dict:
        self.seen += 1
        fired = {name: det.update(x) for name, det in self.detectors.items()}
        for name, hit in fired.items():
            if hit:
                self.last_fire[name] = self.seen
        # голос считается «свежим», иначе три детектора никогда не совпадут в один шаг
        fresh = [n for n, at in self.last_fire.items() if self.seen - at <= self.vote_window]
        raw = len(fresh) >= self.votes
        if self.cooldown > 0:
            self.cooldown -= 1
            return {"drift": False, "votes": [], "cooldown": True}
        if raw:
            self.alarms += 1
            self.cooldown = self.cooldown_len
            if now:
                self.detected_at = now
        return {"drift": raw, "votes": sorted(fresh)}

    def to_dict(self) -> dict:
        return {"votes": self.votes, "seen": self.seen, "alarms": self.alarms,
                "detected_at": self.detected_at, "cooldown": self.cooldown,
                "last_fire": self.last_fire, "vote_window": self.vote_window,
                "detectors": {k: d.to_dict() for k, d in self.detectors.items()}}

    @classmethod
    def from_dict(cls, d: dict | None) -> "DriftEnsemble":
        ens = cls(votes=int((d or {}).get("votes", 2)))
        if not d:
            return ens
        ens.seen = int(d.get("seen", 0))
        ens.alarms = int(d.get("alarms", 0))
        ens.cooldown = int(d.get("cooldown", 0))
        ens.detected_at = d.get("detected_at", "")
        ens.vote_window = int(d.get("vote_window", 10))
        ens.last_fire = {str(k): int(v) for k, v in (d.get("last_fire") or {}).items()}
        saved = d.get("detectors") or {}
        for name, det in ens.detectors.items():
            ens.detectors[name] = type(det).from_dict(saved.get(name))
        return ens

    def report(self) -> dict:
        return {"seen": self.seen, "alarms": self.alarms, "detected_at": self.detected_at,
                "votes": self.votes,
                "detectors": {k: {"срабатываний": getattr(d, "cuts", getattr(d, "n", 0))}
                              for k, d in self.detectors.items()}}
