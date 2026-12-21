#!/usr/bin/env python3
"""cloud.aidodo.kr/admin/#approvals — ↩ 반려 건 ‘수정 지시해 다시 올리기’ 라이브 검증.

1) 테스트 안건(is_test) 2건 생성 (1440·390 각 1건)
2) 화면에서 반려 → 반려 카드에 「✏️ 수정 지시해 다시 올리기」 버튼 확인 → 클릭 → 수정 지시·새 제목·새 요약 입력 → 다시 올리기
3) 승인 대기로 돌아온 카드: 재상정 2차 배지 · 의장 수정 지시 박스 · 바뀐 내용 · 도도 광장 TRACE 표시 · 다시 승인/반려 버튼
4) 다시 승인 → 카드 승인 완료 · 이력(details) 보존 확인
5) API 실증: [수정 지시·재상정] TRACE + d1·d12 수정 지시 배정 · history/revise_history 보존
6) 기존 운영 반려 안건 4건은 손대지 않고 그대로 rejected 인지 확인
7) 테스트 데이터 정리(승인함·통합 TRACE·trace_logs) → 잔여 0건 · 요약이 작업 전과 동일한지 확인
"""
import asyncio, json, os, sys, time, urllib.parse, urllib.request, urllib.error

os.environ.setdefault("LD_LIBRARY_PATH", "/workspace/.libs/ext/usr/lib/x86_64-linux-gnu")
from playwright.async_api import async_playwright

URL = "https://cloud.aidodo.kr/admin/"
API = "https://api.aidodo.kr"
SUPA = "https://gpuqbakwiktozqaidzck.supabase.co"
KEY = os.environ.get("PLATFORM_ADMIN_KEY", "")
SUPA_KEY = os.environ.get("SUPABASE_SERVICE_ROLE_KEY", "")
OUT = "/workspace/downloads"
RESULT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "verify_admin_approvals_revise_live_result.json")
os.makedirs(OUT, exist_ok=True)

def api(method, path, body=None):
    data = json.dumps(body).encode() if body is not None else None
    req = urllib.request.Request(API + path, data=data, method=method, headers={"X-Admin-Key": KEY, "Accept": "application/json", "Content-Type": "application/json"})
    try:
        with urllib.request.urlopen(req, timeout=40) as r:
            raw = r.read().decode()
            return r.status, (json.loads(raw) if raw else {})
    except urllib.error.HTTPError as e:
        raw = e.read().decode()
        try: return e.code, json.loads(raw or "{}")
        except Exception: return e.code, {"raw": raw[:200]}

def supa(method, path):
    req = urllib.request.Request(SUPA + path, method=method, headers={"apikey": SUPA_KEY, "Authorization": "Bearer " + SUPA_KEY, "Accept": "application/json", "Content-Type": "application/json", "Prefer": "return=representation"})
    try:
        with urllib.request.urlopen(req, timeout=30) as r:
            raw = r.read().decode()
            return r.status, (json.loads(raw) if raw else [])
    except urllib.error.HTTPError as e:
        return e.code, e.read().decode()[:300]

