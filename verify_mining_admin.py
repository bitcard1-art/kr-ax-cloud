import asyncio, json, os, sys
os.environ.setdefault("LD_LIBRARY_PATH", "/workspace/.libs/ext/usr/lib/x86_64-linux-gnu")
from playwright.async_api import async_playwright

OUT = "/workspace/work/kr-ax-cloud/screenshots/mining"
os.makedirs(OUT, exist_ok=True)
KEY = os.environ.get("PLATFORM_ADMIN_KEY", "")
URL = "https://cloud.aidodo.kr/admin/"

async def run(width, height, tag):
    async with async_playwright() as p:
        b = await p.chromium.launch()
        ctx = await b.new_context(viewport={"width": width, "height": height}, device_scale_factor=1)
        pg = await ctx.new_page()
        errs = []
        pg.on("console", lambda m: errs.append(m.text) if m.type == "error" else None)
        pg.on("pageerror", lambda e: errs.append(str(e)))
        await pg.goto(URL, wait_until="networkidle", timeout=60000)
        await pg.evaluate("""() => {
          const adv = document.querySelector('details.advanced');
          if (adv) adv.open = true;
          const api = document.querySelector('#apiInput');
          if (api) api.value = 'https://api.aidodo.kr';
        }""")
        await pg.fill("#keyInput", KEY)
        await pg.click("#loginBtn")
        await pg.wait_for_timeout(2500)
        # 발굴 뷰로 이동
        await pg.click('nav .nav-btn[data-view="mining"]')
        await pg.wait_for_timeout(6000)
        # 「지금 1회 발굴」 실제 클릭 — 결과 토스트를 읽는다.
        run_info = {"clicked": False, "toast": None}
        try:
            await pg.click("#mgRun")
            run_info["clicked"] = True
            await pg.wait_for_function("() => { const t=document.querySelector('#toast'); return t && t.className.indexOf('show') >= 0 && t.textContent.indexOf('병렬') >= 0; }", timeout=90000)
            run_info["toast"] = (await pg.text_content("#toast") or "").strip()
            await pg.wait_for_timeout(2500)
        except Exception as exc:
            run_info["error"] = str(exc)[:160]
        state = await pg.evaluate("""() => {
          const t = (id) => (document.querySelector(id) || {}).textContent || '';
          return {
            badge: t('#mgBadgeText').trim(),
            workerBadge: t('#mgWorkerBadge').trim(),
            workerMeta: t('#mgWorkerMeta').trim(),
            total: t('#mgTotal').trim(), smb: t('#mgSmb').trim(), sme: t('#mgSme').trim(),
            pub: t('#mgPublic').trim(), today: t('#mgToday').trim(),
            email: t('#mgEmail').trim(), sns: t('#mgSns').trim(), medical: t('#mgMedical').trim(),
            workers: document.querySelectorAll('#mgWorkers .mg-w').length,
            workerCards: [...document.querySelectorAll('#mgWorkers .mg-w')].slice(0, 3).map(x => x.textContent.replace(/\\s+/g, ' ').trim().slice(0, 120)),
            countries: document.querySelectorAll('#mgCountries tbody tr').length,
            regions: document.querySelectorAll('#mgRegions .mg-region').length,
            targets: document.querySelectorAll('#mgTargetList .mg-t').length,
            leads: document.querySelectorAll('#mgLeads tbody tr').length,
            leadMeta: t('#mgLeadMeta').trim(),
            runs: document.querySelectorAll('#mgRuns tbody tr').length,
            coverMeta: t('#mgCoverMeta').trim(),
            navName: t('nav .nav-btn[data-view="mining"]').trim(),
            docWidth: document.documentElement.scrollWidth,
            winWidth: window.innerWidth,
          };
        }""")
        await pg.screenshot(path=os.path.join(OUT, f"mining-{tag}-full.png"), full_page=True)
        if tag == "1440":
            try:
                await pg.click("#mgTargetList [data-mgedit]")
                await pg.wait_for_timeout(700)
                await pg.screenshot(path=os.path.join(OUT, "mining-target-edit-modal.png"))
                state["editModal"] = await pg.evaluate("() => !!document.querySelector('#mgECity')")
                await pg.keyboard.press("Escape")
            except Exception as exc:
                state["editModal"] = "error: " + str(exc)[:120]
        await pg.screenshot(path=os.path.join(OUT, f"mining-{tag}-top.png"))
        await pg.locator("#view-mining .panel").first.screenshot(path=os.path.join(OUT, f"mining-{tag}-workers.png"))
        await pg.locator("#mgLeads").screenshot(path=os.path.join(OUT, f"mining-{tag}-leads.png"))
        # 가로 넘침 요소 수집
        overflow = await pg.evaluate("""() => {
          const bad = [];
          document.querySelectorAll('#view-mining *').forEach((el) => {
            const r = el.getBoundingClientRect();
            if (r.width > 0 && r.right > window.innerWidth + 2) bad.push({tag: el.tagName, cls: String(el.className).slice(0,40), right: Math.round(r.right)});
          });
          return bad.slice(0, 10);
        }""")
        state["runOnce"] = run_info
        state["consoleErrors"] = errs[:8]
        state["overflow"] = overflow
        await b.close()
        return state

async def main():
    report = {}
    report["desktop"] = await run(1440, 960, "1440")
    report["mobile"] = await run(390, 844, "390")
    with open(os.path.join(OUT, "report.json"), "w", encoding="utf-8") as f:
        json.dump(report, f, ensure_ascii=False, indent=2)
    print(json.dumps(report, ensure_ascii=False, indent=1))

asyncio.run(main())
