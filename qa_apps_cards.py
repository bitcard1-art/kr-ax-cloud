#!/usr/bin/env python3
"""앱 다운로드 센터(cloud.aidodo.kr/apps) 카드 렌더 점검 — 최근 업데이트 블록 위치·넘침."""
import asyncio, json, sys
from playwright.async_api import async_playwright

BASE = sys.argv[1]
OUT = sys.argv[2]


async def main():
    rep = {}
    async with async_playwright() as p:
        b = await p.chromium.launch()
        for w, h in ((390, 900), (1440, 1000)):
            ctx = await b.new_context(viewport={'width': w, 'height': h}, device_scale_factor=2, locale='ko-KR')
            page = await ctx.new_page()
            errs = []
            page.on('pageerror', lambda e: errs.append(str(e)))
            await page.goto(BASE, wait_until='load')
            await page.wait_for_timeout(1500)
            info = await page.evaluate("""() => {
              const cards = [...document.querySelectorAll('.app-card')];
              return {
                scrollWidth: document.documentElement.scrollWidth,
                innerWidth: window.innerWidth,
                cards: cards.map(c => ({
                  title: (c.querySelector('h3') || {}).textContent,
                  upd: (c.querySelector('.app-upd') || {}).innerText || null,
                  items: [...c.querySelectorAll('.app-upd li')].map(li => li.textContent.trim()),
                  file: (c.querySelector('.app-meta span') || {}).textContent,
                }))
              };
            }""")
            info['pageerrors'] = errs
            rep[f'{w}'] = info
            await page.screenshot(path=f'{OUT}/apps-{w}.png', full_page=False)
            await ctx.close()
        await b.close()
    print(json.dumps(rep, ensure_ascii=False, indent=2))


asyncio.run(main())
