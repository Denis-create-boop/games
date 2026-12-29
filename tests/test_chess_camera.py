"""Run after python scripts/build_pages.py. Requires WebGL-capable Chromium + Playwright."""
from pathlib import Path
import math, os
from playwright.sync_api import sync_playwright
SITE=Path(os.environ.get("PAGES_DIR",str(Path(__file__).parent.parent/"site")))
URL="https://arcade.test/games/"
assert (SITE/"play/chess/index.html").exists()
def setup(page):
    def route(r):
        if not r.request.url.startswith(URL):r.abort();return
        path=r.request.url[len(URL):].split("?",1)[0]
        if path.endswith("/"):path+="index.html"
        file=SITE/path
        if not file.is_file():r.fulfill(status=404,body="");return
        data=file.read_bytes()
        if path=="static/chess.js":
            # Observe the actual position supplied to Three.js per render call.
            marker=b'renderer=new THREE.WebGLRenderer({antialias:true});'
            assert data.count(marker)==1
            data=data.replace(marker,marker+b'const observedRender=renderer.render.bind(renderer);renderer.render=(s,c)=>{window.__testCamera=c.position.toArray();window.__testProject=(x,y,z)=>new THREE.Vector3(x,y,z).project(c).toArray();return observedRender(s,c)};')
        mime={".html":"text/html; charset=utf-8",".js":"application/javascript; charset=utf-8",".css":"text/css; charset=utf-8"}.get(file.suffix,"application/octet-stream")
        r.fulfill(status=200,content_type=mime,body=data)
    page.route("**/*",route)
    page.goto(URL+"play/chess/")
    page.locator("#scene canvas").wait_for(timeout=15000)
    page.wait_for_function("window.__testCamera?.length===3")
    assert page.locator("#scene").is_visible()
def position(page):return page.evaluate("window.__testCamera")
def angle(pos):return math.degrees(math.atan2(math.hypot(pos[0],pos[2]),pos[1]))
def click_square(page,square,y):
    x=ord(square[0])-ord('a')-3.5;z=8-int(square[1])-3.5
    ndc=page.evaluate("([x,y,z])=>window.__testProject(x,y,z)",[x,y,z])
    bounds=page.locator("#scene canvas").bounding_box()
    page.mouse.click(bounds["x"]+(ndc[0]+1)/2*bounds["width"],bounds["y"]+(1-ndc[1])/2*bounds["height"])
def local_play(page):
    page.locator("#mode").select_option("local")
    page.get_by_text("Два игрока · локально",exact=True).wait_for()
    page.get_by_role("status").get_by_text("Ход белых",exact=False).wait_for()
    click_square(page,"e2",.45);click_square(page,"e4",.04)
    page.get_by_role("status").get_by_text("Ход чёрных",exact=False).wait_for(timeout=10000)
    page.wait_for_timeout(1000)
    assert page.locator("#history").inner_text().strip()=="1. e4"
    click_square(page,"e7",.45);click_square(page,"e5",.04)
    page.get_by_role("status").get_by_text("Ход белых",exact=False).wait_for(timeout=10000)
    assert page.locator("#history").inner_text().strip().split()==["1.","e4","e5"]

with sync_playwright() as p:
    browser=p.chromium.launch(executable_path=os.environ.get("CHROMIUM_PATH"),args=["--no-sandbox","--use-gl=angle","--use-angle=swiftshader","--enable-unsafe-swiftshader"])
    for width,height in [(1440,900),(390,844)]:
        page=browser.new_page(viewport={"width":width,"height":height})
        setup(page)
        assert abs(angle(position(page))-math.degrees(math.atan2(13,11)))<0.01
        page.locator("#camera").click()
        page.wait_for_function("Math.abs(window.__testCamera[2]-7.5)<.00001")
        assert abs(angle(position(page))-30)<0.00001
        page.screenshot(path="/tmp/chess-30-"+str(width)+".png")
        if width==1440:local_play(page)
        page.locator("#flip").click()
        page.wait_for_function("Math.abs(window.__testCamera[2]+7.5)<.00001")
        assert abs(angle(position(page))-30)<0.00001
        page.locator("#camera").click()
        page.wait_for_function("window.__testCamera[0]===-5")
        assert abs(angle(position(page))-math.degrees(math.atan2(13,11)))<0.01
        print(width,"PASS: 3D, 30-degree camera, flipped perspective, switch back")
        page.close()
    browser.close()
