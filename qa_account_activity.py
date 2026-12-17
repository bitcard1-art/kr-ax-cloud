#!/usr/bin/env python3
"""cloud.aidodo.kr/account/ — '내 활동 한눈에' 5대 대시보드 QA (로컬, API 응답 고정).

실제 Supabase 사용자·문의·토큰은 만들지 않는다 — 응답은 아래 픽스처로 대체한다.
검사: 5탭 전환 · 지표 값 · 폐기 확인 모달→POST revoke · 가로 넘침 0 · 콘솔/페이지 에러 0 · KO/EN
"""
import json, os, sys, threading, functools, http.server, socketserver

os.environ.setdefault("LD_LIBRARY_PATH", "/workspace/.libs/ext/usr/lib/x86_64-linux-gnu")
from playwright.sync_api import sync_playwright

ROOT = os.path.join(os.path.dirname(os.path.abspath(__file__)))
PORT = 8124
CHROME = "/workspace/tools/chrome-headless-shell-linux64/chrome-headless-shell"
OUT = os.path.join(ROOT, "screenshots", "account-activity")
os.makedirs(OUT, exist_ok=True)

ME = {
    "ok": True,
    "user": {"id": "00000000-0000-0000-0000-0000000000aa", "email": "qa-activity@example.com",
             "email_confirmed_at": "2026-12-12T01:00:00Z", "created_at": "2026-12-12T01:00:00Z"},
    "profile": {"name": "활동검증", "company": "AIDODO", "country": "KR", "phone": "+82 10-0000-0000",
                "preferred_lang": "ko", "created_at": "2026-12-12T01:00:00Z"},
    "roles": ["customer"], "activeRole": "customer",
    "summary": {"inquiries_total": 3, "by_status": {"new": 1, "screening": 1, "quoted": 1}, "by_platform": {"aidodo": 2, "cloud": 1}},
    "inquiries": [],
}
INQ = {
    "ok": True, "authenticated": True,
    "inquiries": [
        {"id": "1", "received_at": "2026-12-17T09:21:00Z", "status": "new", "platform": "aidodo", "vertical": "Export Compliance", "company": "VietTech"},
        {"id": "2", "received_at": "2026-12-16T08:07:00Z", "status": "screening", "platform": "cloud", "vertical": "AX 진단", "company": "KRSYS"},
        {"id": "3", "received_at": "2026-12-15T07:42:00Z", "status": "quoted", "platform": "aidodo", "vertical": "K-Beauty", "company": "VietTech"},
        {"id": "4", "received_at": "2026-12-14T07:42:00Z", "status": "closed", "platform": "aidodo", "vertical": "지난 건", "company": "VietTech"},
    ],
    "summary": {"inquiries_total": 4, "by_status": {"new": 1, "screening": 1, "quoted": 1, "closed": 1}, "by_platform": {"aidodo": 3, "cloud": 1}},
}
TOKENS = {
    "ok": True, "api": "1.0.0", "count": 2,
    "grants": [
        {"jti": "dt_QA0000000000000000000001", "jti_tail": "000001", "status": "active", "member_id": ME["user"]["id"],
         "agent": {"id": "pickle", "name": "피클", "vendor": "pickle"}, "scopes": ["kamf:book", "b2b:rfq"],
         "scopes_plain_ko": ["KAMF 예약 요청", "B2B 견적 접수"], "max_uses": None, "uses": 0,
         "unlimited": False, "expires_at": "2027-01-16T16:28:14.415+00:00"},
        {"jti": "dt_QA0000000000000000000002", "jti_tail": "000002", "status": "active", "member_id": ME["user"]["id"],
         "agent": {"id": "pickle", "name": "피클", "vendor": "pickle"}, "scopes": ["showcase:memo"],
         "scopes_plain_ko": ["쇼케이스 기록 작성"], "max_uses": None, "uses": 3,
         "unlimited": True, "expires_at": "2126-12-31T23:59:59+00:00"},
    ],
}
ACTIONS = {
    "ok": True, "api": "1.0.0", "scope": "member", "count": 2,
    "actions": [
        {"id": "a1", "trace_id": "trc_QA0001", "receipt_no": "RFQ-20261217-0001", "kind": "showcase_memo",
         "status": "executed", "member_id": ME["user"]["id"], "subject_ref": "ai-mcp-qa", "created_at": "2026-12-17T06:28:31Z"},
        {"id": "a2", "trace_id": "trc_QA0002", "receipt_no": "KMB-20261217-0002", "kind": "kamf_book",
         "status": "awaiting_approval", "member_id": ME["user"]["id"], "subject_ref": "store-1", "created_at": "2026-12-17T04:10:00Z"},
        {"id": "a3", "trace_id": "trc_QA0003", "receipt_no": "RFQ-20261217-0003", "kind": "b2b_rfq",
         "status": "executed", "member_id": "someone-else", "subject_ref": "other", "created_at": "2026-12-17T03:00:00Z"},
    ],
}
SYNC = {
    "ok": True, "serverTime": "2026-12-18T00:00:00Z", "since": "1970-01-01T00:00:00.000Z", "limit": 100, "hasMore": False,
    "entries": {"upserted": [
        {"id": "e1", "kind": "memo", "day": "2026-12-17", "ts": "2026-12-17T15:02:22.348+00:00", "text": "오늘 정리한 기록 — 쇼케이스 마당 처마 완성"},
        {"id": "e2", "kind": "memo", "day": "2026-12-16", "ts": "2026-12-16T09:11:00+00:00", "text": "책 출간 기록 등록"},
    ], "deleted": []},
    "profile": {"upserted": [], "deleted": []},
}
EARN = {
    "ok": True, "apiVersion": "1.0.0",
    "summary": {"gross": 0, "fee": 0, "net": 0, "tax": {"withholding": 0, "vat": 0, "total": 0},
                "payable": 0, "paid": 0, "pending": 0, "hold": 0,
                "unsettled": {"count": 0, "gross": 0, "fee": 0, "net": 0}},
    "readiness": {"account": {"registered": False}, "tax": {"registered": False}},
    "events": [], "rates": {"feeRate": 0.15}, "taxTypes": [],
}
INVOICES = {"ok": True, "invoices": []}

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
    serve()
    report = {"checks": [], "ok": True}

    def check(name, cond, detail=""):
        report["checks"].append({"name": name, "ok": bool(cond), "detail": detail})
        if not cond:
            report["ok"] = False

    with sync_playwright() as p:
        browser = p.chromium.launch(executable_path=CHROME)
        for tag, vp in [("1440", {"width": 1440, "height": 900}), ("390", {"width": 390, "height": 844})]:
            ctx = browser.new_context(viewport=vp, device_scale_factor=1)
            page = ctx.new_page()
            errs, failed = [], []
            page.on("console", lambda m: errs.append(f"{m.type}: {m.text[:160]}") if m.type == "error" else None)
            page.on("pageerror", lambda e: errs.append(f"pageerror: {str(e)[:160]}"))
            page.on("requestfailed", lambda r: failed.append(f"{r.url} {r.failure}"))

            def mock(path, body, status=200):
                def handler(route, request=None, _b=body, _s=status):
                    route.fulfill(status=_s, content_type="application/json", body=json.dumps(_b))
                page.route("**" + path + "*", handler)

            mock("/auth/v1/user", {"id": ME["user"]["id"], "email": ME["user"]["email"], "app_metadata": {"role": "customer"}})
            mock("/v1/account/config", {"supabaseUrl": "https://gpuqbakwiktozqaidzck.supabase.co",
                                        "supabaseAnonKey": "sb_publishable_qqJ_3RECSH-rzaYL_Nmh9A_0VFYF9-m",
                                        "siteUrl": "https://cloud.aidodo.kr/account/"})
            mock("/v1/account/me", ME)
            mock("/v1/account/inquiries", INQ)
            mock("/v1/delegation/tokens", TOKENS)
            mock("/v1/delegation/actions", ACTIONS)
            mock("/v1/showcase/sync", SYNC)
            mock("/v1/account/earnings", EARN)
            mock("/v1/account/invoices", INVOICES)
            def revoke_ok(route, request=None):
                route.fulfill(status=200, content_type="application/json",
                              body=json.dumps({"ok": True, "grant": {"status": "revoked"}}))
            page.route("**/v1/delegation/tokens/*/revoke", revoke_ok)
            page.add_init_script(
                """localStorage.setItem('aidodo.sso.session', JSON.stringify({
                     access_token: 'qa-token', refresh_token: 'qa-refresh',
                     expires_at: Date.now() + 3600 * 1000,
                     user: { id: '00000000-0000-0000-0000-0000000000aa', email: 'qa-activity@example.com' }
                   }));
                   localStorage.setItem('aidodo.sso.lang', 'ko');"""
            )

            page.goto(f"http://127.0.0.1:{PORT}/account/?stay=1", wait_until="domcontentloaded", timeout=60000)
            page.wait_for_selector("#actPanel:not([hidden])", timeout=20000)
            page.wait_for_timeout(1200)

            check(f"{tag}: 내 활동 패널 표시", page.locator("#actPanel").is_visible())
            check(f"{tag}: 지표 5개", page.locator(".act-panel .stat").count() >= 5,
                  str(page.locator(".act-panel .stat").count()))
            check(f"{tag}: 접수 지표 4", page.locator("#actMInq").inner_text().strip() == "4")
            check(f"{tag}: 진행 중 지표 3", page.locator("#actMActive").inner_text().strip() == "3")
            check(f"{tag}: 위임 키 지표 2", page.locator("#actMKeys").inner_text().strip() == "2")
            check(f"{tag}: 쇼케이스 기록 지표 2", page.locator("#actMNotes").inner_text().strip() == "2")

            # ① 신청·진행
            rows = page.locator("#actReqRows .row").count()
            check(f"{tag}: 진행 중 3행(종료 1건 제외)", rows == 3, str(rows))
            check(f"{tag}: 종료 건은 여기 없음", page.locator("#actReqRows .row", has_text="지난 건").count() == 0)

            # ② GEO — 바로가기 카드(서버 호출 없음)
            page.click('.act-tabs button[data-act="geo"]')
            page.wait_for_timeout(150)
            check(f"{tag}: GEO 탭 열림", page.locator('[data-act-panel="geo"]').is_visible())
            check(f"{tag}: GEO 바로가기 2", page.locator('[data-act-panel="geo"] .link-card').count() == 2)

            # ③ 피클 위임
            page.click('.act-tabs button[data-act="delegation"]')
            page.wait_for_timeout(250)
            check(f"{tag}: 위임 키 2행", page.locator("#actKeyRows .row").count() == 2,
                  str(page.locator("#actKeyRows .row").count()))
            check(f"{tag}: 실행 로그는 본인 것만(남의 1건 제외)", page.locator("#actActionRows .row").count() == 2,
                  str(page.locator("#actActionRows .row").count()))

            # 폐기 확인 모달 → POST
            page.click('#actKeyRows [data-act-revoke]')
            page.wait_for_timeout(150)
            check(f"{tag}: 폐기 모달 열림", page.locator("#revokeModal").is_visible())
            with page.expect_request(lambda r: "/revoke" in r.url, timeout=5000) as req_info:
                page.click("#revokeConfirm")
            page.wait_for_timeout(400)
            check(f"{tag}: 폐기 요청 POST", req_info.value.method == "POST")
            check(f"{tag}: 폐기 모달 닫힘", not page.locator("#revokeModal").is_visible())
            check(f"{tag}: 폐기 토스트", page.locator("#toast").inner_text().strip() != "")

            # ④ 예약·상담·일기
            page.click('.act-tabs button[data-act="records"]')
            page.wait_for_timeout(250)
            check(f"{tag}: 쇼케이스 기록 2행", page.locator("#actNoteRows .row").count() == 2,
                  str(page.locator("#actNoteRows .row").count()))
            check(f"{tag}: KAMF·PRO 바로가기", page.locator('[data-act-panel="records"] .link-card').count() == 2)

            # ⑤ 정산·세금계산서 (0건 빈 상태 + 준비 안내)
            page.click('.act-tabs button[data-act="settle"]')
            page.wait_for_timeout(250)
            check(f"{tag}: 인보이스 빈 상태", page.locator("#actInvRows .empty").count() == 1)
            check(f"{tag}: 0원이면 준비 안내 없음", page.locator("#actReady .pay-ready").count() == 0)

            # 가로 넘침 0
            sw = page.evaluate("({s: document.documentElement.scrollWidth, i: window.innerWidth})")
            check(f"{tag}: 가로 넘침 0", sw["s"] <= sw["i"], f'{sw["s"]}>{sw["i"]}')

            page.screenshot(path=os.path.join(OUT, f"activity-{tag}-settle.png"), full_page=True)
            for key in ["requests", "delegation", "records"]:
                page.click(f'.act-tabs button[data-act="{key}"]')
                page.wait_for_timeout(200)
                page.screenshot(path=os.path.join(OUT, f"activity-{tag}-{key}.png"), full_page=True)
            page.click('.act-tabs button[data-act="requests"]')
            page.wait_for_timeout(3000)
            page.screenshot(path=os.path.join(OUT, f"activity-{tag}.png"), full_page=True)

            # EN 전환 — 라벨이 영문으로 바뀌고 한글 잔여 없음
            page.select_option("#langSelect", "en")
            page.wait_for_timeout(400)
            en_tab = page.locator('.act-tabs button[data-act="requests"]').inner_text().strip()
            check(f"{tag}: EN 라벨", en_tab == "Requests", en_tab)
            page.click('.act-tabs button[data-act="delegation"]')
            page.wait_for_timeout(300)
            en_keys = page.locator("#actKeyRows").inner_text()
            check(f"{tag}: EN 위임 키(Active·Revoke)", "Active" in en_keys and "Revoke" in en_keys, en_keys[:60])
            en_acts = page.locator("#actActionRows").inner_text()
            check(f"{tag}: EN 실행 로그", ("Executed" in en_acts or "No action" in en_acts), en_acts[:60])
            page.select_option("#langSelect", "ko")
            page.wait_for_timeout(300)

            check(f"{tag}: 콘솔/페이지 에러 0", len(errs) == 0, "; ".join(errs[:4]))
            check(f"{tag}: 실패 요청 0", len(failed) == 0, "; ".join(failed[:3]))

            if tag == "1440":
                # 화면 폭 스윕 — 다른 폭에서도 가로 넘침 0
                for w in [320, 360, 430, 600, 768, 1024, 1280, 1920]:
                    page.set_viewport_size({"width": w, "height": 900})
                    page.wait_for_timeout(220)
                    sw = page.evaluate("({s: document.documentElement.scrollWidth, i: window.innerWidth})")
                    check(f"{w}px: 가로 넘침 0", sw["s"] <= sw["i"], f'{sw["s"]}>{sw["i"]}')
                for key in ["geo", "delegation", "records", "settle"]:
                    page.click(f'.act-tabs button[data-act="{key}"]')
                    page.wait_for_timeout(150)
                    sw = page.evaluate("({s: document.documentElement.scrollWidth, i: window.innerWidth})")
                    check(f'1920 {key}: 가로 넘침 0', sw["s"] <= sw["i"], f'{sw["s"]}>{sw["i"]}')
            ctx.close()
        browser.close()

    print(json.dumps(report, ensure_ascii=False, indent=1))
    sys.exit(0 if report["ok"] else 1)

if __name__ == "__main__":
    main()
