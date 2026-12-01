# -*- coding: utf-8 -*-
"""Контракт свечей v1: проверка без pandas (список словарей)."""
from __future__ import annotations
from datetime import datetime, timezone

COLUMNS = ["date", "ticker", "figi", "source", "open", "high", "low", "close", "volume"]
OPTIONAL = ["turnover"]
NUMERIC = ("open", "high", "low", "close", "volume")


class ContractError(ValueError):
    pass


def enforce(rows: list[dict], ctx: str = "") -> list[dict]:
    if not rows:
        raise ContractError(f"{ctx}: пусто")
    out = []
    for i, row in enumerate(rows):
        missing = [c for c in COLUMNS if c not in row]
        if missing:
            raise ContractError(f"{ctx}[{i}]: нет колонок {missing}")
        dt = row["date"]
        if isinstance(dt, str):
            dt = datetime.fromisoformat(dt.replace("Z", "+00:00"))
        if dt.tzinfo is None:
            dt = dt.replace(tzinfo=timezone.utc)
        dt = dt.astimezone(timezone.utc)
        item = {k: row[k] for k in COLUMNS if k != "date"}
        item["date"] = dt
        for col in NUMERIC:
            try:
                item[col] = float(item[col])
            except (TypeError, ValueError) as exc:
                raise ContractError(f"{ctx}[{i}]: {col} не число") from exc
        if item["low"] > item["high"]:
            raise ContractError(f"{ctx}[{i}]: low > high")
        if item["volume"] < 0:
            raise ContractError(f"{ctx}[{i}]: volume < 0")
        item["turnover"] = row.get("turnover")
        out.append(item)
    out.sort(key=lambda r: r["date"])
    return out


def turnover_rub(row: dict) -> float | None:
    """Оборот: из источника, иначе (h+l+c)/3 * volume (ТЗ 3.2)."""
    if row.get("turnover") is not None:
        return float(row["turnover"])
    return round((row["high"] + row["low"] + row["close"]) / 3 * row["volume"], 2)
