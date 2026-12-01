from app.memory.calibration import (apply_factor, brier, by_horizon, ece,
                                    knowledge_factor, should_rollback)


def test_brier_ece():
    assert brier([(0.5, 1), (0.5, 0)]) == 0.25
    assert ece([(0.5, 1), (0.5, 0)]) == 0.0


def test_knowledge_factor():
    assert knowledge_factor([(0.9, 1)]) == 1.0
    good = [(0.8, 1)] * 12
    assert knowledge_factor(good) > 1.0
    bad = [(0.8, 0)] * 12
    assert knowledge_factor(bad) < 1.0
    assert 0.2 <= knowledge_factor(bad) <= 1.2


def test_apply_and_rollback():
    assert apply_factor(0.8, 0.5) == 0.65
    assert should_rollback(0.20, 0.23)
    assert not should_rollback(0.20, 0.21)


def test_by_horizon():
    entries = [{"horizon": "1d", "p": 0.6, "outcome": 1},
               {"horizon": "1w", "p": 0.5, "outcome": 0},
               {"horizon": "1d", "p": 0.7, "outcome": 1}]
    out = by_horizon(entries)
    assert len(out["1d"]) == 2 and len(out["1w"]) == 1
