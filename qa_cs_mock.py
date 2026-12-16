#!/usr/bin/env python3
"""CS 콘솔 라우팅·렌더 하네스 — 백엔드 없이 화면/라우팅/390px 넘침만 검사한다.

백엔드(api.aidodo.kr/v1/cs-suite)가 아직 배포되지 않았을 때, 시연 로그인과 각 화면이 요구하는
응답 최소형을 목으로 돌려준다. 실제 데이터·권한 검증이 아니라 **화면과 라우팅 검증**이다.

    python3 qa_cs_mock.py --base http://127.0.0.1:8899 --out screenshots/consoles/mock
"""
import argparse
import json
import os
import sys

os.environ.setdefault("LD_LIBRARY_PATH", "/workspace/.libs/ext/usr/lib/x86_64-linux-gnu")
from playwright.sync_api import sync_playwright

PERMS = ["CS:CHAT:VIEW", "CS:TICKET:VIEW", "CS:PPR:VIEW", "CS:TENANT:MANAGE", "CS:AUDIT:VIEW"]

ME = {
    "user": {
        "id": "u-demo",
        "email": "agent1@krsys.example",
        "displayName": "김민경",
        "role": "CS_ADMIN",
        "roleLabel": "시스템 관리자",
        "tenantId": "t-demo",
        "department": "고객센터",
    },
    "permissions": PERMS,
    "menus": [
        {"key": "dashboard", "label": "대시보드", "permissionCodes": ["CS:CHAT:VIEW"], "items": []},
        {"key": "inbox", "label": "상담 인박스", "permissionCodes": ["CS:TICKET:VIEW"], "items": []},
        {"key": "approvals", "label": "PPR 승인", "permissionCodes": ["CS:PPR:VIEW"], "items": []},
        {"key": "widget", "label": "위젯 · 설치", "permissionCodes": ["CS:TICKET:VIEW"], "items": []},
        {"key": "tenants", "label": "테넌트", "permissionCodes": ["CS:TENANT:MANAGE"], "items": []},
        {"key": "security", "label": "보안 · 감사", "permissionCodes": ["CS:AUDIT:VIEW"], "items": []},
    ],
    "tenant": {"id": "t-demo", "slug": "krsys-demo", "name": "케이알시스(시연)", "status": "ACTIVE", "plan": "OWNER"},
    "tenantId": "t-demo",
    "tenantSlug": "krsys-demo",
    "demoAuthEnabled": True,
    "integrationMode": "standalone",
    "policy": {"firstResponseMinutes": 30, "pprDecisionHours": 4, "maskingVersion": "v1"},
}

META = {
    "categories": ["요금", "오류", "해지", "기타"],
    "products": [{"code": "kroffice", "name_ko": "KR OFFICE", "name_en": "KR OFFICE", "role_ko": "그룹웨어"}],
    "pprTypes": [{"value": "REFUND", "label": "환불"}],
    "roles": [{"value": "CS_AGENT", "label": "상담원"}],
    "policy": {"sla": {"firstResponseMinutes": 30, "pprDecisionHours": 4}, "priceNote": "서버 공개 표기 가격만"},
    "masking": {"version": "v1", "points": ["이름", "연락처"]},
    "integrationMode": "standalone",
    "demoAuthEnabled": True,
}

ANALYTICS = {
    "windowDays": 30,
    "total": 0,
    "byStatus": {},
    "byCategory": {},
    "byAgent": {},
    "byDay": [{"day": "2026-12-16", "total": 0}],
    "chats": 0,
    "guardrailHits": 0,
    "needsOwnerApproval": 0,
    "autoResolveRate": None,
    "avgFirstResponseMinutes": None,
    "ppr": {"pending": 0, "decided": 0, "total": 0},
    "sla": {"firstResponseMinutes": 30, "breaches": 0},
}

CONTROLS = [
    {"code": "MASKING", "label": "마스킹", "status": "OK", "detail": "이름·연락처 마스킹"},
    {"code": "PPR", "label": "PPR 게이트", "status": "OK", "detail": "환불·해지·민원만 대표 승인"},
]


