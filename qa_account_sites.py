#!/usr/bin/env python3
"""account/?site=<플랫폼> 맥락 배너 · 전용 MY · ?lang= · 모바일 로그인 첫 화면 컴팩트 로컬 QA (API 고정).

검사: b2b·bpo·kamf·trade·pro·showcase·axc·geo·pay·admin 각각 맥락 배너 표시(전용 MY 4곳 즉시 표시) ·
      ?lang=en/?lang=ko 로 열림(저장 언어보다 URL 우선) · 390 첫 화면 안에 로그인 폼(소개 문구 접힘) · 넘침 0 · 콘솔 0.
"""
import json, os, functools, http.server, socketserver, threading

os.environ.setdefault("LD_LIBRARY_PATH", "/workspace/.libs/ext/usr/lib/x86_64-linux-gnu")
from playwright.sync_api import sync_playwright

ROOT = os.path.dirname(os.path.abspath(__file__))
PORT = 8134
CHROME = "/workspace/tools/chrome-headless-shell-linux64/chrome-headless-shell"
OUT = os.path.join(ROOT, "screenshots", "account-sites")
os.makedirs(OUT, exist_ok=True)
EMAIL = "qa-sites@example.com"

ME = {
    "ok": True,
    "user": {"id": "00000000-0000-0000-0000-00000000c1", "email": EMAIL,
             "email_confirmed_at": "2026-12-10T01:00:00Z", "created_at": "2026-12-10T01:00:00Z"},
    "profile": {"name": "김대표", "company": "주식회사 케이알시스", "country": "KR", "phone": "+82 10-1234-5678",
                "preferred_lang": "ko", "created_at": "2026-12-10T01:00:00Z"},
    "roles": ["supplier", "buyer"], "activeRole": "supplier",
    "summary": {"inquiries_total": 0, "by_status": {}, "by_platform": {}}, "inquiries": [],
}

SUPPLIER = {"ok": True, "authenticated": True, "role": "supplier", "preview": False, "supplier": {"key": "qa", "name": "QA", "vertical": "cosmetics", "demo": True},
            "offers": [{"sku": "QA-1", "title": "크림", "moq": 100, "floorUsd": 1.5, "fobUsd": {"100": 2}, "leadTimeDays": 10, "demo": True}],
            "rfqs": [], "stats": {"offers": 1, "matchedRfqs": 0, "newRfqs": 0, "pendingQuotes": 0},
            "boundary": {"role": "supplier", "visible": ["내 제품·MOQ"], "hidden": ["다른 공급사"]}, "generatedAt": "2026-12-19T01:00:00Z"}
BUYER = {"ok": True, "authenticated": True, "role": "buyer", "preview": False, "buyer": {"email": EMAIL}, "rfqs": [], "publicOffers": [],
         "samples": [], "shipments": [], "stats": {"rfqs": 0, "quoted": 0, "samples": 0, "shipments": 0},
         "boundary": {"role": "buyer", "visible": ["내 견적 요청"], "hidden": ["공급사 내부 하한가"]}, "generatedAt": "2026-12-19T01:00:00Z"}

