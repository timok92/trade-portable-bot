# -*- coding: utf-8 -*-
"""Детекторы дрейфа: ложных тревог на стабильном потоке нет, сдвиг ловится, состояние живёт."""
from __future__ import annotations
import random
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from app.features.drift import ADWIN, EDDM, DriftEnsemble, PageHinkley


def shifted(seed: int = 1, stable: int = 80, bad: int = 60):
    rnd = random.Random(seed)
    return [rnd.choice([0, 1]) for _ in range(stable)] + [1] * bad


def test_page_hinkley_detects_shift():
    det = PageHinkley()
    fires = [i for i, x in enumerate(shifted()) if det.update(x)]
    assert fires and min(fires) < 80 + 40          # сработало уже внутри сдвига


def test_page_hinkley_quiet_on_stable():
    # 3 % на 400 наблюдений по замерам — единичные срабатывания допустимы, но не лес
    fired = 0
    for seed in range(20):
        rnd = random.Random(seed)
        det = PageHinkley()
        fired += any(det.update(rnd.choice([0, 1])) for _ in range(400))
    assert fired <= 2


def test_adwin_shrinks_window_on_cut():
    det = ADWIN()
    for x in shifted():
        det.update(x)
    assert det.cuts >= 1 and len(det.window) <= 100


def test_eddm_needs_errors_in_a_row():
    det = EDDM()
    assert not any(det.update(0) for _ in range(50))     # одни победы — убытков нет, расстояний нет
    fires = [det.update(1) for _ in range(40)]
    assert any(fires)


def test_ensemble_returns_drift_once_with_cooldown():
    ens = DriftEnsemble()
    fires = []
    for i, x in enumerate(shifted()):
        res = ens.update(x, now="2026-12-02T10:00:00+00:00")
        if res["drift"]:
            fires.append((i, res["votes"]))
    assert fires, "сдвиг должен быть замечен ансамблем"
    assert len({i for i, _ in fires}) == len(fires)      # каждый шаг — не больше одной тревоги
    assert ens.alarms == len(fires) and ens.detected_at


def test_ensemble_is_quiet_on_stable_stream():
    rnd = random.Random(11)
    ens = DriftEnsemble()
    assert not any(ens.update(rnd.choice([0, 1]))["drift"] for _ in range(300))
    assert ens.alarms == 0


def test_ensemble_roundtrip_keeps_counters():
    ens = DriftEnsemble()
    for x in shifted():
        ens.update(x)
    again = DriftEnsemble.from_dict(ens.to_dict())
    assert again.seen == ens.seen and again.alarms == ens.alarms
    assert again.detectors["page_hinkley"].n == ens.detectors["page_hinkley"].n
