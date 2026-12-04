# -*- coding: utf-8 -*-
"""Вход и первая регистрация: чистые страницы без nav, с показом пароля и сбросом.

Сброс — только локально (проверка адреса в server.do_POST /reset): удаляется пароль и
счётчик попыток, данные (журнал, новости, сделки) остаются.
"""
from __future__ import annotations
import html

AUTH_CSS = """
.auth{max-width:420px;margin:8vh auto}
.auth .card{padding:24px}
.auth h1{font-size:22px;margin:0 0 4px}
.auth .sub{margin-bottom:16px}
.auth label{display:block;font-size:13px;color:oklch(65% .01 250);margin:12px 0 4px}
.auth input{width:100%;padding:10px 12px;background:oklch(18% .01 250);color:inherit;
border:1px solid oklch(32% .01 250);border-radius:8px;font-size:15px}
.auth input:focus{outline:none;border-color:oklch(70% .12 200)}
.auth button{width:100%;margin-top:16px;padding:11px;border-radius:8px;border:1px solid oklch(55% .12 200);
background:oklch(70% .12 200);color:oklch(15% .01 250);font-size:15px;font-weight:600;cursor:pointer}
.auth .hint{font-size:12px;color:oklch(60% .01 250);margin-top:12px;line-height:1.45}
.auth .err{background:oklch(25% .05 25);border:1px solid oklch(50% .15 25);color:oklch(85% .05 25);
padding:8px 12px;border-radius:8px;font-size:13px;margin-bottom:8px}
"""

SHOW_PW = ("<script>document.querySelectorAll('[data-toggle]').forEach(function(b){"
           "b.onclick=function(){var i=document.getElementById(b.dataset.toggle);"
           "i.type=i.type==='password'?'text':'password';"
           "b.textContent=i.type==='password'?'показать':'скрыть';};});</script>")


def shell(title: str, body: str, base_css: str) -> str:
    return ("<!doctype html><html lang='ru'><meta charset='utf-8'>"
            f"<title>{html.escape(title)} — trade-portable</title>"
            f"<style>{base_css}{AUTH_CSS}</style>"
            f"<main class='auth'><div class='card'><h1>{html.escape(title)}</h1>{body}</div></main>"
            f"{SHOW_PW}</html>")


def pw_field(label: str, name: str) -> str:
    return (f"<label for='{name}'>{html.escape(label)}</label>"
            f"<input id='{name}' name='{name}' type='password' autocomplete='new-password' required>"
            f"<div style='margin-top:6px'><button type='button' data-toggle='{name}' "
            f"style='width:auto;padding:4px 10px;background:none;border:1px solid oklch(35% .01 250);"
            f"color:inherit;font-weight:400;font-size:12px'>показать</button></div>")


def setup(base_css: str, error: str = "") -> str:
    err = f"<div class='err'>{html.escape(error)}</div>" if error else ""
    body = (f"{err}<div class='sub'>Первый запуск: задайте пароль администратора. Он хранится "
            f"только на этом ПК (PBKDF2, 200 000 итераций). Кода восстановления нет: забыли — "
            f"сброс регистрации кнопкой ниже.</div>"
            f"<form method='post' action='/setup'>{pw_field('Пароль (мин. 8 символов)', 'password')}"
            f"{pw_field('Повтор пароля', 'repeat')}"
            f"<button>Создать администратора</button></form>"
            f"<div class='hint'>5 неверных попыток — тревога в бот, 7 — блокировка оригинала; "
            f"у копии — удаление.</div>")
    return shell("Первый запуск", body, base_css)


def login(base_css: str, error: str = "", locked: bool = False, show_code: bool = False) -> str:
    if locked:
        body = ("<div class='err'>Доступ заблокирован: 7 неверных попыток.</div>"
                "<div class='sub'>Снять блокировку можно только с этого ПК — кнопкой сброса "
                "ниже (пароль придётся задать заново).</div>"
                "<form method='post' action='/reset'><button>Сбросить регистрацию и задать пароль</button>"
                "</form>")
        return shell("Вход", body, base_css)
    err = f"<div class='err'>{html.escape(error)}</div>" if error else ""
    code_field = pw_field("Код 2FA (6 цифр)", "code") if show_code else ""
    body = (f"{err}<div class='sub'>Вход администратора. Пароль не отправляется никуда.</div>"
            f"<form method='post' action='/login'>{pw_field('Пароль', 'password')}{code_field}"
            f"<button>Войти</button></form>"
            f"<form method='post' action='/reset' style='margin-top:10px'>"
            f"<button style='background:none;border:1px solid oklch(35% .01 250);color:inherit;"
            f"font-weight:400;font-size:13px'>Забыли пароль — сбросить регистрацию (этот ПК)</button></form>"
            f"<div class='hint'>Сброс убирает только пароль и счётчик попыток; сделки, журнал и "
            f"новости остаются.</div>")
    return shell("Вход", body, base_css)


def password(base_css: str, message: str = "") -> str:
    err = f"<div class='err'>{html.escape(message)}</div>" if message else ""
    body = (f"{err}<div class='sub'>Смена пароля администратора. Старый пароль обязателен — "
            f"это защита от смены пароля за спиной.</div>"
            f"<form method='post' action='/password'>"
            f"{pw_field('Текущий пароль', 'current')}"
            f"{pw_field('Новый пароль (мин. 8)', 'password')}"
            f"{pw_field('Повтор нового', 'repeat')}"
            f"<button>Сменить пароль</button></form>")
    return shell("Пароль", body, base_css)
