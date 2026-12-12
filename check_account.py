#!/usr/bin/env python3
"""cloud.aidodo.kr/account/ 검증 — 콘솔 에러 0, 레이아웃 넘침 0, 스크린샷."""
import json, os, sys
from playwright.sync_api import sync_playwright

BASE = os.environ.get("ACC_URL", "http://127.0.0.1:8123/account/")
OUT = os.environ.get("ACC_OUT", "/workspace/work/kr-ax-cloud/screenshots")
os.makedirs(OUT, exist_ok=True)
CHROME = "/workspace/tools/chrome-headless-shell-linux64/chrome-headless-shell"

report = {}


def watch(page, bucket):
    page.on("console", lambda m: bucket.append(f"{m.type}: {m.text[:200]}") if m.type in ("error", "warning") else None)
    page.on("pageerror", lambda e: bucket.append(f"pageerror: {str(e)[:200]}"))


def probe(page, tag):
    return {
        "tag": tag,
        "url": page.url,
        "title": page.title(),
        "h1": page.inner_text("h1")[:120] if page.locator("h1").count() else None,
        "wallet_title": page.inner_text("#walletTitle") if page.locator("#walletTitle").count() else None,
        "wallet_visible": page.locator("#walletSec").is_visible(),
        "wallet_balance": page.inner_text("#walletBalance"),
        "wallet_cards": page.locator(".wcard").count(),
        "chips": page.locator(".pchip").count(),
        "overflow": page.evaluate("document.documentElement.scrollWidth - window.innerWidth"),
        "overlaps": page.evaluate(
            """() => {
              const bad = [];
              const els = [...document.querySelectorAll('.wcard, .wbar, .wnote, .panel, .auth-card')];
              for (let i = 0; i < els.length; i++) {
                for (let j = i + 1; j < els.length; j++) {
                  const a = els[i].getBoundingClientRect(), b = els[j].getBoundingClientRect();
                  if (a.width && b.width && a.left < b.right - 1 && b.left < a.right - 1 &&
                      a.top < b.bottom - 1 && b.top < a.bottom - 1) bad.push([els[i].className, els[j].className]);
                }
              }
              return bad;
            }"""
        ),
    }


def run():
    with sync_playwright() as p:
        b = p.chromium.launch(executable_path=CHROME)

        for tag, vp in [("desktop-1440", {"width": 1440, "height": 900}), ("mobile-390", {"width": 390, "height": 844})]:
            ctx = b.new_context(viewport=vp, device_scale_factor=1)
            page = ctx.new_page()
            msgs = []
            watch(page, msgs)
            resp = page.goto(BASE, wait_until="networkidle", timeout=60000)
            page.wait_for_timeout(600)
            r = probe(page, tag)
            r["status"] = resp.status if resp else None
            r["console"] = msgs
            page.screenshot(path=f"{OUT}/{tag}-01-auth-ko.png", full_page=True)
            # wallet section alone
            page.evaluate("() => { const el = document.querySelector('#walletSec'); window.scrollTo(0, el.getBoundingClientRect().top + window.scrollY - 74); }")
            page.wait_for_timeout(400)
            page.locator("#walletSec").screenshot(path=f"{OUT}/{tag}-02-wallet-ko.png")
            # EN
            page.click('.lang button[data-lang="en"]')
            page.wait_for_timeout(400)
            r["en_h1"] = page.inner_text("h1")
            r["en_wallet_title"] = page.inner_text("#walletTitle")
            r["en_wallet_note"] = page.inner_text(".wnote")[:160]
            page.locator("#walletSec").screenshot(path=f"{OUT}/{tag}-03-wallet-en.png")
            page.screenshot(path=f"{OUT}/{tag}-04-auth-en.png", full_page=True)
            report[tag] = r
            ctx.close()

        b.close()
    print(json.dumps(report, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    run()
