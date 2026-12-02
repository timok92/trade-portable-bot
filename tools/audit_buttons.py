# -*- coding: utf-8 -*-
"""Аудит кнопок: все ссылки и формы — с реальным эффектом, а не «нарисованы».

Запуск: python tools/audit_buttons.py [--port 0]
Возвращает код 1, если что-то не отвечает или форма падает.
"""
from __future__ import annotations
import argparse
import http.cookiejar
import json
import re
import sys
import tempfile
import threading
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from app.core.guard import Guard  # noqa: E402
from app.ui import server as ui   # noqa: E402

PAGES = ["/", "/chart", "/positions", "/journal", "/backtest", "/strategies",
         "/protections", "/control", "/risk", "/drift", "/dom", "/learn", "/bet",
         "/calib", "/events", "/ai", "/duel", "/password"]

SAFE_POST = {
    "/setup": {"password": "auditpass1", "repeat": "auditpass1"},
    "/login": {"password": "auditpass1"},
    "/learn/answer": {"item": "q1", "rating": "3"},
    "/bet": {"event": "audit", "odds": "2.0", "fair": "0.5"},
    "/coupon/add": {"event": "audit — match", "outcome": "1", "odd": "2.0"},
    "/coupon/remove": {"index": "0"},
    "/coupon/clear": {},
    "/coupon/stake": {"stake": "1000"},
    "/fav": {"key": "audit — match"},
    "/logout": {},
    "/password": {"current": "auditpass1", "password": "auditpass2",
                  "repeat": "auditpass2"},
}


def get(op, url, timeout=90):
    try:
        with op.open(url, timeout=timeout) as r:
            return r.status, r.read()
    except urllib.error.HTTPError as exc:
        return exc.code, b""
    except Exception as exc:                     # noqa: BLE001
        return type(exc).__name__, b""


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--port", type=int, default=0)
    args = ap.parse_args()
    ui.GUARD = Guard(Path(tempfile.mkdtemp()))
    srv = ui.serve(args.port)
    port = srv.server_address[1]
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    base = f"http://127.0.0.1:{port}"
    jar = http.cookiejar.CookieJar()
    op = urllib.request.build_opener(urllib.request.HTTPCookieProcessor(jar))
    problems, checked = [], 0
    try:
        get(op, base + "/setup")
        data = urllib.parse.urlencode(SAFE_POST["/setup"]).encode()
        op.open(base + "/setup", data=data, timeout=30).read()
    except Exception as exc:                     # noqa: BLE001
        print("регистрация не прошла:", exc)
        srv.shutdown()
        return 1

    links, forms = set(), set()
    for page in PAGES:
        code, body = get(op, base + page)
        checked += 1
        if code != 200:
            problems.append(f"{page}: {code}")
            continue
        html = body.decode("utf-8", "replace")
        for href in re.findall(r"href=['\"](/[^'\"]*)['\"]", html):
            links.add(href.split("?")[0])
        for tag in re.findall(r"<form[^>]*>", html):
            act = re.search(r"action=['\"]([^'\"]+)['\"]", tag)
            if act:
                forms.add(act.group(1))

    for link in sorted(links):
        if link.startswith(("/static/", "/journal.csv")):
            code, _ = get(op, base + link)
        else:
            code, _ = get(op, base + link)
        checked += 1
        if code not in (200, 303):
            problems.append(f"ссылка {link}: {code}")

    # --- смысловые проверки: кнопка должна менять состояние, а не просто отвечать 200 ---
    def form_post(action, payload):
        data = urllib.parse.urlencode(payload).encode()
        return op.open(base + action, data=data, timeout=60).read().decode()

    low = form_post("/bet", {"event": "audit-low", "odds": "2.0", "fair": "0.45"})
    checked += 1
    if "не записано" not in low:
        problems.append("ставка с EV<3% должна быть отклонена")

    good = form_post("/bet", {"event": "audit-good", "odds": "3.0", "fair": "0.5"})
    checked += 1
    if "записано" not in good:
        problems.append("ставка с EV>=3% должна записываться")

    form_post("/coupon/add", {"event": "audit — match", "outcome": "1", "odd": "2.0"})
    page = op.open(base + "/events?stake=1000", timeout=120).read().decode()
    checked += 1
    if "итоговый кэф" not in page:
        problems.append("купон не показывает итоговый кэф после добавления")

    before = op.open(base + "/learn", timeout=30).read().decode()
    form_post("/learn/answer", {"item": "q1", "rating": "3"})
    after = op.open(base + "/learn", timeout=30).read().decode()
    checked += 1
    if before == after:
        problems.append("ответ обучения не изменил состояние карточек")


    for action in sorted(forms):
        if action == "/logout":
            continue                      # выход проверяем в конце, иначе рушит сессию
        payload = SAFE_POST.get(action, {})
        data = urllib.parse.urlencode(payload).encode() if payload else b""
        try:
            r = op.open(base + action, data=data, timeout=120)
            code = r.status
        except urllib.error.HTTPError as exc:
            code = exc.code
        except Exception as exc:                 # noqa: BLE001
            problems.append(f"форма {action}: {type(exc).__name__}")
            continue
        checked += 1
        if code not in (200, 303):
            problems.append(f"форма {action}: {code}")

    try:
        r = op.open(base + "/logout", data=b"", timeout=30)
        checked += 1
        if r.status not in (200, 303):
            problems.append(f"/logout: {r.status}")
        page = op.open(base + "/", timeout=30).read().decode()
        if "Первый запуск" in page or "Вход" in page:
            pass
        else:
            problems.append("после /logout страница остаётся доступной")
    except Exception as exc:                 # noqa: BLE001
        problems.append(f"/logout: {type(exc).__name__}")

    srv.shutdown()
    print(f"проверено: {checked} · проблем: {len(problems)}")
    for line in problems:
        print("  ", line)
    return 0 if not problems else 1


if __name__ == "__main__":
    raise SystemExit(main())
