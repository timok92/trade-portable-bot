# -*- coding: utf-8 -*-
"""Быстрая paper-торговля «верх/вниз» со сроком: без денег, без брокера.

Зачем отдельно от биржевого paper-цикла: это другой формат — короткая сделка с
экспирацией (5 сек — 5 мин), где важен таймер и мгновенный результат. Реальные деньги
не участвуют: в РФ бинарные опционы нелицензированным брокерам запрещены, поэтому
здесь только симуляция, честно подписанная.

Расчёт: при открытии фиксируется цена входа, при истечении сравнивается с текущей.
Исход «выигрыш» — цена пошла в нашу сторону. Выплата условная (85 %), это параметр
симуляции, а не обещание брокера.
"""
from __future__ import annotations

import json
import time
import uuid
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
PATH = ROOT / "data" / "binary_paper.json"
PAYOUT = 0.85
MIN_SECS, MAX_SECS = 5, 3600


def _load(path: Path = PATH) -> dict:
    try:
        data = json.loads(Path(path).read_text(encoding="utf-8"))
        return data if isinstance(data, dict) else {"trades": []}
    except (OSError, json.JSONDecodeError):
        return {"trades": []}


def _save(data: dict, path: Path = PATH) -> None:
    Path(path).parent.mkdir(parents=True, exist_ok=True)
    Path(path).write_text(json.dumps(data, ensure_ascii=False, indent=1), encoding="utf-8")


def price(symbol: str) -> float | None:
    """Текущая цена: крипта — Binance, остальное — MOEX ISS. None = нет данных."""
    sym = (symbol or "").upper()
    try:
        if sym.endswith("USDT"):
            from app.data import crypto
            row = crypto.ticker(sym)
            return float(row["price"]) if row else None
        from app.data import moex_catalog
        quote = moex_catalog.quotes().get(sym) or {}
        value = quote.get("price")
        return float(value) if value else None
    except Exception:                    # noqa: BLE001 — сеть
        return None


def open_trade(symbol: str, side: str, amount: float, secs: int,
               path: Path = PATH) -> dict:
    side = "up" if str(side).lower() in ("up", "buy", "лонг", "вверх") else "down"
    secs = max(MIN_SECS, min(MAX_SECS, int(secs or 60)))
    entry = price(symbol)
    if entry is None:
        return {"ok": False, "reason": "нет цены по инструменту"}
    data = _load(path)
    row = {"id": uuid.uuid4().hex[:10], "symbol": symbol.upper(), "side": side,
           "amount": round(float(amount), 2), "secs": secs,
           "entry": entry, "opened": time.time(), "expires": time.time() + secs,
           "status": "open"}
    data["trades"].append(row)
    _save(data, path)
    return {"ok": True, "trade": row, "payout": PAYOUT}


def settle(path: Path = PATH) -> list[dict]:
    """Закрывает истёкшие сделки по текущей цене. Возвращает только что закрытые."""
    data = _load(path)
    now = time.time()
    closed = []
    for row in data["trades"]:
        if row.get("status") != "open" or now < float(row.get("expires", 0)):
            continue
        current = price(row["symbol"])
        if current is None:
            continue                      # нет данных — не выдумываем исход
        went_up = current > row["entry"]
        win = (went_up and row["side"] == "up") or (not went_up and row["side"] == "down")
        row.update({"status": "closed", "exit": current, "win": win,
                    "pnl": round(row["amount"] * (PAYOUT if win else -1), 2),
                    "closed": now})
        closed.append(row)
    if closed:
        _save(data, path)
    return closed


def list_trades(limit: int = 20, path: Path = PATH) -> list[dict]:
    settle(path)
    data = _load(path)
    rows = sorted(data["trades"], key=lambda r: r.get("opened", 0), reverse=True)
    return rows[:limit]


def stats(path: Path = PATH) -> dict:
    rows = [r for r in _load(path)["trades"] if r.get("status") == "closed"]
    wins = sum(1 for r in rows if r.get("win"))
    pnl = round(sum(float(r.get("pnl") or 0) for r in rows), 2)
    return {"n": len(rows), "wins": wins,
            "hit": round(wins / len(rows) * 100, 1) if rows else None, "pnl": pnl,
            "payout": PAYOUT}
