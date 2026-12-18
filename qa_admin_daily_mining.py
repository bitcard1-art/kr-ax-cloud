"""📊 어드민 일자별 데이터 채굴·보강 현황(📊 panel) — 로컬 QA (고정 응답).

admin/index.html 을 정적 서버(127.0.0.1:8931)로 열고 api.aidodo.kr 호출을 qa-fixtures 로 갈아끼운다.
  · /v1/admin/mining/daily-stats → qa-fixtures/mining-daily.json (실제 시드 스냅샷으로 만든 응답)
확인 (1440×900 · 390×844)
  · 발굴 화면(#view-mining)의 📊 패널에 14일 표·요약 카드가 뜬다 (오늘 행 강조 · 최신 날짜가 첫 행)
  · 새로고침 버튼 → ?refresh=1 요청
  · 가로 넘침 0px · 콘솔/페이지 에러 0
스크린샷: downloads/admin-daily-mining-{1440|390}.png (패널 크롭 포함)
"""
import asyncio, functools, http.server, json, os, socketserver, threading

os.environ.setdefault("LD_LIBRARY_PATH", "/workspace/.libs/ext/usr/lib/x86_64-linux-gnu")
from playwright.async_api import async_playwright  # noqa: E402

ROOT = "/workspace/work/kr-ax-cloud"
PORT = 8931
ORIGIN = "http://127.0.0.1:%d" % PORT
FIX = os.path.join(ROOT, "qa-fixtures", "agentmap")
DAILY = os.path.join(ROOT, "qa-fixtures", "mining-daily.json")
SHOTS = "/workspace/downloads"
MISSING = []
SEEN = []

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
    url = request.url
    SEEN.append(url.split("api.aidodo.kr", 1)[1])
    path = url.split("api.aidodo.kr", 1)[1].split("?")[0]
    body = None
    if path in ("/health", "/"):
        body = {"ok": True, "service": "b2b-aidodo-api", "version": "qa-mock"}
    elif path == "/mcp":
        body = json.load(open(os.path.join(FIX, "mcp.json"), encoding="utf-8"))
    elif path == "/v1/admin/mining/daily-stats":
        body = json.load(open(DAILY, encoding="utf-8"))
        if "refresh=1" in url:
            body = {**body, "refreshing": True}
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


PROBE = """() => {
  const panel = document.getElementById('mdPanel');
  const tbl = panel ? panel.querySelector('#mdTable table') : null;
  const rows = tbl ? [...tbl.querySelectorAll('tbody tr')] : [];
  const today = rows.find(r => r.classList.contains('md-row-today'));
  const cards = ['mdTodayStores','mdTodayLeads','mdTodayCarryEmail','mdTodayCarrySns','mdTotalStores','mdTotalLeads']
    .map(id => { const el = document.getElementById(id); return el ? el.textContent.trim() : null; });
  const panelRect = panel ? panel.getBoundingClientRect() : null;
  const tblWrap = panel ? panel.querySelector('.tbl-wrap') : null;
  return {
    hasPanel: Boolean(panel), visible: Boolean(panel && panel.offsetParent !== null),
    rowCount: rows.length,
    firstRowToday: Boolean(rows[0] && rows[0].classList.contains('md-row-today')),
    todayCount: rows.filter(r => r.classList.contains('md-row-today')).length,
    todayText: today ? today.innerText.replace(/\\s+/g, ' ').trim().slice(0, 120) : null,
    firstDate: rows[0] ? rows[0].querySelector('.md-day')?.textContent.trim() : null,
    lastDate: rows[rows.length - 1] ? rows[rows.length - 1].querySelector('.md-day')?.textContent.trim() : null,
    cards,
    badge: (document.getElementById('mdBadge') || {}).textContent || null,
    meta: (document.getElementById('mdMeta') || {}).textContent || null,
    panelW: panelRect ? Math.round(panelRect.width) : null,
    panelRight: panelRect ? Math.round(panelRect.right) : null,
    tblScrollW: tblWrap ? tblWrap.scrollWidth : null,
    tblClientW: tblWrap ? tblWrap.clientWidth : null,
    docW: document.documentElement.scrollWidth, innerW: innerWidth,
    overflow: document.documentElement.scrollWidth - innerWidth,
    todayBg: today ? getComputedStyle(today.querySelector('td')).backgroundColor : null,
  };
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
        await pg.wait_for_timeout(1200)

        # 좌측 서랍 → 발굴 화면
        await pg.click("#navToggle")
        await pg.wait_for_timeout(400)
        await pg.click('#sideNav .nav-btn[data-view="mining"]')
        await pg.wait_for_timeout(900)
        await pg.wait_for_selector("#mdTable table", timeout=15000)
        await pg.wait_for_timeout(400)

        res = {"tag": tag, "w": width}
        res["probe"] = await pg.evaluate(PROBE)

        # 패널이 보이게 스크롤 후 스크린샷 (뷰포트 전체 + 패널 크롭)
        await pg.evaluate("(() => { const el = document.getElementById('mdPanel'); const top = el.getBoundingClientRect().top + window.scrollY; window.scrollTo(0, Math.max(0, top - 74)); })()")
        await pg.wait_for_timeout(300)
        await pg.screenshot(path=os.path.join(SHOTS, "admin-daily-mining-%s.png" % tag))
        el = await pg.query_selector("#mdPanel")
        if el:
            await el.screenshot(path=os.path.join(SHOTS, "admin-daily-mining-%s-panel.png" % tag))

        # 새로고침 버튼 → ?refresh=1 요청 확인
        before = len(SEEN)
        await pg.click("#mdRefresh")
        await pg.wait_for_timeout(900)
        res["refreshSeen"] = [u for u in SEEN[before:] if "daily-stats" in u]
        res["toast"] = await pg.evaluate("() => (document.getElementById('toast')||{}).textContent || ''")
        res["overflowAfter"] = await pg.evaluate("() => document.documentElement.scrollWidth - innerWidth")
        res["probeAfter"] = await pg.evaluate(PROBE)

        res["missingApi"] = sorted(set(MISSING))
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
