#!/usr/bin/env python3
"""'기본은 심플하게, 필요할 때만 연결' · 테스트 데이터 필터 · SSO 쿠키 자동 진입 로컬 QA (API 고정).

검사:
 A. ?site=b2b 로 들어오면 B2B 전용 MY 만 보이고(다른 서비스 탭·허브·dash-head 숨김), 상단 전환 바의
    [전체 서비스 MY 보기 →] 버튼으로만 통합 MY(?all=1)로 전환된다.
 B. ?site=pro 처럼 전용 MY 가 없는 사이트 문맥에서는 통합 MY 를 보이되 복잡한 허브(바로가기 카드)는 접어 둔다.
 C. KAMF MY ④ 사전조율·협업 탭과 통합 MY 목록에서 '[테스트] VietTech…' 테스트 접수가 보이지 않는다(실제 접수는 보임).
 D. SSO 쿠키(probe authenticated)만 있고 localStorage 세션이 없으면 로그인 폼 대신 대시보드로 자동 진입한다.
"""
import json, os, functools, http.server, socketserver, threading

os.environ.setdefault("LD_LIBRARY_PATH", "/workspace/.libs/ext/usr/lib/x86_64-linux-gnu")
from playwright.sync_api import sync_playwright

ROOT = os.path.dirname(os.path.abspath(__file__))
PORT = 8138
CHROME = "/workspace/tools/chrome-headless-shell-linux64/chrome-headless-shell"
OUT = os.path.join(ROOT, "screenshots", "simple-my")
os.makedirs(OUT, exist_ok=True)
EMAIL = "qa-simple@example.com"

INQ = [
    {"id": "i1", "company": "대성정밀", "platform": "aidodo", "vertical": "Custom Manufacturing & Machining", "category": "Custom Manufacturing & Machining",
     "status": "new", "received_at": "2026-12-18T01:00:00Z", "source": "mcp-agent"},
    {"id": "i2", "company": "[테스트] VietTech Global", "platform": "aidodo", "vertical": "K-Beauty & Cosmetics", "category": "K-Beauty & Cosmetics",
     "status": "new", "received_at": "2026-12-17T01:00:00Z", "source": "mcp-b2b-rfq"},
    {"id": "i3", "company": "[테스트] VietTech Precision", "platform": "aidodo", "vertical": "Custom Manufacturing & Machining", "category": "Custom Manufacturing & Machining",
     "status": "new", "received_at": "2026-12-16T01:00:00Z", "source": "mcp-b2b-rfq"},
]

ME = {
    "ok": True,
    "user": {"id": "00000000-0000-0000-0000-00000000d1", "email": EMAIL, "email_confirmed_at": "2026-12-10T01:00:00Z", "created_at": "2026-12-10T01:00:00Z"},
    "profile": {"name": "김대표", "company": "주식회사 케이알시스", "country": "KR", "phone": "+82 10-1234-5678", "preferred_lang": "ko", "created_at": "2026-12-10T01:00:00Z"},
    "roles": ["supplier", "buyer"], "activeRole": "supplier",
    "summary": {"inquiries_total": 3, "by_status": {}, "by_platform": {"aidodo": 3}}, "inquiries": INQ,
}
PROBE = {
    "ok": True, "authenticated": True, "sessionId": "s-qa", "label": "KR AX Cloud 로그인", "platform": "aidodo",
    "createdAt": "2026-12-19T01:00:00Z", "lastUsedAt": "2026-12-19T01:00:00Z", "expiresAt": "2027-01-18T01:00:00Z",
    "user": {"id": ME["user"]["id"], "email": EMAIL, "name": "이영도", "initials": "이영", "isAdmin": False, "role": "supplier"},
    "roles": ["supplier", "buyer"], "activeRole": "supplier", "roleHome": "https://b2b.aidodo.kr/supplier/",
    "rolesDetail": [], "site": "b2b", "roleOptions": [], "canTestAllRoles": False, "testableRoles": [], "platforms": [], "isCurrent": True,
}
SUPPLIER = {"ok": True, "authenticated": True, "role": "supplier", "preview": False, "supplier": {"key": "qa", "name": "QA", "vertical": "cosmetics", "demo": True},
            "offers": [{"sku": "QA-1", "title": "크림", "moq": 100, "floorUsd": 1.5, "fobUsd": {"100": 2}, "leadTimeDays": 10, "demo": True}],
            "rfqs": [], "stats": {"offers": 1, "matchedRfqs": 0, "newRfqs": 0, "pendingQuotes": 0},
            "boundary": {"role": "supplier", "visible": ["내 제품·MOQ"], "hidden": ["다른 공급사"]}, "generatedAt": "2026-12-19T01:00:00Z"}
