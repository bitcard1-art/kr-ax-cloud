#!/usr/bin/env python3
"""관리자(role=admin) 배지 · /admin/ 바로가기 검증.

- 대시보드/접수 내역/지갑은 목(mock)으로 렌더한다(실제 Supabase 사용자·문의 데이터는 만들지 않는다).
- 관리자 판별 두 경로를 모두 확인한다:
  (1) /v1/account/me 응답의 user.app_metadata.role|roles
  (2) Supabase Auth GET /auth/v1/user 의 app_metadata (API 가 아직 내려주지 않을 때)
- 일반 회원에게는 배지·/admin/ 링크가 DOM 에도 없는지 확인한다.
"""
import json, os, sys
from playwright.sync_api import sync_playwright

BASE = os.environ.get("ACC_URL", "http://127.0.0.1:8123/account/")
TAG = os.environ.get("ACC_TAG", "local")
OUT = os.environ.get("ACC_OUT", "/workspace/work/kr-ax-cloud/screenshots/admin-role")
os.makedirs(OUT, exist_ok=True)
CHROME = "/workspace/tools/chrome-headless-shell-linux64/chrome-headless-shell"

SUPA = "https://gpuqbakwiktozqaidzck.supabase.co"

def me_body(name="미리보기", email="qa-preview@example.com", app_meta=None):
    user = {"id": "00000000-0000-0000-0000-000000000000", "email": email,
            "email_confirmed_at": "2026-12-12T01:00:00Z", "created_at": "2026-12-12T01:00:00Z"}
    if app_meta is not None:
        user["app_metadata"] = app_meta
    return {
        "ok": True,
        "user": user,
        "profile": {"name": name, "company": "AIDODO", "country": "KR", "phone": "+82 10-0000-0000",
                    "preferred_lang": "ko", "created_at": "2026-12-12T01:00:00Z"},
        "summary": {"by_platform": {"aidodo": 1, "cloud": 1, "kamf": 1}},
        "inquiries": [
            {"platform": "cloud", "vertical": "AX 패키지 도입", "received_at": "2026-12-12T02:00:00Z",
             "status": "new", "source": "미리보기"},
            {"platform": "kamf", "vertical": "실방문 피드백", "received_at": "2026-12-11T12:00:00Z",
             "status": "won", "source": "미리보기"},
        ],
    }

# (이름, 뷰포트, 언어, me 응답에 넣을 app_metadata, Supabase /auth/v1/user 의 app_metadata)
SCENARIOS = [
    ("admin-desktop-1440-ko", {"width": 1440, "height": 900}, "ko", None, {"role": "admin", "provider": "email"}),
    ("admin-desktop-1440-en", {"width": 1440, "height": 900}, "en", None, {"role": "admin", "provider": "email"}),
    ("admin-mobile-390-ko", {"width": 390, "height": 844}, "ko", None, {"role": "admin", "provider": "email"}),
    ("member-desktop-1440-ko", {"width": 1440, "height": 900}, "ko", None, {"role": "authenticated", "provider": "email"}),
    ("member-mobile-390-ko", {"width": 390, "height": 844}, "ko", None, {"role": "authenticated", "provider": "email"}),
    # API 가 app_metadata 를 내려주는 경우(향후) — roles 배열 경로
    ("admin-from-me-api-roles-arr", {"width": 1440, "height": 900}, "ko",
     {"role": "authenticated", "roles": ["authenticated", "admin"]}, {"role": "authenticated"}),
]

