import asyncio, json, os, sys
from playwright.async_api import async_playwright

OUT = "/workspace/work/kr-ax-cloud/screenshots/qa2"
os.makedirs(OUT, exist_ok=True)

async def main():
    url = sys.argv[1] if len(sys.argv) > 1 else "https://cloud.aidodo.kr/"
    async with async_playwright() as p:
        b = await p.chromium.launch()
        for w, h, name in [(1440, 900, "d"), (390, 844, "m")]:
            ctx = await b.new_context(viewport={"width": w, "height": h}, device_scale_factor=1)
            pg = await ctx.new_page()
            errs = []
            pg.on("console", lambda m: errs.append(m.text) if m.type == "error" else None)
            pg.on("pageerror", lambda e: errs.append(str(e)))
            await pg.goto(url, wait_until="networkidle")
            await pg.wait_for_timeout(1200)
            for lang in ["ko", "en"]:
                await pg.evaluate("l => { const b=document.querySelector('.lang-btn[data-lang=\"'+l+'\"]'); if(b) b.click(); }", lang)
                await pg.wait_for_timeout(500)
                shot = os.path.join(OUT, f"{name}-{w}-header-{lang}.png")
                await pg.locator("header.site-header").screenshot(path=shot)
                nav = await pg.evaluate("""() => {
                  const h = document.querySelector('.nav-inner');
                  const r = h.getBoundingClientRect();
                  const kids = [...h.children].map(c => { const b=c.getBoundingClientRect(); return {cls:c.className, tag:c.tagName, x:Math.round(b.x), w:Math.round(b.width), right:Math.round(b.right)}; });
                  const cta = document.querySelector('.nav-cta');
                  const cb = cta ? cta.getBoundingClientRect() : null;
                  return {inner: Math.round(r.width), docScroll: document.documentElement.scrollWidth, win: innerWidth, kids, ctaRight: cb?Math.round(cb.right):null, ctaW: cb?Math.round(cb.width):null, ctaText: cta?cta.textContent.trim():null};
                }""")
                print(name, lang, json.dumps(nav, ensure_ascii=False))
                print("errors", errs)
            await ctx.close()
        await b.close()

asyncio.run(main())
