import asyncio, json, os
from playwright.async_api import async_playwright

OUT = "/workspace/work/kr-ax-cloud/screenshots/brand-kr-removed"
os.makedirs(OUT, exist_ok=True)
PAGES = [("home", "https://cloud.aidodo.kr/"), ("portal", "https://cloud.aidodo.kr/portal/"), ("account", "https://cloud.aidodo.kr/account/")]
VIEWPORTS = [(1440, 900), (390, 844)]

TEXT_JS = """() => {
  const parts = [document.title || "", document.body ? document.body.innerText : ""];
  // meta tags
  document.querySelectorAll('meta[content]').forEach(m => parts.push(m.getAttribute('content')));
  // shadow roots (AIDODO account widget)
  const walk = (root) => {
    root.querySelectorAll('*').forEach(el => {
      if (el.shadowRoot) { parts.push(el.shadowRoot.textContent || ""); walk(el.shadowRoot); }
    });
  };
  walk(document);
  return parts.join("\\n");
}"""

async def main():
    report = []
    async with async_playwright() as p:
        b = await p.chromium.launch()
        for name, url in PAGES:
            for w, h in VIEWPORTS:
                for lang in (["ko", "en"] if name in ("home", "account") else ["ko"]):
                    ctx = await b.new_context(viewport={"width": w, "height": h})
                    pg = await ctx.new_page()
                    errs = []
                    pg.on("console", lambda m: errs.append(m.text) if m.type == "error" else None)
                    pg.on("pageerror", lambda e: errs.append(str(e)))
                    await pg.goto(url + "?cb=" + str(int(asyncio.get_event_loop().time() * 1000)), wait_until="networkidle")
                    await pg.wait_for_timeout(900)
                    if lang == "en":
                        await pg.evaluate("""() => { const b=document.querySelector('.lang-btn[data-lang="en"]'); if(b) b.click(); }""")
                        await pg.wait_for_timeout(600)
                    txt = await pg.evaluate(TEXT_JS)
                    geom = await pg.evaluate("""() => ({win: innerWidth, doc: document.documentElement.scrollWidth, body: document.body.scrollWidth})""")
                    # find the widest offending element if overflow
                    over = max(0, geom["doc"] - geom["win"])
                    widest = []
                    if over > 0:
                        widest = await pg.evaluate("""() => [...document.querySelectorAll('body *')]
                            .map(e => ({sel: e.tagName.toLowerCase() + (e.id ? '#' + e.id : '') + (e.className && typeof e.className === 'string' ? '.' + e.className.trim().split(/\\s+/).join('.') : ''),
                                        right: Math.round(e.getBoundingClientRect().right), w: Math.round(e.getBoundingClientRect().width)}))
                            .filter(x => x.right > innerWidth + 1).sort((a,b) => b.right - a.right).slice(0, 6)""")
                    hits = [l.strip() for l in txt.split("\n") if "KR AX" in l.upper()]
                    title = await pg.title()
                    og = await pg.evaluate("""() => (document.querySelector('meta[property="og:site_name"]')||{}).content || null""")
                    shot = f"{OUT}/{name}-{w}-{lang}.png"
                    await pg.screenshot(path=shot, full_page=False)
                    report.append(dict(page=name, url=url, width=w, lang=lang, title=title, og_site_name=og,
                                       kr_ax_hits=hits, console_errors=errs, overflow_px=over, widest=widest, shot=shot))
                    await ctx.close()
        await b.close()
    with open(f"{OUT}/report.json", "w", encoding="utf-8") as f:
        json.dump(report, f, ensure_ascii=False, indent=2)
    for r in report:
        print(f'{r["page"]:8s} {r["width"]:4d} {r["lang"]} | title="{r["title"]}" | og_site={r["og_site_name"]} | KR_AX={len(r["kr_ax_hits"])} | console={len(r["console_errors"])} | overflow={r["overflow_px"]}px')
        for h in r["kr_ax_hits"][:3]:
            print("    HIT:", h[:160])
        for e in r["console_errors"][:3]:
            print("    ERR:", e[:160])
        for wd in r["widest"][:3]:
            print("    WIDE:", wd)

asyncio.run(main())
