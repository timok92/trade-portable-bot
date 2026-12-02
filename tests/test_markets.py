# -*- coding: utf-8 -*-
"""Публичные рынки: разбор ответа и честный N/A, когда цены нет."""
from __future__ import annotations
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from app.bet import markets


def test_fetch_parses_prices(monkeypatch):
    payload = [
        {"question": "A?", "outcomePrices": json.dumps(["0.62", "0.38"]),
         "volume": 1000, "slug": "a"},
        {"question": "B?", "outcomePrices": None, "volume": 5, "slug": "b"},
    ]
    monkeypatch.setattr(markets, "_get", lambda *a, **k: payload)
    rows = markets.fetch(2)
    assert rows[0]["yes"] == 0.62 and rows[1]["yes"] is None
    assert rows[1]["question"] == "B?"


def test_fetch_limits_rows(monkeypatch):
    monkeypatch.setattr(markets, "_get", lambda *a, **k: [{"question": str(i)} for i in range(9)])
    assert len(markets.fetch(3)) == 3
