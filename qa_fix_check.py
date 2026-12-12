import asyncio, json, os, sys
from playwright.async_api import async_playwright

BASE = sys.argv[1] if len(sys.argv) > 1 else "http://127.0.0.1:8813"
OUT = "/workspace/work/kr-ax-cloud/screenshots/qa-fix"
os.makedirs(OUT, exist_ok=True)

async def check(pg, w, lang, results):
    await pg.goto(BASE + "/", wait_until="networkidle")
    if lang == "en":
        await pg.evaluate("""() => { const b=document.querySelector('.lang-btn[data-lang="en"]'); if(b) b.click(); }""")
        await pg.wait_for_timeout(400)
    await pg.wait_for_timeout(800)
    m = await pg.evaluate("""() => {
      const q = s => document.querySelector(s);
      const hdr = q('header.site-header');
      const cta = q('.nav-cta');
      const login = q('.nav-login-static');
      const widget = q('#aidodoAccount .aw-btn, #aidodoAccount');
      const nav = [...document.querySelectorAll('.nav-links a')].filter(a=>a.offsetWidth>0).map(a=>a.textContent.trim());
      const cmp = q('table.cmp');
      const rows = cmp ? cmp.querySelectorAll('tbody tr').length : -1;
      const consent = q('#f_consent');
      const imgs = [...document.querySelectorAll('.shot img')].map(i=>({src:i.getAttribute('src'), ok:i.complete && i.naturalWidth>0}));
      const badges = [...document.querySelectorAll('.trust-badges li')].map(li=>li.textContent.trim().replace(/\\s+/g,' '));
      const emails = [...document.querySelectorAll('a[href^="mailto:"]')].map(a=>a.getAttribute('href'));
      const rect = cta ? cta.getBoundingClientRect() : null;
      const loginText = login ? login.textContent.trim() : (q('#aidodoAccount .aw-lbl') ? q('#aidodoAccount .aw-lbl').textContent : null);
      return {
        win: innerWidth, scroll: document.documentElement.scrollWidth,
        cta: rect ? {right: Math.round(rect.right), w: Math.round(rect.width), text: cta.innerText.trim().replace(/\\s+/g,' ')} : null,
        nav, loginText, loginHref: login ? login.getAttribute('href') : null,
        fallbackCount: document.querySelectorAll('[data-aidodo-fallback]').length,
        widgetText: q('#aidodoAccount .aw-btn') ? q('#aidodoAccount .aw-btn').innerText.trim() : null,
        cmpTitle: q('.cmp-head h3') ? q('.cmp-head h3').textContent.trim() : null,
        cmpRows: rows,
        consent: !!consent,
        imgs, badges,
        emails: [...new Set(emails)],
        h1: q('h1') ? q('h1').textContent.trim().slice(0,40) : null
      };
    }""")
    print(w, lang, json.dumps(m, ensure_ascii=False))
    results.append({"w": w, "lang": lang, **m})
    await pg.screenshot(path=os.path.join(OUT, f"{w}-{lang}-top.png"), full_page=False)
    # header close-up
    await pg.locator("header.site-header").screenshot(path=os.path.join(OUT, f"{w}-{lang}-header.png"))
    # scroll to packages for comparison table
    if w >= 1000:
        await pg.locator("#packages").scroll_into_view_if_needed()
        await pg.wait_for_timeout(500)
        await pg.screenshot(path=os.path.join(OUT, f"{w}-{lang}-packages.png"))
    # consent visible check
    if consent := await pg.evaluate("() => !!document.getElementById('f_consent')"):
        await pg.locator("#inquiry").scroll_into_view_if_needed()
        await pg.wait_for_timeout(300)
        await pg.screenshot(path=os.path.join(OUT, f"{w}-{lang}-inquiry.png"))

async def main():
    results = []
    async with async_playwright() as p:
        b = await p.chromium.launch()
        for w, h in [(1440, 900), (390, 844)]:
            ctx = await b.new_context(viewport={"width": w, "height": h})
            pg = await ctx.new_page()
            errs = []
            pg.on("console", lambda m: errs.append(m.text) if m.type == "error" else None)
            pg.on("pageerror", lambda e: errs.append(str(e)))
            for lang in ["ko", "en"]:
                await check(pg, w, lang, results)
            print("CONSOLE", w, errs)
            await ctx.close()
        # 404
        ctx = await b.new_context(viewport={"width": 390, "height": 844})
        pg = await ctx.new_page()
        r = await pg.goto(BASE + "/this-page-does-not-exist-xyz", wait_until="networkidle")
        print("404 status", r.status, "title", await pg.title())
        await pg.screenshot(path=os.path.join(OUT, "404-390.png"))
        await ctx.close()
        await b.close()
    json.dump(results, open(os.path.join(OUT, "report.json"), "w"), ensure_ascii=False, indent=2)

asyncio.run(main())
