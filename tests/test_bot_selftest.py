# -*- coding: utf-8 -*-
"""Каждая кнопка меню и каждая команда должны давать ответ — регрессия «мёртвых кнопок»."""
from tools import bot_selftest


def test_all_menu_buttons_and_commands_answer():
    assert bot_selftest.run() == 0
