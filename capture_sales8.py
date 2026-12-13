#!/usr/bin/env python3
"""영업 5축 8대 카탈로그 — 라이브 화면 캡처(깨끗한 컷) 1440·390.

검증 데이터는 캡처 뒤 모두 삭제한다.
"""
import json, os, urllib.parse, urllib.request, urllib.error
from playwright.sync_api import sync_playwright

BASE = "https://cloud.aidodo.kr"
API = "https://api.aidodo.kr"
SUPA = "https://gpuqbakwiktozqaidzck.supabase.co"
KEY = os.environ["PLATFORM_ADMIN_KEY"]
SR = os.environ["SUPABASE_SERVICE_ROLE_KEY"]
CHROME = "/workspace/tools/chrome-headless-shell-linux64/chrome-headless-shell"
OUT = "/workspace/work/kr-ax-cloud/screenshots/sales8"
C1 = "QA 화면캡처 (검증용)"
C2 = "QA 승인선 캡처 (검증용)"
os.makedirs(OUT, exist_ok=True)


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
        return e.code, (json.loads(e.read().decode() or "null"))


def adm(m, p, b=None):
    return http(m, API + p, b, {"X-Admin-Key": KEY})


def cleanup():
    for c in (C1, C2):
        st, _ = http("DELETE", SUPA + "/rest/v1/sales_opportunities?company_name=eq." + urllib.parse.quote(c),
                     None, {"apikey": SR, "Authorization": "Bearer " + SR})
        print("cleanup", c, st)


cleanup()
st, o1 = adm("POST", "/v1/platform/sales/opportunities", {
    "company_name": C1, "title": "나트랑 체험존 24시간 CS 위탁 (화면)", "sales_category": "bpo.aidodo.kr · AI BPO",
    "target_market": "VN", "owner": "임진표", "due_date": "2026-12-31",
    "requirement": "예약·문의를 24시간 받아야 합니다. 야간·주말 포함 월 800건 규모, 응답 4시간 이내, 예약 확정은 사장님 승인으로 합니다.",
})
st, d1 = adm("POST", f"/v1/platform/sales/opportunities/{o1['opportunity']['id']}/draft", {"product_codes": ["BPO-CS"], "months": 3, "apply": True})
print("draft1", st, d1["assess"]["score"], d1["assess"]["verdict_label"], d1["quote"]["quote_no"])

st, o2 = adm("POST", "/v1/platform/sales/opportunities", {
    "company_name": C2, "title": "K-뷰티 독점 유통 견적 (화면)", "sales_category": "b2b.aidodo.kr · B2B 무역·소싱", "target_market": "US_WEST",
})
st, q2 = adm("POST", "/v1/platform/sales/quotes", {
    "opp_id": o2["opportunity"]["id"],
    "items": [{"name": "K-뷰티 독점 유통 성사 수수료 (1.2억 × 6%)", "qty": 1, "unit_price": 7_200_000}],
    "labor_cost": 2_500_000, "target_margin": 0.25,
    "note": "독점 유통 조건과 NDA 포함 — 대표 확인 필요",
})
print("quote2", st, q2["quote"]["approval_tier"])

st, link = http("POST", SUPA + "/auth/v1/admin/generate_link",
                {"type": "magiclink", "email": "bitcard1@gmail.com", "redirect_to": BASE + "/account/"},
                {"apikey": SR, "Authorization": "Bearer " + SR})

