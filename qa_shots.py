"""AX Cloud 메인 — 레일·피클 섹션 스크린샷 (1440×900, 390×844, KO/EN). 로컬 정적 서버."""
import os, threading, http.server, functools, socketserver
os.environ.setdefault("LD_LIBRARY_PATH", "/workspace/.libs/ext/usr/lib/x86_64-linux-gnu")
from playwright.sync_api import sync_playwright

ROOT = "/workspace/work/kr-ax-cloud"; PORT = 8944
class Q(http.server.SimpleHTTPRequestHandler):
    def log_message(self, *a): pass
socketserver.TCPServer.allow_reuse_address = True
srv = socketserver.TCPServer(("127.0.0.1", PORT), functools.partial(Q, directory=ROOT))
threading.Thread(target=srv.serve_forever, daemon=True).start()

with sync_playwright() as p:
    b = p.chromium.launch()
    for w, h, tag in ((1440, 900, "1440"), (390, 844, "390")):
        pg = b.new_page(viewport={"width": w, "height": h})
        pg.goto(f"http://127.0.0.1:{PORT}/index.html#pickle", wait_until="load")
        pg.wait_for_timeout(2200)
        pg.screenshot(path=f"{ROOT}/_shot_pickle_{tag}.png")
        pg.select_option('#langSelect', 'en')
        pg.wait_for_timeout(900)
        pg.screenshot(path=f"{ROOT}/_shot_pickle_en_{tag}.png")
        pg.select_option('#langSelect', 'ko')
        pg.wait_for_timeout(600)
        if w == 390:
            pg.goto(f"http://127.0.0.1:{PORT}/index.html", wait_until="load")
            pg.wait_for_timeout(1800)
            pg.click("[data-rail-open]")
            pg.wait_for_timeout(600)
            pg.screenshot(path=f"{ROOT}/_shot_drawer_390.png")
            pg.keyboard.press("Escape"); pg.wait_for_timeout(400)
        pg.click(".pickle-btn")
        pg.wait_for_timeout(1500)
        pg.screenshot(path=f"{ROOT}/_shot_pkmodal_{tag}.png")
        pg.close()
    b.close()
srv.shutdown()
print("ok")
