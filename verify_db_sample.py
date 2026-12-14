#!/usr/bin/env python3
"""#db → 샘플 고객센터 URL 라이브 검증 (cloud.aidodo.kr/admin/#db + cs.aidodo.kr/sample/).

관리자 키는 환경변수 PLATFORM_ADMIN_KEY 로 넘긴다. 스크린샷: work/_sampleqa/live/
"""
import json, os, sys
os.environ.setdefault("LD_LIBRARY_PATH", "/workspace/.libs/ext/usr/lib/x86_64-linux-gnu")
from playwright.sync_api import sync_playwright

CHROME = "/workspace/tools/chrome-headless-shell-linux64/chrome-headless-shell"
ADMIN = "https://cloud.aidodo.kr/admin/#db"
SAMPLE_BASE = "https://cs.aidodo.kr/sample/"
OUT = "/workspace/work/_sampleqa/live"
os.makedirs(OUT, exist_ok=True)

report = {"ok": True, "checks": [], "url": {}}


def check(name, cond, detail=""):
    report["checks"].append({"name": name, "pass": bool(cond), "detail": str(detail)[:500]})
    if not cond:
        report["ok"] = False
        print("FAIL", name, detail)
    else:
        print("ok  ", name)


MEASURE = """() => {
  const de = document.documentElement;
  const over = Math.max(0, de.scrollWidth - window.innerWidth);
  return {scrollW: de.scrollWidth, innerW: window.innerWidth, pageOver: over};
}"""