async def run_viewport(b, tag, w, h, key, res, check):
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
    await pg.click("#navToggle")
    await pg.wait_for_timeout(500)
    await pg.click('#sideNav .nav-btn[data-view="approvals"]')
    await pg.wait_for_selector("#apList .ap-item", timeout=30000)
    await pg.wait_for_timeout(1200)

    # 운영 반려 안건 카드에 버튼이 붙고, 테스트 건은 기본 숨김
    base = await pg.evaluate("""() => ({
      cards: document.querySelectorAll('#apList .ap-item').length,
      rejectedCards: document.querySelectorAll('#apList .ap-item.rejected').length,
      reviseButtons: document.querySelectorAll('#apList [data-ap-revise-open]').length,
      testVisible: [...document.querySelectorAll('#apList .ap-item')].some(c => (c.querySelector('.rsi-t')||{}).textContent?.startsWith('[테스트]')),
      overflow: document.documentElement.scrollWidth - innerWidth,
    })""")
    res[f"base_{tag}"] = base
    check(f"[{tag}] 운영 반려 카드마다 「✏️ 수정 지시해 다시 올리기」 버튼(4개) · 테스트 숨김 · 넘침 0", base["rejectedCards"] == 4 and base["reviseButtons"] == 4 and not base["testVisible"] and base["overflow"] <= 0, json.dumps(base, ensure_ascii=False)[:240])

    # 테스트 안건 표시
    await pg.check("#apShowTest")
    await pg.wait_for_timeout(900)
    card = f'[data-ap-item="{key}"]'
    await pg.wait_for_selector(card, timeout=15000)

    # 1) 반려
    await pg.fill(f'{card} [data-ap-note]', "테스트 반려 — 수정 지시로 다시 올릴 건")
    await pg.click(f'{card} [data-ap-decide="reject"]')
    await pg.wait_for_timeout(2600)
    rj = await pg.evaluate("""(k) => {
      const c = document.querySelector(`[data-ap-item="${k}"]`);
      if (!c) return {missing:true};
      const b = c.querySelector('[data-ap-revise-open]');
      return {cls: c.className, hasBtn: !!b, btnText: b ? b.textContent.trim() : '', reviseForms: c.querySelectorAll('[data-ap-revise-form]').length};
    }""", key)
    res[f"rejected_{tag}"] = rj
    check(f"[{tag}] 반려 → 반려 카드 밑에 「✏️ 수정 지시해 다시 올리기」 버튼 표시", (not rj.get("missing")) and "rejected" in rj.get("cls", "") and rj.get("hasBtn") and rj.get("btnText") == "✏️ 수정 지시해 다시 올리기", json.dumps(rj, ensure_ascii=False)[:240])

    # 2) 수정 지시 폼 열기
    await pg.click(f'{card} [data-ap-revise-open]')
    await pg.wait_for_timeout(400)
    op = await pg.evaluate("""(k) => {
      const c = document.querySelector(`[data-ap-item="${k}"]`);
      const f = c.querySelector('[data-ap-revise-form]');
      return {hidden: f ? f.hidden : null, hasInstruction: !!c.querySelector('[data-ap-revise-instruction]'), hasTitle: !!c.querySelector('[data-ap-revise-title]'), hasSummary: !!c.querySelector('[data-ap-revise-summary]'), overflow: document.documentElement.scrollWidth - innerWidth};
    }""", key)
    res[f"form_open_{tag}"] = op
    check(f"[{tag}] 「수정 지시해 다시 올리기」 클릭 → 입력창(수정 지시·새 제목·새 요약) 열림 · 넘침 0", op.get("hidden") is False and op.get("hasInstruction") and op.get("hasTitle") and op.get("hasSummary") and op.get("overflow") <= 0, json.dumps(op, ensure_ascii=False)[:240])
    await pg.locator(card).scroll_into_view_if_needed()
    await pg.wait_for_timeout(200)
    await pg.screenshot(path=f"{OUT}/admin-approvals-revise-open-{tag}.png", full_page=False)

    # 3) 수정 지시 + 새 제목/요약 입력 → 다시 올리기
    instr = "제목을 더 쉽게 쓰고, 요약을 한 문장으로 줄여서 다시 올려"
    new_title = "쉬운 제목으로 다시 올린 테스트 안건"
    new_summary = "수정 지시를 반영해 한 문장으로 줄인 테스트 요약입니다."
    await pg.fill(f'{card} [data-ap-revise-instruction]', instr)
    await pg.fill(f'{card} [data-ap-revise-title]', new_title)
    await pg.fill(f'{card} [data-ap-revise-summary]', new_summary)
    await pg.click(f'{card} [data-ap-revise-form] button[type="submit"]')
    await pg.wait_for_timeout(3200)

    re = await pg.evaluate("""(k) => {
      const c = document.querySelector(`[data-ap-item="${k}"]`);
      if (!c) return {missing:true, listLen: document.querySelectorAll('#apList .ap-item').length};
      const t = c.textContent || '';
      return {
        cls: c.className,
        title: (c.querySelector('.rsi-t')||{}).textContent || '',
        badges: [...c.querySelectorAll('.rsi-badges .rsi-b')].map(x => x.textContent.trim()),
        revision: (c.querySelector('.ap-revision-v')||{}).textContent || '',
        revisionHtml: (c.querySelector('.ap-revision')||{}).innerText || '',
        hasApprove: !!c.querySelector('[data-ap-decide="approve"]'),
        hasReject: !!c.querySelector('[data-ap-decide="reject"]'),
        statusFilter: (document.querySelector('#apStatus')||{}).value || '',
        activeChip: (document.querySelector('#apStatusChips .ap-chip.on')||{}).textContent || '',
        overflow: document.documentElement.scrollWidth - innerWidth,
      };
    }""", key)
    res[f"reopened_{tag}"] = re
    ok_re = (not re.get("missing")) and "pending" in re.get("cls", "") and "재상정 2차" in " ".join(re.get("badges", [])) \
        and instr in pre_text(re.get("revision", "")) and re.get("title") == new_title \
        and re.get("hasApprove") and re.get("hasReject") and re.get("overflow", 99) <= 0
    check(f"[{tag}] 다시 올리기 → 승인 대기 카드 · 재상정 2차 · 의장 수정 지시 · 새 제목 · 재승인/재반려 버튼 · 넘침 0", ok_re, json.dumps(re, ensure_ascii=False)[:340])
    if re.get("revisionHtml"):
        res[f"revision_box_{tag}"] = re["revisionHtml"][:500]
    await pg.evaluate("window.scrollTo(0,0)")
    await pg.wait_for_timeout(200)
    await pg.screenshot(path=f"{OUT}/admin-approvals-revise-reopened-{tag}.png", full_page=False)

    # 4) 다시 승인 — 승인 후에는 승인 완료 필터로 옮겨 카드 확인
    await pg.fill(f'{card} [data-ap-note]', "수정 지시 반영 확인 — 재승인")
    await pg.click(f'{card} [data-ap-decide="approve"]')
    await pg.wait_for_timeout(3000)
    await pg.select_option("#apStatus", "approved")
    await pg.wait_for_timeout(1400)
    ap = await pg.evaluate("""(k) => {
      const c = document.querySelector(`[data-ap-item="${k}"]`);
      if (!c) return {missing:true};
      const d = c.querySelector('details.ap-hist');
      return {
        cls: c.className,
        text: (c.textContent || '').slice(0, 1200),
        decision: (c.querySelector('.ap-decision')||{}).textContent || '',
        hasApprove: !!c.querySelector('[data-ap-decide="approve"]'),
        hasHist: !!d,
        histItems: d ? [...d.querySelectorAll('li')].map(x => x.textContent.trim()) : [],
        overflow: document.documentElement.scrollWidth - innerWidth,
      };
    }""", key)
    res[f"reapproved_{tag}"] = ap
    ok_ap = (not ap.get("missing")) and "approved" in ap.get("cls", "") and not ap.get("hasApprove") \
        and "의장 승인 완료" in ap.get("text", "") and "도도 광장 TRACE-" in ap.get("text", "") \
        and "D1" in ap.get("text", "") and "D12" in ap.get("text", "") and ap.get("hasHist") \
        and "재상정 2차" in " ".join(ap.get("histItems", [])) and ap.get("overflow", 99) <= 0
    check(f"[{tag}] 재승인 → 승인 완료 카드(TRACE·D1·D12) · 이력 3건(반려·수정 지시·승인) 보존 · 넘침 0", ok_ap, json.dumps(ap, ensure_ascii=False)[:380])
    await pg.evaluate("window.scrollTo(0,0)")
    await pg.wait_for_timeout(200)
    await pg.screenshot(path=f"{OUT}/admin-approvals-revise-reapproved-{tag}.png", full_page=False)

    check(f"[{tag}] 콘솔·페이지 에러 0", len(errs) == 0, "; ".join(errs)[:300])
    await ctx.close()

