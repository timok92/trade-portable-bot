# -*- coding: utf-8 -*-
"""Алерты бота: уровни хранятся локально, проверяются на каждом обращении и пинге.

Облачный бот не держит таймер на каждую секунду (бесплатный план), поэтому проверка
идёт при входящем сообщении и при пинге /health (GitHub Actions, ~10 минут).
Алерт одноразовый: сработал — снят и записан в журнал.
"""
from __future__ import annotations
import json
from pathlib import Path

from app.bot import gh

ROOT = Path(__file__).resolve().parents[2]
PATH = ROOT / "data" / "bot_alerts.json"
GH_PATH = "state/alerts.json"


def _load(path: Path | None = None) -> dict:
    file = Path(path or PATH)
    if path is None:
        remote = gh.read(GH_PATH)
        if remote and remote.get("rows") is not None:
            return {"seq": int(remote.get("seq", 0)), "rows": list(remote["rows"])}
    if file.exists():
        try:
            data = json.loads(file.read_text(encoding="utf-8"))
            return {"seq": int(data.get("seq", 0)), "rows": list(data.get("rows", []))}
        except (OSError, ValueError):
            pass
    return {"seq": 0, "rows": []}


def _save(data: dict, path: Path | None = None) -> None:
    file = Path(path or PATH)
    file.parent.mkdir(parents=True, exist_ok=True)
    file.write_text(json.dumps(data, ensure_ascii=False, indent=1), encoding="utf-8")
    if path is None:
        gh.write(GH_PATH, data, "bot: alerts state")


def add(symbol: str, level: float, side: str, path: Path | None = None) -> dict:
    data = _load(path)
    data["seq"] += 1
    row = {"id": data["seq"], "symbol": symbol.strip().upper(),
           "level": float(level), "side": "above" if side == "above" else "below"}
    data["rows"].append(row)
    _save(data, path)
    return row


def rows(path: Path | None = None) -> list[dict]:
    return _load(path)["rows"]


def remove(alert_id: int, path: Path | None = None) -> bool:
    data = _load(path)
    keep = [r for r in data["rows"] if int(r["id"]) != int(alert_id)]
    found = len(keep) != len(data["rows"])
    data["rows"] = keep
    _save(data, path)
    return found


def check(quotes: dict[str, dict], path: Path | None = None) -> list[dict]:
    """Возвращает сработавшие алерты и снимает их."""
    data = _load(path)
    fired, keep = [], []
    for row in data["rows"]:
        price = (quotes.get(row["symbol"]) or {}).get("price")
        if price is None:
            keep.append(row)
            continue
        hit = price >= row["level"] if row["side"] == "above" else price <= row["level"]
        if hit:
            fired.append({**row, "price": price})
        else:
            keep.append(row)
    if fired:
        data["rows"] = keep
        _save(data, path)
    return fired


def text_for(row: dict) -> str:
    arrow = "выше" if row["side"] == "above" else "ниже"
    return (f"🔔 <b>{row['symbol']}</b> {arrow} {row['level']:,.2f} ₽ — "
            f"сейчас {row['price']:,.2f} ₽").replace(",", " ")
