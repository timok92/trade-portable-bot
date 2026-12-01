# -*- coding: utf-8 -*-
"""Клиент локального мозга (llama-server, OpenAI-совместимый). Только stdlib.

Мозг не принимает торговых решений: он объясняет уже принятые (вердикт вынес
`risk.evaluate`), разбирает новости и отвечает на вопросы по нашей базе.
Числа в ответе модели — цитаты из переданного контекста, не её «память».
"""
from __future__ import annotations
import json
import re
import time
import urllib.error
import urllib.request

BASE = "http://127.0.0.1:8790"
THINK = re.compile(r"<think>.*?</think>", re.DOTALL | re.IGNORECASE)

SYSTEM = (
    "Ты — встроенный помощник локального торгового терминала на русском языке. "
    "Правила: 1) не даёшь торговых рекомендаций и прогнозов цен; 2) не выдумываешь числа — "
    "используешь только факты из контекста; 3) если факта нет, прямо пишешь «в данных нет»; "
    "4) отвечаешь коротко: 2–5 предложений. /no_think"
)


class BrainError(RuntimeError):
    pass


def health(timeout: float = 1.5) -> dict:
    try:
        with urllib.request.urlopen(f"{BASE}/v1/models", timeout=timeout) as r:
            data = json.loads(r.read())
        models = data.get("models") or []
        return {"ok": bool(models), "model": (models[0].get("model") or "") if models else "",
                "error": ""}
    except (OSError, ValueError, urllib.error.URLError) as exc:
        return {"ok": False, "model": "", "error": type(exc).__name__}


def strip_think(text: str) -> str:
    return THINK.sub("", text or "").replace("/no_think", "").strip()


def chat(messages: list[dict], max_tokens: int = 256, temperature: float = 0.2,
         timeout: float = 180.0) -> dict:
    body = json.dumps({"model": "local", "messages": messages,
                       "max_tokens": max_tokens, "temperature": temperature,
                       "stream": False}).encode()
    req = urllib.request.Request(f"{BASE}/v1/chat/completions", data=body,
                                 headers={"Content-Type": "application/json"})
    started = time.time()
    try:
        with urllib.request.urlopen(req, timeout=timeout) as r:
            data = json.loads(r.read())
    except (OSError, ValueError, urllib.error.URLError) as exc:
        raise BrainError(f"мозг недоступен: {type(exc).__name__}") from exc
    spent = time.time() - started
    usage = data.get("usage") or {}
    tokens = int(usage.get("completion_tokens") or 0)
    text = strip_think((data.get("choices") or [{}])[0].get("message", {}).get("content", ""))
    return {"text": text, "tokens": tokens, "seconds": round(spent, 2),
            "tok_s": round(tokens / spent, 1) if spent > 0 and tokens else 0.0}


def _tokens(text: str) -> set[str]:
    return {w for w in re.findall(r"[a-zа-яё0-9]{5,}", (text or "").lower().replace("ё", "е"))}


def grounded_lines(text: str, rows: list[dict]) -> dict:
    """Отбрасывает строки, в которых нет ни одного слова из контекста.

    Зачем: без требования цитаты модель пересказывает «по смыслу», и проверить строку
    по базе невозможно (02.12.2026: дайджест назвал темы, которых в заголовках не было
    дословно). Фильтр оставляет только строки со словами из данных, остальные считает
    отброшенными — лучше меньше строк, чем непроверяемый текст.
    """
    pool: set[str] = set()
    for row in rows:
        pool |= _tokens(row.get("title", "")) | _tokens(row.get("body", ""))
    kept, dropped = [], 0
    for line in (text or "").splitlines():
        if not line.strip():
            continue
        if _tokens(line) & pool:
            kept.append(line.strip())
        else:
            dropped += 1
    return {"text": "\n".join(kept), "dropped": dropped}


def _context_block(rows: list[dict]) -> str:
    if not rows:
        return "КОНТЕКСТ: пусто (в базе нет подходящих записей)."
    lines = ["КОНТЕКСТ (наши данные, цитируй только это):"]
    for i, row in enumerate(rows, start=1):
        lines.append(f"{i}) {row.get('ts', '')[:16]} · {row.get('source', '')} · "
                     f"{row.get('title', '')} — {row.get('body', '')[:280]}")
    return "\n".join(lines)


def ask(question: str, rows: list[dict] | None = None, state: dict | None = None,
        max_tokens: int = 300) -> dict:
    facts = ""
    if state:
        facts = (f"СОСТОЯНИЕ СИСТЕМЫ: режим {state.get('trading_state', 'нет данных')}, "
                 f"позиций {len(state.get('positions') or [])}, "
                 f"просадка {state.get('drawdown_pct', 0)}%, "
                 f"капитал {state.get('equity', 'нет данных')}.")
    messages = [{"role": "system", "content": SYSTEM},
                {"role": "user", "content": f"{_context_block(rows or [])}\n{facts}\n"
                                            f"ВОПРОС: {question}"}]
    return chat(messages, max_tokens=max_tokens)


def explain(trade: dict, state: dict | None = None, rows: list[dict] | None = None,
            max_tokens: int = 260) -> dict:
    """Объяснить конкретную сделку из журнала, не придумывая причин."""
    facts = (f"СДЕЛКА: {trade.get('ticker')} · p(модели)={trade.get('p')} · "
             f"исход={trade.get('outcome')} · заметка={trade.get('note', '')}.")
    if state:
        facts += (f" СОСТОЯНИЕ: режим {state.get('trading_state')}, "
                  f"просадка {state.get('drawdown_pct')}%, "
                  f"защиты {json.dumps(state.get('protections', {}).get('hits', {}), ensure_ascii=False)}.")
    messages = [{"role": "system", "content": SYSTEM},
                {"role": "user", "content": f"{facts}\n{_context_block(rows or [])}\n"
                                            f"Объясни, почему система открыла и чем закрыла эту сделку. "
                                            f"Не придумывай данных вне контекста."}]
    return chat(messages, max_tokens=max_tokens)
