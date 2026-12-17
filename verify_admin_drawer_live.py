"""cloud.aidodo.kr/admin/ 좌측 메뉴 ☰ 서랍 — 라이브 검증 (1440×900 · 390×844).

관리자 키(PLATFORM_ADMIN_KEY)로 실제 로그인해 실제 데이터로 확인한다.
- 기본: 서랍 닫힘(왼쪽 -102% · visibility hidden) · 본문 전체 폭 · 헤더 = 뷰포트 폭 · 가로 넘침 0
- ☰ 클릭: 서랍 x=0 · 300px · 베일 표시 · aria-expanded=true
- 닫기 4경로: 베일 · ✕ · ESC · 메뉴 클릭(뷰 전환)
- 보존: 17개 data-view · 13개 배지 ID · 5개 테마 그룹 · 뷰 전환 시 해당 화면 하나만
- 가로 넘침 0px · 콘솔/페이지 에러 0건
스크린샷: downloads/cloud-admin-drawer-{1440|390}-{default|open|view}.png
"""
import asyncio, json, os

os.environ.setdefault("LD_LIBRARY_PATH", "/workspace/.libs/ext/usr/lib/x86_64-linux-gnu")
from playwright.async_api import async_playwright  # noqa: E402

URL = "https://cloud.aidodo.kr/admin/"
KEY = os.environ.get("PLATFORM_ADMIN_KEY", "")
OUT = "/workspace/downloads"
os.makedirs(OUT, exist_ok=True)

VIEWS = ["overview", "boardroom", "agentmap", "inquiries", "tenants", "sales", "cs",
         "db", "mining", "outreach", "members", "settlements", "pro",
         "trace", "geo", "eco", "role"]
IDS = ["navAwaiting", "navBoardroom", "navAgentMap", "navInq", "navTenants", "navSales",
       "navDb", "navMining", "navOutreach", "navMembers", "navStl", "navPro", "navCs"]

STATE = """() => {
  const nav = document.getElementById('sideNav');
  if (!nav) return {error: 'no #sideNav'};
  const r = nav.getBoundingClientRect();
  const main = document.querySelector('main.content').getBoundingClientRect();
  const hd = document.querySelector('header.top').getBoundingClientRect();
  const tg = document.getElementById('navToggle');
  const t = tg.getBoundingClientRect();
  return {open: document.body.classList.contains('nav-open'),
          navX: Math.round(r.x), navW: Math.round(r.width),
          vis: getComputedStyle(nav).visibility,
          mainX: Math.round(main.x), mainW: Math.round(main.width),
          headerW: Math.round(hd.width), toggleX: Math.round(t.x), toggleW: Math.round(t.width),
          expanded: tg.getAttribute('aria-expanded'), navAria: nav.getAttribute('aria-hidden'),
          veil: !document.getElementById('sideVeil').hidden,
          overflow: document.documentElement.scrollWidth - innerWidth,
          docW: document.documentElement.scrollWidth, innerW: innerWidth};
}"""

INV = """(ids) => {
  const nav = document.getElementById('sideNav');
  const btns = [...nav.querySelectorAll('.nav-btn')];
  return {groups: nav.querySelectorAll('.side-grp').length,
          heads: [...nav.querySelectorAll('.side-h')].map(h => h.textContent.replace(/\\s+/g,' ').trim()),
          btnCount: btns.length,
          views: btns.map(b => b.dataset.view || 'LINK'),
          missingIds: ids.filter(id => !document.getElementById(id)),
          badgeVals: ids.map(id => (document.getElementById(id) || {}).textContent),
          foot: Boolean(nav.querySelector('.side-foot')),
          closeBtn: Boolean(nav.querySelector('#navClose')),
          bpo: (() => { const a = nav.querySelector('a.nav-btn');
            return a ? {href: a.getAttribute('href'), target: a.getAttribute('target'), rel: a.getAttribute('rel')} : null; })()};
}"""


