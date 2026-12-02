# -*- coding: utf-8 -*-
"""Недельный отчёт: собирается из файлов, отсутствие данных не превращается в ноль."""
from __future__ import annotations
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from tools import weekly


def test_summary_without_files_is_honest(tmp_path):
    text = weekly.summary_text(tmp_path)
    assert "защиты: отчёта нет" in text
    assert "A/B: отчёта нет" in text
    assert "цикл: состояния нет" in text


def test_summary_reads_real_numbers(tmp_path):
    data = tmp_path / "data"
    data.mkdir()
    (data / "protections.json").write_text(json.dumps({
        "ts": "2026-12-02T10:00:00+00:00",
        "runs": {"breakout": {"expectancy_R": -0.7,
                              "protections": {"hits": {"StoplossGuard": 17,
                                                       "CooldownPeriod": 82}}}}}), encoding="utf-8")
    (data / "duel.json").write_text(json.dumps({
        "runs": {"breakout": {"verdict": "разницы не доказано", "diff": -0.047}}}), encoding="utf-8")
    (data / "state.json").write_text(json.dumps({
        "equity": 100000, "positions": [], "drawdown_pct": 0.0,
        "drift_report": {"seen": 40, "alarms": 1}}), encoding="utf-8")
    text = weekly.summary_text(tmp_path)
    assert "стоп-серия 17" in text and "-0.7" in text
    assert "разницы не доказано" in text
    assert "дрейф: наблюдений 40, тревог 1" in text


def test_send_without_bot_config_is_false(monkeypatch):
    monkeypatch.setattr("app.bot.env.token", lambda *a, **k: "")
    monkeypatch.setattr("app.bot.env.allowed_ids", lambda *a, **k: set())
    assert weekly.send("текст") is False
