"""📊 어드민 12-20 전수 점검 라이브 검증 (1440×900 · 390×844)
- 13개 도메인 푸터( aidodo·axc·b2b·trade·cloud·bpo·pay·kamf·pro·showcase·geo·job·cs ) · 13개 본부 + 2 전문 데스크 · 65석 · 판크 61명
- 검수미(GEOMSUMI · 상시 QA) + 6대 워커(캐미·캐리·영실이·보내미·가르미·검수미) + 비추미·이어미·셈이 지표 (상황판 · 라이브 바 · 워커 보드 9종)
- 통합 DB 단일 정본(/v1/public/stats unified_total) · G2B 304,456 / 105,269 / 24,226
- 생태계 13개 도메인 + 도도 광장(/office/) · AI 자아 교육(/edu/) · api.aidodo.kr(서울 Lightsail) · onrender 0
- 본부장 회의 단톡방 13개 본부 · EN 모드 한글 잔존 0
스크린샷: downloads/admin-audit-{1440,390}-{overview,workers,rsi,db,eco,boardroom}.png
"""
import asyncio, json, os, sys

os.environ.setdefault("LD_LIBRARY_PATH", "/workspace/.libs/ext/usr/lib/x86_64-linux-gnu")
from playwright.async_api import async_playwright  # noqa: E402

URL = "https://cloud.aidodo.kr/admin/"
KEY = os.environ.get("PLATFORM_ADMIN_KEY", "")
OUT = "/workspace/downloads"
os.makedirs(OUT, exist_ok=True)

DOMAINS = ["aidodo.kr", "axc.aidodo.kr", "b2b.aidodo.kr", "trade.aidodo.kr", "cloud.aidodo.kr", "bpo.aidodo.kr",
           "pay.aidodo.kr", "kamf.aidodo.kr", "pro.aidodo.kr", "showcase.aidodo.kr", "geo.aidodo.kr", "job.aidodo.kr", "cs.aidodo.kr"]


async def open_view(pg, view):
    await pg.click("#navToggle")
    await pg.wait_for_timeout(400)
    await pg.click(f'#sideNav .nav-btn[data-view="{view}"]')
    await pg.wait_for_timeout(1200)


