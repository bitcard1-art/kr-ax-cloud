#!/usr/bin/env python3
"""cloud.aidodo.kr/portal/ — 통합 로그인(SSO, 운영자) vs 운영자 발급 pp_ 토큰(고객사 담당자) 안내 로컬 QA."""
import json, os, functools, http.server, socketserver, threading

os.environ.setdefault("LD_LIBRARY_PATH", "/workspace/.libs/ext/usr/lib/x86_64-linux-gnu")
from playwright.sync_api import sync_playwright

ROOT = os.path.dirname(os.path.abspath(__file__))
PORT = 8136
CHROME = "/workspace/tools/chrome-headless-shell-linux64/chrome-headless-shell"
OUT = os.path.join(ROOT, "screenshots", "portal-sso")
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
            page.on("console", lambda m: res["console_errors"].append(m.text[:200]) if (m.type == "error" and "ERR_FAILED" not in m.text) else None)
            page.on("pageerror", lambda e: res["page_errors"].append(str(e)[:200]))

            def fulfill(route, body, status=200):
                route.fulfill(status=status, content_type="application/json", body=json.dumps(body))

            page.route("**/health", lambda r, q=None: fulfill(r, {"ok": True, "service": "api"}))
            page.route("**/v1/account/session*", lambda r, q=None: fulfill(r, (
                {"authenticated": False} if kind == "guest" else
                {"authenticated": True, "user": {"email": "admin@example.com", "isAdmin": True}} if kind == "admin" else
                {"authenticated": True, "user": {"email": "staff@example.com", "isAdmin": False}}
            )))
            page.route("**/v1/platform/tenants*", lambda r, q=None: fulfill(r, {"ok": True, "tenants": [{"slug": "qa", "name": "QA 고객사", "status": "active", "plan": "starter", "currency": "KRW", "region": "KR", "portal": {"active": True}}]}))
            page.route("**/v1/portal/**", lambda r, q=None: fulfill(r, {"ok": True, "items": [], "me": {"tenant": {"name": "QA", "slug": "qa", "plan": "starter", "currency": "KRW"}}}))
            page.route("**/v1/public/**", lambda r, q=None: fulfill(r, {"ok": True}))
            return ctx, page

        # ── A. 게스트 ────────────────────────────────────────────
        ctx, page = new_page("guest")
        page.goto(f"http://127.0.0.1:{PORT}/portal/", wait_until="domcontentloaded", timeout=60000)
        page.wait_for_timeout(1600)
        check("A1 게스트 → 로그인 화면", page.locator("#login").is_visible() and page.locator("#tokenCard").is_visible())
        rb = page.locator(".login-rolebox").inner_text()
        check("A2 역할 안내(고객사 담당자=pp_ 토큰 / AIDODO 운영자=SSO)", "고객사 담당자" in rb and "포털 토큰(pp_)" in rb and "AIDODO 운영자" in rb and "AIDODO 계정 로그인(SSO)" in rb, rb[:200])
        note = page.locator("#ssoStateNote").inner_text()
        check("A3 게스트 안내 — SSO는 운영자 확인용 · 담당자는 pp_ 토큰", "운영자 확인용" in note and "포털 토큰" in note, note)
        href = page.locator("#ssoLoginLink").get_attribute("href")
        check("A4 운영자 SSO 로그인 링크(site=cloud&next=portal)", "cloud.aidodo.kr/account/?site=cloud" in href and "portal" in href, href)
        check("A5 관리자 미리보기 카드 숨김", not page.locator("#adminCard").is_visible())
        page.screenshot(path=os.path.join(OUT, "portal-guest-1440.png"), full_page=True)
        ctx.close()

        # ── B. 비관리자 통합 계정 로그인 상태 ──────────────────────
        ctx, page = new_page("nonadmin")
        page.goto(f"http://127.0.0.1:{PORT}/portal/", wait_until="domcontentloaded", timeout=60000)
        page.wait_for_timeout(1600)
        note = page.locator("#ssoStateNote").inner_text()
        check("B1 비관리자 계정 → 안내(관리자 권한 없음 · pp_ 토큰)", "관리자 권한이 없습니다" in note and "staff@example.com" in note, note)
        check("B2 비관리자 → 관리자 카드 숨김 · 토큰 폼 표시", not page.locator("#adminCard").is_visible() and page.locator("#tokenInput").is_visible())
        ctx.close()

        # ── C. 관리자(SSO) ───────────────────────────────────────
        ctx, page = new_page("admin")
        page.goto(f"http://127.0.0.1:{PORT}/portal/", wait_until="domcontentloaded", timeout=60000)
        page.wait_for_timeout(1800)
        check("C1 관리자 → 관리자 미리보기 카드", page.locator("#adminCard").is_visible() and "관리자 미리보기" in page.locator("#adminCard").inner_text())
        note = page.locator("#ssoStateNote").inner_text()
        check("C2 관리자 → 안내(미리보기 카드에서 선택)", "admin@example.com" in note and "미리보기" in note, note)
        ctx.close()

        # ── D. 390 ──────────────────────────────────────────────
        ctx, page = new_page("guest", {"width": 390, "height": 844})
        page.goto(f"http://127.0.0.1:{PORT}/portal/", wait_until="domcontentloaded", timeout=60000)
        page.wait_for_timeout(1500)
        sw = page.evaluate("() => ({sw: document.documentElement.scrollWidth, iw: innerWidth})")
        check("D1 390 넘침 0", sw["sw"] <= sw["iw"], sw)
        check("D2 390 역할 안내 표시", page.locator(".login-rolebox").is_visible())
        page.screenshot(path=os.path.join(OUT, "portal-guest-390.png"), full_page=True)
        ctx.close()

        browser.close()

    res["ok"] = len(res["fail"]) == 0 and len(res["console_errors"]) == 0 and len(res["page_errors"]) == 0
    with open(os.path.join(ROOT, "qa_portal_sso_result.json"), "w", encoding="utf-8") as f:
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
