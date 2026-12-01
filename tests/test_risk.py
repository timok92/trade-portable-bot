from app.core import risk


def order(**kw):
    base = {"entry": 100.0, "stop": 97.0, "target": 106.0, "p": 0.6, "odd": 2.06, "duplicate": False}
    base.update(kw)
    return base


def test_rr_and_confidence():
    assert risk.rr(100, 97, 106) == 2.0
    assert risk.rr_ok(100, 97, 103)["ok"] is False
    assert risk.confidence_ok(0.55) and not risk.confidence_ok(0.54)


def test_kelly_caps():
    assert risk.kelly_quarter(0.9, 3.0) <= 0.02
    assert risk.kelly_quarter(0.3, 2.0) == 0.0


def test_qty():
    assert risk.position_qty(100000, 0.01, 100, 97) == 333
    assert risk.position_qty(100000, 0.01, 100, 100) == 0


def test_bypass_impossible():
    state = {"trades_today": 99, "losses_today": 2, "drawdown_pct": 15, "stops_in_window": 4}
    res = risk.evaluate(order(), state)
    assert res["verdict"] == "FAIL"
    assert len(res["reasons"]) >= 4


def test_pass_path():
    res = risk.evaluate(order(), {"trades_today": 0, "losses_today": 0, "drawdown_pct": 0,
                                  "stops_in_window": 0, "session_used": 0.0})
    assert res["verdict"] == "PASS" and res["stake_pct"] <= 0.02


def test_protections():
    assert risk.stoploss_guard(3) and not risk.stoploss_guard(2)
    assert risk.max_drawdown_guard(11, 10)
    assert risk.cooldown(1000, 1030, 60)
    assert risk.low_profit_pair(-0.01, 3, 0.0, 2)
