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


def load(path: Path | None = None) -> list[str]:
    file = Path(path or PATH)
    if path is None:
        remote = gh.read(GH_PATH)
        if remote and remote.get("symbols"):
            return [str(s) for s in remote["symbols"]]
    if file.exists():
        try:
            return [str(s) for s in json.loads(file.read_text(encoding="utf-8")).get("symbols", [])]
        except (OSError, ValueError):
            pass
    return _config_tickers()


def save(symbols: list[str], path: Path | None = None) -> list[str]:
    file = Path(path or PATH)
    uniq = []
    for sym in symbols:
        sym = sym.strip().upper()
        if sym and sym not in uniq:
            uniq.append(sym)
    file.parent.mkdir(parents=True, exist_ok=True)
    file.write_text(json.dumps({"symbols": uniq}, ensure_ascii=False, indent=1), encoding="utf-8")
    if path is None:
        gh.write(GH_PATH, {"symbols": uniq}, "bot: watchlist state")
    return uniq


def add(symbol: str, path: Path | None = None) -> list[str]:
    return save(load(path) + [symbol], path)


def remove(symbol: str, path: Path | None = None) -> list[str]:
    sym = symbol.strip().upper()
    return save([s for s in load(path) if s.upper() != sym], path)
