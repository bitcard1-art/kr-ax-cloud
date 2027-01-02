#!/usr/bin/env python3
"""account/ 연결된 로그인 수단(계정 설정 → 소셜 계정 연결) — 로컬 목 검증 (2026-12-19).

검사
 1) 1440·390: identities(email+google) → 4행(이메일·Google 연결됨 / 카카오·네이버 준비 중), 연결 해제 버튼, 넘침 0, 스크린샷.
 2) 신원 1개: 연결 해제 버튼 없음·마지막 수단 안내, 이메일 미연결 안내.
 3) 신원 1개(email) + google 활성: Google '연결하기' → GET /auth/v1/user/identities/authorize
    (Bearer·apikey·provider=google·redirect_to=…?all=1·skip_http_redirect=true) → mock Google 이동 → sessionStorage 표시.
    연결 콜백(#access_token, all=1) → 계정 설정에 머물며 성공 안내·identities 2개·표시 제거(역할 화면으로 튕기지 않음).
 4) 연결 오류 콜백: identity_already_exists(다른 계정/이 계정)·access_denied(취소) → 로그인 화면 대신 대시보드 안내.
 5) 연결 해제: 확인 대화상자 → DELETE /auth/v1/user/identities/{id} → 성공 안내·1개로 감소.
    single_identity_not_deletable · manual_linking_disabled 오류 문구.
 6) 5개국어(ko·en·ja·vi·zh) 문구·넘침 0.
 7) SSO 쿠키 전용(ssoOnly) → 연결 관리 안내.
 8) ☰ 사이드 서랍 '연결된 계정' → #identitiesPanel 이동.
모든 응답은 목이며 실제 Supabase/API 계정·연결은 건드리지 않는다.
"""
import os, sys, json, threading, http.server, socketserver, functools, urllib.parse

os.environ.setdefault("LD_LIBRARY_PATH", "/workspace/.libs/ext/usr/lib/x86_64-linux-gnu")
from playwright.sync_api import sync_playwright

CHROME = "/workspace/tools/chrome-headless-shell-linux64/chrome-headless-shell"
ROOT = "/workspace/work/kr-ax-cloud"
PORT = 8124
BASE = f"http://127.0.0.1:{PORT}/account/"
OUT = "/workspace/downloads"
RESULT = "/workspace/work/kr-ax-cloud/qa_account_identities_result.json"
SUPA = "https://gpuqbakwiktozqaidzck.supabase.co"
ANON = "sb_publishable_qqJ_3RECSH-rzaYL_Nmh9A_0VFYF9-m"

EMAIL = "qa-ident@example.com"
GOOGLE_EMAIL = "qa.google@gmail.com"
USER_ID = "00000000-0000-0000-0000-00000000d1"
ID_EMAIL = {"identity_id": "11111111-1111-4111-8111-111111111111", "id": "11111111-1111-4111-8111-111111111111",
            "user_id": USER_ID, "provider": "email",
            "identity_data": {"email": EMAIL, "email_verified": True, "sub": USER_ID},
            "created_at": "2026-12-10T01:00:00Z", "last_sign_in_at": "2026-12-19T01:00:00Z", "updated_at": "2026-12-19T01:00:00Z"}
ID_GOOGLE = {"identity_id": "22222222-2222-4222-8222-222222222222", "id": "google-sub-qa-001",
             "user_id": USER_ID, "provider": "google",
             "identity_data": {"email": GOOGLE_EMAIL, "email_verified": True, "name": "QA Google",
                               "full_name": "QA Google", "sub": "google-sub-qa-001"},
             "created_at": "2026-12-18T01:00:00Z", "last_sign_in_at": "2026-12-18T01:00:00Z", "updated_at": "2026-12-18T01:00:00Z"}


def me_payload(roles=None):
    return {
        "ok": True,
        "user": {"id": USER_ID, "email": EMAIL, "email_confirmed_at": "2026-12-10T01:00:00Z",
                 "created_at": "2026-12-10T01:00:00Z"},
        "profile": {"name": "김대표", "company": "주식회사 케이알시스", "country": "KR", "phone": "+82 10-1234-5678",
                    "preferred_lang": "ko", "created_at": "2026-12-10T01:00:00Z"},
        "roles": roles if roles is not None else ["customer"], "activeRole": (roles or ["customer"])[0],
        "summary": {"inquiries_total": 0, "by_status": {}, "by_platform": {}}, "inquiries": [],
    }


