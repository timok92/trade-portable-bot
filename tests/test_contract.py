# -*- coding: utf-8 -*-
from datetime import datetime, timezone

from app.data.contract import ContractError, enforce, turnover_rub


def row(**kw):
    base = {"date": "2026-11-25T10:00:00Z", "ticker": "SBER", "figi": "", "source": "t",
            "open": 100, "high": 105, "low": 99, "close": 104, "volume": 10}
    base.update(kw)
    return base


def test_enforce_ok():
    out = enforce([row()])
    assert out[0]["date"].tzinfo == timezone.utc
    assert out[0]["close"] == 104.0


def test_low_high():
    try:
        enforce([row(low=110)])
    except ContractError:
        return
    raise AssertionError("должно падать")


def test_turnover_fallback():
    assert turnover_rub(row()) == round((105 + 99 + 104) / 3 * 10, 2)
    assert turnover_rub(row(turnover=1234)) == 1234.0
