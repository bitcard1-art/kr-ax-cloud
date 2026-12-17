"""좌측 사이드메뉴 테마 그룹 + 카드별 독립 로딩 — 라이브(cloud.aidodo.kr) 검증.

관리자 키(PLATFORM_ADMIN_KEY)로 실제 로그인해 실제 데이터로 확인한다.
- 테마 그룹 5개 · nav-btn 18개 · 기존 id/data-view 보존
- 17개 화면 클릭 전환 · 1440×900 · 390×844 가로 넘침 0 · 콘솔/페이지 에러 0
- 에이전트 지도: 느린 /v1/platform/mining/status(18초)를 기다리지 않고 먼저 뜨는지 시간 측정
스크린샷: downloads/cloud-admin-*.png
"""
import asyncio, json, os, time

os.environ.setdefault("LD_LIBRARY_PATH", "/workspace/.libs/ext/usr/lib/x86_64-linux-gnu")
from playwright.async_api import async_playwright  # noqa: E402

URL = "https://cloud.aidodo.kr/admin/"
KEY = os.environ.get("PLATFORM_ADMIN_KEY", "")
OUT = "/workspace/downloads"
os.makedirs(OUT, exist_ok=True)

EXPECT = ["overview", "boardroom", "agentmap", "inquiries", "tenants", "sales", "/bpo/", "cs",
          "db", "mining", "outreach", "members", "settlements", "pro",
          "trace", "geo", "eco", "role"]
IDS = ["navAwaiting", "navBoardroom", "navAgentMap", "navInq", "navTenants", "navSales",
       "navDb", "navMining", "navOutreach", "navMembers", "navStl", "navPro", "navCs"]

NAV_JS = """(ids) => {
  const nav = document.querySelector('nav.side');
  const grps = [...nav.querySelectorAll('.side-grp')];
  const btns = [...nav.querySelectorAll('.nav-btn')];
  const nb = nav.getBoundingClientRect();
  return {
    groups: grps.length,
    heads: grps.map(g => {
      const h = g.querySelector('.side-h');
      const hb = h ? h.getBoundingClientRect() : null;
      const first = g.querySelector('.nav-btn');
      const fb = first ? first.getBoundingClientRect() : null;
      return { text: (h ? h.textContent : '').replace(/\\s+/g, ' ').trim(),
               items: g.querySelectorAll('.nav-btn').length,
               headLeft: hb ? Math.round(hb.left) : null, headTop: hb ? Math.round(hb.top) : null,
               itemLeft: fb ? Math.round(fb.left) : null };
    }),
    btnCount: btns.length,
    views: btns.map(b => b.dataset.view || b.getAttribute('href')),
    badges: btns.map(b => { const c = b.querySelector('.count, .ext'); return c ? c.textContent.trim() : null; }),
    missingIds: ids.filter(id => !document.getElementById(id)),
    navBox: [Math.round(nb.left), Math.round(nb.top), Math.round(nb.width), Math.round(nb.height)],
    navScrollH: nav.scrollHeight, navClientH: nav.clientHeight,
    navScrollW: nav.scrollWidth, navClientW: nav.clientWidth,
    dir: getComputedStyle(nav).flexDirection,
    docW: document.documentElement.scrollWidth, innerW: window.innerWidth,
    foot: Boolean(nav.querySelector('.side-foot')),
    bpo: (() => { const a = nav.querySelector('a.nav-btn');
      return a ? { href: a.getAttribute('href'), target: a.getAttribute('target'), rel: a.getAttribute('rel') } : null; })(),
  };
}"""


