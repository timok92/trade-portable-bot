from app.bot import env


def test_env_parse(tmp_path):
    path = tmp_path / ".env"
    path.write_text('TELEGRAM_BOT_TOKEN=123:ABC\nTELEGRAM_ALLOWED_IDS=1, 2;3\n', encoding="utf-8")
    assert env.token(path) == "123:ABC"
    assert env.allowed_ids(path) == {1, 2, 3}


def test_no_token(tmp_path):
    path = tmp_path / "empty.env"
    assert env.token(path) == ""
    assert env.allowed_ids(path) == set()
