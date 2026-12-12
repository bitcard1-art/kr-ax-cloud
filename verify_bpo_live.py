#!/usr/bin/env python3
"""라이브 E2E — cloud.aidodo.kr/portal/ 「AI 아웃소싱 (6대 업무)」

검증 순서: 포털 토큰 로그인 → 6대 카드 → 재무·수출서류·리서치 요청 → 산출물·CSV 다운로드
          → 승인 → 수정 요청 → TRACE 확인 → EN 전환 → 1440/390 콘솔·가로 넘침 → 테스트 데이터 정리.

필요: KRSYS_PILOT_PORTAL_TOKEN (vault 명명 비밀). 실행:
  KRSYS_PILOT_PORTAL_TOKEN="$KRSYS_PILOT_PORTAL_TOKEN" python3 verify_bpo_live.py
"""
import json, os, time, urllib.request, urllib.error
from playwright.sync_api import sync_playwright

BASE = os.environ.get("PORTAL_BASE", "https://cloud.aidodo.kr")
API = os.environ.get("API_BASE", "https://api.aidodo.kr")
TOKEN = os.environ["KRSYS_PILOT_PORTAL_TOKEN"]
CHROME = os.environ.get("CHROME_PATH", "/workspace/tools/chrome-headless-shell-linux64/chrome-headless-shell")
OUT = os.environ.get("SHOT_DIR", "/workspace/work/kr-ax-cloud/screenshots/bpo")
os.makedirs(OUT, exist_ok=True)


def api(method, path, body=None):
    data = None if body is None else json.dumps(body).encode()
    req = urllib.request.Request(
        API + path,
        data=data,
        headers={"Content-Type": "application/json", "X-Portal-Token": TOKEN},
        method=method,
    )
    with urllib.request.urlopen(req, timeout=60) as r:
        return json.loads(r.read().decode() or "{}")


report = {"created": [], "flows": {}, "layout": {}, "console_errors": []}


def attach(page, tag):
    page.on("console", lambda m: report["console_errors"].append({"where": tag, "text": m.text[:300]}) if m.type == "error" else None)
    page.on("pageerror", lambda e: report["console_errors"].append({"where": tag, "text": f"pageerror:{str(e)[:300]}"}))


def login(page):
    page.goto(f"{BASE}/portal/", wait_until="domcontentloaded")
    page.wait_for_selector("#tokenInput", timeout=30000)
    page.fill("#tokenInput", TOKEN)
    page.click("#loginBtn")
    page.wait_for_selector("#app:not(.hidden)", timeout=30000)
    page.wait_for_timeout(2500)  # 부팅·첫 통계 로드가 끝난 뒤 탭 이동(경합 방지)


def nav(page):
    for _ in range(4):
        page.click("button[data-view=bpo]")
        page.wait_for_timeout(600)
        if page.locator("#view-bpo").is_visible() and page.locator("#bpoCards .bpo-card").count():
            break
    page.wait_for_selector("#view-bpo:not(.hidden)", timeout=20000)
    page.wait_for_selector("#bpoCards .bpo-card", timeout=30000)


def pick(page, service):
    page.click(f"#bpoCards [data-bpo-service={service}]")
    page.wait_for_selector("#bpoFormPanel:not([hidden])", timeout=10000)


def wait_prefill(page):
    page.wait_for_function(
        """() => Array.from(document.querySelectorAll('#bpoFormFields input, #bpoFormFields textarea'))
             .some((el) => el.value && el.value.trim().length > 0)""",
        timeout=25000,
    )


def run_service(page, service, shot=None):
    pick(page, service)
    page.click("#bpoSampleBtn")
    wait_prefill(page)
    page.click("#bpoRunBtn")
    page.wait_for_selector("#bpoResultPanel:not([hidden])", timeout=90000)
    page.wait_for_timeout(700)
    info = {
        "title": page.inner_text("#bpoResultTitle"),
        "status": page.inner_text("#bpoResultBadges"),
        "sections": page.locator("#bpoResultBody .bpo-sec").count(),
        "tables": page.locator("#bpoResultBody .bpo-tw table").count(),
        "files": page.locator("#bpoResultBody [data-bpo-file]").count(),
    }
    # 작업 id 는 TRACE 링크 대신 열린 상세의 파일 URL 로는 알 수 없으므로 목록에서 제목으로 찾는다.
    jobs = api("GET", "/v1/portal/bpo/jobs?limit=50").get("jobs", [])
    match = next((j for j in jobs if j["title"] == info["title"]), None)
    info["job_id"] = match["id"] if match else None
    if match:
        report["created"].append(match["id"])
    if shot:
        page.evaluate("document.querySelector('#bpoResultPanel').scrollIntoView({block:'start'})")
        page.wait_for_timeout(500)
        page.screenshot(path=f"{OUT}/{shot}")
    return info


