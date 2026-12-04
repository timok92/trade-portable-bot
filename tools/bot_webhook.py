# -*- coding: utf-8 -*-
"""Бот в режиме webhook: живёт на любом бесплатном хостинге, ПК не нужен.

Зачем два режима: long polling работает только пока включён ПК, а бот заявок должен
отвечать всегда. Здесь — обычный HTTP-сервер на stdlib: Telegram сам шлёт сюда апдейты.
Локальный ПК при этом остаётся исполнителем торговых команд: если его данные устарели,
бот честно пишет «сервер офлайн», а не показывает старые цифры.

Запуск локально:   python tools/bot_webhook.py --port 8080 --secret s3cr3t
Поставить webhook: python tools/bot_webhook.py --set-webhook https://host/tg/s3cr3t
"""
from __future__ import annotations
import argparse
import json
import os
import sys
import time
import urllib.request
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from app.bot import env as bot_env            # noqa: E402
from app.bot.handlers import handle           # noqa: E402


def secret() -> str:
    return os.environ.get("BOT_WEBHOOK_SECRET") or "change-me"


def tg_secret() -> str:
    """Секрет заголовка Telegram: производный от токена бота.

    Так секрет не нужно хранить в репозитории и не нужно читать из панели хостинга:
    Telegram присылает его в X-Telegram-Bot-Api-Secret-Token, мы сравниваем.
    """
    import hashlib
    tok = bot_env.token() or ""
    return hashlib.sha256(f"tg-hook:{tok}".encode()).hexdigest()[:32]


def path_ok(path: str, headers) -> bool:
    if path.startswith(f"/tg/{secret()}"):
        return True
    if path.rstrip("/") in ("/tg", "/tg/hook"):
        return (headers.get("X-Telegram-Bot-Api-Secret-Token") or "") == tg_secret()
    return False


STARTED = time.time()
_HEALTH_CACHE: dict = {"ts": 0.0, "data": {}}
_HEALTH_TTL = 60.0
_REFRESHING = {"on": False}


def _refresh_health() -> None:
    """Тяжёлые проверки — в фоне, чтобы /health отвечал мгновенно (таймаут Render 5 с)."""
    _REFRESHING["on"] = True
    try:
        _HEALTH_CACHE["data"] = check_alerts()
        _HEALTH_CACHE["ts"] = time.time()
    except Exception:                       # noqa: BLE001 — не роняем health из-за сети
        pass
    finally:
        _REFRESHING["on"] = False


def cached_alerts() -> dict:
    fresh = time.time() - _HEALTH_CACHE["ts"] < _HEALTH_TTL
    if not fresh and not _REFRESHING["on"]:
        import threading
        threading.Thread(target=_refresh_health, daemon=True).start()
    return _HEALTH_CACHE["data"] or {"total": 0, "fired": 0, "quotes": 0, "error": "обновляется"}
STATS = {"requests": 0, "errors": 0, "total_ms": 0.0}


def note(begin: float, ok: bool) -> None:
    """Метрики без внешних сервисов: по ним видно и скорость, и ошибки."""
    STATS["requests"] += 1
    STATS["total_ms"] += (time.time() - begin) * 1000
    if not ok:
        STATS["errors"] += 1


def health_payload() -> dict:
    avg = (STATS["total_ms"] / STATS["requests"]) if STATS["requests"] else 0.0
    return {"ok": True, "mode": "webhook", "uptime_s": int(time.time() - STARTED),
            "requests": STATS["requests"], "errors": STATS["errors"],
            "avg_ms": round(avg, 1)}


def check_alerts() -> dict:
    """Проверка алертов при пинге /health: отдаёт счётчики, чтобы было видно, что происходит."""
    info = {"total": 0, "fired": 0, "quotes": 0, "error": ""}
    try:
        from app.bot import alerts as bot_alerts
        from app.data import moex_catalog
        rows = bot_alerts.rows()
        info["total"] = len(rows)
        quotes = moex_catalog.quotes()
        info["quotes"] = len([k for k in quotes if not k.startswith("_")])
        # история кэфов копится и при выключенном ПК: /health дёргает keepalive каждые 10 мин.
        # Сначала Pinnacle (без ключа), затем The Odds API — если ключ задан.
        from app.bet import history as odds_hist
        info["odds_points"] = 0
        info["odds_reason"] = ""
        rows = []
        try:
            from app.bet import liveodds
            rows = liveodds.live_moneyline(20)
        except Exception as exc:                           # noqa: BLE001
            info["odds_reason"] = f"pinnacle: {type(exc).__name__}"
        if not rows:
            try:
                from app.bet import oddsapi
                rows = oddsapi.best_lines((
                    ("soccer_epl", "Англия. Премьер-лига"),
                    ("soccer_italy_serie_a", "Италия. Серия A"),
                ))
                if not rows:
                    info["odds_reason"] = (info["odds_reason"] + "; " if info["odds_reason"] else "") +                         "oddsapi: пусто (" + oddsapi.available()[1] + ")"
            except Exception as exc:                       # noqa: BLE001
                info["odds_reason"] = (info["odds_reason"] + "; " if info["odds_reason"] else "") +                     f"oddsapi: {type(exc).__name__}"
        try:
            info["odds_points"] = odds_hist.record(rows) if rows else 0
        except Exception as exc:                           # noqa: BLE001
            info["odds_reason"] = f"history: {type(exc).__name__}"
        fired = bot_alerts.check(quotes)
        info["fired"] = len(fired)
        token = bot_env.token()
        ids = sorted(bot_env.allowed_ids())
        if not (token and ids):
            return info
        import urllib.request
        for row in fired:
            body = json.dumps({"chat_id": ids[0], "text": bot_alerts.text_for(row),
                               "parse_mode": "HTML"}).encode()
            req = urllib.request.Request(f"https://api.telegram.org/bot{token}/sendMessage",
                                         data=body, headers={"Content-Type": "application/json"})
            try:
                urllib.request.urlopen(req, timeout=15).read()
            except Exception:                                  # noqa: BLE001
                pass
    except Exception as exc:                                   # noqa: BLE001
        info["error"] = type(exc).__name__ + ": " + str(exc)[:80]
    return info