with sync_playwright() as p:
    b = p.chromium.launch(executable_path=CHROME)
    ctx = b.new_context(viewport={"width": 1440, "height": 1000})
    pg = ctx.new_page()
    errs = []
    pg.on("console", lambda m: errs.append(m.text[:160]) if m.type == "error" else None)
    pg.on("pageerror", lambda e: errs.append("pageerror:" + str(e)[:160]))
    pg.goto(link["action_link"], wait_until="domcontentloaded", timeout=90000)
    pg.wait_for_url("**cloud.aidodo.kr/**", timeout=60000)
    pg.wait_for_timeout(2000)
    pg.goto(BASE + "/admin/", wait_until="domcontentloaded", timeout=60000)
    pg.wait_for_selector("#app:not(.hidden)", timeout=30000)
    pg.click('[data-view="sales"].nav-btn')
    pg.wait_for_selector("#axCatalogList table", timeout=45000)
    pg.wait_for_timeout(1200)
    pg.screenshot(path=os.path.join(OUT, "sales8-top-1440.png"))
    pg.locator("#axCatalogPanel").screenshot(path=os.path.join(OUT, "sales8-catalog-panel-1440.png"))

    pg.click('tr[data-opp]:has-text("%s")' % C1)
    pg.wait_for_selector("#axDetail #axCompany", timeout=30000)
    pg.wait_for_timeout(1200)
    pg.locator("#axDetailPanel").screenshot(path=os.path.join(OUT, "sales8-detail-1440.png"))

    pg.click('[data-ax="ai-draft"]')
    pg.wait_for_selector("#axDraftGo", timeout=20000)
    pg.wait_for_timeout(400)
    pg.locator(".modal").screenshot(path=os.path.join(OUT, "sales8-draftmodal-1440.png"))
    pg.click(".modal-foot [data-close]")

    # 승인선 2단계 (대표 최종 승인 필수)
    pg.click('tr[data-opp]:has-text("%s")' % C2)
    pg.wait_for_function("() => document.querySelector('#axCompany') && document.querySelector('#axCompany').textContent.includes(%s)" % json.dumps(C2), timeout=20000)
    pg.wait_for_timeout(1200)
    pg.locator("#axDetailPanel").screenshot(path=os.path.join(OUT, "sales8-owner-detail-1440.png"))
    for _ in range(5):
        try:
            pg.click('[data-ax="approve-quote"]', timeout=6000)
            break
        except Exception:
            pg.wait_for_timeout(700)
    pg.wait_for_selector("#aqOwner", timeout=20000)
    pg.wait_for_timeout(300)
    pg.locator(".modal").screenshot(path=os.path.join(OUT, "sales8-approve-owner-1440.png"))
    pg.click("#aqGo")
    pg.wait_for_timeout(600)
    toast_txt = pg.inner_text("#toast") if pg.query_selector("#toast") else ""
    print("toast without owner:", toast_txt)
    pg.click(".modal-foot [data-close]")

    state = ctx.storage_state()
    m = b.new_context(viewport={"width": 390, "height": 844}, storage_state=state)
    mp = m.new_page()
    mp.on("console", lambda x: errs.append("m:" + x.text[:160]) if x.type == "error" else None)
    mp.goto(BASE + "/admin/", wait_until="domcontentloaded", timeout=60000)
    mp.wait_for_selector("#app:not(.hidden)", timeout=40000)
    mp.click('[data-view="sales"].nav-btn')
    mp.wait_for_selector("#axCatalogList table", timeout=45000)
    mp.wait_for_timeout(1000)
    mp.screenshot(path=os.path.join(OUT, "sales8-top-390.png"))
    mp.locator("#axCatalogPanel").screenshot(path=os.path.join(OUT, "sales8-catalog-panel-390.png"))
    mp.click('tr[data-opp]:has-text("%s")' % C1)
    mp.wait_for_selector("#axDetail #axCompany", timeout=30000)
    mp.wait_for_timeout(1000)
    mp.locator("#axDetailPanel").screenshot(path=os.path.join(OUT, "sales8-detail-390.png"))
    mp.click('[data-ax="ai-draft"]')
    mp.wait_for_selector("#axDraftGo", timeout=20000)
    mp.wait_for_timeout(300)
    mp.locator(".modal").screenshot(path=os.path.join(OUT, "sales8-draftmodal-390.png"))
    print("overflow390", mp.evaluate("document.documentElement.scrollWidth - window.innerWidth"))
    m.close()
    ctx.close()
    b.close()

print("errors", errs[:5])
cleanup()
st, left = http("GET", SUPA + "/rest/v1/sales_opportunities?select=id&limit=5", None, {"apikey": SR, "Authorization": "Bearer " + SR})
print("rows left", left)
