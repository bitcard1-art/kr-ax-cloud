#!/usr/bin/env python3
"""BPO 콘솔 라우팅·렌더 하네스 — 백엔드 없이 화면/라우팅/390px 넘침만 검사한다.

    python3 qa_bpo_mock.py --base http://127.0.0.1:8899 --out screenshots/consoles/mock

백엔드(api.aidodo.kr/v1/bpo-suite)가 아직 없을 때 시연 로그인과 각 화면이 읽는 필드만 목으로 돌려준다.
실제 데이터·권한 검증이 아니라 화면·라우팅·넘침 검증이다.
"""
import argparse
import json
import os
import sys

os.environ.setdefault("LD_LIBRARY_PATH", "/workspace/.libs/ext/usr/lib/x86_64-linux-gnu")
from playwright.sync_api import sync_playwright

PERMS = [
    "BPO:PROJECT:READ", "BPO:WORKITEM:READ", "BPO:SETTLE:READ", "BPO:PPR:READ",
    "BPO:KAMF:STORE:READ", "BPO:KAMF:CUSTOMER:READ", "BPO:TENANT:READ", "BPO:AUDIT:READ",
]

ME = {
    "user": {"id": "u-demo", "email": "admin@krsys-demo.bpo.aidodo.kr", "displayName": "BPO 운영 관리자",
             "role": "BPO_ADMIN", "tenantId": "t-demo", "tenantSlug": "krsys-demo", "tenantName": "케이알시스(시연)"},
    "tenant": {"id": "t-demo", "slug": "krsys-demo", "name": "케이알시스(시연)", "plan": "OWNER", "modules": ["bpo", "kamf"]},
    "scopes": ["domain:bpo"],
    "permissions": PERMS,
    "menus": [
        {"key": "dashboard", "label": "관제", "permissionCodes": ["BPO:PROJECT:READ"], "items": [{"key": "dashboard", "label": "대시보드", "permissionCodes": ["BPO:PROJECT:READ"]}]},
        {"key": "projects", "label": "수주·프로젝트", "permissionCodes": ["BPO:PROJECT:READ"], "items": [{"key": "projects", "label": "프로젝트", "permissionCodes": ["BPO:PROJECT:READ"]}]},
        {"key": "dispatch", "label": "배정·실행", "permissionCodes": ["BPO:WORKITEM:READ"], "items": [{"key": "dispatch", "label": "작업 배정", "permissionCodes": ["BPO:WORKITEM:READ"]}]},
        {"key": "settlements", "label": "정산", "permissionCodes": ["BPO:SETTLE:READ"], "items": [{"key": "settlements", "label": "정산", "permissionCodes": ["BPO:SETTLE:READ"]}]},
        {"key": "ppr", "label": "PPR 승인", "permissionCodes": ["BPO:PPR:READ"], "items": [{"key": "ppr", "label": "PPR", "permissionCodes": ["BPO:PPR:READ"]}]},
        {"key": "kamf-stores", "label": "KAMF 매장", "permissionCodes": ["BPO:KAMF:STORE:READ"], "items": [{"key": "kamf-stores", "label": "매장 관제", "permissionCodes": ["BPO:KAMF:STORE:READ"]}]},
        {"key": "kamf-customers", "label": "KAMF 고객", "permissionCodes": ["BPO:KAMF:CUSTOMER:READ"], "items": [{"key": "kamf-customers", "label": "고객·예약", "permissionCodes": ["BPO:KAMF:CUSTOMER:READ"]}]},
        {"key": "audit", "label": "감사", "permissionCodes": ["BPO:AUDIT:READ"], "items": [{"key": "audit", "label": "감사로그", "permissionCodes": ["BPO:AUDIT:READ"]}]},
        {"key": "tenants", "label": "테넌트", "permissionCodes": ["BPO:TENANT:READ"], "items": [{"key": "tenants", "label": "테넌트", "permissionCodes": ["BPO:TENANT:READ"]}]},
    ],
    "mockAuthEnabled": True,
    "integrationMode": "standalone",
}

DASHBOARD = {
    "tenant": {"id": "t-demo", "slug": "krsys-demo", "name": "케이알시스(시연)", "modules": ["bpo", "kamf"]},
    "period": "최근 30일",
    "kpis": {"projects": 0, "stores": 0, "clients": 0, "queue": 0, "doneMonth": 0, "slaBreached": 0,
             "pprPending": 0, "settlementsDraft": 0, "settlementMonthKrw": 0, "aiShare": None,
             "aiAssigned": 0, "humanAssigned": 0},
    "projects": [],
    "recentRuns": [],
    "queuePreview": [],
    "dataAsOf": "2026-12-16T00:00:00Z",
}


