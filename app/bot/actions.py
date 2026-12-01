# -*- coding: utf-8 -*-
"""Опасные команды: код подтверждения, срок 10 минут, dry-run по умолчанию."""
from __future__ import annotations
import json
import secrets
import time
from pathlib import Path

from app.core import updater, wipe

TTL = 600


def _path(root: Path) -> Path:
    return Path(root) / "data" / "pending.json"


def _load(root: Path) -> dict:
    path = _path(root)
    return json.loads(path.read_text(encoding="utf-8")) if path.exists() else {}


def _save(root: Path, data: dict) -> None:
    path = _path(root)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(data, ensure_ascii=False), encoding="utf-8")


def request(root: Path, kind: str, params: dict | None = None) -> dict:
    """kind: delete | wipe | update | patch. Возвращает код и срок."""
    code = f"{secrets.randbelow(1_000_000):06d}"
    data = _load(root)
    data[code] = {"kind": kind, "params": params or {}, "ts": time.time()}
    _save(root, data)
    return {"code": code, "ttl": TTL, "kind": kind,
            "text": f"код {code} на {TTL // 60} минут; подтвердить: /{kind} confirm {code}"}


def confirm(root: Path, code: str) -> dict:
    data = _load(root)
    item = data.get(code)
    if not item:
        return {"ok": False, "text": "код неверный или истёк"}
    if time.time() - item["ts"] > TTL:
        data.pop(code, None)
        _save(root, data)
        return {"ok": False, "text": "код истёк"}
    kind, params = item["kind"], item.get("params", {})
    if kind in ("delete", "wipe"):
        res = wipe.execute(Path(root), mode="program" if kind == "delete" else "all")
        text = f"удалено объектов: {res.get('removed', 0)}"
    elif kind == "update":
        text = f"обновление: dry-run={params.get('dry_run', True)} (источник не задан)"
    else:
        text = f"патч: dry-run={params.get('dry_run', True)}"
    data.pop(code, None)
    _save(root, data)
    return {"ok": True, "text": text}


def preview(root: Path, kind: str) -> str:
    if kind in ("delete", "wipe"):
        mode = "program" if kind == "delete" else "all"
        targets = wipe.plan(Path(root), mode)
        return f"{kind}: будет удалено {len(targets)} объектов (dry-run)"
    if kind == "update":
        m = updater.make_manifest(Path(root), "code", "local")
        return f"update: файлов кода {len(m['files'])} (dry-run)"
    return "patch: укажите файл (dry-run)"
