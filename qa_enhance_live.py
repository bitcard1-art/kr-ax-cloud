"""AX Cloud live verification — 2026-12-13 enhancements (calculator, CEO preview, 10 domains, hero banner).
Run against https://cloud.aidodo.kr/ at 1440x900 and 390x844, KO and EN.
"""
import asyncio, json, os
from playwright.async_api import async_playwright

BASE = "https://cloud.aidodo.kr/"
OUT = "/workspace/work/kr-ax-cloud/screenshots/enhance-2026-12-13"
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

async def reveal(pg):
    await pg.evaluate("document.querySelectorAll('.reveal').forEach(e=>e.classList.add('in'))")
    await pg.wait_for_timeout(700)

async def shot_section(pg, sel, path):
    await pg.evaluate("""(sel) => { const el = document.querySelector(sel); if (el) window.scrollTo(0, el.getBoundingClientRect().top + window.scrollY - 92); }""", sel)
    await pg.wait_for_timeout(350)
    await pg.locator(sel).screenshot(path=path)

async def set_range(pg, sel, val):
    await pg.eval_on_selector(sel, """(el, v) => { el.value = v; el.dispatchEvent(new Event('input', {bubbles:true})); el.dispatchEvent(new Event('change', {bubbles:true})); }""", val)
    await pg.wait_for_timeout(150)

async def calc_state(pg):
    return await pg.evaluate("""() => ({
      vol: document.getElementById('calcVolOut').textContent,
      staff: document.getElementById('calcStaffOut').textContent,
      starter: document.getElementById('calcStarterMonth').textContent,
      pro: document.getElementById('calcProMonth').textContent,
      reco: document.getElementById('calcRecoName').textContent,
      why: document.getElementById('calcRecoWhy').textContent,
      labor: document.getElementById('calcLabor').textContent,
      ax: document.getElementById('calcAx').textContent,
      save: document.getElementById('calcSave').textContent,
      starterReco: document.getElementById('calcStarter').className,
      proReco: document.getElementById('calcPro').className
    })""")

