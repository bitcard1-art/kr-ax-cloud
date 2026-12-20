"""🏛️ cloud.aidodo.kr/admin/ 조달청(G2B)·통합 DB 최신 수치 — 라이브 검증 (1440×900 · 390×844).

관리자 키(PLATFORM_ADMIN_KEY)로 실제 로그인해 라이브 화면에서 확인한다.
  · 통합 대시보드 ① 통합 DB 자산 > '조달 낙찰 (G2B)' = 304,456건 · 낙찰업체 105,269 · 수요기관 24,226
  · 통합 DB 활용 > 🏛️ 조달청 나라장터 (G2B) 패널: 낙찰 304,456건(물품 80,158·공사 114,118·용역 109,718·외자 462)
    · 낙찰금액 98.17조 원 · 낙찰업체 105,269곳 · 수요기관 24,226곳 · 조달업체 103,553곳 · 아카이브 포함 전체 896,657곳
  · 국내 기업 카드 기존 DB(kr_companies) 3,822,435 · /v1/public/stats.g2b·/v1/g2b/status 응답 대조
  · 가로 넘침 0px · 콘솔/페이지 에러 0
스크린샷: downloads/admin-g2b-*.png
"""
import asyncio, json, os

os.environ.setdefault("LD_LIBRARY_PATH", "/workspace/.libs/ext/usr/lib/x86_64-linux-gnu")
from playwright.async_api import async_playwright  # noqa: E402

URL = "https://cloud.aidodo.kr/admin/"
KEY = os.environ.get("PLATFORM_ADMIN_KEY", "")
OUT = "/workspace/downloads"
os.makedirs(OUT, exist_ok=True)

PROBE_OV = """() => {
  const t = (id) => { const el = document.getElementById(id); return el ? el.textContent.trim() : null; };
  return {
    ovbG2b: t('ovbG2b'), ovbG2bSub: t('ovbG2bSub'),
    ovbDbStores: t('ovbDbStores'), ovbDbLeads: t('ovbDbLeads'),
    a1G2bLabel: (document.querySelector('#ovBoard [data-ov="a1G2b"]') || {}).textContent || null,
    overflow: document.documentElement.scrollWidth - innerWidth,
  };
}"""

PROBE_G2B = """() => {
  const t = (id) => { const el = document.getElementById(id); return el ? el.textContent.trim() : null; };
  const panel = document.getElementById('g2bPanel');
  return {
    hasPanel: Boolean(panel), visible: Boolean(panel && panel.offsetParent !== null),
    badge: t('g2bBadge'), meta: t('g2bMeta'), note: t('g2bArchiveNote'),
    awards: t('g2bAwards'), awardsSub: t('g2bAwardsSub'),
    amount: t('g2bAmount'), amountSub: t('g2bAmountSub'),
    winners: t('g2bWinners'), orgs: t('g2bOrgs'), orgsSub: t('g2bOrgsSub'),
    suppliers: t('g2bSuppliers'), allSuppliers: t('g2bAllSuppliers'), allSub: t('g2bAllSub'),
    dbKrTotal: t('dbKrTotal'), dbKrSub: t('dbKrSub'),
    dbGlobalTotal: t('dbGlobalTotal'), dbBuyerTotal: t('dbBuyerTotal'),
    dbStatsMeta: t('dbStatsMeta'),
    docW: document.documentElement.scrollWidth, innerW: innerWidth,
    overflow: document.documentElement.scrollWidth - innerWidth,
  };
}"""


