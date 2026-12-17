"""좌측 사이드메뉴 테마 그룹 + 어드민 로딩 UX — 로컬 QA(고정 응답).

정적 서버(127.0.0.1:8917)로 admin/index.html 을 열고 api.aidodo.kr 호출을
qa-fixtures/agentmap/*.json 으로 갈아끼운다. /v1/platform/mining/status 만
6초 늦게 응답시켜 "느린 카드 하나가 나머지를 붙잡지 않는지"를 잰다.

확인 항목
1. 사이드메뉴: 테마 그룹 5개 헤더 · nav-btn 18개 · 기존 id/class/data-view 전부 보존
2. 클릭 전환: 각 data-view → 해당 #view-* 만 보이고 .nav-btn.on 이동
3. 1440×900 · 390×844 가로 넘침 0 · 그룹 헤더 정렬 · 콘솔/페이지 에러 0
4. 에이전트 지도: 도착한 카드부터 먼저 렌더, 느린 발굴 카드는 그 자리에 스피너
"""
import asyncio, functools, http.server, json, os, socketserver, threading, time

os.environ.setdefault("LD_LIBRARY_PATH", "/workspace/.libs/ext/usr/lib/x86_64-linux-gnu")
from playwright.async_api import async_playwright  # noqa: E402

ROOT = "/workspace/work/kr-ax-cloud"
FIX = os.path.join(ROOT, "qa-fixtures", "agentmap")
OUT = os.path.join(ROOT, "screenshots", "nav")
PORT = 8917
ORIGIN = "http://127.0.0.1:%d" % PORT
os.makedirs(OUT, exist_ok=True)
SLOW = 6000  # 가짜 느린 API — 실제 서버는 mining/status 가 18초
MISSING = []
HITS = []

ROUTES = {
    "/v1/cs/catalog": "catalog.json",
    "/v1/platform/mining/status": "mining.json",
    "/v1/platform/sales/overview": "sales.json",
    "/v1/platform/sales/pipeline": "pipeline.json",
    "/v1/platform/pro/experts": "pro.json",
    "/v1/admin/cs/summary": "cs.json",
    "/v1/platform/trace/pay/summary": "pay.json",
    "/v1/platform/overview": "overview.json",
    "/v1/admin/trace/geo": "tracegeo.json",
    "/v1/platform/outreach/status": "outreach.json",
    "/v1/admin/divisions/status": "divisions.json",
}
BUILTIN = {
    "/v1/platform/inquiries": {"ok": True, "total": 0, "inquiries": []},
    "/v1/platform/members": {"ok": True, "total": 0, "returned": 0, "members": []},
    "/v1/kamf/stats": {"ok": True},
    "/v1/platform/mining/targets": {"ok": True, "total": 0, "rows": []},
    "/v1/platform/mining/leads": {"ok": True, "total": 0, "rows": []},
    "/v1/platform/invoices": {"ok": True, "count": 0, "invoices": [], "summary": {"amount": 0}},
    "/v1/account/config": {"ok": True},
    "/v1/admin/boardroom/meta": {"ok": True},
    "/v1/admin/boardroom/threads": {"ok": True, "threads": []},
    "/v1/admin/kamf-collect/status": {"ok": True},
    "/v1/admin/ppr/compare": {"ok": True},
    "/v1/db/stats": {"ok": True},
    "/v1/db/facets": {"ok": True, "countries": [], "sectors": [], "sources": []},
    "/v1/db/search": {"ok": True, "total": 0, "rows": []},
    "/v1/kamf/health": {"ok": True, "version": "qa"},
    "/v1/showcase/health": {"ok": True},
    "/v1/platform/billing/events": {"ok": True, "events": []},
    "/v1/platform/outreach/queue": {"ok": True, "total": 0, "rows": []},
    "/v1/platform/pro/consultations": {"ok": True, "rows": []},
    "/v1/platform/sales/accounts": {"ok": True, "rows": []},
    "/v1/platform/sales/catalog": {"ok": True, "rows": []},
    "/v1/platform/sales/markets": {"ok": True, "rows": []},
    "/v1/platform/sales/opportunities": {"ok": True, "rows": []},
    "/v1/platform/settlements": {"ok": True, "rows": []},
    "/v1/platform/settlements/overview": {"ok": True},
    "/v1/platform/settlements/trace": {"ok": True, "rows": []},
    "/v1/platform/tenants": {"ok": True, "items": [], "count": 0},
    "/v1/platform/trace/pay": {"ok": True, "rows": []},
    "/v1/public/stats": {"ok": True, "mining": {"total": 0}, "stores": {"total": 0}},
}
CORS = {
    "access-control-allow-origin": ORIGIN,
    "access-control-allow-credentials": "true",
    "access-control-allow-headers": "content-type,x-admin-key,authorization",
    "access-control-allow-methods": "GET,POST,OPTIONS",
    "cache-control": "no-store",
}

