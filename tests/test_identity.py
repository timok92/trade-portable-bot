import json

from app.core.identity import Identity, container_id


def test_original_then_copy(tmp_path):
    a = Identity(tmp_path)
    first = a.ensure()
    assert first["kind"] == "original" and first["copy_index"] == 1
    assert a.ensure()["instance_id"] == first["instance_id"]


def test_copy_increments(tmp_path):
    a = Identity(tmp_path)
    first = a.ensure()
    payload = {k: v for k, v in first.items() if k != "sig"}
    payload["container"] = "deadbeef" * 4
    payload["sig"] = a._sign(payload)
    (tmp_path / "keys" / "license.json").write_text(json.dumps(payload), encoding="utf-8")
    second = a.ensure()
    assert second["kind"] == "copy" and second["copy_index"] == 2


def test_tamper_detected(tmp_path):
    a = Identity(tmp_path)
    first = a.ensure()
    payload = {k: v for k, v in first.items() if k != "sig"}
    payload["copy_index"] = 99
    (tmp_path / "keys" / "license.json").write_text(json.dumps(payload), encoding="utf-8")
    assert a.ensure().get("status") == "tampered"


def test_container_is_stable(tmp_path):
    assert container_id(tmp_path) == container_id(tmp_path)
    assert len(container_id(tmp_path)) == 32
