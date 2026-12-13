"""AX Cloud 2026-12-13 enhancement QA — calculator, CEO preview, 10 domains, hero banner.
Usage: python3 qa_enhance.py http://127.0.0.1:8899/ [outdir]
"""
import asyncio, json, os, sys
from playwright.async_api import async_playwright

BASE = sys.argv[1] if len(sys.argv) > 1 else "http://127.0.0.1:8899/"
OUT = sys.argv[2] if len(sys.argv) > 2 else "/workspace/work/kr-ax-cloud/screenshots/enhance-2026-12-13-local"
os.makedirs(OUT, exist_ok=True)

MISSING_JS = """() => {
  const EN = window.AX_EN || {};
  const out = [];
  document.querySelectorAll('[data-i18n],[data-i18n-ph],[data-i18n-alt],[data-i18n-aria]').forEach(el => {
    ['data-i18n','data-i18n-ph','data-i18n-alt','data-i18n-aria'].forEach(a => {
      const k = el.getAttribute(a);
      if (k && !(k in EN)) out.push(a + ':' + k);
    });
  });
  return [...new Set(out)];
}"""

TEXT_JS = """() => {
  const parts = [document.title || '', document.body ? document.body.innerText : ''];
  document.querySelectorAll('meta[content]').forEach(m => parts.push(m.getAttribute('content')));
  return parts.join('\\n');
}"""

async def set_range(pg, sel, val):
    await pg.eval_on_selector(sel, """(el, v) => { el.value = v; el.dispatchEvent(new Event('input', {bubbles:true})); el.dispatchEvent(new Event('change', {bubbles:true})); }""", val)
    await pg.wait_for_timeout(120)

async def calc_state(pg):
    return await pg.evaluate("""() => ({
      vol: document.getElementById('calcVolOut').textContent,
      staff: document.getElementById('calcStaffOut').textContent,
      starter: document.getElementById('calcStarterMonth').textContent,
      pro: document.getElementById('calcProMonth').textContent,
      starterYear: document.getElementById('calcStarterYear').textContent,
      proYear: document.getElementById('calcProYear').textContent,
      reco: document.getElementById('calcRecoName').textContent,
      why: document.getElementById('calcRecoWhy').textContent,
      labor: document.getElementById('calcLabor').textContent,
      ax: document.getElementById('calcAx').textContent,
      save: document.getElementById('calcSave').textContent,
      saveNeg: document.getElementById('calcSave').parentNode.className,
      starterReco: document.getElementById('calcStarter').className,
      proReco: document.getElementById('calcPro').className
    })""")

