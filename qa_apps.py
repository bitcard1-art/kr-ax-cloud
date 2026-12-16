#!/usr/bin/env python3
"""AIDODO 앱 다운로드 센터(/apps/) 검사 — 1440 · 390.

    python3 qa_apps.py --base http://127.0.0.1:8899 --out screenshots/consoles/apps
    python3 qa_apps.py --base https://cloud.aidodo.kr --downloads /workspace/downloads

검사: 가로 넘침 0, 콘솔 에러 0, 앱 카드 3장 · APK 링크(download 속성) · 웹(PWA) 링크,
      APK HEAD 200, 지인에게 보내기 버튼 동작(클립보드 대신 토스트 확인), 스크린샷.
"""
import argparse
import json
import os
import sys

os.environ.setdefault("LD_LIBRARY_PATH", "/workspace/.libs/ext/usr/lib/x86_64-linux-gnu")
import urllib.request
from playwright.sync_api import sync_playwright

APKS = [
    ("aidodo-kamf-v1.0.9.apk", "https://kamf.aidodo.kr"),
    ("aidodo-pro-v1.0.7.apk", "https://pro.aidodo.kr"),
    ("aidodo-showcase-v1.0.6.apk", "https://showcase.aidodo.kr"),
]


def head_ok(url):
    try:
        request = urllib.request.Request(url, method="HEAD")
        with urllib.request.urlopen(request, timeout=20) as response:
            return response.status, response.headers.get("content-length")
    except Exception as exc:  # noqa: BLE001
        return f"ERR {exc}", None


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--base", default="http://127.0.0.1:8899")
    ap.add_argument("--out", default="screenshots/consoles/apps")
    ap.add_argument("--downloads", default="")
    args = ap.parse_args()
    os.makedirs(args.out, exist_ok=True)
    base = args.base.rstrip("/")

    report, failures = {"base": base, "apk_head": {}, "views": {}}, []

    for name, _ in APKS:
        status, length = head_ok(f"{base}/apps/{name}")
        report["apk_head"][name] = {"status": status, "length": length}
        if status != 200:
            failures.append(f"APK HEAD {name}: {status}")

    with sync_playwright() as pw:
        browser = pw.chromium.launch()
        for tag, width, height in [("1440", 1440, 900), ("390", 390, 844)]:
            ctx = browser.new_context(viewport={"width": width, "height": height}, device_scale_factor=2,
                                      permissions=["clipboard-read", "clipboard-write"])
            page = ctx.new_page()
            errors, pageerrors = [], []
            page.on("console", lambda m: errors.append(m.text[:300]) if m.type == "error" else None)
            page.on("pageerror", lambda e: pageerrors.append(str(e)[:300]))
            page.goto(f"{base}/apps/", wait_until="domcontentloaded")
            page.wait_for_timeout(900)

            state = {}
            state["title"] = page.title()
            state["overflow"] = page.evaluate(
                "() => Math.max(0, Math.max(document.documentElement.scrollWidth, document.body.scrollWidth) - window.innerWidth)"
            )
            state["cards"] = page.eval_on_selector_all(
                ".app-card",
                """els => els.map(el => {
                    const apk = el.querySelector('a[download]');
                    const web = Array.from(el.querySelectorAll('a.btn')).find(a => !a.hasAttribute('download'));
                    const r = el.getBoundingClientRect();
                    return {
                        name: (el.querySelector('h3')||{}).textContent,
                        version: Array.from(el.querySelectorAll('.tag')).map(t => t.textContent)[0],
                        apk: apk ? apk.getAttribute('href') : null,
                        download: apk ? apk.getAttribute('download') : null,
                        web: web ? web.getAttribute('href') : null,
                        w: Math.round(r.width), h: Math.round(r.height),
                    };
                })""",
            )
            for card, (apk_file, web_url) in zip(state["cards"], APKS):
                if card["apk"] != f"/apps/{apk_file}":
                    failures.append(f"apps {tag}: {card['name']} apk={card['apk']}")
                if card["download"] is None:
                    failures.append(f"apps {tag}: {card['name']} download 속성 없음")
                if card["web"] != web_url:
                    failures.append(f"apps {tag}: {card['name']} web={card['web']}")

            # 스크린샷은 페이지 맨 위에서(히어로 + 첫 카드가 보이게) 먼저 남긴다.
            page.evaluate("() => window.scrollTo(0, 0)")
            page.wait_for_timeout(300)
            page.screenshot(path=os.path.join(args.out, f"apps-{tag}.png"))
            if args.downloads and tag == "390":
                page.screenshot(path=os.path.join(args.downloads, "cloud-apps-390.png"))

            # 지인에게 보내기 — 토스트가 뜨는지(공유 시트는 헤드리스에서 없음 → 복사 경로)
            page.click("[data-share-app]")
            page.wait_for_timeout(700)
            state["share_toast"] = page.evaluate(
                "() => { const t = document.getElementById('toast'); return t && t.classList.contains('show') ? t.textContent : null; }"
            )
            if not state["share_toast"]:
                failures.append(f"apps {tag}: 공유 토스트가 뜨지 않음")

            state["console"] = errors[:5]
            state["pageerror"] = pageerrors[:5]
            if errors or pageerrors:
                failures.append(f"apps {tag}: {errors[:2]} {pageerrors[:2]}")

            report["views"][tag] = state
            ctx.close()
        browser.close()

    report["failures"] = failures
    with open(os.path.join(args.out, "report.json"), "w", encoding="utf-8") as fh:
        json.dump(report, fh, ensure_ascii=False, indent=2)
    print(json.dumps({"failures": failures,
                      "head": report["apk_head"],
                      "views": {k: {kk: v[kk] for kk in ("overflow", "share_toast", "console", "pageerror")} for k, v in report["views"].items()}},
                     ensure_ascii=False, indent=2))
    return 1 if failures else 0


if __name__ == "__main__":
    sys.exit(main())
