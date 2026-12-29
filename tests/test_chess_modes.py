"""Run after python scripts/build_pages.py. Requires Playwright + Chromium.
CHROMIUM_PATH may point to an existing executable. No network required.
2D fallback uses the same move/mode handlers as the 3D board.
"""
from pathlib import Path
import os
from playwright.sync_api import sync_playwright

SITE=Path(os.environ.get("PAGES_DIR",str(Path(__file__).resolve().parents[1]/"site")))
URL="https://arcade.test/games/"
assert (SITE/"play/chess/index.html").is_file(), "Build the Pages site first"

def configure(page, slow_cpu=False):
    def route(r):
        url=r.request.url
        if not url.startswith(URL):
            r.abort();return
        path=url[len(URL):].split("?",1)[0]
        if path.endswith("/"):path+="index.html"
        file=SITE/path
        if not file.is_file():
            r.fulfill(status=404,body="");return
        data=file.read_bytes()
        if path=="static/chess_browser.js" and slow_cpu:
            # Delay only the computer branch; ensure an obsolete response arrives
            # after we have changed modes and made a black move ourselves.
            assert b"setTimeout(r,20)" in data
            data=data.replace(b"setTimeout(r,20)",b"setTimeout(r,900)")
        mime={".html":"text/html; charset=utf-8",".js":"application/javascript; charset=utf-8",".css":"text/css; charset=utf-8"}.get(file.suffix,"application/octet-stream")
        r.fulfill(status=200,content_type=mime,body=data)
    page.route("**/*",route)
    page.goto(URL+"play/chess/")
    page.locator('#flat button[aria-label="e2 P"]').wait_for()

def move(page,fr,to):
    page.locator(f'#flat button[aria-label^="{fr}"]').click()
    page.locator(f'#flat button[aria-label^="{to}"]').click()

def turn(page,text):
    page.get_by_role("status").get_by_text(text,exact=False).wait_for(timeout=10000)

def history(page):return page.locator("#history").inner_text().strip().split()

with sync_playwright() as p:
    browser=p.chromium.launch(executable_path=os.environ.get("CHROMIUM_PATH"),args=["--no-sandbox","--disable-webgl"])
    page=browser.new_page(viewport={"width":1280,"height":900})
    configure(page)
    page.locator("#mode").select_option("local")
    turn(page,"Ход белых")
    move(page,"e2","e4");turn(page,"Ход чёрных")
    page.wait_for_timeout(800)
    assert history(page)==["1.","e4"],history(page)
    move(page,"e7","e5");turn(page,"Ход белых")
    assert history(page)==["1.","e4","e5"]
    move(page,"g1","f3");turn(page,"Ход чёрных")
    assert history(page)==["1.","e4","e5","2.","Nf3"]
    page.locator("#undo").click();turn(page,"Ход белых")
    assert history(page)==["1.","e4","e5"]
    page.locator("#mode").select_option("computer");turn(page,"Ход белых")
    assert history(page)==["1.","e4","e5"]
    move(page,"g1","f3")
    page.wait_for_function("document.querySelector('#history').textContent.trim().split(/\\s+/).length===6")
    turn(page,"Ход белых")
    page.locator("#mode").select_option("local");turn(page,"Ход белых")
    assert page.locator("#color").is_disabled() and page.locator("#difficulty").is_disabled()
    page.locator("#new-game").click();turn(page,"Ход белых")
    move(page,"d2","d4");turn(page,"Ход чёрных")
    assert history(page)==["1.","d4"]
    move(page,"d7","d5");turn(page,"Ход белых")
    assert history(page)==["1.","d4","d5"]
    page.close()
    print("PASS: local (both sides), undo, computer mode, preserving moves, new game")
    page=browser.new_page(viewport={"width":390,"height":844})
    configure(page,slow_cpu=True)
    page.locator("#difficulty").select_option("easy")
    page.locator("#new-game").click();turn(page,"Ход белых")
    move(page,"e2","e4")
    page.wait_for_function("document.querySelector('#history').textContent.trim()==='1. e4'")
    page.locator("#mode").select_option("local");turn(page,"Ход чёрных")
    move(page,"e7","e5");turn(page,"Ход белых")
    page.wait_for_timeout(1400)
    assert history(page)==["1.","e4","e5"],history(page)
    print("PASS: late computer response discarded after switching to local")
    browser.close()
