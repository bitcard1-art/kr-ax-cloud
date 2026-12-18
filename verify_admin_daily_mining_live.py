"""📊 cloud.aidodo.kr/admin/ 일자별 데이터 채굴·보강 현황 — 라이브 검증 (1440×900 · 390×844).

관리자 키(PLATFORM_ADMIN_KEY)로 실제 로그인해 실제 데이터로 확인한다.
  · 발굴 화면(#view-mining)의 📊 패널: 14일 표 · 오늘 행 강조 · 요약 카드 6개
  · GET /v1/admin/mining/daily-stats 응답 시간(1~2초 이내) · 500 없음
  · 새로고침 버튼 → ?refresh=1 요청 · 잠시 뒤 재조회
  · 가로 넘침 0px · 콘솔/페이지 에러 0
스크린샷: downloads/admin-daily-mining-1440.png · downloads/admin-daily-mining-390.png (+ panel 크롭)
"""
import asyncio, json, os

os.environ.setdefault("LD_LIBRARY_PATH", "/workspace/.libs/ext/usr/lib/x86_64-linux-gnu")
from playwright.async_api import async_playwright  # noqa: E402

URL = "https://cloud.aidodo.kr/admin/"
API = "https://api.aidodo.kr/v1/admin/mining/daily-stats"
KEY = os.environ.get("PLATFORM_ADMIN_KEY", "")
OUT = "/workspace/downloads"
os.makedirs(OUT, exist_ok=True)

PROBE = """() => {
  const panel = document.getElementById('mdPanel');
  const tbl = panel ? panel.querySelector('#mdTable table') : null;
  const rows = tbl ? [...tbl.querySelectorAll('tbody tr')] : [];
  const today = rows.find(r => r.classList.contains('md-row-today'));
  const cards = ['mdTodayStores','mdTodayLeads','mdTodayCarryEmail','mdTodayCarrySns','mdTotalStores','mdTotalLeads']
    .map(id => { const el = document.getElementById(id); return el ? el.textContent.trim() : null; });
  const tblWrap = panel ? panel.querySelector('.tbl-wrap') : null;
  return {
    hasPanel: Boolean(panel), visible: Boolean(panel && panel.offsetParent !== null),
    rowCount: rows.length,
    firstRowToday: Boolean(rows[0] && rows[0].classList.contains('md-row-today')),
    todayCount: rows.filter(r => r.classList.contains('md-row-today')).length,
    todayText: today ? today.innerText.replace(/\\s+/g, ' ').trim().slice(0, 160) : null,
    firstDate: rows[0] ? rows[0].querySelector('.md-day')?.textContent.trim() : null,
    lastDate: rows[rows.length - 1] ? rows[rows.length - 1].querySelector('.md-day')?.textContent.trim() : null,
    cards,
    badge: (document.getElementById('mdBadge') || {}).textContent || null,
    meta: (document.getElementById('mdMeta') || {}).textContent || null,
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
        pg = await ctx.new_page()
        errors, bad, dailies = [], [], []
        pg.on("console", lambda m: errors.append(("console: " + m.text)[:200]) if m.type == "error" else None)
        pg.on("pageerror", lambda e: errors.append(("pageerror: " + str(e))[:200]))
        pg.on("response", lambda r: bad.append([r.status, r.url[:140]]) if r.status >= 400 else None)

        async def on_resp(r):
            if "/v1/admin/mining/daily-stats" in r.url:
                h = await r.request.all_headers()
                dailies.append({"url": r.url.split("api.aidodo.kr", 1)[-1], "status": r.status,
                                "ms": round(r.request.timing.get("responseEnd", -1)) if r.request.timing else None})
        pg.on("response", lambda r: asyncio.ensure_future(on_resp(r)))

        await pg.goto(URL, wait_until="domcontentloaded", timeout=90000)
        await pg.fill("#keyInput", KEY)
        await pg.click("#loginBtn")
        await pg.wait_for_selector("#app:not(.hidden)", timeout=90000)
        await pg.wait_for_timeout(2500)

        # 좌측 서랍 → 발굴 화면
        await pg.click("#navToggle")
        await pg.wait_for_timeout(500)
        await pg.click('#sideNav .nav-btn[data-view="mining"]')
        await pg.wait_for_timeout(1200)
        await pg.wait_for_selector("#mdTable table", timeout=45000)
        await pg.wait_for_timeout(700)

        res = {"tag": tag, "w": width}
        res["probe"] = await pg.evaluate(PROBE)

        await pg.evaluate("(() => { const el = document.getElementById('mdPanel'); const hd = document.querySelector('header.top'); const hb = hd ? hd.getBoundingClientRect().bottom : 72; window.scrollTo(0, Math.max(0, window.scrollY + el.getBoundingClientRect().top - hb - 10)); })()")
        await pg.wait_for_timeout(350)
        await pg.screenshot(path=os.path.join(OUT, "admin-daily-mining-%s.png" % tag))
        el = await pg.query_selector("#mdPanel")
        if el:
            await el.screenshot(path=os.path.join(OUT, "admin-daily-mining-%s-panel.png" % tag))

        # 새로고침 → ?refresh=1 요청 + 잠시 뒤 재조회(3.5초) 확인
        before = len(dailies)
        await pg.click("#mdRefresh")
        await pg.wait_for_timeout(1200)
        res["refreshRequest"] = [d["url"] for d in dailies[before:]]
        res["toast"] = await pg.evaluate("() => (document.getElementById('toast')||{}).textContent || ''")
        await pg.wait_for_timeout(4200)
        res["dailiesAfter"] = [d["url"] for d in dailies[before:]]
        res["probeAfter"] = await pg.evaluate(PROBE)
        res["overflowAfter"] = await pg.evaluate("() => document.documentElement.scrollWidth - innerWidth")

        res["dailies"] = dailies
        res["bad"] = bad[:10]
        res["errors"] = errors[:10]
        await b.close()
        return res


async def main():
    out = [await run(1440, 900, "1440"), await run(390, 844, "390")]
    print(json.dumps(out, ensure_ascii=False, indent=1))


if __name__ == "__main__":
    asyncio.run(main())
