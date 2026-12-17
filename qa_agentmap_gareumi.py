"""🛰️ 24시 자동화 워커 밴드 — 가르미(GAREUMI) 6번째 카드 로컬 QA.

정적 서버(127.0.0.1:8911)로 admin/index.html 을 열고, api.aidodo.kr 호출을
qa-fixtures/agentmap/*.json 으로 갈아끼워 워커 밴드만 본다.
- 카드 6장(캐미·보내미·비추미·이어미·셈이·가르미), 가르미 표기·순서
- 1440 / 390 가로 넘침 0, 카드 겹침 0, 콘솔 에러 0
"""
import asyncio, functools, http.server, json, os, socketserver, threading

os.environ.setdefault("LD_LIBRARY_PATH", "/workspace/.libs/ext/usr/lib/x86_64-linux-gnu")
from playwright.async_api import async_playwright  # noqa: E402

ROOT = "/workspace/work/kr-ax-cloud"
FIX = os.path.join(ROOT, "qa-fixtures", "agentmap")
OUT = os.path.join(ROOT, "screenshots", "agentmap")
PORT = 8911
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
    ("/v1/platform/outreach/status", "outreach.json"),
    ("/v1/admin/divisions/status", "divisions.json"),
]
BUILTIN = {
    "/v1/platform/inquiries": {"ok": True, "total": 0, "inquiries": []},
    "/v1/platform/members": {"ok": True, "total": 0, "returned": 0, "members": []},
    "/v1/kamf/stats": {"ok": True},
    "/v1/platform/mining/targets": {"ok": True, "total": 0, "rows": []},
    "/v1/platform/mining/leads": {"ok": True, "total": 0, "rows": []},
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
        errors = []
        page.on("console", lambda m: errors.append(m.text[:200]) if m.type == "error" else None)
        page.on("pageerror", lambda e: errors.append("pageerror: " + str(e)[:200]))
        await page.goto(ORIGIN + "/admin/", wait_until="domcontentloaded", timeout=60000)
        await page.fill("#keyInput", "qa-local-key")
        await page.click("#loginBtn")
        await page.wait_for_selector("#app:not(.hidden)", timeout=30000)
        await page.wait_for_timeout(1200)
        await page.click('nav.side .nav-btn[data-view="agentmap"]')
        await page.wait_for_timeout(3000)
        res = {"tag": tag, "w": width}
        res["cards"] = await page.evaluate("""() => [...document.querySelectorAll('#amWkCards .wk-card')].map((c) => ({
          name: (c.querySelector('.nm')||{}).textContent.replace(/\\s+/g,' ').trim(),
          st: (c.querySelector('.st')||{}).textContent.replace(/\\s+/g,' ').trim(),
          sub: (c.querySelector('.sub')||{}).textContent.replace(/\\s+/g,' ').trim(),
          on: c.classList.contains('on'),
          box: (() => { const r=c.getBoundingClientRect(); return [Math.round(r.left), Math.round(r.top), Math.round(r.width), Math.round(r.height)]; })(),
        }))""")
        res["note"] = await page.evaluate("() => ((document.querySelector('.wk-note')||{}).textContent||'').replace(/\\s+/g,' ').trim()")
        res["cols"] = await page.evaluate("() => getComputedStyle(document.querySelector('#amWkCards')).gridTemplateColumns")
        res["overflow"] = await page.evaluate("() => ({doc: document.documentElement.scrollWidth, inner: window.innerWidth})")
        res["overlap"] = await page.evaluate("""() => {
          const b=[...document.querySelectorAll('#amWkCards .wk-card')].map(c=>c.getBoundingClientRect()); let n=0;
          for (let i=0;i<b.length;i++) for (let j=i+1;j<b.length;j++) {
            const x=b[i], y=b[j];
            if (x.left < y.right-1 && y.left < x.right-1 && x.top < y.bottom-1 && y.top < x.bottom-1) n++;
          } return n; }""")
        band = await page.query_selector("#amWorkers")
        if band:
            await band.scroll_into_view_if_needed()
            await page.wait_for_timeout(400)
            await page.screenshot(path=os.path.join(OUT, "gareumi-%s-band.png" % tag))
            await band.screenshot(path=os.path.join(OUT, "gareumi-%s-band-el.png" % tag))
        res["errors"] = errors[:10]
        await browser.close()
        return res


async def main():
    httpd = serve()
    try:
        out = [await run(1440, 900, "1440"), await run(390, 844, "390")]
        print(json.dumps(out, ensure_ascii=False, indent=1))
    finally:
        httpd.shutdown()


asyncio.run(main())
