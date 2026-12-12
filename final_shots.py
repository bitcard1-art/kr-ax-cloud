#!/usr/bin/env python3
"""최종 라이브 스크린샷 — 계정 페이지(데스크톱·모바일, KO)와 pro 내 계정 연결(헤더·푸터·드로어)."""
import json, os
from playwright.sync_api import sync_playwright

CHROME = "/workspace/tools/chrome-headless-shell-linux64/chrome-headless-shell"
ACC_OUT = "/workspace/work/kr-ax-cloud/screenshots/live"
PRO_OUT = "/workspace/work/pro-aidodo/screenshots/live"
os.makedirs(ACC_OUT, exist_ok=True)
os.makedirs(PRO_OUT, exist_ok=True)

report = {}
with sync_playwright() as p:
    b = p.chromium.launch(executable_path=CHROME)

    # ── 계정 페이지
    for tag, vp in [("desktop-1440", {"width": 1440, "height": 900}), ("mobile-390", {"width": 390, "height": 844})]:
        ctx = b.new_context(viewport=vp, device_scale_factor=1)
        page = ctx.new_page()
        errs = []
        page.on("console", lambda m: errs.append(f"{m.type}: {m.text[:140]}") if m.type == "error" else None)
        page.on("pageerror", lambda e: errs.append(f"pageerror: {str(e)[:140]}"))
        resp = page.goto("https://cloud.aidodo.kr/account/", wait_until="networkidle", timeout=60000)
        page.wait_for_timeout(700)
        page.screenshot(path=f"{ACC_OUT}/final-{tag}-account-ko.png", full_page=True)
        page.evaluate("() => { const el = document.querySelector('#walletSec'); window.scrollTo(0, el.getBoundingClientRect().top + window.scrollY - 74); }")
        page.wait_for_timeout(400)
        page.screenshot(path=f"{ACC_OUT}/final-{tag}-wallet-ko.png")
        report[f"account-{tag}"] = {
            "status": resp.status, "console": errs,
            "overflow": page.evaluate("document.documentElement.scrollWidth - window.innerWidth"),
        }
        ctx.close()

    # ── pro: KO 고정
    for tag, vp, mobile in [("desktop-1440", {"width": 1440, "height": 900}, False),
                            ("mobile-390", {"width": 390, "height": 844}, True)]:
        ctx = b.new_context(viewport=vp, device_scale_factor=1, is_mobile=mobile, has_touch=mobile)
        page = ctx.new_page()
        errs = []
        page.on("console", lambda m: errs.append(f"{m.type}: {m.text[:140]}") if m.type == "error" else None)
        page.on("pageerror", lambda e: errs.append(f"pageerror: {str(e)[:140]}"))
        resp = page.goto("https://pro.aidodo.kr/?lang=ko", wait_until="networkidle", timeout=60000)
        page.wait_for_timeout(900)
        page.screenshot(path=f"{PRO_OUT}/final-{tag}-header-ko.png",
                        clip={"x": 0, "y": 0, "width": vp["width"], "height": 96})
        label = page.locator("header a.nav-account").inner_text().strip()
        # 푸터 바로가기
        page.evaluate("() => window.scrollTo(0, document.body.scrollHeight - 900)")
        page.wait_for_timeout(600)
        page.screenshot(path=f"{PRO_OUT}/final-{tag}-footer-ko.png")
        # 드로어
        page.evaluate("() => window.scrollTo(0, 0)")
        page.click("#sideToggle")
        page.wait_for_timeout(600)
        page.screenshot(path=f"{PRO_OUT}/final-{tag}-drawer-ko.png")
        report[f"pro-{tag}"] = {
            "status": resp.status, "console": errs,
            "overflow": page.evaluate("document.documentElement.scrollWidth - window.innerWidth"),
            "header_label": label,
            "drawer_label": page.locator("#sideAccount").inner_text().replace("\n", " / ").strip(),
        }
        ctx.close()
    b.close()

print(json.dumps(report, ensure_ascii=False, indent=2))
