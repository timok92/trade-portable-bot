# -*- coding: utf-8 -*-
"""Интерфейс бота по образцу бота заявок: меню, карточки, алерты."""
from __future__ import annotations
import json
from pathlib import Path

from app.bot import alerts, handlers, ui, watch


def upd(text: str) -> dict:
    return {"update_id": 1, "message": {"chat": {"id": 1}, "text": text}}


def base_dir(tmp_path: Path) -> Path:
    (tmp_path / "config").mkdir(parents=True, exist_ok=True)
    (tmp_path / "config" / "app.json").write_text(
        json.dumps({"version": "t", "ports": {"ui": 8791}, "tickers": ["SBER"]}), encoding="utf-8")
    return tmp_path


def test_every_menu_button_has_a_handler():
    labels = [b["text"] for row in ui.main_kb()["keyboard"] for b in row]
    assert len(labels) == 8
    assert all(label in handlers.BUTTONS for label in labels), "мёртвая кнопка в меню"


def test_menu_button_returns_text_and_keyboard(tmp_path):
    base = base_dir(tmp_path)
    for label in handlers.BUTTONS:
        reply = handlers.handle(upd(label), root=base)
        assert isinstance(reply, dict) and reply["text"] and reply["markup"], label


def test_quote_card_shows_unit_price():
    item = {"symbol": "SBER", "name": "Сбербанк", "market": "stock", "lot": 10}
    card = ui.quote_card(item, {"price": 318.45, "change": 0.84})
    assert "1 шт" in card and "318.45" in card.replace("\u00a0", " ")


def test_alert_lifecycle(tmp_path):
    path = tmp_path / "bot_alerts.json"
    row = alerts.add("SBER", 300, "above", path)
    assert alerts.rows(path)[0]["id"] == row["id"]
    assert alerts.check({"SBER": {"price": 299}}, path) == []
    fired = alerts.check({"SBER": {"price": 301}}, path)
    assert fired and not alerts.rows(path), "сработавший алерт должен сниматься"
    assert "SBER" in alerts.text_for(fired[0])


def test_watchlist_roundtrip(tmp_path):
    path = tmp_path / "watchlist.json"
    watch.add("GAZP", path)
    assert "GAZP" in watch.load(path)
    watch.remove("GAZP", path)
    assert "GAZP" not in watch.load(path)


def test_real_capital_is_manual_and_paper_untouched(tmp_path, monkeypatch):
    """Реальный капитал пишется только вручную и не смешивается с тестовым."""
    from app.core import accounts
    store = {"paper": {"balance": None, "note": "движок"},
             "real": {"balance": 0, "currency": "RUB", "connected": False, "note": ""}}
    monkeypatch.setattr(accounts, "load", lambda path=None: json.loads(json.dumps(store)))
    monkeypatch.setattr(accounts, "save", lambda data, path=None: store.update(data) or store)
    base = base_dir(tmp_path)
    (base / "data").mkdir(exist_ok=True)
    reply = handlers.handle(upd("/real 150000"), root=base)
    assert "150" in reply["text"]
    assert store["real"]["balance"] == 150000
    assert store["paper"]["balance"] is None, "тестовый капитал не должен меняться"


def test_state_merge_prefers_newer_copy(tmp_path, monkeypatch):
    """Локальный кэш и репозиторий не спорят: побеждает более свежая копия."""
    from app.bot import alerts
    monkeypatch.setattr(alerts.gh, "read", lambda path: {"seq": 2, "rows": [{"id": 2, "symbol": "OLD", "level": 1, "side": "above"}], "ts": 100})
    assert alerts.rows() == [{"id": 2, "symbol": "OLD", "level": 1, "side": "above"}]
    monkeypatch.setattr(alerts.gh, "read", lambda path: {"seq": 1, "rows": [], "ts": 100})
    monkeypatch.setattr(alerts, "PATH", tmp_path / "alerts.json")
    (tmp_path / "alerts.json").write_text(json.dumps({"seq": 3, "ts": 200,
                                                      "rows": [{"id": 3, "symbol": "NEW", "level": 5, "side": "below"}]}),
                                          encoding="utf-8")
    assert alerts.rows()[0]["symbol"] == "NEW"
