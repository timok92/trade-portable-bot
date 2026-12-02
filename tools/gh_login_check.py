from playwright.sync_api import sync_playwright
import json, time
with sync_playwright() as p:
    b = p.chromium.connect_over_cdp("http://127.0.0.1:9222")
    ctx = b.contexts[0]
    pg = ctx.new_page()
    pg.goto("https://github.com/settings/tokens", wait_until="domcontentloaded", timeout=45000)
    time.sleep(2)
    print("URL:", pg.url)
    print("TITLE:", pg.title())
    body = pg.inner_text("body")[:300].replace("\n", " | ")
    print("BODY:", body)
    cookies = [c["name"] for c in ctx.cookies("https://github.com") if c["name"] in ("user_session","logged_in","_gh_sess")]
    print("AUTH_COOKIES:", cookies)
    pg.screenshot(path="docs/shots/gh_tokens_page.png")
    pg.close()
