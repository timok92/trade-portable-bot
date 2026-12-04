# -*- coding: utf-8 -*-
"""Пароль и политика попыток: 5 -> алерт, 7 -> удаление (копия) / блокировка (оригинал)."""
from __future__ import annotations
import hashlib
import hmac
import json
import secrets
from datetime import datetime, timezone
from pathlib import Path

from app.core.identity import Identity

ROOT = Path(__file__).resolve().parents[2]
STATE = ROOT / "data" / "security.json"
ALERT_AT = 5
ACTION_AT = 7


class Guard:
    def __init__(self, root: Path = ROOT) -> None:
        self.root = Path(root)
        self.state_path = self.root / "data" / "security.json"
        self.identity = Identity(self.root)

    def _secret(self) -> bytes:
        return self.identity._secret()

    def _load(self) -> dict:
        if not self.state_path.exists():
            return {"attempts": 0, "locked": False, "salt": secrets.token_hex(8),
                    "hash": "", "kind": "original"}
        return json.loads(self.state_path.read_text(encoding="utf-8"))

    def _save(self, data: dict) -> None:
        body = {k: v for k, v in data.items() if k != "sig"}
        data["sig"] = hmac.new(self._secret(), json.dumps(body, sort_keys=True).encode(),
                               hashlib.sha256).hexdigest()
        self.state_path.parent.mkdir(parents=True, exist_ok=True)
        self.state_path.write_text(json.dumps(data, ensure_ascii=False), encoding="utf-8")

    def totp_secret(self) -> str:
        return str(self._load().get("totp") or "")

    def set_totp(self, secret: str) -> None:
        state = self._load()
        state["totp"] = secret
        self._save(state)

    def clear_totp(self) -> None:
        state = self._load()
        state.pop("totp", None)
        self._save(state)

    def has_password(self) -> bool:
        return bool(self._load().get("hash"))

    def is_locked(self) -> bool:
        return bool(self._load().get("locked"))

    def set_password(self, password: str) -> None:
        data = self._load()
        new_salt = secrets.token_hex(8)
        data.update({"salt": new_salt, "hash": self._hash(password, new_salt),
                     "attempts": 0, "locked": False})
        self._save(data)

    def _hash(self, password: str, salt: str) -> str:
        return hashlib.pbkdf2_hmac("sha256", password.encode(), bytes.fromhex(salt), 200_000).hex()

    def check(self, password: str) -> dict:
        data = self._load()
        if data.get("locked"):
            return {"action": "locked", "attempts": data["attempts"]}
        if not data.get("hash"):
            return {"action": "no_password", "attempts": 0}
        if hmac.compare_digest(self._hash(password, data["salt"]), data["hash"]):
            data.update({"attempts": 0, "locked": False, "last_ok": datetime.now(timezone.utc).isoformat()})
            self._save(data)
            return {"action": "ok", "attempts": 0}
        data["attempts"] = int(data.get("attempts", 0)) + 1
        n = data["attempts"]
        kind = self.identity.ensure().get("kind", "original")
        if n >= ACTION_AT:
            data["locked"] = True
            action = "wipe" if kind == "copy" else "block"
        elif n == ALERT_AT:          # ровно на пятой: дальше не спамим, 7-я блокирует
            action = "alert"
        else:
            action = "deny"
        self._save(data)
        return {"action": action, "attempts": n, "kind": kind}
