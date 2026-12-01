# -*- coding: utf-8 -*-
"""Состояния торговли: ACTIVE -> REDUCING -> HALTED."""
from __future__ import annotations
from enum import Enum


class TradingState(str, Enum):
    ACTIVE = "ACTIVE"
    REDUCING = "REDUCING"
    HALTED = "HALTED"


class StateGuard:
    def __init__(self) -> None:
        self.state = TradingState.ACTIVE
        self.reason = ""

    def halt(self, reason: str) -> None:
        self.state = TradingState.HALTED
        self.reason = reason

    def reduce(self) -> None:
        if self.state != TradingState.HALTED:
            self.state = TradingState.REDUCING

    def activate(self) -> None:
        self.state = TradingState.ACTIVE
        self.reason = ""

    def can_submit(self, reduce_only: bool = False) -> bool:
        if self.state == TradingState.ACTIVE:
            return True
        if self.state == TradingState.REDUCING:
            return reduce_only
        return False
