#!/usr/bin/env python3
"""cloud.aidodo.kr/admin/ — 🧭 TRACE 통합 상황판(#trace) · 🏛️ 도도 광장 · 5단계 전체 흐름 라이브 검증.

관리자 키(PLATFORM_ADMIN_KEY)로 실제 로그인해 실제 API 데이터로 확인한다.
- overview: #ovFlow 5단계 카드 값이 실제 API 응답으로 채워짐 · 가로 넘침 0
- #trace: 통합 TRACE 카드(6단계 진행바·게이트 배지) · 필터(상태/게이트/영역/키워드/테스트 숨김) · 상세 펼치기(6단계·게이트·연결)
- 🛡️ 의장 PPR 승인선 패널(대기·결과) · 도도 오피스 결재 큐
- 🏛️ 도도 광장: GET /v1/dodo/worklog 배포 시 협의·기록 카드, 미배포 시 폴백 안내
- 1440×900 · 390×844 가로 넘침 0 · 콘솔/페이지 에러 0(미배포 worklog 404 제외)
스크린샷: downloads/admin-trace-live-{1440|390}.png · admin-trace-live-detail-{1440|390}.png · admin-flow-live-{1440|390}.png
"""
import asyncio, json, os

os.environ.setdefault("LD_LIBRARY_PATH", "/workspace/.libs/ext/usr/lib/x86_64-linux-gnu")
from playwright.async_api import async_playwright

URL = "https://cloud.aidodo.kr/admin/"
KEY = os.environ.get("PLATFORM_ADMIN_KEY", "")
OUT = "/workspace/downloads"
RESULT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "verify_admin_trace_live_result.json")
os.makedirs(OUT, exist_ok=True)


