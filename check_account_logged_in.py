#!/usr/bin/env python3
"""로그인 상태 화면 검증 — API를 목(mock)으로 대체해 대시보드+지갑 렌더를 확인한다.
(실제 Supabase 사용자·문의 데이터는 만들지 않는다.)"""
import json, os
from playwright.sync_api import sync_playwright

BASE = os.environ.get("ACC_URL", "http://127.0.0.1:8123/account/")
OUT = "/workspace/work/kr-ax-cloud/screenshots/login-state"
os.makedirs(OUT, exist_ok=True)
CHROME = "/workspace/tools/chrome-headless-shell-linux64/chrome-headless-shell"

ME = {
    "user": {"id": "00000000-0000-0000-0000-000000000000", "email": "qa-preview@example.com",
             "email_confirmed_at": "2026-12-12T01:00:00Z", "created_at": "2026-12-12T01:00:00Z"},
    "profile": {"name": "미리보기", "company": "AIDODO", "country": "KR", "phone": "+82 10-0000-0000",
                "preferred_lang": "ko", "created_at": "2026-12-12T01:00:00Z"},
    "summary": {"by_platform": {"aidodo": 1, "pro": 1, "b2b": 1, "cloud": 1, "bpo": 1, "pay": 1, "kamf": 1, "showcase": 1}},
    "inquiries": [
        {"platform": "showcase", "vertical": "생애·판단 기록", "received_at": "2026-12-12T02:00:00Z", "status": "new", "source": "미리보기"},
        {"platform": "kamf", "vertical": "실방문 피드백", "received_at": "2026-12-11T12:00:00Z", "status": "won", "source": "미리보기"},
        {"platform": "pro", "vertical": "AX Consulting Package", "received_at": "2026-12-11T09:00:00Z", "status": "quoted", "source": "미리보기"},
    ],
}

report = {}
with sync_playwright() as p:
    b = p.chromium.launch(executable_path=CHROME)
    for tag, vp in [("desktop-1440", {"width": 1440, "height": 900}), ("mobile-390", {"width": 390, "height": 844})]:
        ctx = b.new_context(viewport=vp, device_scale_factor=1)
        page = ctx.new_page()
        errs = []
        page.on("console", lambda m: errs.append(f"{m.type}: {m.text[:160]}") if m.type == "error" else None)
        page.on("pageerror", lambda e: errs.append(f"pageerror: {str(e)[:160]}"))

        page.route("**/v1/account/config", lambda r: r.fulfill(
            status=200, content_type="application/json",
            body=json.dumps({"supabaseUrl": "https://gpuqbakwiktozqaidzck.supabase.co",
                             "supabaseAnonKey": "sb_publishable_qqJ_3RECSH-rzaYL_Nmh9A_0VFYF9-m",
                             "siteUrl": "https://cloud.aidodo.kr/account/"})))
        page.route("**/v1/account/me", lambda r: r.fulfill(status=200, content_type="application/json", body=json.dumps(ME)))
        page.add_init_script(
            """localStorage.setItem('aidodo.sso.session', JSON.stringify({
                 access_token: 'mock-access-token', refresh_token: 'mock-refresh-token',
                 expires_at: Date.now() + 3600 * 1000,
                 user: { id: '00000000-0000-0000-0000-000000000000', email: 'qa-preview@example.com' }
               }));
               localStorage.setItem('aidodo.sso.lang', 'ko');"""
        )
        page.goto(BASE, wait_until="networkidle", timeout=60000)
        page.wait_for_timeout(800)
        r = {
            "tag": tag,
            "dash_visible": page.locator("#dashView").is_visible(),
            "wallet_balance": page.inner_text("#walletBalance"),
            "wallet_acct": page.inner_text("#walletAcctState"),
            "wallet_ledger": page.inner_text("#walletLedger"),
            "platform_chips": page.locator(".chips .chip").count(),
            "badges": page.evaluate("[...document.querySelectorAll('#inqList .badge')].map(e=>e.textContent.trim())"),
            "link_cards": page.locator(".links .link-card").count(),
            "overflow": page.evaluate("document.documentElement.scrollWidth - window.innerWidth"),
            "console": errs,
        }
        page.screenshot(path=f"{OUT}/{tag}-20-dashboard-wallet-ko.png", full_page=True)
        report[tag] = r
        ctx.close()
    b.close()
print(json.dumps(report, ensure_ascii=False, indent=2))
