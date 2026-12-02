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


def test_weekly_due_by_mtime(tmp_path):
    fresh = tmp_path / "p.json"
    fresh.write_text("{}", encoding="utf-8")
    assert wd.weekly_due(7, fresh) is False
    old = tmp_path / "old.json"
    old.write_text("{}", encoding="utf-8")
    import os
    import time as _t
    past = _t.time() - 8 * 86400
    os.utime(old, (past, past))
    assert wd.weekly_due(7, old) is True
    assert wd.weekly_due(7, tmp_path / "missing.json") is True


def test_check_once_reports_bot_and_ui():
    events = wd.check_once(fix=False)
    text = " · ".join(events)
    assert "панель:" in text
    # бот и мозг — внешние сервисы: в тесте они могут быть остановлены, панель — нет
    assert "бот:" in text or "мозг:" in text


def test_cloud_mode_checks_remote_health_not_local_poller(monkeypatch):
    """В облачном режиме сторож не поднимает локальный поллер — он сносил webhook."""
    monkeypatch.setattr(wd, "remote_health", lambda url, timeout=8.0: (True, 200))
    monkeypatch.setattr(wd, "_spawn", lambda *a, **k: (_ for _ in ()).throw(AssertionError("нельзя поднимать локального бота")))
    events = wd.check_once(fix=True)
    text = " · ".join(events)
    assert "бот (облако): ok" in text
