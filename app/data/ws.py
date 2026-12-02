# -*- coding: utf-8 -*-
"""Минимальный WebSocket-клиент на stdlib: рукопожатие, текстовые кадры, ping/pong.

Нужен потому, что биржевые потоки идут только по WebSocket, а тянуть websockets/aiowebsocket
в переносной комплект не хочется: 100 строк против мегабайта зависимостей.
"""
from __future__ import annotations
import base64
import json
import os
import socket
import ssl
import struct
from urllib.parse import urlparse


class WSError(RuntimeError):
    pass


class WS:
    def __init__(self, url: str, timeout: float = 10.0) -> None:
        u = urlparse(url)
        if u.scheme not in ("ws", "wss"):
            raise WSError("нужен ws:// или wss://")
        host = u.hostname or ""
        port = u.port or (443 if u.scheme == "wss" else 80)
        path = (u.path or "/") + (("?" + u.query) if u.query else "")
        raw = socket.create_connection((host, port), timeout=timeout)
        self.sock = (ssl.create_default_context().wrap_socket(raw, server_hostname=host)
                     if u.scheme == "wss" else raw)
        self.sock.settimeout(timeout)
        key = base64.b64encode(os.urandom(16)).decode()
        req = (f"GET {path} HTTP/1.1\r\nHost: {host}\r\nUpgrade: websocket\r\n"
               f"Connection: Upgrade\r\nSec-WebSocket-Key: {key}\r\n"
               f"Sec-WebSocket-Version: 13\r\n\r\n")
        self.sock.sendall(req.encode())
        head = b""
        while b"\r\n\r\n" not in head:
            chunk = self.sock.recv(4096)
            if not chunk:
                raise WSError("соединение закрыто на рукопожатии")
            head += chunk
        first = head.split(b"\r\n", 1)[0]
        if b"101" not in first:
            raise WSError("отказ рукопожатия: " + first.decode("latin-1")[:80])

    def send(self, payload: dict) -> None:
        data = json.dumps(payload).encode()
        mask = os.urandom(4)
        header = bytearray([0x81])
        n = len(data)
        if n < 126:
            header.append(0x80 | n)
        elif n < 65536:
            header.append(0x80 | 126)
            header += struct.pack(">H", n)
        else:
            header.append(0x80 | 127)
            header += struct.pack(">Q", n)
        header += mask
        masked = bytes(b ^ mask[i % 4] for i, b in enumerate(data))
        self.sock.sendall(bytes(header) + masked)

    def _read(self, n: int) -> bytes:
        buf = b""
        while len(buf) < n:
            chunk = self.sock.recv(n - len(buf))
            if not chunk:
                raise WSError("соединение закрыто")
            buf += chunk
        return buf

    def recv(self) -> dict | None:
        b1, b2 = self._read(2)
        opcode = b1 & 0x0F
        length = b2 & 0x7F
        if length == 126:
            length = struct.unpack(">H", self._read(2))[0]
        elif length == 127:
            length = struct.unpack(">Q", self._read(8))[0]
        data = self._read(length)
        if opcode == 0x8:
            raise WSError("сервер закрыл соединение")
        if opcode == 0x9:                      # ping → pong
            self.sock.sendall(bytes([0x8A, 0x80]) + os.urandom(4))
            return None
        if opcode not in (0x1, 0x2):
            return None
        try:
            return json.loads(data.decode("utf-8"))
        except (UnicodeDecodeError, json.JSONDecodeError):
            return None

    def close(self) -> None:
        try:
            self.sock.close()
        except OSError:
            pass
