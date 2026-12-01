# -*- coding: utf-8 -*-
"""Проверка занятости портов: конфликт = отказ, а не «займём что дадут»."""
from __future__ import annotations
import socket


def free(port: int, host: str = "127.0.0.1") -> bool:
    with socket.socket() as sock:
        sock.settimeout(0.5)
        return sock.connect_ex((host, port)) != 0


def busy(ports: dict) -> list[str]:
    return [f"{name}:{port}" for name, port in ports.items() if not free(port)]
