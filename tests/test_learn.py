from app.learn import session, srs, store


def test_srs_intervals():
    card = srs.new_card()
    good = srs.review(card, 3)
    again = srs.review(good, 1)
    assert good["stability"] > 0
    assert again["stability"] == 0 and again["lapses"] == 1
    assert srs.review(card, 4)["stability"] > srs.review(card, 3)["stability"]


def test_leech():
    card = srs.new_card()
    card["lapses"] = 8
    assert srs.is_leech(card)


def test_store_and_session(tmp_path):
    db = tmp_path / "learn.db"
    items = [{"id": "a"}, {"id": "b"}]
    assert len(session.pick("u", items, path=db)) == 2
    session.answer("u", "a", 3, path=db)
    assert store.get_card("u", "a", db) is not None
    assert store.count_reviews("u", "a", db) == 1