async def main():
    report = {}
    async with async_playwright() as p:
        b = await p.chromium.launch()

        for w, h, tag in ((1440, 900, "desktop-1440"), (390, 844, "mobile-390")):
            for lang in ("ko", "en"):
                key = f"{tag}-{lang}"
                ctx = await b.new_context(viewport={"width": w, "height": h})
                pg = await ctx.new_page()
                errs = []
                pg.on("console", lambda m: errs.append(m.text) if m.type == "error" else None)
                pg.on("pageerror", lambda e: errs.append(str(e)))
                await pg.goto(BASE + "?cb=" + key, wait_until="networkidle")
                await pg.wait_for_timeout(900)
                if lang == "en":
                    await pg.click(".lang-btn[data-lang='en']")
                    await pg.wait_for_timeout(500)
                await reveal(pg)

                r = {"console_errors": list(errs)}
                r["missing_en_keys"] = await pg.evaluate(MISSING_JS)
                txt = await pg.evaluate(TEXT_JS)
                r["kr_ax_hits"] = [l.strip() for l in txt.split("\n") if "KR AX" in l.upper()]
                geom = await pg.evaluate("() => ({win: innerWidth, doc: document.documentElement.scrollWidth})")
                r["overflow_px"] = max(0, geom["doc"] - geom["win"])
                r["hero_banner"] = await pg.evaluate("""() => {
                  const el = document.querySelector('.hero-banner');
                  return el ? el.innerText : null; }""")
                r["dom_names"] = await pg.evaluate("""() => [...document.querySelectorAll('.dom-name')].map(e => e.textContent)""")
                r["pilot_copy"] = (await pg.locator('[data-i18n="pk4d"]').text_content())[:220]

                # calculator: 1,500
                await pg.locator("#calc").scroll_into_view_if_needed()
                await set_range(pg, "#calcVol", 1500)
                r["calc_1500"] = await calc_state(pg)
                await shot_section(pg, "#calc", f"{OUT}/{tag}-{lang}-calculator-1500.png")
                # calculator: 4,500
                await set_range(pg, "#calcVol", 4500)
                r["calc_4500"] = await calc_state(pg)
                await shot_section(pg, "#calc", f"{OUT}/{tag}-{lang}-calculator-4500.png")
                # calculator: 3,375 tie
                await set_range(pg, "#calcVol", 3375)
                r["calc_3375"] = await calc_state(pg)
                # staff change: 3 people at 1,500
                await set_range(pg, "#calcVol", 1500)
                await pg.eval_on_selector("#calcStaff", """(el) => { el.value = 3; el.dispatchEvent(new Event('input',{bubbles:true})); }""")
                await pg.wait_for_timeout(150)
                r["calc_staff3"] = await calc_state(pg)
                await pg.eval_on_selector("#calcStaff", """(el) => { el.value = 1; el.dispatchEvent(new Event('input',{bubbles:true})); }""")
                await pg.wait_for_timeout(150)

                # CEO preview
                await pg.locator("#ceo").scroll_into_view_if_needed()
                await pg.wait_for_timeout(300)
                await shot_section(pg, "#ceo", f"{OUT}/{tag}-{lang}-ceo-q1.png")
                await pg.click(".ceo-qbtn[data-ceo='q2']")
                await pg.wait_for_timeout(200)
                r["ceo_q2"] = await pg.evaluate("""() => ({text: document.getElementById('ceoAnswerText').textContent,
                    pressed: document.querySelector(".ceo-qbtn[data-ceo='q2']").getAttribute('aria-pressed'),
                    q1pressed: document.querySelector(".ceo-qbtn[data-ceo='q1']").getAttribute('aria-pressed')})""")
                await shot_section(pg, "#ceo", f"{OUT}/{tag}-{lang}-ceo-q2.png")
                await pg.click(".ceo-qbtn[data-ceo='q4']")
                await pg.wait_for_timeout(200)
                r["ceo_q4"] = await pg.evaluate("""() => ({text: document.getElementById('ceoAnswerText').textContent,
                    pressed: document.querySelector(".ceo-qbtn[data-ceo='q4']").getAttribute('aria-pressed')})""")

                # domains
                await pg.locator("#enterprise").scroll_into_view_if_needed()
                await pg.wait_for_timeout(300)
                await shot_section(pg, "#enterprise", f"{OUT}/{tag}-{lang}-domains.png")

                # hero + packages
                await pg.evaluate("window.scrollTo(0,0)")
                await pg.wait_for_timeout(400)
                await pg.screenshot(path=f"{OUT}/{tag}-{lang}-hero.png")
                await shot_section(pg, "#packages", f"{OUT}/{tag}-{lang}-packages.png")

                report[key] = r
                await ctx.close()
        await b.close()

    with open(f"{OUT}/report.json", "w", encoding="utf-8") as f:
        json.dump(report, f, ensure_ascii=False, indent=2)
    for k, v in report.items():
        print(f"== {k} ==")
        print(" console:", len(v["console_errors"]), v["console_errors"][:2])
        print(" missing EN keys:", v["missing_en_keys"])
        print(" KR AX:", len(v["kr_ax_hits"]), "| overflow:", v["overflow_px"])
        print(" 1500:", v["calc_1500"]["starter"], v["calc_1500"]["pro"], "reco", v["calc_1500"]["reco"], "save", v["calc_1500"]["save"])
        print(" 4500:", v["calc_4500"]["starter"], v["calc_4500"]["pro"], "reco", v["calc_4500"]["reco"], "save", v["calc_4500"]["save"])
        print(" 3375:", v["calc_3375"]["starter"], v["calc_3375"]["pro"], "reco", v["calc_3375"]["reco"])
        print(" staff3:", v["calc_staff3"]["labor"], "save", v["calc_staff3"]["save"])
        print(" ceo q2:", v["ceo_q2"]["text"][:70], "| pressed", v["ceo_q2"]["pressed"], "q1", v["ceo_q2"]["q1pressed"])
        print(" ceo q4:", v["ceo_q4"]["text"][:70])
        print(" dom:", v["dom_names"])

asyncio.run(main())
