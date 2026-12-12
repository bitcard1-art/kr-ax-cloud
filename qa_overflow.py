import asyncio, json, sys
from playwright.async_api import async_playwright

async def main():
    async with async_playwright() as p:
        b = await p.chromium.launch()
        for w in [360, 390, 1440]:
            ctx = await b.new_context(viewport={"width": w, "height": 844})
            pg = await ctx.new_page()
            await pg.goto("http://127.0.0.1:8813/", wait_until="networkidle")
            await pg.wait_for_timeout(1200)
            for lang in ["ko","en"]:
                await pg.evaluate("l => { const b=document.querySelector('.lang-btn[data-lang=\"'+l+'\"]'); if(b) b.click(); }", lang)
                await pg.wait_for_timeout(300)
                m = await pg.evaluate("""() => {
                  const out=[];
                  document.querySelectorAll('body *').forEach(el=>{
                    const r=el.getBoundingClientRect();
                    if (r.width>0 && (r.right > innerWidth+0.5 || r.left < -0.5)) {
                      const cs=getComputedStyle(el);
                      if (cs.position==='fixed') return;
                      out.push({tag:el.tagName, cls:(el.className&&el.className.toString().slice(0,40))||'', left:0, x:Math.round(r.left), right:Math.round(r.right), w:Math.round(r.width), txt:(el.textContent||'').trim().slice(0,30)});
                    }
                  });
                  return {scroll:document.documentElement.scrollWidth, win:innerWidth, items:out.slice(0,15), cta:document.querySelector('.nav-cta').innerText.trim()};
                }""")
                print(w,lang,json.dumps(m,ensure_ascii=False))
            await ctx.close()
        await b.close()
asyncio.run(main())
