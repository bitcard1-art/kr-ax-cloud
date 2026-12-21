#!/usr/bin/env python3
"""cloud.aidodo.kr/admin/#approvals — ⚖️ 의장 통합 승인함 라이브 검증.

1) 운영 안건(시드 13건) pending · 목록/요약/필터 · 1440·390 가로 넘침 0 · 콘솔 에러 0
2) 테스트 안건(is_test) 1건을 어드민 화면에서 승인 → confirm → 도도 광장 TRACE · 통합 TRACE · 실행 일감 배정(d1 + d12) 확인
3) 스크린샷 downloads/admin-approvals-live-{1440|390}.png · admin-approvals-approved-{1440|390}.png
4) 테스트 안건·테스트 TRACE 행 정리(운영 안건 13건 pending 유지)
"""
import asyncio, json, os, sys, time, urllib.request, urllib.error

os.environ.setdefault("LD_LIBRARY_PATH", "/workspace/.libs/ext/usr/lib/x86_64-linux-gnu")
from playwright.async_api import async_playwright

URL = "https://cloud.aidodo.kr/admin/"
API = "https://api.aidodo.kr"
KEY = os.environ.get("PLATFORM_ADMIN_KEY", "")
OUT = "/workspace/downloads"
RESULT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "verify_admin_approvals_live_result.json")
os.makedirs(OUT, exist_ok=True)

def api(method, path, body=None):
    data = json.dumps(body).encode() if body is not None else None
    req = urllib.request.Request(API + path, data=data, method=method, headers={"X-Admin-Key": KEY, "Accept": "application/json", "Content-Type": "application/json"})
    try:
        with urllib.request.urlopen(req, timeout=40) as r:
            return r.status, json.loads(r.read().decode())
    except urllib.error.HTTPError as e:
        return e.code, json.loads(e.read().decode() or "{}")

