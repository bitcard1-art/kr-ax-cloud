"""어드민 ☰ 서랍 — 화면 폭 스윕(로컬 fixture). 320~1920 기본 접힘·열림 모두 가로 넘침 0 확인."""
import asyncio, functools, http.server, json, os, socketserver, threading, sys
sys.path.insert(0, "/workspace/work/kr-ax-cloud")
os.environ.setdefault("LD_LIBRARY_PATH", "/workspace/.libs/ext/usr/lib/x86_64-linux-gnu")
from playwright.async_api import async_playwright  # noqa: E402
import qa_admin_drawer as Q  # noqa: E402  (모듈 최상위에서 main() 이 돌지 않도록 아래 가드 필요)

WIDTHS = [320, 360, 390, 430, 600, 768, 1024, 1119, 1120, 1280, 1440, 1920]

STATE = """() => {
  const nav = document.getElementById('sideNav');
  const r = nav.getBoundingClientRect();
  const hd = document.querySelector('header.top').getBoundingClientRect();
  const tg = document.getElementById('navToggle').getBoundingClientRect();
  return {open: document.body.classList.contains('nav-open'),
          navX: Math.round(r.x), navW: Math.round(r.width),
          headerW: Math.round(hd.width), toggleX: Math.round(tg.x), toggleW: Math.round(tg.width),
          overflow: document.documentElement.scrollWidth - innerWidth,
          docW: document.documentElement.scrollWidth, innerW: innerWidth,
          navOverflowX: nav.scrollWidth - nav.clientWidth};
}"""


async def main():
    httpd = Q.serve()
    try:
        async with async_playwright() as p:
            b = await p.chromium.launch()
            rows = []
            for w in WIDTHS:
                h = 844 if w < 500 else 900
                ctx = await b.new_context(viewport={"width": w, "height": h}, device_scale_factor=1)
                await ctx.route("https://api.aidodo.kr/**", Q.route_api)
                pg = await ctx.new_page()
                errs = []
                pg.on("console", lambda m: errs.append(m.text[:120]) if m.type == "error" else None)
                pg.on("pageerror", lambda e: errs.append("pageerror " + str(e)[:120]))
                await pg.goto(Q.ORIGIN + "/admin/", wait_until="domcontentloaded", timeout=60000)
                await pg.fill("#keyInput", "qa-local-key")
                await pg.click("#loginBtn")
                await pg.wait_for_selector("#app:not(.hidden)", timeout=30000)
                await pg.wait_for_timeout(1200)
                d = await pg.evaluate(STATE)
                await pg.click("#navToggle"); await pg.wait_for_timeout(500)
                o = await pg.evaluate(STATE)
                rows.append({"w": w, "closed": d, "opened": o, "errors": errs[:3]})
                await ctx.close()
            await b.close()
            for r in rows:
                c, o = r["closed"], r["opened"]
                bad = []
                if c["overflow"] > 0 or o["overflow"] > 0:
                    bad.append("page overflow")
                if c["navX"] > -100 or c["open"]:
                    bad.append("not collapsed at rest")
                if o["navX"] != 0 or o["navW"] > r["w"]:
                    bad.append("drawer not at left edge")
                if c["headerW"] != r["w"]:
                    bad.append("header width")
                if r["errors"]:
                    bad.append("console:" + ";".join(r["errors"]))
                print(f'{r["w"]:5d} closed(navX={c["navX"]},navW={c["navW"]},ovf={c["overflow"]},hdr={c["headerW"]}) '
                      f'open(navX={o["navX"]},ovf={o["overflow"]}) toggle={c["toggleX"]}/{c["toggleW"]} '
                      f'{"OK" if not bad else "FAIL " + str(bad)}')
    finally:
        httpd.shutdown()


asyncio.run(main())
