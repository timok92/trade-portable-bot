from app.features.indicators import atr, donchian, ema, regime, rsi


def bars(n=80):
    out = []
    price = 200.0
    for i in range(n):
        price += 1 if i % 3 else -2
        out.append({"open": price, "high": price + 1, "low": price - 1, "close": price})
    return out


def test_no_lookahead():
    b = bars()
    for i in (30, 50, 79):
        assert atr(b[:i + 1], i) == atr(b, i)
        assert donchian(b[:i + 1], i) == donchian(b, i)
        assert regime(b[:i + 1], i) == regime(b, i)


def test_basic():
    b = bars()
    assert len(ema([1, 2, 3], 2)) == 3
    assert rsi([1, 2, 3, 4], 2)[3] is not None
    assert donchian(b, 5) is None
