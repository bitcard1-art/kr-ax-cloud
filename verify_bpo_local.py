#!/usr/bin/env python3
"""로컬 UI 검증 — 포털 「AI 아웃소싱 (6대 업무)」 요청→산출물→승인→수정요청→삭제, KO/EN, 1440/390."""
import json, os, sys, time
from playwright.sync_api import sync_playwright

BASE = os.environ.get("PORTAL_BASE", "http://127.0.0.1:8088")
API = os.environ.get("API_BASE", "http://127.0.0.1:8099")
TOKEN = os.environ["KRSYS_PILOT_PORTAL_TOKEN"]
CHROME = "/workspace/tools/chrome-headless-shell-linux64/chrome-headless-shell"
OUT = os.environ.get("SHOT_DIR", "/workspace/work/kr-ax-cloud/screenshots/bpo")
os.makedirs(OUT, exist_ok=True)

report = {"console_errors": [], "flows": {}, "layout": {}}


def attach(page, tag):
    def on_console(msg):
        if msg.type == "error":
            report["console_errors"].append({"where": tag, "text": msg.text[:300]})

    page.on("console", on_console)
    page.on("pageerror", lambda e: report["console_errors"].append({"where": tag, "text": f"pageerror:{str(e)[:300]}"}))


def login(page):
    page.goto(f"{BASE}/portal/", wait_until="domcontentloaded")
    page.evaluate(f"localStorage.setItem('krx.portal.api', {json.dumps(API)})")
    page.goto(f"{BASE}/portal/", wait_until="domcontentloaded")
    page.wait_for_selector("#tokenInput", timeout=20000)
    page.fill("#tokenInput", TOKEN)
    page.click("#loginBtn")
    page.wait_for_selector("#app:not(.hidden)", timeout=25000)


def nav(page):
    page.click("button[data-view=bpo]")
    page.wait_for_selector("#view-bpo:not(.hidden)", timeout=15000)
    page.wait_for_selector("#bpoCards .bpo-card", timeout=30000)


def pick(page, service):
    page.click(f"#bpoCards [data-bpo-service={service}]")
    page.wait_for_selector(f"#bpf_{service}_x, #bpoFormPanel:not([hidden])", timeout=5000)


def run_service(page, service, shot=None):
    pick(page, service)
    page.click("#bpoSampleBtn")
    page.wait_for_function(
        """(id) => Array.from(document.querySelectorAll('#bpoFormFields input, #bpoFormFields textarea'))
             .some((el) => el.value && el.value.trim().length > 0)""",
        arg=service,
        timeout=20000,
    )
    page.click("#bpoRunBtn")
    page.wait_for_selector("#bpoResultPanel:not([hidden])", timeout=90000)
    page.wait_for_timeout(800)
    title = page.inner_text("#bpoResultTitle")
    sections = page.locator("#bpoResultBody .bpo-sec").count()
    tables = page.locator("#bpoResultBody .bpo-tw table").count()
    files = page.locator("#bpoResultBody [data-bpo-file]").count()
    if shot:
        page.screenshot(path=f"{OUT}/{shot}", full_page=True)
    return {"title": title, "sections": sections, "tables": tables, "files": files}


def main():
    with sync_playwright() as p:
        browser = p.chromium.launch(executable_path=CHROME, args=["--no-sandbox"])
        ctx = browser.new_context(viewport={"width": 1440, "height": 900})
        page = ctx.new_page()
        attach(page, "desktop")
        login(page)
        nav(page)
        cards = page.locator("#bpoCards .bpo-card").count()
        report["flows"]["cards"] = cards
        page.screenshot(path=f"{OUT}/local-1440-01-services.png", full_page=True)

        report["flows"]["finance"] = run_service(page, "finance_assist", "local-1440-02-finance.png")
        # 승인
        page.click("#bpoApproveBtn")
        page.wait_for_timeout(1200)
        page.wait_for_selector("#bpoResultBadges .badge.b-approved", timeout=25000)
        report["flows"]["finance"]["status_after_approve"] = page.inner_text("#bpoResultBadges")

        report["flows"]["trade"] = run_service(page, "trade_docs", "local-1440-03-trade.png")
        # 수정 요청
        page.click("#bpoReviseBtn")
        page.wait_for_selector("#bpoRevReason", timeout=5000)
        page.fill("#bpoRevReason", "바이어 주소와 인코텀즈를 다시 확인해 주세요")
        page.click("#bpoRevGo")
        page.wait_for_timeout(1500)
        report["flows"]["trade"]["revision_toast"] = page.inner_text("#toast")
        page.wait_for_selector("#bpoFormPanel:not([hidden])", timeout=10000)
        report["flows"]["trade"]["prefilled"] = page.input_value("#bpf_buyer_name")

        report["flows"]["research"] = run_service(page, "research_brief", "local-1440-04-research.png")
        # 산출물 CSV 다운로드
        with page.expect_download(timeout=20000) as dl:
            page.locator("#bpoResultBody [data-bpo-file]").first.click()
        d = dl.value
        path = f"{OUT}/download-{d.suggested_filename}"
        d.save_as(path)
        report["flows"]["research"]["download"] = {"name": d.suggested_filename, "bytes": os.path.getsize(path)}

        # EN 전환
        page.click("button[data-lang=en]")
        page.wait_for_timeout(1500)
        report["flows"]["en_label"] = page.inner_text("#bpoCards .bpo-card b")
        page.screenshot(path=f"{OUT}/local-1440-05-en.png", full_page=True)
        page.click("button[data-lang=ko]")
        page.wait_for_timeout(1200)

        report["layout"]["desktop"] = page.evaluate(
            "({sw: document.documentElement.scrollWidth, cw: document.documentElement.clientWidth})"
        )

        # 모바일
        m = browser.new_context(viewport={"width": 390, "height": 844})
        mp = m.new_page()
        attach(mp, "mobile")
        login(mp)
        nav(mp)
        mp.screenshot(path=f"{OUT}/local-390-01-services.png", full_page=True)
        pick(mp, "cs_24h")
        mp.click("#bpoSampleBtn")
        mp.wait_for_function(
            """() => Array.from(document.querySelectorAll('#bpoFormFields input, #bpoFormFields textarea'))
                 .some((el) => el.value && el.value.trim().length > 0)""",
            timeout=20000,
        )
        mp.click("#bpoRunBtn")
        mp.wait_for_selector("#bpoResultPanel:not([hidden])", timeout=90000)
        mp.wait_for_timeout(800)
        mp.screenshot(path=f"{OUT}/local-390-02-result.png", full_page=True)
        report["layout"]["mobile"] = mp.evaluate(
            "({sw: document.documentElement.scrollWidth, cw: document.documentElement.clientWidth})"
        )
        browser.close()

    print(json.dumps(report, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
