"""🗺️ 에이전트 지도 — 로컬 렌더링 QA (API 는 라이브 응답 fixture 로 대체).

- 정적 서버(127.0.0.1:8899)로 admin/index.html 을 열고
- Playwright 라우팅으로 api.aidodo.kr 호출을 fixture JSON 으로 갈아끼워
  콘솔 에러 0, 390/1440 가로 넘침 없음, 노드 클릭 → 상세 → 관리 화면 이동을 검증한다.
"""
import asyncio, functools, http.server, json, os, socketserver, threading

os.environ.setdefault("LD_LIBRARY_PATH", "/workspace/.libs/ext/usr/lib/x86_64-linux-gnu")
from playwright.async_api import async_playwright  # noqa: E402

ROOT = "/workspace/work/kr-ax-cloud"
FIX = "/workspace/work/kr-ax-cloud/qa-fixtures/agentmap"
OUT = os.path.join(ROOT, "screenshots", "agentmap")
PORT = 8899
ORIGIN = "http://127.0.0.1:%d" % PORT
os.makedirs(OUT, exist_ok=True)

ROUTES = [
    ("/v1/cs/catalog", "catalog.json"),
    ("/v1/platform/mining/status", "mining.json"),
    ("/v1/platform/sales/overview", "sales.json"),
    ("/v1/platform/sales/pipeline", "pipeline.json"),
    ("/v1/platform/pro/experts", "pro.json"),
    ("/v1/admin/cs/summary", "cs.json"),
    ("/v1/platform/trace/pay/summary", "pay.json"),
    ("/v1/platform/overview", "overview.json"),
    ("/v1/admin/trace/geo", "tracegeo.json"),
]
# 화면 곳곳이 함께 부르는 부가 경로 — 지도 검증과 상관없는 값은 빈 응답으로 채운다.
BUILTIN = {
    "/v1/platform/inquiries": {"ok": True, "total": 0, "inquiries": []},
    "/v1/platform/members": {"ok": True, "total": 0, "returned": 0, "members": []},
    "/v1/kamf/stats": {"ok": True},
    "/v1/platform/mining/targets": {"ok": True, "total": 0, "rows": []},
    "/v1/platform/mining/leads": {"ok": True, "total": 0, "rows": []},
}


def serve():
    handler = functools.partial(http.server.SimpleHTTPRequestHandler, directory=ROOT)
    socketserver.TCPServer.allow_reuse_address = True
    httpd = socketserver.TCPServer(("127.0.0.1", PORT), handler)
    threading.Thread(target=httpd.serve_forever, daemon=True).start()
    return httpd


CORS = {
    "access-control-allow-origin": ORIGIN,
    "access-control-allow-credentials": "true",
    "access-control-allow-headers": "content-type,x-admin-key,authorization",
    "access-control-allow-methods": "GET,POST,OPTIONS",
    "cache-control": "no-store",
}


async def route_api(route, request):
    if request.method == "OPTIONS":
        await route.fulfill(status=204, headers=CORS, body="")
        return
    url = request.url
    path = url.split("api.aidodo.kr", 1)[1].split("?")[0]
    body = None
    if path in ("/health", "/"):
        body = {"ok": True, "service": "b2b-aidodo-api", "version": "1.30.0-mock"}
    elif path == "/mcp":
        body = json.load(open(os.path.join(FIX, "mcp.json"), encoding="utf-8"))
    elif path == "/v1/account/session":
        body = {"ok": True, "authenticated": False}
    elif path in BUILTIN:
        body = BUILTIN[path]
    else:
        for prefix, name in ROUTES:
            if path == prefix or path.startswith(prefix):
                body = json.load(open(os.path.join(FIX, name), encoding="utf-8"))
                break
    if body is None:
        await route.fulfill(status=404, headers={**CORS, "content-type": "application/json"},
                            body=json.dumps({"ok": False, "error": "mock_not_found", "path": path}))
        return
    await route.fulfill(status=200, headers={**CORS, "content-type": "application/json"},
                        body=json.dumps(body, ensure_ascii=False))