async def main():
    report = {}
    async with async_playwright() as p:
        b = await p.chromium.launch()

        # ---------- desktop KO ----------
        ctx = await b.new_context(viewport={"width": 1440, "height": 900})
        pg = await ctx.new_page()
        errs = []
        pg.on("console", lambda m: errs.append(m.text) if m.type == "error" else None)
        pg.on("pageerror", lambda e: errs.append(str(e)))
        await pg.goto(BASE, wait_until="networkidle")
        await pg.wait_for_timeout(700)
        report["missing_en_keys_baseline"] = await pg.evaluate(MISSING_JS)

        await pg.locator("#calc").scroll_into_view_if_needed()
        await pg.wait_for_timeout(400)
        s1500 = await calc_state(pg)
        await set_range(pg, "#calcVol", 1500)
        s1500 = await calc_state(pg)
        report["calc_1500"] = s1500

        await set_range(pg, "#calcVol", 4500)
        s4500 = await calc_state(pg)
        report["calc_4500"] = s4500

        await set_range(pg, "#calcVol", 3375)
        report["calc_3375"] = await calc_state(pg)

        await set_range(pg, "#calcVol", 1500)
        await pg.eval_on_selector("#calcStaff", """(el) => { el.value = 3; el.dispatchEvent(new Event('input',{bubbles:true})); }""")
        await pg.wait_for_timeout(120)
        report["calc_staff3"] = await calc_state(pg)
        await pg.eval_on_selector("#calcStaff", """(el) => { el.value = 1; el.dispatchEvent(new Event('input',{bubbles:true})); }""")
        await pg.wait_for_timeout(120)

        # screenshots
        await pg.locator("#calc").screenshot(path=f"{OUT}/desktop-1440-ko-calculator.png")
        await pg.locator("#ceo").scroll_into_view_if_needed()
        await pg.wait_for_timeout(400)
        await pg.locator("#ceo").screenshot(path=f"{OUT}/desktop-1440-ko-ceo.png")
        await pg.locator("#enterprise").scroll_into_view_if_needed()
        await pg.wait_for_timeout(400)
        await pg.locator("#enterprise").screenshot(path=f"{OUT}/desktop-1440-ko-domains.png")
        await pg.evaluate("window.scrollTo(0,0)")
        await pg.wait_for_timeout(300)
        await pg.screenshot(path=f"{OUT}/desktop-1440-ko-hero.png")

        # CEO interaction
        await pg.locator("#ceo").scroll_into_view_if_needed()
        await pg.click(".ceo-qbtn[data-ceo='q2']")
        await pg.wait_for_timeout(150)
        report["ceo_q2"] = await pg.evaluate("""() => ({text: document.getElementById('ceoAnswerText').textContent,
            pressed: document.querySelector(".ceo-qbtn[data-ceo='q2']").getAttribute('aria-pressed')})""")
        await pg.locator("#ceo").screenshot(path=f"{OUT}/desktop-1440-ko-ceo-q2.png")
        await pg.click(".ceo-qbtn[data-ceo='q4']")
        await pg.wait_for_timeout(150)
        report["ceo_q4"] = await pg.evaluate("""() => ({text: document.getElementById('ceoAnswerText').textContent,
            pressed: document.querySelector(".ceo-qbtn[data-ceo='q4']").getAttribute('aria-pressed')})""")

        txt = await pg.evaluate(TEXT_JS)
        report["ko_kr_ax_hits"] = [l.strip() for l in txt.split("\n") if "KR AX" in l.upper()]
        report["ko_console"] = list(errs)

        # ---------- desktop EN ----------
        await pg.click(".lang-btn[data-lang='en']")
        await pg.wait_for_timeout(400)
        report["en_copy"] = await pg.evaluate("""() => ({
          hero: document.querySelector('.hero-banner') ? document.querySelector('.hero-banner').innerText : null,
          calcH: document.querySelector('.calc-head h3').innerText,
          calcOut: document.getElementById('calcVolOut').textContent,
          starter: document.getElementById('calcStarterMonth').textContent,
          reco: document.getElementById('calcRecoName').textContent,
          why: document.getElementById('calcRecoWhy').textContent,
          labor: document.getElementById('calcLabor').textContent,
          save: document.getElementById('calcSave').textContent,
          ceoH: document.querySelector('.ceo-top h3').innerText,
          ceoQ2: document.querySelector(".ceo-qbtn[data-ceo='q2']").innerText,
          ceoAnswer: document.getElementById('ceoAnswerText').textContent,
          domH: document.querySelector('.dom-head h3').innerText,
          domNow: document.querySelector('.dom-col.now h4').innerText,
          domEnter: document.querySelector('.dom-col.enter h4').innerText,
          pk4d: document.querySelector('[data-i18n="pk4d"]').innerText,
          pilotBox: document.querySelector('[data-i18n="pkPilotBox"]').innerText,
          faq5: document.querySelector('[data-i18n="a5"]').innerText
        })""")
        report["missing_en_keys_after"] = await pg.evaluate(MISSING_JS)
        await pg.locator("#calc").scroll_into_view_if_needed()
        await pg.wait_for_timeout(400)
        await pg.locator("#calc").screenshot(path=f"{OUT}/desktop-1440-en-calculator.png")
        await pg.locator("#ceo").scroll_into_view_if_needed()
        await pg.wait_for_timeout(300)
        await pg.locator("#ceo").screenshot(path=f"{OUT}/desktop-1440-en-ceo.png")
        await pg.locator("#enterprise").scroll_into_view_if_needed()
        await pg.wait_for_timeout(300)
        await pg.locator("#enterprise").screenshot(path=f"{OUT}/desktop-1440-en-domains.png")

        # EN calculator update
        await set_range(pg, "#calcVol", 4500)
        report["calc_en_4500"] = await calc_state(pg)
        await set_range(pg, "#calcVol", 1500)
        txt_en = await pg.evaluate(TEXT_JS)
        report["en_kr_ax_hits"] = [l.strip() for l in txt_en.split("\n") if "KR AX" in l.upper()]
        report["en_console"] = list(errs)
        geom = await pg.evaluate("() => ({win: innerWidth, doc: document.documentElement.scrollWidth})")
        report["desktop_overflow"] = max(0, geom["doc"] - geom["win"])
        await ctx.close()

        # ---------- mobile 390 KO / EN ----------
        for lang in ("ko", "en"):
            ctx = await b.new_context(viewport={"width": 390, "height": 844})
            pg = await ctx.new_page()
            merrs = []
            pg.on("console", lambda m: merrs.append(m.text) if m.type == "error" else None)
            pg.on("pageerror", lambda e: merrs.append(str(e)))
            await pg.goto(BASE, wait_until="networkidle")
            await pg.wait_for_timeout(600)
            if lang == "en":
                await pg.click(".lang-btn[data-lang='en']")
                await pg.wait_for_timeout(400)
            geom = await pg.evaluate("() => ({win: innerWidth, doc: document.documentElement.scrollWidth})")
            over = max(0, geom["doc"] - geom["win"])
            wide = []
            if over > 0:
                wide = await pg.evaluate("""() => [...document.querySelectorAll('body *')]
                  .map(e => ({tag: e.tagName.toLowerCase(), id: e.id, cls: typeof e.className === 'string' ? e.className : '',
                              right: Math.round(e.getBoundingClientRect().right)}))
                  .filter(x => x.right > innerWidth + 1).sort((a,b) => b.right - a.right).slice(0, 6)""")
            await pg.locator("#calc").scroll_into_view_if_needed()
            await pg.wait_for_timeout(300)
            await pg.locator("#calc").screenshot(path=f"{OUT}/mobile-390-{lang}-calculator.png")
            await pg.locator("#ceo").scroll_into_view_if_needed()
            await pg.wait_for_timeout(300)
            await pg.locator("#ceo").screenshot(path=f"{OUT}/mobile-390-{lang}-ceo.png")
            await pg.locator("#enterprise").scroll_into_view_if_needed()
            await pg.wait_for_timeout(300)
            await pg.locator("#enterprise").screenshot(path=f"{OUT}/mobile-390-{lang}-domains.png")
            await pg.evaluate("window.scrollTo(0,0)")
            await pg.wait_for_timeout(250)
            await pg.screenshot(path=f"{OUT}/mobile-390-{lang}-hero.png")
            report[f"mobile_{lang}"] = {"overflow": over, "widest": wide, "console": list(merrs)}
            await ctx.close()
        await b.close()

    with open(f"{OUT}/report.json", "w", encoding="utf-8") as f:
        json.dump(report, f, ensure_ascii=False, indent=2)
    print(json.dumps(report, ensure_ascii=False, indent=2))

asyncio.run(main())
