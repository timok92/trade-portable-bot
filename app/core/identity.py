# -*- coding: utf-8 -*-
"""Идентичность экземпляра: контейнер, хост, лицензия, копии, HMAC."""
from __future__ import annotations
import ctypes
import hashlib
import hmac
import json
import os
import platform
import secrets
import uuid
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]


def volume_serial(path: Path) -> str:
    if os.name != "nt":
        return "0"
    from ctypes import wintypes
    serial = wintypes.DWORD()
    ok = ctypes.windll.kernel32.GetVolumeInformationW(
        str(Path(path).anchor), None, 0, ctypes.byref(serial), None, None, None, 0)
    return f"{serial.value:08X}" if ok else "0"


def host_id() -> str:
    if os.name == "nt":
        try:
            import winreg
            with winreg.OpenKey(winreg.HKEY_LOCAL_MACHINE,
                                r"SOFTWARE\Microsoft\Cryptography") as key:
                return str(winreg.QueryValueEx(key, "MachineGuid")[0])
        except OSError:
            pass
    return platform.node() or "unknown"


def container_id(root: Path) -> str:
    raw = f"{volume_serial(root)}|{root.resolve()}"
    return hashlib.sha256(raw.encode()).hexdigest()[:32]


class Identity:
    def __init__(self, root: Path = ROOT) -> None:
        self.root = Path(root)
        self.dir = self.root / "keys"
        self.lic = self.dir / "license.json"
        self.key = self.dir / ".identity.key"

    def _secret(self) -> bytes:
        self.dir.mkdir(parents=True, exist_ok=True)
        if not self.key.exists():
            self.key.write_text(secrets.token_hex(32), encoding="utf-8")
        return bytes.fromhex(self.key.read_text(encoding="utf-8").strip())

    def _sign(self, payload: dict) -> str:
        body = json.dumps(payload, sort_keys=True, ensure_ascii=False).encode()
        return hmac.new(self._secret(), body, hashlib.sha256).hexdigest()

    def _write(self, payload: dict) -> dict:
        payload["sig"] = self._sign(payload)
        self.lic.write_text(json.dumps(payload, ensure_ascii=False, indent=1), encoding="utf-8")
        return payload

    def ensure(self) -> dict:
        cid, hid = container_id(self.root), host_id()
        if not self.lic.exists():
            return self._write({"instance_id": uuid.uuid4().hex[:12], "kind": "original",
                                "copy_index": 1, "container": cid, "host": hid,
                                "created": datetime.now(timezone.utc).isoformat(timespec="seconds")})
        data = json.loads(self.lic.read_text(encoding="utf-8"))
        sig = data.pop("sig", "")
        if not hmac.compare_digest(sig, self._sign(data)):
            data["status"] = "tampered"
            return data
        if data.get("container") != cid:
            data = self._write({"instance_id": uuid.uuid4().hex[:12], "kind": "copy",
                                "copy_index": int(data.get("copy_index", 1)) + 1,
                                "container": cid, "host": hid,
                                "source": "copy",
                                "created": datetime.now(timezone.utc).isoformat(timespec="seconds")})
        return data
