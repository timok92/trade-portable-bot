# -*- coding: utf-8 -*-
"""Protections: один стейт-трекер для бэктеста и live (freqtrade-совместимый набор).

Счёт идёт по «шагам» (в бэктесте — индекс бара, в paper/live — тот же индекс бара),
поэтому логика защит не дублируется между конвейерами. Гейт решения — `risk.evaluate`,
сюда он ходит за снимком (`snapshot`), а не считает защиты сам.
"""
from __future__ import annotations

DEFAULTS = {
    "stop_limit": 3,            # StoplossGuard: сколько стопов
    "only_per_pair": True,      # ...считать по паре (5 тикеров не валят весь портфель)
    "stop_window": 50,          # ...в каком окне (баров), общее по всем парам
    "pause_bars": 20,           # пауза новых входов после срабатывания
    "cooldown_bars": 1,         # CooldownPeriod: баров после выхода по паре
    "max_drawdown_pct": 10.0,   # MaxDrawdown по equity (не по R-мультипликаторам)
    "low_profit_min_trades": 20,  # LowProfitPairs: сколько сделок нужно для вердикта
    "low_profit_pct": 0.0,      # ...и порог накопленного результата пары, %
}


class Protections:
    """Стейт защит. Все методы дешёвые: O(стопов в окне)."""

    def __init__(self, **overrides) -> None:
        self.p = dict(DEFAULTS)
        self.p.update({k: v for k, v in overrides.items() if v is not None})
        self.stops: dict[str, list[int]] = {}
        self.cooldown_until: dict[str, int] = {}
        self.locked: dict[str, str] = {}
        # ключ — тикер (пауза своего StoplossGuard) или "" (глобальная пауза MaxDrawdown)
        self.paused: dict[str, int] = {}
        self.pause_reason: dict[str, str] = {}
        self.equity = 0.0
        self.equity_peak = 0.0
        self.pnl_pct: dict[str, float] = {}
        self.trades: dict[str, int] = {}
        # hits — сколько сигналов заблокировано; fired — сколько раз защита включилась
        self.hits = {"StoplossGuard": 0, "CooldownPeriod": 0,
                     "LowProfitPairs": 0, "MaxDrawdown": 0}
        self.fired = dict(self.hits)

    # --- учёт -------------------------------------------------------------
    def stops_in_window(self, step: int, ticker: str | None = None) -> int:
        edge = step - int(self.p["stop_window"])
        lists = ([self.stops.get(ticker, [])] if (ticker and self.p["only_per_pair"])
                 else self.stops.values())
        return sum(1 for lst in lists for s in lst if s >= edge)

    def drawdown_pct(self) -> float:
        if self.equity_peak <= 0:
            return 0.0
        return max(0.0, (self.equity_peak - self.equity) / self.equity_peak * 100.0)

    def on_fill(self, ticker: str, outcome: int, step: int, pnl_pct: float = 0.0,
                equity: float | None = None) -> list[str]:
        """Закрытие сделки. Возвращает список сработавших защит (для журнала)."""
        fired: list[str] = []
        self.trades[ticker] = self.trades.get(ticker, 0) + 1
        self.pnl_pct[ticker] = round(self.pnl_pct.get(ticker, 0.0) + float(pnl_pct), 6)
        if equity is not None:
            self.equity = float(equity)
            self.equity_peak = max(self.equity_peak, self.equity)
            if self.drawdown_pct() >= float(self.p["max_drawdown_pct"]):
                self._pause(step, "MaxDrawdown", "")
                self.fired["MaxDrawdown"] += 1
                fired.append("MaxDrawdown")
        if outcome == 0:
            self.stops.setdefault(ticker, []).append(step)
            if self.stops_in_window(step, ticker) >= int(self.p["stop_limit"]):
                self._pause(step, "StoplossGuard", ticker if self.p["only_per_pair"] else "")
                self.stops = {k: [] for k in self.stops}
                self.fired["StoplossGuard"] += 1
                fired.append("StoplossGuard")
        self.cooldown_until[ticker] = step          # шаг выхода; окно считается в allow()
        if (self.trades[ticker] >= int(self.p["low_profit_min_trades"])
                and self.pnl_pct[ticker] < float(self.p["low_profit_pct"])):
            self.locked[ticker] = "LowProfitPairs"
            fired.append("LowProfitPairs")
        return fired

    def _cooling(self, ticker: str, step: int) -> bool:
        """CooldownPeriod: блокируются `cooldown_bars` баров СРАЗУ после выхода."""
        exit_step = self.cooldown_until.get(ticker)
        return exit_step is not None and step - exit_step <= int(self.p["cooldown_bars"])

    def _pause(self, step: int, reason: str, key: str) -> None:
        """Продлевает паузу и запоминает её причину: вердикт должен называть виновника."""
        edge = step + int(self.p["pause_bars"])
        if edge >= self.paused.get(key, -1):
            self.paused[key], self.pause_reason[key] = edge, reason

    # --- гейт -------------------------------------------------------------
    def allow(self, ticker: str, step: int) -> tuple[bool, str]:
        """Пускает ли защита кандидата. Вызывать только на реальном сигнале:
        счётчики `hits` считают именно заблокированные сигналы, не бары."""
        for key in (ticker, ""):
            if step < self.paused.get(key, -1):
                name = self.pause_reason.get(key) or "StoplossGuard"
                self.hits[name] += 1
                return False, name
        if ticker in self.locked:
            self.hits["LowProfitPairs"] += 1
            return False, "LowProfitPairs"
        if self._cooling(ticker, step):
            self.hits["CooldownPeriod"] += 1
            return False, "CooldownPeriod"
        return True, ""

    def snapshot(self, step: int, ticker: str | None = None) -> dict:
        """Поля для risk.evaluate: он остаётся единственной точкой вердикта."""
        return {"stops_in_window": self.stops_in_window(step, ticker),
                "cooldown": bool(ticker) and self._cooling(ticker, step),
                "pair_locked": bool(ticker) and ticker in self.locked,
                "protections_paused": any(step < self.paused.get(k, -1)
                                          for k in (ticker or "", "")),
                "drawdown_pct": round(self.drawdown_pct(), 3)}

    # --- сохранение состояния (между циклами live/paper) --------------------
    def to_dict(self) -> dict:
        return {"p": self.p, "stops": self.stops, "cooldown_until": self.cooldown_until,
                "locked": self.locked, "paused": self.paused,
                "pause_reason": self.pause_reason, "equity": self.equity,
                "equity_peak": self.equity_peak, "pnl_pct": self.pnl_pct,
                "trades": self.trades, "hits": self.hits, "fired": self.fired}

    @classmethod
    def from_dict(cls, data: dict | None) -> "Protections":
        guard = cls()
        if not data:
            return guard
        guard.p.update(data.get("p") or {})
        for field in ("stops", "cooldown_until", "locked", "paused", "pause_reason",
                      "pnl_pct", "trades", "hits", "fired"):
            setattr(guard, field, dict(data.get(field) or {}))
        guard.equity = float(data.get("equity") or 0.0)
        guard.equity_peak = float(data.get("equity_peak") or 0.0)
        return guard

    def report(self) -> dict:
        return {"trades": sum(self.trades.values()), "hits": dict(self.hits),
                "fired": dict(self.fired),
                "locked": sorted(self.locked), "drawdown_pct": round(self.drawdown_pct(), 3),
                "paused_until": dict(self.paused)}
