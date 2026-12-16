#!/usr/bin/env python3
"""라이브 확인 — /lab/ → /apps/ 링크, /apps/ APK 다운로드가 실제로 내려받히는지."""
import os

os.environ.setdefault("LD_LIBRARY_PATH", "/workspace/.libs/ext/usr/lib/x86_64-linux-gnu")
from playwright.sync_api import sync_playwright

BASE = "https://cloud.aidodo.kr"

with sync_playwright() as pw:
    browser = pw.chromium.launch()
    ctx = browser.new_context(viewport={"width": 390, "height": 844}, accept_downloads=True)
    page = ctx.new_page()

    # 1) /lab/ 상단 메뉴 + 테스트 공간 버튼 → /apps/
    page.goto(f"{BASE}/lab/", wait_until="domcontentloaded")
    page.wait_for_timeout(900)
    nav = page.eval_on_selector_all(".nav-links a", "els => els.map(a => [a.textContent.trim(), a.getAttribute('href')])")
    cta = page.eval_on_selector_all(".ts-apps a", "els => els.map(a => [a.textContent.trim(), a.getAttribute('href')])")
    print("lab nav:", nav)
    print("lab cta:", cta)

    # 2) 버튼을 눌러 실제 이동하는지
    page.click(".ts-apps a")
    page.wait_for_timeout(1500)
    print("after cta click url:", page.url, "| title:", page.title())

    # 3) 첫 APK 다운로드
    with page.expect_download(timeout=60000) as info:
        page.click("a[download]")
    download = info.value
    path = download.path()
    print("download:", download.suggested_filename, "| bytes:", os.path.getsize(path) if path else None)

    browser.close()
