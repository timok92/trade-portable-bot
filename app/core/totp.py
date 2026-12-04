# -*- coding: utf-8 -*-
"""TOTP (RFC 6238) без внешних библиотек — второй фактор для опасных действий.

Почему свой: новые зависимости в портативной сборке дорого стоят (каждый пакет — вес
и риск для pyarrow/VC-рантайма). 40 строк stdlib решают задачу целиком.
Код проверяется с окном ±1 шаг (30 с), чтобы не страдать от расхождения часов.
"""
from __future__ import annotations

import base64
import hashlib
import hmac
import secrets
import struct
import time

STEP = 30
DIGITS = 6


def new_secret(length: int = 20) -> str:
    raw = secrets.token_bytes(length)
    return base64.b32encode(raw).decode().rstrip("=")


def code(secret: str, ts: float | None = None) -> str:
    key = base64.b32decode(secret + "=" * (-len(secret) % 8), casefold=True)
    counter = int((ts if ts is not None else time.time()) // STEP)
    digest = hmac.new(key, struct.pack(">Q", counter), hashlib.sha1).digest()
    offset = digest[-1] & 0x0F
    value = struct.unpack(">I", digest[offset:offset + 4])[0] & 0x7FFFFFFF
    return str(value % (10 ** DIGITS)).zfill(DIGITS)


def verify(secret: str, candidate: str, ts: float | None = None, window: int = 1) -> bool:
    if not secret or not candidate:
        return False
    candidate = str(candidate).strip().replace(" ", "")
    if not candidate.isdigit() or len(candidate) != DIGITS:
        return False
    now = ts if ts is not None else time.time()
    for shift in range(-window, window + 1):
        if hmac.compare_digest(code(secret, now + shift * STEP), candidate):
            return True
    return False


def provisioning_uri(secret: str, account: str = "owner", issuer: str = "trade-portable") -> str:
    from urllib.parse import quote
    label = quote(f"{issuer}:{account}")
    return (f"otpauth://totp/{label}?secret={secret}&issuer={quote(issuer)}"
            f"&algorithm=SHA1&digits={DIGITS}&period={STEP}")
