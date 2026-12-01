import pytest

from app.bet.odds import clv, decide, devig, ev, kelly_quarter, margin


def test_devig_and_margin():
    p = devig([1.9, 3.4, 4.2])
    assert abs(sum(p) - 1) < 1e-9
    assert margin([1.9, 3.4, 4.2]) > 0
    with pytest.raises(ValueError):
        devig([1.0, 2.0])


def test_ev_kelly():
    assert ev(0.52, 2.10) == pytest.approx(0.092, abs=1e-3)
    assert kelly_quarter(0.9, 3.0) <= 0.02
    assert kelly_quarter(0.3, 2.0) == 0.0


def test_clv():
    assert clv(2.10, 2.02) > 0
    assert clv(1.90, 2.02) < 0


def test_decide_gates():
    ok = decide(0.52, 2.10, [1.9, 3.4, 4.2], ece=0.01, clv_pred=1)
    assert ok["verdict"] == "PASS"
    bad = decide(0.50, 1.80, [1.5, 4.0, 7.0], ece=0.09, clv_pred=-1)
    assert bad["verdict"] == "FAIL" and len(bad["reasons"]) >= 3
