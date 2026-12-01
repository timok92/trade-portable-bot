from app.bet import journal
from app.bot.handlers import handle


def upd(text, chat=1):
    return {"update_id": 1, "message": {"chat": {"id": chat}, "text": text}}


def test_journal_roundtrip(tmp_path):
    db = tmp_path / "bets.db"
    bid = journal.add(path=db, event="A-B", selection="home", odds=2.0, fair_p=0.55,
                      ev=0.1, stake=0.02)
    journal.close(bid, 1.95, 0.51, "win", path=db)
    st = journal.stats(db)
    assert st["n"] == 1 and st["wins"] == 1 and st["clv_mean"] > 0


def test_odds_command():
    text = handle(upd("/odds 0.52 2.10 1.90 3.40 4.20"))
    assert ("PASS" in text or "FAIL" in text) and "EV" in text


def test_bet_and_stats(tmp_path):
    (tmp_path / "data").mkdir()
    assert "id=" in handle(upd("/bet A-B home 2.0 0.52 0.55"), tmp_path)
    assert "ставок: 1" in handle(upd("/bets"), tmp_path)
