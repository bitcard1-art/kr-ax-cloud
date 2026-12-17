"""AX Cloud 메인 — ☰ 서랍(모든 화면 폭에서 접힘 기본) 로컬 QA.
1440×900 · 390×844:
  · 기본: 서랍 닫힘(왼쪽 -320px), 본문 전체 폭(padding-left 0), 헤더 0..vw, 가로 넘침 0
  · ☰ 클릭: 서랍 264px(모바일 300px) 슬라이드·베일 표시
  · 닫기: 베일 클릭 / ✕ / ESC / 메뉴 클릭(앵커 이동까지)
  · KO/EN · 피클 시트 · 콘솔/페이지 에러
"""
import os, json, threading, http.server, functools, socketserver
os.environ.setdefault("LD_LIBRARY_PATH", "/workspace/.libs/ext/usr/lib/x86_64-linux-gnu")
from playwright.sync_api import sync_playwright

ROOT = "/workspace/work/kr-ax-cloud"; PORT = 8951
class Q(http.server.SimpleHTTPRequestHandler):
    def log_message(self, *a): pass
socketserver.TCPServer.allow_reuse_address = True
srv = socketserver.TCPServer(("127.0.0.1", PORT), functools.partial(Q, directory=ROOT))
threading.Thread(target=srv.serve_forever, daemon=True).start()
URL = f"http://127.0.0.1:{PORT}/index.html"

CLOSED = """() => {
  const r = document.getElementById('axRail').getBoundingClientRect();
  const cs = getComputedStyle(document.getElementById('axRail'));
  const h = document.querySelector('.site-header').getBoundingClientRect();
  return {open: document.body.classList.contains('rail-open'),
          railX: Math.round(r.x), railW: Math.round(r.width), vis: cs.visibility,
          padLeft: getComputedStyle(document.body).paddingLeft,
          headerX: Math.round(h.x), headerW: Math.round(h.width),
          overflow: document.documentElement.scrollWidth - innerWidth};
}"""
OPEN = """() => {
  const r = document.getElementById('axRail').getBoundingClientRect();
  return {open: document.body.classList.contains('rail-open'), x: Math.round(r.x), w: Math.round(r.width),
          veil: !document.querySelector('.rail-veil').hidden,
          overflow: document.documentElement.scrollWidth - innerWidth,
          focus: document.activeElement ? document.activeElement.textContent.trim().slice(0,20) : ''};
}"""

report = {}
with sync_playwright() as p:
    b = p.chromium.launch()
    for w, h, tag in ((1440, 900, "1440"), (390, 844, "390")):
        pg = b.new_page(viewport={"width": w, "height": h})
        errs, perrs = [], []
        pg.on("console", lambda m, e=errs: e.append(m.text) if m.type == "error" else None)
        pg.on("pageerror", lambda e, pe=perrs: pe.append(str(e)))
        pg.goto(URL, wait_until="load"); pg.wait_for_timeout(2200)

        r = {"default": pg.evaluate(CLOSED)}
        pg.screenshot(path=f"{ROOT}/_drawer_default_{tag}.png")

        pg.click("[data-rail-open]"); pg.wait_for_timeout(600)
        r["opened"] = pg.evaluate(OPEN)
        pg.screenshot(path=f"{ROOT}/_drawer_open_{tag}.png")

        # 베일 클릭으로 닫기
        pg.mouse.click(w - 6, h - 6); pg.wait_for_timeout(600)
        r["close_veil"] = pg.evaluate(CLOSED)

        pg.click("[data-rail-open]"); pg.wait_for_timeout(500)
        pg.click(".rail-x"); pg.wait_for_timeout(500)
        r["close_x"] = pg.evaluate(CLOSED)

        pg.click("[data-rail-open]"); pg.wait_for_timeout(500)
        pg.keyboard.press("Escape"); pg.wait_for_timeout(500)
        r["close_esc"] = pg.evaluate(CLOSED)

        # 메뉴 클릭 → 앵커 이동 + 자동 닫힘
        pg.click("[data-rail-open]"); pg.wait_for_timeout(500)
        pg.click('a.rail-a[href="#packages"]'); pg.wait_for_timeout(2600)
        r["menu_click"] = {**pg.evaluate(CLOSED),
                           **pg.evaluate("""() => ({pkgTop: Math.round(document.getElementById('packages').getBoundingClientRect().top),
                                                    y: Math.round(scrollY)})""")}
        pg.screenshot(path=f"{ROOT}/_drawer_after_click_{tag}.png")

        # 피클 시트(서랍 밖 헤더 버튼)
        pg.evaluate("window.scrollTo({top:0,behavior:'instant'})"); pg.wait_for_timeout(400)
        pg.click(".pickle-btn"); pg.wait_for_timeout(1400)
        r["pickle"] = pg.evaluate("""() => { const m = document.getElementById('pickleModal');
            return {open: !m.hidden, cardW: Math.round(m.querySelector('.pk-card').getBoundingClientRect().width)}; }""")
        pg.keyboard.press("Escape"); pg.wait_for_timeout(400)

        # KO/EN
        pg.select_option("#langSelect", "en"); pg.wait_for_timeout(900)
        r["en"] = pg.evaluate("""() => ({lang: document.documentElement.lang,
            overflow: document.documentElement.scrollWidth - innerWidth,
            guide: document.getElementById('pickle-guide').innerText.slice(0,40)})""")
        pg.click("[data-rail-open]"); pg.wait_for_timeout(500)
        pg.screenshot(path=f"{ROOT}/_drawer_en_{tag}.png")
        pg.select_option("#langSelect", "ko"); pg.wait_for_timeout(600)

        r["console_errors"] = errs
        r["page_errors"] = perrs
        report[tag] = r
        pg.close()
    b.close()
srv.shutdown()
print(json.dumps(report, ensure_ascii=False, indent=1))
