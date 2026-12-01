# -*- coding: utf-8 -*-
"""Сессия: сначала просроченные, потом новые; лимит новых 5–10."""
from __future__ import annotations
import json
from pathlib import Path

from app.learn import srs, store

ROOT = Path(__file__).resolve().parents[2]
ITEMS = ROOT / "content" / "items.json"


def load_items(path: Path = ITEMS) -> list[dict]:
    return json.loads(Path(path).read_text(encoding="utf-8")) if Path(path).exists() else []


def pick(user: str, items: list[dict], new_limit: int = 5, path: Path = store.DB) -> list[dict]:
    due, new = [], []
    for item in items:
        card = store.get_card(user, item["id"], path)
        if card is None:
            new.append(item)
        elif srs.is_due(card):
            due.append(item)
    return due + new[:new_limit]


def answer(user: str, item_id: str, rating: int, path: Path = store.DB) -> dict:
    card = store.get_card(user, item_id, path) or srs.new_card()
    updated = srs.review(card, rating)
    store.put_card(user, item_id, updated, path)
    store.log_review(user, item_id, rating, path)
    return updated
