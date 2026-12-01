from app.core.paper import PaperBroker


def test_resolve_paths():
    b = PaperBroker()
    pos = b.open("SBER", 100, 97, 106, "1d", 0.6)
    assert b.resolve(pos, 107)["outcome"] == 1
    pos2 = b.open("GAZP", 100, 97, 106, "1d", 0.6)
    assert b.resolve(pos2, 96)["outcome"] == 0


def test_no_price_waits():
    b = PaperBroker()
    pos = b.open("SBER", 100, 97, 106, "1d", 0.6)
    res = b.resolve(pos, None)
    assert res["status"] == "wait" and pos["status"] == "open"


def test_resolve_all():
    b = PaperBroker()
    b.open("SBER", 100, 97, 106, "1d", 0.6)
    b.open("GAZP", 100, 97, 106, "1d", 0.6)
    res = b.resolve_all(lambda t: 110 if t == "SBER" else None)
    assert res == {"closed": 1, "waiting": 1, "open": 1}
