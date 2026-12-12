import asyncio, json, os
from playwright.async_api import async_playwright

OUT = "/workspace/work/kr-ax-cloud/screenshots/final-qa"
os.makedirs(OUT, exist_ok=True)

async def main():
    async with async_playwright() as p:
        b = await p.chromium.launch()
        for w, h in [(1440, 900), (390, 844)]:
            ctx = await b.new_context(viewport={"width": w, "height": h})
            pg = await ctx.new_page()
            errs = []
            pg.on("console", lambda m: errs.append(m.text) if m.type == "error" else None)
            pg.on("pageerror", lambda e: errs.append(str(e)))
            await pg.goto("https://cloud.aidodo.kr/", wait_until="networkidle")
            await pg.wait_for_timeout(1600)
            for lang in ["ko", "en"]:
                await pg.evaluate("l => { const b=document.querySelector('.lang-btn[data-lang=\"'+l+'\"]'); if(b) b.click(); }", lang)
                await pg.wait_for_timeout(400)
                m = await pg.evaluate("""() => {
                  const host = document.querySelector('#aidodoAccount');
                  const sh = host && host.shadowRoot;
                  const aw = sh && sh.querySelector('a.aw-btn, button.aw-btn');
                  const cta = document.querySelector('.nav-cta').getBoundingClientRect();
                  return {
                    win: innerWidth, scroll: document.documentElement.scrollWidth,
                    ctaRight: Math.round(cta.right), ctaText: document.querySelector('.nav-cta').innerText.trim(),
                    aw: aw ? {tag: aw.tagName, text: aw.innerText.trim(), href: aw.getAttribute('href'), w: Math.round(aw.getBoundingClientRect().width)} : null,
                    loginFallback: document.querySelectorAll('[data-aidodo-fallback]').length,
                    nav: [...document.querySelectorAll('.nav-links a')].filter(a=>a.offsetWidth>0).map(a=>a.textContent.trim()+'->'+a.getAttribute('href')),
                    cmpTitle: document.querySelector('.cmp-head h3').textContent.trim(),
                    cmpRows: document.querySelectorAll('table.cmp tbody tr').length,
                    cmpHeads: [...document.querySelectorAll('table.cmp thead th')].map(t=>t.textContent.trim()),
                    pilot: [...document.querySelectorAll('[data-i18n="pk4d"], [data-i18n="pkPilotBox"]')].map(e=>e.innerText.trim()).join(' | '),
                    vol: [...document.querySelectorAll('table.vol tbody tr')].map(tr=>tr.innerText.replace(/\\s+/g,' ').trim()),
                    consent: !!document.querySelector('#f_consent'),
                    emails: [...new Set([...document.querySelectorAll('a[href^="mailto:"]')].map(a=>a.getAttribute('href')))],
                    badges: [...document.querySelectorAll('.trust-badges li')].map(l=>l.innerText.replace(/\\s+/g,' ').trim()),
                    imgs: [...document.querySelectorAll('.shot img')].map(i=>({s:i.getAttribute('src'), ok:i.complete&&i.naturalWidth>0})),
                    portalLink: [...document.querySelectorAll('a[href="/portal/"]')].map(a=>a.textContent.trim()),
                    accountLinks: [...new Set([...document.querySelectorAll('a[href*="/account/"]')].map(a=>a.getAttribute('href')))]
                  };
                }""")
                print(w, lang, json.dumps(m, ensure_ascii=False))
                await pg.locator(".hero").screenshot(path=os.path.join(OUT, f"{w}-{lang}-hero.png"))
                await pg.locator("header.site-header").screenshot(path=os.path.join(OUT, f"{w}-{lang}-header.png"))
            # scroll through for lazy images + shots
            await pg.locator("#trust").scroll_into_view_if_needed()
            await pg.wait_for_timeout(1500)
            print("imgs-after-scroll", w, await pg.evaluate("[...document.querySelectorAll('.shot img')].map(i=>({s:i.getAttribute('src'),ok:i.complete&&i.naturalWidth>0}))"))
            await pg.screenshot(path=os.path.join(OUT, f"{w}-ko-trust.png"))
            print("console", w, errs)
            await ctx.close()

        # 1280 EN header
        ctx = await b.new_context(viewport={"width": 1280, "height": 800})
        pg = await ctx.new_page()
        await pg.goto("https://cloud.aidodo.kr/", wait_until="networkidle")
        await pg.evaluate("""()=>document.querySelector('.lang-btn[data-lang="en"]').click()""")
        await pg.wait_for_timeout(500)
        print("1280en", await pg.evaluate("""()=>({scroll:document.documentElement.scrollWidth,win:innerWidth,ctaRight:Math.round(document.querySelector('.nav-cta').getBoundingClientRect().right)})"""))
        await ctx.close()

        # form validation live
        ctx = await b.new_context(viewport={"width": 1440, "height": 900})
        pg = await ctx.new_page()
        await pg.goto("https://cloud.aidodo.kr/", wait_until="networkidle")
        await pg.fill("#f_company", "QA 테스트")
        await pg.fill("#f_email", "qa@example.com")
        await pg.click("#submitBtn")
        await pg.wait_for_timeout(400)
        print("form no consent:", await pg.inner_text("#formErr"))
        await ctx.close()
        await b.close()

asyncio.run(main())