BUYER = {"ok": True, "authenticated": True, "role": "buyer", "preview": False, "buyer": {"email": EMAIL}, "rfqs": [], "publicOffers": [],
         "samples": [], "shipments": [], "stats": {"rfqs": 0, "quoted": 0, "samples": 0, "shipments": 0},
         "boundary": {"role": "buyer", "visible": ["내 견적 요청"], "hidden": ["공급사 내부 하한가"]}, "generatedAt": "2026-12-19T01:00:00Z"}


class Handler(http.server.SimpleHTTPRequestHandler):
    def log_message(self, *a):
        pass


def serve():
    handler = functools.partial(Handler, directory=ROOT)
    socketserver.ThreadingTCPServer.allow_reuse_address = True
    httpd = socketserver.ThreadingTCPServer(("127.0.0.1", PORT), handler)
    threading.Thread(target=httpd.serve_forever, daemon=True).start()
    return httpd


def main():
    httpd = serve()
    res = {"checks": [], "fail": [], "console_errors": [], "page_errors": []}

    def check(name, cond, detail=""):
        res["checks"].append({"name": name, "ok": bool(cond), "detail": str(detail)[:300]})
        if not cond:
            res["fail"].append(name)
        print(("PASS " if cond else "FAIL ") + name + ((" :: " + str(detail)[:200]) if detail and not cond else ""))

    with sync_playwright() as p:
        browser = p.chromium.launch(executable_path=CHROME, args=["--no-sandbox", "--disable-dev-shm-usage"])

        def new_page(mode, site="cloud", vp=None):
            """mode: token(로컬 세션 있음) | cookie(SSO 쿠키만) | guest"""
            ctx = browser.new_context(viewport=vp or {"width": 1440, "height": 900}, device_scale_factor=1)
            page = ctx.new_page()
            page.on("console", lambda m: res["console_errors"].append(m.text[:200]) if (m.type == "error" and "status of 401" not in m.text) else None)
            page.on("pageerror", lambda e: res["page_errors"].append(str(e)[:200]))

            def fulfill(route, body, status=200):
                route.fulfill(status=status, content_type="application/json", body=json.dumps(body))

            def mock(path, body, status=200):
                page.route("**" + path + "*", lambda r, q=None, _b=body, _s=status: fulfill(r, _b, _s))

            mock("/auth/v1/user", {"id": ME["user"]["id"], "email": EMAIL, "app_metadata": {"role": "customer"}})
            mock("/v1/account/config", {"supabaseUrl": "https://gpuqbakwiktozqaidzck.supabase.co",
                                        "supabaseAnonKey": "sb_publishable_qqJ_3RECSH-rzaYL_Nmh9A_0VFYF9-m",
                                        "siteUrl": "https://cloud.aidodo.kr/account/", "site": "b2b" if site == "b2b" else site,
                                        "roles": [], "roleOptions": []})
            if mode == "cookie":
                # 실제 API 처럼: /v1/account/me 는 Bearer 없으면 401 missing_token, 나머지는 쿠키 인증으로 200
                mock("/v1/account/me", {"ok": False, "error": "missing_token"}, 401)
                mock("/v1/account/session", PROBE)
            else:
                mock("/v1/account/me", ME)
                mock("/v1/account/session", {"authenticated": bool(mode == "token"), "user": {"isAdmin": False}})
            mock("/v1/account/inquiries", {"ok": True, "authenticated": True, "inquiries": INQ, "summary": ME["summary"]})
            mock("/v1/account/invoices", {"ok": True, "invoices": []})
            mock("/v1/account/settlement-accounts", {"ok": True, "count": 0, "accounts": []})
            mock("/v1/account/earnings", {"ok": True, "summary": {}, "readiness": {"account": {"registered": False}, "tax": {"registered": False}}, "events": []})
            mock("/v1/account/roles", {"ok": True, "roles": ME["roles"]})
            mock("/v1/account/sessions", {"ok": True, "sessions": []})
            mock("/v1/account/tax-profile", {"ok": True, "profile": None})
            mock("/v1/showcase/sync", {"ok": True, "entries": {"upserted": [], "deleted": []}, "profile": {"upserted": [], "deleted": []}})
            mock("/v1/delegation/actions", {"ok": True, "count": 0, "actions": []})
            mock("/v1/delegation/tokens", {"ok": True, "count": 0, "grants": []})
            mock("/v1/trade/listings", {"ok": True, "items": []})
            mock("/v1/trade/negotiations", {"ok": True, "items": []})
            mock("/v1/geo/audit", {"ok": False, "error": "no_audit"})
            mock("/v1/geo/visibility-check", {"ok": False, "error": "no_vis"})
            mock("/v1/kamf/stores", {"ok": True, "count": 0, "stores": []})
            mock("/v1/desk/b2b/supplier", SUPPLIER)
            mock("/v1/desk/b2b/buyer", BUYER)
            mock("/v1/notifications", {"ok": True, "items": []})
            if mode == "token":
                page.add_init_script(
                    "localStorage.setItem('aidodo.sso.session', JSON.stringify({access_token:'qa-token', refresh_token:'qa-refresh', expires_at: Date.now()+3600*1000, user:{id:'%s', email:'%s'}}));"
                    "localStorage.setItem('aidodo.sso.lang','ko'); localStorage.removeItem('aidodo.active.role');" % (ME["user"]["id"], EMAIL))
            else:
                page.add_init_script("localStorage.removeItem('aidodo.sso.session'); localStorage.setItem('aidodo.sso.lang','ko');")
            return ctx, page

        # ── A. ?site=b2b — 전용 MY 만 (심플) → 전환 버튼으로 통합 MY ──
        ctx, page = new_page("token", "b2b")
        page.goto(f"http://127.0.0.1:{PORT}/account/?site=b2b&stay=1", wait_until="domcontentloaded", timeout=60000)
        page.wait_for_selector("#b2bMy:not([hidden])", timeout=20000)
        page.wait_for_timeout(1400)
        check("A1 b2b 전용 MY 만 표시 · 통합 MY/대시헤드 숨김", page.locator("#b2bMy").is_visible() and not page.locator("#axMyBody").is_visible() and not page.locator(".dash-head").is_visible())
        check("A2 전환 바 · [전체 서비스 MY 보기 →] 하나", page.locator("#mySwitchBar").is_visible() and page.locator("#mySwitchBtn").inner_text().strip() == "전체 서비스 MY 보기 →", page.locator("#mySwitchBtn").inner_text())
        check("A3 전환 바 문맥 표기", "AIDODO B2B · 통합 MY" in page.locator("#msCtx").inner_text(), page.locator("#msCtx").inner_text())
        check("A4 통합 MY 가 미리 로드되지 않음(허브 숨김)", not page.locator("#linksPanel").is_visible() if page.locator("#linksPanel").count() else not page.locator("#quickLinksPanel").is_visible())
        page.screenshot(path=os.path.join(OUT, "simple-b2b-1440.png"), full_page=True)
        page.locator("#mySwitchBtn").click()
        page.wait_for_timeout(900)
        check("A5 버튼 클릭 → 통합 MY 표시 · b2b MY 숨김", page.locator("#axMyBody").is_visible() and not page.locator("#b2bMy").is_visible())
        check("A6 URL 에 all=1 · 버튼이 '← 이 사이트 MY만 보기'", "all=1" in page.url and "이 사이트 MY만 보기" in page.locator("#mySwitchBtn").inner_text(), (page.url, page.locator("#mySwitchBtn").inner_text()))
        check("A7 통합 MY 허브(바로가기 카드) 표시", page.locator("#quickLinksPanel").is_visible())
        check("A8 통합 MY 활동 패널 로드", page.locator("#actPanel").is_visible())
        page.screenshot(path=os.path.join(OUT, "simple-b2b-all-1440.png"), full_page=True)
        page.locator("#mySwitchBtn").click()
        page.wait_for_timeout(500)
        check("A9 다시 클릭 → 전용 MY 복귀 · all 제거", page.locator("#b2bMy").is_visible() and "all=1" not in page.url, page.url)
        sw = page.evaluate("() => ({sw: document.documentElement.scrollWidth, iw: innerWidth})")
        check("A10 1440 넘침 0", sw["sw"] <= sw["iw"], sw)
        ctx.close()

        # 390
        ctx, page = new_page("token", "b2b", {"width": 390, "height": 844})
        page.goto(f"http://127.0.0.1:{PORT}/account/?site=b2b&stay=1", wait_until="domcontentloaded", timeout=60000)
        page.wait_for_selector("#b2bMy:not([hidden])", timeout=20000)
        page.wait_for_timeout(1200)
        sw = page.evaluate("() => ({sw: document.documentElement.scrollWidth, iw: innerWidth})")
        check("A11 390 넘침 0 · 전환 바 보임", sw["sw"] <= sw["iw"] and page.locator("#mySwitchBtn").is_visible(), sw)
        page.screenshot(path=os.path.join(OUT, "simple-b2b-390.png"), full_page=True)
        ctx.close()

        # ── B. ?site=pro — 통합 MY 보이되 허브(바로가기)는 접힘 ─────
        ctx, page = new_page("token", "pro")
        page.goto(f"http://127.0.0.1:{PORT}/account/?site=pro&stay=1", wait_until="domcontentloaded", timeout=60000)
        page.wait_for_selector("#dashView:not(.hidden)", timeout=20000)
        page.wait_for_timeout(1300)
        check("B1 pro 문맥 → 통합 MY · 바로가기 허브 접힘(ctx-simple)", page.locator("#axMyBody").is_visible() and page.locator("#dashView.ctx-simple").count() == 1 and not page.locator("#quickLinksPanel").is_visible())
        check("B2 pro 문맥 전환 바 표시", page.locator("#mySwitchBtn").is_visible() and "AIDODO PRO" in page.locator("#msCtx").inner_text())
        page.locator("#mySwitchBtn").click()
        page.wait_for_timeout(400)
        check("B3 전환 → 바로가기 허브 펼침", page.locator("#quickLinksPanel").is_visible())
        ctx.close()

        # ── C. 테스트 데이터 필터 ───────────────────────────────────
        ctx, page = new_page("token", "kamf")
        page.route("**/v1/account/config*", lambda r, q=None: r.fulfill(status=200, content_type="application/json", body=json.dumps(
            {"supabaseUrl": "https://gpuqbakwiktozqaidzck.supabase.co", "supabaseAnonKey": "sb_publishable_qqJ_3RECSH-rzaYL_Nmh9A_0VFYF9-m", "siteUrl": "https://cloud.aidodo.kr/account/", "site": "kamf", "roles": [], "roleOptions": []})))
        page.goto(f"http://127.0.0.1:{PORT}/account/?site=kamf&stay=1", wait_until="domcontentloaded", timeout=60000)
        page.wait_for_selector("#kamfMy:not([hidden])", timeout=20000)
        page.wait_for_timeout(1500)
        page.locator("#kmTabs [data-kmtab='collab']").click()
        page.wait_for_timeout(700)
        ct = page.locator("#kmPanels [data-km-panel='collab']").inner_text()
        check("C1 ④ 협업 탭 — 실제 접수(대성정밀) 보임", "대성정밀" in ct, ct[:200])
        check("C2 ④ 협업 탭 — [테스트] VietTech 미노출", "VietTech" not in ct and "[테스트]" not in ct, ct[:200])
        check("C3 ④ 협업 탭 — 테스트 건수 1건만", "1" in page.locator("#kmPanels [data-km-panel='collab'] .km-tag").first.inner_text(), page.locator("#kmPanels [data-km-panel='collab'] .km-tag").first.inner_text())
        BILL = page.locator("#kamfMy")
        ctx.close()

        ctx, page = new_page("token", "cloud")
        page.goto(f"http://127.0.0.1:{PORT}/account/?stay=1", wait_until="domcontentloaded", timeout=60000)
        page.wait_for_selector("#dashView:not(.hidden)", timeout=20000)
        page.wait_for_timeout(1200)
        it = page.locator("#inqList").inner_text()
        check("C4 통합 MY 접수 목록 — 실제 접수 보임", "대성정밀" in it, it[:200])
        check("C5 통합 MY 접수 목록 — [테스트] VietTech 미노출", "VietTech" not in it and "[테스트]" not in it)
        ctx.close()

        # ── D. SSO 쿠키만으로 자동 대시보드 진입 ────────────────────
        ctx, page = new_page("cookie", "b2b")
        page.goto(f"http://127.0.0.1:{PORT}/account/?site=b2b&stay=1", wait_until="domcontentloaded", timeout=60000)
        page.wait_for_selector("#dashView:not(.hidden)", timeout=20000)
        page.wait_for_timeout(1600)
        check("D1 쿠키만 → 로그인 폼 없이 대시보드 자동 진입", page.locator("#dashView").is_visible() and not page.locator("#authView").is_visible() and not page.locator("#loginForm").is_visible())
        check("D2 쿠키만 → b2b MY 열림", page.locator("#b2bMy").is_visible(), page.locator("#b2bMy").is_visible())
        check("D3 '한 번 더 로그인' 안내 없음", "한 번 더" not in page.locator("body").inner_text())
        who = page.locator("#whoBox").inner_text()
        check("D4 쿠키 세션 이름 표시", ("이영도" in who) or ("qa-simple" in who), who)
        page.screenshot(path=os.path.join(OUT, "cookie-sso-b2b-1440.png"), full_page=True)
        ctx.close()

        ctx, page = new_page("cookie", "cloud")
        page.goto(f"http://127.0.0.1:{PORT}/account/?stay=1", wait_until="domcontentloaded", timeout=60000)
        page.wait_for_selector("#dashView:not(.hidden)", timeout=20000)
        page.wait_for_timeout(1400)
        check("D5 쿠키만 → 통합 MY 대시보드 · 접수 목록(쿠키 인증) 표시", page.locator("#axMyBody").is_visible() and "대성정밀" in page.locator("#inqList").inner_text(), page.locator("#inqList").inner_text()[:120])
        ctx.close()

        # 쿠키도 세션도 없으면 기존처럼 로그인 폼
        ctx, page = new_page("guest", "cloud")
        page.goto(f"http://127.0.0.1:{PORT}/account/?stay=1", wait_until="domcontentloaded", timeout=60000)
        page.wait_for_timeout(1200)
        check("D6 비로그인 → 로그인 폼(기존 동작 유지)", page.locator("#authView").is_visible() and page.locator("#loginForm").is_visible())
        ctx.close()

        browser.close()

    res["ok"] = len(res["fail"]) == 0 and len(res["console_errors"]) == 0 and len(res["page_errors"]) == 0
    with open(os.path.join(ROOT, "qa_simple_my_result.json"), "w", encoding="utf-8") as f:
        json.dump(res, f, ensure_ascii=False, indent=1)
    print("TOTAL", len(res["checks"]), "FAIL", len(res["fail"]), "CONSOLE", len(res["console_errors"]), "PAGEERR", len(res["page_errors"]))
    if res["fail"]:
        print("FAILED:", res["fail"])
    if res["console_errors"]:
        print("CONSOLE:", res["console_errors"][:5])
    if res["page_errors"]:
        print("PAGEERR:", res["page_errors"][:5])
    return 0 if res["ok"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
