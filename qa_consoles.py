#!/usr/bin/env python3
"""cloud.aidodo.kr 테스트 공간 QA — /lab/ · /cs/ · /bpo/ (1440 · 390).

로컬(정적 서버, API 목):
    python3 qa_consoles.py --base http://127.0.0.1:8899 --mock-api \
        --out screenshots/consoles/local --downloads /workspace/downloads

라이브:
    python3 qa_consoles.py --base https://cloud.aidodo.kr \
        --out screenshots/consoles/live --downloads /workspace/downloads

검사: 콘솔 에러 / pageerror / 가로 넘침(0px) / 4대 패키지 카드 / CS·BPO API 베이스 배선 / 스크린샷.
"""
import argparse
import json
import os
import sys

os.environ.setdefault("LD_LIBRARY_PATH", "/workspace/.libs/ext/usr/lib/x86_64-linux-gnu")

from playwright.sync_api import sync_playwright

VIEWPORTS = [("1440", 1440, 900), ("390", 390, 844)]

CARDS = [
    ("PRD-SALES-01", "영업 AI", "https://cloud.aidodo.kr/sales/"),
    ("PRD-EDC-01", "콜센터 EDC", "https://bpo.aidodo.kr/edc/"),
    ("PRD-CS-01", "고객센터 CS", "https://cloud.aidodo.kr/cs/"),
    ("PRD-BPO-01", "AI BPO 관제", "https://cloud.aidodo.kr/bpo/"),
]

# 우리 JS 오류가 아닌 브라우저 네트워크 잡음.
NETWORK_NOISE = (
    "Failed to load resource",
    "net::ERR_",
    "CORS policy",
    "Access to fetch",
)


def fresh(page):
    return {"console": [], "pageerror": [], "network_noise": [], "requests": []}


def attach(page, sink, api_hosts):
    def on_console(msg):
        if msg.type != "error":
            return
        text = msg.text[:400]
        if any(noise in text for noise in NETWORK_NOISE):
            sink["network_noise"].append(text)
        else:
            sink["console"].append(text)

    def on_pageerror(err):
        sink["pageerror"].append(str(err)[:400])

    def on_request(req):
        url = req.url
        if any(host in url for host in api_hosts):
            sink["requests"].append({"method": req.method, "url": url})

    page.on("console", on_console)
    page.on("pageerror", on_pageerror)
    page.on("request", on_request)


def overflow(page):
    return page.evaluate(
        """() => {
            const de = document.documentElement;
            const body = document.body;
            const widest = Math.max(de.scrollWidth, body ? body.scrollWidth : 0);
            const vw = window.innerWidth;
            const offenders = [];
            document.querySelectorAll('body *').forEach((el) => {
                const r = el.getBoundingClientRect();
                if (r.width === 0 && r.height === 0) return;
                if (r.right > vw + 1 || r.left < -1) {
                    const cs = getComputedStyle(el);
                    if (cs.position === 'fixed') return;
                    offenders.push({
                        tag: el.tagName.toLowerCase(),
                        cls: (el.className || '').toString().slice(0, 60),
                        right: Math.round(r.right),
                        left: Math.round(r.left),
                    });
                }
            });
            return { widest, vw, over: Math.max(0, widest - vw), offenders: offenders.slice(0, 6) };
        }"""
    )


