# -*- coding: utf-8 -*-
"""Развёртывание бота 24/7 одной командой: GitHub (PAT) -> репозиторий -> FadeHost -> webhook.

Почему так: FadeHost уже держит бот заявок (bot_1774ce25…), деплой идёт из Git-репозитория,
поэтому нужен GitHub. Токен добывается из живой сессии Edge по CDP (порт 9222),
пароль не запрашивается и не хранится.

    python tools/deploy_cloud.py check   # авторизован ли GitHub в Edge
    python tools/deploy_cloud.py token   # создать PAT (repo+workflow) и сохранить в deploy/keys.env
    python tools/deploy_cloud.py repo    # создать репозиторий и запушить код
    python tools/deploy_cloud.py host    # создать приложение на FadeHost, env, деплой, webhook, /health
    python tools/deploy_cloud.py all     # всё по порядку (пропускает уже сделанное)
"""
from __future__ import annotations

import json
import os
import re
import subprocess
import sys
import time
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
KEYS = ROOT / "deploy" / "keys.env"
REPO_NAME = "trade-portable-bot"
APP_NAME = "trade-portable-bot"
CDP = "http://127.0.0.1:9222"


# ---------- утилиты ----------
def log(msg: str) -> None:
    print(msg, flush=True)


def read_keys() -> dict:
    out = {}
    if KEYS.exists():
        for line in KEYS.read_text(encoding="utf-8").splitlines():
            line = line.strip()
            if line and not line.startswith("#") and "=" in line:
                k, v = line.split("=", 1)
                out[k.strip()] = v.strip()
    return out


def write_keys(data: dict) -> None:
    KEYS.parent.mkdir(parents=True, exist_ok=True)
    lines = ["# создано tools/deploy_cloud.py — в git не попадает"]
    lines += [f"{k}={v}" for k, v in data.items()]
    KEYS.write_text("\n".join(lines) + "\n", encoding="utf-8")


def api(url: str, token: str, method: str = "GET", payload: dict | None = None) -> tuple[int, dict]:
    body = json.dumps(payload).encode() if payload is not None else None
    req = urllib.request.Request(url, data=body, method=method)
    req.add_header("Authorization", f"Bearer {token}")
    req.add_header("Accept", "application/vnd.github+json")
    req.add_header("User-Agent", "trade-portable-deploy")
    if body:
        req.add_header("Content-Type", "application/json")
    try:
        with urllib.request.urlopen(req, timeout=30) as r:
            return r.status, json.loads(r.read().decode() or "{}")
    except urllib.error.HTTPError as e:
        return e.code, json.loads(e.read().decode() or "{}")


def sh(cmd: list[str], cwd: Path | None = None, timeout: int = 180) -> tuple[int, str]:
    p = subprocess.run(cmd, cwd=str(cwd or ROOT), capture_output=True, text=True, timeout=timeout)
    return p.returncode, (p.stdout or "") + (p.stderr or "")


def tele_values() -> tuple[str, str]:
    """Токен бота и ID владельца берём из общего хранилища ключей, не из чата."""
    src = Path(r"C:\Ключи\keys.env")
    env = {}
    if src.exists():
        for line in src.read_text(encoding="utf-8", errors="ignore").splitlines():
            if "=" in line and not line.strip().startswith("#"):
                k, v = line.split("=", 1)
                env[k.strip()] = v.strip()
    return env.get("TELEGRAM_BOT_TOKEN", ""), env.get("TELEGRAM_ALLOWED_IDS", "")


# ---------- шаги ----------
def step_check() -> bool:
    from playwright.sync_api import sync_playwright

    with sync_playwright() as p:
        try:
            b = p.chromium.connect_over_cdp(CDP)
        except Exception as exc:  # noqa: BLE001
            log(f"CDP недоступен: {exc}")
            return False
        ctx = b.contexts[0]
        pg = ctx.new_page()
        pg.goto("https://github.com/settings/tokens", wait_until="domcontentloaded", timeout=45000)
        time.sleep(2)
        url = pg.url
        pg.close()
    if "/login" in url:
        log("GitHub: НЕ авторизован (редирект на /login)")
        return False
    log(f"GitHub: авторизован ({url})")
    return True


def step_token() -> str:
    """Создаёт classic PAT со scope repo+workflow и возвращает его."""
    from playwright.sync_api import sync_playwright

    keys = read_keys()
    if keys.get("GITHUB_TOKEN"):
        code, data = api("https://api.github.com/user", keys["GITHUB_TOKEN"])
        if code == 200:
            log(f"токен уже есть и рабочий: {data.get('login')}")
            return keys["GITHUB_TOKEN"]

    with sync_playwright() as p:
        b = p.chromium.connect_over_cdp(CDP)
        pg = b.contexts[0].new_page()
        pg.goto("https://github.com/settings/tokens/new", wait_until="domcontentloaded", timeout=45000)
        time.sleep(2)
        if "/login" in pg.url:
            raise RuntimeError("GitHub не авторизован — войдите в открытом окне Edge")

        pg.fill("#oauth_access_description", "trade-portable-bot")
        for sel in ("#oauth_access_expiration", "select[name='expiration']"):
            try:
                pg.select_option(sel, "30")
                break
            except Exception:  # noqa: BLE001
                continue
        checked = []
        for scope in ("repo", "workflow"):
            for sel in (f"#{scope}", f"input[type=checkbox][value='{scope}']", f"input[name='scopes[]'][value='{scope}']"):
                try:
                    pg.check(sel, timeout=2500)
                    checked.append(scope)
                    break
                except Exception:  # noqa: BLE001
                    continue
        log(f"scopes отмечены: {checked or 'НЕ НАЙДЕНЫ'}")
        for sel in ("button:has-text('Generate token')", "input[value='Generate token']", "button[type=submit]"):
            try:
                pg.click(sel, timeout=4000)
                break
            except Exception:  # noqa: BLE001
                continue
        time.sleep(3)
        token = ""
        for sel in ("#new-oauth-token", "code#new-oauth-token", "input#new-oauth-token"):
            try:
                v = pg.input_value(sel, timeout=2500) if pg.query_selector(sel) and pg.query_selector(sel).evaluate("e=>e.tagName") == "INPUT" else pg.inner_text(sel)
                if v and v.startswith(("ghp_", "github_pat_")):
                    token = v.strip()
                    break
            except Exception:  # noqa: BLE001
                continue
        if not token:
            m = re.search(r"(ghp_[A-Za-z0-9]{30,}|github_pat_[A-Za-z0-9_]{20,})", pg.content())
            token = m.group(1) if m else ""
        pg.close()

    if not token:
        raise RuntimeError("токен не найден на странице — изменился интерфейс GitHub")
    keys["GITHUB_TOKEN"] = token
    write_keys(keys)
    code, data = api("https://api.github.com/user", token)
    log(f"токен создан, пользователь: {data.get('login') if code == 200 else code}")
    return token


