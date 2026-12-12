#!/usr/bin/env python3
"""영업 5축 라이브 E2E — 관리자 SSO → 문의 승격 → 사업성/원가 → 견적 · PPR 승인 발행 → 고객사 포털 확인·수락 → TRACE.

검증 후 테스트 데이터(테넌트·기회·견적·티켓·TRACE)는 전부 정리한다.
"""
import json, os, time, urllib.request, urllib.error
from playwright.sync_api import sync_playwright

BASE = "https://cloud.aidodo.kr"
API = "https://api.aidodo.kr"
SUPA = "https://gpuqbakwiktozqaidzck.supabase.co"
ADMIN_KEY = os.environ["PLATFORM_ADMIN_KEY"]
SR = os.environ["SUPABASE_SERVICE_ROLE_KEY"]
CHROME = "/workspace/tools/chrome-headless-shell-linux64/chrome-headless-shell"
OUT = "/workspace/work/kr-ax-cloud/screenshots/sales5"
SLUG = "sales-qa-1213"
os.makedirs(OUT, exist_ok=True)
report = {}
res = {}


def http(method, url, body=None, headers=None, raw=False):
    data = None if body is None else json.dumps(body).encode()
    h = {"Content-Type": "application/json"}
    h.update(headers or {})
    req = urllib.request.Request(url, data=data, headers=h, method=method)
    try:
        with urllib.request.urlopen(req, timeout=40) as r:
            txt = r.read().decode()
            return r.status, (txt if raw else (json.loads(txt) if txt else None))
    except urllib.error.HTTPError as e:
        txt = e.read().decode()
        return e.code, (txt if raw else (json.loads(txt) if txt else None))


def adm(method, path, body=None):
    return http(method, API + path, body, {"X-Admin-Key": ADMIN_KEY})


def sb(method, path, body=None, prefer=None):
    h = {"apikey": SR, "Authorization": "Bearer " + SR}
    if prefer:
        h["Prefer"] = prefer
    return http(method, SUPA + "/rest/v1/" + path, body, h)


def wait(fn, timeout=25, interval=0.6):
    end = time.time() + timeout
    last = None
    while time.time() < end:
        last = fn()
        if last:
            return last
        time.sleep(interval)
    return last



def click_nav(page, view, ready, tries=4):
    """뷰 전환 클릭 — 앱 부팅 직후 switchView 가 덮어쓰는 경우가 있어 보일 때까지 재시도한다."""
    for _ in range(tries):
        page.click(f'[data-view="{view}"].nav-btn')
        try:
            page.wait_for_selector(ready, timeout=6000)
            return True
        except Exception:
            page.wait_for_timeout(1200)
    page.wait_for_selector(ready, timeout=15000)
    return True


# ── 0. 테스트 테넌트 ────────────────────────────────
st, tenants = adm("GET", "/v1/platform/tenants?limit=200")
existing = [t for t in (tenants or {}).get("tenants", []) if t["slug"] == SLUG]
if existing:
    tenant_id = existing[0]["id"]
else:
    st, created = adm("POST", "/v1/platform/tenants", {"slug": SLUG, "name": "영업 5축 QA (검증용)", "region": "KR", "plan": "cloud_pro"})
    tenant_id = created["tenant"]["id"]
report["tenant"] = {"slug": SLUG, "id": tenant_id}

st, inquiries = adm("GET", "/v1/platform/inquiries?limit=5")
inquiry = (inquiries or {}).get("inquiries", [])[0]
report["inquiry"] = {"id": inquiry["id"], "company": inquiry.get("company")}

# ── 0-1. 관리자 SSO 매직링크 ─────────────────────────
st, link = http(
    "POST",
    SUPA + "/auth/v1/admin/generate_link",
    {"type": "magiclink", "email": "bitcard1@gmail.com", "redirect_to": BASE + "/account/"},
    {"apikey": SR, "Authorization": "Bearer " + SR},
)
action_link = (link or {}).get("action_link")
report["magic_link_status"] = st
assert action_link, f"magic link failed: {st} {link}"