def check_lab(page, tag, sink, out_dir):
    page.goto(page.url, wait_until="domcontentloaded")
    page.wait_for_timeout(1500)
    state = {}
    state["title"] = page.title()
    state["h2"] = page.eval_on_selector("#testspaceTitle", "el => el.textContent.trim()", strict=False)
    cards = page.eval_on_selector_all(
        "#testspaceGrid a.ts-card",
        """els => els.map(el => ({
            code: (el.querySelector('.ts-code')||{}).textContent,
            name: (el.querySelector('h3')||{}).textContent,
            href: el.getAttribute('href'),
            target: el.getAttribute('target'),
            box: (() => { const r = el.getBoundingClientRect(); return {w: Math.round(r.width), h: Math.round(r.height), top: Math.round(r.top)}; })(),
        }))""",
    )
    state["cards"] = cards
    state["navLink"] = page.eval_on_selector_all(
        ".nav-links a", "els => els.map(el => ({text: el.textContent.trim(), href: el.getAttribute('href')}))"
    )
    # 첫 화면(스크롤 0) 안에 4장이 모두 보이는지 — 카드 하단이 뷰포트 높이 안에 있는지
    state["cards_in_first_screen"] = page.evaluate(
        """() => {
            const vh = window.innerHeight;
            const cards = Array.from(document.querySelectorAll('#testspaceGrid a.ts-card'));
            return cards.filter(el => el.getBoundingClientRect().bottom <= vh + 1).length;
        }"""
    )
    state["overflow"] = overflow(page)
    # EN 토글 — 4대 패키지 제목이 영어로 바뀌는지
    page.select_option("#langSelect", "en")
    page.wait_for_timeout(400)
    state["h2_en"] = page.eval_on_selector("#testspaceTitle", "el => el.textContent.trim()", strict=False)
    state["first_card_en"] = page.eval_on_selector("#testspaceGrid a.ts-card h3", "el => el.textContent.trim()", strict=False)
    page.select_option("#langSelect", "ko")
    page.wait_for_timeout(300)
    state["h2_ko_back"] = page.eval_on_selector("#testspaceTitle", "el => el.textContent.trim()", strict=False)

    page.screenshot(path=os.path.join(out_dir, f"lab-{tag}.png"), full_page=False)

    # 앵커 이동(#testspace) — 상단 내비에서 한 번에 오는지
    page.goto(page.url.split("#")[0] + "#testspace", wait_until="domcontentloaded")
    page.wait_for_timeout(600)
    state["anchor_scroll"] = page.evaluate("() => Math.round(window.scrollY)")
    return state


