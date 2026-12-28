#!/usr/bin/env python3
"""cloud.aidodo.kr/admin/ · /account/ 통합 로그인 — 모바일 화면 고정·로그인 동선 QA (로컬 + 라이브).

검사:
  M1 360/390/412 — viewport 메타 잠금 · 문서 가로 넘침 0 · 화면 밖으로 나가는 요소 0
  M2 SSO 박스 버튼·로그인 카드 잘림 0 (버튼 right <= viewport)
  M3 입력창 font-size 16px (모바일 자동 확대 차단)
  M4 게스트 'SSO로 바로 들어가기 →' → 통합 로그인 화면으로 곧장 이동(site=admin · next=/admin/ · lang)
  M5 비관리자 '관리자 계정으로 로그인 →' 링크 동일 URL
  M6 관리자 세션 → 키 없이 자동 진입 (모의 API)
  A1 /account/?site=admin 로그인 화면 360/390/412 넘침 0 · viewport 잠금
"""
import json, os, functools, http.server, socketserver, threading, urllib.parse as up

os.environ.setdefault("LD_LIBRARY_PATH", "/workspace/.libs/ext/usr/lib/x86_64-linux-gnu")
from playwright.sync_api import sync_playwright

ROOT = os.path.dirname(os.path.abspath(__file__))
PORT = 8137
CHROME = "/workspace/tools/chrome-headless-shell-linux64/chrome-headless-shell"
OUT = os.path.join(ROOT, "qa", "_login_mobile")
os.makedirs(OUT, exist_ok=True)
UA = "Mozilla/5.0 (Linux; Android 14; SM-S918B) AppleWebKit/537.36 (KHTML, like Gecko) SamsungBrowser/25.0 Chrome/121.0.0.0 Mobile Safari/537.36"
VP = "width=device-width, initial-scale=1, minimum-scale=1, maximum-scale=1, user-scalable=no, viewport-fit=cover"

