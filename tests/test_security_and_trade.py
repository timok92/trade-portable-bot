# -*- coding: utf-8 -*-
"""2FA (TOTP) и быстрая paper-торговля: чистые проверки без сети."""
import time

from app.core import binary_paper, totp


def test_totp_roundtrip_and_window():
    secret = totp.new_secret()
    code = totp.code(secret)
    assert totp.verify(secret, code)
    assert not totp.verify(secret, "000000")
    assert totp.verify(secret, totp.code(secret, time.time() - 30)), "окно ±1 шаг"
    assert not totp.verify("", code) and not totp.verify(secret, "")
    assert totp.provisioning_uri(secret).startswith("otpauth://totp/")


class _Future:
    def __init__(self, offset: float) -> None:
        self.offset = offset

    def time(self) -> float:
        return time.time() + self.offset


def test_binary_paper_open_and_settle(monkeypatch, tmp_path):
    path = tmp_path / "b.json"
    monkeypatch.setattr(binary_paper, "price", lambda sym: 100.0)
    res = binary_paper.open_trade("SBER", "up", 1000, 5, path=path)
    assert res["ok"] and res["trade"]["entry"] == 100.0
    monkeypatch.setattr(binary_paper, "price", lambda sym: 101.0)
    monkeypatch.setattr(binary_paper, "time", _Future(10))
    closed = binary_paper.settle(path=path)
    assert closed and closed[0]["win"] is True and closed[0]["pnl"] > 0
    st = binary_paper.stats(path=path)
    assert st["n"] == 1 and st["wins"] == 1


def test_binary_paper_losing_side(monkeypatch, tmp_path):
    path = tmp_path / "b2.json"
    monkeypatch.setattr(binary_paper, "price", lambda sym: 100.0)
    binary_paper.open_trade("SBER", "down", 500, 5, path=path)
    monkeypatch.setattr(binary_paper, "price", lambda sym: 101.0)
    monkeypatch.setattr(binary_paper, "time", _Future(10))
    closed = binary_paper.settle(path=path)
    assert closed[0]["win"] is False and closed[0]["pnl"] == -500.0


def test_binary_paper_unknown_price_is_honest(monkeypatch, tmp_path):
    monkeypatch.setattr(binary_paper, "price", lambda sym: None)
    res = binary_paper.open_trade("ZZZZ", "up", 100, 5, path=tmp_path / "b3.json")
    assert res["ok"] is False and "цены" in res["reason"]
