# -*- coding: utf-8 -*-
"""Состояние рабочего места: символ, таймфрейм, линии, алерты. Файл, не localStorage.

Правило проекта: чувствительное не держим в браузере, а настройки — в data/, чтобы
переживали перезапуск и были видны с другого браузера.
"""
from __future__ import annotations
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
PATH = ROOT / "data" / "ui.json"

DEFAULTS = {"symbol": "SBER", "tf": "1", "kind": "candles", "lot": 1,
            "ind": {"sma20": True, "sma50": True, "ema200": False},
            "lines": [], "alerts": []}


def load(path: Path | None = None) -> dict:
    path = Path(path or PATH)
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        data = {}
    out = json.loads(json.dumps(DEFAULTS))
    out.update({k: v for k, v in data.items() if k in DEFAULTS})
    return out


def save(data: dict, path: Path | None = None) -> dict:
    path = Path(path or PATH)
    current = load(path)
    current.update({k: v for k, v in data.items() if k in DEFAULTS})
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(current, ensure_ascii=False, indent=1), encoding="utf-8")
    return current


def add_line(price: float, symbol: str, path: Path | None = None) -> dict:
    data = load(path)
    data["lines"] = [ln for ln in data["lines"]
                     if not (ln["symbol"] == symbol and abs(ln["price"] - price) < 1e-9)]
    data["lines"].append({"symbol": symbol, "price": round(float(price), 4)})
    return save(data, path)


def clear_lines(symbol: str, path: Path | None = None) -> dict:
    data = load(path)
    data["lines"] = [ln for ln in data["lines"] if ln["symbol"] != symbol]
    return save(data, path)


def add_alert(symbol: str, price: float, direction: str, path: Path | None = None) -> dict:
    data = load(path)
    data["alerts"].append({"symbol": symbol, "price": round(float(price), 4),
                           "dir": "above" if direction == "above" else "below",
                           "fired": False})
    return save(data, path)


def check_alerts(price_by_symbol: dict, path: Path | None = None) -> list[dict]:
    """Отмечает сработавшие алерты. Возвращает список новых срабатываний."""
    data = load(path)
    fired = []
    for alert in data["alerts"]:
        price = price_by_symbol.get(alert["symbol"])
        if alert["fired"] or price is None:
            continue
        if (alert["dir"] == "above" and price >= alert["price"]) or \
           (alert["dir"] == "below" and price <= alert["price"]):
            alert["fired"] = True
            fired.append(alert)
    if fired:
        save(data, path)
    return fired


INTENTS = ROOT / "data" / "intents.json"


def add_intent(payload: dict, path: Path | None = None) -> dict:
    path = Path(path or INTENTS)
    try:
        items = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        items = []
    items.append(payload)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(items, ensure_ascii=False, indent=1), encoding="utf-8")
    return payload


def clear_intents(path: Path | None = None) -> int:
    """Cancel All: в paper нет биржевых заявок, поэтому снимаем очередь намерений."""
    path = Path(path or INTENTS)
    try:
        items = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        items = []
    path.write_text("[]", encoding="utf-8")
    return len(items)


def remove_line(symbol: str, price: float, path: Path | None = None) -> dict:
    data = load(path)
    data["lines"] = [ln for ln in data["lines"]
                     if not (ln["symbol"] == symbol and abs(ln["price"] - float(price)) < 1e-9)]
    return save(data, path)