async def run(width, height, tag):
    async with async_playwright() as p:
        b = await p.chromium.launch()
        ctx = await b.new_context(viewport={"width": width, "height": height}, device_scale_factor=1)
        pg = await ctx.new_page()
        errors, bad, stats_seen, g2b_seen = [], [], [], []
        pg.on("console", lambda m: errors.append(("console: " + m.text)[:200]) if m.type == "error" else None)
        pg.on("pageerror", lambda e: errors.append(("pageerror: " + str(e))[:200]))
        pg.on("response", lambda r: bad.append([r.status, r.url[:140]]) if r.status >= 400 else None)

        async def on_resp(r):
            u = r.url
            if "/v1/public/stats" in u and "api.aidodo.kr" in u:
                try:
                    d = await r.json()
                    stats_seen.append({"status": r.status, "api": d.get("api"), "g2b": d.get("g2b"),
                                       "databases": d.get("databases")})
                except Exception:
                    pass
            if "/v1/g2b/status" in u:
                try:
                    d = await r.json()
                    g2b_seen.append({"status": r.status, "version": d.get("version"),
                                     "stats": {k: (d.get("stats") or {}).get(k) for k in
                                               ("awards", "award_winners", "demand_orgs", "suppliers", "archive")}})
                except Exception:
                    pass
        pg.on("response", lambda r: asyncio.ensure_future(on_resp(r)))

        await pg.goto(URL, wait_until="domcontentloaded", timeout=90000)
        await pg.fill("#keyInput", KEY)
        await pg.click("#loginBtn")
        await pg.wait_for_selector("#app:not(.hidden)", timeout=90000)
        # 통합 대시보드 — G2B 지표가 라이브 값으로 채워질 때까지
        await pg.wait_for_function("() => { const e = document.getElementById('ovbG2b'); return e && e.textContent.trim() !== '—' && e.textContent.trim() !== ''; }", timeout=45000)
        await pg.wait_for_timeout(800)
        ov = await pg.evaluate(PROBE_OV)
        # 통합 DB 자산(①) 보드가 보이도록 스크롤 후 화면 캡처
        await pg.evaluate("(() => { const el = document.getElementById('ovBoard'); const hd = document.querySelector('header.top'); const hb = hd ? hd.getBoundingClientRect().bottom : 72; window.scrollTo(0, Math.max(0, window.scrollY + el.getBoundingClientRect().top - hb - 10)); })()")
        await pg.wait_for_timeout(400)
        await pg.screenshot(path=os.path.join(OUT, "admin-g2b-overview-%s.png" % tag))
        el = await pg.query_selector("#ovBoard")
        if el and width >= 1200:
            await el.screenshot(path=os.path.join(OUT, "admin-g2b-overview-board-%s.png" % tag))

        # 좌측 서랍 → 통합 DB 활용
        await pg.click("#navToggle")
        await pg.wait_for_timeout(500)
        await pg.click('#sideNav .nav-btn[data-view="db"]')
        await pg.wait_for_function("() => { const e = document.getElementById('g2bAwards'); return e && e.textContent.trim() !== '—' && e.textContent.trim() !== ''; }", timeout=45000)
        await pg.wait_for_function("() => { const e = document.getElementById('dbKrTotal'); return e && e.textContent.trim() !== '—' && e.textContent.trim() !== ''; }", timeout=45000)
        await pg.wait_for_timeout(900)
        g = await pg.evaluate(PROBE_G2B)

        # G2B 패널로 스크롤 후 화면 · 패널 크롭
        await pg.evaluate("(() => { const el = document.getElementById('g2bPanel'); const hd = document.querySelector('header.top'); const hb = hd ? hd.getBoundingClientRect().bottom : 72; window.scrollTo(0, Math.max(0, window.scrollY + el.getBoundingClientRect().top - hb - 10)); })()")
        await pg.wait_for_timeout(400)
        await pg.screenshot(path=os.path.join(OUT, "admin-g2b-db-%s.png" % tag))
        el = await pg.query_selector("#g2bPanel")
        if el:
            await el.screenshot(path=os.path.join(OUT, "admin-g2b-panel-%s.png" % tag))

        res = {
            "tag": tag, "w": width, "h": height,
            "overview": ov, "g2b": g,
            "stats_seen": stats_seen[:3], "g2b_seen": g2b_seen[:3],
            "bad": bad[:10], "errors": errors[:10],
        }
        await b.close()
        return res


