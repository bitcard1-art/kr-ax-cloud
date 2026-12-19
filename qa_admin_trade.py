#!/usr/bin/env python3
"""cloud.aidodo.kr/admin/ — '🌐 Trade 무역장터' 뷰 로컬 QA (관리자 SSO, API 고정).

검사: 요약 지표 6개(입점·공급 호가·구매 호가·진행 협상·PPR 대기·성사) · 최근 호가·협상·KYB 입점 목록 ·
      테스트 토글(기본 실데이터만 → 켜면 is_test 포함) · trade.aidodo.kr 바로가기 · 1440/390 넘침 0 · 콘솔 0.
"""
import json, os, functools, http.server, socketserver, threading

os.environ.setdefault("LD_LIBRARY_PATH", "/workspace/.libs/ext/usr/lib/x86_64-linux-gnu")
from playwright.sync_api import sync_playwright

ROOT = os.path.dirname(os.path.abspath(__file__))
PORT = 8139
CHROME = "/workspace/tools/chrome-headless-shell-linux64/chrome-headless-shell"
OUT = os.path.join(ROOT, "screenshots", "admin-trade")
os.makedirs(OUT, exist_ok=True)

SUMMARY = {
    "ok": True, "api": "trade-market", "version": "2026-12-19", "time": "2026-12-19T01:00:00Z",
    "store": {"ok": True, "mode": "supabase", "tables_missing": False, "supabase_configured": True},
    "counts": {"listings": 5, "supply": 3, "demand": 2, "negotiations": 4, "confirmed": 1, "verified_partners": 2,
               "pending_partners": 1, "invites_queued": 1, "sponsors_active": 0, "sponsors_inquired": 1, "suppressed": 0,
               "test_rows": {"listings": 2, "negotiations": 1, "partners": 0, "invites": 0, "sponsors": 0}},
    "partners": [{"partner_ref": "TP-20261219-A1", "name": "한국정밀제조", "country": "KR", "domain": "mfg.example", "role": "supplier",
                  "kyb_status": "pending", "restricted": False, "created_at": "2026-12-18T05:00:00Z"}],
    "invites": [{"invite_ref": "TI-20261219-B1", "company_name": "Viet Buyer Co", "company_domain": "buyer.example", "status": "queued",
                 "source_listing_ref": "TL-20261218-0001", "is_test": False, "created_at": "2026-12-18T06:00:00Z"}],
    "sponsors": [], "pool": {"total": 0},
}
LIST_REAL = {"ref": "TL-20261218-0001", "kind": "supply", "title": "스킨케어 크림 OEM 공급", "product": "크림", "unit_price": 3.2, "currency": "USD",
             "moq": 500, "unit": "pcs", "origin_country": "KR", "status": "open", "is_test": False,
             "company": {"name": "한국정밀제조", "country": "KR"}, "created_at": "2026-12-18T01:00:00Z", "updated_at": "2026-12-18T01:00:00Z"}
LIST_TEST = {"ref": "TL-20261219-0254", "kind": "demand", "title": "[테스트] 수제 떡 선물세트 구매", "product": "떡", "unit_price": 8, "currency": "USD",
             "moq": 100, "unit": "pcs", "origin_country": "KR", "status": "open", "is_test": True,
             "company": {"name": "[테스트] 행복떡집", "country": "KR"}, "created_at": "2026-12-19T01:00:00Z", "updated_at": "2026-12-19T01:00:00Z"}
NEG_REAL = {"ref": "TN-20261218-9F01", "stage": "pending_ppr", "round": 3, "is_test": False,
            "ppr": {"supplier": None, "buyer": None},
            "supply": {"ref": "TL-20261218-0001", "title": "스킨케어 크림 OEM 공급", "is_test": False},
            "demand": {"ref": "TL-20261218-0002", "title": "미국 바이어 크림 RFQ", "is_test": False},
            "updated_at": "2026-12-18T09:00:00Z"}
