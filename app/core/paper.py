# -*- coding: utf-8 -*-
"""Paper-луп: открытие, резолв по цене, журнал. Нет цены — позиция ждёт."""
from __future__ import annotations
from datetime import datetime, timezone


class PaperBroker:
    def __init__(self) -> None:
        self.positions: list[dict] = []
        self.journal: list[dict] = []
        self.seq = 0

    def open(self, ticker: str, entry: float, stop: float, target: float,
             horizon: str, p: float) -> dict:
        self.seq += 1
        pos = {"id": f"p{self.seq:04d}", "ticker": ticker, "entry": entry, "stop": stop,
               "target": target, "horizon": horizon, "p": p, "status": "open",
               "opened": datetime.now(timezone.utc).isoformat(timespec="seconds")}
        self.positions.append(pos)
        return pos

    def resolve(self, pos: dict, price: float | None) -> dict:
        if pos["status"] != "open":
            return {"status": "already", "id": pos["id"]}
        if price is None:
            return {"status": "wait", "id": pos["id"], "reason": "нет цены"}
        outcome = 1 if price >= pos["target"] else 0
        pos["status"] = "closed"
        pos["exit"] = price
        pos["outcome"] = outcome
        rec = {"id": pos["id"], "ticker": pos["ticker"], "horizon": pos["horizon"],
               "p": pos["p"], "outcome": outcome, "entry": pos["entry"], "exit": price}
        self.journal.append(rec)
        return {"status": "closed", "outcome": outcome, "id": pos["id"]}

    def to_dict(self) -> dict:
        return {"positions": self.positions, "journal": self.journal, "seq": self.seq}

    @classmethod
    def from_dict(cls, data: dict | None) -> "PaperBroker":
        broker = cls()
        if data:
            broker.positions = list(data.get("positions") or [])
            broker.journal = list(data.get("journal") or [])
            broker.seq = int(data.get("seq") or 0)
        return broker

    def resolve_all(self, price_fn) -> dict:
        closed = waited = 0
        for pos in self.positions:
            if pos["status"] != "open":
                continue
            res = self.resolve(pos, price_fn(pos["ticker"]))
            if res["status"] == "closed":
                closed += 1
            elif res["status"] == "wait":
                waited += 1
        return {"closed": closed, "waiting": waited,
                "open": sum(1 for p in self.positions if p["status"] == "open")}
