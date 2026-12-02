# -*- coding: utf-8 -*-
"""OKX и FORTS: бесплатные рынки без ключа, вотчлист из трёх рынков."""
from __future__ import annotations
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from app.data import okx, tape
from app.ui import terminal

OKX_ROWS = {"code": "0", "data": [["1796225460000", "10.0", "11.0", "9.0", "10.5", "1", "1", "1", "1"]]}


def test_okx_candles_parse(monkeypatch):
    monkeypatch.setattr(okx, "_get", lambda *a, **k: OKX_ROWS["data"])
    rows = okx.candles("BTC-USDT", "1m", 5)
    assert rows == [{"time": 1796225460, "open": 10.0, "high": 11.0, "low": 9.0, "close": 10.5}]


def test_okx_rejects_nonzero_code(monkeypatch):
    class Bad:
        def read(self):
            return b'{"code":"50011","msg":"rate limit"}'

        def __enter__(self):
            return self

        def __exit__(self, *a):
            return False

    monkeypatch.setattr(okx.urllib.request, "urlopen", lambda *a, **k: Bad())
    try:
        okx.candles()
        raise AssertionError("должно было упасть")
    except RuntimeError as exc:
        assert "rate limit" in str(exc)


def test_watchlist_tags_markets(monkeypatch):
    bars = [{"time": 1, "open": 100.0, "close": 101.0, "high": 101.0, "low": 99.0},
            {"time": 2, "open": 101.0, "close": 103.0, "high": 103.0, "low": 100.0}]
    monkeypatch.setattr(terminal, "_one", lambda item: bars)
    rows = terminal.watchlist([{"sym": "SBER", "market": "stock"},
                               {"sym": "BTC-USDT", "market": "crypto"}])
    assert rows[0]["рынок"] == "stock" and rows[1]["рынок"] == "crypto"
    assert rows[0]["изм %"].startswith("+")


def test_futures_uses_forts_endpoint(monkeypatch):
    seen = {}

    def fake(secid, engine, market, board, interval, limit):
        seen.update(engine=engine, market=market, board=board, secid=secid)
        return [{"time": 1, "open": 1, "high": 1, "low": 1, "close": 1}]

    monkeypatch.setattr(tape, "iss_candles", fake)
    assert tape.futures("SiZ6")
    assert seen == {"engine": "futures", "market": "forts", "board": "RFUD", "secid": "SiZ6"}
