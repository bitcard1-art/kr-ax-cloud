#!/usr/bin/env python3
"""AIDODO AI Lab (/lab/) QA — 1440·390 실증 흐름 E2E.

로컬: python3 qa_lab.py --base http://127.0.0.1:8899 --out screenshots/lab/local
라이브: python3 qa_lab.py --base https://cloud.aidodo.kr --api https://api.aidodo.kr --out screenshots/lab/live --downloads /workspace/downloads
"""
import argparse
import json
import os
import re
import sys
from playwright.sync_api import sync_playwright

EXTERNAL_HOSTS = ("cs.aidodo.kr", "account-widget", "favicon", "cdn.jsdelivr.net", "panc.krsys.net", "account/session")
# 브라우저가 네트워크 응답을 그대로 남기는 줄(우리 JS 오류가 아님) — 따로 센다.
NETWORK_NOISE = ("Failed to load resource",)


def is_external(msg):
    return any(h in msg for h in EXTERNAL_HOSTS)


def collect(page, sink):
    def on_console(m):
        if m.type != "error":
            return
        if is_external(m.text):
            return
        if any(n in m.text for n in NETWORK_NOISE):
            sink.setdefault("network_noise", []).append(m.text[:200])
            return
        sink["console"].append(m.text[:400])

    def on_pageerror(e):
        sink["pageerror"].append(str(e)[:400])

    def on_requestfailed(req):
        url = req.url
        if any(h in url for h in EXTERNAL_HOSTS):
            return
        sink["requestfailed"].append(f"{req.method} {url} {req.failure}")

    page.on("console", on_console)
    page.on("pageerror", on_pageerror)
    page.on("requestfailed", on_requestfailed)


def overflow(page):
    return page.evaluate(
        "() => ({doc: document.documentElement.scrollWidth, client: document.documentElement.clientWidth, body: document.body.scrollWidth})"
    )


def shots(page, out, name, full=True):
    os.makedirs(out, exist_ok=True)
    path = os.path.join(out, name)
    page.screenshot(path=path, full_page=full)
    return path