SITES = {
    "b2b": {"title": "AIDODO B2B · 통합 MY", "my": "#b2bMy", "cfg_site": "b2b"},
    "bpo": {"title": "AIDODO AI BPO · 고객사 MY", "my": "#bpoMy", "cfg_site": "bpo"},
    "kamf": {"title": "KAMF · 기업·매장 센터", "my": "#kamfMy", "cfg_site": "kamf"},
    "trade": {"title": "AIDODO Trade · 입점 기업 MY", "my": "#tradeMy", "cfg_site": "aidodo"},
    "pro": {"title": "AIDODO PRO · 전문가·의뢰 MY", "my": None, "cfg_site": "pro"},
    "showcase": {"title": "AIDODO Showcase · 내 기록", "my": None, "cfg_site": "showcase"},
    "axc": {"title": "AIDODO AXC · AX 경영진단", "my": None, "cfg_site": "cloud"},
    "geo": {"title": "AIDODO GEO · AI 검색 진단", "my": None, "cfg_site": "geo"},
    "pay": {"title": "AIDODO Pay · 정산·결제", "my": None, "cfg_site": "pay"},
    "admin": {"title": "통합 관리자 콘솔", "my": None, "cfg_site": "aidodo"},
}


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

        def new_page(vp=None, site="cloud", lang="ko", authed=True):
            ctx = browser.new_context(viewport=vp or {"width": 1440, "height": 900}, device_scale_factor=1)
            page = ctx.new_page()
            page.on("console", lambda m: res["console_errors"].append(m.text[:200]) if (m.type == "error" and "status of 403" not in m.text and "status of 429" not in m.text) else None)
            page.on("pageerror", lambda e: res["page_errors"].append(str(e)[:200]))

            def mock(path, body, status=200):
                def h(route, request=None, _b=body, _s=status):
                    route.fulfill(status=_s, content_type="application/json", body=json.dumps(_b))
                page.route("**" + path + "*", h)

            mock("/auth/v1/user", {"id": ME["user"]["id"], "email": EMAIL, "app_metadata": {"role": "customer"}})
            cfg_site = SITES.get(site, {}).get("cfg_site", "cloud")
            mock("/v1/account/config", {"supabaseUrl": "https://gpuqbakwiktozqaidzck.supabase.co",
                                        "supabaseAnonKey": "sb_publishable_qqJ_3RECSH-rzaYL_Nmh9A_0VFYF9-m",
                                        "siteUrl": "https://cloud.aidodo.kr/account/", "site": cfg_site,
                                        "roles": [], "roleOptions": []})
            mock("/v1/account/me", ME)
            mock("/v1/account/inquiries", {"ok": True, "authenticated": True, "inquiries": [], "summary": ME["summary"]})
            mock("/v1/showcase/sync", {"ok": True, "entries": {"upserted": [], "deleted": []}, "profile": {"upserted": [], "deleted": []}})
            mock("/v1/account/earnings", {"ok": True, "summary": {}, "readiness": {"account": {"registered": False}, "tax": {"registered": False}}, "events": []})
            mock("/v1/account/invoices", {"ok": True, "invoices": []})
            mock("/v1/account/settlement-accounts", {"ok": True, "count": 0, "accounts": []})
            mock("/v1/geo/audit", {"ok": False, "error": "no_audit"})
            mock("/v1/geo/visibility-check", {"ok": False, "error": "no_vis"})
            mock("/v1/kamf/stores", {"ok": True, "count": 0, "stores": []})
            mock("/v1/delegation/tokens", {"ok": True, "count": 0, "grants": []})
            mock("/v1/delegation/actions", {"ok": True, "count": 0, "actions": []})
            page.route("**/v1/trade/listings*", lambda r, q=None: r.fulfill(status=200, content_type="application/json", body=json.dumps({"ok": True, "items": []})))
            page.route("**/v1/trade/negotiations*", lambda r, q=None: r.fulfill(status=200, content_type="application/json", body=json.dumps({"ok": True, "items": []})))
            page.route("**/v1/desk/b2b/supplier*", lambda r, q=None: r.fulfill(status=200, content_type="application/json", body=json.dumps(SUPPLIER)))
            page.route("**/v1/desk/b2b/buyer*", lambda r, q=None: r.fulfill(status=200, content_type="application/json", body=json.dumps(BUYER)))
            mock("/v1/account/session", {"authenticated": bool(authed), "user": {"isAdmin": False}})
            if authed:
                page.add_init_script(
                    "localStorage.setItem('aidodo.sso.session', JSON.stringify({access_token:'qa-token', refresh_token:'qa-refresh', expires_at: Date.now()+3600*1000, user:{id:'%s', email:'%s'}}));"
                    "localStorage.setItem('aidodo.sso.lang', '%s'); localStorage.removeItem('aidodo.active.role');" % (ME["user"]["id"], EMAIL, lang))
            else:
                page.add_init_script("localStorage.removeItem('aidodo.sso.session'); localStorage.setItem('aidodo.sso.lang', '%s');" % lang)
            return ctx, page

        # ── A. 플랫폼별 맥락 배너 + 전용 MY ────────────────────────
        for site, info in SITES.items():
            ctx, page = new_page(site=site)
            page.goto(f"http://127.0.0.1:{PORT}/account/?site={site}&stay=1", wait_until="domcontentloaded", timeout=60000)
            page.wait_for_selector("#dashView:not(.hidden)", timeout=20000)
            page.wait_for_timeout(1100)
            banner_ok = page.locator("#siteBanner").is_visible()
            btxt = page.locator("#siteBanner").inner_text() if banner_ok else ""
            check(f"A {site} 맥락 배너", banner_ok and info["title"] in btxt, btxt[:120])
            if info["my"]:
                check(f"A {site} 전용 MY 즉시 표시", page.locator(info["my"]).is_visible() and not page.locator("#axMyBody").is_visible(),
                      {"my": page.locator(info["my"]).is_visible(), "ax": page.locator("#axMyBody").is_visible()})
            else:
                check(f"A {site} AX MY + 배너", page.locator("#axMyBody").is_visible() and banner_ok)
            sw = page.evaluate("() => ({sw: document.documentElement.scrollWidth, iw: innerWidth})")
            check(f"A {site} 1440 넘침 0", sw["sw"] <= sw["iw"], sw)
            if site in ("b2b", "kamf", "pro"):
                page.screenshot(path=os.path.join(OUT, f"site-{site}-1440.png"), full_page=True)
            ctx.close()

        # ── B. ?lang= 파라미터 ────────────────────────────────────
        ctx, page = new_page(site="b2b", lang="ko")
        page.goto(f"http://127.0.0.1:{PORT}/account/?site=b2b&stay=1&lang=en", wait_until="domcontentloaded", timeout=60000)
        page.wait_for_selector("#b2bMy:not([hidden])", timeout=20000)
        page.wait_for_timeout(1200)
        check("B1 ?lang=en → 저장 언어(ko)보다 URL 우선 · EN 제목", "My B2B company MY" in page.locator("#b2bMy").inner_text(), page.locator("#b2bMy").inner_text()[:120])
        check("B2 ?lang=en → 배너도 EN", "AIDODO B2B · combined MY" in page.locator("#siteBanner").inner_text(), page.locator("#siteBanner").inner_text()[:120])
        page.screenshot(path=os.path.join(OUT, "site-b2b-lang-en-1440.png"), full_page=True)
        ctx.close()

        ctx, page = new_page(site="b2b", lang="en")
        page.goto(f"http://127.0.0.1:{PORT}/account/?site=b2b&stay=1&lang=ko", wait_until="domcontentloaded", timeout=60000)
        page.wait_for_selector("#b2bMy:not([hidden])", timeout=20000)
        page.wait_for_timeout(1000)
        check("B3 ?lang=ko → 저장 언어(en)보다 URL 우선 · KO 제목", "B2B 내 기업 MY" in page.locator("#b2bMy").inner_text(), page.locator("#b2bMy").inner_text()[:120])
        ctx.close()

        # ── C. 모바일 390 로그인 첫 화면 — 로그인 폼이 첫 화면 안에 ──
        for site in ["b2b", "cloud", "bpo"]:
            ctx, page = new_page({"width": 390, "height": 844}, site=site, authed=False)
            page.goto(f"http://127.0.0.1:{PORT}/account/?site={site}" + ("" if site == "cloud" else "&lang=ko"), wait_until="domcontentloaded", timeout=60000)
            page.wait_for_timeout(900)
            box = page.locator("#loginEmail").bounding_box()
            check(f"C {site} 390 로그인 입력 첫 화면 안(y<700)", box is not None and box["y"] < 700, box)
            check(f"C {site} 390 소개 목록·칩 숨김", not page.locator(".hero-points").is_visible() and not page.locator(".platform-row").is_visible())
            sw = page.evaluate("() => ({sw: document.documentElement.scrollWidth, iw: innerWidth})")
            check(f"C {site} 390 넘침 0", sw["sw"] <= sw["iw"], sw)
            if site == "b2b":
                page.screenshot(path=os.path.join(OUT, "site-b2b-390-login.png"), full_page=True)
            ctx.close()

        browser.close()

    res["ok"] = len(res["fail"]) == 0 and len(res["console_errors"]) == 0 and len(res["page_errors"]) == 0
    with open(os.path.join(ROOT, "qa_account_sites_result.json"), "w", encoding="utf-8") as f:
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
