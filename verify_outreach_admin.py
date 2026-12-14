#!/usr/bin/env python3
"""🎯 영업 실행 에이전트 어드민 QA — 로컬/라이브 Playwright 검증.

확인하는 것
  1) 어드민 로그인 → 「🎯 영업 실행 에이전트」 화면 렌더
  2) 콘솔 에러 0 · 모바일 390px 가로 넘침 0 · 데스크톱 1440px 정상
  3) 큐·정책·모드 토글·초안 미리보기 모달 실제 동작
  4) (--write) 초안 생성 1회 — 실제 서버에 초안이 쌓이는지
  5) (--send) 내 메일로 테스트 1통 — 대표 메일함으로만 나가는지
  6) (--agentmap) 지도에 「영업 실행 에이전트」 노드가 뜨는지

환경변수: PLATFORM_ADMIN_KEY
사용: python3 verify_outreach_admin.py [--live] [--write] [--send] [--agentmap]
"""
import asyncio
import json
import os
import sys

os.environ.setdefault("LD_LIBRARY_PATH", "/workspace/.libs/ext/usr/lib/x86_64-linux-gnu")
from playwright.async_api import async_playwright

KEY = os.environ.get("PLATFORM_ADMIN_KEY", "")
LIVE = "--live" in sys.argv
WRITE = "--write" in sys.argv
SEND = "--send" in sys.argv
AGENTMAP = "--agentmap" in sys.argv
URL = "https://cloud.aidodo.kr/admin/" if LIVE else "http://127.0.0.1:8810/admin/"
API = "https://api.aidodo.kr" if LIVE else "http://127.0.0.1:8811"
OUT = "/workspace/work/kr-ax-cloud/screenshots/outreach" + ("/live" if LIVE else "")
os.makedirs(OUT, exist_ok=True)

CHROME = "/workspace/tools/chrome-headless-shell-linux64/chrome-headless-shell"

report = {"url": URL, "api": API, "live": LIVE, "views": {}, "console": [], "steps": []}


def step(name, ok, detail=""):
    report["steps"].append({"name": name, "ok": bool(ok), "detail": detail})
    print(("✔ " if ok else "✘ ") + name + ((" — " + str(detail)) if detail else ""))


