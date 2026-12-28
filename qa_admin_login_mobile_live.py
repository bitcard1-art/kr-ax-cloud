#!/usr/bin/env python3
"""cloud.aidodo.kr/admin/ → /account/ 통합 로그인 → /admin/ 복귀 — 라이브 검증 (360/390/412).

실측:
  L1 라이브 /admin/ 360·390·412 — viewport 잠금 · scrollWidth==innerWidth · 넘침 0 · 버튼/카드 잘림 0 · 입력창 16px
  L2 라이브 게스트 'SSO로 바로 들어가기 →' 클릭 → https://cloud.aidodo.kr/account/?site=admin&next=…/admin/…&lang=ko
  L3 라이브 /account/?site=admin 390 — 넘침 0 · viewport 잠금 · 로그인 카드 잘림 0 · 입력창 16px
  L4 로그인(모의 Supabase 토큰 + 모의 /v1/auth/session Set-Cookie Domain=aidodo.kr) → afterAuth 가 /admin/ 으로 location.replace
     → /admin/ 재진입 시 브라우저가 api.aidodo.kr/v1/account/session?probe=1 로 aidodo_sid 쿠키를 실제로 전송하는지(Cookie 헤더) 확인
     → 관리자 세션으로 자동 진입(#app 표시)
  L5 브라우저 쿠키 jar: aidodo_sid 가 domain .aidodo.kr · path / · httpOnly · secure · sameSite Lax 로 저장돼 cloud.aidodo.kr 요청에도 적용되는지
"""
import json, os, urllib.parse as up

os.environ.setdefault("LD_LIBRARY_PATH", "/workspace/.libs/ext/usr/lib/x86_64-linux-gnu")
from playwright.sync_api import sync_playwright

ROOT = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(ROOT, "qa", "_login_mobile")
DL = "/workspace/downloads"
os.makedirs(OUT, exist_ok=True); os.makedirs(DL, exist_ok=True)
CHROME = "/workspace/tools/chrome-headless-shell-linux64/chrome-headless-shell"
UA = "Mozilla/5.0 (Linux; Android 14; SM-S918B) AppleWebKit/537.36 (KHTML, like Gecko) SamsungBrowser/25.0 Chrome/121.0.0.0 Mobile Safari/537.36"
VP = "width=device-width, initial-scale=1, minimum-scale=1, maximum-scale=1, user-scalable=no, viewport-fit=cover"
ADMIN = "https://cloud.aidodo.kr/admin/"
ACCOUNT = "https://cloud.aidodo.kr/account/"

PROBE = r"""
() => {
  const vw = window.innerWidth, de = document.documentElement;
  const bad = [];
  for (const el of document.querySelectorAll('body *')) {
    const cs = getComputedStyle(el);
    if (cs.display === 'none' || cs.visibility === 'hidden' || el.closest('[hidden]')) continue;
    const r = el.getBoundingClientRect();
    if (r.width === 0 && r.height === 0) continue;
    if (r.right - vw > 0.5 || r.left < -0.5) bad.push({tag: el.tagName, id: el.id, cls: (el.className||'').toString().slice(0,40), left: Math.round(r.left), right: Math.round(r.right)});
  }
  const box = (sel) => {
    const e = document.querySelector(sel);
    if (!e) return null;
    const cs = getComputedStyle(e);
    if (cs.display === 'none') return null;
    const r = e.getBoundingClientRect();
    return {left: Math.round(r.left), right: Math.round(r.right), clippedRight: Math.max(0, Math.round(r.right - vw)), clippedLeft: Math.max(0, Math.round(-r.left))};
  };
  const key = document.querySelector('#keyInput, #loginEmail');
  return {
    vw, scrollWidth: de.scrollWidth, bodyScrollWidth: document.body.scrollWidth, overflowCount: bad.length, bad: bad.slice(0, 8),
    viewport: (document.querySelector('meta[name=viewport]') || {}).content || '',
    card: box('.login-card, .auth-card'), ssoEnter: box('#ssoEnter'), ssoLogin: box('#ssoLogin'), keyInput: box('#keyInput, #loginEmail'),
    inputFont: key ? getComputedStyle(key).fontSize : null,
    overflowX: getComputedStyle(de).overflowX, touchAction: getComputedStyle(document.body).touchAction,
  };
}
"""


