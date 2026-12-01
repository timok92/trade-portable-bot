from app.core.updater import (apply_update, boot_mark, failed_starts, make_manifest,
                              rollback, should_rollback, verify)


def tree(root, text="v1"):
    (root / "app").mkdir(parents=True)
    (root / "app" / "main.py").write_text(text, encoding="utf-8")


def test_manifest_and_verify(tmp_path):
    tree(tmp_path)
    m = make_manifest(tmp_path, "code", "1.0")
    assert not verify(tmp_path, m)
    (tmp_path / "app" / "main.py").write_text("hack", encoding="utf-8")
    assert verify(tmp_path, m)


def test_update_and_rollback(tmp_path):
    tree(tmp_path)
    src = tmp_path / "src"
    tree(src, "v2")
    m = make_manifest(src, "code", "2.0")
    res = apply_update(tmp_path, src, m, dry_run=False)
    assert res["applied"] == 1
    assert (tmp_path / "app" / "main.py").read_text(encoding="utf-8") == "v2"
    rollback(tmp_path)
    assert (tmp_path / "app" / "main.py").read_text(encoding="utf-8") == "v1"


def test_boot_marker(tmp_path):
    assert boot_mark(tmp_path) == 1
    assert boot_mark(tmp_path) == 2
    assert failed_starts(tmp_path) == 2 and should_rollback(tmp_path)
    assert boot_mark(tmp_path, ok=True) == 0
    assert not should_rollback(tmp_path)
