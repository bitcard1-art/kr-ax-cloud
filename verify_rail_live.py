"""cloud.aidodo.kr 메인 라이브 검증 — 1440×900 · 390×844.
기본은 ☰ 서랍 접힘(본문 전체 폭) · ☰ 클릭 시 좌측 드로어(데스크톱 264px / 모바일 300px) ·
닫기(베일·✕·ESC·메뉴 클릭) · KO/EN · 피클 시트 · 가로 넘침 0 · 콘솔/페이지 에러 0.
"""
import os, json
os.environ.setdefault("LD_LIBRARY_PATH", "/workspace/.libs/ext/usr/lib/x86_64-linux-gnu")
from playwright.sync_api import sync_playwright

URL = "https://cloud.aidodo.kr/"
OUT = "/workspace/downloads"

CLOSED = """() => {
  const r = document.getElementById('axRail').getBoundingClientRect();
  const h = document.querySelector('.site-header').getBoundingClientRect();
  return {open: document.body.classList.contains('rail-open'), railX: Math.round(r.x),
          railW: Math.round(r.width), vis: getComputedStyle(document.getElementById('axRail')).visibility,
          padLeft: getComputedStyle(document.body).paddingLeft,
          headerW: Math.round(h.width), overflow: document.documentElement.scrollWidth - innerWidth};
}"""
OPEN = """() => { const r = document.getElementById('axRail').getBoundingClientRect();
  return {open: document.body.classList.contains('rail-open'), x: Math.round(r.x), w: Math.round(r.width),
          veil: !document.querySelector('.rail-veil').hidden,
          overflow: document.documentElement.scrollWidth - innerWidth}; }"""

report = {}
with sync_playwright() as p:
    b = p.chromium.launch()
    for w, h, tag in ((1440, 900, "1440"), (390, 844, "390")):
        pg = b.new_page(viewport={"width": w, "height": h})
        errs, perrs, failed = [], [], []
        pg.on("console", lambda m, e=errs: e.append(m.text) if m.type == "error" else None)
        pg.on("pageerror", lambda e, pe=perrs: pe.append(str(e)))
        pg.on("requestfailed", lambda r, f=failed: f.append(r.url + " :: " + str(r.failure)))
        pg.goto(URL, wait_until="domcontentloaded"); pg.wait_for_timeout(3500)

        r = {"default": pg.evaluate(CLOSED)}
        pg.screenshot(path=f"{OUT}/cloud-main-{tag}-default.png")

        pg.click("[data-rail-open]"); pg.wait_for_timeout(700)
        r["opened"] = pg.evaluate(OPEN)
        r["groups"] = pg.evaluate("""() => [...document.querySelectorAll('#axRail .rail-h')].map(e => e.innerText.replace('\\n',' '))""")
        r["links"] = pg.evaluate("() => document.querySelectorAll('#axRail a.rail-a').length")
        pg.screenshot(path=f"{OUT}/cloud-main-{tag}-drawer.png")

        pg.click(".rail-x"); pg.wait_for_timeout(500)
        r["close_x"] = pg.evaluate(CLOSED)

        pg.click("[data-rail-open]"); pg.wait_for_timeout(500)
        pg.keyboard.press("Escape"); pg.wait_for_timeout(500)
        r["close_esc"] = pg.evaluate(CLOSED)

        if w == 1440:
            pg.click("[data-rail-open]"); pg.wait_for_timeout(500)
            pg.click('a.rail-a[href="#pickle"]:not([data-pickle-open])'); pg.wait_for_timeout(2600)
            r["menu_click"] = {**pg.evaluate(CLOSED),
                               **pg.evaluate("""() => ({pickleTop: Math.round(document.getElementById('pickle').getBoundingClientRect().top),
                                                        y: Math.round(scrollY)})""")}
            pg.screenshot(path=f"{OUT}/cloud-main-1440-pickle-section.png")
            pg.evaluate("window.scrollTo({top:0,behavior:'instant'})"); pg.wait_for_timeout(500)

        pg.click(".pickle-btn"); pg.wait_for_timeout(1600)
        r["pickle"] = pg.evaluate("""() => { const m = document.getElementById('pickleModal');
            return {open: !m.hidden, cardW: Math.round(m.querySelector('.pk-card').getBoundingClientRect().width)}; }""")
        pg.screenshot(path=f"{OUT}/cloud-main-{tag}-pickle-sheet.png")
        pg.keyboard.press("Escape"); pg.wait_for_timeout(400)

        pg.select_option("#langSelect", "en"); pg.wait_for_timeout(1000)
        r["en"] = pg.evaluate("""() => ({lang: document.documentElement.lang,
            overflow: document.documentElement.scrollWidth - innerWidth,
            h2: document.querySelector('#pickle .sec-h').innerText})""")
        pg.click("[data-rail-open]"); pg.wait_for_timeout(600)
        pg.screenshot(path=f"{OUT}/cloud-main-{tag}-drawer-en.png")
        pg.select_option("#langSelect", "ko"); pg.wait_for_timeout(600)

        r["console_errors"] = errs
        r["page_errors"] = perrs
        r["request_failed"] = failed[:6]
        report[tag] = r
        pg.close()
    b.close()

print(json.dumps(report, ensure_ascii=False, indent=1))
