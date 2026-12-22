#!/usr/bin/env python3
"""cloud.aidodo.kr/admin/ 라이브 검증 — 🤝 글로벌 파트너 관리 (2026-12-23).

1) 비로그인 차단 유지: /admin/ → 로그인 화면만 (#app hidden · 파트너 관리 미노출)
2) 관리자 키(PLATFORM_ADMIN_KEY 환경변수) 로그인 → #partners 진입 → 미리보기 6열·5개국·권역/보호·정산 확인
   · 콘솔 오류 0 · 페이지 오류 0 · 가로 넘침 0 · 파트너 API(/v1/partner*) 요청 0
3) 관리자 메뉴 격리 CRITICAL 0: 비로그인 /account/?site=kamf — 관리자 전용 메뉴·ADMIN 배지·admin 링크 0
스크린샷: downloads/admin-partners-manage-live-1440.png · downloads/admin-partners-manage-live-390.png
"""
import json, os

os.environ.setdefault("LD_LIBRARY_PATH", "/workspace/.libs/ext/usr/lib/x86_64-linux-gnu")
from playwright.sync_api import sync_playwright

CHROME = "/workspace/tools/chrome-headless-shell-linux64/chrome-headless-shell"
DL = "/workspace/downloads"
URL_ADMIN = "https://cloud.aidodo.kr/admin/"
URL_ACCOUNT = "https://cloud.aidodo.kr/account/?site=kamf"

ACCOUNT_SECURITY_JS = r"""() => {
  const vis = e => { if (!e) return false; const cs = getComputedStyle(e); const r = e.getBoundingClientRect(); return cs.display !== 'none' && cs.visibility !== 'hidden' && parseFloat(cs.opacity) > 0 && r.width > 0 && r.height > 0 && !e.closest('[hidden]'); };
  const t = (document.body ? document.body.innerText : '').replace(/\s+/g, ' ');
  const adminLinks = [...document.querySelectorAll('a[href]')].filter(vis).map(a => a.href).filter(h => /cloud\.aidodo\.kr\/admin|\/admin\/#/.test(h));
  const hits = [];
  for (const tok of ['관리자 콘솔', '역할 전환 테스트', '통합 관리자 콘솔', '관리자 미리보기', 'ADMIN 전용', 'ADMIN']) {
    if (t.includes(tok)) hits.push(tok);
  }
  const adminBadge = [...document.querySelectorAll('.aw-rb, [data-role-badge]')].some(e => /관리자/.test(e.textContent || ''));
  return { hits, adminLinks: [...new Set(adminLinks)].slice(0, 6), adminBadge, len: t.length };
}"""

WIDGET_MENU_AUDIT_JS = r"""() => {
  const hosts = [...document.querySelectorAll('#aidodoAccount, [data-aidodo-account]')];
  for (const h of hosts) {
    const sr = h.shadowRoot; if (!sr) continue;
    const btn = sr.querySelector('button.aw-btn'); if (!btn) continue;
    try { btn.click(); } catch (e) {}
    const m = sr.querySelector('.aw-menu');
    const text = m ? (m.innerText || '') : '';
    const links = m ? [...m.querySelectorAll('a[href]')].map(a => a.getAttribute('href') || '') : [];
    const hits = [];
    for (const tok of ['관리자 콘솔', '역할 전환 테스트', '관리자 미리보기', 'ADMIN', '관리자 배지']) if (text.includes(tok)) hits.push(tok);
    if (links.some(u => /cloud\.aidodo\.kr\/admin|\/admin\/#/.test(u))) hits.push('admin-link');
    try { const b2 = sr.querySelector('button.aw-btn[aria-expanded="true"]'); if (b2) b2.click(); } catch (e) {}
    return { opened: true, hits, links: links.slice(0, 10), text: text.slice(0, 300) };
  }
  return { opened: false, hits: [], links: [], text: '' };
}"""


