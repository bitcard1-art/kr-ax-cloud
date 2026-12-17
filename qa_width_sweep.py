"""폭 스윕 — 320~1440 가로 넘침 0 · 헤더 잘림 0 · 레일/서랍 상태 확인."""
import os, threading, http.server, functools, socketserver, json
os.environ.setdefault("LD_LIBRARY_PATH", "/workspace/.libs/ext/usr/lib/x86_64-linux-gnu")
from playwright.sync_api import sync_playwright
ROOT = "/workspace/work/kr-ax-cloud"; PORT = 8946
class Q(http.server.SimpleHTTPRequestHandler):
    def log_message(self, *a): pass
socketserver.TCPServer.allow_reuse_address = True
srv = socketserver.TCPServer(("127.0.0.1", PORT), functools.partial(Q, directory=ROOT))
threading.Thread(target=srv.serve_forever, daemon=True).start()

rows = []
with sync_playwright() as p:
    b = p.chromium.launch()
    for w in (320, 360, 390, 430, 600, 768, 1024, 1119, 1120, 1280, 1440, 1920):
        pg = b.new_page(viewport={"width": w, "height": 900})
        pg.goto(f"http://127.0.0.1:{PORT}/index.html", wait_until="load")
        pg.wait_for_timeout(1600)
        r = pg.evaluate("""() => {
          const doc = document.documentElement, inner = document.querySelector('.nav-inner');
          const kids = [...inner.querySelectorAll('.nav-right > *')].filter(e => getComputedStyle(e).display !== 'none');
          const maxRight = Math.max(...kids.map(e => e.getBoundingClientRect().right), 0);
          const rail = document.getElementById('axRail').getBoundingClientRect();
          return {overflow: doc.scrollWidth - innerWidth,
                  innerOverflow: inner.scrollWidth - inner.clientWidth,
                  headerClip: Math.round(maxRight - (innerWidth - 4)),
                  railX: Math.round(rail.x), railW: Math.round(rail.width),
                  padLeft: getComputedStyle(document.body).paddingLeft,
                  toggle: getComputedStyle(document.querySelector('.rail-toggle')).display,
                  cta: getComputedStyle(document.querySelector('.nav-cta')).display};
        }""")
        r["w"] = w
        rows.append(r)
        pg.close()
    b.close()
srv.shutdown()
for r in rows:
    print(r)
bad = [r for r in rows if r["overflow"] > 0 or r["headerClip"] > 0 or r["innerOverflow"] > 0]
print("BAD:", bad)