EXPECT_VIEWS = ["overview", "boardroom", "agentmap", "inquiries", "tenants", "sales", None, "cs",
                "db", "mining", "outreach", "members", "settlements", "pro",
                "trace", "geo", "eco", "role"]
EXPECT_IDS = ["navAwaiting", "navBoardroom", "navAgentMap", "navInq", "navTenants", "navSales",
              "navDb", "navMining", "navOutreach", "navMembers", "navStl", "navPro", "navCs"]


T0 = [0.0]


def serve():
    handler = functools.partial(http.server.SimpleHTTPRequestHandler, directory=ROOT)
    socketserver.TCPServer.allow_reuse_address = True
    httpd = socketserver.TCPServer(("127.0.0.1", PORT), handler)
    threading.Thread(target=httpd.serve_forever, daemon=True).start()
    return httpd


async def route_api(route, request):
    if request.method == "OPTIONS":
        await route.fulfill(status=204, headers=CORS, body="")
        return
    path = request.url.split("api.aidodo.kr", 1)[1].split("?")[0]
    body = None
    if path in ("/health", "/"):
        body = {"ok": True, "service": "b2b-aidodo-api", "version": "qa-mock"}
    elif path == "/mcp":
        body = json.load(open(os.path.join(FIX, "mcp.json"), encoding="utf-8"))
    elif path == "/v1/account/session":
        body = {"ok": True, "authenticated": False}
    elif path in BUILTIN:
        body = BUILTIN[path]
    elif path in ROUTES:
        body = json.load(open(os.path.join(FIX, ROUTES[path]), encoding="utf-8"))
    if body is None:
        MISSING.append(path)
        await route.fulfill(status=404, headers={**CORS, "content-type": "application/json"},
                            body=json.dumps({"ok": False, "error": "mock_not_found", "path": path}))
        return
    if path == "/v1/platform/mining/status":
        HITS.append(("start", round(time.time() - T0[0], 2)))
        await asyncio.sleep(SLOW / 1000)  # 느린 API 흉내
        HITS.append(("end", round(time.time() - T0[0], 2)))
    await route.fulfill(status=200, headers={**CORS, "content-type": "application/json"},
                        body=json.dumps(body, ensure_ascii=False))


NAV_JS = """() => {
  const nav = document.querySelector('nav.side');
  const grps = [...nav.querySelectorAll('.side-grp')];
  const btns = [...nav.querySelectorAll('.nav-btn')];
  const heads = grps.map(g => {
    const h = g.querySelector('.side-h');
    const b = g.querySelectorAll('.nav-btn');
    const hb = h ? h.getBoundingClientRect() : null;
    const first = b.length ? b[0].getBoundingClientRect() : null;
    return { text: (h ? h.textContent : '').replace(/\\s+/g, ' ').trim(),
             items: b.length,
             headLeft: hb ? Math.round(hb.left) : null,
             headTop: hb ? Math.round(hb.top) : null,
             itemLeft: first ? Math.round(first.left) : null,
             headW: hb ? Math.round(hb.width) : null,
             grpW: Math.round(g.getBoundingClientRect().width) };
  });
  const nb = nav.getBoundingClientRect();
  return {
    groups: grps.length, heads,
    btnCount: btns.length,
    views: btns.map(b => b.dataset.view || (b.getAttribute('href') || 'LINK')),
    ids: btns.map(b => b.id || '').filter(Boolean),
    badIds: %s.filter(id => !document.getElementById(id)),
    navBox: [Math.round(nb.left), Math.round(nb.top), Math.round(nb.width), Math.round(nb.height)],
    navScrollW: nav.scrollWidth, navClientW: nav.clientWidth,
    navScrollH: nav.scrollHeight, navClientH: nav.clientHeight,
    dir: getComputedStyle(nav).flexDirection,
    docW: document.documentElement.scrollWidth, innerW: window.innerWidth,
    navOverflowX: nav.scrollWidth > nav.clientWidth + 1,
    bpo: (() => { const a = nav.querySelector('a.nav-btn'); return a ? { href: a.getAttribute('href'), target: a.getAttribute('target'), rel: a.getAttribute('rel') } : null; })(),
    footInNav: Boolean(nav.querySelector('.side-foot')),
  };
}""" % json.dumps(EXPECT_IDS)


