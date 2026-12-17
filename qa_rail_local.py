"""AX Cloud 메인 — 좌측 테마 레일 · 판크·피클 연동 로컬 QA (1440×900, 390×844)."""
import json, subprocess, sys, time, threading, http.server, functools, socketserver, os
os.environ.setdefault("LD_LIBRARY_PATH", "/workspace/.libs/ext/usr/lib/x86_64-linux-gnu")
from playwright.sync_api import sync_playwright

ROOT = os.path.dirname(os.path.abspath(__file__))
PORT = 8931

class Quiet(http.server.SimpleHTTPRequestHandler):
    def log_message(self, *a): pass

def serve():
    handler = functools.partial(Quiet, directory=ROOT)
    socketserver.TCPServer.allow_reuse_address = True
    httpd = socketserver.TCPServer(("127.0.0.1", PORT), handler)
    t = threading.Thread(target=httpd.serve_forever, daemon=True)
    t.start()
    return httpd

served = serve()
URL = f"http://127.0.0.1:{PORT}/index.html"
report = {"widths": {}, "issues": []}

with sync_playwright() as p:
    browser = p.chromium.launch()
    for w, h, name in [(1440, 900, "1440"), (390, 844, "390")]:
        ctx = browser.new_context(viewport={"width": w, "height": h}, device_scale_factor=1)
        page = ctx.new_page()
        errs, pageerrs = [], []
        page.on("console", lambda m, e=errs: e.append(m.text) if m.type == "error" else None)
        page.on("pageerror", lambda e, pe=pageerrs: pe.append(str(e)))
        page.goto(URL, wait_until="load")
        page.wait_for_timeout(1800)

        info = page.evaluate("""() => {
          const b = document.body, rail = document.getElementById('axRail');
          const r = rail.getBoundingClientRect();
          const cs = getComputedStyle(rail);
          const hdr = document.querySelector('.site-header').getBoundingClientRect();
          const overflow = document.documentElement.scrollWidth - window.innerWidth;
          const groups = [...rail.querySelectorAll('.rail-grp')].map(g => g.querySelector('.rail-h').textContent.trim());
          const links = [...rail.querySelectorAll('.rail-a')].map(a => ({href: a.getAttribute('href'), txt: a.textContent.trim()}));
          const bad = links.filter(l => l.href && l.href.startsWith('#') && !document.querySelector(l.href));
          return {railVisible: cs.visibility !== 'hidden' && cs.display !== 'none',
                  railRect: {x: r.x, w: r.width}, railPos: cs.position,
                  bodyPadLeft: getComputedStyle(b).paddingLeft,
                  header: {x: hdr.x, w: hdr.width, h: hdr.height},
                  overflow, groups, linkCount: links.length,
                  missingAnchors: bad, scrollW: document.documentElement.scrollWidth, vw: window.innerWidth,
                  pickleBtn: !!document.querySelector('.pickle-btn'),
                  guide: !!document.getElementById('pickle-guide'),
                  section: !!document.getElementById('pickle')};
        }""")
        info["sections"] = page.evaluate("""() => [...document.querySelectorAll('section[id], .ceo-band[id], .dom-band[id], .calc-band[id], .model-band[id], .os-band[id]')].map(s => s.id)""")
        info["railScroll"] = page.evaluate("""() => { const r = document.getElementById('axRail'); const cta = r.querySelector('.rail-cta'); return {sh: r.scrollHeight, ch: r.clientHeight, ctaTop: Math.round(cta.getBoundingClientRect().top), vh: window.innerHeight}; }""")
        page.screenshot(path=f"{ROOT}/_qa_top_{name}.png")
        page.evaluate("document.getElementById('pickle').scrollIntoView()")
        page.wait_for_timeout(700)
        page.screenshot(path=f"{ROOT}/_qa_picklesec_{name}.png")
        page.evaluate("window.scrollTo(0,0)")
        page.wait_for_timeout(300)

        # 헤더 요소 겹침 / 넘침 확인
        hdr_over = page.evaluate("""() => {
          const els = [...document.querySelectorAll('.site-header .nav-right > *')].filter(e => e.offsetParent !== null || getComputedStyle(e).position==='fixed');
          const out = [];
          els.forEach(e => { const r = e.getBoundingClientRect(); out.push({cls: e.className||e.id, x: Math.round(r.x), r: Math.round(r.right), w: Math.round(r.width)}); });
          const inner = document.querySelector('.nav-inner').getBoundingClientRect();
          return {items: out, innerRight: Math.round(inner.right), innerLeft: Math.round(inner.left)};
        }""")

        # 앵커 클릭 → 스크롤 위치 확인
        click_res = []
        if w == 1440:
            for sel in ['a.rail-a[href="#packages"]', 'a.rail-a[href="#pickle"]', 'a.rail-a[href="#faq"]']:
                page.evaluate("window.scrollTo(0,0)")
                page.wait_for_timeout(250)
                page.click(sel)
                page.wait_for_timeout(2600)
                y = page.evaluate("window.scrollY")
                target = page.evaluate("""(sel) => { const id = document.querySelector(sel).getAttribute('href'); const el = document.querySelector(id); const r = el.getBoundingClientRect(); return Math.round(r.top); }""", sel)
                modal_open = page.evaluate("() => !document.getElementById('pickleModal').hidden")
                click_res.append({"sel": sel, "scrollY": round(y), "targetTopInViewport": target, "modalOpened": modal_open})
                if modal_open:
                    page.keyboard.press("Escape")
                    page.wait_for_timeout(350)

        # 모바일 드로어
        drawer = None
        if w == 390:
            page.click('[data-rail-open]')
            page.wait_for_timeout(500)
            drawer = page.evaluate("""() => {
              const r = document.getElementById('axRail').getBoundingClientRect();
              return {open: document.body.classList.contains('rail-open'), x: Math.round(r.x), w: Math.round(r.width),
                      veil: !document.querySelector('.rail-veil').hidden,
                      drawerOverflow: document.documentElement.scrollWidth - window.innerWidth};
            }""")
            page.screenshot(path=f"{ROOT}/_qa_drawer_{name}.png")
            page.click('.rail-x')
            page.wait_for_timeout(450)
            drawer["closedAfterX"] = page.evaluate("() => !document.body.classList.contains('rail-open')")
            page.click('[data-rail-open]')
            page.wait_for_timeout(450)
            page.mouse.click(372, 500)
            page.wait_for_timeout(450)
            drawer["closedAfterVeil"] = page.evaluate("() => !document.body.classList.contains('rail-open')")

        # 피클 시트
        page.evaluate("window.scrollTo(0,0)")
        page.wait_for_timeout(250)
        page.click('.pickle-btn')
        page.wait_for_timeout(1200)
        pkl = page.evaluate("""() => {
          const m = document.getElementById('pickleModal');
          const card = m.querySelector('.pk-card').getBoundingClientRect();
          return {open: !m.hidden, cardW: Math.round(card.width), body: document.getElementById('pickleBody').innerText.slice(0,160)};
        }""")
        page.screenshot(path=f"{ROOT}/_qa_pickle_{name}.png")
        page.keyboard.press("Escape")
        page.wait_for_timeout(300)

        # KO/EN 전환
        page.select_option('#langSelect', 'en')
        page.wait_for_timeout(700)
        en = page.evaluate("""() => ({
          lang: document.documentElement.lang,
          h2: document.querySelector('#pickle .sec-h').innerText,
          guide: document.getElementById('pickle-guide').innerText.slice(0,90),
          overflow: document.documentElement.scrollWidth - window.innerWidth,
          btn: document.querySelector('.pickle-btn').innerText
        })""")
        page.screenshot(path=f"{ROOT}/_qa_en_{name}.png")
        page.select_option('#langSelect', 'ko')
        page.wait_for_timeout(500)
        ko_back = page.evaluate("() => document.querySelector('#pickle .sec-h').innerText")

        report["widths"][name] = {"info": info, "header": hdr_over, "click": click_res,
                                  "drawer": drawer, "pickle": pkl, "en": en, "ko_back": ko_back,
                                  "console_errors": errs, "page_errors": pageerrs}
        ctx.close()
    browser.close()

served.shutdown()
print(json.dumps(report, ensure_ascii=False, indent=1))
