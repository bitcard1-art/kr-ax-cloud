import asyncio, json, os, sys
from playwright.async_api import async_playwright

URL = sys.argv[1] if len(sys.argv) > 1 else "https://cloud.aidodo.kr/"
WIDTHS = [1440, 1280, 1180, 1100, 1024, 900, 844, 430, 390, 360]

async def main():
    async with async_playwright() as p:
        b = await p.chromium.launch()
        for w in WIDTHS:
            ctx = await b.new_context(viewport={"width": w, "height": 900})
            pg = await ctx.new_page()
            await pg.goto(URL, wait_until="networkidle")
            await pg.wait_for_timeout(600)
            for lang in ["ko", "en"]:
                await pg.evaluate("l => { const b=document.querySelector('.lang-btn[data-lang=\"'+l+'\"]'); if(b) b.click(); }", lang)
                await pg.wait_for_timeout(250)
                m = await pg.evaluate("""() => {
                  const inner = document.querySelector('.nav-inner');
                  const ir = inner.getBoundingClientRect();
                  const cta = document.querySelector('.nav-cta').getBoundingClientRect();
                  const kids=[...inner.children].filter(c=>c.offsetWidth>0).map(c=>c.className+':'+Math.round(c.getBoundingClientRect().right));
                  return {scroll: document.documentElement.scrollWidth, win: innerWidth, innerRight: Math.round(ir.right), ctaRight: Math.round(cta.right), kids};
                }""")
                over = "OVER" if m["scroll"] > m["win"] or m["ctaRight"] > m["win"] else "ok"
                print(w, lang, over, json.dumps(m, ensure_ascii=False))
            await ctx.close()
        await b.close()

asyncio.run(main())
