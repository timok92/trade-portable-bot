# -*- coding: utf-8 -*-
"""Сторож: без админа, только диагностика и подъём; новости обновляются по возрасту."""
from __future__ import annotations
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from tools import watchdog as wd


def test_closed_port_is_detected():
    assert wd.port_open(1, timeout=0.2) is False


def test_news_stale_when_db_empty(monkeypatch):
    monkeypatch.setattr("app.data.news.latest", lambda *a, **k: [])
    assert wd.news_stale() is True


def test_news_fresh_when_just_fetched(monkeypatch):
    from datetime import datetime, timezone
    now = datetime.now(timezone.utc).isoformat(timespec="seconds")
    monkeypatch.setattr("app.data.news.latest", lambda *a, **k: [{"ts": now}])
    assert wd.news_stale() is False


def test_check_once_reports_bot_and_ui():
    events = wd.check_once(fix=False)
    text = " · ".join(events)
    assert "бот:" in text and "панель:" in text and "мозг:" in text
