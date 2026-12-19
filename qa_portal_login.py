#!/usr/bin/env python3
"""cloud.aidodo.kr/portal/ 로그인 전 진입점(P0-3) 로컬 QA.

검사: 비로그인 화면 상단 바 — ☰(#railOpenLogin) + Trade / Trade MY 바로가기 ·
      ☰ 클릭 → 서랍 열림(공개 링크만, 고객사 전용 메뉴 숨김) · 베일/✕/ESC 닫힘 ·
      로그인 후(is-app) 서랍에 5대 메뉴 그대로 표시 · 1440/390 가로 넘침 0 · 콘솔/페이지 에러 0.
API 는 Playwright route 로 고정 응답(실서버 호출 없음).
"""
import json, os, functools, http.server, socketserver, threading

os.environ.setdefault("LD_LIBRARY_PATH", "/workspace/.libs/ext/usr/lib/x86_64-linux-gnu")
from playwright.sync_api import sync_playwright

ROOT = os.path.dirname(os.path.abspath(__file__))
PORT = 8137
CHROME = "/workspace/tools/chrome-headless-shell-linux64/chrome-headless-shell"
OUT = "/workspace/downloads"

ME = {
    "tenant": {"name": "QA 고객사", "slug": "qa-tenant", "plan": "pro", "currency": "KRW",
               "status": "active", "portal": {"hint": "QA", "issued_at": "2026-12-19T00:00:00Z"}},
    "viewer": {"email": "qa@example.com"},
    "stats": {"awaiting_approval": 0, "processed_today": 0, "shadow_run": 0, "work_total": 0,
              "trace_total": 0, "ppr_modules": 0},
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

        def new_page(vp, token=None, lang="ko"):
            ctx = browser.new_context(viewport=vp, device_scale_factor=1)
            page = ctx.new_page()
            page.on("console", lambda m: res["console_errors"].append(m.text[:200]) if m.type == "error" else None)
            page.on("pageerror", lambda e: res["page_errors"].append(str(e)[:200]))

            def mock(path, body):
                def h(route, request=None, _b=body):
                    route.fulfill(status=200, content_type="application/json", body=json.dumps(_b))
                page.route("**" + path + "*", h)

            mock("/v1/platform/health", {"ok": True})
            mock("/v1/account/session", {"authenticated": False})
            mock("/v1/portal/me/work", {"work": [], "counts": {"all": 0}})
            mock("/v1/portal/me/ppr", {"ppr": []})
            mock("/v1/portal/me", ME)
            # 외부 통합계정 위젯 등은 이 QA 대상이 아니다
            page.route("https://**", lambda route: route.abort())

            seed = "localStorage.setItem('krx.portal.lang', '%s');" % lang
            if token:
                seed += "sessionStorage.setItem('krx.portal.token', '%s');" % token
            page.add_init_script(seed)
            page.goto(f"http://127.0.0.1:{PORT}/portal/index.html", wait_until="domcontentloaded", timeout=60000)
            page.wait_for_timeout(1200)
            return ctx, page

        # ── A. 1440 비로그인 ──────────────────────────────────────
        ctx, page = new_page({"width": 1440, "height": 900})
        page.wait_for_selector("#login:not(.hidden)", timeout=15000)
        check("A1 비로그인 → #login 표시 · #app 숨김", page.locator("#login").is_visible() and not page.locator("#app").is_visible())
        check("A2 로그인 화면 ☰ 버튼 표시", page.locator("#railOpenLogin").is_visible())
        tr = page.locator("#loginTrade")
        tm = page.locator("#loginTradeMy")
        check("A3 Trade 바로가기 표시 · href/target", tr.is_visible() and tr.get_attribute("href") == "https://trade.aidodo.kr/" and tr.get_attribute("target") == "_blank",
              tr.get_attribute("href"))
        check("A4 Trade MY 바로가기 표시 · href", tm.is_visible() and tm.get_attribute("href") == "https://trade.aidodo.kr/?my=1", tm.get_attribute("href"))
        ov = page.evaluate("() => ({sw: document.documentElement.scrollWidth, iw: innerWidth})")
        check("A5 1440 로그인 가로 넘침 0", ov["sw"] <= ov["iw"], ov)
        page.screenshot(path=os.path.join(OUT, "local-portal-login-1440.png"))

        page.locator("#railOpenLogin").click()
        page.wait_for_timeout(400)
        opened = page.evaluate("() => document.querySelector('#sideNav').classList.contains('open') && !document.querySelector('#railVeil').classList.contains('hidden')")
        check("A6 ☰ 클릭 → 서랍 열림 · 베일 표시", opened)
        check("A7 서랍 Trade / Trade MY 링크 표시",
              page.locator("#sideNav a[href='https://trade.aidodo.kr/']").is_visible() and page.locator("#navTradeMy").is_visible())
        vis_views = page.evaluate("() => [...document.querySelectorAll('#sideNav [data-view]')].filter(e => e.offsetParent !== null).length")
        check("A8 로그인 전 서랍: 고객사 전용 메뉴(대시보드 등) 숨김", vis_views == 0, vis_views)
        check("A9 로그인 전 서랍: 고객사 정보(side-foot) 숨김", not page.locator("#sideNav .side-foot").is_visible())
        tmb = page.locator("#navTradeMy").bounding_box()
        check("A10 서랍 Trade MY 링크가 뷰포트 안", tmb and 0 <= tmb["x"] and tmb["x"] + tmb["width"] <= 1440, tmb)
        page.screenshot(path=os.path.join(OUT, "local-portal-login-drawer-1440.png"))
        page.mouse.click(1430, 880)
        page.wait_for_timeout(400)
        check("A11 베일 클릭 → 서랍 닫힘", page.evaluate("() => !document.querySelector('#sideNav').classList.contains('open')"))
        page.locator("#railOpenLogin").click()
        page.wait_for_timeout(300)
        page.locator("#railClose").click()
        page.wait_for_timeout(300)
        check("A12 ✕ 클릭 → 서랍 닫힘", page.evaluate("() => !document.querySelector('#sideNav').classList.contains('open')"))
        ctx.close()

        # ── B. 390 비로그인 ──────────────────────────────────────
        ctx, page = new_page({"width": 390, "height": 844})
        page.wait_for_selector("#login:not(.hidden)", timeout=15000)
        check("B1 390 ☰ · Trade · Trade MY 표시",
              page.locator("#railOpenLogin").is_visible() and page.locator("#loginTrade").is_visible() and page.locator("#loginTradeMy").is_visible())
        ov = page.evaluate("() => ({sw: document.documentElement.scrollWidth, iw: innerWidth})")
        check("B2 390 로그인 가로 넘침 0", ov["sw"] <= ov["iw"], ov)
        for sel in ("#railOpenLogin", "#loginTrade", "#loginTradeMy"):
            bb = page.locator(sel).bounding_box()
            check(f"B3 {sel} 390 뷰포트 안", bb and bb["x"] >= 0 and bb["x"] + bb["width"] <= 390, bb)
        page.screenshot(path=os.path.join(OUT, "local-portal-login-390.png"))
        page.locator("#railOpenLogin").click()
        page.wait_for_timeout(400)
        check("B4 390 ☰ 클릭 → 서랍 열림", page.evaluate("() => document.querySelector('#sideNav').classList.contains('open')"))
        check("B5 390 서랍 Trade / Trade MY 링크 표시",
              page.locator("#sideNav a[href='https://trade.aidodo.kr/']").is_visible() and page.locator("#navTradeMy").is_visible())
        vis_views = page.evaluate("() => [...document.querySelectorAll('#sideNav [data-view]')].filter(e => e.offsetParent !== null).length")
        check("B6 390 로그인 전 서랍: 고객사 전용 메뉴 숨김", vis_views == 0, vis_views)
        ov2 = page.evaluate("() => ({sw: document.documentElement.scrollWidth, iw: innerWidth})")
        check("B7 390 서랍 열림 가로 넘침 0", ov2["sw"] <= ov2["iw"], ov2)
        page.screenshot(path=os.path.join(OUT, "local-portal-login-drawer-390.png"))
        ctx.close()

        # ── C. 로그인 후 — 서랍에 5대 메뉴 그대로(회귀) ─────────────
        ctx, page = new_page({"width": 1440, "height": 900}, token="qa-portal-token")
        try:
            page.wait_for_selector("#app:not(.hidden)", timeout=15000)
        except Exception:
            pass
        check("C1 로그인 → #app 표시 · body.is-app", page.locator("#app").is_visible() and page.evaluate("() => document.body.classList.contains('is-app')"))
        page.locator("#railOpen").click()
        page.wait_for_timeout(400)
        vis_views = page.evaluate("() => [...document.querySelectorAll('#sideNav button.nav-btn[data-view]')].filter(e => e.offsetParent !== null).length")
        check("C2 로그인 후 서랍: 6대 메뉴 표시", vis_views == 6, vis_views)
        check("C3 로그인 후 서랍: Trade / Trade MY 링크 유지",
              page.locator("#navTradeMy").is_visible() and page.locator("#sideNav a[href='https://trade.aidodo.kr/']").is_visible())
        check("C4 로그인 후 #login 숨김 · 상단 바 ☰ 숨김", not page.locator("#login").is_visible() and not page.locator("#railOpenLogin").is_visible())
        ov = page.evaluate("() => ({sw: document.documentElement.scrollWidth, iw: innerWidth})")
        check("C5 1440 앱 가로 넘침 0", ov["sw"] <= ov["iw"], ov)
        ctx.close()

        # ── D. EN 비로그인 ────────────────────────────────────────
        ctx, page = new_page({"width": 390, "height": 844}, lang="en")
        page.wait_for_selector("#login:not(.hidden)", timeout=15000)
        lt = page.locator("#loginTrade").inner_text()
        lmy = page.locator("#loginTradeMy").inner_text()
        check("D1 EN 라벨", ("Trade market" in lt) and ("Trade MY" in lmy), f"{lt} / {lmy}")
        ov = page.evaluate("() => ({sw: document.documentElement.scrollWidth, iw: innerWidth})")
        check("D2 EN 390 가로 넘침 0", ov["sw"] <= ov["iw"], ov)
        ctx.close()

        browser.close()
    httpd.shutdown()

    check("Z 콘솔 에러 0", len(res["console_errors"]) == 0, res["console_errors"][:3])
    check("Z 페이지 에러 0", len(res["page_errors"]) == 0, res["page_errors"][:3])
    res["ok"] = len(res["fail"]) == 0
    out = os.path.join(ROOT, "qa_portal_login_result.json")
    json.dump(res, open(out, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    print(("ALL_OK" if res["ok"] else "HAS_FAIL") + f" · {len(res['checks'])} checks · {out}")


if __name__ == "__main__":
    main()
