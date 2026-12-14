"""계정 삭제 페이지 QA — 1440×900 / 390×844, 콘솔·페이지 오류, 가로 넘침, 5개국어, 요청서 동작.

사용법:
  python3 qa_delete.py http://127.0.0.1:8765/account/delete/          # 로컬(로컬 http.server)
  python3 qa_delete.py https://cloud.aidodo.kr/account/delete/ --live  # 라이브(요청서 제출은 하지 않음)
"""
import asyncio, json, os, sys
os.environ["LD_LIBRARY_PATH"] = "/workspace/.libs/ext/usr/lib/x86_64-linux-gnu"
os.environ.setdefault("PLAYWRIGHT_SKIP_VALIDATE_HOST_REQUIREMENTS", "1")
from playwright.async_api import async_playwright

CHROME = "/workspace/tools/chrome-headless-shell-linux64/chrome-headless-shell"

URL = sys.argv[1] if len(sys.argv) > 1 else "http://127.0.0.1:8765/account/delete/"
LIVE = "--live" in sys.argv
OUT = "/workspace/work/kr-ax-cloud/screenshots/delete"
os.makedirs(OUT, exist_ok=True)
LANGS = ["ko", "en", "ja", "vi", "zh"]
VIEWPORTS = [("1440", 1440, 900), ("390", 390, 844)]

async def measure(pg):
    return await pg.evaluate("""() => {
      const de = document.documentElement;
      const over = de.scrollWidth - de.clientWidth;
      const wide = [];
      document.querySelectorAll('body *').forEach(el => {
        const r = el.getBoundingClientRect();
        if (r.width > 0 && r.right > de.clientWidth + 1.5) {
          wide.push(el.tagName.toLowerCase() + (el.id ? '#' + el.id : '') + (el.className && typeof el.className === 'string' ? '.' + el.className.split(' ')[0] : '') + ' right=' + Math.round(r.right));
        }
      });
      return { over, wide: wide.slice(0, 6), h1: (document.querySelector('h1') || {}).textContent || '', lang: de.getAttribute('data-lang') };
    }""")

async def main():
    report = {"url": URL, "live": LIVE, "runs": [], "console": [], "pageerrors": [], "failed": []}
    async with async_playwright() as p:
        b = await p.chromium.launch(executable_path=CHROME, args=["--no-sandbox"])
        for name, w, h in VIEWPORTS:
            ctx = await b.new_context(viewport={"width": w, "height": h}, locale="ko-KR")
            pg = await ctx.new_page()
            pg.on("console", lambda m: report["console"].append({"vp": name, "page": pg.url.rsplit("/", 2)[-2] if pg.url else "", "type": m.type, "text": m.text}) if m.type in ("error", "warning") else None)
            pg.on("pageerror", lambda e: report["pageerrors"].append({"vp": name, "text": str(e)}))
            pg.on("requestfailed", lambda r: report["failed"].append({"vp": name, "url": r.url, "err": (r.failure or "")}))
            resp = await pg.goto(URL, wait_until="networkidle")
            report.setdefault("status", {})[name] = resp.status if resp else None
            await pg.wait_for_timeout(900)

            for lang in LANGS:
                await pg.select_option("#langSelect", lang)
                await pg.wait_for_timeout(350)
                m = await measure(pg)
                report["runs"].append({"vp": name, "lang": lang, **m,
                                       "mailto": (await pg.get_attribute("#mailLink", "href") or "")[:40]})
                if lang in ("ko", "en", "ja", "vi", "zh"):
                    await pg.screenshot(path=f"{OUT}/local-{name}-{lang}.png", full_page=False)

            # 폼 검증 — 빈 제출
            await pg.select_option("#langSelect", "ko")
            await pg.wait_for_timeout(250)
            await pg.click("#fSubmit")
            await pg.wait_for_timeout(300)
            report.setdefault("form", {})[f"{name}-empty"] = {
                "errVisible": await pg.is_visible("#formErr"),
                "errText": (await pg.text_content("#formErr") or "").strip()[:80],
            }

            if not LIVE:
                # 성공 응답(모의 201) — 실제 상담 원장에는 쓰지 않는다
                async def fake(route):
                    await route.fulfill(status=201, content_type="application/json",
                                        body=json.dumps({"ok": True, "receipt_no": "CS-20261214-0001", "status": "needs_owner_approval"}))
                await pg.route("**/v1/cs/consultations", fake)
                captured = {}
                async def cap(route):
                    captured["body"] = route.request.post_data
                    await fake(route)
                await pg.unroute("**/v1/cs/consultations")
                await pg.route("**/v1/cs/consultations", cap)

                await pg.fill("#fName", "이영도")
                await pg.fill("#fContact", "bitcard1@gmail.com")
                await pg.fill("#fMember", "bitcard1@gmail.com")
                await pg.fill("#fWhy", "QA 검증")
                await pg.check("#cAgree")
                await pg.check("#cSettle")
                await pg.click("#fSubmit")
                await pg.wait_for_timeout(700)
                report["form"][f"{name}-ok"] = {
                    "receiptVisible": await pg.is_visible("#receipt"),
                    "receiptNo": (await pg.text_content("#receiptNo") or "").strip(),
                    "payload": json.loads(captured.get("body") or "{}"),
                }
                await pg.screenshot(path=f"{OUT}/local-{name}-receipt.png", full_page=False)
                await pg.unroute("**/v1/cs/consultations")

            # /account/ 에서 이 페이지로 오는 링크 확인
            await pg.goto(URL.rsplit("/account/delete/", 1)[0] + "/account/", wait_until="domcontentloaded")
            await pg.wait_for_timeout(700)
            links = await pg.evaluate("""() => Array.from(document.querySelectorAll('a[href*="/account/delete/"]')).map(a => a.getAttribute('href'))""")
            report.setdefault("inbound", {})[name] = links
            await ctx.close()
        await b.close()

    print(json.dumps(report, ensure_ascii=False, indent=1))

asyncio.run(main())
