# -*- coding: utf-8 -*-
"""Список наблюдения бота: свой файл, чтобы правки не терялись при пересборке контейнера."""
from __future__ import annotations
import json
from pathlib import Path

from app.bot import gh

ROOT = Path(__file__).resolve().parents[2]
PATH = ROOT / "data" / "watchlist.json"
GH_PATH = "state/watchlist.json"


def _config_tickers() -> list[str]:
    try:
        cfg = json.loads((ROOT / "config" / "app.json").read_text(encoding="utf-8"))
        return [str(t) for t in cfg.get("tickers") or []]
    except (OSError, ValueError):
        return ["SBER", "GAZP", "MTSS", "LKOH", "MGNT"]


def _read_local(file: Path) -> dict | None:
    if not file.exists():
        return None
    try:
        data = json.loads(file.read_text(encoding="utf-8"))
        return {"symbols": [str(s) for s in data.get("symbols", [])], "ts": data.get("ts", 0)}
    except (OSError, ValueError):
        return None


def load(path: Path | None = None) -> list[str]:
    """Свежая копия списка: локальный кэш или репозиторий (у бесплатного хостинга диск пуст)."""
    file = Path(path or PATH)
    local = _read_local(file)
    if path is not None:
        return (local or {}).get("symbols") or _config_tickers()
    remote = gh.read(GH_PATH)
    if remote is not None:
        remote = {"symbols": [str(s) for s in remote.get("symbols", [])], "ts": remote.get("ts", 0)}
        if remote["symbols"] and (not local or float(remote["ts"] or 0) >= float(local["ts"] or 0)):
            return remote["symbols"]
    return (local or {}).get("symbols") or _config_tickers()


def save(symbols: list[str], path: Path | None = None) -> list[str]:
    file = Path(path or PATH)
    uniq = []
    for sym in symbols:
        sym = sym.strip().upper()
        if sym and sym not in uniq:
            uniq.append(sym)
    file.parent.mkdir(parents=True, exist_ok=True)
    import time as _time
    payload = {"symbols": uniq, "ts": _time.time()}
    file.write_text(json.dumps(payload, ensure_ascii=False, indent=1), encoding="utf-8")
    if path is None:
        gh.write(GH_PATH, payload, "bot: watchlist state")
    return uniq


def add(symbol: str, path: Path | None = None) -> list[str]:
    return save(load(path) + [symbol], path)


def remove(symbol: str, path: Path | None = None) -> list[str]:
    sym = symbol.strip().upper()
    return save([s for s in load(path) if s.upper() != sym], path)