def create_and_run(page, base, api, preset="krsys-public", solution_cc=False, out=None, tag=""):
    page.goto(f"{base}/lab/?api={api}&lang=ko", wait_until="networkidle")
    page.wait_for_selector("#presetChips button", timeout=15000)
    page.wait_for_selector("#solutionCards article", timeout=15000)
    page.click(f'[data-preset="{preset}"]')
    page.click("#createTenant")
    page.wait_for_selector("#tenantCard:not(.hidden)", timeout=15000)
    tenant = page.inner_text("#tenantId")
    page.click("#goStep2")
    page.wait_for_timeout(300)
    if solution_cc:
        page.click('#solutionPicker [data-pick="callcenter-parallel"]')
    page.click("#runBtn")
    page.wait_for_selector("#runTabs .lab-tab", timeout=30000)
    page.wait_for_timeout(400)
    tabs = page.eval_on_selector_all("#runTabs .lab-tab", "els => els.map(e => e.textContent.trim())")
    metrics = page.eval_on_selector_all("#runMetrics .lab-metric", "els => els.map(e => e.textContent.trim())")
    ov = overflow(page)
    if out:
        shots(page, out, f"{tag}step2.png")
    return tenant, tabs, metrics, ov


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--base", default="http://127.0.0.1:8899")
    ap.add_argument("--api", default=None)
    ap.add_argument("--out", default="screenshots/lab/local")
    ap.add_argument("--downloads", default=None)
    ap.add_argument("--hook", default="https://httpbin.org/post")
    args = ap.parse_args()
    api = args.api or args.base
    base = args.base.rstrip("/")
    report = {"base": base, "api": api, "desktop": {}, "mobile": {}, "console": [], "pageerror": [], "requestfailed": [], "network_noise": []}
    sink = {"console": report["console"], "pageerror": report["pageerror"], "requestfailed": report["requestfailed"], "network_noise": report["network_noise"]}

    with sync_playwright() as p:
        browser = p.chromium.launch()
        ctx = browser.new_context(viewport={"width": 1440, "height": 900}, device_scale_factor=1)
        page = ctx.new_page()
        collect(page, sink)

        page.goto(f"{base}/lab/?api={api}&lang=ko", wait_until="networkidle")
        page.wait_for_selector("#solutionCards article", timeout=20000)
        report["desktop"]["solutions"] = page.eval_on_selector_all("#solutionCards article", "els => els.length")
        report["desktop"]["presets"] = page.eval_on_selector_all("#presetChips button", "els => els.length")
        report["desktop"]["api_state"] = page.inner_text("#apiState")
        report["desktop"]["hero_overflow"] = overflow(page)
        shots(page, args.out, "1440-hero.png")
        # 전체 페이지(폼·보안 섹션 포함)
        shots(page, args.out, "1440-full.png")

        tenant, tabs, metrics, ov = create_and_run(page, base, api, out=args.out, tag="1440-")
        report["desktop"]["tenant"] = tenant
        report["desktop"]["tabs"] = tabs
        report["desktop"]["metrics"] = metrics
        report["desktop"]["step2_overflow"] = ov

        # 사업계획서 탭
        page.click('#runTabs [data-tab="business_plan"]')
        page.wait_for_selector("#runBody .doc-view", timeout=5000)
        report["desktop"]["plan_has_title"] = "사업계획서" in page.inner_text("#runBody")
        shots(page, args.out, "1440-plan.png")

        # 3단계 — 어댑터·웹훅·패키지
        page.click("#goStep3")
        page.wait_for_selector("#adapterSummary .cell", timeout=10000)
        page.wait_for_timeout(600)
        report["desktop"]["adapter_cells"] = page.eval_on_selector_all("#adapterSummary .cell", "els => els.length")
        report["desktop"]["pkg_files"] = page.eval_on_selector_all("#pkgFiles div code", "els => els.map(e => e.textContent)")
        report["desktop"]["step3_overflow"] = overflow(page)
        shots(page, args.out, "1440-step3.png")

        # 웹훅 차단(메타데이터) → 실패 체크리스트
        page.fill("#f_hook_url", "https://169.254.169.254/latest/meta-data/")
        page.click("#hookBtn")
        page.wait_for_selector("#hookLog.show", timeout=15000)
        page.wait_for_timeout(300)
        report["desktop"]["blocked_msg"] = page.inner_text("#hookMsg")
        checks = page.eval_on_selector_all("#hookChecks .hook-check", "els => els.map(e => ({text: e.textContent.trim(), ok: e.classList.contains('ok')}))")
        report["desktop"]["blocked_checks"] = checks
        shots(page, args.out, "1440-hook-blocked.png")

        # 웹훅 성공(공개 echo)
        page.fill("#f_hook_url", args.hook)
        page.click("#hookBtn")
        page.wait_for_timeout(1500)
        page.wait_for_selector("#hookResult .hook-result", timeout=20000)
        report["desktop"]["hook_msg"] = page.inner_text("#hookMsg")
        report["desktop"]["hook_result"] = page.inner_text("#hookResult .hook-result")[:600]
        shots(page, args.out, "1440-hook-success.png")

        # ZIP 다운로드
        try:
            with page.expect_download(timeout=30000) as dl:
                page.click("#pkgZip")
            download = dl.value
            target = None
            if args.downloads:
                os.makedirs(args.downloads, exist_ok=True)
                target = os.path.join(args.downloads, download.suggested_filename)
            else:
                os.makedirs(args.out, exist_ok=True)
                target = os.path.join(args.out, download.suggested_filename)
            download.save_as(target)
            report["desktop"]["download"] = {"name": download.suggested_filename, "path": target, "bytes": os.path.getsize(target)}
        except Exception as e:  # noqa: BLE001
            report["desktop"]["download_error"] = str(e)[:300]

        # 모바일 390
        mob = browser.new_context(viewport={"width": 390, "height": 844}, device_scale_factor=2, is_mobile=True, has_touch=True)
        mp = mob.new_page()
        collect(mp, sink)
        mp.goto(f"{base}/lab/?api={api}&lang=ko", wait_until="networkidle")
        mp.wait_for_selector("#solutionCards article", timeout=20000)
        report["mobile"]["hero_overflow"] = overflow(mp)
        shots(mp, args.out, "390-hero.png", full=False)
        shots(mp, args.out, "390-full.png")
        mtenant, mtabs, mmetrics, mov = create_and_run(mp, base, api, solution_cc=True, out=args.out, tag="390-")
        report["mobile"]["tenant"] = mtenant
        report["mobile"]["tabs"] = mtabs
        report["mobile"]["metrics"] = mmetrics
        report["mobile"]["step2_overflow"] = mov
        mp.click('#runTabs [data-tab="script_tree"]')
        mp.wait_for_selector("#runBody .tree-node", timeout=8000)
        report["mobile"]["tree_nodes"] = mp.eval_on_selector_all("#runBody .tree-node", "els => els.length")
        shots(mp, args.out, "390-script.png")
        mp.click("#goStep3")
        mp.wait_for_selector("#adapterSummary .cell", timeout=10000)
        mp.wait_for_timeout(400)
        report["mobile"]["step3_overflow"] = overflow(mp)
        report["mobile"]["adapter_cells"] = mp.eval_on_selector_all("#adapterSummary .cell", "els => els.length")
        shots(mp, args.out, "390-step3.png", full=False)

        browser.close()

    report["console_errors"] = len(report["console"])
    report["page_errors"] = len(report["pageerror"])
    print(json.dumps(report, ensure_ascii=False, indent=2))
    bad = []
    if report["pageerror"]:
        bad.append("pageerror")
    if report["console"]:
        bad.append("console")
    for k in ("hero_overflow", "step2_overflow", "step3_overflow"):
        for scope in ("desktop", "mobile"):
            o = report[scope].get(k)
            if o and o["doc"] > o["client"]:
                bad.append(f"overflow:{scope}:{k}:{o}")
    if bad:
        print("FAIL " + ", ".join(bad), file=sys.stderr)
        return 1
    print("PASS")
    return 0


if __name__ == "__main__":
    sys.exit(main())
