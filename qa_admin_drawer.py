"""어드민 좌측 메뉴 ☰ 서랍 — 로컬 QA(고정 응답).

admin/index.html 을 정적 서버(127.0.0.1:8921)로 열고 api.aidodo.kr 호출을 qa-fixtures/agentmap/*.json 으로 갈아끼운다.

확인 항목 (1440×900 · 390×844)
1. 기본: 서랍 닫힘(왼쪽 -102%) · 본문 전체 폭(사이드 자리 0px) · 헤더 폭 = 뷰포트 · 가로 넘침 0
2. ☰ 클릭: 서랍 왼쪽 0 · 베일 표시 · ☰ aria-expanded=true
3. 닫기: 베일 / ✕ / ESC / 메뉴 클릭(뷰 전환)
4. 보존: 17개 data-view · 13개 배지 ID · 5개 테마 그룹 · 뷰 전환 시 해당 #view-* 하나만 표시
5. 가로 넘침 0px · 콘솔/페이지 에러 0건
스크린샷: work/kr-ax-cloud/screenshots/drawer/admin-{1440|390}-{default|drawer|after}.png
"""
import asyncio, functools, http.server, json, os, socketserver, threading

os.environ.setdefault("LD_LIBRARY_PATH", "/workspace/.libs/ext/usr/lib/x86_64-linux-gnu")
from playwright.async_api import async_playwright  # noqa: E402

ROOT = "/workspace/work/kr-ax-cloud"
PORT = 8921
ORIGIN = "http://127.0.0.1:%d" % PORT
OUT = os.path.join(ROOT, "screenshots", "drawer")
FIX = os.path.join(ROOT, "qa-fixtures", "agentmap")
os.makedirs(OUT, exist_ok=True)
MISSING = []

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
    "/v1/account/session": {"ok": True, "authenticated": False},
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
VIEWS = ["overview", "boardroom", "agentmap", "inquiries", "tenants", "sales", "cs",
         "db", "mining", "outreach", "members", "settlements", "pro",
         "trace", "geo", "eco", "role"]
IDS = ["navAwaiting", "navBoardroom", "navAgentMap", "navInq", "navTenants", "navSales",
       "navDb", "navMining", "navOutreach", "navMembers", "navStl", "navPro", "navCs"]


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
    elif path in BUILTIN:
        body = BUILTIN[path]
    elif path in ROUTES:
        body = json.load(open(os.path.join(FIX, ROUTES[path]), encoding="utf-8"))
    if body is None:
        MISSING.append(path)
        await route.fulfill(status=404, headers={**CORS, "content-type": "application/json"},
                            body=json.dumps({"ok": False, "error": "mock_not_found", "path": path}))
        return
    await route.fulfill(status=200, headers={**CORS, "content-type": "application/json"},
                        body=json.dumps(body, ensure_ascii=False))


STATE = """() => {
  const nav = document.getElementById('sideNav');
  const r = nav.getBoundingClientRect();
  const cs = getComputedStyle(nav);
  const main = document.querySelector('main.content').getBoundingClientRect();
  const hd = document.querySelector('header.top').getBoundingClientRect();
  const v = document.getElementById('navToggle').getBoundingClientRect();
  return {open: document.body.classList.contains('nav-open'),
          navX: Math.round(r.x), navW: Math.round(r.width), vis: cs.visibility,
          mainX: Math.round(main.x), mainW: Math.round(main.width),
          headerX: Math.round(hd.x), headerW: Math.round(hd.width),
          toggle: [Math.round(v.x), Math.round(v.y), Math.round(v.width)],
          expanded: document.getElementById('navToggle').getAttribute('aria-expanded'),
          navAria: nav.getAttribute('aria-hidden'),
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
          foot: Boolean(nav.querySelector('.side-foot')),
          closeBtn: Boolean(nav.querySelector('#navClose')),
          navScrollW: nav.scrollWidth, navClientW: nav.clientWidth};
}"""


