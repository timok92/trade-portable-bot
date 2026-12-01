# -*- coding: utf-8 -*-
"""Идемпотентность ордеров и дедупликация филлов."""
from __future__ import annotations


def client_order_id(instance: str, symbol: str, ts: int, seq: int) -> str:
    return f"{instance[:6]}-{symbol}-{ts}-{seq}"[:36]


class OrderBook:
    def __init__(self) -> None:
        self.orders: dict[str, dict] = {}
        self.fills: set[tuple[str, str]] = set()

    def submit(self, cid: str, payload: dict) -> dict:
        if cid in self.orders:
            return {"status": "duplicate", "cid": cid}
        self.orders[cid] = payload
        return {"status": "accepted", "cid": cid}

    def apply_fill(self, cid: str, trade_id: str, qty: float, price: float) -> dict:
        key = (cid, trade_id)
        if key in self.fills:
            return {"status": "duplicate"}
        self.fills.add(key)
        return {"status": "applied", "qty": qty, "price": price}
