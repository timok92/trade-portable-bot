from app.core.orders import OrderBook, client_order_id
from app.core.reconcile import reconcile
from app.core.state import StateGuard, TradingState


def test_states():
    g = StateGuard()
    assert g.can_submit()
    g.reduce()
    assert not g.can_submit() and g.can_submit(reduce_only=True)
    g.halt("drawdown")
    assert g.state == TradingState.HALTED and not g.can_submit(reduce_only=True)
    g.activate()
    assert g.can_submit()


def test_order_id_and_duplicates():
    cid = client_order_id("inst-abcdef", "SBER", 1733000000, 1)
    assert len(cid) <= 36 and cid == client_order_id("inst-abcdef", "SBER", 1733000000, 1)
    book = OrderBook()
    assert book.submit(cid, {"side": "buy"})["status"] == "accepted"
    assert book.submit(cid, {"side": "buy"})["status"] == "duplicate"
    assert book.apply_fill(cid, "t1", 10, 100)["status"] == "applied"
    assert book.apply_fill(cid, "t1", 10, 100)["status"] == "duplicate"


def test_reconcile():
    assert reconcile({"SBER": 10}, {"SBER": 10})["ok"]
    bad = reconcile({"SBER": 10}, {"SBER": 8})
    assert not bad["ok"] and bad["diffs"]["SBER"] == 2
