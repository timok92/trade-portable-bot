# -*- coding: utf-8 -*-
"""Закладки, копирование paper-сделок и уведомления — без сети."""
from pathlib import Path

from app.ui import extras


def test_bookmarks_add_replace_remove(tmp_path, monkeypatch):
    path = tmp_path / "b.json"
    extras.add_bookmark("Сбер", "/asset?symbol=SBER", "дивиденды", path=path)
    extras.add_bookmark("Сбер", "/asset?symbol=SBER", "обновил", path=path)
    rows = extras.bookmarks(path)
    assert len(rows) == 1 and rows[0]["note"] == "обновил", "одинаковый url не дублируется"
    assert extras.remove_bookmark("/asset?symbol=SBER", path=path) is True
    assert extras.bookmarks(path) == []


def test_copy_sync_dedupes_and_applies_multiplier(tmp_path, monkeypatch):
    path = tmp_path / "c.json"
    journal = [{"id": 1, "ticker": "SBER", "pnl_pct": 2.0},
               {"id": 2, "ticker": "GAZP", "pnl_pct": -1.0}]
    monkeypatch.setattr(extras, "_load", lambda p, d: {"journal": journal}
                        if str(p).endswith("state.json") else {"items": []})
    data = extras.copy_sync(path=path, multiplier=2.0)
    assert len(data["copied"]) == 2
    assert data["copied"][0]["pnl_pct"] == 4.0, "множитель ×2"
    again = extras.copy_sync(path=path, multiplier=2.0)
    assert len(again["copied"]) == 2, "повторная синхронизация не дублирует"
    import json
    saved = json.loads(Path(path).read_text(encoding="utf-8"))
    assert len(saved["copied"]) == 2 and saved["multiplier"] == 2.0