def check_console(page, tag, sink, suite_base, out_dir, name):
    page.goto(page.url, wait_until="domcontentloaded")
    page.wait_for_timeout(2500)
    state = {}
    state["title"] = page.title()
    state["body_text"] = page.inner_text("body")[:600]
    state["root_children"] = page.eval_on_selector("#root", "el => el.children.length", strict=False)
    state["overflow"] = overflow(page)
    state["notice"] = page.evaluate(
        """() => {
            const el = document.querySelector('#csApiNotice, #bpoApiNotice');
            return el ? el.textContent.trim().slice(0, 200) : null;
        }"""
    )
    api_hits = [r for r in sink["requests"] if suite_base in r["url"]]
    state["api_hits"] = api_hits[:8]
    state["api_hit_count"] = len(api_hits)
    state["tenant_param"] = page.evaluate("() => localStorage.getItem('kr-ai-cs.tenant') || localStorage.getItem('krbpo.tenant')")
    page.screenshot(path=os.path.join(out_dir, f"{name}-{tag}.png"), full_page=False)
    return state


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--base", default="http://127.0.0.1:8899")
    ap.add_argument("--out", default="screenshots/consoles/local")
    ap.add_argument("--downloads", default="")
    ap.add_argument("--mock-api", action="store_true", help="api.aidodo.kr 요청을 목으로 응답(로컬 전용)")
    args = ap.parse_args()

    os.makedirs(args.out, exist_ok=True)
    if args.downloads:
        os.makedirs(args.downloads, exist_ok=True)

    base = args.base.rstrip("/")
    report = {"base": base, "mock_api": args.mock_api, "results": {}}
    api_hosts = ("api.aidodo.kr",)

    with sync_playwright() as pw:
        browser = pw.chromium.launch()

        for tag, width, height in VIEWPORTS:
            ctx = browser.new_context(viewport={"width": width, "height": height}, device_scale_factor=2)
            page = ctx.new_page()
            sink = fresh(page)
            attach(page, sink, api_hosts)

            if args.mock_api:
                def route_api(route, request):
                    url = request.url
                    if "/health" in url:
                        body = {"ok": False, "error": "not_found"}
                        route.fulfill(status=404, content_type="application/json", body=json.dumps(body))
                    elif "/api/v1/cs/auth/me" in url or "/api/v1/bpo/auth/me" in url:
                        route.fulfill(status=401, content_type="application/json",
                                      body=json.dumps({"success": False, "error": {"code": "UNAUTHORIZED"}, "message": "세션이 없습니다"}))
                    elif "/api/v1/cs/meta" in url:
                        route.fulfill(status=200, content_type="application/json",
                                      body=json.dumps({"success": True, "data": {"integrationMode": "standalone", "products": [],
                                                                                  "masking": {"version": "v1", "points": ["name", "phone"]},
                                                                                  "policy": {"priceNote": "표기 가격만"}}}))
                    else:
                        route.fulfill(status=404, content_type="application/json",
                                      body=json.dumps({"success": False, "error": {"code": "NOT_FOUND"}, "message": "준비 중"}))
                page.route("https://api.aidodo.kr/**", route_api)

            lab_url = f"{base}/lab/"
            page.goto(lab_url, wait_until="domcontentloaded")
            report["results"][f"lab-{tag}"] = dict(state=check_lab(page, tag, sink, args.out),
                                                   console=sink["console"], pageerror=sink["pageerror"],
                                                   noise=len(sink["network_noise"]))

            cs_sink = fresh(page)
            attach(page, cs_sink, api_hosts)
            if args.mock_api:
                page.unroute("https://api.aidodo.kr/**")
                page.route("https://api.aidodo.kr/**", route_api)
            page.goto(f"{base}/cs/", wait_until="domcontentloaded")
            report["results"][f"cs-{tag}"] = dict(
                state=check_console(page, tag, cs_sink, "api.aidodo.kr/v1/cs-suite", args.out, "cloud-cs"),
                console=cs_sink["console"], pageerror=cs_sink["pageerror"], noise=len(cs_sink["network_noise"]))

            bpo_sink = fresh(page)
            attach(page, bpo_sink, api_hosts)
            page.goto(f"{base}/bpo/", wait_until="domcontentloaded")
            report["results"][f"bpo-{tag}"] = dict(
                state=check_console(page, tag, bpo_sink, "api.aidodo.kr/v1/bpo-suite", args.out, "cloud-bpo"),
                console=bpo_sink["console"], pageerror=bpo_sink["pageerror"], noise=len(bpo_sink["network_noise"]))

            ctx.close()

        browser.close()

    with open(os.path.join(args.out, "report.json"), "w", encoding="utf-8") as fh:
        json.dump(report, fh, ensure_ascii=False, indent=2)

    # ── 요약 ──
    failures = []
    for key, item in report["results"].items():
        st = item["state"]
        if item["console"] or item["pageerror"]:
            failures.append(f"{key}: console={item['console'][:2]} pageerror={item['pageerror'][:2]}")
        if st.get("overflow", {}).get("over", 0) > 0:
            failures.append(f"{key}: overflow {st['overflow']['over']}px {st['overflow'].get('offenders')}")
        if key.startswith("lab-"):
            codes = [c["code"] for c in st["cards"]
                     if c["code"]]
            expect = [c[0] for c in CARDS]
            if codes != expect:
                failures.append(f"{key}: cards {codes} != {expect}")
            for card, spec in zip(st["cards"], CARDS):
                if card["href"] != spec[2]:
                    failures.append(f"{key}: href {card['code']} -> {card['href']} != {spec[2]}")
                if card["target"] != "_blank":
                    failures.append(f"{key}: {card['code']} target={card['target']}")
            if not st["h2"] or "4대 패키지" not in st["h2"]:
                failures.append(f"{key}: section title = {st['h2']}")
            if "Package test spaces" not in (st.get("h2_en") or ""):
                failures.append(f"{key}: EN toggle h2 = {st.get('h2_en')}")
        else:
            if not st.get("root_children"):
                failures.append(f"{key}: #root empty")
            if st.get("api_hit_count", 0) < 1:
                failures.append(f"{key}: no API request reached the suite base")

    print(json.dumps({"failures": failures,
                      "keys": {k: {"over": v["state"].get("overflow", {}).get("over"),
                                   "console": len(v["console"]), "pageerror": len(v["pageerror"]),
                                   "noise": v["noise"]} for k, v in report["results"].items()}},
                     ensure_ascii=False, indent=2))
    return 1 if failures else 0


if __name__ == "__main__":
    sys.exit(main())
