# -*- coding: utf-8 -*-
"""Упрощённый FSRS: стабильность/сложность, интервалы по оценкам 1–4."""
from __future__ import annotations
from datetime import datetime, timedelta, timezone

GOOD = 3
EASY = 4


def new_card() -> dict:
    return {"stability": 0.0, "difficulty": 5.0, "reps": 0, "lapses": 0,
            "due": datetime.now(timezone.utc).isoformat(timespec="seconds")}


def review(card: dict, rating: int) -> dict:
    """rating: 1 Again, 2 Hard, 3 Good, 4 Easy."""
    now = datetime.now(timezone.utc)
    c = dict(card)
    if rating <= 1:
        c["stability"] = 0.0
        c["lapses"] = int(c.get("lapses", 0)) + 1
        interval = 10 / 1440 if c["lapses"] < 2 else 1.0
        c["difficulty"] = min(10.0, float(c.get("difficulty", 5)) + 1.0)
    else:
        s = float(c.get("stability", 0)) or 0.5
        factor = {2: 1.2, 3: 1.9, 4: 2.6}[rating]
        c["stability"] = round(s * factor, 3)
        interval = max(0.5, min(c["stability"], 365.0 * 5))   # выше 5 лет не растём
        c["difficulty"] = max(1.0, float(c.get("difficulty", 5)) - 0.2)
    c["reps"] = int(c.get("reps", 0)) + 1
    c["due"] = (now + timedelta(days=interval)).isoformat(timespec="seconds")
    c["last_rating"] = rating
    return c


def is_due(card: dict, now: datetime | None = None) -> bool:
    now = now or datetime.now(timezone.utc)
    return datetime.fromisoformat(card["due"]) <= now


def is_leech(card: dict, threshold: int = 8) -> bool:
    return int(card.get("lapses", 0)) >= threshold