def checks(r):
    g, ov = r["g2b"], r["overview"]
    c = []
    def add(name, ok, detail=""):
        c.append({"name": name, "ok": bool(ok), "detail": str(detail)[:220]})
    add("overview ovbG2b = 304,456건", ov.get("ovbG2b") == "304,456건", ov.get("ovbG2b"))
    add("overview ovbG2bSub = 낙찰업체 105,269 · 수요기관 24,226", ov.get("ovbG2bSub") == "낙찰업체 105,269 · 수요기관 24,226", ov.get("ovbG2bSub"))
    add("overview label '조달 낙찰 (G2B)'", ov.get("a1G2bLabel") == "조달 낙찰 (G2B)", ov.get("a1G2bLabel"))
    add("G2B panel visible", g.get("hasPanel") and g.get("visible"), g.get("hasPanel"))
    add("낙찰 내역 304,456건", g.get("awards") == "304,456건", g.get("awards"))
    add("낙찰 업무구분 4종", g.get("awardsSub") == "물품 80,158 · 공사 114,118 · 용역 109,718 · 외자 462", g.get("awardsSub"))
    add("낙찰금액 98.17조 원", g.get("amount") == "98.17조 원", g.get("amount"))
    add("수집기간 2026-01-01 ~ 2026-12-20", g.get("amountSub") == "수집 기간 2026-01-01 ~ 2026-12-20", g.get("amountSub"))
    add("낙찰업체 105,269곳", g.get("winners") == "105,269곳", g.get("winners"))
    add("수요기관 24,226곳", g.get("orgs") == "24,226곳", g.get("orgs"))
    add("낙찰 실적 보유 18,210곳", g.get("orgsSub") == "낙찰 실적 보유 18,210곳", g.get("orgsSub"))
    add("조달업체 103,553곳", g.get("suppliers") == "103,553곳", g.get("suppliers"))
    add("아카이브 포함 전체 896,657곳", g.get("allSuppliers") == "896,657곳", g.get("allSuppliers"))
    add("아카이브 포함 전체 sub(수요기관 92,598)", g.get("allSub") == "조달업체 896,657 · 수요기관 92,598", g.get("allSub"))
    note = g.get("note") or ""
    add("아카이브 121샤드 표기", "아카이브 121샤드" in note, note[:120])
    add("아카이브 조달업체 793,136곳(35샤드)", "793,136곳(35샤드)" in note, note[:120])
    add("아카이브 수요기관 80,481곳(35샤드)", "80,481곳(35샤드)" in note, note[:120])
    add("아카이브 낙찰 304,456건(51샤드)", "304,456건(51샤드)" in note, note[:120])
    add("최근 낙찰 스냅샷 13,692건", "13,692건" in note, note[:120])
    add("국내 기업 기존 DB 3,822,435 (kr_companies)", "3,822,435" in (g.get("dbKrSub") or ""), g.get("dbKrSub"))
    add("G2B badge v1.2.0", "v1.2.0" in (g.get("badge") or ""), g.get("badge"))
    add("overflow 0 (DB view)", g.get("overflow", 99) <= 1, g.get("overflow"))
    add("overflow 0 (overview)", ov.get("overflow", 99) <= 1, ov.get("overflow"))
    add("no console/page errors", not r["errors"], r["errors"])
    add("no HTTP >= 400", not r["bad"], r["bad"])
    ss = (r.get("stats_seen") or [{}])[0]
    gg = ss.get("g2b") or {}
    add("/v1/public/stats api 1.1.0 · g2b 4종 일치(304456·105269·24226·103553)",
        ss.get("api") == "1.1.0" and gg.get("awards") == 304456 and gg.get("award_winners") == 105269 and gg.get("demand_orgs") == 24226 and gg.get("suppliers") == 103553,
        {"api": ss.get("api"), "g2b": {k: gg.get(k) for k in ("awards", "award_winners", "demand_orgs", "suppliers")}})
    add("/v1/public/stats databases.kr_companies 3822435", (ss.get("databases") or {}).get("kr_companies") == 3822435, ss.get("databases"))
    gs_list = r.get("g2b_seen") or []
    if gs_list:
        gs = gs_list[0].get("stats") or {}
        add("/v1/g2b/status 직접 호출 일치",
            gs.get("awards") == 304456 and gs.get("award_winners") == 105269 and gs.get("demand_orgs") == 24226 and gs.get("suppliers") == 103553,
            gs)
    return c


async def main():
    out = []
    for width, height, tag in [(1440, 900, "1440"), (390, 844, "390")]:
        r = await run(width, height, tag)
        r["checks"] = checks(r)
        r["fail"] = [c["name"] for c in r["checks"] if not c["ok"]]
        out.append(r)
        print("[%s] %d checks, %d fail %s" % (tag, len(r["checks"]), len(r["fail"]), r["fail"]))
    json.dump(out, open(os.path.join(OUT, "admin-g2b-verify.json"), "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    print(json.dumps(out, ensure_ascii=False)[:400])
    fails = sum(len(r["fail"]) for r in out)
    raise SystemExit(1 if fails else 0)


if __name__ == "__main__":
    asyncio.run(main())
