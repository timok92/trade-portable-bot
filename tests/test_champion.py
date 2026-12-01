# -*- coding: utf-8 -*-
"""Champion/challenger: парная разница, порог сделок, три исхода вердикта."""
from __future__ import annotations
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from app.core.champion import Duel


def feed(duel: Duel, pairs):
    for a, b in pairs:
        duel.observe(a, b)


def test_insufficient_trades_is_not_a_verdict():
    d = Duel("a", "b", min_trades=30)
    feed(d, [(0.0, 1.0)] * 10)
    v = d.verdict()
    assert v["code"] == "insufficient" and "мало данных" in v["verdict"]


def test_constant_edge_promotes_challenger():
    d = Duel("a", "b", min_trades=30)
    feed(d, [(-0.2, 0.3)] * 40)
    v = d.verdict()
    assert v["code"] == "promote" and v["ci_low"] > 0 and v["diff"] == 0.5


def test_worse_challenger_keeps_champion():
    d = Duel("a", "b", min_trades=30)
    feed(d, [(0.3, -0.2)] * 40)
    assert d.verdict()["code"] == "keep"


def test_noise_is_inconclusive():
    d = Duel("a", "b", min_trades=30)
    feed(d, [(0.0, 0.5), (0.0, -0.5)] * 20)
    v = d.verdict()
    assert v["code"] == "inconclusive" and v["n"] == 40
    assert v["ci_low"] < 0 < v["ci_high"]


def test_duel_roundtrip_keeps_rows():
    d = Duel("a", "b", min_trades=30)
    feed(d, [(-0.2, 0.3)] * 40)
    again = Duel.from_dict(d.to_dict())
    assert again.stats()["n"] == 40 and again.verdict()["code"] == "promote"


def test_stats_on_empty_duel_are_zeros():
    s = Duel("a", "b").stats()
    assert s["n"] == 0 and s["diff"] == 0.0 and s["se"] == 0.0