async def run(width, height, tag):
    async with async_playwright() as p:
        browser = await p.chromium.launch()
        ctx = await browser.new_context(viewport={"width": width, "height": height}, device_scale_factor=1)
        await ctx.route("https://api.aidodo.kr/**", route_api)
        page = await ctx.new_page()
        errors, warnings = [], []
        page.on("console", lambda m: errors.append(m.text) if m.type == "error" else (warnings.append(m.text) if m.type == "warning" else None))
        page.on("pageerror", lambda e: errors.append("pageerror: " + str(e)))
        page.on("response", lambda r: errors.append("HTTP %d %s" % (r.status, r.url[:90])) if r.status >= 400 else None)
        await page.goto(ORIGIN + "/admin/", wait_until="domcontentloaded", timeout=60000)
        await page.fill("#keyInput", "qa-local-key")
        await page.click("#loginBtn")
        await page.wait_for_selector("#app:not(.hidden)", timeout=30000)
        await page.wait_for_timeout(1500)
        # 지도 열기
        await page.click('nav.side .nav-btn[data-view="agentmap"]')
        await page.wait_for_timeout(3500)
        res = {"tag": tag, "w": width, "h": height}
        res["url"] = page.url
        res["section"] = await page.evaluate("() => { const s=document.querySelector('#view-agentmap'); return s ? !s.classList.contains('hidden') : null }")
        res["stats"] = await page.evaluate("""() => {
          const t = (id) => ((document.querySelector(id) || {}).textContent || '').trim();
          return {agents: t('#amAgents'), agentsSub: t('#amAgentsSub'), workers: t('#amWorkerCount'), workersSub: t('#amWorkerSub'),
                  pending: t('#amPending'), pendingSub: t('#amPendingSub'), today: t('#amToday'), todaySub: t('#amTodaySub'),
                  updated: t('#amUpdated'), nav: t('nav .nav-btn[data-view="agentmap"]')};
        }""")
        res["css"] = await page.evaluate("""() => { const e=document.querySelector('#amL1'); const cs=getComputedStyle(e); return {cols: cs.gridTemplateColumns, cls: e.className, w: Math.round(e.getBoundingClientRect().width), rules: [...document.styleSheets].flatMap(s=>{try{return [...s.cssRules]}catch{return []}}).filter(r=>r.selectorText && r.selectorText.indexOf('amL1')>=0).map(r=>r.cssText)}; }""")
        res["nodes"] = await page.evaluate("""() => ({
          l1: document.querySelectorAll('#amL1 [data-amnode]').length,
          l2: document.querySelectorAll('#amL2 [data-amnode]').length,
          l3: document.querySelectorAll('#amL3 [data-amnode]').length,
          l4: document.querySelectorAll('#amL4 [data-amnode]').length,
          workers: document.querySelectorAll('#amL3 .am-w').length,
          kpis: document.querySelectorAll('#amL3 .am-kpi').length,
          l1n: (document.querySelector('#amL1n')||{}).textContent, l2n: (document.querySelector('#amL2n')||{}).textContent,
          l3n: (document.querySelector('#amL3n')||{}).textContent, l4n: (document.querySelector('#amL4n')||{}).textContent,
        })""")
        res["overflow"] = await page.evaluate("""() => {
          const d = document.documentElement, offenders = [];
          document.querySelectorAll('#view-agentmap *').forEach((el) => {
            const r = el.getBoundingClientRect();
            if (r.width && (r.right > window.innerWidth + 1 || r.left < -1)) offenders.push((el.className||el.tagName) + ' ' + Math.round(r.left) + '..' + Math.round(r.right));
          });
          return {docWidth: d.scrollWidth, bodyWidth: document.body.scrollWidth, inner: window.innerWidth, offenders: offenders.slice(0, 8)};
        }""")
        # 노드 클릭(발굴) → 상세 → 이동
        await page.click('#amL3 [data-amnode="mining"]')
        await page.wait_for_timeout(900)
        res["detail"] = await page.evaluate("""() => {
          const el = document.querySelector('#amDetail');
          return {visible: el ? !el.classList.contains('hidden') : false,
                  title: ((el||{}).querySelector ? ((el.querySelector('h3')||{}).textContent||'') : ''),
                  text: (el ? (el.textContent||'').replace(/\\s+/g,' ').trim().slice(0, 300) : ''),
                  selected: document.querySelectorAll('.am-node.on, .am-big.on').length};
        }""")
        res["overflow_after_click"] = await page.evaluate("() => ({docWidth: document.documentElement.scrollWidth, inner: window.innerWidth})")
        await page.evaluate("() => window.scrollTo(0, 0)")
        await page.wait_for_timeout(500)
        await page.screenshot(path=os.path.join(OUT, "local-%s-agentmap.png" % tag), full_page=True)
        await page.screenshot(path=os.path.join(OUT, "local-%s-viewport.png" % tag))
        if width <= 640:
            # 모바일: 구간별 뷰포트 컷
            for name, sel in [("layer1", "#amL1"), ("layer2", "#amL2"), ("layer3", "#amL3"), ("layer4", "#amL4")]:
                await page.evaluate("() => window.scrollTo(0, 0)")
                el = await page.query_selector(sel)
                if el:
                    await el.scroll_into_view_if_needed()
                    await page.wait_for_timeout(250)
                    await page.screenshot(path=os.path.join(OUT, "local-%s-%s.png" % (tag, name)))
        # 관리 화면 이동
        await page.click('#amDetail [data-amgo]')
        await page.wait_for_timeout(2500)
        res["after_move"] = await page.evaluate("""() => {
          const on = document.querySelector('nav.side .nav-btn.on');
          return {view: on ? on.dataset.view : null, hash: location.hash,
                  miningVisible: (() => { const s=document.querySelector('#view-mining'); return s ? !s.classList.contains('hidden') : null })()};
        }""")
        await page.screenshot(path=os.path.join(OUT, "local-%s-moved.png" % tag), full_page=True)
        # 상세 닫기 확인 (지도로 돌아와서)
        await page.click('nav.side .nav-btn[data-view="agentmap"]')
        await page.wait_for_timeout(1200)
        await page.click('#amL1 [data-amnode="dodo"]')
        await page.wait_for_timeout(600)
        res["dodo_detail"] = await page.evaluate("() => { const el=document.querySelector('#amDetail'); return {visible: el && !el.classList.contains('hidden'), title: (el.querySelector('h3')||{}).textContent}; }")
        await page.click('#amDetail [data-amclose]')
        await page.wait_for_timeout(400)
        res["closed"] = await page.evaluate("() => { const el=document.querySelector('#amDetail'); return {hidden: el.classList.contains('hidden'), selected: document.querySelectorAll('.am-node.on,.am-big.on').length}; }")
        res["errors"] = errors[:10]
        res["warnings"] = warnings[:5]
        await browser.close()
        return res


async def main():
    httpd = serve()
    try:
        out = []
        for w, h, tag in [(1440, 900, "1440"), (390, 844, "390")]:
            out.append(await run(w, h, tag))
        print(json.dumps(out, ensure_ascii=False, indent=1))
    finally:
        httpd.shutdown()


asyncio.run(main())
