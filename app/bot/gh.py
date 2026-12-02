# -*- coding: utf-8 -*-
"""Постоянное хранилище состояния бота в репозитории (Contents API).

Зачем: у бесплатного Render диск эфемерный — контейнер перезапускается, файлы
пропадают (проверено 03.12.2026: алерт исчез после пересборки). Репозиторий живёт
всегда, поэтому алерты и список наблюдения храним коммитом через GitHub API.
Токен — только из переменной окружения GITHUB_TOKEN; без него работаем локальным файлом.
"""
from __future__ import annotations

import base64
import json
import os
import urllib.request

API = "https://api.github.com"
REPO = "timok92/trade-portable-bot"
BRANCH = "master"


def _token() -> str:
    return os.environ.get("GITHUB_TOKEN", "").strip()


def enabled() -> bool:
    return bool(_token())


def _request(method: str, path: str, payload: dict | None = None) -> tuple[int, dict]:
    url = f"{API}/repos/{REPO}/contents/{path}" + (f"?ref={BRANCH}" if method == "GET" else "")
    data = json.dumps(payload).encode() if payload else None
    req = urllib.request.Request(url, data=data, method=method)
    req.add_header("Authorization", f"Bearer {_token()}")
    req.add_header("Accept", "application/vnd.github+json")
    req.add_header("User-Agent", "trade-portable-bot")
    if data:
        req.add_header("Content-Type", "application/json")
    try:
        with urllib.request.urlopen(req, timeout=20) as resp:
            return resp.status, json.loads(resp.read().decode() or "{}")
    except urllib.error.HTTPError as exc:
        return exc.code, {}


def read(path: str) -> dict | None:
    if not enabled():
        return None
    code, data = _request("GET", path)
    if code != 200 or not data.get("content"):
        return None
    try:
        return json.loads(base64.b64decode(data["content"]).decode())
    except (ValueError, KeyError):
        return None


def write(path: str, payload: dict, message: str) -> bool:
    if not enabled():
        return False
    code, data = _request("GET", path)
    sha = data.get("sha") if code == 200 else None
    body = {"message": message, "branch": BRANCH,
            "content": base64.b64encode(json.dumps(payload, ensure_ascii=False, indent=1).encode()).decode()}
    if sha:
        body["sha"] = sha
    code, _ = _request("PUT", path, body)
    return code in (200, 201)