def main():
    started = time.time()
    with sync_playwright() as p:
        browser = p.chromium.launch(executable_path=CHROME, args=["--no-sandbox"])
        ctx = browser.new_context(viewport={"width": 1440, "height": 900})
        page = ctx.new_page()
        attach(page, "desktop")
        login(page)
        nav(page)
        report["flows"]["cards"] = page.locator("#bpoCards .bpo-card").count()
        page.evaluate("window.scrollTo(0,0)")
        page.wait_for_timeout(400)
        page.screenshot(path=f"{OUT}/live-1440-01-services.png")

        report["flows"]["finance"] = run_service(page, "finance_assist", "live-1440-02-finance.png")
        page.click("#bpoApproveBtn")
        page.wait_for_selector("#bpoResultBadges .badge.b-approved", timeout=30000)
        report["flows"]["finance"]["approved"] = page.inner_text("#bpoResultBadges")
        time.sleep(1)
        fid = report["flows"]["finance"]["job_id"]
        tr = api("GET", f"/v1/portal/me/trace?work_item_id={fid}&limit=50") if fid else {"trace": []}
        report["flows"]["finance"]["trace"] = [t["action"] for t in tr.get("trace", [])]

        report["flows"]["trade"] = run_service(page, "trade_docs", "live-1440-03-trade.png")
        page.click("#bpoReviseBtn")
        page.wait_for_selector("#bpoRevReason", timeout=10000)
        page.fill("#bpoRevReason", "바이어 주소와 인코텀즈를 다시 확인해 주세요")
        page.click("#bpoRevGo")
        page.wait_for_timeout(2000)
        report["flows"]["trade"]["revision_toast"] = page.inner_text("#toast")
        tid = report["flows"]["trade"]["job_id"]
        tr = api("GET", f"/v1/portal/me/trace?work_item_id={tid}&limit=50") if tid else {"trace": []}
        report["flows"]["trade"]["trace"] = [t["action"] for t in tr.get("trace", [])]

        report["flows"]["research"] = run_service(page, "research_brief", "live-1440-04-research.png")
        with page.expect_download(timeout=30000) as dl:
            page.locator("#bpoResultBody [data-bpo-file]").first.click()
        d = dl.value
        path = f"{OUT}/live-download-{d.suggested_filename}"
        d.save_as(path)
        report["flows"]["research"]["download"] = {"name": d.suggested_filename, "bytes": os.path.getsize(path)}

        page.click("button[data-lang=en]")
        page.wait_for_timeout(2000)
        report["flows"]["en_label"] = page.inner_text("#bpoCards .bpo-card b")
        page.evaluate("window.scrollTo(0,0)")
        page.wait_for_timeout(400)
        page.screenshot(path=f"{OUT}/live-1440-05-en.png")
        page.click("button[data-lang=ko]")
        page.wait_for_timeout(1500)

        report["layout"]["desktop"] = page.evaluate("({sw:document.documentElement.scrollWidth,cw:document.documentElement.clientWidth})")

        m = browser.new_context(viewport={"width": 390, "height": 844})
        mp = m.new_page()
        attach(mp, "mobile")
        login(mp)
        nav(mp)
        mp.evaluate("window.scrollTo(0,0)")
        mp.wait_for_timeout(400)
        mp.screenshot(path=f"{OUT}/live-390-01-services.png")
        report["flows"]["mobile_cs"] = run_service(mp, "cs_24h", "live-390-02-cs.png")
        report["layout"]["mobile"] = mp.evaluate("({sw:document.documentElement.scrollWidth,cw:document.documentElement.clientWidth})")
        browser.close()

    # 테스트 데이터 정리 — sample 작업만 삭제(API 규칙)
    deleted = []
    for jid in report["created"]:
        try:
            api("DELETE", f"/v1/portal/bpo/jobs/{jid}")
            deleted.append(jid)
        except urllib.error.HTTPError as e:
            report.setdefault("cleanup_errors", []).append({jid: e.code})
    report["deleted"] = deleted
    report["left_bpo_jobs"] = api("GET", "/v1/portal/bpo/jobs?limit=100").get("count")
    report["elapsed_s"] = round(time.time() - started, 1)
    print(json.dumps(report, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