async def main():
    res = {"checks": [], "errors": []}
    def check(name, ok, detail=""):
        res["checks"].append({"name": name, "ok": bool(ok), "detail": str(detail)[:400]})
        print(("PASS " if ok else "FAIL ") + name + ((" :: " + str(detail)[:260]) if detail and not ok else ""))

    stamp = str(int(time.time()))
    test_key = f"test-approval-ui-{stamp}"
    st, created = api("POST", "/v1/admin/approvals", {
        "decision_key": test_key,
        "kind": "dev",
        "title": "[테스트] 승인 버튼 자동 기록 확인 — 실제 운영 안건 아님",
        "summary": "승인 버튼을 누르면 TRACE·도도 광장·실행 일감 배정까지 자동으로 이어지는지 확인하는 테스트 안건입니다.",
        "why": "검증용으로만 올린 테스트 안건입니다.",
        "effect": "승인하면 테스트 기록이 남고, 검증이 끝나면 정리합니다.",
        "target_divisions": ["d12"],
        "requested_by": "검증 스크립트",
        "is_test": True,
    })
    check("테스트 안건 생성(API)", st == 201 and created.get("created"), f"{st} {str(created)[:200]}")

    st_rj, created_rj = api("POST", "/v1/admin/approvals", {
        "decision_key": f"test-approval-reject-{stamp}",
        "kind": "exception",
        "title": "[테스트] 반려 버튼 자동 기록 확인 — 실제 운영 안건 아님",
        "summary": "반려 버튼을 누르면 도도 광장에 [의장 반려]만 남고 실행 일감은 배정되지 않는지 확인합니다.",
        "effect": "승인 시 테스트 기록. 검증 후 정리.",
        "target_divisions": ["d4"],
        "is_test": True,
    })
    check("반려 테스트 안건 생성(API)", st_rj == 201, f"{st_rj}")

    approved_item = None
    approved_ut = None
    rejected_item = None

    async with async_playwright() as p:
        b = await p.chromium.launch()
        for w, h, tag in [(1440, 900, "1440"), (390, 844, "390")]:
            ctx = await b.new_context(viewport={"width": w, "height": h}, device_scale_factor=1)
            pg = await ctx.new_page()
            errs = []
            pg.on("console", lambda m: errs.append("console: " + m.text[:200]) if m.type == "error" else None)
            pg.on("pageerror", lambda e: errs.append("pageerror: " + str(e)[:300]))
            pg.on("dialog", lambda d: asyncio.ensure_future(d.accept()))
            await pg.goto(URL, wait_until="domcontentloaded", timeout=90000)
            await pg.fill("#keyInput", KEY)
            await pg.click("#loginBtn")
            await pg.wait_for_selector("#app:not(.hidden)", timeout=90000)
            await pg.wait_for_timeout(2500)

            # 사이드 메뉴에서 승인함 진입 (모든 폭에서 ☰ 서랍을 열고 누른다)
            await pg.click("#navToggle")
            await pg.wait_for_timeout(500)
            await pg.click('#sideNav .nav-btn[data-view="approvals"]')
            await pg.wait_for_selector("#apList .ap-item", timeout=30000)
            await pg.wait_for_timeout(1200)
            await pg.evaluate("window.scrollTo(0,0)")
            await pg.wait_for_timeout(200)

            st = await pg.evaluate("""() => {
              const g = id => (document.getElementById(id) || {}).textContent || '';
              const cards = [...document.querySelectorAll('#apList .ap-item')];
              const titles = cards.map(c => (c.querySelector('.rsi-t')||{}).textContent || '');
              return {
                view: !document.getElementById('view-approvals').classList.contains('hidden'),
                cards: cards.length,
                pending: g('apStatPending'), approved: g('apStatApproved'), rejected: g('apStatRejected'), total: g('apStatTotal'),
                nav: g('navApprovals'),
                note: g('apNote'),
                chips: [...document.querySelectorAll('#apStatusChips .ap-chip')].map(x => x.textContent.trim()),
                pendingButtons: document.querySelectorAll('#apList [data-ap-decide="approve"]').length,
                hasG1: titles.some(t => t.includes('24시간 안에 첫 답장')),
                hasG5: titles.some(t => t.includes('버튼 한 번에 담당자 연결')),
                hasOutreach: titles.some(t => t.includes('39건')),
                testVisible: titles.some(t => t.startsWith('[테스트]')),
                overflow: document.documentElement.scrollWidth - innerWidth,
                kindOptions: [...document.querySelectorAll('#apKind option')].map(x => x.textContent),
                divOptions: document.querySelectorAll('#apDivision option').length,
              };
            }""")
            res["view_" + tag] = st
            check(f"[{tag}] #approvals 열림 · 운영 안건 13건 카드", st["view"] and st["cards"] == 13 and st["pending"] == "13" and st["total"] == "13", json.dumps(st, ensure_ascii=False)[:300])
            check(f"[{tag}] 쉬운 제목 카드 확인(24시간 첫 답장 · 버튼 한 번 담당자 · 39건)", st["hasG1"] and st["hasG5"] and st["hasOutreach"], json.dumps(st, ensure_ascii=False)[:200])
            check(f"[{tag}] 테스트 안건 기본 숨김", not st["testVisible"], st["testVisible"])
            check(f"[{tag}] 승인/반려 버튼 13쌍", st["pendingButtons"] == 13, st["pendingButtons"])
            check(f"[{tag}] 네비 배지 = 승인 대기 13", st["nav"] == "13", st["nav"])
            check(f"[{tag}] 가로 넘침 0", st["overflow"] <= 0, st["overflow"])
            await pg.screenshot(path=f"{OUT}/admin-approvals-live-{tag}.png", full_page=False)

            # 종류 필터: 서비스 방향·가격 제안(policy)
            await pg.select_option("#apKind", "policy")
            await pg.wait_for_timeout(700)
            fk = await pg.evaluate("() => ({n: document.querySelectorAll('#apList .ap-item').length, kinds: [...new Set([...document.querySelectorAll('#apList .ap-b.kind')].map(x => x.textContent))]})")
            check(f"[{tag}] 종류 필터(서비스 방향·가격 제안)", fk["n"] == 10 and all("서비스 방향" in k for k in fk["kinds"]), json.dumps(fk, ensure_ascii=False)[:200])
            await pg.select_option("#apKind", "")
            await pg.wait_for_timeout(600)

            # 담당 본부 필터(KAMF = d4)
            await pg.select_option("#apDivision", "d4")
            await pg.wait_for_timeout(700)
            fd = await pg.evaluate("() => ({n: document.querySelectorAll('#apList .ap-item').length, cards: [...document.querySelectorAll('#apList .ap-item')].map(c => [...c.querySelectorAll('.ap-b.div')].map(x => x.textContent))})")
            check(f"[{tag}] 담당 본부 필터(KAMF)", fd["n"] == 2 and all(any("KAMF" in x for x in c) for c in fd["cards"]), json.dumps(fd, ensure_ascii=False)[:200])
            await pg.select_option("#apDivision", "")
            await pg.wait_for_timeout(600)

            if tag == "1440":
                # 테스트 안건 표시 → 메모 입력 → 승인 버튼 → confirm → 완료 카드
                await pg.check("#apShowTest")
                await pg.wait_for_timeout(800)
                card = f'[data-ap-item="{test_key}"]'
                await pg.wait_for_selector(card, timeout=15000)
                await pg.fill(f'{card} [data-ap-note]', "테스트 승인 — 자동 기록 확인")
                await pg.click(f'{card} [data-ap-decide="approve"]')
                await pg.wait_for_timeout(2500)
                after = await pg.evaluate("""(k) => {
                  const c = document.querySelector(`[data-ap-item="${k}"]`);
                  if (!c) return {missing: true};
                  return {cls: c.className, text: c.textContent.slice(0, 900), hasApproveBtn: !!c.querySelector('[data-ap-decide]'),
                          decision: (c.querySelector('.ap-decision')||{}).textContent || ''};
                }""", test_key)
                res["after_approve"] = after
                check("[1440] 승인 버튼 → 카드가 승인 완료로 바뀜 · 버튼 사라짐", (not after.get("missing")) and "approved" in after.get("cls", "") and not after.get("hasApproveBtn") and "의장 승인 완료" in after.get("text", ""), json.dumps(after, ensure_ascii=False)[:300])
                check("[1440] 카드에 도도 광장 TRACE · 통합 TRACE · 실행 일감 배정 표시", "도도 광장 TRACE-" in after.get("text", "") and "통합 TRACE utr_" in after.get("text", "") and "D12" in after.get("text", "") and "D1" in after.get("text", ""), after.get("text", "")[:300])
                check("[1440] 의장 메모가 결정 기록에 남음", "테스트 승인 — 자동 기록 확인" in after.get("text", ""), after.get("decision", "")[:200])
                await pg.evaluate("window.scrollTo(0,0)")
                await pg.screenshot(path=f"{OUT}/admin-approvals-approved-1440.png", full_page=False)

                # 반려 버튼도 화면에서 확인(테스트 안건) → 도도 광장 [의장 반려] · 실행 배정 없음
                rej_key = f"test-approval-reject-{stamp}"
                rcard = f'[data-ap-item="{rej_key}"]'
                await pg.wait_for_selector(rcard, timeout=10000)
                await pg.fill(f'{rcard} [data-ap-note]', "테스트 반려 — 다음 방향 메모")
                await pg.click(f'{rcard} [data-ap-decide="reject"]')
                await pg.wait_for_timeout(2500)
                ra = await pg.evaluate("""(k) => { const c = document.querySelector(`[data-ap-item="${k}"]`); return c ? {cls: c.className, text: c.textContent.slice(0,700)} : {missing:true}; }""", rej_key)
                res["after_reject"] = ra
                check("[1440] 반려 버튼 → 반려 카드 · 실행 일감 배정 없음", "rejected" in ra.get("cls", "") and "의장 반려" in ra.get("text", "") and "실행 일감은 배정하지 않았습니다" in ra.get("text", ""), json.dumps(ra, ensure_ascii=False)[:300])
                await pg.evaluate("window.scrollTo(0,0)")
                await pg.screenshot(path=f"{OUT}/admin-approvals-approved-390.png" if tag == "390" else f"{OUT}/admin-approvals-rejected-1440.png")
                # 390 뷰용 승인 완료 화면을 위해 상태 유지(테스트 건 포함)로 다시 스크린샷
            else:
                await pg.check("#apShowTest")
                await pg.wait_for_timeout(800)
                await pg.screenshot(path=f"{OUT}/admin-approvals-approved-390.png", full_page=False)

            check(f"[{tag}] 콘솔·페이지 에러 0", len(errs) == 0, "; ".join(errs)[:300])
            await ctx.close()
        await b.close()

    # API 실증: 승인/반려 결과가 TRACE 원장 · 도도 광장 · 통합 TRACE 에 남았는지
    st, lst = api("GET", "/v1/admin/approvals?include_test=1&limit=50")
    items = {i["decision_key"]: i for i in (lst.get("items") or [])}
    approved_item = items.get(test_key)
    rejected_item = items.get(f"test-approval-reject-{stamp}")
    check("API: 테스트 승인 건 status=approved · trace_ref · unified_trace_id",
          bool(approved_item) and approved_item.get("status") == "approved" and str(approved_item.get("trace_ref", "")).startswith("TRACE-") and bool(approved_item.get("unified_trace_id")),
          json.dumps({k: (approved_item or {}).get(k) for k in ["status", "trace_ref", "unified_trace_id", "assignments"]}, ensure_ascii=False)[:300])
    asg = (approved_item or {}).get("assignments") or []
    check("API: 실행 일감 배정 d1(고도희 총괄) + d12(Job 윤지호)", {a.get("division_code") for a in asg} >= {"d1", "d12"}, json.dumps([(a.get("division_code"), a.get("employee_name"), a.get("trace_ref")) for a in asg], ensure_ascii=False))
    check("API: 테스트 반려 건 status=rejected · 션 없음", bool(rejected_item) and rejected_item.get("status") == "rejected" and len(rejected_item.get("assignments") or []) == 0, str((rejected_item or {}).get("status")))

    st, wl = api("GET", "/v1/dodo/worklog?include_test=1&limit=100")
    wrows = wl.get("items") or []
    chair_ok = [r for r in wrows if r.get("division_code") == "chair" and "[의장 승인 완료]" in (r.get("title") or "") and "테스트" in (r.get("title") or "")]
    rej_wl = [r for r in wrows if r.get("division_code") == "chair" and "[의장 반려]" in (r.get("title") or "") and "테스트" in (r.get("title") or "")]
    assign_wl = [r for r in wrows if r.get("is_test") and ("[실행 총괄·의장 승인]" in (r.get("title") or "") or "[실행 배정·의장 승인]" in (r.get("title") or ""))]
    check("도도 광장(worklog): [의장 승인 완료] 테스트 기록 표시", len(chair_ok) >= 1, f"{len(chair_ok)}")
    check("도도 광장(worklog): [의장 반려] 테스트 기록 표시", len(rej_wl) >= 1, f"{len(rej_wl)}")
    check("도도 광장(worklog): d1·d12 실행 일감 배정 기록 표시", len(assign_wl) >= 2, f"{len(assign_wl)}")
    check("도도 광장(worklog): 테스트 행은 기본 목록에서 숨김", len([r for r in (api('GET', '/v1/dodo/worklog?limit=100')[1].get('items') or []) if r.get('is_test')]) == 0, "include_test 없이 is_test 0건")

    if approved_item and approved_item.get("unified_trace_id"):
        st, ut = api("GET", "/v1/admin/trace/unified/" + urllib.parse.quote(approved_item["unified_trace_id"]))
        doc = (ut.get("doc") or ut.get("trace") or ut)
        check("통합 TRACE: 승인 사건 status=closed · outcome=approved · area=chair_approval", doc.get("status") == "closed" and doc.get("outcome") == "approved" and doc.get("area") == "chair_approval", json.dumps({k: doc.get(k) for k in ["status", "outcome", "area", "trace_id"]}, ensure_ascii=False)[:200])
    if rejected_item and rejected_item.get("unified_trace_id"):
        st, ut = api("GET", "/v1/admin/trace/unified/" + urllib.parse.quote(rejected_item["unified_trace_id"]))
        doc = (ut.get("doc") or ut.get("trace") or ut)
        check("통합 TRACE: 반려 사건 status=closed · outcome=rejected", doc.get("status") == "closed" and doc.get("outcome") == "rejected", json.dumps({k: doc.get(k) for k in ["status", "outcome"]}, ensure_ascii=False)[:200])

    # ── 테스트 데이터 정리 ──
    removed_ut = []
    for it in [approved_item, rejected_item]:
        if not it: continue
        if it.get("unified_trace_id"):
            s, r = api("DELETE", "/v1/admin/trace/unified/" + urllib.parse.quote(it["unified_trace_id"]))
            removed_ut.append((it["unified_trace_id"], s))
    trace_log_ids = []
    for it in [approved_item, rejected_item]:
        if not it: continue
        if it.get("trace_log_id"): trace_log_ids.append(it["trace_log_id"])
        for a in it.get("assignments") or []:
            if a.get("trace_log_id"): trace_log_ids.append(a["trace_log_id"])
    res["cleanup"] = {"trace_log_ids": trace_log_ids, "removed_ut": removed_ut}
    # 승인함 테스트 안건 삭제
    for k in [test_key, f"test-approval-reject-{stamp}"]:
        s, r = api("DELETE", "/v1/admin/approvals/" + k)
        check(f"정리: 테스트 안건 삭제 {k}", s == 200 and r.get("removed"), f"{s} {str(r)[:120]}")

    st, sm = api("GET", "/v1/admin/approvals/summary")
    check("최종: 승인 대기 13 · 승인 0 · 반려 0 (운영 안건은 pending 유지)", sm.get("pending") == 13 and sm.get("approved") == 0 and sm.get("rejected") == 0 and sm.get("total") == 13, json.dumps(sm, ensure_ascii=False)[:200])

    res["trace_log_ids_for_cleanup"] = trace_log_ids
    res["summary"] = {"checks": len(res["checks"]), "pass": sum(1 for c in res["checks"] if c["ok"]), "fail": sum(1 for c in res["checks"] if not c["ok"])}
    with open(RESULT, "w") as f: json.dump(res, f, ensure_ascii=False, indent=2)
    print(f"\n=== {res['summary']['pass']}/{res['summary']['checks']} PASS ===")
    sys.exit(0 if res["summary"]["fail"] == 0 else 1)

if __name__ == "__main__":
    import urllib.parse
    asyncio.run(main())
