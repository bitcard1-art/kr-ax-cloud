"""🗺️ cloud.aidodo.kr/admin/#agentmap 라이브 검증 — 가르미(GAREUMI) 6번째 카드.

관리자 키(PLATFORM_ADMIN_KEY)로 실제 로그인해 실데이터로 확인한다.
- 워커 밴드 카드 6장(캐미·보내미·비추미·이어미·셈이·가르미) · 가르미 표기/상태
- 본부 인원 문구(50명 · 52석 · 여섯 무리 17기)
- 1440×900 · 390×844 콘솔/페이지 에러 0, 가로 넘침 0, 카드 겹침 0
- 스크린샷: downloads/aidodo-agentmap-gareumi-{1440,390}.png (+ 밴드 크롭)
"""
import asyncio, json, os

os.environ.setdefault("LD_LIBRARY_PATH", "/workspace/.libs/ext/usr/lib/x86_64-linux-gnu")
from playwright.async_api import async_playwright  # noqa: E402

URL = "https://cloud.aidodo.kr/admin/#agentmap"
KEY = os.environ.get("PLATFORM_ADMIN_KEY", "")
OUT = "/workspace/downloads"
os.makedirs(OUT, exist_ok=True)


async def run(width, height, tag):
    async with async_playwright() as p:
        b = await p.chromium.launch()
        ctx = await b.new_context(viewport={"width": width, "height": height}, device_scale_factor=1)
        pg = await ctx.new_page()
        errors = []
        pg.on("console", lambda m: errors.append(m.text[:180]) if m.type == "error" else None)
        pg.on("pageerror", lambda e: errors.append("pageerror: " + str(e)[:180]))
        await pg.goto(URL, wait_until="domcontentloaded", timeout=90000)
        await pg.fill("#keyInput", KEY)
        await pg.click("#loginBtn")
        await pg.wait_for_selector("#app:not(.hidden)", timeout=60000)
        await pg.wait_for_timeout(1500)
        await pg.click('nav.side .nav-btn[data-view="agentmap"]')
        try:
            await pg.wait_for_function("() => document.querySelectorAll('#amWkCards .wk-card').length >= 6", timeout=60000)
        except Exception as exc:
            errors.append("band_wait: " + str(exc)[:120])
        await pg.wait_for_timeout(2500)
        res = {"tag": tag, "w": width, "url": pg.url}
        res["cards"] = await pg.evaluate("""() => [...document.querySelectorAll('#amWkCards .wk-card')].map((c) => ({
          name: (c.querySelector('.nm')||{}).textContent.replace(/\\s+/g,' ').trim(),
          st: (c.querySelector('.st')||{}).textContent.replace(/\\s+/g,' ').trim(),
          sub: (c.querySelector('.sub')||{}).textContent.replace(/\\s+/g,' ').trim(),
          on: c.classList.contains('on') }))""")
        res["note"] = await pg.evaluate("() => ((document.querySelector('.wk-note')||{}).textContent||'').replace(/\\s+/g,' ').trim()")
        res["cols"] = await pg.evaluate("() => getComputedStyle(document.querySelector('#amWkCards')).gridTemplateColumns")
        res["overflow"] = await pg.evaluate("() => ({doc: document.documentElement.scrollWidth, inner: window.innerWidth, body: document.body.scrollWidth})")
        res["overlap"] = await pg.evaluate("""() => {
          const b=[...document.querySelectorAll('#amWkCards .wk-card')].map(c=>c.getBoundingClientRect()); let n=[];
          for (let i=0;i<b.length;i++) for (let j=i+1;j<b.length;j++) {
            const x=b[i], y=b[j];
            if (x.left < y.right-1 && y.left < x.right-1 && x.top < y.bottom-1 && y.top < x.bottom-1) n.push(i+'/'+j);
          } return n; }""")
        res["stats"] = await pg.evaluate("""() => { const t=(id)=>((document.querySelector(id)||{}).textContent||'').trim();
          return {agents:t('#amAgents'), workers:t('#amWorkerCount'), pending:t('#amPending'), today:t('#amToday')}; }""")
        band = await pg.query_selector("#amWorkers")
        if band:
            await band.scroll_into_view_if_needed()
            await pg.wait_for_timeout(500)
            await pg.screenshot(path=os.path.join(OUT, "aidodo-agentmap-gareumi-%s.png" % tag))
            await band.screenshot(path=os.path.join(OUT, "aidodo-agentmap-gareumi-%s-band.png" % tag))
        res["errors"] = errors[:8]
        await b.close()
        return res


async def main():
    out = [await run(1440, 900, "1440"), await run(390, 844, "390")]
    print(json.dumps(out, ensure_ascii=False, indent=1))


asyncio.run(main())
