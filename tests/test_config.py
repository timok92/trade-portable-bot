# -*- coding: utf-8 -*-
"""Конфиги читаются и полны: сломанный JSON — дефект, а не «нет данных»."""
from __future__ import annotations
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from app.core.protections import DEFAULTS

REQUIRED_APP = {"project", "version", "ports", "tickers", "brain", "limits", "security",
                "copy", "updates", "paths"}
REQUIRED_PROFILE = {"daily_stop_pct", "max_risk_per_trade_pct", "max_position_pct",
                    "max_trades_per_day", "rr_min", "portfolio_heat_pct"} | set(DEFAULTS)


def load(name):
    return json.loads((ROOT / "config" / name).read_text(encoding="utf-8"))


def test_app_config_parses_and_complete():
    cfg = load("app.json")
    assert REQUIRED_APP <= set(cfg)
    assert cfg["ports"]["ui"] != cfg["ports"]["brain"]
    assert cfg["limits"]["rr_min"] > 0 and cfg["limits"]["daily_stop_pct"] > 0


def test_profiles_parse_and_complete():
    profiles = load("profiles.json")
    assert {"calm", "aggressive"} <= set(profiles)
    for name, prof in profiles.items():
        missing = REQUIRED_PROFILE - set(prof)
        assert not missing, f"{name}: нет {sorted(missing)}"


def test_protections_accept_profile_directly():
    from app.core.protections import Protections
    for prof in load("profiles.json").values():
        guard = Protections(**prof)
        assert guard.p["stop_limit"] == prof["stop_limit"]
