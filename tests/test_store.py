from datetime import datetime, timezone
from app.data.store import read_all, verify, write


def rows(n=40):
    out = []
    for i in range(n):
        dt = datetime(2026, 11, 1 + i % 28, i % 24, tzinfo=timezone.utc)
        out.append({"date": dt, "ticker": "SBER", "figi": "", "source": "test",
                    "open": 100 + i, "high": 101 + i, "low": 99 + i,
                    "close": 100.5 + i, "volume": 1000 + i, "turnover": None})
    return out


def test_roundtrip_and_manifest():
    res = write(rows())
    assert res["rows"] == 40
    assert verify() == []
    assert len(read_all()) >= 40
