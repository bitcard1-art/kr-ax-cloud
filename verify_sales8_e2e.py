#!/usr/bin/env python3
"""영업 5축 8대 카탈로그 라이브 E2E — cloud.aidodo.kr/admin/ (1440·390).

확인 항목
  1) 표준 카탈로그 32종(판매 26 · 안정화 후 6)이 화면에 뜨고, 플랫폼 칩·영업 구분 그룹이 AIDODO/KRSYS로 갈린다.
  2) ⑤ 영업기획 · 수주관리 명칭, + 신규 수주건 등록(대상 국가 포함)이 라이브 DB에 저장된다.
  3) AI 사업성·견적 초안(미리보기 → 저장)이 Gemini 402 상태에서도 점수·Go/No-Go·견적을 만든다.
  4) 승인선 2단계 — 판크 명함 1차 승인은 발행되고, 법적·금전 건은 대표 승인 없이는 409로 잠긴다.
  5) 1440·390 콘솔 에러 0 · 가로 넘침 0px.
  6) 검증으로 만든 수주건·견적·TRACE는 모두 삭제한다.
"""
import json, os, time, urllib.request, urllib.error
from playwright.sync_api import sync_playwright

BASE = "https://cloud.aidodo.kr"
API = "https://api.aidodo.kr"
SUPA = "https://gpuqbakwiktozqaidzck.supabase.co"
KEY = os.environ["PLATFORM_ADMIN_KEY"]
SR = os.environ["SUPABASE_SERVICE_ROLE_KEY"]
CHROME = "/workspace/tools/chrome-headless-shell-linux64/chrome-headless-shell"
OUT = "/workspace/work/kr-ax-cloud/screenshots/sales8"
os.makedirs(OUT, exist_ok=True)

C1 = "QA 8대 카탈로그 (검증용)"
C2 = "QA 승인선 (검증용)"
res, created = {}, []


def http(method, url, body=None, headers=None):
    data = None if body is None else json.dumps(body).encode()
    h = {"Content-Type": "application/json"}
    h.update(headers or {})
    req = urllib.request.Request(url, data=data, headers=h, method=method)
    try:
        with urllib.request.urlopen(req, timeout=40) as r:
            txt = r.read().decode()
            return r.status, (json.loads(txt) if txt else None)
    except urllib.error.HTTPError as e:
        txt = e.read().decode()
        return e.code, (json.loads(txt) if txt else None)


def adm(method, path, body=None):
    return http(method, API + path, body, {"X-Admin-Key": KEY})


def sb(method, path, body=None, extra=None):
    h = {"apikey": SR, "Authorization": "Bearer " + SR, "Prefer": "return=representation"}
    h.update(extra or {})
    return http(method, SUPA + "/rest/v1/" + path, body, h)


def click_retry(pg, sel, tries=6, timeout=6000):
    """비동기 재렌더가 클릭 직전에 노드를 갈아치우는 경우가 있어, 짧게 여러 번 시도한다."""
    last = None
    for _ in range(tries):
        try:
            pg.click(sel, timeout=timeout)
            return True
        except Exception as e:  # noqa: BLE001
            last = e
            pg.wait_for_timeout(800)
    raise last


def save():
    open(os.path.join(OUT, "report.json"), "w").write(json.dumps(res, ensure_ascii=False, indent=2))


def cleanup():
    for c in (C1, C2):
        q = "sales_opportunities?company_name=eq." + urllib.parse.quote(c)
        st, rows = sb("DELETE", q)
        print("cleanup", c, st)


import atexit  # noqa: E402
import urllib.parse  # noqa: E402

atexit.register(cleanup)
cleanup()

# 기준선: 카탈로그 API
st, cat = adm("GET", "/v1/platform/sales/catalog")
res["catalog_api"] = {"status": st, "total": cat["counts"]["total"], "active": cat["counts"]["active"], "deferred": cat["counts"]["deferred"], "groups": [g["label"] for g in cat["groups"]]}

# 관리자 SSO 매직링크
st, link = http(
    "POST",
    SUPA + "/auth/v1/admin/generate_link",
    {"type": "magiclink", "email": "bitcard1@gmail.com", "redirect_to": BASE + "/account/"},
    {"apikey": SR, "Authorization": "Bearer " + SR},
)
action_link = (link or {}).get("action_link")
assert action_link, f"magic link failed: {st} {link}"