async def main():
    res = {"checks": [], "errors": [], "wfStatus": None}
    def check(name, ok, detail=""):
        res["checks"].append({"name": name, "ok": bool(ok), "detail": str(detail)[:300]})
        print(("PASS " if ok else "FAIL ") + name + ((" :: " + str(detail)[:200]) if detail and not ok else ""))

    async with async_playwright() as p:
        b = await p.chromium.launch()
        for w, h, tag in [(1440, 900, "1440"), (390, 844, "390")]:
            ctx = await b.new_context(viewport={"width": w, "height": h}, device_scale_factor=1)
            pg = await ctx.new_page()
            errs = []
            def on_console(m):
                if m.type == "error":
                    errs.append("console: " + m.text[:200])
            pg.on("console", on_console)
            pg.on("pageerror", lambda e: errs.append("pageerror: " + str(e)[:300]))
            pg.on("response", lambda r: res.__setitem__("wfStatus", r.status) if "/v1/dodo/worklog?" in r.url else None)
            await pg.goto(URL, wait_until="domcontentloaded", timeout=90000)
            await pg.fill("#keyInput", KEY)
            await pg.click("#loginBtn")
            await pg.wait_for_selector("#app:not(.hidden)", timeout=90000)
            await pg.wait_for_timeout(5000)

            ov = await pg.evaluate("""() => {
              const g = id => (document.getElementById(id) || {}).textContent || '';
              return {flow: !!document.getElementById('ovFlow'), in: g('ovfIn'), collab: g('ovfCollab'), trace: g('ovfTrace'), appr: g('ovfApprove'), edu: g('ovfEdu'),
                      inSub: g('ovfInSub'), collabSub: g('ovfCollabSub'), apprSub: g('ovfApproveSub'), navTrace: g('navTrace'),
                      overflow: document.documentElement.scrollWidth - innerWidth};
            }""")
            res["overview_" + tag] = ov
            check(f"[{tag}] overview 5단계 흐름 카드 실데이터", ov["flow"] and all(v not in ("", "—") for v in (ov["in"], ov["collab"], ov["trace"], ov["appr"], ov["edu"])), json.dumps(ov, ensure_ascii=False))
            check(f"[{tag}] overview 가로 넘침 0", ov["overflow"] <= 0, ov["overflow"])
            if "도도 광장" in ov.get("collabSub", "") or res.get("wfStatus") is None:
                pass
            await pg.screenshot(path=f"{OUT}/admin-flow-live-{tag}.png")

            await pg.evaluate("location.hash = '#trace'; window.dispatchEvent(new HashChangeEvent('hashchange'))")
            await pg.wait_for_timeout(700)
            if tag == "390":
                await pg.evaluate("(() => { const s=document.getElementById('view-trace'); if (s.classList.contains('hidden')) { const n=document.querySelector('#sideNav .nav-btn[data-view=\"trace\"]'); if (n) n.click(); } })()")
                await pg.wait_for_timeout(600)
            await pg.wait_for_selector("#utList .ut-card", timeout=30000)
            await pg.wait_for_timeout(1500)

            st = await pg.evaluate("""() => {
              const g = id => (document.getElementById(id) || {}).textContent || '';
              const cards = [...document.querySelectorAll('#utList .ut-card')];
              return {view: !document.getElementById('view-trace').classList.contains('hidden'), cards: cards.length,
                      total: g('utStatTotal'), open: g('utStatOpen'), appr: g('utStatApprove'),
                      note: g('utCountNote'), apNote: g('utApNote'), apItems: document.querySelectorAll('#utApproveBody [data-ut-jump]').length,
                      wfNote: g('wfNote'), wfCards: document.querySelectorAll('#wfList .ut-card').length,
                      wfText: (document.getElementById('wfList') || {}).textContent || '',
                      overflow: document.documentElement.scrollWidth - innerWidth,
                      stages: document.querySelectorAll('#utList .ut-stages').length,
                      gates: document.querySelectorAll('#utList .ut-gate').length};
            }""")
            res["trace_" + tag] = st
            check(f"[{tag}] #trace 통합 TRACE 카드 렌더", st["view"] and st["cards"] > 0 and st["stages"] == st["cards"] and st["gates"] == st["cards"], json.dumps(st, ensure_ascii=False))
            check(f"[{tag}] #trace 가로 넘침 0", st["overflow"] <= 0, st["overflow"])
            check(f"[{tag}] 테스트 건 기본 숨김 표시", "숨김" in st["note"], st["note"])
            check(f"[{tag}] 의장 PPR 승인선 패널", st["apItems"] > 0 and "대기" in st["apNote"], st["apNote"])
            await pg.screenshot(path=f"{OUT}/admin-trace-live-{tag}.png")

            # 🏛️ 도도 광장 패널 화면
            await pg.evaluate("document.getElementById('wfPanel').scrollIntoView({block: 'start'})")
            await pg.wait_for_timeout(500)
            await pg.screenshot(path=f"{OUT}/admin-plaza-live-{tag}.png")
            await pg.evaluate("window.scrollTo(0, 0)")
            await pg.wait_for_timeout(300)

            # 상태 필터: 승인 대기
            await pg.click('#utStats [data-ut-stat="awaiting_approval"]')
            await pg.wait_for_timeout(400)
            f1 = await pg.evaluate("""() => ({n: document.querySelectorAll('#utList .ut-card').length,
                badges: [...new Set([...document.querySelectorAll('#utList .ut-card .badge')].map(x => x.textContent))]})""")
            check(f"[{tag}] 상태 필터 · 승인 대기", f1["n"] > 0 and all("승인" in x for x in f1["badges"]), json.dumps(f1, ensure_ascii=False))
            await pg.click('#utStats [data-ut-stat="awaiting_approval"]')
            await pg.wait_for_timeout(300)

            # 게이트 필터 A4
            await pg.select_option("#utGate", "A4")
            await pg.wait_for_timeout(300)
            f2 = await pg.evaluate("() => ({n: document.querySelectorAll('#utList .ut-card').length, gates: [...new Set([...document.querySelectorAll('#utList .ut-card .ut-gate')].map(x=>x.textContent))]})")
            check(f"[{tag}] 게이트 필터 A4", f2["n"] > 0 and all("A4" in x for x in f2["gates"]), json.dumps(f2, ensure_ascii=False))
            await pg.select_option("#utGate", "")
            await pg.wait_for_timeout(300)

            # 영역 필터: 협업
            areaVals = await pg.evaluate("() => [...document.querySelectorAll('#utArea option')].map(x => x.value)")
            if "collaboration" in areaVals:
                await pg.select_option("#utArea", "collaboration")
                await pg.wait_for_timeout(300)
                f3 = await pg.evaluate("() => ({n: document.querySelectorAll('#utList .ut-card').length, areas: [...new Set([...document.querySelectorAll('#utList .ut-card .ut-chip.blue')].map(x=>x.textContent))]})")
                check(f"[{tag}] 영역 필터 · 본부 간 협업", f3["n"] > 0 and all("협업" in x for x in f3["areas"]), json.dumps(f3, ensure_ascii=False))
                await pg.select_option("#utArea", "")
                await pg.wait_for_timeout(300)

            # 키워드 검색
            await pg.fill("#utQ", "나트랑")
            await pg.wait_for_timeout(450)
            f4 = await pg.evaluate("() => document.querySelectorAll('#utList .ut-card').length")
            check(f"[{tag}] 키워드 검색 '나트랑'", f4 > 0, f4)
            await pg.fill("#utQ", "")
            await pg.wait_for_timeout(450)

            # 테스트 표시 토글
            before = await pg.evaluate("() => document.querySelectorAll('#utList .ut-card').length")
            await pg.check("#utShowTest")
            await pg.wait_for_timeout(400)
            after = await pg.evaluate("() => ({n: document.querySelectorAll('#utList .ut-card').length, test: document.querySelectorAll('#utList .ut-test').length})")
            check(f"[{tag}] 테스트 건 표시 토글", after["n"] > before and after["test"] > 0, f"before={before} after={json.dumps(after)}")
            await pg.uncheck("#utShowTest")
            await pg.wait_for_timeout(300)

            # 상세 펼치기
            await pg.click("#utList .ut-card .ut-head")
            await pg.wait_for_timeout(2500)
            d = await pg.evaluate("""() => { const ex = document.querySelector('#utList .ut-expand');
              return {has: !!ex, secs: ex ? [...ex.querySelectorAll('.ut-sec h4')].map(x => x.textContent) : [],
                      overflow: document.documentElement.scrollWidth - innerWidth}; }""")
            check(f"[{tag}] TRACE 상세 펼치기(6단계·게이트·연결)", d["has"] and any("6단계" in x for x in d["secs"]) and any("게이트" in x for x in d["secs"]), json.dumps(d, ensure_ascii=False))
            check(f"[{tag}] 상세 가로 넘침 0", d["overflow"] <= 0, d["overflow"])
            await pg.screenshot(path=f"{OUT}/admin-trace-live-detail-{tag}.png")

            # 도도 광장 패널 (배포 시 카드, 미배포 시 폴백)
            wf = await pg.evaluate("() => ({note: (document.getElementById('wfNote')||{}).textContent||'', cards: document.querySelectorAll('#wfList .ut-card').length, text: ((document.getElementById('wfList')||{}).textContent||'').slice(0,200)})")
            res["wf_" + tag] = wf
            if res.get("wfStatus") == 200:
                check(f"[{tag}] 🏛️ 도도 광장 worklog 카드", wf["cards"] > 0, json.dumps(wf, ensure_ascii=False))
            else:
                check(f"[{tag}] 🏛️ 도도 광장 미배포 폴백 안내", "배포되지 않았" in wf["text"] or "불러오지 못" in wf["text"], json.dumps(wf, ensure_ascii=False))

            errs = [e for e in errs if not ("404" in e and "/v1/dodo/worklog" in e)]
            res["errors"] = (res.get("errors") or []) + errs
            check(f"[{tag}] 콘솔·페이지 에러 없음", len(errs) == 0, errs[:3])
            await ctx.close()
        await b.close()
    res["errors"] = res["errors"][:20]
    json.dump(res, open(RESULT, "w"), ensure_ascii=False, indent=1)
    fails = [c["name"] for c in res["checks"] if not c["ok"]]
    print("TOTAL", len(res["checks"]), "FAIL", len(fails), "wfStatus", res.get("wfStatus"))
    if fails:
        print("FAILS", fails)

asyncio.run(main())
