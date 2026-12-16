import json, sys
from playwright.sync_api import sync_playwright

BASE = sys.argv[1] if len(sys.argv) > 1 else "http://127.0.0.1:8899"
OUT = sys.argv[2] if len(sys.argv) > 2 else "screenshots"
prefix = sys.argv[3] if len(sys.argv) > 3 else "hub"

results = {}
with sync_playwright() as p:
    b = p.chromium.launch()
    for label, vw, vh in (("desktop", 1440, 900), ("mobile", 390, 844)):
        page = b.new_page(viewport={"width": vw, "height": vh})
        errs, bad = [], []
        page.on("console", lambda m: errs.append(f"{m.type}: {m.text}") if m.type == "error" else None)
        page.on("pageerror", lambda e: errs.append(f"pageerror: {e}"))
        page.on("response", lambda r: bad.append(f"{r.status} {r.url}") if r.status >= 400 else None)
        page.goto(BASE + "/krsys/", wait_until="networkidle")
        page.wait_for_timeout(400)
        body_txt = page.inner_text("body")
        cards = page.eval_on_selector_all("a.card", """els => els.map(e => ({
            title: e.querySelector('b').innerText,
            sub: e.querySelector('span').innerText,
            foot: e.querySelector('em').innerText,
            href: e.getAttribute('href'),
            w: Math.round(e.getBoundingClientRect().width),
            top: Math.round(e.getBoundingClientRect().top),
            left: Math.round(e.getBoundingClientRect().left)
        }))""")
        overflow = page.evaluate("() => ({scrollW: document.documentElement.scrollWidth, clientW: document.documentElement.clientWidth})")
        page.screenshot(path=f"{OUT}/{prefix}-{label}.png", full_page=True)
        results[label] = dict(
            cards=cards,
            bpo_count=body_txt.count("AI BPO"),
            overflow=overflow,
            overflow_px=overflow["scrollW"] - overflow["clientW"],
            console_errors=errs,
            http_errors=bad,
        )
        page.close()

    # direct entry routes + redirect target
    page = b.new_page(viewport={"width": 1280, "height": 900})
    for path, want in (("/krsys/in_call/", "/in_call/?tenant=krsys"),
                       ("/krsys/out_call/", "/out_call/?tenant=krsys"),
                       ("/krsys/cs/", "/cs/?tenant=krsys"),
                       ("/krsys/sales/", "/sales/?tenant=krsys")):
        try:
            resp = page.goto(BASE + path, wait_until="networkidle", timeout=30000)
            page.wait_for_timeout(300)
            results.setdefault("routes", {})[path] = dict(
                entry_status=resp.status if resp else None,
                landed=page.url.replace(BASE, ""),
                want=want,
                ok=page.url.endswith(want),
                title=page.title(),
            )
        except Exception as e:
            results.setdefault("routes", {})[path] = dict(error=str(e)[:300])
    page.close()
    b.close()

print(json.dumps(results, ensure_ascii=False, indent=1))