with sync_playwright() as p:
    b = p.chromium.launch(executable_path=CHROME)
    ctx = b.new_context(viewport={"width": 1440, "height": 900}, device_scale_factor=1)
    pg = ctx.new_page()
    errs = []
    pg.on("console", lambda m: errs.append(f"{m.type}: {m.text[:200]}") if m.type == "error" else None)
    pg.on("pageerror", lambda e: errs.append("pageerror: " + str(e)[:200]))

    pg.goto(action_link, wait_until="domcontentloaded", timeout=90000)
    pg.wait_for_url("**cloud.aidodo.kr/**", timeout=60000)
    pg.wait_for_timeout(2500)
    pg.goto(BASE + "/admin/", wait_until="domcontentloaded", timeout=60000)
    mode = "sso"
    try:
        pg.wait_for_selector("#app:not(.hidden)", timeout=25000)
    except Exception:
        mode = "key"
        pg.fill("#keyInput", KEY)
        pg.click("#loginForm button[type=submit]")
        pg.wait_for_selector("#app:not(.hidden)", timeout=25000)
    res["login_mode"] = mode

    pg.click('[data-view="sales"].nav-btn')
    pg.wait_for_selector("#axCatalogList table", timeout=45000)
    pg.wait_for_timeout(1500)
    res["catalog_count_text"] = pg.inner_text("#axCatalogCount")
    res["catalog_rows"] = pg.eval_on_selector_all("#axCatalogList tbody tr", "els => els.length")
    res["category_groups"] = pg.eval_on_selector_all("#axCatFilter optgroup", "els => els.map(e => e.label)")
    res["five_axis_label"] = pg.eval_on_selector_all("#view-sales h3", "els => els.map(e => e.innerText.split('\\n')[0])")[:4]
    res["gate_chip_count"] = pg.eval_on_selector_all("#axGateChips .chip", "els => els.length")
    res["errors_catalog"] = list(errs)
    errs.clear()
    pg.screenshot(path=os.path.join(OUT, "sales8-catalog-1440.png"), full_page=True)
    res["overflow_1440"] = pg.evaluate("document.documentElement.scrollWidth - window.innerWidth")

    # 신규 수주건 등록 (UI)
    pg.click("#axNewOpp")
    pg.wait_for_selector("#noSave", timeout=15000)
    pg.fill("#noCompany", C1)
    pg.select_option("#noCategory", "bpo.aidodo.kr · AI BPO")
    pg.select_option("#noMarket", "VN")
    pg.fill("#noTitle", "나트랑 체험존 24시간 CS 위탁 (검증)")
    pg.fill("#noReq", "예약·문의를 24시간 받아야 합니다. 야간·주말 포함 월 800건 규모, 응답 4시간 이내, 예약 확정은 사장님 승인으로 합니다.")
    pg.click("#noSave")
    pg.wait_for_selector("#axDetail #axCompany", timeout=45000)
    pg.wait_for_timeout(1200)
    res["created_company"] = pg.inner_text("#axCompany")
    res["created_category"] = pg.eval_on_selector("#axCategory", "el => el.value")
    res["created_market"] = pg.eval_on_selector("#axMarket", "el => el.value")
    res["errors_create"] = list(errs)
    errs.clear()

    st, rows = adm("GET", "/v1/platform/sales/opportunities?q=" + urllib.parse.quote("QA 8대 카탈로그"))
    opp1 = next(o for o in rows["opportunities"] if o["company_name"] == C1)
    created.append(opp1["id"])
    res["opp1"] = {"code": opp1["opp_code"], "category": opp1["sales_category"], "market": opp1.get("target_market"), "gate": opp1["send_gate"]["status"]}

    # AI 초안 — 미리보기 → 저장
    pg.click('[data-ax="ai-draft"]')
    pg.wait_for_selector("#axDraftGo", timeout=20000)
    pg.check('#axPickBox input[value="BPO-CS"]')
    pg.fill("#axDraftMonths", "3")
    pg.click("#axDraftGo")
    pg.wait_for_selector("#axDraftOut .score-num", timeout=45000)
    pg.wait_for_timeout(400)
    res["draft_score"] = pg.inner_text("#axDraftOut .score-num")
    txt = pg.inner_text("#axDraftOut")
    res["draft_verdict"] = "Go" if "추진(Go)" in txt else ("조건부" if "보완 후 추진" in txt else "기타")
    res["draft_items_ok"] = "24시간 고객 CS 위탁" in txt and "3,000,000" in txt
    res["draft_approval"] = "판크 명함 AI 1차 승인" in txt
    pg.screenshot(path=os.path.join(OUT, "sales8-draft-1440.png"), full_page=True)
    res["errors_draft"] = list(errs)
    errs.clear()
    pg.click("#axDraftApply")
    pg.wait_for_timeout(2500)
    save()
    # 저장 뒤에는 그 건을 다시 열어 최신 견적·승인 버튼을 확인한다.
    pg.click('tr[data-opp]:has-text("%s")' % C1)
    pg.wait_for_function("() => document.querySelector('#axCompany') && document.querySelector('#axCompany').textContent.includes(%s)" % json.dumps(C1), timeout=20000)
    pg.wait_for_timeout(1200)
    try:
        pg.wait_for_function("() => { const b=document.querySelector('#axDetail .panel-head .badge'); return b && b.textContent.trim()==='견적산출'; }", timeout=20000)
        res["stage_after_apply"] = "견적산출"
    except Exception:
        res["stage_after_apply"] = pg.eval_on_selector("#axDetail .panel-head .badge", "el => el.textContent.trim()")
    st, qs = adm("GET", "/v1/platform/sales/quotes?opp_id=" + opp1["id"])
    q1 = qs["quotes"][0]
    res["quote1"] = {"no": q1["quote_no"], "supply": q1["supply_price"], "tier": q1.get("approval_tier"), "panc": q1.get("panc_ref")}
    pg.screenshot(path=os.path.join(OUT, "sales8-detail-1440.png"), full_page=True)

    # 판크 명함 1차 승인
    pg.wait_for_selector('[data-ax="approve-quote"]', timeout=30000)
    click_retry(pg, '[data-ax="approve-quote"]')
    pg.wait_for_selector("#aqGo", timeout=20000)
    res["owner_box_on_panc"] = pg.eval_on_selector_all("#aqOwner", "els => els.length")
    pg.click("#aqGo")
    pg.wait_for_timeout(2500)
    st, q = adm("GET", "/v1/platform/sales/quotes/" + q1["id"])
    res["panc_approved"] = {"status": q["quote"]["status"], "tier": q["quote"]["approval_tier"], "owner_by": q["quote"]["owner_approved_by"]}
    res["errors_approve"] = list(errs)
    errs.clear()
    save()

    # ── 승인선 2단계 — 법적·금전 건은 대표 승인 없이 잠김 ──
    st, opp2 = adm("POST", "/v1/platform/sales/opportunities", {
        "company_name": C2, "title": "독점 유통 견적 (검증)", "sales_category": "b2b.aidodo.kr · B2B 무역·소싱", "target_market": "US_WEST",
    })
    created.append(opp2["opportunity"]["id"])
    st, q2 = adm("POST", "/v1/platform/sales/quotes", {
        "opp_id": opp2["opportunity"]["id"],
        "items": [{"name": "K-뷰티 독점 유통 수수료", "qty": 1, "unit_price": 7_200_000}],
        "labor_cost": 2_500_000,
        "target_margin": 0.25,
        "note": "독점 유통 조건과 NDA 포함 — 대표 확인 필요",
    })
    res["quote2_tier"] = q2["quote"]["approval_tier"]
    res["quote2_flags"] = q2["quote"]["approval_flags"]
    blocked = adm("POST", "/v1/platform/sales/quotes/" + q2["quote"]["id"] + "/approve", {"note": "일반 승인 시도"})
    res["owner_guard"] = {"status": blocked[0], "error": (blocked[1] or {}).get("error")}

    pg.reload(wait_until="domcontentloaded")
    pg.wait_for_selector("#app:not(.hidden)", timeout=40000)
    pg.click('[data-view="sales"].nav-btn')
    pg.wait_for_selector("#axCatalogList table", timeout=45000)
    pg.wait_for_timeout(800)
    pg.click('tr[data-opp]:has-text("%s")' % C2)
    pg.wait_for_selector("#axDetail #axCompany", timeout=30000)
    pg.wait_for_timeout(1000)
    res["owner_badge_visible"] = "진짜 이영도 최종 승인 필수" in pg.inner_text("#axDetail")
    click_retry(pg, '[data-ax="approve-quote"]')
    pg.wait_for_selector("#aqOwner", timeout=20000)
    res["owner_checkbox_present"] = 1
    res["modal_owner_text"] = "대표 최종 승인" in pg.inner_text(".modal-body")
    pg.screenshot(path=os.path.join(OUT, "sales8-owner-1440.png"), full_page=True)
    # 체크 없이 발행 시도 → 막힘(토스트)
    pg.click("#aqGo")
    pg.wait_for_timeout(900)
    res["owner_blocked_ui"] = "대표 최종 승인" in pg.inner_text("#toastBox") if pg.query_selector("#toastBox") else None
    pg.check("#aqOwner")
    pg.fill("#aqNote", "대표 확인 — 독점 조건 승인 (검증)")
    pg.click("#aqGo")
    pg.wait_for_timeout(2500)
    st, q = adm("GET", "/v1/platform/sales/quotes/" + q2["quote"]["id"])
    res["owner_approved"] = {"status": q["quote"]["status"], "tier": q["quote"]["approval_tier"], "owner_by": q["quote"]["owner_approved_by"]}
    res["errors_owner_flow"] = [e for e in errs if "409" not in e][:5]
    errs.clear()
    res["overflow_1440_detail"] = pg.evaluate("document.documentElement.scrollWidth - window.innerWidth")

    # ── 390px ──
    state = ctx.storage_state()
    m1 = b.new_context(viewport={"width": 390, "height": 844}, storage_state=state)
    mp = m1.new_page()
    merrs = []
    mp.on("console", lambda x: merrs.append(f"{x.type}: {x.text[:160]}") if x.type == "error" else None)
    mp.on("pageerror", lambda e: merrs.append("pageerror: " + str(e)[:160]))
    mp.goto(BASE + "/admin/", wait_until="domcontentloaded", timeout=60000)
    mp.wait_for_selector("#app:not(.hidden)", timeout=40000)
    mp.click('[data-view="sales"].nav-btn')
    mp.wait_for_selector("#axCatalogList table", timeout=45000)
    mp.wait_for_timeout(1200)
    mp.screenshot(path=os.path.join(OUT, "sales8-catalog-390.png"), full_page=True)
    res["overflow_390_catalog"] = mp.evaluate("document.documentElement.scrollWidth - window.innerWidth")
    mp.click('tr[data-opp]')
    mp.wait_for_selector("#axDetail #axCompany", timeout=30000)
    mp.wait_for_timeout(900)
    mp.click('[data-ax="ai-draft"]')
    mp.wait_for_selector("#axDraftGo", timeout=20000)
    mp.check('#axPickBox input[value="BPO-CS"]')
    mp.click("#axDraftGo")
    mp.wait_for_selector("#axDraftOut .score-num", timeout=45000)
    mp.wait_for_timeout(400)
    res["mobile_draft_score"] = mp.inner_text("#axDraftOut .score-num")
    mp.screenshot(path=os.path.join(OUT, "sales8-draft-390.png"), full_page=True)
    res["overflow_390_draft"] = mp.evaluate("document.documentElement.scrollWidth - window.innerWidth")
    res["errors_390"] = list(merrs)
    m1.close()
    ctx.close()
    b.close()

# ── 정리 ─────────────────────────────────────────
for oid in created:
    st, _ = sb("DELETE", "sales_opportunities?id=eq." + oid)
    print("deleted opp", oid, st)
st, left = sb("GET", "sales_opportunities?select=id,opp_code&company_name=in.(%s,%s)" % (urllib.parse.quote(C1), urllib.parse.quote(C2)))
res["leftover_rows"] = len(left or [])
st, allrows = sb("GET", "sales_opportunities?select=id&limit=5")
res["db_opportunities_total"] = len(allrows or [])

open(os.path.join(OUT, "report.json"), "w").write(json.dumps(res, ensure_ascii=False, indent=2))
print(json.dumps(res, ensure_ascii=False, indent=2))