with sync_playwright() as p:
    b = p.chromium.launch(executable_path=CHROME, args=["--no-sandbox"])
    ctx = b.new_context(viewport={"width": 1440, "height": 900}, permissions=["clipboard-read", "clipboard-write"])
    page = ctx.new_page()
    errs = []
    page.on("console", lambda m: errs.append("console.%s: %s" % (m.type, m.text[:220])) if m.type == "error" else None)
    page.on("pageerror", lambda e: errs.append("pageerror: %s" % str(e)[:220]))

    # ── 관리자 ──────────────────────────────────────
    page.goto(ADMIN, wait_until="load")
    page.wait_for_selector("#keyInput", timeout=20000)
    key = os.environ.get("PLATFORM_ADMIN_KEY", "")
    check("admin: 관리자 키 환경변수 확인", bool(key), "present" if key else "missing")
    page.fill("#keyInput", key)
    page.click("#loginBtn")
    page.wait_for_selector("#dbResults table.tbl", timeout=45000)
    page.wait_for_timeout(600)
    rows = page.locator("#dbResults table.tbl tbody tr").count()
    check("admin: 라이브 DB 검색 결과", rows > 0, rows)
    heads = page.locator("#dbResults table.tbl thead th").all_inner_texts()
    check("admin: 표에 샘플 열", "샘플" in heads, heads)
    check("admin: 행마다 샘플 버튼", page.locator("#dbResults .db-sample").count() == rows,
          page.locator("#dbResults .db-sample").count())
    m = page.evaluate(MEASURE)
    check("admin: 1440 가로 넘침 0", m["pageOver"] == 0, m)
    page.screenshot(path=f"{OUT}/01-admin-db-1440.png")

    page.locator("#dbResults .db-sample").first.click()
    page.wait_for_selector("#smpFinal", timeout=15000)
    url1 = page.input_value("#smpFinal")
    report["url"]["generated"] = url1
    check("admin: 샘플 URL 자동 생성", url1.startswith(SAMPLE_BASE + "?") and "name=" in url1 and "lang=" in url1, url1)
    m = page.evaluate(MEASURE)
    check("admin: 모달 1440 넘침 0", m["pageOver"] == 0, m)
    page.screenshot(path=f"{OUT}/02-admin-modal-1440.png")

    page.click("#smpCopyUrl")
    page.wait_for_timeout(500)
    clip = page.evaluate("() => navigator.clipboard.readText().catch(()=> '')")
    check("admin: URL 복사", clip.strip() == url1, clip[:160])
    page.click("#smpCopyMsg")
    page.wait_for_timeout(500)
    msg = page.evaluate("() => navigator.clipboard.readText().catch(()=> '')")
    check("admin: 제안 문구 복사", url1 in msg and "AIDODO" in msg, msg[:200])
    page.click("[data-close]")

    # 공공기관 행(있으면) 확인
    pub = page.locator('#dbResults .db-sample[data-kind="public"]')
    if pub.count():
        page.set_viewport_size({"width": 390, "height": 844})
        page.wait_for_timeout(300)
        m = page.evaluate(MEASURE)
        check("admin: 390 가로 넘침 0", m["pageOver"] == 0, m)
        page.screenshot(path=f"{OUT}/03-admin-db-390.png")
        pub.first.click()
        page.wait_for_selector("#smpFinal", timeout=10000)
        check("admin: 공공 자동 판별", page.input_value("#smpType") == "public", page.input_value("#smpType"))
        m = page.evaluate(MEASURE)
        check("admin: 모달 390 넘침 0", m["pageOver"] == 0, m)
        page.screenshot(path=f"{OUT}/04-admin-modal-390.png")
        page.click("[data-close]")
        page.set_viewport_size({"width": 1440, "height": 900})
    else:
        page.set_viewport_size({"width": 390, "height": 844})
        page.wait_for_timeout(300)
        m = page.evaluate(MEASURE)
        check("admin: 390 가로 넘침 0", m["pageOver"] == 0, m)
        page.screenshot(path=f"{OUT}/03-admin-db-390.png")
        page.locator("#dbResults .db-sample").first.click()
        page.wait_for_selector("#smpFinal", timeout=10000)
        m = page.evaluate(MEASURE)
        check("admin: 모달 390 넘침 0", m["pageOver"] == 0, m)
        page.screenshot(path=f"{OUT}/04-admin-modal-390.png")
        page.click("[data-close]")
        page.set_viewport_size({"width": 1440, "height": 900})
    check("admin: 콘솔 오류 0", len(errs) == 0, errs)

    # ── 샘플 페이지 ─────────────────────────────────
    pg = ctx.new_page()
    perrs = []
    pg.on("console", lambda m: perrs.append("console.%s: %s" % (m.type, m.text[:220])) if m.type == "error" else None)
    pg.on("pageerror", lambda e: perrs.append("pageerror: %s" % str(e)[:220]))

    pg.goto(url1, wait_until="load")
    pg.wait_for_timeout(700)
    name = pg.inner_text("#orgName")
    report["url"]["sample_name"] = name
    check("sample: 기업명 반영", bool(name.strip()) and name.strip() != "—", name)
    check("sample: noindex", "noindex" in (pg.get_attribute('meta[name="robots"]', "content") or ""),
          pg.get_attribute('meta[name="robots"]', "content"))
    notice = pg.inner_text("#demoNotice")
    check("sample: 시범 샘플 고지", ("승인 전" in notice) or ("owner approves" in notice), notice)
    check("sample: GEO 5축", pg.locator("#axes .ax").count() == 5, pg.locator("#axes .ax").count())
    check("sample: 질문 3개", pg.locator("#quick .qbtn").count() == 3, pg.locator("#quick .qbtn").count())
    check("sample: 연결도 4단", pg.locator("#flow .node").count() == 4, pg.locator("#flow .node").count())
    m = pg.evaluate(MEASURE)
    check("sample: 1440 넘침 0", m["pageOver"] == 0, m)
    pg.screenshot(path=f"{OUT}/10-sample-1440.png", full_page=True)

    pg.locator("#quick .qbtn").first.click()
    pg.wait_for_timeout(1200)
    check("sample: 모의 응대 도착", pg.locator("#chatLog .msg").count() >= 3, pg.locator("#chatLog .msg").count())
    pg.fill("#chatInput", "납기는 얼마나 걸리나요?")
    pg.click("#chatForm button[type=submit]")
    pg.wait_for_timeout(1200)
    check("sample: 자유 입력 응답", pg.locator("#chatLog .msg").count() >= 4, pg.locator("#chatLog .msg").count())
    pg.screenshot(path=f"{OUT}/11-sample-chat-1440.png", full_page=True)

    pg.click("#applyBtn")
    pg.wait_for_selector("#mName", timeout=8000)
    pg.fill("#mName", "QA 담당자")
    pg.fill("#mContact", "010-0000-0000")
    pg.check("#mAgree")
    pg.click("#mSubmit")
    pg.wait_for_timeout(400)
    check("sample: 승인 신청 접수 화면", "SP-" in pg.inner_text(".receipt"), pg.inner_text(".receipt"))
    pg.screenshot(path=f"{OUT}/12-sample-apply-1440.png")
    pg.click("[data-close]")

    for lang in ["ko", "en", "ja", "vi", "zh"]:
        pg.select_option("#langSelect", lang)
        pg.wait_for_timeout(300)
        m = pg.evaluate(MEASURE)
        ok = pg.evaluate("() => document.documentElement.lang") == lang and m["pageOver"] == 0
        check("sample: 언어 " + lang, ok, m)
    pg.select_option("#langSelect", "ko")
    pg.wait_for_timeout(250)

    pg.set_viewport_size({"width": 390, "height": 844})
    pg.wait_for_timeout(400)
    m = pg.evaluate(MEASURE)
    check("sample: 390 넘침 0", m["pageOver"] == 0, m)
    pg.screenshot(path=f"{OUT}/13-sample-390.png", full_page=True)
    pg.click("#applyBtn")
    pg.wait_for_selector("#mName", timeout=8000)
    m = pg.evaluate(MEASURE)
    check("sample: 승인 모달 390 넘침 0", m["pageOver"] == 0, m)
    pg.screenshot(path=f"{OUT}/14-sample-modal-390.png")
    check("sample: 콘솔 오류 0", len(perrs) == 0, perrs)

    # 전주시청(공공) 프리셋 라이브 확인
    pub_url = SAMPLE_BASE + "?name=전주시청&url=https://www.jeonju.go.kr&type=public&sector=공공·지방자치&geo=전북_전주&lang=ko"
    pg.goto(pub_url, wait_until="load")
    pg.wait_for_timeout(600)
    dept = pg.inner_text("#flow")
    check("sample: 공공 연결도(민원 담당 부서)", "민원" in dept, dept[:120])
    check("sample: 공공 질문 구성", "민원" in pg.inner_text("#quick"), pg.inner_text("#quick")[:120])
    pg.screenshot(path=f"{OUT}/15-sample-public-1440.png", full_page=True)

    b.close()

json.dump(report, open(f"{OUT}/report-live.json", "w"), ensure_ascii=False, indent=1)
print("\n" + ("OK" if report["ok"] else "FAILED"), sum(1 for c in report["checks"] if c["pass"]), "/", len(report["checks"]))
sys.exit(0 if report["ok"] else 1)