def main():
    key = os.environ.get("PLATFORM_ADMIN_KEY", "")
    res = {"checks": [], "fail": [], "console_errors": [], "page_errors": [], "partner_api_requests": []}

    def check(name, cond, detail=""):
        res["checks"].append({"name": name, "ok": bool(cond), "detail": str(detail)[:300]})
        if not cond:
            res["fail"].append(name)
        print(("PASS " if cond else "FAIL ") + name + ((" :: " + str(detail)[:200]) if detail and not cond else ""))

    with sync_playwright() as p:
        browser = p.chromium.launch(executable_path=CHROME, args=["--no-sandbox", "--disable-dev-shm-usage"])

        # ── 1) 비로그인 차단 ───────────────────────────────────────────
        ctx = browser.new_context(viewport={"width": 1440, "height": 900}, locale="ko-KR")
        pg = ctx.new_page()
        pg.goto(URL_ADMIN, wait_until="domcontentloaded", timeout=60000)
        pg.wait_for_timeout(3500)
        guest = pg.evaluate("""() => ({
          loginVisible: !document.getElementById('login').classList.contains('hidden'),
          appHidden: document.getElementById('app').classList.contains('hidden'),
          appVisible: !!document.getElementById('app').offsetParent,
          partnersText: (document.body.innerText || '').includes('글로벌 파트너 관리'),
          navPartners: document.querySelectorAll('#sideNav .nav-btn[data-view="partners"]').length,
          navVisible: !!document.getElementById('sideNav').offsetParent,
          viewPartnersHidden: document.getElementById('view-partners').classList.contains('hidden'),
          head: (document.body.innerText || '').replace(/\\s+/g, ' ').slice(0, 80),
        })""")
        check("비로그인: 로그인 화면 표시", guest["loginVisible"] and guest["appHidden"] and not guest["appVisible"], guest)
        check("비로그인: 파트너 관리·관리자 메뉴 미노출", (not guest["partnersText"]) and guest["navPartners"] == 1 and not guest["navVisible"] and guest["viewPartnersHidden"], guest)
        ctx.close()

        # ── 2) 관리자 키 로그인 → #partners ────────────────────────────
        for tag, vp in [("1440", {"width": 1440, "height": 900}), ("390", {"width": 390, "height": 844})]:
            ctx = browser.new_context(viewport=vp, locale="ko-KR")
            pg = ctx.new_page()
            pg.on("console", lambda m: res["console_errors"].append(m.text[:200]) if m.type == "error" else None)
            pg.on("pageerror", lambda e: res["page_errors"].append(str(e)[:200]))
            pg.on("request", lambda r: res["partner_api_requests"].append(r.url) if "/v1/partner" in r.url else None)
            pg.goto(URL_ADMIN, wait_until="domcontentloaded", timeout=60000)
            pg.wait_for_timeout(1500)
            pg.fill("#keyInput", key)
            pg.click("#loginBtn")
            pg.wait_for_selector("#app:not(.hidden)", timeout=40000)
            pg.wait_for_timeout(1200)
            nav = pg.locator('nav.side .nav-btn[data-view="partners"]')
            check(f"{tag}: 관리자 로그인 · 사이드 메뉴 '🤝 글로벌 파트너 관리'", nav.count() == 1, nav.count())
            if not pg.locator("#view-partners").is_visible():
                pg.locator("#navToggle").click()
                pg.wait_for_timeout(350)
                nav.click()
                pg.wait_for_timeout(400)
                try:
                    if pg.locator("body.nav-open").count():
                        pg.locator("#navClose").click()
                except Exception:
                    pass
            pg.wait_for_selector("#view-partners:not(.hidden)", timeout=10000)
            pg.wait_for_timeout(500)
            check(f"{tag}: #view-partners 표시", pg.locator("#view-partners").is_visible())
            badge = pg.locator("#ptnSampleBadge").inner_text().strip()
            check(f"{tag}: 배지 문구", badge == "준비 중 · 샘플 미리보기(실제 DB 연결 전)", badge)
            cols = pg.evaluate("() => [...document.querySelectorAll('#ptnBoard .ptn-col')].map(c => c.dataset.ptnStageCol)")
            check(f"{tag}: 파이프라인 6열", cols == ["received", "panc", "video", "pilot", "signed", "sunset"], cols)
            check(f"{tag}: 카드 10장 · 5개국", pg.locator("#ptnBoard .ptn-card").count() == 10 and pg.locator("#ptnCountries .ptn-ct").count() == 5)
            check(f"{tag}: 정산 8행 · 권역 4행", pg.locator("#ptnSettlement tbody tr").count() == 8 and pg.locator("#ptnTerritories tbody tr").count() == 4)
            # 상호작용 1회: 카드→다음 단계 · 권역 해제 → 보호 유지 배지
            pg.locator('[data-ptn-card="P-04"]').click()
            pg.wait_for_timeout(200)
            pg.locator('[data-ptn-move="1"]').click()
            pg.wait_for_timeout(250)
            check(f"{tag}: 카드 다음 단계 이동 미리보기", pg.locator('[data-ptn-stage-col="signed"] [data-ptn-card="P-04"]').count() == 1)
            before = pg.locator("#ptnProtected").inner_text().count("권역 해제 중에도 보호 유지")
            pg.locator('[data-ptn-release="T-01"]').click()
            pg.wait_for_timeout(250)
            mid = pg.locator("#ptnProtected").inner_text().count("권역 해제 중에도 보호 유지")
            check(f"{tag}: 권역 해제 시뮬레이션 → 기존 고객 보호 유지(1→3)", before == 1 and mid == 3, f"{before}->{mid}")
            pg.locator("#ptnReset").click()
            pg.wait_for_timeout(300)
            sw = pg.evaluate("() => ({sw: document.documentElement.scrollWidth, iw: innerWidth})")
            check(f"{tag}: 가로 넘침 0", sw["sw"] <= sw["iw"], sw)
            out = os.path.join(DL, f"admin-partners-manage-live-{tag}.png")
            pg.evaluate("() => { window.scrollTo(0, 0); const b = document.getElementById('ptnBoard'); if (b) b.scrollLeft = 0; }")
            pg.wait_for_timeout(200)
            pg.screenshot(path=out, full_page=True)
            check(f"{tag}: 스크린샷 저장", os.path.exists(out) and os.path.getsize(out) > 10000, out)
            ctx.close()

        check("라이브 미리보기 중 파트너 API(/v1/partner*) 요청 0건", len(res["partner_api_requests"]) == 0, res["partner_api_requests"][:3])

        # ── 3) 관리자 메뉴 격리 (비로그인 /account/) ──────────────────
        ctx = browser.new_context(viewport={"width": 1440, "height": 900}, locale="ko-KR")
        pg = ctx.new_page()
        pg.goto(URL_ACCOUNT, wait_until="domcontentloaded", timeout=60000)
        pg.wait_for_timeout(3000)
        d = pg.evaluate(ACCOUNT_SECURITY_JS)
        am = pg.evaluate(WIDGET_MENU_AUDIT_JS)
        hits = list(d.get("hits") or [])
        if d.get("adminBadge"):
            hits.append("관리자 배지")
        if d.get("adminLinks"):
            hits.append("admin 링크")
        hits += [h for h in (am.get("hits") or []) if h not in hits]
        check("관리자 메뉴 격리 CRITICAL 0 — /account/ 비로그인", not hits, {"hits": hits, "adminLinks": d.get("adminLinks"), "widget": am.get("hits"), "menu": am.get("text", "")[:120]})
        ctx.close()
        browser.close()

    res["ok"] = len(res["fail"]) == 0 and len(res["console_errors"]) == 0 and len(res["page_errors"]) == 0
    with open("/workspace/work/kr-ax-cloud/verify_admin_partners_live_result.json", "w", encoding="utf-8") as f:
        json.dump(res, f, ensure_ascii=False, indent=1)
    print("TOTAL", len(res["checks"]), "FAIL", len(res["fail"]), "CONSOLE", len(res["console_errors"]), "PAGEERR", len(res["page_errors"]))
    if res["fail"]:
        print("FAILED:", res["fail"])
    if res["console_errors"]:
        print("CONSOLE:", res["console_errors"][:5])
    if res["page_errors"]:
        print("PAGEERR:", res["page_errors"][:5])
    return 0 if res["ok"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