def payload_for(path):
    """URL → 최소 응답. 화면이 읽는 필드만 채운다."""
    if path.endswith("/api/v1/cs/auth/demo-login"):
        return 200, {"success": True, "data": {"token": "mock-session"}}
    if path.endswith("/api/v1/cs/auth/me"):
        return 200, {"success": True, "data": ME}
    if path.endswith("/api/v1/cs/auth/logout"):
        return 200, {"success": True, "data": {}}
    if "/api/v1/cs/meta" in path:
        return 200, {"success": True, "data": META}
    if "/api/v1/cs/dashboard/summary" in path:
        return 200, {
            "success": True,
            "data": {
                "tenant": {"name": "케이알시스(시연)", "slug": "krsys-demo", "plan": "OWNER", "status": "ACTIVE"},
                "analytics": ANALYTICS,
                "recentTickets": [],
                "pprPending": 0,
                "security": CONTROLS,
            },
        }
    if "/api/v1/cs/tickets" in path:
        return 200, {"success": True, "data": {"items": [], "total": 0}}
    if "/api/v1/cs/ppr-approvals" in path:
        return 200, {"success": True, "data": {"items": [], "pending": 0}}
    if "/api/v1/cs/widget/install" in path:
        return 200, {
            "success": True,
            "data": {
                "origin": "https://cloud.aidodo.kr",
                "snippet": '<script src="https://cloud.aidodo.kr/widget.js" data-tenant="krsys-demo" data-product="kroffice" defer></script>',
                "variants": [{"key": "basic", "label": "기본", "snippet": "..."}],
                "sampleHtml": "<html></html>",
                "settings": {"greeting": {"ko": "안녕하세요", "en": "Hello"}, "accent": "#2563eb", "position": "right", "enabled": True},
                "agents": [{"code": "A1", "num": "1", "name": "김민경"}],
            },
        }
    if "/api/v1/cs/tenants" in path:
        return 200, {
            "success": True,
            "data": {
                "items": [
                    {
                        "id": "t-demo", "slug": "krsys-demo", "name": "케이알시스(시연)", "industry": "IT",
                        "plan": "OWNER", "status": "ACTIVE", "sourceTenantId": None, "ticketCount": 0,
                        "pendingApproval": 0, "isCurrent": True, "createdAt": "2026-12-01T00:00:00Z",
                    }
                ],
                "canSwitch": True,
                "current": "krsys-demo",
            },
        }
    if "/api/v1/cs/notifications" in path:
        return 200, {"success": True, "data": {"items": []}}
    if "/api/v1/cs/security/status" in path:
        return 200, {
            "success": True,
            "data": {
                "controls": CONTROLS,
                "masking": {"version": "v1", "points": ["이름", "연락처"], "scanned": {"tickets": 0, "messages": 0, "chats": 0}, "leaks": []},
                "roles": [{"role": "CS_ADMIN", "label": "시스템 관리자", "total": 1}],
                "generatedAt": "2026-12-16T00:00:00Z",
            },
        }
    if "/api/v1/cs/audit-logs" in path:
        return 200, {"success": True, "data": {"items": [], "total": 0}}
    return 200, {"success": True, "data": {"items": [], "total": 0}}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--base", default="http://127.0.0.1:8899")
    ap.add_argument("--out", default="screenshots/consoles/mock")
    args = ap.parse_args()
    os.makedirs(args.out, exist_ok=True)

    viewports = [("1440", 1440, 900), ("390", 390, 844)]
    routes = ["dashboard", "inbox", "approvals", "widget", "tenants", "security"]
    report = {"routes": {}}
    failures = []

    with sync_playwright() as pw:
        browser = pw.chromium.launch()
        for tag, width, height in viewports:
            ctx = browser.new_context(viewport={"width": width, "height": height}, device_scale_factor=2)
            page = ctx.new_page()
            errors, pageerrors = [], []
            page.on("console", lambda m: errors.append(m.text[:300]) if m.type == "error" and "Failed to load resource" not in m.text else None)
            page.on("pageerror", lambda e: pageerrors.append(str(e)[:300]))
            page.route("https://api.aidodo.kr/**", lambda route: route.fulfill(
                status=payload_for(route.request.url)[0],
                content_type="application/json",
                body=json.dumps(payload_for(route.request.url)[1], ensure_ascii=False),
            ))
            page.goto(f"{args.base}/cs/", wait_until="domcontentloaded")
            page.wait_for_selector("button[type=submit]", timeout=20000)
            page.wait_for_timeout(600)
            # 시연 로그인(첫 계정) — 로그인 폼 제출
            page.click("button[type=submit]")
            page.wait_for_timeout(1800)
            logged_in = page.evaluate("() => !!document.querySelector('.app-shell, .shell, aside, nav')")
            report["routes"][f"login-{tag}"] = {"loggedIn": logged_in}
            if not logged_in:
                failures.append(f"login-{tag}: 시연 로그인 후 셸이 보이지 않음")

            for route in routes:
                page.goto(f"{args.base}/cs/#/{route}", wait_until="domcontentloaded")
                page.wait_for_timeout(1400)
                over = page.evaluate(
                    """() => {
                        const de = document.documentElement, vw = innerWidth;
                        return Math.max(0, Math.max(de.scrollWidth, document.body.scrollWidth) - vw);
                    }"""
                )
                text = page.inner_text("body")[:200].replace("\n", " | ")
                report["routes"][f"{route}-{tag}"] = {"over": over, "text": text[:120]}
                if over > 0:
                    failures.append(f"{route}-{tag}: 가로 넘침 {over}px")
                page.screenshot(path=os.path.join(args.out, f"cs-{route}-{tag}.png"))
            report["routes"][f"errors-{tag}"] = {"console": errors[:6], "pageerror": pageerrors[:6]}
            if errors or pageerrors:
                failures.append(f"errors-{tag}: {errors[:3]} {pageerrors[:3]}")
            ctx.close()
        browser.close()

    with open(os.path.join(args.out, "report.json"), "w", encoding="utf-8") as fh:
        json.dump({**report, "failures": failures}, fh, ensure_ascii=False, indent=2)
    print(json.dumps({"failures": failures, "report": report}, ensure_ascii=False, indent=2)[:4000])
    return 1 if failures else 0


if __name__ == "__main__":
    sys.exit(main())