NEG_TEST = {"ref": "TN-20261219-EA47", "stage": "ai_terms", "round": 2, "is_test": True, "ppr": {"supplier": None, "buyer": None},
            "supply": {"ref": "TL-20261219-0254", "title": "[테스트] 수제 떡 선물세트 구매", "is_test": True},
            "demand": {"ref": "TL-20261219-0255", "title": "[테스트] 떡 공급", "is_test": True},
            "updated_at": "2026-12-19T02:00:00Z"}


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
    res = {"checks": [], "fail": [], "console_errors": [], "page_errors": [], "requests": []}

    def check(name, cond, detail=""):
        res["checks"].append({"name": name, "ok": bool(cond), "detail": str(detail)[:300]})
        if not cond:
            res["fail"].append(name)
        print(("PASS " if cond else "FAIL ") + name + ((" :: " + str(detail)[:200]) if detail and not cond else ""))

    with sync_playwright() as p:
        browser = p.chromium.launch(executable_path=CHROME, args=["--no-sandbox", "--disable-dev-shm-usage"])
        for tag, vp in [("1440", {"width": 1440, "height": 900}), ("390", {"width": 390, "height": 844})]:
            ctx = browser.new_context(viewport=vp, device_scale_factor=1)
            page = ctx.new_page()
            page.on("console", lambda m: res["console_errors"].append(m.text[:200]) if (m.type == "error" and "ERR_FAILED" not in m.text) else None)
            page.on("pageerror", lambda e: res["page_errors"].append(str(e)[:200]))

            def fulfill(route, body, status=200):
                route.fulfill(status=status, content_type="application/json", body=json.dumps(body))

            page.route("**/health", lambda r, q=None: fulfill(r, {"ok": True, "service": "b2b-aidodo-api", "version": "qa"}))
            page.route("**/v1/account/session*", lambda r, q=None: fulfill(r, {"authenticated": True, "user": {"email": "admin@example.com", "isAdmin": True}}))
            page.route("**/v1/auth/session", lambda r, q=None: fulfill(r, {"authenticated": True, "user": {"email": "admin@example.com", "isAdmin": True}}))
            page.route("**/v1/platform/overview*", lambda r, q=None: fulfill(r, {"time": "2026-12-19T01:00:00Z", "warnings": [], "tenants": {"items": [], "total": 0}, "stats": {}, "platforms": []}))
            page.route("**/v1/platform/**", lambda r, q=None: fulfill(r, {"ok": True, "items": [], "total": 0, "inquiries": [], "trace": [], "tenants": []}))
            page.route("**/v1/admin/trade/summary*", lambda r, q=None: fulfill(r, SUMMARY))
            page.route("**/v1/admin/trade/partners*", lambda r, q=None: fulfill(r, {"ok": True, "count": 1, "items": SUMMARY["partners"]}))

            def listings(route, request):
                res["requests"].append(request.url)
                inc = "include_test=1" in request.url
                items = [LIST_REAL, LIST_TEST] if inc else [LIST_REAL]
                fulfill(route, {"ok": True, "count": len(items), "total": len(items), "items": items})

            def negs(route, request):
                res["requests"].append(request.url)
                if "stage=pending_ppr" in request.url:
                    return fulfill(route, {"ok": True, "count": 0, "total": 1, "items": []})
                inc = "include_test=1" in request.url
                items = [NEG_REAL, NEG_TEST] if inc else [NEG_REAL]
                fulfill(route, {"ok": True, "count": len(items), "total": len(items), "items": items})

            page.route("**/v1/trade/listings*", listings)
            page.route("**/v1/trade/negotiations*", negs)
            page.route("**/v1/platform/**", lambda r, q=None: fulfill(r, {"ok": True, "items": [], "total": 0, "tenants": []}))
            page.route("**/v1/geo/**", lambda r, q=None: fulfill(r, {"ok": True, "items": []}))
            page.route("**/v1/public/**", lambda r, q=None: fulfill(r, {"ok": True}))
            page.route("**/v1/admin/cs/**", lambda r, q=None: fulfill(r, {"ok": True, "items": []}))
            page.route("**/v1/admin/mining/**", lambda r, q=None: fulfill(r, {"ok": True, "items": [], "days": []}))
            page.route("**/v1/admin/kamf-collect/**", lambda r, q=None: fulfill(r, {"ok": True, "status": {}}))
            page.route("**/v1/admin/divisions/**", lambda r, q=None: fulfill(r, {"ok": True, "items": []}))
            page.route("**/v1/kamf/**", lambda r, q=None: fulfill(r, {"ok": True, "items": [], "stores": []}))
            page.route("**/v1/bpo/**", lambda r, q=None: fulfill(r, {"ok": True, "items": []}))
            page.route("**/v1/billing/**", lambda r, q=None: fulfill(r, {"ok": True, "items": []}))
            page.route("**/v1/db/**", lambda r, q=None: fulfill(r, {"ok": True, "stats": {}}))
            page.route("**/v1/cs/**", lambda r, q=None: fulfill(r, {"ok": True, "items": []}))
            page.add_init_script("localStorage.setItem('aidodo.sso.session', JSON.stringify({access_token:'qa-token', refresh_token:'qa-refresh', user:{email:'admin@example.com'}}));")

            page.goto(f"http://127.0.0.1:{PORT}/admin/", wait_until="domcontentloaded", timeout=60000)
            page.wait_for_selector("#app:not(.hidden)", timeout=20000)
            page.wait_for_timeout(1200)
            nav = page.locator('nav.side .nav-btn[data-view="trade"]')
            check(f"{tag}: 사이드 메뉴 'Trade 무역장터' 버튼", nav.count() == 1, nav.count())
            page.locator("#navToggle").click()
            page.wait_for_timeout(350)
            nav.click()
            page.wait_for_timeout(350)
            try:
                if page.locator("body.nav-open").count():
                    page.locator("#navClose").click()
            except Exception:
                pass
            page.wait_for_selector("#view-trade:not(.hidden)", timeout=10000)
            page.wait_for_timeout(1200)
            check(f"{tag}: 뷰 표시", page.locator("#view-trade").is_visible())
            vals = {k: page.locator(k).inner_text() for k in ["#trPartners", "#trSupply", "#trDemand", "#trNegs", "#trPpr", "#trConfirmed"]}
            check(f"{tag}: 요약 지표 6개(입점2·공급3·구매2·협상4·PPR1·성사1)", vals == {"#trPartners": "2", "#trSupply": "3", "#trDemand": "2", "#trNegs": "4", "#trPpr": "1", "#trConfirmed": "1"}, vals)
            lt = page.locator("#tradeListings").inner_text()
            check(f"{tag}: 최근 호가 — 실데이터 표시 · 테스트는 기본 숨김", "스킨케어 크림 OEM 공급" in lt and "수제 떡 선물세트" not in lt, lt[:160])
            nt = page.locator("#tradeNegotiations").inner_text()
            check(f"{tag}: 최근 협상 — PPR 대기 행 표시", "TN-20261218-9F01" in nt and "PPR 대기" in nt and "TN-20261219-EA47" not in nt, nt[:200])
            pt = page.locator("#tradePartners").inner_text()
            check(f"{tag}: KYB 입점·초대 목록", "한국정밀제조" in pt and "pending" in pt and "Viet Buyer Co" in pt, pt[:200])
            rowsBefore = None
            if tag == "1440":
                link = page.locator('#view-trade a[href="https://trade.aidodo.kr/"]')
                check("1440: trade.aidodo.kr 바로가기", link.count() >= 1, link.count())
                page.screenshot(path=os.path.join(OUT, "admin-trade-1440.png"), full_page=True)
                # 테스트 토글
                page.locator("#tradeIncludeTest").check()
                page.wait_for_timeout(900)
                lt2 = page.locator("#tradeListings").inner_text()
                nt2 = page.locator("#tradeNegotiations").inner_text()
                check("1440: 테스트 토글 켜기 → 테스트 호가·협상 + TEST 배지", "수제 떡 선물세트" in lt2 and "TN-20261219-EA47" in nt2 and "TEST" in lt2, lt2[:160])
                check("1440: include_test=1 요청 기록", any("include_test=1" in u for u in res["requests"] if "listings" in u), [u for u in res["requests"] if "listings" in u][-2:])
                page.screenshot(path=os.path.join(OUT, "admin-trade-1440-test.png"), full_page=True)
                page.locator("#tradeIncludeTest").uncheck()
                page.wait_for_timeout(600)
                check("1440: 토글 끄면 다시 실데이터만", "수제 떡 선물세트" not in page.locator("#tradeListings").inner_text())
                page.locator("#tradeRefresh").click()
                page.wait_for_timeout(500)
                check("1440: 새로고침 동작", page.locator("#view-trade").is_visible())
            else:
                page.screenshot(path=os.path.join(OUT, "admin-trade-390.png"), full_page=True)
            sw = page.evaluate("() => ({sw: document.documentElement.scrollWidth, iw: innerWidth})")
            check(f"{tag}: 넘침 0", sw["sw"] <= sw["iw"], sw)
            ctx.close()
        browser.close()

    res["ok"] = len(res["fail"]) == 0 and len(res["console_errors"]) == 0 and len(res["page_errors"]) == 0
    with open(os.path.join(ROOT, "qa_admin_trade_result.json"), "w", encoding="utf-8") as f:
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