def pre_text(s):
    return str(s or "")

async def main():
    res = {"checks": [], "errors": []}
    def check(name, ok, detail=""):
        res["checks"].append({"name": name, "ok": bool(ok), "detail": str(detail)[:500]})
        print(("PASS " if ok else "FAIL ") + name + ((" :: " + str(detail)[:300]) if detail and not ok else ""))

    # 기준 상태
    st0, sm0 = api("GET", "/v1/admin/approvals/summary")
    st_l, list0 = api("GET", "/v1/admin/approvals?include_test=1&limit=200")
    base_rejected = sorted([i["decision_key"] for i in list0.get("items", []) if i.get("status") == "rejected" and not i.get("is_test")])
    res["baseline"] = {"summary": sm0, "rejected_keys": base_rejected}
    check("기준: 운영 반려 안건 4건 · 테스트 안건 0건", len(base_rejected) == 4 and not any(i.get("is_test") for i in list0.get("items", [])), json.dumps({"rejected": base_rejected, "summary": sm0}, ensure_ascii=False)[:300])

    stamp = str(int(time.time()))
    keys = {}
    for tag in ["1440", "390"]:
        key = f"test-approval-revise-{tag}-{stamp}"
        keys[tag] = key
        st, c = api("POST", "/v1/admin/approvals", {
            "decision_key": key,
            "kind": "dev",
            "title": "[테스트] 반려 후 수정 지시 재상정 확인 — 실제 운영 안건 아님",
            "summary": "반려된 안건을 수정 지시해 다시 올리면 승인 대기로 돌아오고 TRACE·배정이 남는지 확인하는 테스트 안건입니다.",
            "why": "검증용으로만 올린 테스트 안건입니다.",
            "effect": "수정 지시로 다시 올린 뒤 재승인하면 테스트 기록이 남고, 검증이 끝나면 정리합니다.",
            "target_divisions": ["d12"],
            "requested_by": "검증 스크립트",
            "is_test": True,
        })
        check(f"테스트 안건 생성({tag})", st == 201 and c.get("created"), f"{st} {str(c)[:200]}")

    async with async_playwright() as p:
        b = await p.chromium.launch()
        await run_viewport(b, "1440", 1440, 900, keys["1440"], res, check)
        await run_viewport(b, "390", 390, 844, keys["390"], res, check)
        await b.close()

    # API 실증 — 반려 → 수정 지시 재상정 → 재승인 결과
    st, lst = api("GET", "/v1/admin/approvals?include_test=1&limit=200")
    items = {i["decision_key"]: i for i in (lst.get("items") or [])}
    rolled = {}
    for tag, key in keys.items():
        it = items.get(key)
        rolled[key] = it
        if not it:
            check(f"API({tag}): 테스트 안건 조회", False, "missing")
            continue
        hist = it.get("history") or []
        revh = it.get("revise_history") or []
        ok = (it.get("status") == "approved" and it.get("revision") == 2 and len(revh) == 1
              and revh[0].get("instruction") == "제목을 더 쉽게 쓰고, 요약을 한 문장으로 줄여서 다시 올려"
              and revh[0].get("previous", {}).get("decision") == "reject"
              and revh[0].get("previous", {}).get("decision_note") == "테스트 반려 — 수정 지시로 다시 올릴 건"
              and [h.get("type") for h in hist] == ["decision", "revise", "decision"]
              and hist[0].get("decision") == "reject" and hist[2].get("decision") == "approve"
              and it.get("title") == "쉬운 제목으로 다시 올린 테스트 안건"
              and str(it.get("trace_ref", "")).startswith("TRACE-"))
        check(f"API({tag}): status=approved · revision=2 · revise_history 1 · history [반려, 수정 지시, 승인] 보존", ok, json.dumps({"status": it.get("status"), "rev": it.get("revision"), "revh": len(revh), "hist": [h.get("type") for h in hist], "decision": revh[0].get("previous", {}).get("decision") if revh else None}, ensure_ascii=False)[:300])
        asg = it.get("assignments") or []
        check(f"API({tag}): 재승인 실행 배정 d1 + d12", {a.get("division_code") for a in asg} >= {"d1", "d12"}, str([(a.get("division_code"), a.get("trace_ref")) for a in asg])[:200])
        rev_asg = (revh[0].get("assignments") if revh else []) or []
        check(f"API({tag}): 수정 지시 재상정 배정 d1 + d12 ([수정 지시·재상정] TRACE 포함)", {a.get("division_code") for a in rev_asg} >= {"d1", "d12"} and str(revh[0].get("trace_ref", "")).startswith("TRACE-"), str([(a.get("division_code"), a.get("title"), a.get("trace_ref")) for a in rev_asg])[:300])

    st, wl = api("GET", "/v1/dodo/worklog?include_test=1&limit=200")
    wrows = wl.get("items") or []
    rev_chair = [r for r in wrows if r.get("division_code") == "chair" and "[수정 지시·재상정]" in (r.get("title") or "") and "테스트" in (r.get("title") or "")]
    rev_d1 = [r for r in wrows if r.get("division_code") == "d1" and "[수정 지시·총괄 배정]" in (r.get("title") or "") and "테스트" in (r.get("title") or "")]
    rev_d12 = [r for r in wrows if r.get("division_code") == "d12" and "[수정 지시·본부 배정]" in (r.get("title") or "") and "테스트" in (r.get("title") or "")]
    check("도도 광장(worklog): [수정 지시·재상정] 의장 기록 · d1 총괄 · d12 본부 배정 테스트 기록 표시", len(rev_chair) >= 2 and len(rev_d1) >= 2 and len(rev_d12) >= 2, f"chair {len(rev_chair)} / d1 {len(rev_d1)} / d12 {len(rev_d12)}")

    # 운영 반려 안건 4건은 그대로 rejected
    st, lst2 = api("GET", "/v1/admin/approvals?limit=200")
    now_rej = sorted([i["decision_key"] for i in lst2.get("items", []) if i.get("status") == "rejected" and not i.get("is_test")])
    check("운영 반려 안건 4건 그대로 rejected (건드리지 않음)", now_rej == base_rejected, json.dumps({"before": base_rejected, "after": now_rej}, ensure_ascii=False)[:300])

    # ── 정리 ──
    trace_ids = set()
    ut_ids = set()
    for key, it in rolled.items():
        if not it: continue
        if it.get("trace_log_id"): trace_ids.add(int(it["trace_log_id"]))
        if it.get("revision_trace_log_id"): trace_ids.add(int(it["revision_trace_log_id"]))
        if it.get("unified_trace_id"): ut_ids.add(it["unified_trace_id"])
        for h in it.get("history") or []:
            if h.get("trace_log_id"): trace_ids.add(int(h["trace_log_id"]))
            if h.get("unified_trace_id"): ut_ids.add(h["unified_trace_id"])
            for a in h.get("assignments") or []:
                if a.get("trace_log_id"): trace_ids.add(int(a["trace_log_id"]))
        for r in it.get("revise_history") or []:
            if r.get("trace_log_id"): trace_ids.add(int(r["trace_log_id"]))
            for a in r.get("assignments") or []:
                if a.get("trace_log_id"): trace_ids.add(int(a["trace_log_id"]))
        for a in it.get("assignments") or []:
            if a.get("trace_log_id"): trace_ids.add(int(a["trace_log_id"]))
        for a in it.get("revision_assignments") or []:
            if a.get("trace_log_id"): trace_ids.add(int(a["trace_log_id"]))
    # 작업 기간에 만든 테스트 행 전체(스탬프 문자열로 한 번 더 확인)
    st_w, wrows_all = api("GET", "/v1/dodo/worklog?include_test=1&limit=300")
    for r in wrows_all.get("items") or []:
        if r.get("is_test") and "재상정 확인" in (r.get("title") or "") and r.get("trace_log_id"):
            trace_ids.add(int(r["trace_log_id"]))
    removed_ut = []
    for uid in sorted(ut_ids):
        s, r = api("DELETE", "/v1/admin/trace/unified/" + urllib.parse.quote(uid))
        removed_ut.append({"id": uid, "status": s})
    # 승인함 테스트 안건 삭제
    for key in keys.values():
        s, r = api("DELETE", "/v1/admin/approvals/" + key)
        check(f"정리: 승인함 테스트 안건 삭제 {key}", s == 200 and r.get("removed"), f"{s} {str(r)[:120]}")

    # trace_logs 삭제 (Supabase REST)
    removed_tl = []
    ids = sorted(trace_ids)
    res["cleanup_ids"] = {"trace_log_ids": ids, "unified_trace_ids": sorted(ut_ids)}
    if ids:
        s, r = supa("DELETE", "/rest/v1/trace_logs?id=in.(" + ",".join(str(i) for i in ids) + ")")
        removed_tl.append({"deleted": len(ids), "status": s, "body": str(r)[:120]})
        check(f"정리: 테스트 trace_logs {len(ids)}건 삭제", s in (200, 204), f"{s} {str(r)[:160]}")
    res["cleanup"] = {"removed_ut": removed_ut, "removed_trace_logs": removed_tl}

    # 잔여 확인
    st, lst3 = api("GET", "/v1/admin/approvals?include_test=1&limit=200")
    left_test = [i["decision_key"] for i in lst3.get("items", []) if i.get("is_test")]
    check("정리 후: 승인함 테스트 안건 잔여 0건", len(left_test) == 0, str(left_test)[:200])
    st, wl3 = api("GET", "/v1/dodo/worklog?include_test=1&limit=200")
    left_wl = [r for r in (wl3.get("items") or []) if r.get("is_test") and "[수정 지시" in (r.get("title") or "") and "테스트" in (r.get("title") or "")]
    check("정리 후: 도도 광장 수정 지시 테스트 기록 잔여 0건", len(left_wl) == 0, str([r.get("title") for r in left_wl])[:200])
    st, sm1 = api("GET", "/v1/admin/approvals/summary")
    check("최종 요약 = 작업 전과 동일 (운영 반려 4건 유지 · 테스트 0건)", all(sm1.get(k) == sm0.get(k) for k in ["pending", "approved", "rejected", "total"]), json.dumps({"before": sm0, "after": sm1}, ensure_ascii=False)[:300])
    res["final_summary"] = sm1
    res["summary"] = {"checks": len(res["checks"]), "pass": sum(1 for c in res["checks"] if c["ok"]), "fail": sum(1 for c in res["checks"] if not c["ok"])}
    with open(RESULT, "w") as f:
        json.dump(res, f, ensure_ascii=False, indent=2)
    print(f"\n=== {res['summary']['pass']}/{res['summary']['checks']} PASS ===")
    sys.exit(0 if res["summary"]["fail"] == 0 else 1)

if __name__ == "__main__":
    asyncio.run(main())
