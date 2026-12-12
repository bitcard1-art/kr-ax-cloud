#!/usr/bin/env python3
"""관리자 SSO 진입 라이브 검증 (cloud.aidodo.kr).

- 테스트 관리자(role=admin) 계정: 매직링크로 로그인 → /account/ → /admin/ → /portal/ 진입
- 일반 회원(role=authenticated) 계정: /admin/·/portal/ 차단 확인
- 비로그인: /admin/ 로그인 화면, /portal/ 토큰 로그인 확인
- 1440 / 390 콘솔 에러 0, 가로 넘침 0
스크린샷: work/kr-ax-cloud/screenshots/admin-sso/
"""
import json, os, sys, time
from playwright.sync_api import sync_playwright

BASE = "https://cloud.aidodo.kr"
OUT = "/workspace/work/kr-ax-cloud/screenshots/admin-sso"
CHROME = "/workspace/tools/chrome-headless-shell-linux64/chrome-headless-shell"
os.makedirs(OUT, exist_ok=True)

admin_link = open("/workspace/.tmp/e2e_admin_link.txt").read().strip()
member_link = open("/workspace/.tmp/e2e_member_link.txt").read().strip()

report = {"steps": [], "errors": []}


def log(name, **kw):
    row = {"step": name, **kw}
    report["steps"].append(row)
    print(json.dumps(row, ensure_ascii=False))


class Probe:
    def __init__(self, page):
        self.page = page
        self.errors = []

    def attach(self):
        self.page.on("console", lambda m: self.errors.append(f"console.{m.type}: {m.text[:200]}") if m.type == "error" else None)
        self.page.on("pageerror", lambda e: self.errors.append(f"pageerror: {str(e)[:200]}"))

    def reset(self):
        self.errors = []

    def overflow(self):
        return self.page.evaluate("() => ({sw: document.documentElement.scrollWidth, iw: window.innerWidth, cw: document.documentElement.clientWidth})")


def shot(page, name, full=False):
    path = os.path.join(OUT, name)
    page.screenshot(path=path, full_page=full)
    return path


def api_status(page, path):
    return page.evaluate(
        """async (p) => {
            const r = await fetch('https://api.aidodo.kr' + p, {credentials:'include', cache:'no-store'});
            let body = null; try { body = await r.json(); } catch (e) {}
            return {status: r.status, body};
        }""",
        path,
    )


