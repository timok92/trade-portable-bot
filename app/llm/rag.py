# -*- coding: utf-8 -*-
"""RAG без модели: BM25 по локальной базе новостей.

Почему BM25, а не эмбеддинги: модель (7–9 ГБ) ещё не скачана, а поиск нужен сейчас.
BM25 работает на чистом Python, детерминирован, не тянет зависимостей и объясним:
видно, какие слова дали совпадение. Когда появится модель — добавим векторный слой
рядом, не меняя интерфейс `search()`.
"""
from __future__ import annotations
import math
import re
from collections import Counter

from app.data import news

# «ё» лежит вне диапазона а-я (U+0451) — без него слова рвутся («Ещё» → «ещ»)
WORD = re.compile(r"[a-zа-яё0-9]+", re.IGNORECASE)
STOP = frozenset("и в во не на с со а но что как это для по из от до же ли бы".split())
# Русская морфология без библиотек: срезаем частые окончания. Грубо, но без зависимостей;
# без этого «дивиденды» не находит «дивидендной» (проверено на реальной базе 02.12.2026).
ENDINGS = sorted("ыми ими его ого ему ому ыми ами ями ов ев ей ой ая ые ый ий их ых ую юю\n"
                "а я ы и е у о ь".split(), key=len, reverse=True)


def stem(word: str) -> str:
    for end in ENDINGS:
        if word.endswith(end) and len(word) - len(end) >= 3:
            return word[: -len(end)]
    return word


def tokenize(text: str) -> list[str]:
    words = (w.lower().replace("ё", "е") for w in WORD.findall(text or ""))
    # 6 символов — компромисс: «дивиденды» и «дивидендной» сходятся, шум терпимый
    return [stem(w)[:6] for w in words if len(w) > 1 and w not in STOP]


class BM25:
    """Okapi BM25: k1=1.5, b=0.75 — стандартные значения, не подгонка под наши данные."""

    def __init__(self, docs: list[dict], k1: float = 1.5, b: float = 0.75) -> None:
        self.k1, self.b = k1, b
        self.docs = docs
        self.tokens = [tokenize(d.get("title", "") + " " + d.get("body", "")) for d in docs]
        self.lens = [len(t) for t in self.tokens]
        self.avg = (sum(self.lens) / len(self.lens)) if self.lens else 0.0
        self.tf = [Counter(t) for t in self.tokens]
        df: Counter = Counter()
        for tf in self.tf:
            df.update(tf.keys())
        n = len(docs)
        self.idf = {w: math.log(1 + (n - c + 0.5) / (c + 0.5)) for w, c in df.items()}

    def _df_prefix(self, key: str) -> int:
        """Сколько документов содержат токен, начинающийся с `key` (учёт морфологии)."""
        cache = self.__dict__.setdefault("_dfp", {})
        if key not in cache:
            cache[key] = sum(1 for tf in self.tf if any(t.startswith(key) for t in tf))
        return cache[key]

    def search(self, query: str, k: int = 5) -> list[dict]:
        terms = tokenize(query)
        if not terms or not self.docs:
            return []
        n = len(self.docs)
        scored = []
        for i, tf in enumerate(self.tf):
            score = 0.0
            norm = self.k1 * (1 - self.b + self.b * (self.lens[i] / (self.avg or 1.0)))
            for term in terms:
                key = term[:4] if len(term) > 4 else term
                f = sum(v for t, v in tf.items() if t.startswith(key))
                if not f:
                    continue
                dfp = self._df_prefix(key)
                idf = math.log(1 + (n - dfp + 0.5) / (dfp + 0.5))
                score += idf * (f * (self.k1 + 1)) / (f + norm)
            if score > 0:
                scored.append((round(score, 4), i))
        scored.sort(reverse=True)
        return [{**self.docs[i], "score": score} for score, i in scored[:k]]


def search(query: str, k: int = 5, path=None) -> list[dict]:
    rows = news.all_rows(path)
    if not rows:
        return []
    return BM25(rows).search(query, k)
