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
BRANCH = "state"          # состояние живёт в отдельной ветке: код и данные не конфликтуют
BASE = "master"


def _token() -> str:
    return os.environ.get("GITHUB_TOKEN", "").strip()


def enabled() -> bool:
    return bool(_token())


def ensure_branch() -> bool:
    """Ветка состояния создаётся один раз от master."""
    code, _ = _raw("GET", f"/repos/{REPO}/branches/{BRANCH}")
    if code == 200:
        return True
    code, data = _raw("GET", f"/repos/{REPO}/git/ref/heads/{BASE}")
    sha = ((data or {}).get("object") or {}).get("sha")
    if not sha:
        return False
    code, _ = _raw("POST", f"/repos/{REPO}/git/refs",
                   {"ref": f"refs/heads/{BRANCH}", "sha": sha})
    return code in (200, 201)


def _raw(method: str, path: str, payload: dict | None = None) -> tuple[int, dict]:
    url = API + path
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
    """Запись файла в ветку состояния. Гонка «файл уже есть, sha не знали» — повтор с sha."""
    if not enabled():
        return False
    ensure_branch()
    content = base64.b64encode(json.dumps(payload, ensure_ascii=False, indent=1).encode()).decode()
    for attempt in (1, 2):
        code, data = _request("GET", path)
        sha = data.get("sha") if code == 200 else None
        body = {"message": message, "branch": BRANCH, "content": content}
        if sha:
            body["sha"] = sha
        code, _ = _request("PUT", path, body)
        if code in (200, 201):
            return True
        if attempt == 1:
            ensure_branch()
    return False