def user_payload(identities):
    return {"id": USER_ID, "aud": "authenticated", "email": EMAIL, "app_metadata": {"provider": "email", "providers": ["email"]},
            "user_metadata": {}, "created_at": "2026-12-10T01:00:00Z", "identities": identities}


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
    res = {"checks": [], "fail": [], "console_errors": [], "page_errors": [], "shots": []}

    def check(name, cond, detail=""):
        res["checks"].append({"name": name, "ok": bool(cond), "detail": str(detail)[:400]})
        if not cond:
            res["fail"].append(name)
        print(("PASS " if cond else "FAIL ") + name + (("" if cond else " :: " + str(detail)[:240])))

    with sync_playwright() as p:
        browser = p.chromium.launch(executable_path=CHROME, args=["--no-sandbox", "--disable-dev-shm-usage"])

        def new_ctx(state, vp=None, lang="ko", authed=True, roles=None, link_pending=None):
            ctx = browser.new_context(viewport=vp or {"width": 1440, "height": 900}, device_scale_factor=1, locale="ko-KR")
            page = ctx.new_page()
            page.on("console", lambda m: res["console_errors"].append(m.text[:200])
                    if (m.type == "error" and "status of 422" not in m.text and "status of 403" not in m.text) else None)
            page.on("pageerror", lambda e: res["page_errors"].append(str(e)[:200]))
            page.on("dialog", lambda d: d.accept())

            def headers(route):
                o = route.request.headers.get("origin") or f"http://127.0.0.1:{PORT}"
                return {"Access-Control-Allow-Origin": o, "Access-Control-Allow-Credentials": "true",
                        "Access-Control-Allow-Headers": "authorization, apikey, content-type, accept, x-aidodo-role",
                        "Access-Control-Allow-Methods": "GET, POST, PATCH, PUT, DELETE, OPTIONS"}

            def fulfill(route, status=200, body=None, extra=None):
                h = headers(route)
                if route.request.method == "OPTIONS":
                    return route.fulfill(status=204, headers=h)
                h["Content-Type"] = "application/json"
                if extra:
                    h.update(extra)
                route.fulfill(status=status, headers=h, body=json.dumps(body if body is not None else {}))

            def api_handler(route):
                req = route.request
                u = urllib.parse.urlparse(req.url)
                path, qs = u.path, urllib.parse.parse_qs(u.query)
                state["api_log"].append({"method": req.method, "path": path, "auth": req.headers.get("authorization", "")})
                if req.method == "OPTIONS":
                    return fulfill(route)
                if path == "/v1/account/config":
                    return fulfill(route, 200, {"ok": True, "supabaseUrl": SUPA, "supabaseAnonKey": ANON,
                                                "siteUrl": "https://cloud.aidodo.kr/account/", "roles": [], "roleOptions": []})
                if path == "/v1/account/me":
                    return fulfill(route, 200, me_payload(roles))
                if path == "/v1/auth/session":
                    return fulfill(route, 200, {"authenticated": True, "site": "cloud"})
                if path == "/v1/account/session":
                    probe = state.get("probe")
                    if probe and qs.get("probe"):
                        return fulfill(route, 200, probe)
                    return fulfill(route, 200, {"authenticated": False})
                if path == "/v1/account/inquiries":
                    return fulfill(route, 200, {"ok": True, "authenticated": True, "inquiries": [], "summary": {"by_platform": {}}})
                if path == "/v1/showcase/sync":
                    return fulfill(route, 200, {"ok": True, "entries": {"upserted": [], "deleted": []},
                                                "profile": {"upserted": [], "deleted": []}, "records": []})
                if path == "/v1/account/earnings":
                    return fulfill(route, 200, {"ok": True, "summary": {}, "readiness": {"account": {"registered": False}, "tax": {"registered": False}}, "events": []})
                if path == "/v1/account/invoices":
                    return fulfill(route, 200, {"ok": True, "invoices": []})
                if path == "/v1/account/settlements":
                    return fulfill(route, 200, {"ok": True, "settlements": []})
                if path == "/v1/account/settlement-accounts":
                    return fulfill(route, 200, {"ok": True, "count": 0, "accounts": []})
                if path == "/v1/account/tax-profile":
                    return fulfill(route, 200, {"ok": True, "profile": None})
                if path == "/v1/account/sessions":
                    return fulfill(route, 200, {"ok": True, "sessions": []})
                if path == "/v1/wallet":
                    return fulfill(route, 200, {"ok": True, "balance": 0, "ledger": [], "entries": []})
                if path == "/v1/delegation/tokens":
                    return fulfill(route, 200, {"ok": True, "count": 0, "grants": [], "tokens": []})
                if path == "/v1/delegation/actions":
                    return fulfill(route, 200, {"ok": True, "count": 0, "actions": []})
                if path == "/v1/geo/audit":
                    return fulfill(route, 200, {"ok": False, "error": "no_audit"})
                return fulfill(route, 200, {"ok": True})

            def supa_handler(route):
                req = route.request
                u = urllib.parse.urlparse(req.url)
                path = u.path
                state["supa_log"].append({"method": req.method, "path": path, "query": u.query,
                                          "auth": req.headers.get("authorization", ""), "apikey": req.headers.get("apikey", "")})
                if req.method == "OPTIONS":
                    return fulfill(route)
                if path == "/auth/v1/settings":
                    return fulfill(route, 200, {"external": {"google": state.get("google", True), "kakao": state.get("kakao", False),
                                                             "naver": state.get("naver", False), "email": True}})
                if path == "/auth/v1/user" and req.method == "GET":
                    state["auth_user_calls"] += 1
                    if state.get("user_error"):
                        return fulfill(route, 500, {"msg": "boom"})
                    return fulfill(route, 200, state["auth_user"])
                if path == "/auth/v1/user/identities/authorize":
                    state["authorize_url"] = req.url
                    state["authorize_headers"] = dict(req.headers)
                    if state.get("authorize_error"):
                        return fulfill(route, state.get("authorize_status", 403), state["authorize_error"])
                    return fulfill(route, 200, {"url": "https://accounts.google.com/mock-link?state=qa"})
                if path.startswith("/auth/v1/user/identities/") and req.method == "DELETE":
                    ident_id = path.rsplit("/", 1)[-1]
                    state["delete_calls"].append({"id": ident_id, "auth": req.headers.get("authorization", "")})
                    if state.get("delete_error"):
                        return fulfill(route, state.get("delete_status", 422), state["delete_error"])
                    state["auth_user"]["identities"] = [it for it in state["auth_user"]["identities"]
                                                        if it.get("identity_id") != ident_id]
                    return fulfill(route, 200, {})
                if path.startswith("/auth/v1/logout"):
                    return fulfill(route, 204)
                return fulfill(route, 200, {})

            page.route("https://api.aidodo.kr/**", api_handler)
            page.route("https://b2b-aidodo-api.onrender.com/**", api_handler)
            page.route(f"{SUPA}/**", supa_handler)
            page.route("https://accounts.google.com/**",
                       lambda r: r.fulfill(status=200, content_type="text/html; charset=utf-8",
                                           body="<html><head><title>MOCK GOOGLE</title></head><body>mock google consent</body></html>"))
            page.route("https://b2b.aidodo.kr/**",
                       lambda r: r.fulfill(status=200, content_type="text/html; charset=utf-8", body="<html><body>B2B land</body></html>"))

            init = [
                f"localStorage.setItem('aidodo.sso.lang', '{lang}');",
                "localStorage.removeItem('aidodo.active.role');",
            ]
            if authed:
                init.append("localStorage.setItem('aidodo.sso.session', JSON.stringify({access_token:'mock-access-token', "
                            "refresh_token:'mock-refresh-token', expires_at: Date.now()+3600*1000, "
                            f"user:{{id:'{USER_ID}', email:'{EMAIL}'}}}}));")
            else:
                init.append("localStorage.removeItem('aidodo.sso.session');")
            if link_pending:
                init.append("sessionStorage.setItem('aidodo.sso.link', JSON.stringify({provider:'%s', at:%d}));"
                            % (link_pending, int(__import__("time").time() * 1000)))
            page.add_init_script("".join(init))
            return ctx, page

        def fresh_state(identities, **kw):
            st = {"auth_user": user_payload(identities), "api_log": [], "supa_log": [], "auth_user_calls": 0,
                  "delete_calls": [], "authorize_url": "", "authorize_headers": {}}
            st.update(kw)
            return st

        # ── 1) 1440·390: email+google 연결됨 / kakao·naver 준비 중 ──
        for tag, vp in (("1440", {"width": 1440, "height": 900}), ("390", {"width": 390, "height": 844})):
            st = fresh_state([ID_EMAIL, ID_GOOGLE])
            ctx, page = new_ctx(st, vp=vp)
            page.goto(BASE + "?stay=1", wait_until="domcontentloaded", timeout=60000)
            page.wait_for_selector("#dashView:not(.hidden)", timeout=20000)
            page.wait_for_selector("#linkedList .linked-row", timeout=15000)
            page.wait_for_timeout(500)
            check(f"1 {tag}: 패널 보임·제목", page.locator("#identitiesPanel").is_visible()
                  and "연결된 로그인 수단" in page.locator("#identitiesPanel h3").inner_text(),
                  page.locator("#identitiesPanel h3").inner_text())
            check(f"1 {tag}: 4행(email·google·kakao·naver)", page.locator("#linkedList .linked-row").count() == 4,
                  page.locator("#linkedList .linked-row").count())
            check(f"1 {tag}: 연결 수 2개", "2개 연결됨" in page.locator("#linkedCount").inner_text(), page.locator("#linkedCount").inner_text())
            e_txt = page.locator('[data-linked-provider="email"]').inner_text()
            g_txt = page.locator('[data-linked-provider="google"]').inner_text()
            k_txt = page.locator('[data-linked-provider="kakao"]').inner_text()
            n_txt = page.locator('[data-linked-provider="naver"]').inner_text()
            check(f"1 {tag}: 이메일 연결됨·주소 표시", "연결됨" in e_txt and EMAIL in e_txt, e_txt)
            check(f"1 {tag}: Google 연결됨·다른 이메일 표시", "연결됨" in g_txt and GOOGLE_EMAIL in g_txt, g_txt)
            check(f"1 {tag}: 카카오·네이버 준비 중·버튼 없음", "준비 중" in k_txt and "준비 중" in n_txt
                  and page.locator('[data-linked-provider="kakao"] button').count() == 0
                  and page.locator('[data-linked-provider="naver"] button').count() == 0, f"{k_txt} / {n_txt}")
            check(f"1 {tag}: 연결 해제 버튼 2개", page.locator("[data-ident-unlink]").count() == 2,
                  page.locator("[data-ident-unlink]").count())
            check(f"1 {tag}: 연결하기 버튼 없음(이미 연결·미활성)", page.locator("[data-ident-link]").count() == 0)
            ov = page.evaluate("document.documentElement.scrollWidth - window.innerWidth")
            check(f"1 {tag}: 가로 넘침 0", ov <= 0, ov)
            box = page.locator("#identitiesPanel").bounding_box()
            check(f"1 {tag}: 패널 뷰포트 안", box and box["x"] >= 0 and box["x"] + box["width"] <= vp["width"] + 1, box)
            rows_in = page.eval_on_selector_all(
                "#linkedList .linked-row",
                "(els) => els.every(e => {const r=e.getBoundingClientRect(); const p=document.querySelector('#identitiesPanel').getBoundingClientRect(); return r.left >= p.left-1 && r.right <= p.right+1;})")
            check(f"1 {tag}: 행이 패널 밖으로 넘치지 않음", rows_in)
            page.locator("#identitiesPanel").scroll_into_view_if_needed()
            page.wait_for_timeout(350)
            shot = f"{OUT}/account-linked-identities-{tag}.png"
            page.screenshot(path=shot)
            res["shots"].append(shot)
            ctx.close()

        # ── 2) 신원 1개(google만) — 마지막 1개 해제 불가 ──
        st = fresh_state([ID_GOOGLE])
        ctx, page = new_ctx(st)
        page.goto(BASE + "?stay=1", wait_until="domcontentloaded", timeout=60000)
        page.wait_for_selector("#linkedList .linked-row", timeout=15000)
        page.wait_for_timeout(400)
        check("2: 연결 수 1개", "1개 연결됨" in page.locator("#linkedCount").inner_text(), page.locator("#linkedCount").inner_text())
        check("2: 연결 해제 버튼 0개(마지막 1개)", page.locator("[data-ident-unlink]").count() == 0,
              page.locator("[data-ident-unlink]").count())
        note = page.locator("#linkedNote").inner_text()
        check("2: 마지막 수단 안내", "마지막 하나 남은 로그인 수단은 해제할 수 없습니다" in note, note)
        e_txt = page.locator('[data-linked-provider="email"]').inner_text()
        check("2: 이메일 미연결 안내", "연결 안 됨" in e_txt and "이메일·비밀번호 로그인이 연결되어 있지 않습니다" in e_txt, e_txt)
        check("2: Google 연결됨", "연결됨" in page.locator('[data-linked-provider="google"]').inner_text())
        ctx.close()

        # ── 3) 연결하기 → authorize 요청 → mock Google → 콜백 성공 ──
        st = fresh_state([ID_EMAIL])
        ctx, page = new_ctx(st, roles=["supplier"])  # 역할 라우팅(다른 사이트로 튕김)이 콜백에서 일어나지 않는지까지 확인
        page.goto(BASE + "?stay=1", wait_until="domcontentloaded", timeout=60000)
        page.wait_for_selector("#linkedList .linked-row", timeout=15000)
        page.wait_for_timeout(400)
        g_row = page.locator('[data-linked-provider="google"]')
        check("3: Google '연결하기' 버튼", g_row.locator("[data-ident-link]").count() == 1
              and "연결하기" in g_row.locator("[data-ident-link]").inner_text(), g_row.inner_text())
        check("3: 카카오·네이버 미활성 → 연결하기 없음",
              page.locator('[data-linked-provider="kakao"] [data-ident-link]').count() == 0
              and page.locator('[data-linked-provider="naver"] [data-ident-link]').count() == 0)
        g_row.locator("[data-ident-link]").click()
        page.wait_for_url("https://accounts.google.com/**", timeout=15000)
        au = urllib.parse.urlparse(st["authorize_url"])
        aq = urllib.parse.parse_qs(au.query)
        check("3: authorize 경로", au.path == "/auth/v1/user/identities/authorize", au.path)
        check("3: provider=google·skip_http_redirect=true",
              (aq.get("provider") or [""])[0] == "google" and (aq.get("skip_http_redirect") or [""])[0] == "true", aq)
        rto = (aq.get("redirect_to") or [""])[0]
        check("3: redirect_to = 계정 페이지 ?all=1", rto.startswith("https://cloud.aidodo.kr/account/?") and "all=1" in rto
              and "redirect=" not in rto and "next=" not in rto, rto)
        check("3: Authorization Bearer 내 세션·apikey", st["authorize_headers"].get("authorization") == "Bearer mock-access-token"
              and st["authorize_headers"].get("apikey") == ANON,
              {"auth": st["authorize_headers"].get("authorization"), "apikey": st["authorize_headers"].get("apikey")})
        pend = page.evaluate("sessionStorage.getItem('aidodo.sso.link')")
        check("3: mock Google 이동", page.url.startswith("https://accounts.google.com/mock-link"), page.url)
        # sessionStorage 는 출처별이라 계정 페이지로 돌아와서 확인한다.
        page.goto(BASE + "?stay=1", wait_until="domcontentloaded", timeout=60000)
        page.wait_for_selector("#linkedList .linked-row", timeout=15000)
        pend = page.evaluate("sessionStorage.getItem('aidodo.sso.link')")
        check("3: sessionStorage 연결 표시", pend and "google" in pend, pend)
        # 콜백: 같은 탭(sessionStorage 유지)에서 #access_token 으로 복귀
        st["auth_user"]["identities"] = [ID_EMAIL, ID_GOOGLE]
        page.goto(BASE + "?site=cloud&all=1#access_token=cb-access&refresh_token=cb-refresh&expires_in=3600&token_type=bearer",
                  wait_until="domcontentloaded", timeout=60000)
        page.wait_for_selector("#dashView:not(.hidden)", timeout=20000)
        page.wait_for_selector("#linkedMsg:not([hidden])", timeout=15000)
        page.wait_for_timeout(600)
        msg = page.locator("#linkedMsg")
        check("3 콜백: 대시보드 유지(로그인 화면 아님)", page.locator("#dashView").is_visible() and not page.locator("#authView").is_visible())
        check("3 콜백: 계정 페이지에 머묾(역할 화면 이동 없음)", page.url.startswith(BASE), page.url)
        check("3 콜백: 성공 안내", "ok" in (msg.get_attribute("class") or "") and "Google 계정을 연결했습니다" in msg.inner_text(),
              msg.inner_text())
        check("3 콜백: identities 2개로 갱신", "2개 연결됨" in page.locator("#linkedCount").inner_text()
              and page.locator("#linkedList .linked-row").count() == 4, page.locator("#linkedCount").inner_text())
        check("3 콜백: 토큰 파라미터 URL 정리", "access_token=" not in page.url, page.url)
        check("3 콜백: 연결 표시 제거", page.evaluate("sessionStorage.getItem('aidodo.sso.link')") is None)
        ss = [x for x in st["api_log"] if x["path"] == "/v1/auth/session"]
        check("3 콜백: 새 세션으로 SSO 쿠키 발급 시도", bool(ss) and ss[0]["auth"] == "Bearer cb-access", ss[:1])
        ctx.close()

        # ── 4) 연결 오류 콜백 ──
        cases = [
            ("다른 계정에 이미 연결됨", "identity_already_exists", "identity_already_exists",
             "Identity+is+already+linked+to+another+user", "err", "이미 다른 AIDODO 계정에 연결되어 있습니다"),
            ("이 계정에 이미 연결됨", "identity_already_exists", "identity_already_exists",
             "Identity+is+already+linked", "err", "이미 이 계정에 연결되어 있습니다"),
            ("사용자 취소", "access_denied", "", "User+denied+the+request", "info", "Google 연결을 취소했습니다"),
            ("수동 연결 비활성", "server_error", "manual_linking_disabled", "Manual+linking+is+not+enabled", "err",
             "계정 연결 기능이 아직 준비 중입니다"),
        ]
        for label, err, code, desc, kind, want in cases:
            st = fresh_state([ID_EMAIL])
            ctx, page = new_ctx(st, link_pending="google")
            frag = f"#error={err}&error_description={desc}&sb=" + (f"&error_code={code}" if code else "")
            page.goto(BASE + f"?all=1{frag}", wait_until="domcontentloaded", timeout=60000)
            page.wait_for_selector("#dashView:not(.hidden)", timeout=20000)
            page.wait_for_selector("#linkedMsg:not([hidden])", timeout=15000)
            page.wait_for_timeout(500)
            msg = page.locator("#linkedMsg")
            check(f"4 {label}: 대시보드 유지·{kind} 안내", page.locator("#dashView").is_visible()
                  and kind in (msg.get_attribute("class") or "") and want in msg.inner_text(), msg.inner_text())
            check(f"4 {label}: URL 정리·표시 제거", "error=" not in page.url
                  and page.evaluate("sessionStorage.getItem('aidodo.sso.link')") is None, page.url)
            ctx.close()

        # ── 5) 연결 해제 성공·오류 ──
        st = fresh_state([ID_EMAIL, ID_GOOGLE])
        ctx, page = new_ctx(st)
        page.goto(BASE + "?stay=1", wait_until="domcontentloaded", timeout=60000)
        page.wait_for_selector("[data-ident-unlink]", timeout=15000)
        page.wait_for_timeout(300)
        page.locator('[data-linked-provider="google"] [data-ident-unlink]').click()
        page.wait_for_selector("#linkedMsg:not([hidden])", timeout=15000)
        page.wait_for_timeout(500)
        msg = page.locator("#linkedMsg")
        check("5 해제: DELETE 경로·Bearer", bool(st["delete_calls"]) and st["delete_calls"][0]["id"] == ID_GOOGLE["identity_id"]
              and st["delete_calls"][0]["auth"] == "Bearer mock-access-token", st["delete_calls"])
        check("5 해제: 성공 안내", "ok" in (msg.get_attribute("class") or "") and "Google 연결을 해제했습니다" in msg.inner_text(),
              msg.inner_text())
        check("5 해제: 1개로 감소·해제 버튼 없음", "1개 연결됨" in page.locator("#linkedCount").inner_text()
              and page.locator("[data-ident-unlink]").count() == 0 and page.locator("#linkedList .linked-row").count() == 4,
              page.locator("#linkedCount").inner_text())
        check("5 해제: Google 행이 '연결하기'로 바뀜", page.locator('[data-linked-provider="google"] [data-ident-link]').count() == 1)
        ctx.close()

        # single_identity_not_deletable (서버 거절)
        st = fresh_state([ID_EMAIL, ID_GOOGLE], delete_error={"error_code": "single_identity_not_deletable",
                                                             "msg": "User must have at least 1 identity after unlinking"},
                         delete_status=422)
        ctx, page = new_ctx(st)
        page.goto(BASE + "?stay=1", wait_until="domcontentloaded", timeout=60000)
        page.wait_for_selector("[data-ident-unlink]", timeout=15000)
        page.locator('[data-linked-provider="google"] [data-ident-unlink]').click()
        page.wait_for_selector("#linkedMsg:not([hidden])", timeout=15000)
        page.wait_for_timeout(400)
        msg = page.locator("#linkedMsg")
        check("5 오류: single_identity_not_deletable 안내", "err" in (msg.get_attribute("class") or "")
              and "마지막 하나 남은 로그인 수단은 해제할 수 없습니다" in msg.inner_text(), msg.inner_text())
        ctx.close()

        # manual_linking_disabled (시작 시 403)
        st = fresh_state([ID_EMAIL], authorize_error={"error_code": "manual_linking_disabled", "msg": "Manual linking is not enabled"},
                         authorize_status=403)
        ctx, page = new_ctx(st)
        page.goto(BASE + "?stay=1", wait_until="domcontentloaded", timeout=60000)
        page.wait_for_selector('[data-ident-link="google"]', timeout=15000)
        page.locator('[data-ident-link="google"]').click()
        page.wait_for_selector("#linkedMsg:not([hidden])", timeout=15000)
        page.wait_for_timeout(400)
        msg = page.locator("#linkedMsg")
        check("5 오류: manual_linking_disabled 안내", "err" in (msg.get_attribute("class") or "")
              and "계정 연결 기능이 아직 준비 중입니다" in msg.inner_text(), msg.inner_text())
        check("5 오류: 버튼 복구", page.locator('[data-ident-link="google"]').count() == 1
              and "연결하기" in page.locator('[data-ident-link="google"]').inner_text())
        ctx.close()

        # ── 6) 5개국어 ──
        titles = {"ko": "연결된 로그인 수단", "en": "Linked sign-in methods", "ja": "連携済みのログイン方法",
                  "vi": "Phương thức đăng nhập đã liên kết", "zh": "已关联的登录方式"}
        connects = {"ko": "연결하기", "en": "Link", "ja": "連携する", "vi": "Liên kết", "zh": "关联"}
        unlinks = {"ko": "연결 해제", "en": "Unlink", "ja": "連携解除", "vi": "Hủy liên kết", "zh": "解除关联"}
        for lg in ("en", "ja", "vi", "zh"):
            st = fresh_state([ID_EMAIL])
            ctx, page = new_ctx(st, vp={"width": 390, "height": 844}, lang=lg)
            page.goto(BASE + "?stay=1", wait_until="domcontentloaded", timeout=60000)
            page.wait_for_selector("#linkedList .linked-row", timeout=15000)
            page.wait_for_timeout(400)
            tt = page.locator("#identitiesPanel h3").inner_text()
            lt = page.locator('[data-ident-link="google"]').inner_text() if page.locator('[data-ident-link="google"]').count() else ""
            check(f"6 {lg}: 제목", tt == titles[lg], tt)
            check(f"6 {lg}: 연결하기 문구", lt == connects[lg], lt)
            ov = page.evaluate("document.documentElement.scrollWidth - window.innerWidth")
            check(f"6 {lg}: 390 넘침 0", ov <= 0, ov)
            if lg == "en":
                page.locator("#identitiesPanel").scroll_into_view_if_needed()
                page.wait_for_timeout(300)
                shot = f"{OUT}/account-linked-identities-390-en.png"
                page.screenshot(path=shot)
                res["shots"].append(shot)
            ctx.close()
        # 연결 해제 문구 5개국어(ko/en/ja/vi/zh)
        for lg in ("ko", "en", "ja", "vi", "zh"):
            st = fresh_state([ID_EMAIL, ID_GOOGLE])
            ctx, page = new_ctx(st, vp={"width": 390, "height": 844}, lang=lg)
            page.goto(BASE + "?stay=1", wait_until="domcontentloaded", timeout=60000)
            page.wait_for_selector("[data-ident-unlink]", timeout=15000)
            page.wait_for_timeout(300)
            ut = page.locator('[data-linked-provider="google"] [data-ident-unlink]').inner_text()
            check(f"6 {lg}: 연결 해제 문구", ut == unlinks[lg], ut)
            ctx.close()

        # ── 7) SSO 쿠키 전용(ssoOnly) ──
        st = fresh_state([], probe={"authenticated": True, "user": {"id": USER_ID, "email": EMAIL, "name": "김대표", "isAdmin": False},
                                    "roles": ["customer"], "activeRole": "customer", "createdAt": "2026-12-10T01:00:00Z"})
        ctx, page = new_ctx(st, authed=False)
        page.goto(BASE + "?stay=1", wait_until="domcontentloaded", timeout=60000)
        page.wait_for_selector("#dashView:not(.hidden)", timeout=20000)
        page.wait_for_selector("#linkedList [data-linked-empty]", timeout=15000)
        page.wait_for_timeout(300)
        txt = page.locator("#linkedList").inner_text()
        check("7 ssoOnly: 연결 관리 안내", "AIDODO 계정 로그인 상태라 연결된 로그인 수단을 직접 바꿀 수 없습니다" in txt, txt[:120])
        check("7 ssoOnly: 링크/해제 버튼 없음", page.locator("[data-ident-link]").count() == 0 and page.locator("[data-ident-unlink]").count() == 0)
        ctx.close()

        # ── 8) 사이드 서랍 '연결된 계정' ──
        st = fresh_state([ID_EMAIL, ID_GOOGLE])
        ctx, page = new_ctx(st)
        page.goto(BASE + "?stay=1", wait_until="domcontentloaded", timeout=60000)
        page.wait_for_selector("#linkedList .linked-row", timeout=15000)
        page.wait_for_timeout(300)
        page.locator("#navToggle").click()
        page.wait_for_timeout(350)
        btn = page.locator('[data-side-act="identities"]')
        check("8 서랍: '연결된 계정' 메뉴", btn.count() >= 1 and "연결된 계정" in btn.first.inner_text(), btn.first.inner_text())
        btn.first.click()
        page.wait_for_timeout(900)
        box = page.locator("#identitiesPanel").bounding_box()
        check("8 서랍: 패널로 이동(뷰포트 안)", box and 0 <= box["y"] < 900, box)
        ctx.close()

        browser.close()

    print("\nRESULT:", json.dumps({"checks": len(res["checks"]), "fail": res["fail"],
                                    "console_errors": len(res["console_errors"]), "page_errors": len(res["page_errors"])},
                                   ensure_ascii=False))
    if res["console_errors"]:
        print("CONSOLE:", res["console_errors"][:8])
    if res["page_errors"]:
        print("PAGEERR:", res["page_errors"][:8])
    open(RESULT, "w", encoding="utf-8").write(json.dumps(res, ensure_ascii=False, indent=1))
    ok = not res["fail"] and not res["console_errors"] and not res["page_errors"]
    sys.exit(0 if ok else 1)


if __name__ == "__main__":
    main()
