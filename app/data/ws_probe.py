# -*- coding: utf-8 -*-
"""Проверка WebSocket-каналов без сторонних библиотек: TCP + HTTP Upgrade = 101.

Нужна, чтобы честно знать, какой поток доступен с этой машины, а не обещать Binance,
который в РФ отвечает 451 (проверено 02.12.2026).
"""
from __future__ import annotations
import base64
import os
import socket
import ssl

ENDPOINTS = {
    "okx": ("ws.okx.com", 8443, "/ws/v5/public"),
    "kraken": ("ws.kraken.com", 443, "/v2"),
    "binance": ("stream.binance.com", 9443, "/ws/btcusdt@trade"),
    "bybit": ("stream.bybit.com", 443, "/v5/public/spot"),
}


def probe(name: str, timeout: float = 6.0) -> dict:
    host, port, path = ENDPOINTS[name]
    key = base64.b64encode(os.urandom(16)).decode()
    req = (f"GET {path} HTTP/1.1\r\nHost: {host}\r\nUpgrade: websocket\r\n"
           f"Connection: Upgrade\r\nSec-WebSocket-Key: {key}\r\n"
           f"Sec-WebSocket-Version: 13\r\n\r\n")
    ctx = ssl.create_default_context()
    try:
        with socket.create_connection((host, port), timeout=timeout) as raw:
            with ctx.wrap_socket(raw, server_hostname=host) as tls:
                tls.sendall(req.encode())
                head = tls.recv(256).decode("latin-1", "replace")
        status = head.split("\r\n", 1)[0]
        return {"ws": name, "ok": " 101 " in status or status.endswith("101"),
                "status": status.strip()}
    except Exception as exc:
        return {"ws": name, "ok": False, "status": f"{type(exc).__name__}: {exc}"[:90]}


if __name__ == "__main__":
    for name in ENDPOINTS:
        print(probe(name))