with sync_playwright() as p:
    b = p.chromium.launch(executable_path=CHROME)

    # ── 1. 관리자 ──────────────────────────────────────────────
    ctx = b.new_context(viewport={"width": 1440, "height": 900})
    page = ctx.new_page()
    probe = Probe(page)
    probe.attach()

    page.goto(admin_link, wait_until="domcontentloaded", timeout=60000)
    page.wait_for_url("**/account/**", timeout=60000)
    page.wait_for_selector("#dashView:not(.hidden)", timeout=60000)
    cookies = ctx.cookies()
    sso = [c for c in cookies if c["name"] == "aidodo_sid"]
    log("admin: 매직링크 로그인", url=page.url.split("#")[0], ssoCookie=[{"domain": c["domain"], "path": c["path"]} for c in sso],
        ssoErrors=list(probe.errors))

    # /account/ — 관리자 밴드
    probe.reset()
    page.goto(BASE + "/account/", wait_until="networkidle", timeout=60000)
    page.wait_for_selector("#adminBand:not([hidden])", timeout=45000)
    acct = page.evaluate("""() => {
        const band = document.querySelector('#adminBand');
        const links = [...band.querySelectorAll('a.ab-card')].map(a => ({href: a.getAttribute('href'), title: a.querySelector('.ab-title').textContent}));
        const bottom = [...document.querySelectorAll('#adminLinks a')].map(a => a.getAttribute('href'));
        const portalBottom = [...document.querySelectorAll('a.link-card.portal')].map(a => a.getAttribute('href'));
        const badge = document.querySelector('#roleBadgeSlot .role-badge');
        return {bandText: band.innerText.replace(/\\s+/g,' ').trim().slice(0,160), links, bottom, portalBottom,
                badge: badge ? badge.textContent : null,
                isAdmin: !!window.__x};
    }""")
    ov = probe.overflow()
    shot(page, "01-account-1440-admin.png", full=True)
    log("account: 관리자 밴드", band=acct["bandText"], links=acct["links"], bottomAdminLinks=acct["bottom"],
        bottomPortal=acct["portalBottom"], badge=acct["badge"], overflow=ov, consoleErrors=list(probe.errors))

    # → /admin/ 클릭 (키 없이 들어가는지)
    probe.reset()
    page.click("[data-admin-entry]")
    page.wait_for_selector("#app:not(.hidden)", timeout=60000)
    page.wait_for_function("() => { const el = document.querySelector('#stTenants'); return el && el.textContent.trim() !== '—'; }", timeout=60000)
    adm = page.evaluate("""() => ({
        loginHidden: document.querySelector('#login').classList.contains('hidden'),
        who: document.querySelector('#topWho') ? document.querySelector('#topWho').textContent : null,
        whoVisible: document.querySelector('#topWho') ? !document.querySelector('#topWho').hidden : null,
        keyState: document.querySelector('#sideKeyState').textContent,
        tenants: document.querySelector('#stTenants').textContent,
        inquiries: document.querySelector('#stInq').textContent,
        awaiting: document.querySelector('#stAwaiting').textContent,
        api: document.querySelector('#topApi').textContent,
        url: location.pathname,
    })""")
    ov = probe.overflow()
    shot(page, "02-admin-1440-overview.png")
    log("admin: 키 없이 콘솔 진입", **adm, overflow=ov, consoleErrors=list(probe.errors))

    # 회원 · 매출
    probe.reset()
    page.click("nav.side .nav-btn[data-view='members']")
    page.wait_for_function("() => { const el = document.querySelector('#stMembers'); return el && el.textContent.trim() !== '—'; }", timeout=45000)
    mem = page.evaluate("""() => ({
        members: document.querySelector('#stMembers').textContent,
        membersSub: document.querySelector('#stMembersSub').textContent,
        invoices: document.querySelector('#stInvoices').textContent,
        amount: document.querySelector('#stInvAmount').textContent,
        memberRows: document.querySelectorAll('#memberList tbody tr').length,
        memberEmpty: (document.querySelector('#memberList .empty')||{}).textContent || null,
        invEmpty: (document.querySelector('#invList .empty')||{}).textContent || null,
        kamf: document.querySelector('#kamfState').innerText.replace(/\\s+/g,' ').trim().slice(0,120),
        showcase: document.querySelector('#showcaseState').innerText.replace(/\\s+/g,' ').trim().slice(0,120),
    })""")
    ov = probe.overflow()
    shot(page, "03-admin-1440-members.png", full=True)
    log("admin: 회원·매출", **mem, overflow=ov, consoleErrors=list(probe.errors))

    # → /portal/ 미리보기
    probe.reset()
    page.goto(BASE + "/portal/", wait_until="networkidle", timeout=60000)
    page.wait_for_selector("#adminCard:not([hidden])", timeout=45000)
    card = page.evaluate("""() => ({
        options: [...document.querySelectorAll('#adminTenantSelect option')].map(o => ({v:o.value, t:o.textContent.trim()})),
        hint: document.querySelector('#adminTenantHint').textContent,
        tokenCardVisible: !document.querySelector('#tokenCard').hasAttribute('hidden'),
    })""")
    shot(page, "04-portal-1440-adminchooser.png")
    log("portal: 관리자 미리보기 카드", **card, consoleErrors=list(probe.errors))

    probe.reset()
    page.click("#adminOpenBtn")
    page.wait_for_selector("#app:not(.hidden)", timeout=60000)
    page.wait_for_function("() => { const el = document.querySelector('#stTotal'); return el && el.textContent.trim() !== '—'; }", timeout=60000)
    port = page.evaluate("""() => ({
        tenant: document.querySelector('#tenantName').textContent,
        plan: document.querySelector('#planPill').textContent,
        previewBar: !document.querySelector('#previewBar').hidden,
        previewText: document.querySelector('#previewText').textContent,
        previewSub: document.querySelector('#previewSub').textContent,
        stats: {awaiting: document.querySelector('#stAwaiting').textContent, today: document.querySelector('#stToday').textContent,
                shadow: document.querySelector('#stShadow').textContent, total: document.querySelector('#stTotal').textContent},
        sideIssued: document.querySelector('#sideIssued').textContent,
    })""")
    ov = probe.overflow()
    shot(page, "05-portal-1440-preview-dash.png")
    log("portal: 미리보기 대시보드", **port, overflow=ov, consoleErrors=list(probe.errors))

    # 승인 대기함 · TRACE
    probe.reset()
    page.click(".nav-btn[data-view='inbox']")
    page.wait_for_timeout(2500)
    inbox = page.evaluate("""() => ({
        rows: document.querySelectorAll('#inboxGrid .work-row').length,
        empty: (document.querySelector('#inboxGrid .empty')||{}).textContent || null,
        alert: document.querySelector('#alertBox').textContent,
    })""")
    shot(page, "06-portal-1440-inbox.png")
    page.click(".nav-btn[data-view='trace']")
    page.wait_for_timeout(2500)
    trace = page.evaluate("""() => ({rows: document.querySelectorAll('table.trace tbody tr').length,
        alert: document.querySelector('#alertBox').textContent})""")
    shot(page, "07-portal-1440-trace.png")
    log("portal: 승인함·TRACE", inbox=inbox, trace=trace, consoleErrors=list(probe.errors))

    # 390px
    page.set_viewport_size({"width": 390, "height": 844})
    probe.reset()
    page.goto(BASE + "/account/", wait_until="networkidle", timeout=60000)
    page.wait_for_selector("#adminBand:not([hidden])", timeout=45000)
    ov1 = probe.overflow()
    shot(page, "08-account-390-admin.png", full=True)
    page.goto(BASE + "/admin/", wait_until="networkidle", timeout=60000)
    page.wait_for_selector("#app:not(.hidden)", timeout=60000)
    ov2 = probe.overflow()
    shot(page, "09-admin-390-overview.png", full=True)
    page.goto(BASE + "/portal/", wait_until="networkidle", timeout=60000)
    page.wait_for_selector("#app:not(.hidden)", timeout=60000)
    ov3 = probe.overflow()
    shot(page, "10-portal-390-preview.png", full=True)
    log("390px: 가로 넘침·콘솔", account=ov1, admin=ov2, portal=ov3, consoleErrors=list(probe.errors))

    # 세션 종료 후 다시 막히는지
    page.set_viewport_size({"width": 1440, "height": 900})
    page.goto(BASE + "/account/", wait_until="networkidle", timeout=60000)
    page.evaluate("""async () => { await fetch('https://api.aidodo.kr/v1/auth/logout', {method:'POST', credentials:'include'}); }""")
    page.wait_for_timeout(1500)
    probe.reset()
    page.goto(BASE + "/admin/", wait_until="networkidle", timeout=60000)
    page.wait_for_timeout(2000)
    logged_out = page.evaluate("""() => ({loginVisible: !document.querySelector('#login').classList.contains('hidden'),
        appHidden: document.querySelector('#app').classList.contains('hidden'),
        ssoBoxHidden: document.querySelector('#ssoBox').hidden})""")
    st = api_status(page, "/v1/platform/overview")
    log("로그아웃 후 /admin/ 차단", **logged_out, apiStatus=st["status"], consoleErrors=list(probe.errors))
    ctx.close()

    # ── 2. 일반 회원 ───────────────────────────────────────────
    ctx2 = b.new_context(viewport={"width": 1440, "height": 900})
    p2 = ctx2.new_page()
    probe2 = Probe(p2)
    probe2.attach()
    p2.goto(member_link, wait_until="domcontentloaded", timeout=60000)
    p2.wait_for_selector("#dashView:not(.hidden)", timeout=60000)
    acct2 = p2.evaluate("""() => ({band: document.querySelector('#adminBand').hidden,
        bandHtml: document.querySelector('#adminBand').innerHTML.length,
        adminLinks: document.querySelectorAll('#adminLinks a').length,
        badge: document.querySelectorAll('#roleBadgeSlot .role-badge').length})""")
    st = api_status(p2, "/v1/platform/overview")
    p2.goto(BASE + "/admin/", wait_until="networkidle", timeout=60000)
    p2.wait_for_timeout(2000)
    adm2 = p2.evaluate("""() => ({loginVisible: !document.querySelector('#login').classList.contains('hidden'),
        appHidden: document.querySelector('#app').classList.contains('hidden'),
        ssoBoxHidden: document.querySelector('#ssoBox').hidden})""")
    shot(p2, "11-member-1440-admin-blocked.png")
    stm = api_status(p2, "/v1/platform/overview")
    p2.goto(BASE + "/portal/", wait_until="networkidle", timeout=60000)
    p2.wait_for_timeout(2500)
    port2 = p2.evaluate("""() => ({adminCardHidden: document.querySelector('#adminCard').hidden,
        tokenCardVisible: !document.querySelector('#tokenCard').hasAttribute('hidden'),
        appHidden: document.querySelector('#app').classList.contains('hidden')})""")
    shot(p2, "12-member-1440-portal-blocked.png")
    stp = api_status(p2, "/v1/portal/me?tenant=krsys-pilot")
    log("일반 회원: /account/ 밴드 없음 · /admin/ 차단 · /portal/ 차단", account=acct2, admin=adm2,
        adminApi=st["status"], adminApiMember=stm["status"], portal=port2, portalApi=stp["status"],
        consoleErrors=list(probe2.errors))
    ctx2.close()

    # ── 3. 비로그인 ────────────────────────────────────────────
    ctx3 = b.new_context(viewport={"width": 1440, "height": 900})
    p3 = ctx3.new_page()
    probe3 = Probe(p3)
    probe3.attach()
    p3.goto(BASE + "/admin/", wait_until="networkidle", timeout=60000)
    p3.wait_for_timeout(2500)
    anon = p3.evaluate("""() => ({loginVisible: !document.querySelector('#login').classList.contains('hidden'),
        appHidden: document.querySelector('#app').classList.contains('hidden'),
        ssoBoxHidden: document.querySelector('#ssoBox').hidden})""")
    sta = api_status(p3, "/v1/platform/overview")
    p3.goto(BASE + "/portal/", wait_until="networkidle", timeout=60000)
    p3.wait_for_timeout(2500)
    anonp = p3.evaluate("""() => ({adminCardHidden: document.querySelector('#adminCard').hidden,
        tokenCardVisible: !document.querySelector('#tokenCard').hasAttribute('hidden')})""")
    stp2 = api_status(p3, "/v1/portal/me?tenant=krsys-pilot")
    shot(p3, "13-anon-1440-admin-login.png")
    log("비로그인: /admin/ 로그인 · /portal/ 토큰", admin=anon, adminApi=sta["status"], portal=anonp,
        portalApi=stp2["status"], consoleErrors=list(probe3.errors))
    ctx3.close()
    b.close()

json.dump(report, open("/workspace/work/kr-ax-cloud/screenshots/admin-sso/report.json", "w"), ensure_ascii=False, indent=2)
print("\nDONE")
