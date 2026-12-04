# -*- coding: utf-8 -*-
"""Проверка интерфейса в живом браузере (headless): то, что не видит pytest.

    python tools/serve_test.py --port 8897 &
    python tools/ui_check.py --port 8897

Проверяет: меню на всех страницах, отсутствие наложений на «Обзоре», heatmap и Replay
в терминале, палитру Ctrl+K, поиск новостей, карточку актива, историю кэфов,
и отсутствие горизонтального скролла на узком экране (390 px).
Код возврата 1 — есть провал, печатается список.
"""
from __future__ import annotations

import argparse
import sys
import time
from pathlib import Path

from playwright.sync_api import sync_playwright

ROOT = Path(__file__).resolve().parents[1]
FAILS: list[str] = []


def check(name: str, ok: bool, detail: str = "") -> None:
    print(("OK   " if ok else "FAIL ") + name + (f" — {detail}" if detail and not ok else ""))
    if not ok:
        FAILS.append(name)


def desktop(browser, base: str) -> None:
    pg = browser.new_page(viewport={"width": 1440, "height": 900})
    pg.goto(base + "/", wait_until="load", timeout=60000)
    time.sleep(3)
    main_x = pg.evaluate("()=>Math.round(document.querySelector('main').getBoundingClientRect().x)")
    check("обзор: контент не под меню", main_x >= 200, f"main.x={main_x}")
    kpi = pg.evaluate("()=>document.querySelectorAll('.kpi').length")
    check("обзор: 4 KPI", kpi >= 4, f"{kpi}")

    pg.goto(base + "/chart", wait_until="load", timeout=60000)
    time.sleep(5)
    painted = pg.evaluate("""()=>{const c=document.getElementById('heat');if(!c)return 0;
      const d=c.getContext('2d').getImageData(0,0,c.width,c.height).data;let n=0;
      for(let i=3;i<d.length;i+=4) if(d[i]>8) n++; return n;}""")
    check("терминал: heatmap нарисован", painted > 100, f"пикселей={painted}")
    pg.keyboard.press("Control+k")
    time.sleep(1)
    palette = pg.evaluate("()=>{const p=document.getElementById('palette');return p?getComputedStyle(p).display:'нет'}")
    check("терминал: Ctrl+K открывает поиск", palette == "flex", palette)
    pg.keyboard.press("Escape")
    pg.click("#replayBtn")
    time.sleep(0.6)
    replay = pg.evaluate("()=>document.getElementById('replayBtn').textContent")
    check("терминал: Replay стартует", replay.strip() == "⏸", replay)
    pg.click("#replayBtn")
    check("терминал: поиск новостей есть", bool(pg.query_selector("#newsQ")))
    check("терминал: кнопка совета ИИ есть", bool(pg.query_selector("#assetAdvice")))

    pg.goto(base + "/events", wait_until="load", timeout=60000)
    time.sleep(5)
    check("события: страница с меню", bool(pg.query_selector("#side")))
    text = pg.inner_text("body")
    check("события: строки линий", text.count("X") > 3 or "Купон" in text)

    pg.goto(base + "/asset?symbol=SBER", wait_until="load", timeout=60000)
    time.sleep(4)
    body = pg.inner_text("body")
    check("актив: описание из ISS", "Сбербанк" in body or "ISIN" in body)
    check("актив: спарклайн цены", bool(pg.query_selector("#assetSpark")))

    pg.goto(base + "/bet", wait_until="load", timeout=60000)
    time.sleep(3)
    check("ставки: источники линий указаны", "источники линий" in pg.inner_text("body"))

    pg.goto(base + "/market", wait_until="load", timeout=60000)
    time.sleep(4)
    cards = pg.evaluate("()=>document.querySelectorAll('.mcard').length")
    check("рынок: карточки есть", cards >= 3, f"{cards}")
    painted = pg.evaluate("""()=>{let n=0;document.querySelectorAll('canvas.mspark').forEach(c=>{
      const d=c.getContext('2d').getImageData(0,0,c.width,c.height).data;
      for(let i=3;i<d.length;i+=4){if(d[i]>8){n++;break;}}});return n;}""")
    check("рынок: спарклайны нарисованы", painted >= 2, f"{painted}")

    pg.goto(base + "/trade?symbol=SBER", wait_until="load", timeout=60000)
    time.sleep(3)
    check("торговля: две кнопки", bool(pg.query_selector("#bup")) and bool(pg.query_selector("#bdn")))
    check("торговля: пометка paper", "paper" in pg.inner_text("body"))

    pg.goto(base + "/calendar", wait_until="load", timeout=60000)
    time.sleep(3)
    check("календарь: дивиденды MOEX", "Дивиденды MOEX" in pg.inner_text("body"))

    pg.goto(base + "/converter?amount=100&src=USD&dst=RUB", wait_until="load", timeout=60000)
    time.sleep(2)
    check("конвертер: курсы ЦБ", "ЦБ" in pg.inner_text("body"))

    pg.goto(base + "/picks", wait_until="load", timeout=60000)
    time.sleep(3)
    picks_text = pg.inner_text("body")
    check("портфели: три корзины", all(x in picks_text for x in ("Агрессивный рост", "Спокойный", "Ликвидный")))
    check("портфели: есть строки", "нет данных" not in picks_text)

    pg.goto(base + "/copy", wait_until="load", timeout=60000)
    time.sleep(2)
    check("копирование: форма множителя", bool(pg.query_selector('input[name=multiplier]')))

    pg.goto(base + "/bookmarks", wait_until="load", timeout=60000)
    time.sleep(2)
    check("закладки: форма добавления", bool(pg.query_selector('input[name=url]')))

    pg.goto(base + "/notifications", wait_until="load", timeout=60000)
    time.sleep(2)
    check("уведомления: журнал событий", "событ" in pg.inner_text("body"))
    pg.close()