async def run(width, height, tag):
    async with async_playwright() as p:
        b = await p.chromium.launch()
        ctx = await b.new_context(viewport={"width": width, "height": height}, device_scale_factor=1)
        await ctx.route("https://api.aidodo.kr/**", route_api)
        pg = await ctx.new_page()
        errors = []
        pg.on("console", lambda m: errors.append(("console: " + m.text)[:200]) if m.type == "error" else None)
        pg.on("pageerror", lambda e: errors.append(("pageerror: " + str(e))[:200]))
        await pg.goto(ORIGIN + "/admin/", wait_until="domcontentloaded", timeout=60000)
        await pg.fill("#keyInput", "qa-local-key")
        await pg.click("#loginBtn")
        await pg.wait_for_selector("#app:not(.hidden)", timeout=30000)
        await pg.wait_for_timeout(1800)

        res = {"tag": tag, "w": width}
        res["default"] = await pg.evaluate(STATE)
        res["inventory"] = await pg.evaluate(INV, IDS)
        await pg.screenshot(path=os.path.join(OUT, "admin-%s-default.png" % tag))

        # ☰ → 서랍 열림
        await pg.click("#navToggle")
        await pg.wait_for_timeout(600)
        res["opened"] = await pg.evaluate(STATE)
        await pg.screenshot(path=os.path.join(OUT, "admin-%s-drawer.png" % tag))

        # 베일 클릭으로 닫기
        await pg.mouse.click(width - 8, min(height - 8, 700))
        await pg.wait_for_timeout(500)
        res["close_veil"] = await pg.evaluate(STATE)

        # ✕ 로 닫기
        await pg.click("#navToggle"); await pg.wait_for_timeout(500)
        await pg.click("#navClose"); await pg.wait_for_timeout(500)
        res["close_x"] = await pg.evaluate(STATE)

        # ESC 로 닫기
        await pg.click("#navToggle"); await pg.wait_for_timeout(500)
        await pg.keyboard.press("Escape"); await pg.wait_for_timeout(500)
        res["close_esc"] = await pg.evaluate(STATE)

        # 뷰 전환 — 서랍을 열고 각 메뉴를 눌러 17개 화면
        clicks = []
        for v in VIEWS:
            await pg.click("#navToggle"); await pg.wait_for_timeout(320)
            got = await pg.evaluate("""(v) => {
              const b = document.querySelector('#sideNav .nav-btn[data-view="' + v + '"]');
              if (!b) return {v, missing: true};
              b.click();
              return {v, on: document.querySelectorAll('#sideNav .nav-btn.on').length};
            }""", v)
            await pg.wait_for_timeout(260)
            check = await pg.evaluate("""(v) => {
              const el = document.getElementById('view-' + v);
              const others = [...document.querySelectorAll('main.content > section[id^="view-"]')]
                .filter(s => s.id !== 'view-' + v && !s.classList.contains('hidden')).map(s => s.id);
              const on = document.querySelector('#sideNav .nav-btn.on');
              return {shown: Boolean(el && !el.classList.contains('hidden')), others,
                      onView: on ? (on.dataset.view || 'LINK') : '',
                      open: document.body.classList.contains('nav-open'),
                      overflow: document.documentElement.scrollWidth - innerWidth,
                      alerts: (document.getElementById('alertBox') || {}).className || ''};
            }""", v)
            clicks.append({**got, **check})
        res["clicks"] = clicks
        res["clickBad"] = [c for c in clicks if c.get("missing") or not c.get("shown") or c.get("others")
                           or c.get("onView") != c.get("v") or c.get("open") or c.get("overflow", 0) > 0]

        # 아직 닫혀 있는지 + 가로 넘침
        await pg.wait_for_timeout(300)
        res["after"] = await pg.evaluate(STATE)
        res["final"] = await pg.evaluate("() => [document.documentElement.scrollWidth, window.innerWidth]")
        await pg.screenshot(path=os.path.join(OUT, "admin-%s-after.png" % tag))

        res["missingApi"] = sorted(set(MISSING))
        MISSING.clear()
        res["errors"] = errors[:10]
        await b.close()
        return res


async def main():
    httpd = serve()
    try:
        out = [await run(1440, 900, "1440"), await run(390, 844, "390")]
        print(json.dumps(out, ensure_ascii=False, indent=1))
    finally:
        httpd.shutdown()


if __name__ == "__main__":
    asyncio.run(main())
