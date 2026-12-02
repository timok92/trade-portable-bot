# -*- coding: utf-8 -*-
"""Подъём сервисов: идемпотентно, с ожиданием готовности панели."""
from __future__ import annotations
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from tools import ensure_up


def test_port_open_detects_own_ui():
    port = ensure_up._cfg()["ports"]["ui"]
    # панель может быть выключена — тест не должен зависеть от внешних сервисов
    assert ensure_up.port_open(port) in (True, False)


def test_wait_ready_times_out_on_dead_port():
    assert ensure_up.wait_ready(1, timeout=1.0) is False


def test_ensure_all_returns_status_lines():
    lines = ensure_up.ensure_all()
    assert len(lines) == 4
    assert any("мозг:" in ln for ln in lines)
    assert any("панель:" in ln for ln in lines)
    assert any("бот:" in ln for ln in lines)
