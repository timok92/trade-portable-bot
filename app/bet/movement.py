# -*- coding: utf-8 -*-
"""Движение линии: сравнение текущих кэфов со снимком, что видели в прошлый раз.

Зачем: трейдеру важнее не сам кэф, а куда он идёт. Снимок хранится в data/odds_snap.json,
порог изменения — 4 % (и меньше шума, и заметно). Это не история из букмекера, а наше
собственное наблюдение: честно подписано «с прошлого просмотра».
"""
from __future__ import annotations

import json
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
SNAP = ROOT / "data" / "odds_snap.json"
THRESHOLD = 4.0
LABELS = ("1", "X", "2")


def _load(path: Path) -> dict:
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
        return data if isinstance(data, dict) else {}
    except (OSError, json.JSONDecodeError):
        return {}


def observe(rows: list[dict], path: Path = SNAP, threshold: float = THRESHOLD) -> list[dict]:
    """Обновляет снимок и возвращает движения сильнее порога."""
    prev = _load(path).get("odds") or {}
    cur: dict[str, float] = {}
    moves: list[dict] = []
    for r in rows:
        event = f'{r.get("home", "?")} — {r.get("away", "?")}'
        for i, odd in enumerate(r.get("odds") or []):
            if not odd:
                continue
            key = f"{event}|{i}"
            cur[key] = float(odd)
            old = prev.get(key)
            if old:
                pct = (float(odd) / float(old) - 1) * 100
                if abs(pct) >= threshold:
                    moves.append({"event": event, "outcome": LABELS[i] if i < 3 else "?",
                                  "from": round(float(old), 3), "to": round(float(odd), 3),
                                  "pct": round(pct, 1)})
    try:
        Path(path).parent.mkdir(parents=True, exist_ok=True)
        Path(path).write_text(json.dumps({"ts": time.time(), "odds": cur}, ensure_ascii=False),
                              encoding="utf-8")
    except OSError:
        pass
    moves.sort(key=lambda m: -abs(m["pct"]))
    return moves


def since(path: Path = SNAP) -> str:
    """Когда снят предыдущий снимок — чтобы подпись не врала."""
    try:
        ts = float(_load(path).get("ts") or 0)
    except (TypeError, ValueError):
        ts = 0
    if not ts:
        return "нет снимка"
    mins = int((time.time() - ts) / 60)
    return "только что" if mins < 1 else f"{mins} мин назад"
