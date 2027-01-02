#!/usr/bin/env python3
"""라이브 검증 2 — P0·P1 반영분(맥락 배너·?lang=·심플 모드·KAMF 요금제/테스트 필터·SSO 쿠키 자동 진입·admin 게스트 동선·admin Trade·portal 안내·b2b 정적 링크/기본 언어 KO).

세션: 관리자(service_role)로 1회용 매직링크를 발급해 받은 Supabase 액세스 토큰만 브라우저 localStorage 에 넣는다(값 비출력, 끝나면 로그아웃).
"""
import json, os, urllib.parse, urllib.request, urllib.error

os.environ.setdefault("LD_LIBRARY_PATH", "/workspace/.libs/ext/usr/lib/x86_64-linux-gnu")
from playwright.sync_api import sync_playwright

CHROME = "/workspace/tools/chrome-headless-shell-linux64/chrome-headless-shell"
ENV_FILE = "/workspace/work/kamf-places-qa/env.json"
EMAIL = "bitcard1@gmail.com"
OUT = "/workspace/downloads"
os.makedirs(OUT, exist_ok=True)


def env():
    return {i["envVar"]["key"]: i["envVar"]["value"] for i in json.load(open(ENV_FILE))}


def post(url, body, headers):
    req = urllib.request.Request(url, method="POST", data=json.dumps(body).encode(), headers=headers)
    with urllib.request.urlopen(req, timeout=30) as r:
        return json.loads(r.read())


def mint_session():
    e = env()
    base = e["SUPABASE_URL"].rstrip("/")
    key = e["SUPABASE_SERVICE_ROLE_KEY"]
    h = {"apikey": key, "Authorization": "Bearer " + key, "Content-Type": "application/json"}
    link = post(base + "/auth/v1/admin/generate_link", {"type": "magiclink", "email": EMAIL}, h)

    class NoRedirect(urllib.request.HTTPRedirectHandler):
        def redirect_request(self, *a, **k):
            return None

    try:
        urllib.request.build_opener(NoRedirect).open(urllib.request.Request(
            base + "/auth/v1/verify?token=" + urllib.parse.quote(link["hashed_token"]) + "&type=magiclink", headers={"apikey": key}), timeout=30)
        raise RuntimeError("verify did not redirect")
    except urllib.error.HTTPError as exc:
        loc = exc.headers.get("Location") or ""
    frag = loc.split("#", 1)[1] if "#" in loc else ""
    params = urllib.parse.parse_qs(frag)
    token = (params.get("access_token") or [""])[0]
    refresh = (params.get("refresh_token") or [""])[0]
    if not token:
        raise RuntimeError("no access token")
    user = {}
    try:
        req = urllib.request.Request(base + "/auth/v1/user", headers={"apikey": key, "Authorization": "Bearer " + token})
        user = json.loads(urllib.request.urlopen(req, timeout=20).read())
    except Exception:  # noqa: BLE001
        pass
    return base, key, {"access_token": token, "refresh_token": refresh, "user": user}


