"""🗺️ 에이전트 지도 — 라이브(cloud.aidodo.kr) 검증.

관리자 키(환경변수 PLATFORM_ADMIN_KEY)로 실제 로그인해 실데이터로 확인한다.
- #agentmap 해시 진입, 1440×900 · 390×844 콘솔 에러 0 / 가로 넘침 0
- 요약 수치·노드 수·워커 칩·노드 클릭 상세·관리 화면 이동
- 스크린샷: screenshots/agentmap/live-{1440,390}-*.png
"""
import asyncio, json, os

os.environ.setdefault("LD_LIBRARY_PATH", "/workspace/.libs/ext/usr/lib/x86_64-linux-gnu")
from playwright.async_api import async_playwright  # noqa: E402

URL = "https://cloud.aidodo.kr/admin/"
KEY = os.environ.get("PLATFORM_ADMIN_KEY", "")
OUT = "/workspace/work/kr-ax-cloud/screenshots/agentmap"
os.makedirs(OUT, exist_ok=True)


async def run(width, height, tag, direct_hash=True):
    async with async_playwright() as p:
        b = await p.chromium.launch()
        ctx = await b.new_context(viewport={"width": width, "height": height}, device_scale_factor=1)
        pg = await ctx.new_page()
        errors = []
        pg.on("console", lambda m: errors.append(m.text[:200]) if m.type == "error" else None)
        pg.on("pageerror", lambda e: errors.append("pageerror: " + str(e)[:200]))
        await pg.goto(URL + ("#agentmap" if direct_hash else ""), wait_until="domcontentloaded", timeout=90000)
        await pg.fill("#keyInput", KEY)
        await pg.click("#loginBtn")
        await pg.wait_for_selector("#app:not(.hidden)", timeout=60000)
        await pg.wait_for_timeout(1500)
        if not direct_hash:
            await pg.click('nav.side .nav-btn[data-view="agentmap"]')
        # 지도 데이터가 채워질 때까지
        try:
            await pg.wait_for_function("() => document.querySelectorAll('#amL2 [data-amnode]').length > 5", timeout=45000)
        except Exception as exc:
            errors.append("map_wait: " + str(exc)[:120])
        await pg.wait_for_timeout(2500)
        res = {"tag": tag, "url": pg.url}
        res["view"] = await pg.evaluate("() => { const s=document.querySelector('#view-agentmap'); return {visible: s && !s.classList.contains('hidden'), navOn: (document.querySelector('nav.side .nav-btn.on')||{}).dataset ? document.querySelector('nav.side .nav-btn.on').dataset.view : null}; }")
        res["stats"] = await pg.evaluate("""() => { const t=(id)=>((document.querySelector(id)||{}).textContent||'').trim();
          return {agents:t('#amAgents'), agentsSub:t('#amAgentsSub'), workers:t('#amWorkerCount'), workersSub:t('#amWorkerSub'),
                  pending:t('#amPending'), pendingSub:t('#amPendingSub'), today:t('#amToday'), todaySub:t('#amTodaySub'), updated:t('#amUpdated')}; }""")
        res["nodes"] = await pg.evaluate("""() => ({l1:document.querySelectorAll('#amL1 [data-amnode]').length, l2:document.querySelectorAll('#amL2 [data-amnode]').length,
          l3:document.querySelectorAll('#amL3 [data-amnode]').length, l4:document.querySelectorAll('#amL4 [data-amnode]').length,
          chips:document.querySelectorAll('#amL3 .am-w').length,
          sample:[...document.querySelectorAll('#amL3 .am-w')].slice(0,3).map(x=>x.textContent.replace(/\\s+/g,' ').trim()),
          agent1:((document.querySelector('#amL2 [data-amnode]')||{}).textContent||'').replace(/\\s+/g,' ').trim()})""")
        res["overflow"] = await pg.evaluate("() => ({doc:document.documentElement.scrollWidth, inner:window.innerWidth, body:document.body.scrollWidth})")
        await pg.evaluate("() => window.scrollTo(0,0)")
        await pg.wait_for_timeout(400)
        await pg.screenshot(path=os.path.join(OUT, "live-%s-top.png" % tag))
        # 노드 클릭 → 상세
        await pg.click('#amL3 [data-amnode="mining"]')
        await pg.wait_for_timeout(800)
        res["detail"] = await pg.evaluate("""() => { const el=document.querySelector('#amDetail');
          return {visible: el && !el.classList.contains('hidden'), title: ((el||{}).querySelector?((el.querySelector('h3')||{}).textContent||''):''),
                  hasGo: !!(el && el.querySelector('[data-amgo]')), text:(el?(el.textContent||'').replace(/\\s+/g,' ').trim().slice(0,260):'')}; }""")
        await pg.evaluate("() => window.scrollTo(0,0)")
        await pg.wait_for_timeout(300)
        await pg.screenshot(path=os.path.join(OUT, "live-%s-full.png" % tag), full_page=True)
        res["overflow_after"] = await pg.evaluate("() => ({doc:document.documentElement.scrollWidth, inner:window.innerWidth})")
        # 이동 동작 확인
        await pg.click('#amDetail [data-amgo]')
        await pg.wait_for_timeout(2500)
        res["move"] = await pg.evaluate("() => { const s=document.querySelector('#view-mining'); return {view: (document.querySelector('nav.side .nav-btn.on')||{}).dataset.view, visible: s? !s.classList.contains('hidden'):null}; }")
        res["errors"] = errors[:8]
        await b.close()
        return res


async def main():
    out = [await run(1440, 900, "1440"), await run(390, 844, "390")]
    print(json.dumps(out, ensure_ascii=False, indent=1))


asyncio.run(main())