async def run(width, height, tag):
    async with async_playwright() as p:
        b = await p.chromium.launch()
        ctx = await b.new_context(viewport={"width": width, "height": height}, device_scale_factor=1)
        pg = await ctx.new_page()
        errors, bad = [], []
        pg.on("console", lambda m: errors.append(("console: " + m.text)[:200]) if m.type == "error" else None)
        pg.on("pageerror", lambda e: errors.append(("pageerror: " + str(e))[:200]))
        pg.on("response", lambda r: bad.append([r.status, r.url[:120]]) if r.status >= 400 else None)
        await pg.goto(URL, wait_until="domcontentloaded", timeout=90000)
        await pg.fill("#keyInput", KEY)
        await pg.click("#loginBtn")
        await pg.wait_for_selector("#app:not(.hidden)", timeout=90000)
        await pg.wait_for_timeout(3500)
        res = {"tag": tag, "w": width}

        res["default"] = await pg.evaluate(STATE)
        res["inventory"] = await pg.evaluate(INV, IDS)
        await pg.screenshot(path=f"{OUT}/cloud-admin-drawer-{tag}-default.png")

        await pg.click("#navToggle")
        await pg.wait_for_timeout(700)
        res["opened"] = await pg.evaluate(STATE)
        await pg.screenshot(path=f"{OUT}/cloud-admin-drawer-{tag}-open.png")

        await pg.mouse.click(width - 8, min(height - 8, 700))
        await pg.wait_for_timeout(600)
        res["close_veil"] = await pg.evaluate(STATE)

        await pg.click("#navToggle"); await pg.wait_for_timeout(500)
        await pg.click("#navClose"); await pg.wait_for_timeout(500)
        res["close_x"] = await pg.evaluate(STATE)

        await pg.click("#navToggle"); await pg.wait_for_timeout(500)
        await pg.keyboard.press("Escape"); await pg.wait_for_timeout(500)
        res["close_esc"] = await pg.evaluate(STATE)

        clicks = []
        for v in VIEWS:
            await pg.click("#navToggle"); await pg.wait_for_timeout(400)
            got = await pg.evaluate("""(v) => {
              const b = document.querySelector('#sideNav .nav-btn[data-view="' + v + '"]');
              if (!b) return {v, missing: true};
              b.click();
              return {v, found: true};
            }""", v)
            await pg.wait_for_timeout(700)
            chk = await pg.evaluate("""(v) => {
              const el = document.getElementById('view-' + v);
              const others = [...document.querySelectorAll('main.content > section[id^="view-"]')]
                .filter(s => s.id !== 'view-' + v && !s.classList.contains('hidden')).map(s => s.id);
              const on = document.querySelector('#sideNav .nav-btn.on');
              return {shown: Boolean(el && !el.classList.contains('hidden')), others,
                      onView: on ? (on.dataset.view || 'LINK') : '',
                      open: document.body.classList.contains('nav-open'),
                      overflow: document.documentElement.scrollWidth - innerWidth};
            }""", v)
            clicks.append({**got, **chk})
            if v == "sales":
                await pg.screenshot(path=f"{OUT}/cloud-admin-drawer-{tag}-view.png")
        res["clicks"] = clicks
        res["clickBad"] = [c for c in clicks if c.get("missing") or not c.get("shown") or c.get("others")
                           or c.get("onView") != c.get("v") or c.get("open") or c.get("overflow", 0) > 0]

        await pg.evaluate("() => { document.querySelector('#sideNav .nav-btn[data-view=\"overview\"]').click(); }")
        await pg.wait_for_timeout(600)
        res["after"] = await pg.evaluate(STATE)
        res["errors"] = errors[:10]
        res["bad_responses"] = [x for x in bad if "/v1/account/session" not in x[1]][:6]
        res["session401"] = [x for x in bad if "/v1/account/session" in x[1]][:3]
        await b.close()
        return res


async def main():
    out = [await run(1440, 900, "1440"), await run(390, 844, "390")]
    print("RESULT_JSON " + json.dumps(out, ensure_ascii=False))


asyncio.run(main())