async def run(width, height, tag):
    async with async_playwright() as p:
        b = await p.chromium.launch()
        ctx = await b.new_context(viewport={"width": width, "height": height}, device_scale_factor=1)
        await ctx.route("https://api.aidodo.kr/**", route_api)
        pg = await ctx.new_page()
        errors = []
        pg.on("console", lambda m: errors.append(m.text[:200]) if m.type == "error" else None)
        pg.on("pageerror", lambda e: errors.append("pageerror: " + str(e)[:200]))
        await pg.goto(ORIGIN + "/admin/", wait_until="domcontentloaded", timeout=60000)
        await pg.fill("#keyInput", "qa-local-key")
        await pg.click("#loginBtn")
        await pg.wait_for_selector("#app:not(.hidden)", timeout=30000)
        await pg.wait_for_timeout(1500)
        res = {"tag": tag, "w": width}
        res["nav"] = await pg.evaluate(NAV_JS)
        res["navMatch"] = res["nav"]["views"] == ["overview", "boardroom", "agentmap", "inquiries",
            "tenants", "sales", "LINK", "cs", "db", "mining", "outreach", "members", "settlements",
            "pro", "trace", "geo", "eco", "role"]

        # 클릭 전환 — 17개 화면
        clicks = []
        for v in EXPECT_VIEWS:
            if not v:
                continue
            ok = await pg.evaluate("""(v) => {
              const b = document.querySelector('nav.side .nav-btn[data-view="' + v + '"]');
              if (!b) return { v, missing: true };
              b.click();
              const view = document.getElementById('view-' + v);
              const others = [...document.querySelectorAll('main.content > section[id^="view-"]')]
                .filter(s => s.id !== 'view-' + v && !s.classList.contains('hidden')).map(s => s.id);
              const on = document.querySelectorAll('nav.side .nav-btn.on');
              const onView = on.length === 1 ? (on[0].dataset.view || '') : 'MULTI/' + on.length;
              return { v, shown: Boolean(view && !view.classList.contains('hidden')), others, on: onView,
                       docW: document.documentElement.scrollWidth, innerW: window.innerWidth };
            }""", v)
            clicks.append(ok)
            await pg.wait_for_timeout(120)
        res["clicks"] = clicks
        res["clickBad"] = [c for c in clicks if not c.get("shown") or c.get("others") or c.get("on") != c.get("v")
                           or c.get("docW", 0) > c.get("innerW", 1)]

        # 에이전트 지도 — 느린 발굴 API 를 기다리지 않고 먼저 그리는지
        T0[0] = time.time()
        await pg.evaluate("""() => { document.querySelector('nav.side .nav-btn[data-view="agentmap"]').click(); }""")
        t0 = time.time()
        marks = {"firstFast": None, "fastNodes": None, "waitCards": None, "miningDone": None}
        for _ in range(int((SLOW / 1000 + 8) * 10)):
            snap = await pg.evaluate("""() => ({
              real: document.querySelectorAll('#amL1 .am-node:not(.am-wait),#amL2 .am-node:not(.am-wait),#amL3 .am-node:not(.am-wait),#amL3 .am-big:not(.am-wait),#amL4 .am-node:not(.am-wait)').length,
              wait: document.querySelectorAll('.am-wait').length,
              waitIds: [...document.querySelectorAll('.am-wait')].map(e => (e.querySelector('.nt,.bh') || {}).textContent || ''),
              l2: document.querySelectorAll('#amL2 .am-node').length,
              l4: document.querySelectorAll('#amL4 .am-node').length,
              miningWait: Boolean(document.querySelector('#amL3 .am-wait .bh, #amL3 .am-big.am-wait')),
              today: (document.querySelector('#amToday') || {}).textContent,
              updated: (document.querySelector('#amUpdated') || {}).textContent.replace(/\\s+/g,' ').trim(),
              wk: (document.querySelector('#amWkCards .wk-card .st') || {}).textContent,
            })""")
            el = round(time.time() - t0, 1)
            if marks["fastNodes"] is None and snap["real"] > 0:
                marks["fastNodes"] = el
            if marks["waitCards"] is None and snap["wait"]:
                marks["waitCards"] = el
            if marks["miningDone"] is None and not snap["miningWait"] and snap["today"] not in (None, "…"):
                marks["miningDone"] = el
                marks["finalSnap"] = snap
                break
            marks["lastSnap"] = snap
            await pg.wait_for_timeout(100)
        res["agentmap"] = marks
        res["miningHits"] = list(HITS)
        res["missing"] = sorted(set(MISSING))

        await pg.wait_for_timeout(400)
        res["docW"] = await pg.evaluate("() => [document.documentElement.scrollWidth, window.innerWidth]")
        res["errors"] = errors[:10]
        nav = await pg.query_selector("nav.side")
        await nav.screenshot(path=os.path.join(OUT, "local-nav-%s.png" % tag))
        await pg.evaluate("""() => { document.querySelector('nav.side .nav-btn[data-view="overview"]').click(); }""")
        await pg.wait_for_timeout(400)
        await pg.screenshot(path=os.path.join(OUT, "local-page-%s.png" % tag))
        await b.close()
        return res


async def main():
    httpd = serve()
    try:
        out = [await run(1440, 900, "1440"), await run(390, 844, "390")]
        print(json.dumps(out, ensure_ascii=False, indent=1))
    finally:
        httpd.shutdown()


asyncio.run(main())
