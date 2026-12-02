# -*- coding: utf-8 -*-
"""CLV и движение линии: чистые функции без сети."""
from pathlib import Path

from app.bet import clv, movement


def test_find_line_matches_teams():
    rows = [{"home": "Man United", "away": "Fulham", "h": 1.6, "d": 4.2, "a": 5.25}]
    assert clv.find_line("Man United — Fulham", rows) is rows[0]
    assert clv.find_line("Парма — Фиорентина", rows) is None


def test_movement_detects_threshold(tmp_path):
    snap = tmp_path / "s.json"
    assert movement.observe([{"home": "A", "away": "B", "odds": [2.0, 3.0, 4.0]}], path=snap) == []
    moves = movement.observe([{"home": "A", "away": "B", "odds": [1.8, 3.1, 4.5]}], path=snap)
    outcomes = {m["outcome"]: m["pct"] for m in moves}
    assert outcomes["1"] == -10.0 and outcomes["2"] == 12.5
    assert "X" not in outcomes, "изменение 3.3 % ниже порога 4 %"


def test_movement_custom_threshold(tmp_path):
    snap = tmp_path / "s.json"
    movement.observe([{"home": "A", "away": "B", "odds": [2.0]}], path=snap)
    moves = movement.observe([{"home": "A", "away": "B", "odds": [1.9]}], path=snap, threshold=1.0)
    assert moves and moves[0]["pct"] < 0
