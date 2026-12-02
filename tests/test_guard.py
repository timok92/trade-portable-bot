from app.core.guard import Guard
from app.core.identity import Identity


def test_password_and_thresholds(tmp_path):
    g = Guard(tmp_path)
    g.set_password("secret123")
    assert g.check("secret123")["action"] == "ok"
    for _ in range(4):
        assert g.check("bad")["action"] == "deny"
    assert g.check("bad")["action"] == "alert"      # тревога ровно на пятой
    assert g.check("bad")["action"] == "deny"        # шестая — без повторного спама
    res = g.check("bad")
    assert res["action"] in ("block", "wipe") and res["attempts"] == 7
    assert g.check("secret123")["action"] == "locked"


def test_reset_after_success(tmp_path):
    g = Guard(tmp_path)
    g.set_password("pw")
    g.check("bad")
    g.check("pw")
    assert g.check("bad")["attempts"] == 1
