from app.bot import actions


def tree(root):
    (root / "app").mkdir(parents=True)
    (root / "app" / "x.py").write_text("x", encoding="utf-8")
    (root / "data").mkdir()
    (root / "data" / "state.json").write_text("{}", encoding="utf-8")


def test_request_and_confirm_delete(tmp_path):
    tree(tmp_path)
    req = actions.request(tmp_path, "delete")
    assert len(req["code"]) == 6 and "confirm" in req["text"]
    assert (tmp_path / "app").exists()
    res = actions.confirm(tmp_path, req["code"])
    assert res["ok"] and not (tmp_path / "app").exists()
    assert (tmp_path / "data").exists()


def test_wrong_code(tmp_path):
    tree(tmp_path)
    actions.request(tmp_path, "wipe")
    assert not actions.confirm(tmp_path, "000000")["ok"]
    assert actions.confirm(tmp_path, "zz")["ok"] is False


def test_preview_dry_run(tmp_path):
    tree(tmp_path)
    text = actions.preview(tmp_path, "delete")
    assert "dry-run" in text and (tmp_path / "app").exists()
