# -*- coding: utf-8 -*-
"""Обновления: подписанный манифест, staging, .bak, boot.marker, откат."""
from __future__ import annotations
import hashlib
import hmac
import json
import shutil
from pathlib import Path

from app.core.identity import Identity

SCOPES = {"code": ["app", "tools"], "config": ["config", "docs"]}


def _sha(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as fh:
        for chunk in iter(lambda: fh.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def make_manifest(root: Path, scope: str = "code", version: str = "0.0.0") -> dict:
    files = []
    for folder in SCOPES[scope]:
        base = Path(root) / folder
        if not base.exists():
            continue
        for path in sorted(base.rglob("*")):
            if path.is_file() and "__pycache__" not in path.parts:
                files.append({"path": str(path.relative_to(root)), "sha256": _sha(path),
                              "size": path.stat().st_size})
    payload = {"version": version, "scope": scope, "files": files}
    sig = hmac.new(Identity(root)._secret(), json.dumps(payload, sort_keys=True).encode(),
                   hashlib.sha256).hexdigest()
    payload["sig"] = sig
    return payload


def verify(root: Path, manifest: dict) -> list[str]:
    bad = []
    for item in manifest.get("files", []):
        path = Path(root) / item["path"]
        if not path.exists():
            bad.append(f"нет {item['path']}")
        elif _sha(path) != item["sha256"]:
            bad.append(f"хэш {item['path']}")
    return bad


def apply_update(root: Path, source: Path, manifest: dict, dry_run: bool = True) -> dict:
    """Копирует source поверх root после проверки; старый код — в .bak."""
    root, source = Path(root), Path(source)
    if dry_run:
        return {"dry_run": True, "files": len(manifest.get("files", []))}
    for item in manifest["files"]:
        src = source / item["path"]
        if not src.exists() or _sha(src) != item["sha256"]:
            return {"error": f"источник не совпал: {item['path']}"}
    backup = root / ".bak"
    if backup.exists():
        shutil.rmtree(backup)
    backup.mkdir()
    for folder in SCOPES[manifest.get("scope", "code")]:
        if (root / folder).exists():
            shutil.copytree(root / folder, backup / folder)
    for item in manifest["files"]:
        dest = root / item["path"]
        dest.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(source / item["path"], dest)
    return {"applied": len(manifest["files"]), "backup": str(backup)}


def rollback(root: Path) -> dict:
    root, backup = Path(root), Path(root) / ".bak"
    if not backup.exists():
        return {"error": "нет .bak"}
    restored = 0
    for folder in backup.iterdir():
        dest = root / folder.name
        if dest.exists():
            shutil.rmtree(dest)
        shutil.copytree(folder, dest)
        restored += 1
    return {"restored": restored}


def boot_mark(root: Path, ok: bool = False) -> int:
    marker = Path(root) / "data" / "boot.marker"
    marker.parent.mkdir(parents=True, exist_ok=True)
    count = 0
    if marker.exists():
        count = int(marker.read_text(encoding="utf-8").strip() or 0)
    marker.write_text("0" if ok else str(count + 1), encoding="utf-8")
    return 0 if ok else count + 1


def failed_starts(root: Path) -> int:
    marker = Path(root) / "data" / "boot.marker"
    return int(marker.read_text(encoding="utf-8").strip() or 0) if marker.exists() else 0


def should_rollback(root: Path, limit: int = 2) -> bool:
    return failed_starts(root) >= limit