PROBE = r"""
() => {
  const vw = window.innerWidth;
  const de = document.documentElement;
  const bad = [];
  for (const el of document.querySelectorAll('body *')) {
    const cs = getComputedStyle(el);
    if (cs.display === 'none' || cs.visibility === 'hidden' || el.closest('[hidden]')) continue;
    const r = el.getBoundingClientRect();
    if (r.width === 0 && r.height === 0) continue;
    if (r.right - vw > 0.5 || r.left < -0.5) {
      bad.push({tag: el.tagName, id: el.id, cls: (el.className || '').toString().slice(0, 50), left: Math.round(r.left), right: Math.round(r.right)});
    }
  }
  const box = (sel) => {
    const e = document.querySelector(sel);
    if (!e || !e.offsetParent && getComputedStyle(e).position !== 'fixed') return null;
    const r = e.getBoundingClientRect();
    const cs = getComputedStyle(e);
    if (cs.display === 'none') return null;
    return {left: Math.round(r.left), right: Math.round(r.right), w: Math.round(r.width), clippedRight: Math.max(0, Math.round(r.right - vw)), clippedLeft: Math.max(0, Math.round(-r.left))};
  };
  const key = document.querySelector('#keyInput');
  return {
    vw, scrollWidth: de.scrollWidth, bodyScrollWidth: document.body.scrollWidth,
    overflowCount: bad.length, bad: bad.slice(0, 10),
    viewport: (document.querySelector('meta[name=viewport]') || {}).content || '',
    card: box('.login-card, .auth-card'), ssoBox: box('#ssoBox'), ssoEnter: box('#ssoEnter'),
    ssoLogin: box('#ssoLogin'), keyInput: box('#keyInput'), alert: box('#loginAlert'),
    inputFont: key ? getComputedStyle(key).fontSize : null,
    overflowX: getComputedStyle(de).overflowX,
    touchAction: getComputedStyle(document.body).touchAction,
  };
}
"""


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
        res["checks"].append({"name": name, "ok": bool(cond), "detail": str(detail)[:400]})
        if not cond:
            res["fail"].append(name)
        print(("PASS " if cond else "FAIL ") + name + ((" :: " + str(detail)[:300]) if detail and not cond else ""))

    with sync_playwright() as p:
        browser = p.chromium.launch(executable_path=CHROME, args=["--no-sandbox", "--disable-dev-shm-usage"])

        def new_page(kind="guest", vp=None):
            ctx = browser.new_context(viewport=vp or {"width": 390, "height": 844}, device_scale_factor=2, is_mobile=True, has_touch=True, user_agent=UA)
            page = ctx.new_page()
            page.on("console", lambda m: res["console_errors"].append(m.text[:200]) if (m.type == "error" and "status of 401" not in m.text and "status of 403" not in m.text and "ERR_FAILED" not in m.text) else None)
            page.on("pageerror", lambda e: res["page_errors"].append(str(e)[:200]))

            def fulfill(route, body, status=200):
                route.fulfill(status=status, content_type="application/json", body=json.dumps(body))

            page.route("**/health", lambda r: fulfill(r, {"ok": True, "service": "b2b-aidodo-api", "version": "qa"}))
            page.route("**/v1/account/session*", lambda r: fulfill(r, (
                {"ok": True, "authenticated": False, "probe": True} if kind == "guest" else
                {"ok": True, "authenticated": True, "user": {"email": "staff@example.com", "isAdmin": True}} if kind == "admin" else
                {"ok": True, "authenticated": True, "user": {"email": "user@example.com", "isAdmin": False}}
            )))
            page.route("**/v1/auth/session", lambda r: fulfill(r, {"ok": True, "authenticated": False}))
            page.route("**/v1/platform/overview*", lambda r: fulfill(r, (
                {"time": "2026-12-28T01:00:00Z", "warnings": [], "tenants": {"items": [], "total": 0}, "stats": {}, "platforms": [], "members": {"total": 0}, "inquiries": {"total": 0}}
                if kind == "admin" else {"ok": False, "error": "admin_required"}), 200 if kind == "admin" else 401))
            page.route("**/v1/platform/**", lambda r: fulfill(r, {"ok": True, "items": [], "total": 0, "inquiries": [], "trace": []}))
            page.route("**/v1/admin/**", lambda r: fulfill(r, {"ok": True, "items": [], "total": 0}))
            page.route("**/v1/account/config*", lambda r: fulfill(r, {"ok": True, "roles": []}))
            page.route("**/v1/account/roles*", lambda r: fulfill(r, {"ok": True, "roles": []}))
            page.route("**/v1/geo/**", lambda r: fulfill(r, {"ok": True, "items": []}))
            page.route("**/v1/public/**", lambda r: fulfill(r, {"ok": True}))
            page.route("**/v1/kamf/**", lambda r: fulfill(r, {"ok": True, "items": [], "stores": []}))
            page.route("**/v1/bpo/**", lambda r: fulfill(r, {"ok": True, "items": []}))
            page.route("**/v1/billing/**", lambda r: fulfill(r, {"ok": True, "items": []}))
            page.route("**/v1/db/**", lambda r: fulfill(r, {"ok": True, "stats": {}}))
            page.route("**/v1/cs/**", lambda r: fulfill(r, {"ok": True, "items": []}))
            page.route("**/v1/showcase/**", lambda r: fulfill(r, {"ok": True, "items": []}))
            page.route("**/v1/pro/**", lambda r: fulfill(r, {"ok": True, "items": []}))
            page.route("**/v1/pay/**", lambda r: fulfill(r, {"ok": True, "items": []}))
            page.route("**/v1/dodo/**", lambda r: fulfill(r, {"ok": True, "items": [], "summary": {}}))
            page.route("**/v1/g2b/**", lambda r: fulfill(r, {"ok": True, "items": []}))
            # 통합 로그인 화면으로 나가는 이동은 실제 라이브 대신 빈 문서로 가로채 URL 만 확인
            page.route("https://cloud.aidodo.kr/account/**", lambda r: r.fulfill(status=200, content_type="text/html", body="<!doctype html><title>account-stub</title>ok"))
            return ctx, page

        # ── 로컬: 관리자 로그인 화면 360/390/412 ───────────────
        for w in (360, 390, 412):
            ctx, page = new_page("guest", {"width": w, "height": 844})
            page.goto(f"http://127.0.0.1:{PORT}/admin/", wait_until="domcontentloaded", timeout=60000)
            page.wait_for_timeout(1800)
            pr = page.evaluate(PROBE)
            check(f"M1 {w} viewport 메타 잠금", pr["viewport"] == VP, pr["viewport"])
            check(f"M1 {w} 문서 넘침 0", pr["scrollWidth"] <= pr["vw"] and pr["overflowCount"] == 0, {"sw": pr["scrollWidth"], "vw": pr["vw"], "bad": pr["bad"]})
            check(f"M2 {w} SSO 버튼·카드 잘림 0", (pr["ssoEnter"] or {}).get("clippedRight", 1) == 0 and (pr["card"] or {}).get("clippedRight", 1) == 0 and (pr["ssoEnter"] or {}).get("clippedLeft", 1) == 0, {"card": pr["card"], "ssoEnter": pr["ssoEnter"]})
            check(f"M3 {w} 입력창 16px", pr["inputFont"] == "16px", pr["inputFont"])
            shot = os.path.join(OUT, f"local-admin-{w}.png")
            page.screenshot(path=shot, full_page=False)
            if w == 390:
                # 게스트: 'SSO로 바로 들어가기 →' → 통합 로그인 화면으로 곧장 이동
                page.locator("#ssoEnter").click()
                page.wait_for_timeout(800)
                u = page.url
                qs = up.parse_qs(up.urlparse(u).query)
                expect_next = f"http://127.0.0.1:{PORT}/admin/"
                check("M4 게스트 클릭 → 통합 로그인 화면 이동", u.startswith("https://cloud.aidodo.kr/account/") and qs.get("site") == ["admin"] and qs.get("next") == [expect_next] and qs.get("lang") == ["ko"], u)
                page.go_back()
                page.wait_for_timeout(1200)
            ctx.close()

        # ── 로컬: 비관리자 — '관리자 계정으로 로그인 →' 링크 ─────
        ctx, page = new_page("nonadmin", {"width": 390, "height": 844})
        page.goto(f"http://127.0.0.1:{PORT}/admin/", wait_until="domcontentloaded", timeout=60000)
        page.wait_for_timeout(1800)
        href = page.locator("#ssoLogin").get_attribute("href") if page.locator("#ssoLogin").count() else ""
        qs = up.parse_qs(up.urlparse(href or "").query)
        check("M5 비관리자 링크 → 통합 로그인 화면(next=/admin/)", (href or "").startswith("https://cloud.aidodo.kr/account/") and qs.get("site") == ["admin"] and qs.get("next") == [f"http://127.0.0.1:{PORT}/admin/"], href)
        pr = page.evaluate(PROBE)
        check("M5 비관리자 390 넘침 0 · 링크 잘림 0", pr["scrollWidth"] <= pr["vw"] and (pr["ssoLogin"] or {}).get("clippedRight", 1) == 0, {"sw": pr["scrollWidth"], "bad": pr["bad"], "ssoLogin": pr["ssoLogin"]})
        page.screenshot(path=os.path.join(OUT, "local-admin-nonadmin-390.png"), full_page=False)
        ctx.close()

        # ── 로컬: 관리자 세션 → 자동 진입 ─────────────────────
        ctx, page = new_page("admin", {"width": 390, "height": 844})
        page.goto(f"http://127.0.0.1:{PORT}/admin/", wait_until="domcontentloaded", timeout=60000)
        page.wait_for_timeout(2600)
        check("M6 관리자 SSO → 키 없이 자동 진입", page.locator("#app").is_visible() and not page.locator("#login").is_visible())
        ctx.close()

        # ── 로컬: /account/?site=admin 로그인 화면 ────────────
        for w in (360, 390, 412):
            ctx, page = new_page("guest", {"width": w, "height": 844})
            page.goto(f"http://127.0.0.1:{PORT}/account/?site=admin&next=" + up.quote(f"https://cloud.aidodo.kr/admin/", safe="") + "&lang=ko", wait_until="domcontentloaded", timeout=60000)
            page.wait_for_timeout(2200)
            pr = page.evaluate(PROBE)
            check(f"A1 {w} account viewport 잠금", pr["viewport"] == VP, pr["viewport"])
            check(f"A1 {w} account 넘침 0", pr["scrollWidth"] <= pr["vw"] and pr["overflowCount"] == 0, {"sw": pr["scrollWidth"], "vw": pr["vw"], "bad": pr["bad"]})
            check(f"A1 {w} account 카드 잘림 0", (pr["card"] or {}).get("clippedRight", 1) == 0, pr["card"])
            page.screenshot(path=os.path.join(OUT, f"local-account-{w}.png"), full_page=False)
            ctx.close()

        browser.close()
    httpd.shutdown()

    res["ok"] = len(res["fail"]) == 0 and len(res["console_errors"]) == 0 and len(res["page_errors"]) == 0
    with open(os.path.join(ROOT, "qa_admin_login_mobile_result.json"), "w", encoding="utf-8") as f:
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
