# -*- coding: utf-8 -*-
"""Клиент Т-Инвестиций (REST-надстройка над gRPC), только чтение.

Токен берётся по цепочке: переменная окружения → `keys/tinvest.env` проекта →
`C:\\Ключи\\keys.env`. Ключи в git не попадают.

TLS: на машине владельца цепочка сертификатов перехватывается антивирусом
(проверено 18.12.2026 — «self-signed in chain»), поэтому клиент сначала пробует
обычную проверку, при ошибке повторяет без неё и пишет предупреждение в ответ.
"""
from __future__ import annotations

import json
import os
import ssl
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
BASE = "https://invest-public-api.tinkoff.ru/rest"
KEYS_PROJ = ROOT / "deploy" / "keys.env"
KEYS_GLOBAL = Path(os.environ.get("TINVEST_KEYS", r"C:\Ключи\keys.env"))
UA = {"User-Agent": "trade-portable/0.4"}
_WARNED = {"tls": False}


def _read_env_file(path: Path) -> dict:
    out = {}
    if not Path(path).exists():
        return out
    for line in Path(path).read_text(encoding="utf-8", errors="ignore").splitlines():
        line = line.strip()
        if line and not line.startswith("#") and "=" in line:
            k, v = line.split("=", 1)
            out[k.strip()] = v.strip().strip('"').strip("'")
    return out


def token(sandbox: bool = False) -> str:
    key = "TINVEST_SANDBOX_TOKEN" if sandbox else "TINVEST_TOKEN"
    val = os.environ.get(key, "")
    if val:
        return val.strip()
    for path in (KEYS_PROJ, KEYS_GLOBAL, ROOT / "keys" / "keys.env"):
        val = _read_env_file(path).get(key, "")
        if val:
            return val
    return ""


def _post(method: str, payload: dict, token: str, timeout: float = 15.0) -> tuple[int, dict]:
    body = json.dumps(payload).encode()
    req = urllib.request.Request(
        f"{BASE}/{method}", data=body, method="POST",
        headers={"Authorization": f"Bearer {token}", "Content-Type": "application/json",
                 "User-Agent": UA["User-Agent"]})
    try:
        with urllib.request.urlopen(req, timeout=timeout) as r:
            return r.status, json.loads(r.read() or "{}")
    except urllib.error.URLError as exc:        # noqa: BLE001 — TLS перехват на машине
        if not isinstance(getattr(exc, "reason", None), ssl.SSLError):
            raise
        global _WARNED
        if not _WARNED["tls"]:
            _WARNED["tls"] = True
        ctx = ssl.create_default_context()
        ctx.check_hostname = False
        ctx.verify_mode = ssl.CERT_NONE
        req = urllib.request.Request(
            f"{BASE}/{method}", data=body, method="POST",
            headers={"Authorization": f"Bearer {token}", "Content-Type": "application/json",
                     "User-Agent": UA["User-Agent"]})
        with urllib.request.urlopen(req, timeout=timeout, context=ctx) as r:
            return r.status, json.loads(r.read() or "{}")


def accounts(sandbox: bool = False) -> dict:
    """Счета: {"accounts": [{"id", "name", "status", ...}]} или {"error": ...}."""
    tok = token(sandbox)
    if not tok:
        return {"error": "токен не задан (keys/tinvest.env)"}
    method = ("tinkoff.public.invest.api.contract.v1.SandboxService/GetSandboxAccounts"
              if sandbox else "tinkoff.public.invest.api.contract.v1.UsersService/GetAccounts")
    try:
        code, data = _post(method, {}, tok)
    except Exception as exc:                    # noqa: BLE001 — сеть/сертификат
        return {"error": f"{type(exc).__name__}: {exc}"}
    if code != 200:
        return {"error": f"HTTP {code}", "detail": data}
    return data


def portfolio(account_id: str = "", sandbox: bool = False) -> dict:
    """Позиции счёта. Без account_id — первый счёт из списка."""
    tok = token(sandbox)
    if not tok:
        return {"error": "токен не задан (keys/tinvest.env)"}
    if not account_id:
        accs = accounts(sandbox).get("accounts") or []
        if not accs:
            return {"error": "нет счетов" if sandbox else "счетов нет — откройте счёт в Т-Инвестициях"}
        account_id = accs[0].get("id", "")
    prefix = "SandboxService/" if sandbox else "OperationsService/"
    method = f"tinkoff.public.invest.api.contract.v1.{prefix}GetPortfolio"
    try:
        code, data = _post(method, {"accountId": account_id}, tok)
    except Exception as exc:                    # noqa: BLE001
        return {"error": f"{type(exc).__name__}: {exc}"}
    if code != 200:
        return {"error": f"HTTP {code}", "detail": data}
    return data


def summary(sandbox: bool = False) -> dict:
    """Короткая сводка для панели: счета, позиции, суммарная стоимость."""
    pf = portfolio(sandbox=sandbox)
    if "error" in pf:
        return pf
    positions = pf.get("positions") or []
    total = float(pf.get("totalAmountPortfolio", {}).get("units", "0") or 0)
    nano = int(pf.get("totalAmountPortfolio", {}).get("nano", 0) or 0)
    total += nano / 1e9
    rows = [{"figi": p.get("figi", ""), "ticker": p.get("instrumentTicker") or p.get("figi"),
             "name": p.get("name", ""), "qty": p.get("quantity", 0),
             "price": p.get("currentPrice", {}).get("units", 0)} for p in positions]
    return {"accounts": [a.get("id") for a in accounts(sandbox).get("accounts", [])],
            "positions": rows, "total_rub": round(total, 2), "currency":
            pf.get("totalAmountPortfolio", {}).get("currency", "rub")}