def main():
    res = {"checks": [], "fail": [], "console_errors": [], "page_errors": []}

    def check(name, cond, detail=""):
        res["checks"].append({"name": name, "ok": bool(cond), "detail": str(detail)[:500]})
        if not cond:
            res["fail"].append(name)
        print(("PASS " if cond else "FAIL ") + name + ((" :: " + str(detail)[:400]) if detail and not cond else ""))

    with sync_playwright() as p:
        browser = p.chromium.launch(executable_path=CHROME, args=["--no-sandbox", "--disable-dev-shm-usage"])

        def new_ctx(vp):
            return browser.new_context(viewport=vp, device_scale_factor=2, is_mobile=True, has_touch=True, user_agent=UA)

        # ── L1: 라이브 admin 로그인 화면 (게스트) 360·390·412 ─────────────
        for w in (360, 390, 412):
            ctx = new_ctx({"width": w, "height": 844})
            page = ctx.new_page()
            errs = []
            page.on("console", lambda m: errs.append(m.text[:160]) if m.type == "error" and "status of 401" not in m.text and "status of 403" not in m.text else None)
            page.on("pageerror", lambda e: errs.append("PAGEERR " + str(e)[:160]))
            # 게스트 상태 고정: 라이브 probe 응답(미로그인) 그대로 허용 — 쿠키 없는 새 컨텍스트
            page.goto(ADMIN, wait_until="domcontentloaded", timeout=60000)
            page.wait_for_timeout(2500)
            pr = page.evaluate(PROBE)
            check(f"L1 {w} viewport 잠금", pr["viewport"] == VP, pr["viewport"])
            check(f"L1 {w} 넘침 0 (scrollWidth==innerWidth)", pr["scrollWidth"] == pr["vw"] and pr["overflowCount"] == 0, {"sw": pr["scrollWidth"], "vw": pr["vw"], "bad": pr["bad"]})
            check(f"L1 {w} SSO 버튼·카드 잘림 0", (pr["ssoEnter"] or {}).get("clippedRight", 1) == 0 and (pr["card"] or {}).get("clippedRight", 1) == 0 and (pr["ssoEnter"] or {}).get("clippedLeft", 1) == 0, {"card": pr["card"], "ssoEnter": pr["ssoEnter"]})
            check(f"L1 {w} 입력창 16px", pr["inputFont"] == "16px", pr["inputFont"])
            check(f"L1 {w} 가로 팬 잠금(overflow-x clip · touch-action pan-y)", pr["overflowX"] == "clip" and pr["touchAction"] == "pan-y", {"ox": pr["overflowX"], "ta": pr["touchAction"]})
            check(f"L1 {w} 콘솔 에러 0", len(errs) == 0, errs[:3])
            if w == 390:
                page.screenshot(path=os.path.join(DL, "cloud-admin-login-390.png"))
            if w == 360:
                page.screenshot(path=os.path.join(DL, "cloud-admin-login-360.png"))
            ctx.close()

        # ── L2·L3·L4·L5: 게스트 클릭 → 라이브 account → (모의) 로그인 → /admin/ 복귀 ──
        ctx = new_ctx({"width": 390, "height": 844})
        page = ctx.new_page()
        errs = []
        page.on("console", lambda m: errs.append(m.text[:160]) if m.type == "error" and "status of 401" not in m.text and "status of 403" not in m.text and "Failed to load resource" not in m.text else None)
        page.on("pageerror", lambda e: errs.append("PAGEERR " + str(e)[:160]))

        session_cookie_headers = []   # /v1/account/session 요청의 Cookie 헤더 (admin 페이지에서 api 로 보낸 것)
        account_requests = []
        admin_session_calls = {"n": 0}
        login_done = {"ok": False}

        # 모의: Supabase 비밀번호 로그인
        fake_token = {
            "access_token": "qa-fake-access-token", "token_type": "bearer", "expires_in": 3600,
            "refresh_token": "qa-fake-refresh-token",
            "user": {"id": "11111111-2222-3333-4444-555555555555", "email": "qa-admin@aidodo.kr"},
        }
        def on_token(route):
            route.fulfill(status=200, content_type="application/json", headers={
                "access-control-allow-origin": "https://cloud.aidodo.kr", "access-control-allow-credentials": "true"}, body=json.dumps(fake_token))
        page.route("**/auth/v1/token**", on_token)
        page.route("https://qa.supabase.co/auth/v1/settings", lambda r: r.fulfill(status=200, content_type="application/json", headers={
            "access-control-allow-origin": "https://cloud.aidodo.kr", "access-control-allow-credentials": "true"}, body=json.dumps({"external": {"google": False, "kakao": False}})))

        # 모의: POST /v1/auth/session — 실제 백엔드와 같은 Set-Cookie (Domain=aidodo.kr · Path=/ · HttpOnly · Secure · SameSite=Lax)
        sid_val = "aaaaaaaa-bbbb-cccc-dddd-eeeeeeeeeeee.qasignature"
        def on_auth_session(route):
            req = route.request
            if req.method == "OPTIONS":
                return route.fulfill(status=204, headers={
                    "access-control-allow-origin": "https://cloud.aidodo.kr",
                    "access-control-allow-credentials": "true",
                    "access-control-allow-methods": "GET, POST, OPTIONS",
                    "access-control-allow-headers": "authorization, content-type, accept",
                    "access-control-max-age": "600",
                })
            if req.method == "POST":
                login_done["ok"] = True
                route.fulfill(status=200, content_type="application/json", headers={
                    "access-control-allow-origin": "https://cloud.aidodo.kr",
                    "access-control-allow-credentials": "true",
                    "set-cookie": f"aidodo_sid={sid_val}; Path=/; HttpOnly; Secure; SameSite=Lax; Max-Age=2592000; Domain=aidodo.kr",
                }, body=json.dumps({"ok": True, "authenticated": True, "user": {"id": fake_token["user"]["id"], "email": fake_token["user"]["email"], "isAdmin": True}}))
            else:
                route.fulfill(status=200, content_type="application/json", headers={
                    "access-control-allow-origin": "https://cloud.aidodo.kr", "access-control-allow-credentials": "true"}, body=json.dumps({"ok": True, "authenticated": False}))
        page.route("**/v1/auth/session*", on_auth_session)

        # 모의: GET /v1/account/session — admin 페이지가 쿠키로 부르는 경로. Cookie 헤더를 기록하고 관리자로 응답.
        def on_account_session(route):
            req = route.request
            cookie = req.headers.get("cookie", "")
            account_requests.append({"url": req.url, "cookie_has_sid": "aidodo_sid=" in cookie})
            if "probe=1" in req.url and "aidodo_sid=" in cookie and "admin" in page.url:
                admin_session_calls["n"] += 1
                return route.fulfill(status=200, content_type="application/json", headers={
                    "access-control-allow-origin": "https://cloud.aidodo.kr", "access-control-allow-credentials": "true"},
                    body=json.dumps({"ok": True, "authenticated": True, "user": {"id": fake_token["user"]["id"], "email": fake_token["user"]["email"], "name": "QA 관리자", "isAdmin": True},
                                     "roles": ["admin"], "activeRole": "admin"}))
            route.fulfill(status=200, content_type="application/json", headers={
                "access-control-allow-origin": "https://cloud.aidodo.kr", "access-control-allow-credentials": "true"},
                body=json.dumps({"ok": True, "authenticated": False, "probe": True}))
        page.route("**/v1/account/session*", on_account_session)

        def on_overview(route):
            route.fulfill(status=200, content_type="application/json", headers={
                "access-control-allow-origin": "https://cloud.aidodo.kr", "access-control-allow-credentials": "true"},
                body=json.dumps({"time": "2026-12-28T12:00:00Z", "warnings": [], "tenants": {"items": [], "total": 0}, "stats": {}, "platforms": [],
                                 "members": {"total": 0}, "inquiries": {"total": 0}}))
        page.route("**/v1/platform/overview*", on_overview)

        # 그 밖의 API 는 조용히 빈 응답(로그인 복귀 검증에 필요한 것만 위에서 처리)
        def on_other_api(route):
            url = route.request.url
            if "/v1/account/session" in url or "/v1/auth/session" in url or "/v1/platform/overview" in url:
                return route.fallback()
            h = {"access-control-allow-origin": "https://cloud.aidodo.kr", "access-control-allow-credentials": "true"}
            if "/v1/account/config" in url:
                body = {"ok": True, "roles": [], "supabaseUrl": "https://qa.supabase.co", "supabaseKey": "qa-anon", "anonKey": "qa-anon"}
            else:
                body = {"ok": True, "items": [], "total": 0, "stats": {}, "summary": {}}
            route.fulfill(status=200, content_type="application/json", headers=h, body=json.dumps(body))
        page.route("https://api.aidodo.kr/v1/**", on_other_api)

        page.goto(ADMIN, wait_until="domcontentloaded", timeout=60000)
        page.wait_for_timeout(2500)
        check("L2 시작: /admin/ 게스트 SSO 버튼 표시", page.locator("#ssoEnter").is_visible(), page.url)
        page.locator("#ssoEnter").click()
        page.wait_for_timeout(2500)
        u = up.urlparse(page.url)
        q = up.parse_qs(u.query)
        check("L2 게스트 클릭 → 라이브 통합 로그인 화면 이동", u.scheme == "https" and u.netloc == "cloud.aidodo.kr" and u.path == "/account/", page.url)
        check("L2 URL 파라미터 site=admin · next=/admin/ · lang=ko", q.get("site") == ["admin"] and q.get("next") == [ADMIN] and q.get("lang") == ["ko"], page.url)
        page.wait_for_timeout(1500)
        pr = page.evaluate(PROBE)
        check("L3 라이브 /account/ 390 넘침 0", pr["scrollWidth"] == pr["vw"] and pr["overflowCount"] == 0, {"sw": pr["scrollWidth"], "vw": pr["vw"], "bad": pr["bad"]})
        check("L3 라이브 /account/ viewport 잠금", pr["viewport"] == VP, pr["viewport"])
        check("L3 라이브 /account/ 카드 잘림 0 · 입력창 16px", (pr["card"] or {}).get("clippedRight", 1) == 0 and pr["inputFont"] == "16px", {"card": pr["card"], "font": pr["inputFont"]})
        page.screenshot(path=os.path.join(DL, "cloud-account-login-390.png"))

        # 모의 로그인 입력
        page.locator("#loginEmail").fill("qa-admin@aidodo.kr")
        page.locator("#loginPassword").fill("qa-fake-password-123")
        page.locator("#loginSubmit").click()
        page.wait_for_timeout(3500)
        check("L4 로그인 후 /admin/ 으로 복귀(location.replace next)", page.url == ADMIN, page.url)
        check("L4 establishSso POST /v1/auth/session 호출됨", login_done["ok"])
        cookies = ctx.cookies("https://cloud.aidodo.kr/admin/")
        sid = next((c for c in cookies if c["name"] == "aidodo_sid"), None)
        check("L5 aidodo_sid 쿠키가 cloud.aidodo.kr 요청에 적용(domain aidodo.kr · path / · httpOnly · secure · Lax)",
              bool(sid) and sid["domain"].lstrip(".") == "aidodo.kr" and sid["path"] == "/" and sid["httpOnly"] and sid["secure"] and sid["sameSite"] == "Lax", sid)
        check("L4 /admin/ 재진입 → api /v1/account/session 에 쿠키 실제 전송", admin_session_calls["n"] > 0 and any(r["cookie_has_sid"] for r in account_requests), {"calls": admin_session_calls, "reqs": account_requests})
        app_ok = page.locator("#app").is_visible() and not page.locator("#login").is_visible()
        check("L4 관리자 세션(쿠키)으로 키 없이 자동 진입", app_ok, page.url)
        page.screenshot(path=os.path.join(DL, "cloud-admin-after-sso-390.png"))
        # 로그인 복귀 화면 390 넘침 0
        sw = page.evaluate("() => ({sw: document.documentElement.scrollWidth, iw: innerWidth})")
        check("L4 /admin/ 진입 후 390 넘침 0", sw["sw"] <= sw["iw"], sw)
        res["console_errors"] = errs
        ctx.close()
        browser.close()

    res["ok"] = len(res["fail"]) == 0 and len(res["console_errors"]) == 0 and len(res["page_errors"]) == 0
    with open(os.path.join(ROOT, "qa_admin_login_mobile_live_result.json"), "w", encoding="utf-8") as f:
        json.dump(res, f, ensure_ascii=False, indent=1)
    print("TOTAL", len(res["checks"]), "FAIL", len(res["fail"]), "CONSOLE", len(res["console_errors"]), "PAGEERR", len(res["page_errors"]))
    if res["fail"]:
        print("FAILED:", res["fail"])
    if res["console_errors"]:
        print("CONSOLE:", res["console_errors"][:6])
    return 0 if res["ok"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
