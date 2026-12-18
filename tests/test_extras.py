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


def test_news_topics_match_market_titles():
    from app.data.topics import TOPICS, normalize
    titles = {
        "stocks": "Акционеры «Газпрома» получат дивиденды",
        "fx": "ЦБ поднял официальный курс доллара",
        "crypto": "Курс биткойна обновил минимум",
        "macro": "Минфин сократит покупки валюты из-за инфляции",
    }
    for topic, title in titles.items():
        text = normalize(title)
        assert any(k in text for k in TOPICS[topic]), f"тема {topic} не находит свой заголовок"
    junk = normalize("Термобумага подорожала, хоккейный «Нефтехимик» выиграл")
    assert not any(k in junk for k in TOPICS["stocks"]), "«термобумага» не должна попадать в акции"
    assert not any(k in junk for k in TOPICS["macro"]), "«Нефтехимик» не должен попадать в макро"


def test_tinvest_token_loader_priority(tmp_path, monkeypatch):
    """Токен: окружение → keys/tinvest.env проекта → глобальное хранилище."""
    from app.data import tinvest
    monkeypatch.delenv("TINVEST_TOKEN", raising=False)
    proj = tmp_path / "keys" / "tinvest.env"
    proj.parent.mkdir(parents=True)
    proj.write_text("TINVEST_TOKEN=t.file_token\n", encoding="utf-8")
    monkeypatch.setattr(tinvest, "KEYS_PROJ", proj)
    assert tinvest.token() == "t.file_token"
    monkeypatch.setenv("TINVEST_TOKEN", "t.env_token")
    assert tinvest.token() == "t.env_token", "переменная окружения приоритетнее файла"