def main():
    base, key, session = mint_session()
    res = {"checks": [], "fail": [], "console_errors": [], "page_errors": [], "shots": []}

    def check(name, cond, detail=""):
        res["checks"].append({"name": name, "ok": bool(cond), "detail": str(detail)[:300]})
        if not cond:
            res["fail"].append(name)
        print(("PASS " if cond else "FAIL ") + name + ((" :: " + str(detail)[:200]) if detail and not cond else ""))

    def shot(page, name, full=True):
        path = os.path.join(OUT, name)
        page.screenshot(path=path, full_page=full)
        res["shots"].append(path)

    with sync_playwright() as p:
        browser = p.chromium.launch(executable_path=CHROME, args=["--no-sandbox", "--disable-dev-shm-usage"])

        def new_ctx(vp=None, locale="ko-KR"):
            ctx = browser.new_context(viewport=vp or {"width": 1440, "height": 900}, device_scale_factor=1, locale=locale)
            page = ctx.new_page()
            page.on("console", lambda m: res["console_errors"].append(m.text[:200]) if (m.type == "error" and "status of 401" not in m.text and "ERR_FAILED" not in m.text) else None)
            page.on("pageerror", lambda e: res["page_errors"].append(str(e)[:200]))
            return ctx, page

        def inject_session(page, lang="ko"):
            js = ("localStorage.setItem('aidodo.sso.session', JSON.stringify({access_token:%s, refresh_token:%s, expires_at: Date.now()+3600*1000, user:%s}));"
                  "localStorage.setItem('aidodo.sso.lang', '%s'); localStorage.removeItem('aidodo.active.role');"
                  % (json.dumps(session["access_token"]), json.dumps(session["refresh_token"]), json.dumps(session["user"]), lang))
            page.evaluate(js)

        def establish_cookie(page):
            if "cloud.aidodo.kr" not in page.url:
                page.goto("https://cloud.aidodo.kr/account/?stay=1", wait_until="domcontentloaded", timeout=60000)
                page.wait_for_timeout(500)
                inject_session(page)
            r = page.evaluate("""async () => { const s = JSON.parse(localStorage.getItem('aidodo.sso.session')||'{}');
                try { const r = await fetch('https://api.aidodo.kr/v1/auth/session', {method:'POST', credentials:'include',
                  headers:{'Authorization':'Bearer '+s.access_token,'Content-Type':'application/json',Accept:'application/json'},
                  body: JSON.stringify({refresh_token: s.refresh_token, site:'cloud'})});
                  const d = await r.json().catch(()=>({})); return {status:r.status, authed: !!d.authenticated}; } catch(e) { return {status:0, authed:false, err:String(e)}; } }""")
            return r

        # ══ 1. 맥락 배너 · lang · 심플 모드 · KAMF (관리자 세션) ══════════════════
        ctx, page = new_ctx()
        page.goto("https://cloud.aidodo.kr/account/?stay=1", wait_until="domcontentloaded", timeout=60000)
        page.wait_for_timeout(500)
        inject_session(page)
        page.reload(wait_until="domcontentloaded", timeout=60000)
        page.wait_for_selector("#dashView:not(.hidden)", timeout=30000)
        page.wait_for_timeout(1200)
        sso = establish_cookie(page)
        check("V0 SSO 쿠키 발급(라이브)", sso.get("authed"), sso)

        for site, title, my in [("b2b", "AIDODO B2B · 통합 MY", "#b2bMy"), ("bpo", "AIDODO AI BPO · 고객사 MY", "#bpoMy"),
                                 ("kamf", "KAMF · 기업·매장 센터", "#kamfMy"), ("trade", "AIDODO Trade · 입점 기업 MY", "#tradeMy"),
                                 ("pro", "AIDODO PRO", None), ("showcase", "AIDODO Showcase", None), ("axc", "AIDODO AXC", None),
                                 ("geo", "AIDODO GEO", None), ("pay", "AIDODO Pay", None), ("admin", "통합 관리자 콘솔", None)]:
            page.goto(f"https://cloud.aidodo.kr/account/?site={site}&stay=1", wait_until="domcontentloaded", timeout=60000)
            page.wait_for_selector("#dashView:not(.hidden)", timeout=30000)
            page.wait_for_timeout(1900)
            btxt = page.locator("#siteBanner").inner_text() if page.locator("#siteBanner").is_visible() else ""
            ok = page.locator("#siteBanner").is_visible() and title in btxt
            if my:
                ok = ok and page.locator(my).is_visible() and not page.locator("#axMyBody").is_visible()
            check(f"V1 ?site={site} 맥락 배너{' + 전용 MY' if my else ''}", ok, btxt[:100])
            if site == "b2b":
                check("V2 ?site=b2b 심플 모드 — 전환 버튼 1개 · 통합 MY 숨김", page.locator("#mySwitchBar").is_visible() and page.locator("#mySwitchBtn").inner_text().strip() == "전체 서비스 MY 보기 →" and not page.locator("#axMyBody").is_visible(), page.locator("#mySwitchBtn").inner_text())
                shot(page, "live-b2b-my-simple-1440.png")
                page.locator("#mySwitchBtn").click()
                page.wait_for_timeout(1400)
                check("V3 [전체 서비스 MY 보기 →] 클릭 → 통합 MY · all=1", page.locator("#axMyBody").is_visible() and not page.locator("#b2bMy").is_visible() and "all=1" in page.url)
                shot(page, "live-b2b-my-all-1440.png")
                page.locator("#mySwitchBtn").click()
                page.wait_for_timeout(500)
            if site == "kamf":
                page.locator("#kmTabs [data-kmtab='collab']").click()
                page.wait_for_timeout(900)
                ct = page.locator("#kmPanels [data-km-panel='collab']").inner_text()
                check("V4 KAMF ④ 협업 탭 — [테스트] VietTech 미노출", "VietTech" not in ct and "[테스트]" not in ct, ct[:160])
                page.locator("#kmTabs [data-kmtab='billing']").click()
                page.wait_for_timeout(700)
                bt = page.locator("#kmPanels [data-km-panel='billing']").inner_text()
                check("V5 KAMF ⑥ 요금제 — 옛 99,000원 카드 제거 · 무료 GEO 안내 · 플랜 2개", "99,000" not in bt and "무료" in bt and "geo.aidodo.kr" in bt and page.locator("#kmPanels [data-km-panel='billing'] .km-plan").count() == 2, bt[:160])
                shot(page, "live-kamf-billing-1440.png")
        ctx.close()

        # ?lang= (라이브)
        ctx, page = new_ctx()
        page.goto("https://cloud.aidodo.kr/account/?stay=1", wait_until="domcontentloaded", timeout=60000)
        page.wait_for_timeout(400)
        inject_session(page, lang="ko")
        page.goto("https://cloud.aidodo.kr/account/?site=b2b&stay=1&lang=en", wait_until="domcontentloaded", timeout=60000)
        page.wait_for_selector("#b2bMy:not([hidden])", timeout=30000)
        page.wait_for_timeout(1500)
        check("V6 ?lang=en → 저장 언어(ko)보다 URL 우선 · EN", "My B2B company MY" in page.locator("#b2bMy").inner_text(), page.locator("#b2bMy").inner_text()[:100])
        ctx.close()

        # ══ 2. SSO 쿠키만으로 자동 진입 (localStorage 세션 제거) ═══════════════════
        ctx, page = new_ctx()
        page.goto("https://cloud.aidodo.kr/account/?stay=1", wait_until="domcontentloaded", timeout=60000)
        page.wait_for_timeout(500)
        inject_session(page)
        ck = establish_cookie(page)
        page.evaluate("localStorage.removeItem('aidodo.sso.session'); localStorage.setItem('aidodo.sso.lang','ko');")
        page.goto("https://cloud.aidodo.kr/account/?site=b2b&stay=1", wait_until="domcontentloaded", timeout=60000)
        try:
            page.wait_for_selector("#dashView:not(.hidden)", timeout=30000)
            page.wait_for_timeout(1600)
        except Exception as e:  # noqa: BLE001
            pass
        check("V7 SSO 쿠키만(세션 비움) → 로그인 폼 없이 대시보드 자동 진입", ck.get("authed") and page.locator("#dashView").is_visible() and not page.locator("#authView").is_visible() and not page.locator("#loginForm").is_visible(), {"cookie": ck, "dash": page.locator("#dashView").is_visible(), "auth": page.locator("#authView").is_visible()})
        check("V8 쿠키만 → B2B 전용 MY 열림 · '한 번 더 로그인' 없음", page.locator("#b2bMy").is_visible() and "한 번 더" not in page.locator("body").inner_text())
        shot(page, "live-cookie-sso-b2b-1440.png")
        ctx.close()

        # ══ 3. b2b.aidodo.kr — 정적 계정 링크 · 기본 언어 KO · 위젯 ═══════════════
        raw = urllib.request.urlopen(urllib.request.Request("https://b2b.aidodo.kr/", headers={"Cache-Control": "no-cache"}), timeout=30).read().decode("utf-8", "ignore")
        check("V9 b2b 정적 HTML 에 account/?site=b2b&next= 링크", "cloud.aidodo.kr/account/?site=b2b&amp;next=" in raw)
        ctx, page = new_ctx(locale="en-US")
        page.goto("https://b2b.aidodo.kr/cosmetics/", wait_until="domcontentloaded", timeout=60000)
        page.wait_for_timeout(1800)
        check("V10 b2b 기본 언어 KO (en-US 브라우저)", page.evaluate("document.documentElement.lang") == "ko", page.evaluate("document.documentElement.lang"))
        check("V11 b2b 위젯 비로그인 '로그인' · 레일 계정 링크", "로그인" in page.evaluate("() => { const r=document.getElementById('aidodoAccount').shadowRoot; const b=r&&r.querySelector('.aw-btn'); return b?b.textContent.trim():''; }"))
        ctx.close()

        # b2b 로그인(SSO 쿠키) 상태 — 레일 'B2B MY' · 위젯 'B2B MY' · 메뉴
        ctx, page = new_ctx()
        page.goto("https://cloud.aidodo.kr/account/?stay=1", wait_until="domcontentloaded", timeout=60000)
        page.wait_for_timeout(500)
        inject_session(page)
        establish_cookie(page)
        page.goto("https://b2b.aidodo.kr/", wait_until="domcontentloaded", timeout=60000)
        page.wait_for_timeout(2400)
        wbtn = page.evaluate("() => { const r=document.getElementById('aidodoAccount').shadowRoot; const b=r&&r.querySelector('.aw-btn'); return b?b.textContent.trim():''; }")
        check("V12 b2b 로그인 상태 — 위젯 'B2B MY'", "B2B MY" in wbtn, wbtn)
        page.locator("[data-rail-open]").first.click()
        page.wait_for_timeout(400)
        rail = page.locator("#b2bRail [data-b2b-acc]")
        check("V13 b2b 로그인 상태 — 레일 'B2B MY' · href ?site=b2b&stay=1", "B2B MY" in rail.inner_text() and rail.get_attribute("href") == "https://cloud.aidodo.kr/account/?site=b2b&stay=1", (rail.inner_text(), rail.get_attribute("href")))
        page.locator("[data-rail-close]").first.click()
        page.wait_for_timeout(250)
        page.evaluate("() => { const r=document.getElementById('aidodoAccount').shadowRoot; r.querySelector('.aw-btn').click(); }")
        page.wait_for_timeout(400)
        menu = page.evaluate("""() => { const p=document.querySelector('[data-aidodo-account-portal]'); const r=p&&p.shadowRoot; const m=r&&r.querySelector('.aw-menu'); if(!m||m.hidden) return null;
            return {items:[...m.querySelectorAll('a.aw-item, button.aw-item')].map(x=>x.textContent.trim()), text:m.innerText}; }""")
        check("V14 b2b 위젯 메뉴(관리자) — 서비스 MY · 관리자 콘솔 유지", menu is not None and "서비스 MY" in menu["text"] and any("관리자 콘솔" in i for i in menu["items"]), menu["items"][:10] if menu else None)
        ctx.close()

        # ══ 4. admin P0 — 게스트 동선 (로그인 화면으로 보내는 버튼) ═══════════════
        ctx, page = new_ctx()
        page.goto("https://cloud.aidodo.kr/admin/", wait_until="domcontentloaded", timeout=60000)
        page.wait_for_timeout(2500)
        check("V15 admin 게스트 — SSO 박스 'SSO로 바로 들어가기'", page.locator("#ssoBox").is_visible() and "SSO로 바로 들어가기" in page.locator("#ssoEnter").inner_text(), page.locator("#ssoBox").inner_text()[:120])
        page.locator("#ssoEnter").click()
        page.wait_for_timeout(500)
        alert = page.locator("#loginAlert").inner_text()
        href = page.locator("#loginGo").get_attribute("href") if page.locator("#loginGo").count() else ""
        check("V16 admin 게스트 클릭 → '관리자 계정이 아닙니다' 대신 로그인 화면 버튼", "권한" not in alert and "AIDODO 계정 로그인" in alert and href.startswith("https://cloud.aidodo.kr/account/?site=admin&next=") and "lang=" in href, (alert[:80], href[:120]))
        shot(page, "live-admin-guest-1440.png")
        ctx.close()

        # ══ 5. admin 관리자 — 자동 진입 + Trade 무역장터 뷰 ══════════════════════
        ctx, page = new_ctx()
        page.goto("https://cloud.aidodo.kr/account/?stay=1", wait_until="domcontentloaded", timeout=60000)
        page.wait_for_timeout(500)
        inject_session(page)
        page.goto("https://cloud.aidodo.kr/admin/", wait_until="domcontentloaded", timeout=60000)
        page.wait_for_selector("#app:not(.hidden)", timeout=30000)
        page.wait_for_timeout(2500)
        check("V17 admin 관리자 세션 → 키 없이 콘솔 자동 진입", page.locator("#app").is_visible() and not page.locator("#login").is_visible())
        page.locator("#navToggle").click()
        page.wait_for_timeout(400)
        nav = page.locator('nav.side .nav-btn[data-view="trade"]')
        check("V18 admin 메뉴 '🌐 Trade 무역장터'", nav.count() == 1)
        nav.click()
        page.wait_for_timeout(300)
        try:
            if page.locator("body.nav-open").count():
                page.locator("#navClose").click()
        except Exception:  # noqa: BLE001
            pass
        page.wait_for_selector("#view-trade:not(.hidden)", timeout=15000)
        page.wait_for_timeout(3000)
        st = {k: page.locator(k).inner_text() for k in ["#trPartners", "#trSupply", "#trDemand", "#trNegs", "#trPpr", "#trConfirmed"]}
        check("V19 Trade 뷰 — 요약 6지표 실데이터(숫자)", all(v.strip().isdigit() for v in st.values()), st)
        lt = page.locator("#tradeListings").inner_text()
        nt = page.locator("#tradeNegotiations").inner_text()
        pt = page.locator("#tradePartners").inner_text()
        check("V20 Trade 뷰 — 실데이터 기본(테스트 숨김) 또는 빈 상태 안내", ("등록된 호가가 없습니다" in lt) or ("[테스트]" not in lt and "TEST" not in lt), lt[:120])
        check("V21 Trade 뷰 — 협상·KYB 패널 렌더", ("진행 중인 AI 협상이 없습니다" in nt or "TN-" in nt) and ("비어 있습니다" in pt or "TP-" in pt), (nt[:60], pt[:60]))
        check("V22 Trade 뷰 — trade.aidodo.kr 바로가기", page.locator('#view-trade a[href="https://trade.aidodo.kr/"]').count() >= 1)
        shot(page, "live-admin-trade-1440.png")
        page.locator("#tradeIncludeTest").check()
        page.wait_for_timeout(2000)
        lt2 = page.locator("#tradeListings").inner_text()
        check("V23 테스트 토글 → 라이브 테스트 호가 표시", "[테스트]" in lt2 or "TEST" in lt2, lt2[:160])
        shot(page, "live-admin-trade-test-1440.png")
        ctx.close()

        # ══ 6. portal 안내 ══════════════════════════════════════════
        ctx, page = new_ctx()
        page.goto("https://cloud.aidodo.kr/portal/", wait_until="domcontentloaded", timeout=60000)
        page.wait_for_timeout(2000)
        rb = page.locator(".login-rolebox").inner_text() if page.locator(".login-rolebox").count() else ""
        note = page.locator("#ssoStateNote").inner_text() if page.locator("#ssoStateNote").count() else ""
        check("V24 portal 역할 안내(고객사 pp_ 토큰 / 운영자 SSO)", "포털 토큰(pp_)" in rb and "AIDODO 운영자" in rb and "운영자 확인용" in note, (rb[:80], note[:80]))
        shot(page, "live-portal-rolebox-1440.png")
        ctx.close()

        # 390 모바일 — b2b MY · 심플 전환 바
        ctx, page = new_ctx({"width": 390, "height": 844})
        page.goto("https://cloud.aidodo.kr/account/?stay=1", wait_until="domcontentloaded", timeout=60000)
        page.wait_for_timeout(500)
        inject_session(page)
        page.goto("https://cloud.aidodo.kr/account/?site=b2b&stay=1", wait_until="domcontentloaded", timeout=60000)
        page.wait_for_selector("#b2bMy:not([hidden])", timeout=30000)
        page.wait_for_timeout(1800)
        sw = page.evaluate("() => ({sw: document.documentElement.scrollWidth, iw: innerWidth})")
        check("V25 390 ?site=b2b 넘침 0 · 전환 바", sw["sw"] <= sw["iw"] and page.locator("#mySwitchBtn").is_visible(), sw)
        shot(page, "live-b2b-my-simple-390.png")
        ctx.close()

        browser.close()

    # 로그아웃
    try:
        urllib.request.urlopen(urllib.request.Request(base + "/auth/v1/logout", method="POST",
                                headers={"apikey": key, "Authorization": "Bearer " + session["access_token"]}), timeout=20).read()
    except Exception:  # noqa: BLE001
        pass

    res["ok"] = len(res["fail"]) == 0 and len(res["console_errors"]) == 0 and len(res["page_errors"]) == 0
    with open("/workspace/work/kr-ax-cloud/verify_live_p1_result.json", "w", encoding="utf-8") as f:
        json.dump(res, f, ensure_ascii=False, indent=1)
    print("TOTAL", len(res["checks"]), "FAIL", len(res["fail"]), "CONSOLE", len(res["console_errors"]), "PAGEERR", len(res["page_errors"]))
    if res["fail"]:
        print("FAILED:", res["fail"])
    if res["console_errors"]:
        print("CONSOLE:", res["console_errors"][:6])
    if res["page_errors"]:
        print("PAGEERR:", res["page_errors"][:5])
    return 0 if res["ok"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
