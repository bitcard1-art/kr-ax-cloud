#!/usr/bin/env python3
"""KAMF MY 역할·진입 분기 — 로컬 QA.
 A) 일반 회원(customer) /account/?stay=1        → 기존 AX Cloud MY (KAMF MY 숨김)
 B) owner 역할 /account/?stay=1 (site 파라미터 없음) → KAMF 전용 MY
 C) 고객(customer) /account/?site=kamf&stay=1   → KAMF 전용 MY (캄프 유입)
 D) 관리자(admin) /account/?stay=1               → 기존 관리자 MY + KAMF MY 미리보기 카드
 E) 관리자(admin) /account/?site=kamf&stay=1     → KAMF 전용 MY (관리자 미리보기 배지)
"""
import json, os, functools, http.server, socketserver, threading

os.environ.setdefault("LD_LIBRARY_PATH", "/workspace/.libs/ext/usr/lib/x86_64-linux-gnu")
from playwright.sync_api import sync_playwright

ROOT = os.path.dirname(os.path.abspath(__file__))
PORT = 8127
CHROME = "/workspace/tools/chrome-headless-shell-linux64/chrome-headless-shell"
SCRATCH = "/workspace/work/.scratch"
GEO = json.load(open(os.path.join(SCRATCH, "geo_krsys.json"), encoding="utf-8"))
GEO["at"] = "2026-12-18T14:00:00Z"


class Handler(http.server.SimpleHTTPRequestHandler):
    def log_message(self, *a):
        pass


def serve():
    handler = functools.partial(Handler, directory=ROOT)
    socketserver.ThreadingTCPServer.allow_reuse_address = True
    httpd = socketserver.ThreadingTCPServer(("127.0.0.1", PORT), handler)
    threading.Thread(target=httpd.serve_forever, daemon=True).start()
    return httpd


def run_case(browser, name, url, roles, active, app_role, expect_kamf, extra=None):
    ctx = browser.new_context(viewport={"width": 1440, "height": 900}, device_scale_factor=1)
    page = ctx.new_page()
    errs = []
    page.on("console", lambda m: errs.append(m.text[:120]) if m.type == "error" else None)
    page.on("pageerror", lambda e: errs.append(str(e)[:120]))
    me = {
        "ok": True,
        "user": {"id": "00000000-0000-0000-0000-0000000000cc", "email": "qa-branch@example.com",
                 "email_confirmed_at": "2026-12-10T01:00:00Z", "created_at": "2026-12-10T01:00:00Z"},
        "profile": {"name": "김대표", "company": "주식회사 케이알시스", "country": "KR", "phone": "+82 10-1234-5678",
                    "preferred_lang": "ko", "created_at": "2026-12-10T01:00:00Z"},
        "roles": roles, "activeRole": active,
        "summary": {"inquiries_total": 0, "by_status": {}, "by_platform": {}}, "inquiries": [],
    }

    def mock(path, body):
        def handler(route, request=None, _b=body):
            route.fulfill(status=200, content_type="application/json", body=json.dumps(_b))
        page.route("**" + path + "*", handler)

    mock("/auth/v1/user", {"id": me["user"]["id"], "email": me["user"]["email"], "app_metadata": {"role": app_role}})
    mock("/v1/account/config", {"supabaseUrl": "https://gpuqbakwiktozqaidzck.supabase.co",
                                "supabaseAnonKey": "sb_publishable_qqJ_3RECSH-rzaYL_Nmh9A_0VFYF9-m",
                                "siteUrl": "https://cloud.aidodo.kr/account/", "roles": [], "roleOptions": []})
    mock("/v1/account/me", me)
    mock("/v1/account/inquiries", {"ok": True, "authenticated": True, "inquiries": [], "summary": me["summary"]})
    mock("/v1/geo/audit", GEO)
    mock("/v1/kamf/stores", {"ok": True, "count": 0, "stores": []})
    mock("/v1/delegation/tokens", {"ok": True, "count": 0, "grants": []})
    mock("/v1/delegation/actions", {"ok": True, "count": 0, "actions": []})
    mock("/v1/showcase/sync", {"ok": True, "entries": {"upserted": [], "deleted": []}, "profile": {"upserted": [], "deleted": []}})
    mock("/v1/account/earnings", {"ok": True, "summary": {}, "readiness": {"account": {"registered": False}, "tax": {"registered": False}}, "events": []})
    mock("/v1/account/invoices", {"ok": True, "invoices": []})
    page.add_init_script(
        """localStorage.setItem('aidodo.sso.session', JSON.stringify({
             access_token: 'qa-token', refresh_token: 'qa-refresh',
             expires_at: Date.now() + 3600 * 1000,
             user: { id: '00000000-0000-0000-0000-0000000000cc', email: 'qa-branch@example.com' }
           }));
           localStorage.setItem('aidodo.sso.lang', 'ko');
           localStorage.removeItem('aidodo.active.role');"""
    )
    page.goto(f"http://127.0.0.1:{PORT}/account/{url}", wait_until="domcontentloaded", timeout=60000)
    page.wait_for_selector("#dashView:not(.hidden)", timeout=20000)
    page.wait_for_timeout(1200)
    kamf = page.locator("#kamfMy").is_visible()
    ax = page.locator("#axMyBody").is_visible()
    ok = (kamf == expect_kamf) and (ax == (not expect_kamf)) and len(errs) == 0
    detail = f"kamf={kamf} ax={ax} errs={errs[:2]}"
    if expect_kamf:
        pill = page.locator("#kmRolePill").inner_text()
        detail += f" pill={pill}"
        if name.startswith("E"):
            ok = ok and ("관리자 미리보기" in pill)
    if name.startswith("D"):
        card = page.locator("[data-kamf-my-entry]").count()
        ok = ok and card >= 1
        detail += f" previewCard={card}"
    ctx.close()
    print(("PASS" if ok else "FAIL"), name, detail)
    return ok


def main():
    httpd = serve()
    out = []
    with sync_playwright() as p:
        browser = p.chromium.launch(executable_path=CHROME)
        out.append(run_case(browser, "A customer /account/?stay=1", "?stay=1", ["customer"], "customer", "customer", False))
        out.append(run_case(browser, "B owner /account/?stay=1", "?stay=1", ["owner"], "owner", "owner", True))
        out.append(run_case(browser, "C customer /account/?site=kamf&stay=1", "?site=kamf&stay=1", ["customer"], "customer", "customer", True))
        out.append(run_case(browser, "D admin /account/?stay=1", "?stay=1", ["admin", "owner", "customer"], "admin", "admin", False))
        out.append(run_case(browser, "E admin /account/?site=kamf&stay=1", "?site=kamf&stay=1", ["admin", "owner", "customer"], "admin", "admin", True))
        browser.close()
    httpd.shutdown()
    print("ALL_OK" if all(out) else "HAS_FAIL")


if __name__ == "__main__":
    main()
