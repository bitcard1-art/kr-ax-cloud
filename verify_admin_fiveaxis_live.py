#!/usr/bin/env python3
"""cloud.aidodo.kr/admin/ — AIDODO 영업 5축 개편 · Pay/Job 관제 · CS 12본부장 라이브 검증 (1440·390).
관리자 키(PLATFORM_ADMIN_KEY)로 실제 로그인해 실제 API 응답으로 확인한다.
"""
import asyncio, json, os, sys

os.environ.setdefault("LD_LIBRARY_PATH", "/workspace/.libs/ext/usr/lib/x86_64-linux-gnu")
from playwright.async_api import async_playwright

URL = "https://cloud.aidodo.kr/admin/"
KEY = os.environ.get("PLATFORM_ADMIN_KEY", "")
OUT = "/workspace/downloads"
RESULT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "verify_admin_fiveaxis_live_result.json")
os.makedirs(OUT, exist_ok=True)


async def main():
    res = {"checks": [], "errors": []}
    def check(name, ok, detail=""):
        res["checks"].append({"name": name, "ok": bool(ok), "detail": str(detail)[:300]})
        print(("PASS " if ok else "FAIL ") + name + ((" :: " + str(detail)[:200]) if detail and not ok else ""))

    async with async_playwright() as p:
        b = await p.chromium.launch()
        for w, h, tag in [(1440, 900, "1440"), (390, 844, "390")]:
            ctx = await b.new_context(viewport={"width": w, "height": h}, device_scale_factor=1)
            pg = await ctx.new_page()
            errs = []
            pg.on("console", lambda m: errs.append("console: " + m.text[:200]) if m.type == "error" else None)
            pg.on("pageerror", lambda e: errs.append("pageerror: " + str(e)[:200]))
            await pg.goto(URL, wait_until="domcontentloaded", timeout=90000)
            await pg.fill("#keyInput", KEY)
            await pg.click("#loginBtn")
            await pg.wait_for_selector("#app:not(.hidden)", timeout=90000)
            await pg.wait_for_timeout(9000)

            # 0) 서랍 메뉴
            nav = await pg.evaluate("""() => ({
              items: [...document.querySelectorAll('#sideNav .nav-btn')].map(b => (b.textContent || '').replace(/\\s+/g, ' ').trim()),
              views: [...document.querySelectorAll('#sideNav .nav-btn[data-view]')].map(b => b.dataset.view),
              html: document.body.innerText.includes('케이알시스 5축'),
            })""")
            check(f"[{tag}] 서랍 메뉴 — AIDODO 영업 5축 · 실행", any("AIDODO 영업 5축 · 실행" in x for x in nav["items"]), nav["items"])
            check(f"[{tag}] 서랍 메뉴 — Pay 결제·송금 관제", any("Pay 결제·송금 관제" in x for x in nav["items"]), nav["items"])
            check(f"[{tag}] 서랍 메뉴 — Job 고용·리뷰 관제", any("Job 고용·리뷰 관제" in x for x in nav["items"]), nav["items"])
            check(f"[{tag}] 서랍 메뉴 — 24시 데이터 발굴 중복 메뉴 제거", not any("24시 데이터 발굴" in x for x in nav["items"]), nav["items"])
            check(f"[{tag}] 케이알시스 5축 문구 0", nav["html"] is False)

            # 1) overview
            ov = await pg.evaluate("""() => {
              const g = id => (document.getElementById(id) || {}).textContent || '';
              return {
                five: !!document.getElementById('ovFive'),
                in5: g('ov5In'), model: g('ov5Model'), ppr: g('ov5Ppr'), pay: g('ov5Pay'), rsi: g('ov5Rsi'),
                subIn: g('ov5InSub'), live: g('liveBar'), db: g('ovbDbStores'), carries: g('ovbCarry'),
                overflow: document.documentElement.scrollWidth - innerWidth,
              };
            }""")
            res["overview_" + tag] = ov
            check(f"[{tag}] overview — AIDODO 영업 5축 요약 카드", ov["five"] and all(v not in ("", "—") for v in (ov["in5"], ov["model"], ov["ppr"], ov["pay"], ov["rsi"])), json.dumps(ov, ensure_ascii=False))
            check(f"[{tag}] overview — 라이브 바 발굴 5,275,245", "5,275,245" in ov["live"], ov["live"][:120])
            check(f"[{tag}] overview — ovBoard 캐리 실수치(이메일 8,9xx / SNS 7,5xx)", "/" in ov["carries"] and "8,9" in ov["carries"], ov["carries"])
            check(f"[{tag}] overview 가로 넘침 0", ov["overflow"] <= 0, ov["overflow"])
            await pg.screenshot(path=f"{OUT}/admin-fiveaxis-overview-{tag}.png")

            # 2) outreach (AIDODO 영업 5축 · 실행)
            await pg.evaluate("() => { location.hash = '#outreach'; }")
            try:
                await pg.wait_for_function("() => { const e = document.getElementById('otPipeCami'); return e && e.textContent && e.textContent !== '—'; }", timeout=60000)
            except Exception:
                pass
            await pg.wait_for_timeout(1500)
            ou = await pg.evaluate("""() => {
              const g = id => (document.getElementById(id) || {}).textContent || '';
              return {
                h2: (document.querySelector('#view-outreach h2') || {}).textContent || '',
                cami: g('otPipeCami'), carry: g('otPipeCarry'), carrySub: g('otPipeCarrySub'),
                young: g('otPipeYoungsil'), queued: g('otQueued'),
                ax5In: g('ax5In'), ax5Model: g('ax5Model'), ax5Ppr: g('ax5Ppr'), ax5Pay: g('ax5Pay'), ax5Rsi: g('ax5Rsi'),
                inq: g('ax5Inq'), cs: g('ax5Cs'), sales: g('ax5Sales'), pay: g('ax5PayIn'),
                overflow: document.documentElement.scrollWidth - innerWidth,
                hasMiningLink: !!document.querySelector('#view-outreach [data-view="mining"]'),
              };
            }""")
            res["outreach_" + tag] = ou
            check(f"[{tag}] outreach — 제목 AIDODO 영업 5축 · 실행", "AIDODO 영업 5축 · 실행" in ou["h2"], ou["h2"])
            check(f"[{tag}] outreach — 캐미 카드 정본 5,275,245", "5,275,245" in ou["cami"], ou["cami"])
            check(f"[{tag}] outreach — 캐리 실누적 확보 표시(0건 인계 아님)", "확보" in ou["carry"] and "8,9" in ou["carrySub"], ou["carry"] + " | " + ou["carrySub"])
            check(f"[{tag}] outreach — 대기 초안 39건", ou["queued"] == "39", ou["queued"])
            check(f"[{tag}] outreach — 5축 카드 실값", all(v not in ("", "—") for v in (ou["ax5In"], ou["ax5Model"], ou["ax5Ppr"], ou["ax5Pay"], ou["ax5Rsi"])), json.dumps(ou, ensure_ascii=False))
            check(f"[{tag}] outreach — 인바운드 상담·견적·Pay 실값", all(v not in ("", "—") for v in (ou["inq"], ou["cs"], ou["sales"], ou["pay"])), json.dumps(ou, ensure_ascii=False))
            check(f"[{tag}] outreach — 발굴 상세(캐미) 흡수 링크", ou["hasMiningLink"])
            check(f"[{tag}] outreach 가로 넘침 0", ou["overflow"] <= 0, ou["overflow"])
            await pg.screenshot(path=f"{OUT}/admin-fiveaxis-outreach-{tag}.png")

            # 3) CS
            await pg.evaluate("() => { location.hash = '#cs'; }")
            try:
                await pg.wait_for_function("() => document.querySelectorAll('.cs-doc').length >= 12", timeout=45000)
            except Exception:
                pass
            await pg.wait_for_timeout(800)
            cs = await pg.evaluate("""() => {
              const steps = [...document.querySelectorAll('.cs-step')].map(x => (x.innerText || '').replace(/\\n/g, ' '));
              const docs = [...document.querySelectorAll('.cs-doc')].map(x => {
                const b = x.querySelector('.cs-doc-name b');
                const a = x.querySelector('.cs-doc-panc');
                return { name: b ? b.textContent : '', panc: a ? a.getAttribute('href') : '' };
              });
              return { steps, docs, more: document.querySelectorAll('.cs-docs-more').length,
                overflow: document.documentElement.scrollWidth - innerWidth };
            }""")
            res["cs_" + tag] = cs
            names = [d["name"] for d in cs["docs"]]
            check(f"[{tag}] CS — STEP 2 16개 상담 에이전트", any("16개 상담 에이전트" in s for s in cs["steps"]), cs["steps"])
            check(f"[{tag}] CS — STEP 4 판크 본부장 12명", any("판크 본부장 12명" in s for s in cs["steps"]), cs["steps"])
            check(f"[{tag}] CS — 담당 본부장 카드 12명", len(names) == 12 and all(names), names)
            check(f"[{tag}] CS — 신규 3인 포함(Marcus Vance·오태훈·윤지호)", all(n in names for n in ("Marcus Vance", "오태훈", "윤지호")), names)
            check(f"[{tag}] CS — 한지원(HR) 제외", "한지원" not in names, names)
            check(f"[{tag}] CS — 모든 카드 판크 명함 링크", all(d["panc"].startswith("https://panc.krsys.net/c/") for d in cs["docs"]), cs["docs"])
            check(f"[{tag}] CS — '그 외 플랫폼 본부' 각주 제거", cs["more"] == 0, cs["more"])
            check(f"[{tag}] CS 가로 넘침 0", cs["overflow"] <= 0, cs["overflow"])
            await pg.screenshot(path=f"{OUT}/admin-fiveaxis-cs-{tag}.png")

            # 4) Pay
            await pg.evaluate("() => { location.hash = '#pay'; }")
            try:
                await pg.wait_for_function("() => document.querySelectorAll('#payGuardTable tbody tr').length >= 13", timeout=45000)
            except Exception:
                pass
            await pg.wait_for_timeout(800)
            pay = await pg.evaluate("""() => {
              const g = id => (document.getElementById(id) || {}).textContent || '';
              return {
                platforms: g('payPlatforms'), psub: g('payPlatformsSub'), freeze: g('payFreeze'), welfare: g('payWelfareCount'),
                pro: g('payProRate'), ledger: g('payLedger'), ready: g('payReady'), readySub: g('payReadySub'),
                rows: document.querySelectorAll('#payGuardTable tbody tr').length,
                em: g('payEmergencyBody'), x: g('payX402Body'), proB: g('payProBody'), welfareB: g('payWelfareBody'),
                overflow: document.documentElement.scrollWidth - innerWidth,
              };
            }""")
            res["pay_" + tag] = pay
            check(f"[{tag}] Pay — 13개 도메인 지출 버킷·13행", pay["platforms"] == "13개" and pay["rows"] == 13, pay["platforms"] + " / " + str(pay["rows"]))
            check(f"[{tag}] Pay — 긴급정지 상태 표시", "OFF" in pay["freeze"] or "ON" in pay["freeze"], pay["freeze"])
            check(f"[{tag}] Pay — 캄프 송금복지 사전신청 표시", "건" in pay["welfare"], pay["welfare"])
            check(f"[{tag}] Pay — PRO 초당 0.1원", "0.1" in pay["pro"], pay["pro"])
            check(f"[{tag}] Pay — Emergency Freeze 문구", "Emergency Freeze" in pay["em"] and "Treasury" in pay["em"], pay["em"][:120])
            check(f"[{tag}] Pay — x402 실결제 전환 준비 상태", "x402" in pay["x"] and ("mock" in pay["x"] or "facilitator" in pay["x"]) and "법인 설립" in pay["x"] and "법인 설립 후" in (pay["ready"] + " " + pay["readySub"]), pay["x"][:160])
            check(f"[{tag}] Pay — 테스트 포인트 원장 문구", "x402_test_points" in pay["proB"] and "realMoney false" in pay["proB"], pay["proB"][:160])
            check(f"[{tag}] Pay 가로 넘침 0", pay["overflow"] <= 0, pay["overflow"])
            await pg.screenshot(path=f"{OUT}/admin-fiveaxis-pay-{tag}.png")

            # 5) Job
            await pg.evaluate("() => { location.hash = '#job'; }")
            try:
                await pg.wait_for_function("() => { const e = document.getElementById('jobCases'); return e && e.textContent && e.textContent !== '—'; }", timeout=45000)
            except Exception:
                pass
            await pg.wait_for_timeout(800)
            job = await pg.evaluate("""() => {
              const g = id => (document.getElementById(id) || {}).textContent || '';
              return {
                cases: g('jobCases'), interview: g('jobInterview'), s1: g('jobStage1'), s2: g('jobStage2'),
                reviews: g('jobReviews'), reports: g('jobReports'),
                stage: g('jobStageBody'), rev: g('jobReviewList'), meta: g('jobMetaBody'),
                overflow: document.documentElement.scrollWidth - innerWidth,
              };
            }""")
            res["job_" + tag] = job
            check(f"[{tag}] Job — 사례 DB 27건", job["cases"] == "27건", job["cases"])
            check(f"[{tag}] Job — 1단계 오픈 · 2단계 잠금", job["s1"] == "오픈" and "잠금" in job["s2"], job["s1"] + " / " + job["s2"])
            check(f"[{tag}] Job — JOB_STAGE2_ENABLED 잠금 문구", "JOB_STAGE2_ENABLED" in job["stage"] and "법률" in job["stage"], job["stage"][:150])
            check(f"[{tag}] Job — 모의 사전면접 트랙·사례 국가", "트랙" in job["meta"] and "한국" in job["meta"], job["meta"][:150])
            check(f"[{tag}] Job — 회원 리뷰 목록 영역", "리뷰" in job["rev"] or "jb-review" in job["rev"], job["rev"][:120])
            check(f"[{tag}] Job 가로 넘침 0", job["overflow"] <= 0, job["overflow"])
            await pg.screenshot(path=f"{OUT}/admin-fiveaxis-job-{tag}.png")

            res["errors_" + tag] = errs[:20]
            check(f"[{tag}] 콘솔·페이지 에러 0", len(errs) == 0, errs[:5])
            await ctx.close()
        await b.close()
    total = len(res["checks"]); passed = sum(1 for c in res["checks"] if c["ok"])
    res["summary"] = {"total": total, "passed": passed, "failed": total - passed}
    with open(RESULT, "w", encoding="utf-8") as f:
        json.dump(res, f, ensure_ascii=False, indent=1)
    print(f"\n== {passed}/{total} PASS ==")
    sys.exit(0 if passed == total else 1)

if __name__ == "__main__":
    asyncio.run(main())