with sync_playwright() as p:
    b = p.chromium.launch(executable_path=CHROME)
    ctx = b.new_context(viewport={"width": 1440, "height": 900}, device_scale_factor=1)
    pg = ctx.new_page()
    errs = []
    pg.on("console", lambda m: errs.append(f"{m.type}: {m.text[:180]}") if m.type == "error" else None)
    pg.on("pageerror", lambda e: errs.append("pageerror: " + str(e)[:180]))

    # SSO 로그인
    pg.goto(action_link, wait_until="domcontentloaded", timeout=90000)
    pg.wait_for_url("**cloud.aidodo.kr/**", timeout=60000)
    pg.wait_for_timeout(2500)
    res["after_login_url"] = pg.url
    pg.goto(BASE + "/admin/", wait_until="domcontentloaded", timeout=60000)
    mode = "sso"
    try:
        pg.wait_for_selector("#app:not(.hidden)", timeout=25000)
    except Exception:
        mode = "key"
        pg.wait_for_selector("#keyInput", timeout=15000)
        pg.fill("#keyInput", ADMIN_KEY)
        pg.click("#loginForm button[type=submit]")
        pg.wait_for_selector("#app:not(.hidden)", timeout=25000)
    res["admin_login_mode"] = mode
    res["admin_errors_login"] = list(errs)
    errs.clear()

    # 문의 접수 → 영업기회로 등록
    pg.wait_for_function("() => document.querySelector('#stInq') && document.querySelector('#stInq').textContent.trim() !== '—'", timeout=40000)
    click_nav(pg, "inquiries", "#inqList [data-promote]")
    pg.click("#inqList [data-promote]")
    pg.wait_for_selector("#axDetail #axCompany", timeout=45000)
    opp_code = pg.inner_text("#axDetail .mono")
    res["promoted_opp_code"] = opp_code
    res["admin_errors_promote"] = list(errs)
    errs.clear()

    # 사업성 입력 + 고객사 연결
    pg.select_option("#axTenant", value=tenant_id)
    pg.select_option("#axBid", index=1)  # 추진
    pg.fill("#axScore", "82")
    pg.fill("#axSupply", "60000000")
    pg.fill("#axCost", "42000000")
    pg.select_option("#axMode", label="혼합")
    pg.fill("#axOwner", "임진표")
    pg.fill("#axDue", "2026-12-31")
    pg.fill("#axNotes", "공공 AX 연동 — 첫 2주 연동 10인일 중 4인일만 가용, 6인일은 협력사 배정(혼합 수행)")
    pg.click('[data-ax="save-opp"]')
    opp_row = next(
        (o for o in adm("GET", "/v1/platform/sales/opportunities?q=" + opp_code)[1]["opportunities"]),
        None,
    )
    assert opp_row, "opportunity not found after save"
    opp_id = opp_row["id"]
    o = wait(lambda: (lambda r: r if (r["tenant_id"] == tenant_id and r["bid_score"] == 82) else None)(
        adm("GET", "/v1/platform/sales/opportunities/" + opp_id)[1]["opportunity"]), timeout=20)
    assert o, "tenant link / 사업성 저장이 반영되지 않았습니다"
    res["after_save"] = {"stage": o["stage"], "bid_score": o["bid_score"], "execution_mode": o["execution_mode"], "tenant_linked": True}
    # 저장 후 화면이 다시 그려질 때까지 기다린다 — 안 그러면 곧이어 입력한 견적 폼이 덮어써진다.
    pg.wait_for_function(
        "() => { const t=document.querySelector('#axTenant'), sc=document.querySelector('#axScore');"
        " return !!(t && t.value === %s && sc && sc.value === '82'); }" % json.dumps(tenant_id),
        timeout=20000,
    )

    # 견적 초안 — 품목 1,200만 · 원가 1,600만 (기준가 ≈ 2,025만) → 하한 미달 시나리오
    pg.fill("#axItemLines", "지방세 ARS v2.3 갱신 12개월|1|12000000")
    pg.fill("#axLabor", "12000000")
    pg.fill("#axOutsource", "3000000")
    pg.fill("#axDirect", "1000000")
    pg.fill("#axComm", "3")
    pg.fill("#axMargin", "18")
    pg.fill("#axValid", "2026-12-31")
    gaps = {k: pg.input_value(k) for k in ["#axItemLines", "#axLabor", "#axOutsource", "#axDirect", "#axComm", "#axMargin"]}
    assert gaps["#axLabor"] == "12000000" and gaps["#axOutsource"] == "3000000" and gaps["#axItemLines"].strip(), "견적 폼 입력이 비었습니다: %s" % gaps
    pg.click('[data-ax="calc"]')
    pg.wait_for_timeout(400)
    res["preview"] = pg.inner_text("#axPreview")
    pg.click('[data-ax="save-quote"]')
    pg.wait_for_selector('[data-ax="approve-quote"]', timeout=30000)
    quotes = adm("GET", "/v1/platform/sales/quotes?opp_id=" + opp_id)[1]["quotes"]
    q = quotes[0]
    res["quote"] = {"no": q["quote_no"], "status": q["status"], "base": q["base_price"], "supply": q["supply_price"], "profit": q["expected_profit"], "margin": q["margin_rate"]}
    assert q["status"] == "draft"

    # PPR 승인 — 하한 미달이면 사유 필수
    pg.click('[data-ax="approve-quote"]')
    pg.wait_for_selector("#aqGo", timeout=15000)
    pg.click("#aqGo")
    pg.wait_for_timeout(900)
    still = adm("GET", "/v1/platform/sales/quotes/" + q["id"])[1]["quote"]
    res["approve_without_note_blocked"] = still["status"] == "draft"
    pg.fill("#aqNote", "전략 실증 — 12개월 운영 후 유료 전환 조건, 대표 승인")
    pg.click("#aqGo")
    pg.wait_for_timeout(1500)
    approved = wait(lambda: (lambda r: r if r["status"] == "approved" else None)(adm("GET", "/v1/platform/sales/quotes/" + q["id"])[1]["quote"]))
    res["approved"] = bool(approved)
    res["approved_by"] = (approved or {}).get("approved_by")
    res["admin_errors_flow"] = list(errs)
    errs.clear()

    pg.wait_for_timeout(600)
    pg.screenshot(path=os.path.join(OUT, "admin-sales5-1440.png"), full_page=True)
    res["admin_overflow_1440"] = pg.evaluate("document.documentElement.scrollWidth - window.innerWidth")

    # ── 고객사 포털 (관리자 미리보기) ────────────────
    pg.goto(BASE + "/portal/", wait_until="domcontentloaded", timeout=60000)
    pg.wait_for_selector("#adminTenantSelect", timeout=40000)
    pg.select_option("#adminTenantSelect", SLUG)
    pg.click("#adminOpenBtn")
    pg.wait_for_selector("#app:not(.hidden)", timeout=40000)
    click_nav(pg, "sales", "#view-sales:not(.hidden)")
    pg.wait_for_timeout(1200)
    errs.clear()

    res["portal_funnel"] = pg.inner_text("#salesFunnel").replace("\n", " | ")
    res["portal_quote_note"] = pg.inner_text("#salesQuoteNote")
    body_text = pg.inner_text("#view-sales")
    leak_markers = ["기준가", "원가", "이익률", "44936708", "20253164", "16000000", "expected_profit", "base_price"]
    res["portal_leaks_in_text"] = [m for m in leak_markers if m in body_text]
    # API 응답 키 검사 (페이지 컨텍스트에서 호출)
    api_keys = pg.evaluate(
        """async () => {
            const r = await fetch('https://api.aidodo.kr/v1/portal/sales/quotes', {credentials:'include', cache:'no-store', headers:{'X-Portal-Tenant': sessionStorage.getItem('krx.portal.tenant')||''}});
            const d = await r.json();
            const q = (d.quotes||[])[0] || {};
            return Object.keys(q).sort();
        }"""
    )
    res["portal_quote_keys"] = api_keys
    forbidden = {"base_price", "cost_total", "expected_profit", "margin_rate", "labor_cost", "outsourcing_cost", "direct_cost", "commission_rate", "target_margin"}
    res["portal_forbidden_keys"] = sorted(forbidden & set(api_keys))

    pg.screenshot(path=os.path.join(OUT, "portal-sales5-1440.png"), full_page=True)

    # 수락
    pg.click("[data-accept]")
    pg.wait_for_selector("#svGo", timeout=15000)
    pg.click("#svGo")
    pg.wait_for_timeout(2200)
    accepted = wait(lambda: (lambda r: r if r["status"] == "accepted" else None)(adm("GET", "/v1/platform/sales/quotes/" + q["id"])[1]["quote"]))
    res["accepted"] = bool(accepted)
    res["portal_trace_text"] = pg.inner_text("#salesTraceRows").replace("\n", " | ")[:400]
    res["portal_errors"] = list(errs)
    errs.clear()
    pg.screenshot(path=os.path.join(OUT, "portal-sales5-accepted-1440.png"), full_page=True)
    res["portal_overflow_1440"] = pg.evaluate("document.documentElement.scrollWidth - window.innerWidth")

    # ── 390px ───────────────────────────────────────
    state = ctx.storage_state()

    m1 = b.new_context(viewport={"width": 390, "height": 844}, storage_state=state)
    m1.add_init_script("sessionStorage.setItem('krx.admin.key', %s);" % json.dumps(ADMIN_KEY))
    mp = m1.new_page()
    merrs = []
    mp.on("console", lambda x: merrs.append(f"{x.type}: {x.text[:150]}") if x.type == "error" else None)
    mp.on("pageerror", lambda e: merrs.append("pageerror: " + str(e)[:150]))
    mp.goto(BASE + "/admin/", wait_until="domcontentloaded", timeout=60000)
    mp.wait_for_selector("#app:not(.hidden)", timeout=30000)
    click_nav(mp, "sales", "#axOppList tr[data-opp]")
    mp.click("#axOppList tr[data-opp]")
    mp.wait_for_selector("#axDetail #axCompany", timeout=30000)
    mp.wait_for_timeout(900)
    mp.screenshot(path=os.path.join(OUT, "admin-sales5-390.png"), full_page=True)
    res["admin_overflow_390"] = mp.evaluate("document.documentElement.scrollWidth - window.innerWidth")
    res["admin_errors_390"] = list(merrs)
    m1.close()

    m2 = b.new_context(viewport={"width": 390, "height": 844}, storage_state=state)
    mp2 = m2.new_page()
    perrs = []
    mp2.on("console", lambda x: perrs.append(f"{x.type}: {x.text[:150]}") if x.type == "error" else None)
    mp2.on("pageerror", lambda e: perrs.append("pageerror: " + str(e)[:150]))
    mp2.goto(BASE + "/portal/", wait_until="domcontentloaded", timeout=60000)
    mp2.wait_for_selector("#adminTenantSelect", timeout=40000)
    mp2.select_option("#adminTenantSelect", SLUG)
    mp2.click("#adminOpenBtn")
    mp2.wait_for_selector("#app:not(.hidden)", timeout=40000)
    click_nav(mp2, "sales", "#view-sales:not(.hidden)")
    mp2.wait_for_timeout(900)
    mp2.screenshot(path=os.path.join(OUT, "portal-sales5-390.png"), full_page=True)
    res["portal_overflow_390"] = mp2.evaluate("document.documentElement.scrollWidth - window.innerWidth")
    res["portal_errors_390"] = list(perrs)
    m2.close()

    ctx.close()
    b.close()

report["run"] = res
print(json.dumps(report, ensure_ascii=False, indent=2))
open(os.path.join(OUT, "report.json"), "w").write(json.dumps(report, ensure_ascii=False, indent=2))
