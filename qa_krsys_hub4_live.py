import json, sys, time
from playwright.sync_api import sync_playwright

BASE = "https://cloud.aidodo.kr"
OUT = "screenshots"
results = {}
with sync_playwright() as p:
    b = p.chromium.launch()
    # 1) wait for deploy
    page = b.new_page(viewport={"width": 1440, "height": 900})
    deploy = None
    for i in range(1):
        try:
            r = page.goto(BASE + "/krsys/", wait_until="domcontentloaded", timeout=30000)
            txt = page.content()
            if "인바운드 AI 콜센터" in txt:
                deploy = {"attempt": i + 1, "status": r.status if r else None, "at": time.strftime("%H:%M:%S")}
                break
        except Exception as e:
            deploy = {"attempt": i + 1, "error": str(e)[:200]}
        time.sleep(15)
    results["deploy"] = deploy
    page.close()

    for label, vw, vh in (("desktop", 1440, 900), ("mobile", 390, 844)):
        page = b.new_page(viewport={"width": vw, "height": vh})
        errs, bad = [], []
        page.on("console", lambda m: errs.append(f"{m.type}: {m.text}") if m.type == "error" else None)
        page.on("pageerror", lambda e: errs.append(f"pageerror: {e}"))
        page.on("response", lambda r: bad.append(f"{r.status} {r.url}") if r.status >= 400 else None)
        resp = page.goto(BASE + "/krsys/", wait_until="networkidle", timeout=45000)
        page.wait_for_timeout(600)
        body = page.inner_text("body")
        cards = page.eval_on_selector_all("a.card", """els => els.map(e => ({
            title: e.querySelector('b').innerText.trim(),
            sub: e.querySelector('span').innerText.trim(),
            foot: e.querySelector('em').innerText.trim(),
            href: e.getAttribute('href'),
            w: Math.round(e.getBoundingClientRect().width),
            top: Math.round(e.getBoundingClientRect().top),
            left: Math.round(e.getBoundingClientRect().left)
        }))""")
        ov = page.evaluate("() => ({s: document.documentElement.scrollWidth, c: document.documentElement.clientWidth, bodyOv: document.body.scrollWidth})")
        page.screenshot(path=f"{OUT}/live-krsys-hub-{label}.png", full_page=True)
        results[label] = dict(
            status=resp.status if resp else None,
            cards=cards,
            card_count=len(cards),
            bpo_text_count=body.count("AI BPO"),
            bpo_html_count=page.content().count("AI BPO"),
            overflow_px=ov["s"] - ov["c"],
            console_errors=errs,
            http_errors=bad,
            footer_ok=("in_call" in body and "out_call" in body),
        )
        page.close()

    # 2) direct entries + card click navigation
    page = b.new_page(viewport={"width": 1440, "height": 900})
    page.goto(BASE + "/krsys/", wait_until="networkidle", timeout=45000)
    for title, want in (("인바운드 AI 콜센터", "/in_call/?tenant=krsys"),
                        ("아웃바운드 AI 콜센터", "/out_call/?tenant=krsys"),
                        ("고객센터 CS 콘솔", "/cs/?tenant=krsys"),
                        ("영업 5축 콘솔", "/sales/?tenant=krsys")):
        page.goto(BASE + "/krsys/", wait_until="domcontentloaded", timeout=45000)
        link = page.locator("a.card", has_text=title).first
        resp = None
        with page.expect_navigation(wait_until="networkidle", timeout=45000) as ni:
            link.click()
        resp = ni.value
        page.wait_for_timeout(300)
        results.setdefault("click", {})[title] = dict(
            landed=page.url.replace(BASE, ""), ok=page.url.endswith(want),
            status=resp.status if resp else None, title=page.title(),
        )
    for path, want in (("/krsys/in_call/", "/in_call/?tenant=krsys"),
                       ("/krsys/out_call/", "/out_call/?tenant=krsys")):
        r = page.goto(BASE + path, wait_until="networkidle", timeout=45000)
        page.wait_for_timeout(300)
        results.setdefault("direct", {})[path] = dict(status=r.status if r else None,
                                                      landed=page.url.replace(BASE, ""),
                                                      ok=page.url.endswith(want), title=page.title())
    # 3) generic tenant route via 404 fallback: /acme/in_call/
    r = page.goto(BASE + "/acme-test/in_call/", wait_until="networkidle", timeout=45000)
    page.wait_for_timeout(400)
    results["generic_tenant"] = dict(status=r.status if r else None, landed=page.url.replace(BASE, ""),
                                     ok=page.url.endswith("/in_call/?tenant=acme-test"))
    page.close()
    b.close()

print(json.dumps(results, ensure_ascii=False, indent=1))