async def run(width, height, tag):
    async with async_playwright() as p:
        b = await p.chromium.launch()
        ctx = await b.new_context(viewport={"width": width, "height": height}, device_scale_factor=1)
        pg = await ctx.new_page()
        errors = []
        bad_resp = []
        phase = {"at": "boot"}
        per = {}
        pg.on("console", lambda m: (errors.append(m.text[:200]), per.setdefault(phase["at"], []).append(m.text[:120])) if m.type == "error" else None)
        pg.on("pageerror", lambda e: (errors.append("pageerror: " + str(e)[:200]), per.setdefault(phase["at"], []).append("pageerror" + str(e)[:120])))
        pg.on("response", lambda r: bad_resp.append([r.status, r.url[:160]]) if r.status >= 400 else None)
        await pg.goto(URL, wait_until="domcontentloaded", timeout=90000)
        await pg.fill("#keyInput", KEY)
        await pg.click("#loginBtn")
        await pg.wait_for_selector("#app:not(.hidden)", timeout=90000)
        await pg.wait_for_timeout(3000)
        phase["at"] = "login+overview"
        res = {"tag": tag, "w": width}
        nav = await pg.evaluate(NAV_JS, IDS)
        res["nav"] = nav
        res["viewsOk"] = nav["views"] == EXPECT
        res["idsOk"] = nav["missingIds"] == []

        # 17개 화면 클릭 전환
        phase["at"] = "click-through"
        bad = []
        for v in EXPECT:
            if v == "/bpo/":
                continue
            r = await pg.evaluate("""(v) => {
              const b = document.querySelector('nav.side .nav-btn[data-view="' + v + '"]');
              if (!b) return { v, missing: true };
              b.click();
              const view = document.getElementById('view-' + v);
              const others = [...document.querySelectorAll('main.content > section[id^="view-"]')]
                .filter(s => s.id !== 'view-' + v && !s.classList.contains('hidden')).map(s => s.id);
              const on = document.querySelectorAll('nav.side .nav-btn.on');
              return { v, shown: Boolean(view && !view.classList.contains('hidden')), others,
                       on: on.length === 1 ? (on[0].dataset.view || '') : 'MULTI/' + on.length,
                       docW: document.documentElement.scrollWidth, innerW: window.innerWidth };
            }""", v)
            if not r.get("shown") or r.get("others") or r.get("on") != v or r["docW"] > r["innerW"]:
                bad.append(r)
            await pg.wait_for_timeout(180)
        res["clickBad"] = bad
        # 모바일: 마지막 그룹(감사·생태계)으로 이동했을 때 그 헤더가 스트립 안에 보이는지
        if width <= 1100:
            await pg.evaluate("""() => document.querySelector('nav.side .nav-btn[data-view="role"]').click()""")
            await pg.wait_for_timeout(400)
            res["lastGroupVisible"] = await pg.evaluate("""() => {
              const nav = document.querySelector('nav.side');
              const g = [...nav.querySelectorAll('.side-grp')].pop();
              const h = g.querySelector('.side-h').getBoundingClientRect();
              const nb = nav.getBoundingClientRect();
              const btn = g.querySelectorAll('.nav-btn');
              const last = btn[btn.length - 1].getBoundingClientRect();
              return { headLeft: Math.round(h.left), headRight: Math.round(h.right),
                       navLeft: Math.round(nb.left), navRight: Math.round(nb.right),
                       headerInside: h.left >= nb.left - 1 && h.right <= nb.right + 1,
                       lastVisible: last.right <= nb.right + 1 && last.left >= nb.left - 1 };
            }""")

        # 1440: 메뉴 전체 · 페이지
        await pg.evaluate("""() => { document.querySelector('nav.side .nav-btn[data-view="overview"]').click(); }""")
        await pg.wait_for_timeout(900)
        nav_el = await pg.query_selector("nav.side")
        await nav_el.screenshot(path=os.path.join(OUT, "cloud-admin-nav-%s.png" % tag))
        await pg.screenshot(path=os.path.join(OUT, "cloud-admin-page-%s.png" % tag))

        # 에이전트 지도 — 느린 발굴 API 를 기다리지 않는지
        phase["at"] = "agentmap"
        t0 = time.time()
        await pg.evaluate("""() => { document.querySelector('nav.side .nav-btn[data-view="agentmap"]').click(); }""")
        marks = {"fast": None, "partial": None, "partialShot": None, "done": None}
        partial_snap = None
        for _ in range(260):
            snap = await pg.evaluate("""() => ({
              real: document.querySelectorAll('#amL1 .am-node:not(.am-wait),#amL2 .am-node:not(.am-wait),#amL3 .am-big:not(.am-wait),#amL4 .am-node:not(.am-wait)').length,
              wait: document.querySelectorAll('.am-wait').length,
              miningWait: Boolean(document.querySelector('#amL3 .am-big.am-wait')),
              today: (document.querySelector('#amToday') || {}).textContent,
              updated: (document.querySelector('#amUpdated') || {}).textContent.replace(/\\s+/g,' ').trim(),
            })""")
            el = round(time.time() - t0, 1)
            if marks["fast"] is None and snap["real"] >= 10:
                marks["fast"] = el
            if marks["partial"] is None and snap["real"] >= 10 and snap["miningWait"] and snap["today"] == "…":
                marks["partial"] = el
                partial_snap = snap
                if tag == "1440":
                    await pg.screenshot(path=os.path.join(OUT, "cloud-admin-agentmap-loading-1440.png"))
                    marks["partialShot"] = "downloads/cloud-admin-agentmap-loading-1440.png"
            if snap["miningWait"] is False and snap["today"] not in (None, "…"):
                marks["done"] = el
                marks["final"] = snap
                break
            await pg.wait_for_timeout(250)
        res["agentmap"] = marks
        res["agentmap"]["partialSnap"] = partial_snap
        await pg.wait_for_timeout(500)
        await pg.evaluate("""() => { document.querySelector('#amL3') && document.querySelector('#amL3').scrollIntoView({block:'start'}); }""")
        await pg.wait_for_timeout(500)
        await pg.screenshot(path=os.path.join(OUT, "cloud-admin-agentmap-%s.png" % tag))
        res["docW"] = await pg.evaluate("() => [document.documentElement.scrollWidth, window.innerWidth]")
        res["errors"] = errors[:10]
        res["errorsByPhase"] = per
        res["badResponses"] = [b for b in bad_resp if "favicon" not in b[1]][:12]
        await b.close()
        return res


async def main():
    out = [await run(1440, 900, "1440"), await run(390, 844, "390")]
    print(json.dumps(out, ensure_ascii=False, indent=1))


asyncio.run(main())
