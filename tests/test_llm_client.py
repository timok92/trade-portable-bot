# -*- coding: utf-8 -*-
"""LLM-клиент: разбор think-блоков, промпты не дают советов, ошибки мозга не глотаются."""
from __future__ import annotations
import io
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from app.llm import client


def test_strip_think_block():
    raw = "<think>\nрассуждаю\n</think>\nОтвет по делу."
    assert client.strip_think(raw) == "Ответ по делу."
    assert client.strip_think("без блока") == "без блока"


def test_system_prompt_forbids_advice():
    assert "не даёшь торговых рекомендаций" in client.SYSTEM
    assert "не выдумываешь числа" in client.SYSTEM


def test_ask_includes_context_and_state(monkeypatch):
    seen = {}

    def fake_chat(messages, max_tokens=256, temperature=0.2, timeout=180.0):
        seen["prompt"] = messages[-1]["content"]
        return {"text": "ok", "tokens": 1, "seconds": 0.1, "tok_s": 10.0}

    monkeypatch.setattr(client, "chat", fake_chat)
    client.ask("что с санкциями?", rows=[{"ts": "2026-12-01T10:00:00", "source": "РБК",
                                          "title": "Санкции ЕС", "body": "продлили"}],
               state={"trading_state": "ACTIVE", "positions": [], "drawdown_pct": 0.0,
                      "equity": 100000})
    prompt = seen["prompt"]
    assert "Санкции ЕС" in prompt and "ВОПРОС: что с санкциями?" in prompt
    assert "СОСТОЯНИЕ СИСТЕМЫ" in prompt


def test_explain_uses_trade_facts(monkeypatch):
    seen = {}
    monkeypatch.setattr(client, "chat",
                        lambda m, **k: seen.setdefault("p", m[-1]["content"]) and
                        {"text": "ok", "tokens": 1, "seconds": 0.1, "tok_s": 10.0})
    client.explain({"ticker": "SBER", "p": 0.6, "outcome": 1, "note": "цель"})
    assert "SBER" in seen["p"] and "цель" in seen["p"]


def test_empty_context_is_stated_not_invented():
    assert client._context_block([]) == "КОНТЕКСТ: пусто (в базе нет подходящих записей)."


def test_grounded_lines_drops_invented_topics():
    rows = [{"title": "Умер Уоррен Баффетт", "body": "бизнесмен"}]
    text = "1) Смерть Баффетта — РБК: Умер Уоррен Баффетт\n2) Сейсмическая активность и фишинг"
    res = client.grounded_lines(text, rows)
    assert res["dropped"] == 1 and len(res["text"].splitlines()) == 1
    assert "Баффетт" in res["text"] and "фишинг" not in res["text"].lower()


def test_grounded_lines_all_dropped_returns_empty():
    res = client.grounded_lines("выдуманная тема", [{"title": "другое"}])
    assert res["text"] == "" and res["dropped"] == 1


def test_chat_parses_response(monkeypatch):
    payload = {"choices": [{"message": {"content": "<think>x</think>Привет"}}],
               "usage": {"completion_tokens": 2}}

    class Resp(io.BytesIO):
        def __enter__(self):
            return self

        def __exit__(self, *a):
            return False

    monkeypatch.setattr(client.urllib.request, "urlopen", lambda *a, **k: Resp(json.dumps(payload).encode()))
    res = client.chat([{"role": "user", "content": "hi"}])
    assert res["text"] == "Привет" and res["tokens"] == 2


def test_chat_reports_unavailable_brain(monkeypatch):
    def boom(*a, **k):
        raise OSError("connection refused")

    monkeypatch.setattr(client.urllib.request, "urlopen", boom)
    try:
        client.chat([{"role": "user", "content": "hi"}])
        raise AssertionError("должно было упасть BrainError")
    except client.BrainError as exc:
        assert "недоступен" in str(exc)
