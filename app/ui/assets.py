# -*- coding: utf-8 -*-
"""Общие элементы каркаса: сайдбар и его стили (одна копия)."""
from __future__ import annotations
import html

LEFT_CSS = """
.sidebar{position:fixed;left:0;top:0;bottom:0;width:246px;overflow:auto;
  background:oklch(20% .01 250);border-right:1px solid oklch(30% .01 250);
  padding:44px 0 12px;display:block !important;gap:0 !important;flex-wrap:nowrap !important}
.sidebar .navgroup{display:block !important;margin:0 0 8px;padding:0}
.sidebar .navlabel{display:block;font-size:10.5px;letter-spacing:.05em;text-transform:uppercase;
  color:oklch(55% .01 250);padding:12px 16px 4px;text-align:left}
.sidebar a{display:block !important;width:100%;box-sizing:border-box;padding:6px 14px !important;
  margin:0 !important;color:inherit;text-decoration:none;font-size:13.5px;
  border:0 !important;border-radius:0 !important;background:none !important;text-align:left}
.sidebar a.on{background:oklch(28% .01 250) !important;font-weight:600}
.sidebar a:hover{background:oklch(26% .01 250)}
.sidebar a.on{background:oklch(28% .01 250);font-weight:600}
.content{margin-left:246px;padding:38px 38px 46px}
#sideChk:checked ~ .sidebar{display:none !important}
#sideChk:checked ~ .content{margin-left:0 !important}
#sideChk:checked ~ .content{margin-left:0}
.sideToggle{position:fixed;top:8px;left:10px;z-index:80;background:oklch(25% .01 250);
  border:1px solid oklch(35% .01 250);color:inherit;border-radius:8px;padding:3px 9px;
  cursor:pointer;font-size:13px}
#gstripChk:checked ~ .gstrip{display:none}
#side a{display:block;width:100%;box-sizing:border-box;border:0 !important;
  background:transparent !important;box-shadow:none !important;outline:none !important;
  border-radius:0 !important;padding:7px 16px !important;text-align:left;margin:0}
#side .navgroup{display:block;margin:0 0 6px}
#side a.on{background:oklch(28% .01 250) !important}
"""


GROUPS: list[tuple[str, list[tuple[str, str]]]] = [
    ("Обзор", [("/", "Обзор"), ("/market", "Рынок"), ("/chart", "Терминал")]),
    ("Анализ", [("/screener", "Скринер"), ("/dom", "Стакан/лента"), ("/drift", "Дрейф"),
                ("/risk", "Риск"), ("/ai", "AI")]),
    ("Торговля", [("/positions", "Позиции"), ("/journal", "Журнал"),
                  ("/backtest", "Бэктест"), ("/protections", "Защиты"),
                  ("/strategies", "Профили"), ("/duel", "A/B")]),
    ("Ставки", [("/events", "События"), ("/bet", "Ставки и линия")]),
    ("Обучение", [("/learn", "Обучение"), ("/calib", "Калибровка")]),
    ("Инструменты", [("/calendar", "Календарь"), ("/converter", "Конвертер"),
                     ("/trade", "Быстрая торговля"), ("/picks", "ИИ-портфели"),
                     ("/copy", "Копирование"), ("/bookmarks", "Закладки"),
                     ("/notifications", "Уведомления")]),
    ("Управление", [("/settings", "Настройки"), ("/control", "Состояние")]),
]


def sidebar_items(active: str) -> str:
    """Те же группы/ссылки, что в sidebar_html — без обёртки <nav> (для терминала)."""
    groups = GROUPS
    out = ""
    for label, items in groups:
        out += f'<div class="navgroup"><span class="navlabel">{label}</span>'
        out += "".join(f'<a class="{"on" if href == active else ""}" href="{href}">{name}</a>'
                       for href, name in items)
        out += "</div>"
    out += ('<div class="navgroup"><span class="navlabel">Сессия</span>'
            '<form method="post" action="/logout">'
            '<button style="display:block;width:100%;text-align:left;padding:6px 14px;'
            'background:none;border:none;color:oklch(70% .15 25);cursor:pointer;font-size:13.5px">'
            'Выйти</button></form></div>')
    return out


def sidebar_html(active: str) -> str:
    groups = [
        ("Обзор", [("/", "Обзор"), ("/market", "Рынок"), ("/chart", "Терминал")]),
        ("Анализ", [("/screener", "Скринер"), ("/dom", "Стакан/лента"), ("/drift", "Дрейф"),
                    ("/risk", "Риск"), ("/ai", "AI")]),
        ("Торговля", [("/positions", "Позиции"), ("/journal", "Журнал"),
                      ("/backtest", "Бэктест"), ("/protections", "Защиты"),
                      ("/strategies", "Профили"), ("/duel", "A/B")]),
        ("Ставки", [("/events", "События"), ("/bet", "Ставки и линия")]),
        ("Обучение", [("/learn", "Обучение"), ("/calib", "Калибровка")]),
        ("Инструменты", [("/calendar", "Календарь"), ("/converter", "Конвертер"),
                          ("/trade", "Быстрая торговля"), ("/picks", "ИИ-портфели"),
                          ("/copy", "Копирование"), ("/bookmarks", "Закладки"),
                          ("/notifications", "Уведомления")]),
        ("Управление", [("/settings", "Настройки"), ("/control", "Состояние")]),
    ]
    nav = ""
    for label, items in groups:
        nav += f'<div class="navgroup"><span class="navlabel">{label}</span>'
        nav += "".join(
            f'<a class="{"on" if href == active else ""}" href="{href}">{name}</a>'
            for href, name in items)
        nav += "</div>"
    nav += ('<div class="navgroup"><span class="navlabel">Сессия</span>'
            '<form method="post" action="/logout">'
            '<button style="display:block;width:100%;text-align:left;padding:6px 14px;'
            'background:none;border:none;color:oklch(70% .15 25);cursor:pointer;font-size:13.5px">'
            'Выйти</button></form></div>')
    return f'<nav class="sidebar" id="side">{nav}</nav>'




# Одна копия кнопки сворачивания меню: используется и оболочкой страниц, и обзором.
SIDEBAR_TOGGLE = """<input type="checkbox" id="sideChk" hidden>
<label class="sideToggle" for="sideChk" title="Свернуть/развернуть меню">☰</label>
<script>(function(){var c=document.getElementById('sideChk');if(!c)return;
  if(localStorage.getItem('tp_side')==='0')c.checked=true;
  c.addEventListener('change',function(){localStorage.setItem('tp_side',c.checked?'0':'1');});})();</script>"""
