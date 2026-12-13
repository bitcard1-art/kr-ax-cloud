import asyncio, json, os, re, sys
from playwright.async_api import async_playwright

KEY = os.environ.get("PLATFORM_ADMIN_KEY", "")
OUT = "/workspace/work/kr-ax-cloud/screenshots/trace-geo"
os.makedirs(OUT, exist_ok=True)
report = {"shots": [], "console_errors": [], "checks": {}}


async def admin_flow(browser, w, h, lang):
    ctx = await browser.new_context(viewport={"width": w, "height": h})
    pg = await ctx.new_page()
    errs = []
    pg.on("console", lambda m: errs.append(m.text) if m.type == "error" else None)
    pg.on("pageerror", lambda e: errs.append(str(e)))
    api_calls = []
    pg.on("response", lambda r: api_calls.append((r.status, r.url)) if "/v1/admin/trace/geo" in r.url else None)

    await pg.goto("https://cloud.aidodo.kr/admin/?cb=" + str(int(asyncio.get_event_loop().time() * 1000)), wait_until="networkidle")
    await pg.wait_for_timeout(700)
    await pg.fill("#keyInput", KEY)
    await pg.click("#loginBtn")
    await pg.wait_for_selector("#app:not(.hidden)", timeout=25000)
    await pg.wait_for_timeout(600)

    await pg.click('nav.side .nav-btn[data-view="geo"]')
    await pg.wait_for_selector("#geoBody .stats", timeout=60000)
    await pg.wait_for_timeout(1200)

    if lang == "en":
        await pg.select_option("#adminLang", "en")
        await pg.wait_for_timeout(500)

    metrics = await pg.evaluate(
        """() => {
      const q = (s) => document.querySelector(s);
      const txt = (s) => (q(s) ? q(s).innerText.trim() : null);
      const rows = (s) => document.querySelectorAll(s).length;
      return {
        title: txt('#geoTitle'),
        lead: txt('#geoLead'),
        kpis: [...document.querySelectorAll('#geoBody .geo-kpi')].map(e => e.innerText.replace(/\\n/g, ' | ')),
        panels: [...document.querySelectorAll('#geoBody .panel-head h3')].map(e => e.innerText.trim()),
        siteRows: rows('#geoBody table.tbl tbody tr'),
        auditRows: rows('#geoBody .panel:nth-of-type(1) table.tbl tbody tr'),
        grades: [...document.querySelectorAll('#geoBody .grade')].slice(0, 12).map(e => e.innerText.trim()),
        phase2: [...document.querySelectorAll('#geoBody .geo-list li b')].map(e => e.innerText.trim()),
        langSelectValue: q('#adminLang') ? q('#adminLang').value : null,
        langWrapHidden: q('#adminLangWrap') ? q('#adminLangWrap').hidden : null,
        bodyWidth: document.documentElement.scrollWidth,
        viewport: window.innerWidth,
        hOverflow: document.documentElement.scrollWidth > window.innerWidth,
      };
    }"""
    )

    path = f"{OUT}/admin-geo-{w}-{lang}.png"
    await pg.screenshot(path=path, full_page=True)
    report["shots"].append(path)
    report["checks"][f"admin-geo-{w}-{lang}"] = {"metrics": metrics, "api": api_calls, "errors": errs}
    report["console_errors"] += [f"admin-{w}-{lang}: {e}" for e in errs]
    await ctx.close()


async def home_check(browser, w, h):
    ctx = await browser.new_context(viewport={"width": w, "height": h})
    pg = await ctx.new_page()
    errs = []
    pg.on("console", lambda m: errs.append(m.text) if m.type == "error" else None)
    pg.on("pageerror", lambda e: errs.append(str(e)))
    await pg.goto("https://cloud.aidodo.kr/?cb=" + str(int(asyncio.get_event_loop().time() * 1000)), wait_until="networkidle")
    await pg.wait_for_timeout(800)
    data = await pg.evaluate(
        """() => {
      const sel = document.querySelector('#langSelect');
      const eco = [...document.querySelectorAll('.eco-card')].map(a => a.getAttribute('href'));
      const foot = [...document.querySelectorAll('.foot-links a')].map(a => a.getAttribute('href')).filter(Boolean);
      const sw = document.querySelector('.lang-switch');
      const rect = sel ? sel.getBoundingClientRect() : null;
      return {
        langSelect: !!sel,
        langSelectValue: sel ? sel.value : null,
        langButtons: document.querySelectorAll('.lang-btn').length,
        oldSwitch: !!sw,
        ecoCount: eco.length,
        eco: eco,
        footAxc: foot.some(u => u && u.includes('axc.aidodo.kr')),
        footGeo: foot.some(u => u && u.includes('geo.aidodo.kr')),
        selectRect: rect ? {x: Math.round(rect.x), y: Math.round(rect.y), w: Math.round(rect.width), h: Math.round(rect.height)} : null,
        headerOverflow: document.documentElement.scrollWidth > window.innerWidth,
        ecoLead: document.querySelector('.eco-lead') ? document.querySelector('.eco-lead').innerText.trim() : null,
      };
    }"""
    )
    # 언어 드롭다운으로 영어 전환 확인
    await pg.select_option("#langSelect", "en")
    await pg.wait_for_timeout(600)
    en = await pg.evaluate("() => ({lang: document.documentElement.lang, ecoLead: document.querySelector('.eco-lead').innerText.trim(), ecoCards: document.querySelectorAll('.eco-card').length})")
    path = f"{OUT}/home-lang-{w}.png"
    await pg.screenshot(path=path, full_page=False)
    report["shots"].append(path)
    report["checks"][f"home-{w}"] = {"ko": data, "en": en, "errors": errs}
    report["console_errors"] += [f"home-{w}: {e}" for e in errs]
    await ctx.close()


async def account_check(browser, w, h):
    ctx = await browser.new_context(viewport={"width": w, "height": h})
    pg = await ctx.new_page()
    await pg.goto("https://cloud.aidodo.kr/account/?cb=" + str(int(asyncio.get_event_loop().time() * 1000)), wait_until="networkidle")
    await pg.wait_for_timeout(600)
    data = await pg.evaluate(
        """() => ({
      langSelect: !!document.querySelector('#langSelect'),
      langButtons: document.querySelectorAll('.lang button').length,
      hero: document.querySelector('.auth-hero h1') ? document.querySelector('.auth-hero h1').innerText.trim() : null,
    })"""
    )
    path = f"{OUT}/account-{w}.png"
    await pg.screenshot(path=path, full_page=False)
    report["shots"].append(path)
    report["checks"][f"account-{w}"] = data
    await ctx.close()


async def main():
    async with async_playwright() as p:
        browser = await p.chromium.launch(args=["--no-sandbox"])
        for w, h in ((1440, 900), (390, 844)):
            await admin_flow(browser, w, h, "ko")
        await admin_flow(browser, 1440, 900, "en")
        for w, h in ((1440, 900), (390, 844)):
            await home_check(browser, w, h)
            await account_check(browser, w, h)
        await browser.close()
    json.dump(report, open(f"{OUT}/report.json", "w"), ensure_ascii=False, indent=1)
    print(json.dumps(report["checks"], ensure_ascii=False)[:4000])
    print("ERRORS:", report["console_errors"][:10])


asyncio.run(main())
