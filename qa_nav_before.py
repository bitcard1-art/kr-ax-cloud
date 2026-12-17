"""어드민 좌측 메뉴 — 변경 전 기준선(before) 캡처.

라이브(cloud.aidodo.kr/admin/)에 관리자 키로 들어가 1440×900 · 390×844 에서
사이드 메뉴 전체 · 문서 가로 넘침 · 메뉴 높이를 잰다.
"""
import asyncio, json, os

os.environ.setdefault("LD_LIBRARY_PATH", "/workspace/.libs/ext/usr/lib/x86_64-linux-gnu")
from playwright.async_api import async_playwright  # noqa: E402

URL = "https://cloud.aidodo.kr/admin/"
KEY = os.environ.get("PLATFORM_ADMIN_KEY", "")
OUT = "/workspace/work/kr-ax-cloud/screenshots/nav"
os.makedirs(OUT, exist_ok=True)


async def run(width, height, tag):
    async with async_playwright() as p:
        b = await p.chromium.launch()
        ctx = await b.new_context(viewport={"width": width, "height": height}, device_scale_factor=1)
        pg = await ctx.new_page()
        errors = []
        pg.on("console", lambda m: errors.append(m.text[:200]) if m.type == "error" else None)
        pg.on("pageerror", lambda e: errors.append("pageerror: " + str(e)[:200]))
        await pg.goto(URL, wait_until="domcontentloaded", timeout=90000)
        await pg.fill("#keyInput", KEY)
        await pg.click("#loginBtn")
        await pg.wait_for_selector("#app:not(.hidden)", timeout=90000)
        await pg.wait_for_timeout(2500)
        res = {"tag": tag, "w": width}
        res["nav"] = await pg.evaluate("""() => {
          const n = document.querySelector('nav.side');
          const r = n.getBoundingClientRect();
          return { count: n.querySelectorAll('.nav-btn').length,
                   box: [Math.round(r.left), Math.round(r.top), Math.round(r.width), Math.round(r.height)],
                   scrollH: n.scrollHeight, clientH: n.clientHeight,
                   scrollW: n.scrollWidth, clientW: n.clientWidth,
                   dir: getComputedStyle(n).flexDirection,
                   bodyH: document.documentElement.scrollHeight,
                   docW: document.documentElement.scrollWidth, innerW: window.innerWidth,
                   lastItemVisible: (() => {
                     const bs = [...n.querySelectorAll('.nav-btn')];
                     const last = bs[bs.length - 1].getBoundingClientRect();
                     return { bottom: Math.round(last.bottom), vh: window.innerHeight };
                   })() };
        }""")
        nav = await pg.query_selector("nav.side")
        await nav.screenshot(path=os.path.join(OUT, "before-nav-%s.png" % tag))
        await pg.screenshot(path=os.path.join(OUT, "before-page-%s.png" % tag))
        res["errors"] = errors[:10]
        await b.close()
        return res


async def main():
    out = [await run(1440, 900, "1440"), await run(390, 844, "390")]
    print(json.dumps(out, ensure_ascii=False, indent=1))


asyncio.run(main())
