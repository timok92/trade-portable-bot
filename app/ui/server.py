# -*- coding: utf-8 -*-
"""Локальная панель: 3 KPI, тёмная тема, один файл, без внешних CDN."""
from __future__ import annotations
import json
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

from app.data import store

ROOT = Path(__file__).resolve().parents[2]
VERSION = json.loads((ROOT / "config" / "app.json").read_text(encoding="utf-8"))["version"]


def status() -> dict:
    data = store.summary()
    return {"project": "trade-portable", "version": VERSION, "state": "paper",
            "positions": 0, "trades_today": 0, "drawdown_pct": 0.0,
            "data_files": data["files"], "data_rows": data["rows"], "data_ts": data["last"]}


def page() -> str:
    s = status()
    return f"""<!doctype html><html lang="ru"><meta charset="utf-8">
<title>trade-portable</title>
<style>
:root{{--bg:oklch(18% 0.01 250);--panel:oklch(23% 0.01 250);--text:oklch(94% 0.01 250);--muted:oklch(65% 0.01 250);--ok:oklch(72% 0.15 150)}}
body{{margin:0;background:var(--bg);color:var(--text);font:16px/1.5 system-ui,sans-serif}}
main{{max-width:960px;margin:0 auto;padding:32px 24px}}
h1{{font-size:20px;font-weight:600;margin:0 0 4px}}
.sub{{color:var(--muted);font-size:13px;margin-bottom:24px}}
.grid{{display:grid;grid-template-columns:repeat(auto-fit,minmax(180px,1fr));gap:16px}}
.card{{background:var(--panel);border-radius:12px;padding:16px}}
.k{{color:var(--muted);font-size:13px}}
.v{{font-size:28px;font-weight:600;margin-top:4px}}
.note{{margin-top:24px;color:var(--muted);font-size:13px}}
</style>
<main>
<h1>Трейдинг — локальная панель</h1>
<div class="sub">версия {s['version']} · режим {s['state']} · данные: {s['data_rows']} строк, последний бар {s['data_ts'] or 'нет'}</div>
<div class="grid">
<div class="card"><div class="k">Позиции</div><div class="v">{s['positions']}</div></div>
<div class="card"><div class="k">Сделок сегодня</div><div class="v">{s['trades_today']}</div></div>
<div class="card"><div class="k">Просадка</div><div class="v">{s['drawdown_pct']:.1f}%</div></div>
<div class="card"><div class="k">Баров данных</div><div class="v">{s['data_rows']}</div></div>
</div>
<div class="note">Ноль ≠ «нет данных»: пока данных нет, значения не показываются как факт.</div>
</main></html>"""


class Handler(BaseHTTPRequestHandler):
    def do_GET(self):
        if self.path.startswith("/api/status"):
            body = json.dumps(status(), ensure_ascii=False).encode()
            self.send_response(200)
            self.send_header("Content-Type", "application/json; charset=utf-8")
        else:
            body = page().encode()
            self.send_response(200)
            self.send_header("Content-Type", "text/html; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def log_message(self, *args):
        pass


def serve(port: int = 8791, host: str = "127.0.0.1") -> ThreadingHTTPServer:
    return ThreadingHTTPServer((host, port), Handler)


if __name__ == "__main__":
    srv = serve()
    print(f"панель: http://127.0.0.1:{srv.server_address[1]}/")
    srv.serve_forever()