def step_repo(token: str) -> str:
    code, me = api("https://api.github.com/user", token)
    if code != 200:
        raise RuntimeError(f"GitHub API /user -> {code}")
    user = me["login"]
    full = f"{user}/{REPO_NAME}"
    code, repo = api(f"https://api.github.com/repos/{full}", token)
    if code == 404:
        code, repo = api("https://api.github.com/user/repos", token, "POST",
                         {"name": REPO_NAME, "private": False,
                          "description": "trade-portable: торговый терминал + бот 24/7"})
    log(f"репозиторий: {full} ({'создан' if code == 201 else 'есть'})")

    remote = f"https://{token}@github.com/{full}.git"
    sh(["git", "remote", "remove", "origin"])
    code, out = sh(["git", "remote", "add", "origin", remote])
    if code != 0:
        raise RuntimeError(out)
    code, out = sh(["git", "add", "-A"])
    sh(["git", "-c", "user.name=trade-portable", "-c", "user.email=bot@local", "commit", "-m",
        "deploy: cloud bot (webhook 24/7)"])
    code, out = sh(["git", "push", "-u", "origin", "HEAD:master", "--force"], timeout=300)
    log("push: " + ("ок" if code == 0 else out[-300:]))
    if code != 0:
        raise RuntimeError("push не прошёл")
    return f"https://github.com/{full}"


def step_host(repo_url: str) -> str:
    keys = read_keys()
    tg, ids = tele_values()
    secret = keys.get("BOT_WEBHOOK_SECRET") or os.urandom(12).hex()
    keys["BOT_WEBHOOK_SECRET"] = secret
    write_keys(keys)

    code, out = sh(["npx.cmd", "--yes", "fadehost", "apps", "list", "--json"], timeout=180)
    app_id = ""
    try:
        data = json.loads(out[out.index("["):]) if "[" in out else []
        for app in data:
            if app.get("name") == APP_NAME:
                app_id = app.get("id") or ""
    except Exception:  # noqa: BLE001
        pass

    if not app_id:
        cmd = ["npx.cmd", "--yes", "fadehost", "apps", "create",
               "--repo", repo_url, "--name", APP_NAME, "--runtime", "python",
               "--kind", "telegram", "--tier", "free",
               "--start-command", "python tools/bot_webhook.py",
               "--web-address", APP_NAME, "--port", "8080",
               "--env", f"TELEGRAM_BOT_TOKEN={tg}",
               "--env", f"TELEGRAM_ALLOWED_IDS={ids}",
               "--env", f"BOT_WEBHOOK_SECRET={secret}"]
        code, out = sh(cmd, timeout=600)
        log(out[-600:])
        code, out = sh(["npx.cmd", "--yes", "fadehost", "apps", "list", "--json"], timeout=180)
        try:
            data = json.loads(out[out.index("["):]) if "[" in out else []
            for app in data:
                if app.get("name") == APP_NAME:
                    app_id = app.get("id") or ""
        except Exception:  # noqa: BLE001
            pass
    if not app_id:
        raise RuntimeError("приложение не создалось на FadeHost")

    code, out = sh(["npx.cmd", "--yes", "fadehost", "apps", "status", app_id, "--json"], timeout=180)
    log("status: " + out[-400:])
    url = f"https://{APP_NAME}.fadehost.app"

    code, out = sh([sys.executable, "tools/bot_webhook.py", "--set-webhook", f"{url}/tg/{secret}"], timeout=120)
    log("webhook: " + out.strip()[-200:])
    for i in range(20):
        code, out = sh([sys.executable, "-c",
                        f"import urllib.request;print(urllib.request.urlopen('{url}/health',timeout=10).read().decode())"], timeout=60)
        if code == 0 and "ok" in out.lower():
            log("health: " + out.strip()[:120])
            break
        time.sleep(15)
    return url


def main() -> int:
    stage = sys.argv[1] if len(sys.argv) > 1 else "all"
    if stage in ("check", "all") and not step_check():
        log("СТОП: нужен вход в GitHub в открытом окне Edge")
        return 2
    if stage == "check":
        return 0
    token = step_token()
    repo_url = step_repo(token) if stage in ("repo", "all") else f"https://github.com/{api('https://api.github.com/user', token)[1]['login']}/{REPO_NAME}"
    if stage == "token":
        return 0
    if stage in ("host", "all"):
        log("URL: " + step_host(repo_url))
    return 0


if __name__ == "__main__":
    sys.exit(main())