report = {}
with sync_playwright() as p:
    b = p.chromium.launch(executable_path=CHROME)
    for name, vp, lang, me_meta, auth_meta in SCENARIOS:
        ctx = b.new_context(viewport=vp, device_scale_factor=1)
        page = ctx.new_page()
        errs = []
        page.on("console", lambda m: errs.append(f"{m.type}: {m.text[:200]}") if m.type == "error" else None)
        page.on("pageerror", lambda e: errs.append(f"pageerror: {str(e)[:200]}"))

        def handler_config(route, *_):
            route.fulfill(status=200, content_type="application/json",
                          body=json.dumps({"supabaseUrl": SUPA,
                                           "supabaseAnonKey": "sb_publishable_qqJ_3RECSH-rzaYL_Nmh9A_0VFYF9-m",
                                           "siteUrl": "https://cloud.aidodo.kr/account/"}))

        def handler_me(route, *_, meta=me_meta):
            route.fulfill(status=200, content_type="application/json", body=json.dumps(me_body(app_meta=meta)))

        def handler_authuser(route, *_, meta=auth_meta):
            route.fulfill(status=200, content_type="application/json",
                          body=json.dumps({"id": "00000000-0000-0000-0000-000000000000",
                                           "email": "qa-preview@example.com", "app_metadata": meta}))

        page.route("**/v1/account/config", handler_config)
        page.route("**/v1/account/me", handler_me)
        page.route("**/auth/v1/user", handler_authuser)
        page.add_init_script(
            "localStorage.setItem('aidodo.sso.session', JSON.stringify({"
            "access_token: 'mock-access-token', refresh_token: 'mock-refresh-token',"
            f"expires_at: Date.now() + 3600 * 1000,"
            "user: { id: '00000000-0000-0000-0000-000000000000', email: 'qa-preview@example.com' } }));"
            f"localStorage.setItem('aidodo.sso.lang', '{lang}');"
        )
        page.goto(BASE, wait_until="networkidle", timeout=60000)
        page.wait_for_timeout(600)

        badge = page.locator("#roleBadgeSlot .role-badge")
        admin_link = page.locator("#adminLinks a.link-card.admin")
        r = {
            "url": page.url,
            "dash_visible": page.locator("#dashView").is_visible(),
            "badge_count": badge.count(),
            "badge_text": badge.inner_text().strip() if badge.count() else None,
            "badge_visible": badge.is_visible() if badge.count() else False,
            "admin_link_count": admin_link.count(),
            "admin_link_href": admin_link.get_attribute("href") if admin_link.count() else None,
            "admin_link_text": admin_link.inner_text().replace("\n", " ").strip() if admin_link.count() else None,
            "anchor_admin_count": page.evaluate(
                "document.querySelectorAll('a[href*=\"/admin/\"]').length"),
            "text_has_admin": "관리자" in page.inner_text("body") or "Admin console" in page.inner_text("body"),
            "link_cards_total": page.locator(".links .link-card").count(),
            "link_card_labels": page.evaluate(
                "[...document.querySelectorAll('.links .link-card')].map(e=>e.innerText.replace(/\\n/g,' ').trim())"),
            "wallet_balance": page.inner_text("#walletBalance"),
            "overflow": page.evaluate("document.documentElement.scrollWidth - window.innerWidth"),
            "console_errors": errs,
        }
        page.screenshot(path=f"{OUT}/{TAG}-{name}.png", full_page=True)
        report[name] = r
        ctx.close()
    b.close()

print(json.dumps(report, ensure_ascii=False, indent=2))

# ── 판정 ──────────────────────────────────────────────
fails = []
for name, r in report.items():
    is_admin_scn = name.startswith("admin")
    if not r["dash_visible"]:
        fails.append(f"{name}: dashboard not visible")
    if r["console_errors"]:
        fails.append(f"{name}: console errors {r['console_errors']}")
    if r["overflow"] > 0:
        fails.append(f"{name}: horizontal overflow {r['overflow']}px")
    if is_admin_scn:
        if r["badge_count"] != 1 or not r["badge_visible"]:
            fails.append(f"{name}: admin badge missing")
        if r["admin_link_count"] != 1 or r["admin_link_href"] != "https://cloud.aidodo.kr/admin/":
            fails.append(f"{name}: admin link missing/wrong href {r['admin_link_href']}")
        if r["link_cards_total"] != 11:
            fails.append(f"{name}: link cards {r['link_cards_total']} (expected 11)")
        expect_badge = "Admin" if name.endswith("-en") else "관리자"
        if r["badge_text"] != expect_badge:
            fails.append(f"{name}: badge text {r['badge_text']} (expected {expect_badge})")
    else:
        if r["badge_count"] != 0:
            fails.append(f"{name}: non-admin sees badge")
        if r["admin_link_count"] != 0:
            fails.append(f"{name}: non-admin sees admin link")
        if r["anchor_admin_count"] != 0:
            fails.append(f"{name}: non-admin has {r['anchor_admin_count']} anchor(s) to /admin/")
        if r["text_has_admin"]:
            fails.append(f"{name}: non-admin body text mentions admin console/badge")
        if r["link_cards_total"] != 10:
            fails.append(f"{name}: link cards {r['link_cards_total']} (expected 10)")

print("\nRESULT:", "PASS" if not fails else "FAIL")
for f in fails:
    print(" -", f)
sys.exit(0 if not fails else 1)