async def run(width, height, tag):
    async with async_playwright() as p:
        b = await p.chromium.launch()
        ctx = await b.new_context(viewport={"width": width, "height": height}, device_scale_factor=1)
        pg = await ctx.new_page()
        errors = []
        pg.on("console", lambda m: errors.append(("console: " + m.text)[:200]) if m.type == "error" else None)
        pg.on("pageerror", lambda e: errors.append(("pageerror: " + str(e))[:200]))

        await pg.goto(URL, wait_until="domcontentloaded", timeout=90000)
        await pg.fill("#keyInput", KEY)
        await pg.click("#loginBtn")
        await pg.wait_for_selector("#app:not(.hidden)", timeout=90000)
        await pg.wait_for_function("() => { const e = document.getElementById('ovbQa'); return e && e.textContent.trim() !== '—'; }", timeout=60000)
        await pg.wait_for_timeout(1200)

        res = {"tag": tag, "w": width, "h": height, "views": {}}

        # ① overview
        await pg.evaluate("window.scrollTo(0,0)")
        await pg.wait_for_timeout(200)
        await pg.screenshot(path=os.path.join(OUT, f"admin-audit-{tag}-overview.png"))
        res["views"]["overview"] = await pg.evaluate("""() => {
          const t = (sel) => { const e = document.querySelector(sel); return e ? e.innerText.replace(/\\s+/g,' ').trim() : null; };
          return {
            head: t('#view-overview .page-head'),
            board: t('#ovBoard'),
            metrics: [...document.querySelectorAll('#ovBoard .ovb-m')].map(e => e.innerText.replace(/\\s+/g,' ').trim()),
            livebar: t('#liveBar'),
            footer: t('footer.footer'),
            footer_links: [...document.querySelectorAll('footer.footer a')].map(a => a.getAttribute('href')),
            ov_text: document.querySelector('#view-overview').innerText,
            overflow: document.documentElement.scrollWidth - innerWidth,
          };
        }""")

        # ② workers (agentmap · #amWorkers)
        await open_view(pg, "agentmap")
        await pg.wait_for_function("() => document.querySelectorAll('#amWkCards .wk-card').length >= 9", timeout=60000)
        await pg.wait_for_timeout(800)
        await pg.evaluate("() => { const e = document.getElementById('amWorkers'); if (e) e.scrollIntoView({block:'start'}); }")
        await pg.wait_for_timeout(500)
        await pg.screenshot(path=os.path.join(OUT, f"admin-audit-{tag}-workers.png"))
        res["views"]["workers"] = await pg.evaluate("""() => {
          const t = (sel) => { const e = document.querySelector(sel); return e ? e.innerText.replace(/\\s+/g,' ').trim() : null; };
          return {
            head: t('#view-agentmap .page-head'),
            layers: [...document.querySelectorAll('#amMap .am-layer-head')].map(e => e.innerText.replace(/\\s+/g,' ').trim()),
            wk_head: t('#amWorkers .wk-head'),
            wk_cards: [...document.querySelectorAll('#amWkCards .wk-card')].map(e => e.innerText.replace(/\\s+/g,' ').trim()),
            am_text: document.querySelector('#view-agentmap').innerText,
            overflow: document.documentElement.scrollWidth - innerWidth,
          };
        }""")

        # ③ rsi
        await open_view(pg, "rsi")
        await pg.wait_for_function("() => { const e = document.getElementById('rsiStatTotal'); return e && e.textContent.trim() !== '—'; }", timeout=60000)
        await pg.wait_for_timeout(900)
        await pg.evaluate("window.scrollTo(0,0)")
        await pg.wait_for_timeout(300)
        await pg.screenshot(path=os.path.join(OUT, f"admin-audit-{tag}-rsi.png"))
        res["views"]["rsi"] = await pg.evaluate("""() => {
          const t = (sel) => { const e = document.querySelector(sel); return e ? e.innerText.replace(/\\s+/g,' ').trim() : null; };
          return { head: t('#view-rsi .page-head'), total: t('#rsiStatTotal'), domains: document.querySelectorAll('#rsiDomains .rsi-dom').length,
                   overflow: document.documentElement.scrollWidth - innerWidth };
        }""")

        # ④ db
        await open_view(pg, "db")
        await pg.wait_for_function("() => { const e = document.getElementById('dbGrandTotal'); return e && e.textContent.trim() !== '—'; }", timeout=60000)
        try:
            await pg.wait_for_function("() => { const e = document.getElementById('g2bAwards'); return e && e.textContent.trim() !== '—'; }", timeout=45000)
        except Exception:
            pass
        await pg.wait_for_timeout(1200)
        await pg.evaluate("window.scrollTo(0,0)")
        await pg.wait_for_timeout(300)
        await pg.screenshot(path=os.path.join(OUT, f"admin-audit-{tag}-db.png"))
        res["views"]["db"] = await pg.evaluate("""() => {
          const t = (sel) => { const e = document.querySelector(sel); return e ? e.innerText.replace(/\\s+/g,' ').trim() : null; };
          return { head: t('#view-db .page-head'), grand: t('#dbGrandTotal'), grand_sub: t('#dbGrandSub'),
                   g2b_awards: t('#g2bAwards'), g2b_winners: t('#g2bWinners'), g2b_orgs: t('#g2bOrgs'),
                   kr: t('#dbKrTotal'), kr_sub: t('#dbKrSub'), nav_db: t('#navDb'),
                   overflow: document.documentElement.scrollWidth - innerWidth };
        }""")

        # ⑤ eco
        await open_view(pg, "eco")
        await pg.wait_for_timeout(600)
        await pg.evaluate("window.scrollTo(0,0)")
        await pg.screenshot(path=os.path.join(OUT, f"admin-audit-{tag}-eco.png"))
        res["views"]["eco"] = await pg.evaluate("""() => {
          const t = (sel) => { const e = document.querySelector(sel); return e ? e.innerText.replace(/\\s+/g,' ').trim() : null; };
          return { head: t('#view-eco .page-head'), text: document.querySelector('#view-eco').innerText,
                   links: [...document.querySelectorAll('#view-eco a.eco-card')].map(a => a.getAttribute('href')),
                   overflow: document.documentElement.scrollWidth - innerWidth };
        }""")

        # ⑥ boardroom
        await open_view(pg, "boardroom")
        await pg.wait_for_timeout(2500)
        await pg.evaluate("window.scrollTo(0,0)")
        await pg.screenshot(path=os.path.join(OUT, f"admin-audit-{tag}-boardroom.png"))
        res["views"]["boardroom"] = await pg.evaluate("""() => {
          const t = (sel) => { const e = document.querySelector(sel); return e ? e.innerText.replace(/\\s+/g,' ').trim() : null; };
          return { head: t('#view-boardroom .page-head'), badges: t('#brBadges'),
                   overflow: document.documentElement.scrollWidth - innerWidth };
        }""")

        # ⑦ EN mode check (overview board)
        if tag == "1440":
            await open_view(pg, "overview")
            await pg.wait_for_timeout(1800)
            await pg.select_option("#adminLang", "en")
            await pg.wait_for_timeout(1800)
            res["en"] = await pg.evaluate("""() => {
              const b = document.querySelector('#ovBoard');
              const txt = b ? b.innerText.replace(/\\s+/g,' ').trim() : '';
              const hangul = (txt.match(/[가-힣]+/g) || []);
              const dashMetrics = [...document.querySelectorAll('#ovBoard .ovb-m')].filter(e => e.innerText.includes('—')).length;
              return { board: txt.slice(0, 1800), hangul, dashMetrics,
                       overflow: document.documentElement.scrollWidth - innerWidth };
            }""")
            await pg.screenshot(path=os.path.join(OUT, "admin-audit-1440-overview-en.png"))
            await pg.select_option("#adminLang", "ko")
            await pg.wait_for_timeout(600)

        res["errors"] = errors[:20]
        await b.close()
        return res


