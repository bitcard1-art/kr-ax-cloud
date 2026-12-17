"""레일 링크 전수 점검 — 각 앵커 클릭 후 대상이 머리(69px) 아래에 오는지 · 폼 검증 · 피클 로그인 URL."""
import os, threading, http.server, functools, socketserver
os.environ.setdefault("LD_LIBRARY_PATH", "/workspace/.libs/ext/usr/lib/x86_64-linux-gnu")
from playwright.sync_api import sync_playwright
ROOT = "/workspace/work/kr-ax-cloud"; PORT = 8947
class Q(http.server.SimpleHTTPRequestHandler):
    def log_message(self, *a): pass
socketserver.TCPServer.allow_reuse_address = True
srv = socketserver.TCPServer(("127.0.0.1", PORT), functools.partial(Q, directory=ROOT))
threading.Thread(target=srv.serve_forever, daemon=True).start()

with sync_playwright() as p:
    b = p.chromium.launch()
    pg = b.new_page(viewport={"width": 1440, "height": 900})
    pg.goto(f"http://127.0.0.1:{PORT}/index.html", wait_until="load")
    pg.wait_for_timeout(1800)
    links = pg.evaluate("""() => [...document.querySelectorAll('#axRail a.rail-a')].map(a => a.getAttribute('href'))""")
    print("rail links:", links)
    for href in links:
        if not href.startswith('#'):
            continue
        pg.evaluate("window.scrollTo({top:0,behavior:'instant'})")
        pg.wait_for_timeout(200)
        pg.evaluate("""(h) => document.querySelector('#axRail a[href="'+h+'"]').click()""", href)
        pg.wait_for_timeout(2400)
        state = pg.evaluate("""(h) => {
          const el = document.querySelector(h);
          const r = el.getBoundingClientRect();
          const modal = !document.getElementById('pickleModal').hidden;
          return {top: Math.round(r.top), modal};
        }""", href)
        print(href, state)
        if state["modal"]:
            pg.keyboard.press("Escape"); pg.wait_for_timeout(300)

    # 폼 검증(빈 제출 → 오류 문구)
    pg.evaluate("window.scrollTo({top:0,behavior:'instant'})")
    pg.wait_for_timeout(300)
    pg.evaluate("document.getElementById('rfqForm').scrollIntoView()")
    pg.wait_for_timeout(600)
    pg.click('#submitBtn')
    pg.wait_for_timeout(500)
    print("form error visible:", pg.evaluate("() => document.getElementById('formErr').classList.contains('show')"),
          pg.evaluate("() => document.getElementById('formErr').innerText"))
    # 피클 시트 로그인 URL
    pg.click('.pickle-btn'); pg.wait_for_timeout(1200)
    print("login onclick:", pg.evaluate("""() => { const b=document.getElementById('pkOneClick'); let url=null; const orig=window.location.assign; window.__href=null; b.click(); return 'clicked'; }"""))
    pg.wait_for_timeout(800)
    print("url now:", pg.url)
    b.close()
srv.shutdown()