def paged(items=None):
    return {"items": items or [], "total": 0, "page": 1, "size": 100}


STATE = {"authed": False}


def payload_for(path):
    if "/api/v1/bpo/auth/demo-login" in path:
        STATE["authed"] = True
        return 200, {"success": True, "data": {"token": "mock-session"}}
    if "/api/v1/bpo/auth/me" in path:
        # 토큰 없이 호출되면 401 — 그래야 시연 로그인 화면이 뜬다(실서버 동작과 같게).
        if not STATE["authed"]:
            return 401, {"success": False, "error": {"code": "UNAUTHORIZED"}, "message": "세션이 없습니다"}
        return 200, {"success": True, "data": ME}
    if "/api/v1/bpo/auth/logout" in path:
        STATE["authed"] = False
        return 200, {"success": True, "data": {}}
    if "/api/v1/bpo/meta" in path:
        return 200, {"success": True, "data": {"service": "bpo", "version": "1.0.0", "productCode": "PRD-BPO-01",
                                               "features": [], "policy": {}, "integrationMode": "standalone"}}
    if "/api/v1/bpo/dashboard" in path:
        return 200, {"success": True, "data": DASHBOARD}
    if "/api/v1/bpo/notifications" in path:
        return 200, {"success": True, "data": {"items": []}}
    if "/api/v1/bpo/assignees" in path:
        return 200, {"success": True, "data": {"items": []}}
    return 200, {"success": True, "data": paged()}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--base", default="http://127.0.0.1:8899")
    ap.add_argument("--out", default="screenshots/consoles/mock")
    args = ap.parse_args()
    os.makedirs(args.out, exist_ok=True)

    viewports = [("1440", 1440, 900), ("390", 390, 844)]
    routes = ["", "/projects", "/dispatch", "/settlements", "/ppr", "/kamf/stores", "/kamf/customers", "/audit", "/tenants"]
    report = {"routes": {}}
    failures = []

    with sync_playwright() as pw:
        browser = pw.chromium.launch()
        for tag, width, height in viewports:
            STATE["authed"] = False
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
            page.goto(f"{args.base}/bpo/", wait_until="domcontentloaded")
            page.wait_for_selector("button.ant-btn-primary", timeout=20000)
            page.wait_for_timeout(600)
            page.click("button.ant-btn-primary")
            page.wait_for_timeout(1800)
            logged_in = page.evaluate("() => !!document.querySelector('.ant-layout-sider, .ant-layout')")
            report["routes"][f"login-{tag}"] = {"loggedIn": logged_in}
            if not logged_in:
                failures.append(f"login-{tag}: 시연 로그인 후 셸이 보이지 않음")

            for route in routes:
                page.goto(f"{args.base}/bpo/#{route}", wait_until="domcontentloaded")
                page.wait_for_timeout(1400)
                over = page.evaluate(
                    """() => {
                        const de = document.documentElement, vw = innerWidth;
                        return Math.max(0, Math.max(de.scrollWidth, document.body.scrollWidth) - vw);
                    }"""
                )
                text = page.inner_text("body")[:160].replace("\n", " | ")
                name = route.strip("/") or "dashboard"
                report["routes"][f"{name}-{tag}"] = {"over": over, "text": text[:110]}
                if over > 0:
                    failures.append(f"{name}-{tag}: 가로 넘침 {over}px")
                page.screenshot(path=os.path.join(args.out, f"bpo-{name}-{tag}.png"))
            report["routes"][f"errors-{tag}"] = {"console": errors[:6], "pageerror": pageerrors[:6]}
            if errors or pageerrors:
                failures.append(f"errors-{tag}: {errors[:3]} {pageerrors[:3]}")
            ctx.close()
        browser.close()

    with open(os.path.join(args.out, "report-bpo.json"), "w", encoding="utf-8") as fh:
        json.dump({**report, "failures": failures}, fh, ensure_ascii=False, indent=2)
    print(json.dumps({"failures": failures, "routes": report["routes"]}, ensure_ascii=False, indent=2)[:4000])
    return 1 if failures else 0


if __name__ == "__main__":
    sys.exit(main())