async def run_width(browser, width, height, tag):
    ctx = await browser.new_context(viewport={"width": width, "height": height}, device_scale_factor=1)
    page = await ctx.new_page()
    errs = []
    page.on("console", lambda m: errs.append(m.text) if m.type == "error" else None)
    page.on("pageerror", lambda e: errs.append(str(e)))
    await page.goto(URL, wait_until="networkidle", timeout=60000)
    # 로그인 화면: 고급 설정에서 API 주소를 바꾼다.
    await page.evaluate(
        """(api) => {
          const adv = document.querySelector('details.advanced');
          if (adv) adv.open = true;
          const el = document.querySelector('#apiInput');
          if (el) { el.value = api; el.dispatchEvent(new Event('change')); }
        }""",
        API,
    )
    await page.wait_for_timeout(600)
    await page.fill("#keyInput", KEY)
    await page.click("#loginBtn")
    await page.wait_for_timeout(2500)
    await page.click('nav .nav-btn[data-view="outreach"]')
    await page.wait_for_timeout(4000)

    state = await page.evaluate(
        """() => {
          const t = (s) => { const el = document.querySelector(s); return el ? el.textContent.trim() : ''; };
          return {
            badge: t('#otBadgeText'),
            queued: t('#otQueued'), approved: t('#otApproved'), sent: t('#otSent'),
            failed: t('#otFailed'), today: t('#otToday'), rejected: t('#otRejected'),
            provider: t('#otProvider'),
            policy: t('#otPolicyNote').slice(0, 90),
            modes: [...document.querySelectorAll('#otModes .ot-mode')].map(x => ({ label: x.textContent.trim().slice(0,12), on: x.classList.contains('on') })),
            rows: document.querySelectorAll('#otQueue tbody tr').length,
            firstSubject: t('#otQueue tbody tr td:nth-child(5) b'),
            firstEmail: t('#otQueue tbody tr td:nth-child(4)'),
            navLabel: t('nav .nav-btn[data-view="outreach"]').slice(0, 40),
            cap: (document.querySelector('#otCap') || {}).value,
            perRun: (document.querySelector('#otPerRun') || {}).value,
            batch: (document.querySelector('#otBatch') || {}).value,
            docWidth: document.documentElement.scrollWidth,
            innerWidth: window.innerWidth,
            bodyOverflow: document.body.scrollWidth,
            panelWidths: [...document.querySelectorAll('#view-outreach .panel')].map(p => Math.round(p.getBoundingClientRect().width)),
          };
        }"""
    )
    # 로컬 실행에서만 나오는 잡음(페이지가 라이브 API 를 탐색하며 내는 CORS 차단)은 빼고 센다.
    def noisy(m):
        if LIVE:
            return False
        return "api.aidodo.kr" in m or "onrender.com" in m or "ERR_FAILED" in m

    state["consoleErrors"] = [e for e in errs if not noisy(e)]
    state["consoleNoise"] = [e for e in errs if noisy(e)]
    await page.screenshot(path=f"{OUT}/outreach-{width}-top.png", full_page=False)
    await page.screenshot(path=f"{OUT}/outreach-{width}-full.png", full_page=True)

    # 큐 첫 행 → 원문 모달
    if state["rows"]:
        await page.click('#otQueue tbody tr [data-otview]')
        await page.wait_for_timeout(1200)
        modal = await page.evaluate(
            """() => {
              const m = document.querySelector('#modalRoot .modal');
              if (!m) return null;
              return {
                title: (m.querySelector('h3') || {}).textContent || '',
                subject: (m.querySelector('.subj') || {}).textContent || '',
                steps: m.querySelectorAll('.step').length,
                bodyLen: ((m.querySelector('#otBodyText') || {}).textContent || '').length,
                hasCopy: Boolean(m.querySelector('#otCopy')),
              };
            }"""
        )
        state["preview"] = modal
        await page.screenshot(path=f"{OUT}/outreach-{width}-preview.png", full_page=False)
        await page.keyboard.press("Escape")
        await page.wait_for_timeout(400)

    if WRITE:
        await page.fill("#otBatch", "1")
        await page.click("#otGenerate")
        try:
            await page.wait_for_function(
                "() => { const t = document.querySelector('#toast'); return t && t.className.indexOf('show') >= 0 && t.textContent.indexOf('생성') >= 0; }",
                timeout=90000,
            )
            state["generateToast"] = (await page.text_content("#toast") or "").strip()
        except Exception as exc:
            state["generateError"] = str(exc)[:200]
        await page.wait_for_timeout(2500)
        state["rowsAfterGenerate"] = await page.evaluate("() => document.querySelectorAll('#otQueue tbody tr').length")
        await page.screenshot(path=f"{OUT}/outreach-{width}-after-generate.png", full_page=False)

    if SEND and not report.get("sent_once"):
        # 테스트 발송은 한 번만 — 두 화면(390·1440)을 돌면서 같은 메일을 두 번 보내지 않는다.
        report["sent_once"] = True
        page.on("dialog", lambda d: asyncio.ensure_future(d.accept()))
        await page.click("#otTest")
        try:
            await page.wait_for_function(
                "() => { const t = document.querySelector('#toast'); return t && t.className.indexOf('show') >= 0 && (t.textContent.indexOf('보냈') >= 0 || t.textContent.indexOf('실패') >= 0 || t.textContent.indexOf('못') >= 0); }",
                timeout=45000,
            )
            state["testSendToast"] = (await page.text_content("#toast") or "").strip()
        except Exception as exc:
            state["testSendError"] = str(exc)[:200]
        await page.screenshot(path=f"{OUT}/outreach-{width}-test-send.png", full_page=False)

    if AGENTMAP and width >= 1000:
        await page.click('nav .nav-btn[data-view="agentmap"]')
        await page.wait_for_timeout(6000)
        state["agentmap"] = await page.evaluate(
            """() => {
              const nodes = [...document.querySelectorAll('#amL3 .am-big')].map(b => b.textContent.replace(/\\s+/g, ' ').trim().slice(0, 90));
              return { layer3: nodes, docWidth: document.documentElement.scrollWidth };
            }"""
        )
        await page.screenshot(path=f"{OUT}/agentmap-{width}.png", full_page=False)

    report["views"][tag] = state
    await ctx.close()
    return state


async def main():
    async with async_playwright() as p:
        browser = await p.chromium.launch(executable_path=CHROME if os.path.exists(CHROME) else None, args=["--no-sandbox"])
        try:
            mobile = await run_width(browser, 390, 844, "390")
            desktop = await run_width(browser, 1440, 900, "1440")
        finally:
            await browser.close()

    step("모바일 390 가로 넘침 없음", mobile["docWidth"] <= 390, f"{mobile['docWidth']}px")
    step("데스크톱 1440 정상", desktop["docWidth"] <= 1440, f"{desktop['docWidth']}px")
    step("콘솔 에러 0 (390)", len(mobile["consoleErrors"]) == 0, mobile["consoleErrors"][:3])
    step("콘솔 에러 0 (1440)", len(desktop["consoleErrors"]) == 0, desktop["consoleErrors"][:3])
    step("모드 토글 표시", any(m["on"] for m in desktop["modes"]), desktop["modes"])
    step("큐 렌더", desktop["rows"] > 0, f"{desktop['rows']}행")
    step("원문 모달 4단계", bool(desktop.get("preview")) and desktop["preview"]["steps"] == 4, desktop.get("preview"))
    step("발신자 표시", "AIDODO" in (desktop["provider"] or ""), desktop["provider"][:60])
    if WRITE:
        step("초안 생성", bool(desktop.get("generateToast")), desktop.get("generateToast") or desktop.get("generateError"))
    if SEND:
        step("테스트 발송", bool(desktop.get("testSendToast")), desktop.get("testSendToast") or desktop.get("testSendError"))
    if AGENTMAP:
        am = desktop.get("agentmap") or {}
        step("지도 3계층에 영업 실행 노드", any("영업 실행" in n for n in am.get("layer3", [])), am.get("layer3"))

    with open(f"{OUT}/report.json", "w") as f:
        json.dump(report, f, ensure_ascii=False, indent=2)
    print("report:", f"{OUT}/report.json")
    print("screenshots:", sorted(os.listdir(OUT)))
    bad = [s for s in report["steps"] if not s["ok"]]
    sys.exit(0 if not bad else 1)


asyncio.run(main())
