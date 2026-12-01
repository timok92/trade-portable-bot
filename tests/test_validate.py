from app.validate.cv import purge_overlap, walk_forward
from app.validate.metrics import brier, deflated_sharpe, ece, sharpe
from app.validate.pbo import pbo


def test_sharpe_dsr():
    assert sharpe([0.01] * 10) == 0.0
    lo = deflated_sharpe(0.05, 100, 0.02, 1000)
    hi = deflated_sharpe(0.15, 100, 0.02, 1000)
    assert 0.0 <= lo <= 1.0 and hi > lo


def test_brier_ece():
    assert brier([(0.5, 1), (0.5, 0)]) == 0.25
    assert ece([(0.5, 1), (0.5, 0)]) == 0.0


def test_walk_forward_no_overlap():
    folds = walk_forward(100, train=40, test=10, embargo=2)
    assert folds and purge_overlap(folds) == []
    tr, te = folds[0]
    assert te[0] - tr[-1] > 1


def test_pbo_dominant_config():
    res = pbo([[0.01] * 80, [-0.01] * 80], blocks=8)
    assert res["pbo"] == 0.0
