import json
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SECRET = re.compile(r"(?i)(api[_-]?key|token|secret|password)\s*[:=]\s*['\"][A-Za-z0-9_\-\.]{20,}")


def test_config_security():
    cfg = json.loads((ROOT / "config" / "app.json").read_text(encoding="utf-8"))
    sec = cfg["security"]
    assert sec["alert_at"] == 5 and sec["on_7_original"] == "block" and sec["on_7_copy"] == "wipe"
    assert sec["recovery_code"] is False


def test_no_secrets_in_repo():
    bad = []
    for path in ROOT.rglob("*"):
        if not path.is_file() or ".git" in path.parts or path.suffix not in (".py", ".json", ".md", ".txt"):
            continue
        if "keys" in path.parts:
            continue
        text = path.read_text(encoding="utf-8", errors="ignore")
        if SECRET.search(text):
            bad.append(str(path.relative_to(ROOT)))
    assert bad == [], bad


def test_keys_dir_has_no_env():
    keys = ROOT / "keys"
    assert not list(keys.glob("*.env")), "в keys/ не должно быть реальных ключей"
