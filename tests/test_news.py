# -*- coding: utf-8 -*-
"""Новости и RAG: дедуп по ссылке, разбор RSS/Atom, ранжирование BM25."""
from __future__ import annotations
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from app.data import news
from app.llm.rag import BM25, search, tokenize

RSS = """<?xml version="1.0" encoding="utf-8"?><rss><channel>
<item><title>Сбербанк повысил ставку по вкладам</title><link>https://example.org/1</link>
<description>Банк сообщил о росте ставок.</description><pubDate>Mon, 01 Dec 2026 10:00:00 +0300</pubDate></item>
<item><title>Газпром отчитался за квартал</title><link>https://example.org/2</link>
<description>Выручка выросла.</description><pubDate>Tue, 02 Dec 2026 11:30:00 +0300</pubDate></item>
</channel></rss>""".encode("utf-8")

ATOM = """<?xml version="1.0" encoding="utf-8"?>
<feed xmlns="http://www.w3.org/2005/Atom"><entry>
<title>Лукойл: дивиденды утверждены</title>
<link href="https://example.org/3"/>
<summary>Собрание акционеров утвердило выплату.</summary>
<updated>2026-12-02T09:00:00Z</updated></entry></feed>""".encode("utf-8")


def test_parse_rss_and_atom():
    rss = news.parse(RSS, "тест")
    assert len(rss) == 2 and rss[0]["url"].endswith("/1")
    assert rss[0]["ts"].startswith("2026-12-01")
    atom = news.parse(ATOM, "тест")
    assert atom and atom[0]["url"].endswith("/3") and atom[0]["title"].startswith("Лукойл")


def test_store_dedups_by_url(tmp_path):
    db = tmp_path / "news.db"
    items = news.parse(RSS, "тест")
    first = news.store(items, db)
    second = news.store(items, db)
    assert first["added"] == 2 and second["added"] == 0
    assert news.count(db) == 2


def test_bm25_finds_relevant_doc_first():
    docs = [{"title": "Ставка по вкладам выросла", "body": "Сбербанк"},
            {"title": "Погода в Москве", "body": "снег"},
            {"title": "Дивиденды Лукойла", "body": "акционеры"}]
    hits = BM25(docs).search("дивиденды лукойл")
    assert hits and hits[0]["title"].startswith("Дивиденды")
    assert all("snow" not in h["title"] for h in hits)


def test_tokenize_normalizes_yo_and_drops_stopwords():
    # «ё»→«е», стоп-слова выброшены, окончания срезаны (ставка → ставк)
    assert tokenize("Ещё и Ставка Ёлка") == ["еще", "ставк", "елк"]


def test_morphology_matches_inflected_forms():
    docs = [{"title": "Решение по дивидендам", "body": "выплата"},
            {"title": "Погода", "body": "снег"}]
    hits = BM25(docs).search("дивидендной политики")
    assert hits and hits[0]["title"].startswith("Решение")


def test_search_empty_db_is_empty_list(tmp_path):
    assert search("сбербанк", path=tmp_path / "empty.db") == []


def test_store_orders_by_ts(tmp_path):
    db = tmp_path / "news.db"
    news.store(news.parse(RSS, "тест") + news.parse(ATOM, "тест"), db)
    rows = news.latest(10, db)
    assert rows[0]["ts"] >= rows[1]["ts"]
