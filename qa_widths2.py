import asyncio, json, os, re, sys
from playwright.async_api import async_playwright

BASE = sys.argv[1]
async def main():
    async with async_playwright() as p:
        b = await p.chromium.launch()
        for w in [1440, 1280, 1100, 1024, 900, 430, 390, 375, 360]:
            ctx = await b.new_context(viewport={"width": w, "height": 844})
            pg = await ctx.new_page()
            errs=[]
            pg.on("pageerror", lambda e: errs.append(str(e)))
            await pg.goto(BASE + "/tmp-widget-test.html", wait_until="networkidle")
            await pg.wait_for_timeout(1500)
            for lang in ["ko","en"]:
                await pg.evaluate("l => { const b=document.querySelector('.lang-btn[data-lang=\"'+l+'\"]'); if(b) b.click(); }", lang)
                await pg.wait_for_timeout(300)
                m = await pg.evaluate("""() => {
                  const cta=document.querySelector('.nav-cta').getBoundingClientRect();
                  const kids=[...document.querySelector('.nav-inner').children].filter(c=>c.offsetWidth>0).map(c=>[(c.className||c.tagName),Math.round(c.getBoundingClientRect().width),Math.round(c.getBoundingClientRect().right)]);
                  const aw=document.querySelector('#aidodoAccount .aw-btn');
                  return {scroll:document.documentElement.scrollWidth,win:innerWidth,ctaRight:Math.round(cta.right),ctaText:document.querySelector('.nav-cta').innerText.trim(),kids,aw:aw?{text:aw.innerText.trim(),w:Math.round(aw.getBoundingClientRect().width)}:null,fb:document.querySelectorAll('[data-aidodo-fallback]').length};
                }""")
                print(w,lang,"OVER" if m["scroll"]>m["win"] or m["ctaRight"]>m["win"] else "ok",json.dumps(m,ensure_ascii=False))
            print("errs",w,errs)
            await ctx.close()
        # consent validation
        ctx = await b.new_context(viewport={"width": 1440, "height": 900})
        pg = await ctx.new_page()
        await pg.goto(BASE + "/", wait_until="networkidle")
        await pg.wait_for_timeout(1200)
        await pg.fill('#f_company','테스트회사')
        await pg.fill('#f_email','a@b.co')
        await pg.click('#submitBtn')
        await pg.wait_for_timeout(400)
        print("no-consent err:", await pg.inner_text('#formErr'))
        await pg.check('#f_consent')
        await pg.click('#submitBtn')
        await pg.wait_for_timeout(1200)
        print("with-consent err:", await pg.inner_text('#formErr'))
        # scroll trust to load images
        await pg.locator('#trust').scroll_into_view_if_needed()
        await pg.wait_for_timeout(1500)
        print("imgs", await pg.evaluate("[...document.querySelectorAll('.shot img')].map(i=>({s:i.getAttribute('src'),ok:i.complete&&i.naturalWidth>0}))"))
        await pg.screenshot(path="/workspace/work/kr-ax-cloud/screenshots/qa-fix/trust-1440.png")
        await ctx.close()
        await b.close()
asyncio.run(main())
