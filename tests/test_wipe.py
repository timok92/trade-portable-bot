import pytest

from app.core.wipe import execute, plan


def make_tree(root):
    for name in ("app", "config", "data", "keys", "logs"):
        (root / name).mkdir()
        (root / name / "x.txt").write_text("x")
    (root / "README.md").write_text("r")


def test_plan_modes(tmp_path):
    make_tree(tmp_path)
    program = {p.name for p in plan(tmp_path, "program")}
    assert "app" in program and "keys" in program
    assert "data" not in program
    full = {p.name for p in plan(tmp_path, "all")}
    assert {"data", "logs"} <= full


def test_path_whitelist(tmp_path):
    with pytest.raises(ValueError):
        plan(tmp_path, "path", "../../etc")


def test_dry_run_and_real(tmp_path):
    make_tree(tmp_path)
    dry = execute(tmp_path, "program", dry_run=True)
    assert dry["dry_run"] and (tmp_path / "app").exists()

    execute(tmp_path, "program")
    assert not (tmp_path / "app").exists()
    assert (tmp_path / "data").exists()
    assert (tmp_path / "ЕСЛИ-НАШЛИ.txt").exists()

    execute(tmp_path, "all")
    assert not (tmp_path / "data").exists()