def set_commands() -> None:
    """Меню команд в клиенте Telegram — как /start-меню у бота заявок."""
    token = bot_env.token()
    if not token:
        raise SystemExit("нет TELEGRAM_BOT_TOKEN")
    commands = [
        {"command": "start", "description": "меню и приветствие"},
        {"command": "quotes", "description": "котировки списка наблюдения"},
        {"command": "quote", "description": "карточка инструмента: /quote SBER"},
        {"command": "forecast", "description": "прогноз по свечам"},
        {"command": "alert", "description": "алерт по цене: /alert SBER 320 above"},
        {"command": "alerts", "description": "мои алерты"},
        {"command": "news", "description": "новости и поиск по активу"},
        {"command": "portfolio", "description": "капиталы и позиции"},
        {"command": "paper", "description": "тестовый капитал"},
        {"command": "status", "description": "версия, режим, свежесть данных"},
        {"command": "help", "description": "все команды"},
    ]
    body = json.dumps({"commands": commands}).encode()
    req = urllib.request.Request(f"https://api.telegram.org/bot{token}/setMyCommands",
                                 data=body, headers={"Content-Type": "application/json"})
    print(urllib.request.urlopen(req, timeout=20).read().decode())


def reply(update: dict) -> tuple[int, str]:
    msg = update.get("message") or {}
    chat = (msg.get("chat") or {}).get("id")
    if chat is None:
        call = update.get("callback_query") or {}
        chat = ((call.get("message") or {}).get("chat") or {}).get("id")
        if call:
            text = (call.get("data") or "").removeprefix("cmd:")
            update = {"message": {"chat": {"id": chat}, "text": text}}
    if chat is None:
        return 200, "ignored"
    allowed = bot_env.allowed_ids()
    if allowed and chat not in allowed:
        return 200, "ignored"
    begin = time.time()
    result = handle(update) or "нет ответа"
    markup = None
    if isinstance(result, dict):
        text, markup = result.get("text", ""), result.get("markup")
    else:
        text = str(result)
    token = bot_env.token()
    if token:
        payload = {"chat_id": chat, "text": text[:4096], "parse_mode": "HTML",
                   "disable_web_page_preview": True}
        if markup:
            payload["reply_markup"] = markup
        body = json.dumps(payload).encode()
        req = urllib.request.Request(f"https://api.telegram.org/bot{token}/sendMessage",
                                     data=body, headers={"Content-Type": "application/json"})
        last = None
        for attempt in (1, 2):
            try:
                urllib.request.urlopen(req, timeout=15).read()
                last = None
                break
            except Exception as exc:               # noqa: BLE001 — сеть Telegram
                last = exc
                time.sleep(0.4 * attempt)
        if last is not None:
            note(begin, False)
            return 500, "telegram error"
    return 200, "ok"


class Handler(BaseHTTPRequestHandler):
    def _send(self, code: int, text: str) -> None:
        body = text.encode()
        self.send_response(code)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def do_GET(self):                                   # noqa: N802
        if self.path.startswith("/health"):
            info = check_alerts() if "full" in self.path else cached_alerts()
            payload = health_payload()
            payload.update({"alerts_fired": info.get("fired", 0), "alerts": info})
            return self._send(200, json.dumps(payload))
        self._send(404, "{}")

    def do_POST(self):                                  # noqa: N802
        if not path_ok(self.path, self.headers):
            return self._send(403, "{}")
        length = int(self.headers.get("Content-Length") or 0)
        raw = self.rfile.read(length) if length else b"{}"
        try:
            update = json.loads(raw)
        except json.JSONDecodeError:
            return self._send(200, json.dumps({"ok": False}))
        begin = time.time()
        code, state = reply(update)
        note(begin, code == 200)
        self._send(code, json.dumps({"ok": code == 200, "state": state}))

    def log_message(self, *args):
        pass


def set_webhook(url: str) -> None:
    token = bot_env.token()
    if not token:
        raise SystemExit("нет TELEGRAM_BOT_TOKEN")
    body = json.dumps({"url": url, "allowed_updates": ["message", "callback_query"],
                       "secret_token": tg_secret()}).encode()
    req = urllib.request.Request(f"https://api.telegram.org/bot{token}/setWebhook",
                                 data=body, headers={"Content-Type": "application/json"})
    print(urllib.request.urlopen(req, timeout=20).read().decode())


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--port", type=int, default=int(os.environ.get("PORT", "8080")))
    ap.add_argument("--secret", default=secret())
    ap.add_argument("--set-webhook", metavar="URL")
    ap.add_argument("--set-commands", action="store_true", help="меню команд в Telegram")
    ap.add_argument("--selftest", action="store_true", help="проверки без сети")
    args = ap.parse_args()
    os.environ["BOT_WEBHOOK_SECRET"] = args.secret
    if args.set_commands:
        return set_commands() or 0
    if args.selftest:
        from tools.bot_selftest import run as selftest
        return selftest()
    srv = ThreadingHTTPServer(("0.0.0.0", args.port), Handler)
    print(f"webhook: http://0.0.0.0:{args.port}/tg/{args.secret}/  (health: /health)")
    srv.serve_forever()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