def checks(r):
    out = []

    def add(name, ok, detail=""):
        out.append({"name": name, "ok": bool(ok), "detail": str(detail)[:260]})

    ov = r["views"]["overview"]
    add("① overview 헤더에 13개 도메인·11대 핵심 플랫폼", "13개 도메인" in (ov["head"] or "") and "11대 핵심 플랫폼" in (ov["head"] or ""))
    add("① overview 10대·63명 잔존 0", ("10대" not in (ov["ov_text"] or "")) and ("63명" not in (ov["ov_text"] or "")))
    add("① 상황판 검수미 QA 지표", any("검수미" in m and "%" in m and "검사" in m for m in ov["metrics"]), ov["metrics"][4:6])
    add("① 상황판 가르미×에듀 지표", any("가르미" in m and "61/61" in m for m in ov["metrics"]), [m for m in ov["metrics"] if "가르미" in m])
    add("① 상황판 비추미·이어미·셈이 지표", any("비추미" in m and "실측" in m for m in ov["metrics"]) and any("이어미" in m and "셈이" in m for m in ov["metrics"]))
    add("① 라이브 바 검수미·가르미", "검수미 QA" in (ov["livebar"] or "") and "가르미 교육" in (ov["livebar"] or "") and "%" in (ov["livebar"] or ""), ov["livebar"][:160])
    fl = ov["footer_links"] or []
    miss = [d for d in DOMAINS if not any(d == (h or "").split("/")[2] if "://" in (h or "") else False for h in fl)]
    add("① 푸터 13개 도메인 링크", len(miss) == 0, miss)
    add("① 푸터 trade·job·cs 링크 포함", all(any(d in (h or "") for h in fl) for d in ("trade.aidodo.kr", "job.aidodo.kr", "cs.aidodo.kr")))
    add("① overview 가로 넘침 0", ov["overflow"] <= 1, ov["overflow"])

    wk = r["views"]["workers"]
    cards = wk["wk_cards"] or []
    add("② 워커 보드 9종 카드(6대 워커 + 비추미·이어미·셈이)", len(cards) == 9 and all(any(n in c for c in cards) for n in ("캐미", "캐리", "영실이", "보내미", "가르미", "검수미", "비추미", "이어미", "셈이")), cards)
    add("② 워커 밴드 13개 본부+2데스크·65석·판크 61명", all(s in (wk["wk_head"] or "") for s in ("13개 본부", "2 전문 데스크", "65석", "판크 61명")) and "63명" not in (wk["wk_head"] or ""), wk["wk_head"][:180])
    add("② 전담 에이전트 레이어 11대 핵심 플랫폼", any("11대 핵심 플랫폼" in x for x in (wk["layers"] or [])), wk["layers"][1:2])
    add("② 에이전트 지도 10대 잔존 0 / 13개 도메인", "10대" not in (wk["am_text"] or "") and "13개 도메인" in (wk["am_text"] or ""))
    add("② workers 가로 넘침 0", wk["overflow"] <= 1, wk["overflow"])

    rs = r["views"]["rsi"]
    add("③ RSI 화면 로드 · 5대 영역 보드", rs["total"] not in (None, "", "—") and rs["domains"] >= 6, f"total={rs['total']} domains={rs['domains']}")
    add("③ rsi 가로 넘침 0", rs["overflow"] <= 1, rs["overflow"])

    db = r["views"]["db"]
    add("④ 통합 DB 총합 표시(116,347,270 정본)", (db["grand"] or "").replace(",", "") == "116347270", db["grand"])
    add("④ G2B 낙찰 304,456건 · 낙찰업체 105,269 · 수요기관 24,226", "304,456" in (db["g2b_awards"] or "") and "105,269" in (db["g2b_winners"] or "") and "24,226" in (db["g2b_orgs"] or ""), f"{db['g2b_awards']} / {db['g2b_winners']} / {db['g2b_orgs']}")
    add("④ 국내 중소기업 382만+ (기존) + 발굴 합산 카드", "3,822,435" in (db["kr_sub"] or "") and (db["kr"] or "").replace(",", "").isdigit(), f"{db['kr']} · {db['kr_sub'][:80]}")
    add("④ db 가로 넘침 0", db["overflow"] <= 1, db["overflow"])

    ec = r["views"]["eco"]
    links = ec["links"] or []
    add("⑤ 생태계 13개 도메인 + office/edu + 고객 포털 + api", all(any(d in (h or "") for h in links) for d in DOMAINS) and any("/office/" in (h or "") for h in links) and any("/edu/" in (h or "") for h in links) and any("api.aidodo.kr/health" in (h or "") for h in links), len(links))
    add("⑤ 생태계에 onrender 잔존 0 · 서울 Lightsail 명시", "onrender" not in (ec["text"] or "") and "Lightsail" in (ec["text"] or ""))
    add("⑤ 생태계 #payhub·#amMeter·/my/·job 1단계 오픈/2단계 잠금 문구", all(s in (ec["text"] or "") for s in ("#payhub", "#amMeter", "/my/", "1단계 오픈", "잠금", "센트비")))
    add("⑤ eco 가로 넘침 0", ec["overflow"] <= 1, ec["overflow"])

    br = r["views"]["boardroom"]
    add("⑥ 본부장 회의 단톡방 13개 본부·13인", "13개 본부" in (br["head"] or "") and "13인" in (br["badges"] or "") and "12대" not in (br["head"] or ""), br["badges"][:120])
    add("⑥ boardroom 가로 넘침 0", br["overflow"] <= 1, br["overflow"])

    if "en" in r:
        en = r["en"]
        add("⑦ EN 모드 전체 상황판 한글 잔존 0", len(en["hangul"]) == 0, en["hangul"][:10])
        add("⑦ EN 모드 새 지표(Geomsumi·Gareumi·Bichumi·Ieomi) 표시", all(s in (en["board"] or "") for s in ("Geomsumi", "Gareumi", "Bichumi", "Ieomi")) and en["dashMetrics"] == 0, en["dashMetrics"])
        add("⑦ EN 모드 가로 넘침 0", en["overflow"] <= 1, en["overflow"])

    add("⑧ 콘솔·페이지 에러 0", len(r["errors"] or []) == 0, r["errors"])
    return out


async def main():
    res = []
    for (w, h, tag) in [(1440, 900, "1440"), (390, 844, "390")]:
        r = await run(w, h, tag)
        r["checks"] = checks(r)
        res.append(r)
    json.dump(res, open("/workspace/work/tmp_admin_audit/admin_today_audit_result.json", "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    allok = True
    for r in res:
        print(f"== {r['tag']} {r['w']}x{r['h']} ==")
        for c in r["checks"]:
            print(("PASS" if c["ok"] else "FAIL"), c["name"], "—", c["detail"])
            if not c["ok"]:
                allok = False
    print("ALL PASS" if allok else "SOME FAILED")
    sys.exit(0 if allok else 1)


if __name__ == "__main__":
    asyncio.run(main())
