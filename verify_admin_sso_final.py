#!/usr/bin/env python3
"""최종 스크린샷·콘솔 에러 측정 (관리자 SSO 진입)."""
import json, os
from playwright.sync_api import sync_playwright

BASE = "https://cloud.aidodo.kr"
OUT = "/workspace/work/kr-ax-cloud/screenshots/admin-sso"
CHROME = "/workspace/tools/chrome-headless-shell-linux64/chrome-headless-shell"
os.makedirs(OUT, exist_ok=True)
admin_link = open("/workspace/.tmp/e2e_admin_link.txt").read().strip()

res = {}


def attach(page):
    errs = []
    page.on("console", lambda m: errs.append(f"{m.type}: {m.text[:160]}") if m.type == "error" else None)
    page.on("pageerror", lambda e: errs.append("pageerror:" + str(e)[:160]))
    return errs


with sync_playwright() as p:
    b = p.chromium.launch(executable_path=CHROME)

    # 관리자
    ctx = b.new_context(viewport={"width": 1440, "height": 900})
    pg = ctx.new_page()
    errs = attach(pg)
    pg.goto(admin_link, wait_until="domcontentloaded", timeout=60000)
    pg.wait_for_selector("#dashView:not(.hidden)", timeout=60000)
    res["account_load_errors"] = list(errs); errs.clear()

    pg.goto(BASE + "/account/", wait_until="networkidle", timeout=60000)
    pg.wait_for_selector("#adminBand:not([hidden])", timeout=45000)
    pg.screenshot(path=os.path.join(OUT, "01-account-1440-admin.png"), full_page=True)
    res["account_errors"] = list(errs); errs.clear()

    pg.goto(BASE + "/admin/", wait_until="networkidle", timeout=60000)
    pg.wait_for_selector("#app:not(.hidden)", timeout=60000)
    pg.wait_for_function("() => document.querySelector('#stTenants').textContent.trim() !== '—'", timeout=45000)
    pg.wait_for_timeout(1200)
    pg.screenshot(path=os.path.join(OUT, "02-admin-1440-overview.png"))
    res["admin_errors"] = list(errs); errs.clear()

    # 회원·매출
    pg.click("nav.side .nav-btn[data-view='members']")
    pg.wait_for_function("() => !document.querySelector('#view-members').classList.contains('hidden')", timeout=20000)
    pg.wait_for_function("() => document.querySelector('#stMembers').textContent.trim() !== '—'", timeout=45000)
    pg.wait_for_timeout(800)
    pg.screenshot(path=os.path.join(OUT, "03-admin-1440-members.png"), full_page=True)
    res["members_errors"] = list(errs); errs.clear()

    # 포털
    pg.goto(BASE + "/portal/", wait_until="networkidle", timeout=60000)
    pg.wait_for_selector("#adminCard:not([hidden])", timeout=45000)
    pg.wait_for_timeout(800)
    pg.screenshot(path=os.path.join(OUT, "04-portal-1440-adminchooser.png"))
    chooser = pg.evaluate("""() => ({gap: (() => { const a=document.querySelector('#adminCard').getBoundingClientRect(); const c=document.querySelector('#tokenCard').getBoundingClientRect(); return Math.round(c.top - a.bottom); })()})""")
    res["chooser"] = chooser
    res["chooser_errors"] = list(errs); errs.clear()

    pg.click("#adminOpenBtn")
    pg.wait_for_selector("#app:not(.hidden)", timeout=60000)
    pg.wait_for_function("() => document.querySelectorAll('#dashQueueList .work-row').length > 0", timeout=45000)
    pg.wait_for_timeout(800)
    pg.screenshot(path=os.path.join(OUT, "05-portal-1440-preview-dash.png"))
    res["preview_errors"] = list(errs); errs.clear()

    # 새로고침 → 세션 유지(미리보기 자동 복원)
    pg.reload(wait_until="networkidle", timeout=60000)
    try:
        pg.wait_for_selector("#app:not(.hidden)", timeout=30000)
        restored = pg.evaluate("() => ({preview: !document.querySelector('#previewBar').hidden, tenant: document.querySelector('#tenantName').textContent})")
    except Exception:
        pg.wait_for_selector("#adminCard:not([hidden])", timeout=20000)
        pg.click("#adminOpenBtn")
        pg.wait_for_selector("#app:not(.hidden)", timeout=60000)
        restored = {"autoRestore": False, "note": "reload 후 자동 복원 대신 카드에서 한 번 더 열었다"}
    pg.screenshot(path=os.path.join(OUT, "06-portal-1440-preview-reloaded.png"))
    # 고객사 변경 → 카드로
    pg.click("#previewSwitch")
    pg.wait_for_selector("#adminCard:not([hidden])", timeout=30000)
    switched = pg.evaluate("() => ({loginVisible: !document.querySelector('#login').classList.contains('hidden'), appHidden: document.querySelector('#app').classList.contains('hidden')})")
    res["reload_restore"] = restored
    res["switch_back"] = switched
    res["portal_errors"] = list(errs); errs.clear()

    # 390
    pg.set_viewport_size({"width": 390, "height": 844})
    pg.goto(BASE + "/account/", wait_until="networkidle", timeout=60000)
    pg.wait_for_selector("#adminBand:not([hidden])", timeout=45000)
    res["m_account_overflow"] = pg.evaluate("() => [document.documentElement.scrollWidth, innerWidth]")
    pg.screenshot(path=os.path.join(OUT, "07-account-390-admin.png"), full_page=True)
    pg.goto(BASE + "/admin/", wait_until="networkidle", timeout=60000)
    pg.wait_for_selector("#app:not(.hidden)", timeout=60000)
    res["m_admin_overflow"] = pg.evaluate("() => [document.documentElement.scrollWidth, innerWidth]")
    pg.screenshot(path=os.path.join(OUT, "08-admin-390-overview.png"), full_page=True)
    pg.goto(BASE + "/portal/", wait_until="networkidle", timeout=60000)
    pg.wait_for_selector("#adminCard:not([hidden]), #app:not(.hidden)", timeout=45000)
    if pg.evaluate("() => document.querySelector('#app').classList.contains('hidden')"):
        pg.select_option("#adminTenantSelect", index=0)
        pg.click("#adminOpenBtn")
    pg.wait_for_selector("#app:not(.hidden)", timeout=60000)
    res["m_portal_overflow"] = pg.evaluate("() => [document.documentElement.scrollWidth, innerWidth]")
    pg.screenshot(path=os.path.join(OUT, "09-portal-390-preview.png"), full_page=True)
    res["mobile_errors"] = list(errs)
    ctx.close()

    # 일반 회원 / 비로그인 — 페이지 로드 자체의 콘솔 에러만
    for label, vp in [("member", {"width": 1440, "height": 900}), ("anon", {"width": 1440, "height": 900})]:
        c = b.new_context(viewport=vp)
        page = c.new_page()
        e2 = attach(page)
        # 쿠키 없는 새 컨텍스트 = 비로그인. member 는 링크 로그인 생략(이미 검증) — 화면만 촬영
        page.goto(BASE + "/admin/", wait_until="networkidle", timeout=60000)
        page.wait_for_timeout(2500)
        res[f"{label}_admin_load_errors"] = list(e2); e2.clear()
        res[f"{label}_admin"] = page.evaluate("""() => ({loginVisible: !document.querySelector('#login').classList.contains('hidden'),
            appHidden: document.querySelector('#app').classList.contains('hidden'), ssoBoxHidden: document.querySelector('#ssoBox').hidden})""")
        page.screenshot(path=os.path.join(OUT, f"10-{label}-1440-admin-login.png"))
        page.goto(BASE + "/portal/", wait_until="networkidle", timeout=60000)
        page.wait_for_timeout(2500)
        res[f"{label}_portal_load_errors"] = list(e2)
        res[f"{label}_portal"] = page.evaluate("""() => ({adminCardHidden: document.querySelector('#adminCard').hidden,
            tokenCardVisible: !document.querySelector('#tokenCard').hasAttribute('hidden')})""")
        page.screenshot(path=os.path.join(OUT, f"11-{label}-1440-portal-login.png"))
        c.close()
    b.close()

print(json.dumps(res, ensure_ascii=False, indent=2))
open(os.path.join(OUT, "final_report.json"), "w").write(json.dumps(res, ensure_ascii=False, indent=2))
