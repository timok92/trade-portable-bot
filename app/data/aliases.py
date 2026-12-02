# -*- coding: utf-8 -*-
"""Псевдонимы тикеров для поиска новостей: тикер → слова, которые пишут в заголовках.

Одна копия на весь проект: и лента в терминале, и блок «новости по активу».
Иначе тикер SBER никогда не совпадёт с заголовком «Сбер», а GAZP — с «Газпром».
"""
from __future__ import annotations

AKA: dict[str, list[str]] = {
    "SBER": ["сбер", "сбербанк"], "SBERP": ["сбер", "сбербанк"],
    "GAZP": ["газпром"], "LKOH": ["лукойл"], "MTSS": ["мтс"], "MGNT": ["магнит"],
    "ROSN": ["роснефть"], "NVTK": ["новатэк", "новатэк"], "TATN": ["татнефть"],
    "GMKN": ["норильский никель", "норникель"], "ALRS": ["алроса"],
    "VTBR": ["втб"], "MOEX": ["московская биржа", "мосбиржа"],
    "PLZL": ["полюс"], "CHMF": ["северсталь"], "NLMK": ["нлмк"],
    "YNDX": ["яндекс"], "OZON": ["озон"], "T": ["тинькофф", "т-банк"],
    "BTC": ["биткоин", "bitcoin"], "ETH": ["эфир", "ethereum"],
    "SOL": ["solana"], "BNB": ["binance"], "XRP": ["ripple", "xrp"],
    "USD": ["доллар", "usd"], "EUR": ["евро", "eur"], "CNY": ["юань", "cny"],
    "IMOEX": ["индекс мосбиржи", "imoex"], "RTSI": ["ртс", "rts"],
}


def words_for(symbol: str, name: str = "") -> list[str]:
    """Слова для поиска по заголовку: псевдонимы + первые слова названия."""
    sym = (symbol or "").upper()
    base = sym.replace("USDT", "").replace("-USDT", "")
    out = list(AKA.get(base, []))
    if not out and name:
        cleaned = name.split("(")[0].strip().lower()
        if cleaned and cleaned != base.lower():
            out = [cleaned.split()[0]]
    return [w for w in dict.fromkeys(out) if len(w) > 2]
