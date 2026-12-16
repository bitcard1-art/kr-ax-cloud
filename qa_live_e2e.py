#!/usr/bin/env python3
"""라이브 E2E — cloud.aidodo.kr/cs/ · /bpo/ 가 api.aidodo.kr 스위트와 실제로 붙는지.

    python3 qa_live_e2e.py --base https://cloud.aidodo.kr --out screenshots/consoles/e2e

검사: 백엔드 상태 안내가 사라졌는지(스위트 응답), 시연 로그인 → 셸 → 각 화면 라우팅,
     1440·390 가로 넘침 0, 콘솔 에러 0, 그리고 화면에 실제 데이터가 뜨는지(행 수·KPI).
"""
import argparse
import json
import os
import sys

os.environ.setdefault("LD_LIBRARY_PATH", "/workspace/.libs/ext/usr/lib/x86_64-linux-gnu")
from playwright.sync_api import sync_playwright

CS_ROUTES = ["dashboard", "inbox", "approvals", "widget", "tenants", "security"]
BPO_ROUTES = ["", "/projects", "/dispatch", "/settlements", "/ppr", "/kamf/stores", "/kamf/customers", "/audit", "/tenants"]


def overflow(page):
    return page.evaluate(
        """() => {
            const de = document.documentElement;
            return Math.max(0, Math.max(de.scrollWidth, document.body.scrollWidth) - window.innerWidth);
        }"""
    )


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--base", default="https://cloud.aidodo.kr")
    ap.add_argument("--out", default="screenshots/consoles/e2e")
    ap.add_argument("--downloads", default="")
    args = ap.parse_args()
    os.makedirs(args.out, exist_ok=True)
    base = args.base.rstrip("/")
    report, failures = {"base": base, "cs": {}, "bpo": {}}, []

    with sync_playwright() as pw:
        browser = pw.chromium.launch()

        # ─────────── CS ───────────
        for tag, width, height in [("1440", 1440, 900), ("390", 390, 844)]:
            ctx = browser.new_context(viewport={"width": width, "height": height}, device_scale_factor=2)
            page = ctx.new_page()
            errors, pageerrors = [], []
            page.on("console", lambda m: errors.append(m.text[:300]) if m.type == "error" else None)
            page.on("pageerror", lambda e: pageerrors.append(str(e)[:300]))

            page.goto(f"{base}/cs/?tenant=krsys-demo", wait_until="domcontentloaded")
            page.wait_for_timeout(4000)
            notice = page.evaluate("() => !!document.querySelector('#csApiNotice')")
            report["cs"][f"notice_hidden-{tag}"] = not notice
            if notice:
                failures.append(f"cs notice still visible at {tag} (스위트 응답인데 안내가 남음)")
            page.screenshot(path=os.path.join(args.out, f"cs-login-{tag}.png"))

            if page.query_selector("button[type=submit]"):
                page.click("button[type=submit]")
            page.wait_for_timeout(3000)
            logged = page.evaluate("() => !!document.querySelector('.ant-layout, .app-shell, aside')")
            tenant_label = page.evaluate("() => localStorage.getItem('kr-ai-cs.tenant')")
            report["cs"][f"login-{tag}"] = {"logged": logged, "tenant": tenant_label}
            if not logged:
                failures.append(f"cs login 실패 at {tag}")

            for route in CS_ROUTES:
                page.goto(f"{base}/cs/#/{route}", wait_until="domcontentloaded")
                page.wait_for_timeout(2200)
                over = overflow(page)
                body = page.inner_text("body")
                rows = page.evaluate("() => document.querySelectorAll('.ag-row').length")
                report["cs"][f"{route}-{tag}"] = {"over": over, "rows": rows, "text": body[:180].replace("\n", " | ")}
                if over > 0:
                    failures.append(f"cs {route} {tag}: 넘침 {over}px")
                page.screenshot(path=os.path.join(args.out, f"cs-{route}-{tag}.png"))
            report["cs"][f"errors-{tag}"] = {"console": errors[:6], "pageerror": pageerrors[:6]}
            if errors or pageerrors:
                failures.append(f"cs errors {tag}: {errors[:3]} {pageerrors[:3]}")
            report["failures"] = failures
            with open(os.path.join(args.out, "report.json"), "w", encoding="utf-8") as fh:
                json.dump(report, fh, ensure_ascii=False, indent=2)
            ctx.close()

        # ─────────── BPO ───────────
        for tag, width, height in [("1440", 1440, 900), ("390", 390, 844)]:
            ctx = browser.new_context(viewport={"width": width, "height": height}, device_scale_factor=2)
            page = ctx.new_page()
            errors, pageerrors = [], []
            page.on("console", lambda m: errors.append(m.text[:300]) if m.type == "error" else None)
            page.on("pageerror", lambda e: pageerrors.append(str(e)[:300]))

            page.goto(f"{base}/bpo/?tenant=krsys-demo", wait_until="domcontentloaded")
            page.wait_for_timeout(4500)
            notice = page.evaluate("() => !!document.querySelector('#bpoApiNotice')")
            report["bpo"][f"notice_hidden-{tag}"] = not notice
            if notice:
                failures.append(f"bpo notice still visible at {tag}")
            page.screenshot(path=os.path.join(args.out, f"bpo-login-{tag}.png"))

            # 스위트가 principal fallback 으로 세션 없이도 열리면 로그인 화면이 없다 — 있는 경우만 누른다.
            if page.query_selector("button.ant-btn-primary"):
                page.click("button.ant-btn-primary")
            page.wait_for_timeout(3500)
            logged = page.evaluate("() => !!document.querySelector('.ant-layout-sider, .ant-layout')")
            tenant_label = page.evaluate("() => localStorage.getItem('krbpo.tenant')")
            report["bpo"][f"login-{tag}"] = {"logged": logged, "tenant": tenant_label}
            if not logged:
                failures.append(f"bpo login 실패 at {tag}")

            for route in BPO_ROUTES:
                page.goto(f"{base}/bpo/#{route}", wait_until="domcontentloaded")
                page.wait_for_timeout(2200)
                over = overflow(page)
                body = page.inner_text("body")
                rows = page.evaluate("() => document.querySelectorAll('.ant-table-row, .ag-row').length")
                name = route.strip("/") or "dashboard"
                report["bpo"][f"{name}-{tag}"] = {"over": over, "rows": rows, "text": body[:180].replace("\n", " | ")}
                if over > 0:
                    failures.append(f"bpo {name} {tag}: 넘침 {over}px")
                page.screenshot(path=os.path.join(args.out, f"bpo-{name}-{tag}.png"))
            report["bpo"][f"errors-{tag}"] = {"console": errors[:6], "pageerror": pageerrors[:6]}
            if errors or pageerrors:
                failures.append(f"bpo errors {tag}: {errors[:3]} {pageerrors[:3]}")
            ctx.close()

        browser.close()

    report["failures"] = failures
    with open(os.path.join(args.out, "report.json"), "w", encoding="utf-8") as fh:
        json.dump(report, fh, ensure_ascii=False, indent=2)
    print(json.dumps({"failures": failures}, ensure_ascii=False, indent=2))
    return 1 if failures else 0


if __name__ == "__main__":
    sys.exit(main())