def mobile(browser, base: str) -> None:
    for url in ("/", "/chart", "/bet", "/events", "/asset?symbol=SBER"):
        pg = browser.new_page(viewport={"width": 390, "height": 844})
        pg.goto(base + url, wait_until="load", timeout=60000)
        time.sleep(3)
        wide = pg.evaluate("()=>document.documentElement.scrollWidth > window.innerWidth + 2")
        if url == "/chart":
            # главное для терминала — график по ширине экрана, а не «+4px» в шапке
            chart_w = pg.evaluate("()=>Math.round(document.getElementById('chart').getBoundingClientRect().width)")
            check("мобильный /chart: график по ширине экрана", chart_w >= 300, f"{chart_w}px")
        detail = ""
        if wide:
            offenders = pg.evaluate("""()=>{const o=[];document.querySelectorAll('body *').forEach(el=>{
              const r=el.getBoundingClientRect();
              if(r.right>window.innerWidth+2 && r.width>0 && el.children.length<4){
                o.push(el.tagName+'#'+(el.id||'')+' w='+Math.round(r.width)+' r='+Math.round(r.right));}
              });return o.slice(0,4);}""")
            detail = "; ".join(offenders) or "элемент шире экрана не найден"
        check(f"мобильный {url}: без горизонтального скролла", not wide, detail)
        pg.close()


def main() -> int:
    ap = argparse.ArgumentParser(prog="ui_check")
    ap.add_argument("--port", type=int, default=8897)
    args = ap.parse_args()
    base = f"http://127.0.0.1:{args.port}"
    with sync_playwright() as p:
        browser = p.chromium.launch(headless=True)
        desktop(browser, base)
        mobile(browser, base)
        browser.close()
    print(f"\nитог: {'всё зелёное' if not FAILS else str(len(FAILS)) + ' провалов'}")
    return 0 if not FAILS else 1


if __name__ == "__main__":
    sys.exit(main())
