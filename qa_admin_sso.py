#!/usr/bin/env python3
"""cloud.aidodo.kr/admin/ — 비로그인(guest) · 비관리자 로그인(nonadmin) · 관리자(admin) SSO 동선 로컬 QA.

P0: 게스트에게 "관리자 계정이 아닙니다" 오류를 띄우지 않고 로그인 화면
    (https://cloud.aidodo.kr/account/?site=admin&next=...) 으로 보내는 버튼을 표시한다.
    실제 로그인은 했지만 관리자 권한이 없을 때만 "관리자 계정이 아닙니다"를 표시한다.
"""
import json, os, functools, http.server, socketserver, threading

os.environ.setdefault("LD_LIBRARY_PATH", "/workspace/.libs/ext/usr/lib/x86_64-linux-gnu")
from playwright.sync_api import sync_playwright

ROOT = os.path.dirname(os.path.abspath(__file__))
PORT = 8135
CHROME = "/workspace/tools/chrome-headless-shell-linux64/chrome-headless-shell"
OUT = os.path.join(ROOT, "screenshots", "admin-sso")
os.makedirs(OUT, exist_ok=True)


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

        def new_page(kind, vp=None):
            ctx = browser.new_context(viewport=vp or {"width": 1440, "height": 900}, device_scale_factor=1)
            page = ctx.new_page()
            page.on("console", lambda m: res["console_errors"].append(m.text[:200]) if (m.type == "error" and "status of 401" not in m.text and "status of 403" not in m.text) else None)
            page.on("pageerror", lambda e: res["page_errors"].append(str(e)[:200]))

            def fulfill(route, body, status=200):
                route.fulfill(status=status, content_type="application/json", body=json.dumps(body))

            page.route("**/health", lambda r, q=None: fulfill(r, {"ok": True, "service": "b2b-aidodo-api", "version": "qa"}))
            page.route("**/v1/account/session*", lambda r, q=None: fulfill(r, (
                {"authenticated": False} if kind == "guest" else
                {"authenticated": True, "user": {"email": "staff@example.com", "isAdmin": True}} if kind == "admin" else
                {"authenticated": True, "user": {"email": "user@example.com", "isAdmin": False}}
            )))
            # /v1/auth/session (localStorage SSO) also reports the same
            page.route("**/v1/auth/session", lambda r, q=None: fulfill(r, (
                {"authenticated": False} if kind == "guest" else
                {"authenticated": True, "user": {"email": "staff@example.com", "isAdmin": True}} if kind == "admin" else
                {"authenticated": True, "user": {"email": "user@example.com", "isAdmin": False}}
            )))
            page.route("**/v1/platform/overview*", lambda r, q=None: fulfill(r, (
                {"ok": False, "error": "admin_required"} if kind != "admin" else
                {"time": "2026-12-19T01:00:00Z", "warnings": [], "tenants": {"items": [], "total": 0},
                 "stats": {}, "platforms": [], "members": {"total": 0}, "inquiries": {"total": 0}}
            ), 200 if kind == "admin" else 401))
            page.route("**/v1/platform/**", lambda r, q=None: fulfill(r, {"ok": True, "items": [], "total": 0, "inquiries": [], "trace": []}))
            page.route("**/v1/admin/**", lambda r, q=None: fulfill(r, {"ok": True, "items": [], "total": 0}))
            page.route("**/v1/geo/**", lambda r, q=None: fulfill(r, {"ok": True, "items": []}))
            page.route("**/v1/public/**", lambda r, q=None: fulfill(r, {"ok": True}))
            page.route("**/v1/kamf/**", lambda r, q=None: fulfill(r, {"ok": True, "items": [], "stores": []}))
            page.route("**/v1/bpo/**", lambda r, q=None: fulfill(r, {"ok": True, "items": []}))
            page.route("**/v1/billing/**", lambda r, q=None: fulfill(r, {"ok": True, "items": []}))
            page.route("**/v1/db/**", lambda r, q=None: fulfill(r, {"ok": True, "stats": {}}))
            page.route("**/v1/cs/**", lambda r, q=None: fulfill(r, {"ok": True, "items": []}))
            page.route("**/v1/dodo/**", lambda r, q=None: fulfill(r, {"ok": True, "items": [], "summary": {}}))
            page.route("**/v1/g2b/**", lambda r, q=None: fulfill(r, {"ok": True, "items": []}))
            # 게스트 클릭 → 통합 로그인 화면으로 곧장 이동(2026-12-28). 실제 라이브 대신 빈 문서로 가로채 URL 만 확인한다.
            page.route("https://cloud.aidodo.kr/account/**", lambda r, q=None: r.fulfill(status=200, content_type="text/html", body="<!doctype html><title>account-stub</title>ok"))
            # guest: no session at all; nonadmin/admin: localStorage SSO session also present
            if kind != "guest":
                page.add_init_script("localStorage.setItem('aidodo.sso.session', JSON.stringify({access_token:'qa-token', refresh_token:'qa-refresh', user:{email:'%s'}}));" % ("staff@example.com" if kind == "admin" else "user@example.com"))
            return ctx, page

        # ── A. 게스트(비로그인) ──────────────────────────────────
        ctx, page = new_page("guest")
        page.goto(f"http://127.0.0.1:{PORT}/admin/", wait_until="domcontentloaded", timeout=60000)
        page.wait_for_timeout(1500)
        box = page.locator("#ssoBox")
        check("A1 게스트 → SSO 박스 표시", box.is_visible())
        check("A2 게스트 → 'SSO로 바로 들어가기' 버튼", page.locator("#ssoEnter").is_visible() and "SSO로 바로 들어가기" in page.locator("#ssoEnter").inner_text(), page.locator("#ssoEnter").inner_text())
        check("A3 게스트 → 자동 오류 없음", not page.locator("#loginAlert").is_visible() or "관리자 계정이 아닙니다" not in page.locator("#loginAlert").inner_text())
        cur = page.url.split("?")[0]
        page.locator("#ssoEnter").click()
        page.wait_for_timeout(700)
        import urllib.parse as _up
        _u = _up.urlparse(page.url)
        _q = _up.parse_qs(_u.query)
        check("A4 게스트 클릭 → 통합 로그인 화면으로 곧장 이동", _u.scheme == "https" and _u.netloc == "cloud.aidodo.kr" and _u.path == "/account/" and _q.get("site") == ["admin"] and _q.get("lang") == ["ko"], page.url)
        check("A5 게스트 클릭 URL 에 next=/admin/ 포함", _q.get("next") == [cur], (cur, page.url))
        check("A6 게스트 클릭 → 오류 배너 없음", page.locator("#loginAlert").count() == 0 or not page.locator("#loginAlert").is_visible())
        sw = page.evaluate("() => ({sw: document.documentElement.scrollWidth, iw: innerWidth})")
        check("A7 1440 넘침 0", sw["sw"] <= sw["iw"], sw)
        page.screenshot(path=os.path.join(OUT, "admin-guest-1440.png"), full_page=True)
        ctx.close()

        # ── B. 로그인은 했지만 관리자 권한 없음 ───────────────────
        ctx, page = new_page("nonadmin")
        page.goto(f"http://127.0.0.1:{PORT}/admin/", wait_until="domcontentloaded", timeout=60000)
        page.wait_for_timeout(1500)
        check("B1 비관리자 → SSO 박스에 '관리자 권한이 없는 계정' 안내", page.locator("#ssoBox").is_visible() and "관리자 권한이 없는" in page.locator("#ssoBox").inner_text(), page.locator("#ssoBox").inner_text()[:120])
        check("B2 비관리자 → 바로 들어가기 버튼 숨김 · 관리자 계정 로그인 링크", not page.locator("#ssoEnter").is_visible() and page.locator("#ssoLogin").is_visible() and page.locator("#ssoLogin").get_attribute("href").startswith("https://cloud.aidodo.kr/account/?site=admin&next="))
        check("B3 비관리자 → 자동 오류 없음", not page.locator("#loginAlert").is_visible() or "관리자 계정이 아닙니다" not in page.locator("#loginAlert").inner_text())
        check("B4 비관리자 → 관리자 키 폼은 그대로", page.locator("#loginForm").is_visible() and page.locator("#keyInput").is_visible())
        page.screenshot(path=os.path.join(OUT, "admin-nonadmin-1440.png"), full_page=True)
        ctx.close()

        # ── C. 관리자 — 키 없이 바로 들어가기 ────────────────────
        ctx, page = new_page("admin")
        page.goto(f"http://127.0.0.1:{PORT}/admin/", wait_until="domcontentloaded", timeout=60000)
        page.wait_for_timeout(2600)
        app_visible = page.locator("#app").is_visible()
        check("C1 관리자 → 자동으로 관리자 콘솔 진입", app_visible and not page.locator("#login").is_visible())
        check("C2 관리자 → 상단 who 표시", page.locator("#topWho").inner_text().startswith("staff@example.com") if app_visible else False)
        ctx.close()

        # ── D. 390 모바일 게스트 ─────────────────────────────────
        ctx, page = new_page("guest", {"width": 390, "height": 844})
        page.goto(f"http://127.0.0.1:{PORT}/admin/", wait_until="domcontentloaded", timeout=60000)
        page.wait_for_timeout(1500)
        sw = page.evaluate("() => ({sw: document.documentElement.scrollWidth, iw: innerWidth})")
        check("D1 390 넘침 0", sw["sw"] <= sw["iw"], sw)
        page.locator("#ssoEnter").click()
        page.wait_for_timeout(700)
        _u = _up.urlparse(page.url)
        check("D2 390 게스트 버튼 → 통합 로그인 화면 이동(site=admin · next=/admin/)", _u.netloc == "cloud.aidodo.kr" and _u.path == "/account/" and "site=admin" in _u.query and "next=" in _u.query, page.url)
        page.screenshot(path=os.path.join(OUT, "admin-guest-390.png"), full_page=False)
        ctx.close()

        browser.close()

    res["ok"] = len(res["fail"]) == 0 and len(res["console_errors"]) == 0 and len(res["page_errors"]) == 0
    with open(os.path.join(ROOT, "qa_admin_sso_result.json"), "w", encoding="utf-8") as f:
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
