#!/usr/bin/env python3
"""라이브 검증 — cloud.aidodo.kr/account/?site=b2b (B2B 통합 MY) · ?site=bpo (BPO MY) · b2b.aidodo.kr/my/ 통합 데스크.

세션: 저장된 비밀번호를 쓰지 않고 관리자(service_role)로 그 계정의 1회용 매직링크를 발급해
      Supabase 액세스 토큰만 받아 브라우저 localStorage(aidodo.sso.session)에 넣는다.
      SSO 쿠키는 계정 화면에서 /v1/auth/session 으로 잠시 발급해 b2b.aidodo.kr 검증에만 쓰고,
      끝나면 로그아웃한다. 토큰 값은 화면·파일·로그 어디에도 출력하지 않는다.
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

    opener = urllib.request.build_opener(NoRedirect)
    try:
        opener.open(urllib.request.Request(
            base + "/auth/v1/verify?token=" + urllib.parse.quote(link["hashed_token"]) + "&type=magiclink",
            headers={"apikey": key},
        ), timeout=30)
        raise RuntimeError("verify did not redirect")
    except urllib.error.HTTPError as exc:
        loc = exc.headers.get("Location") or ""
    frag = loc.split("#", 1)[1] if "#" in loc else ""
    params = urllib.parse.parse_qs(frag)
    token = (params.get("access_token") or [""])[0]
    refresh = (params.get("refresh_token") or [""])[0]
    if not token:
        raise RuntimeError("no access token in verify redirect")
    return base, key, {"access_token": token, "refresh_token": refresh, "user": {"id": "", "email": EMAIL}}


def main():
    base, key, session = mint_session()
    try:
        req = urllib.request.Request(base + "/auth/v1/user",
                                     headers={"apikey": key, "Authorization": "Bearer " + session["access_token"]})
        with urllib.request.urlopen(req, timeout=20) as r:
            session["user"] = json.loads(r.read())
    except Exception:  # noqa: BLE001
        pass

    res = {"checks": [], "fail": [], "console_errors": [], "page_errors": [], "shots": []}

    def check(name, cond, detail=""):
        res["checks"].append({"name": name, "ok": bool(cond), "detail": str(detail)[:300]})
        if not cond:
            res["fail"].append(name)
        print(("PASS " if cond else "FAIL ") + name + ((" :: " + str(detail)[:200]) if detail and not cond else ""))

    with sync_playwright() as p:
        browser = p.chromium.launch(executable_path=CHROME, args=["--no-sandbox", "--disable-dev-shm-usage"])
        ctx = browser.new_context(viewport={"width": 1440, "height": 900}, device_scale_factor=1)
        page = ctx.new_page()
        page.on("console", lambda m: res["console_errors"].append(m.text[:200]) if m.type == "error" else None)
        page.on("pageerror", lambda e: res["page_errors"].append(str(e)[:200]))

        def inject(lang="ko"):
            js = ("localStorage.setItem('aidodo.sso.session', JSON.stringify({access_token:%s, refresh_token:%s, expires_at: Date.now()+3600*1000, user:%s}));"
                  "localStorage.setItem('aidodo.sso.lang', '%s'); localStorage.removeItem('aidodo.active.role');"
                  % (json.dumps(session["access_token"]), json.dumps(session["refresh_token"]), json.dumps(session["user"]), lang))
            page.evaluate(js)

        def shot(name, full=True):
            path = os.path.join(OUT, name)
            page.screenshot(path=path, full_page=full)
            res["shots"].append(path)

        # ── 0. 계정 화면에 세션 주입 → SSO 쿠키 발급 ─────────────
        page.goto("https://cloud.aidodo.kr/account/?stay=1", wait_until="domcontentloaded", timeout=60000)
        page.wait_for_timeout(500)
        inject("ko")
        page.reload(wait_until="domcontentloaded", timeout=60000)
        page.wait_for_selector("#dashView:not(.hidden)", timeout=30000)
        page.wait_for_timeout(1000)
        sso = page.evaluate("""async () => {
            const s = JSON.parse(localStorage.getItem('aidodo.sso.session') || '{}');
            try {
              const r = await fetch('https://api.aidodo.kr/v1/auth/session', {method:'POST', credentials:'include',
                headers:{'Authorization':'Bearer '+s.access_token,'Content-Type':'application/json',Accept:'application/json'},
                body: JSON.stringify({refresh_token: s.refresh_token, site: 'cloud'})});
              const d = await r.json().catch(()=>({}));
              return {status: r.status, authed: !!d.authenticated};
            } catch(e) { return {status: 0, authed: false, err: String(e)}; }
        }""")
        check("L0 SSO 쿠키 발급(라이브)", sso.get("authed"), sso)

        # ── 1. ?site=b2b B2B 통합 MY (1440 · KO · 로그인) ───────────
        page.goto("https://cloud.aidodo.kr/account/?site=b2b&stay=1", wait_until="domcontentloaded", timeout=60000)
        page.wait_for_selector("#dashView:not(.hidden)", timeout=30000)
        page.wait_for_selector("#b2bMy:not([hidden])", timeout=20000)
        page.wait_for_timeout(2500)
        check("L1 B2B MY 표시 · AX MY 숨김",
              page.locator("#b2bMy").is_visible() and not page.locator("#axMyBody").is_visible() and not page.locator("#tradeMy").is_visible())
        check("L2 탭 3개 · 요약 4카드", page.locator("#bmTabs [data-bmtab]").count() == 3 and page.locator("#bmSummary .km-stat").count() == 4, page.locator("#bmTabs").inner_text())
        ov = page.locator("[data-bm-panel='overview']").inner_text()
        check("L3 통합 현황 — 공급·바이어 두 카드", page.locator("[data-bm-panel='overview'] .bm-sum-card").count() == 2, ov[:200])
        ssum = page.locator("#bmSummary").inner_text()
        check("L4 실데이터 수치(공급 단가표·바이어 RFQ)", page.locator("#bmSummary .km-stat b").nth(0).inner_text() not in ("—", "0") and page.locator("#bmSummary .km-stat b").nth(2).inner_text() not in ("—", "0"), ssum.replace("\n", " | ")[:200])
        check("L5 관리자 미리보기 배지", "관리자 미리보기" in page.locator("#bmRolePill").inner_text(), page.locator("#bmRolePill").inner_text())
        sw = page.evaluate("() => ({sw: document.documentElement.scrollWidth, iw: innerWidth})")
        check("L6 1440 넘침 0", sw["sw"] <= sw["iw"], sw)
        shot("b2b-my-live-1440-overview.png")

        page.locator("#bmTabs [data-bmtab='supply']").click()
        page.wait_for_timeout(600)
        st = page.locator("[data-bm-panel='supply']").inner_text()
        check("L7 공급 탭 — 내 단가표(하한가 포함)·바이어 RFQ", "DEMO-COS-001" in st and "내부" in st and "K-Beauty & Cosmetics" in st, st[:250])
        check("L8 공급 경계 안내", "공급(판매) 경계" in st)
        shot("b2b-my-live-1440-supply.png")
        sw = page.evaluate("() => ({sw: document.documentElement.scrollWidth, iw: innerWidth})")
        check("L9 1440 공급 탭 넘침 0", sw["sw"] <= sw["iw"], sw)

        page.locator("#bmTabs [data-bmtab='buy']").click()
        page.wait_for_timeout(600)
        bt = page.locator("[data-bm-panel='buy']").inner_text()
        check("L10 바이어 탭 — 내 견적 요청·공개 단가 밴드", "내 견적 요청" in bt and "하한가 없음" in bt and "DEMO-COS-001" in bt, bt[:250])
        check("L11 바이어 탭에 공급사 하한가(1.58) 미노출", "1.58" not in bt)
        shot("b2b-my-live-1440-buy.png")
        sw = page.evaluate("() => ({sw: document.documentElement.scrollWidth, iw: innerWidth})")
        check("L12 1440 바이어 탭 넘침 0", sw["sw"] <= sw["iw"], sw)

        # ── 2. ?site=bpo BPO MY (1440) ──────────────────────────────
        page.goto("https://cloud.aidodo.kr/account/?site=bpo&stay=1", wait_until="domcontentloaded", timeout=60000)
        page.wait_for_selector("#bpoMy:not([hidden])", timeout=20000)
        page.wait_for_timeout(1800)
        check("L13 BPO MY 표시 · 다른 MY 숨김", page.locator("#bpoMy").is_visible() and not page.locator("#b2bMy").is_visible() and not page.locator("#axMyBody").is_visible())
        check("L14 탭 3개 · 요약 4카드", page.locator("#bpTabs [data-bptab]").count() == 3 and page.locator("#bpSummary .km-stat").count() == 4)
        wt = page.locator("[data-bp-panel='work']").inner_text()
        check("L15 위탁 업무 현황 탭 렌더", "접수된 BPO 요청" in wt)
        shot("bpo-my-live-1440-work.png")
        page.locator("#bpTabs [data-bptab='tracks']").click()
        page.wait_for_timeout(400)
        tr = page.locator("[data-bp-panel='tracks']").inner_text()
        check("L16 계약 트랙 A·B 안내", "트랙 A" in tr and "트랙 B" in tr and "50:50" in tr and "150만~300만" in tr, tr[:200])
        shot("bpo-my-live-1440-tracks.png")
        page.locator("#bpTabs [data-bptab='settle']").click()
        page.wait_for_timeout(700)
        se = page.locator("[data-bp-panel='settle']").inner_text()
        check("L17 정산·계약 상태 탭(계좌·인보이스)", "정산 계좌" in se and "BPO 인보이스" in se and "계약 상태" in se, se[:200])
        shot("bpo-my-live-1440-settle.png")
        sw = page.evaluate("() => ({sw: document.documentElement.scrollWidth, iw: innerWidth})")
        check("L18 1440 BPO 넘침 0", sw["sw"] <= sw["iw"], sw)

        # ── 3. b2b.aidodo.kr/my/ 통합 데스크 (SSO 쿠키) ─────────────
        page.goto("https://b2b.aidodo.kr/my/", wait_until="domcontentloaded", timeout=60000)
        page.wait_for_timeout(2500)
        body = page.locator("body").inner_text()
        check("L19 b2b /my/ 로그인 상태 — 통합 MY 열림", "내 B2B MY" in body and "로그인이 필요합니다" not in body, body[:200])
        check("L20 /my/ 탭 3개 · 공급·바이어 카드", page.locator(".um-tabs [data-umtab]").count() == 3 and page.locator(".um-side").count() == 2)
        check("L21 /my/ 관리자 미리보기 배지", "관리자 미리보기" in page.locator(".hero").inner_text(), page.locator(".hero").inner_text()[:120])
        sw = page.evaluate("() => ({sw: document.documentElement.scrollWidth, iw: innerWidth})")
        check("L22 /my/ 1440 넘침 0", sw["sw"] <= sw["iw"], sw)
        shot("b2b-desk-live-1440-overview.png")
        page.locator(".um-tabs button[data-umtab='supply']").click()
        page.wait_for_timeout(500)
        check("L23 /my/ 공급 탭 데이터", "DEMO-COS-001" in page.locator(".um-panel").inner_text() and "내부" in page.locator(".um-panel").inner_text())
        shot("b2b-desk-live-1440-supply.png")
        page.locator(".um-tabs button[data-umtab='buy']").click()
        page.wait_for_timeout(500)
        check("L24 /my/ 바이어 탭 데이터(하한가 없음)", "하한가 없음" in page.locator(".um-panel").inner_text() and "1.58" not in page.locator(".um-panel").inner_text())
        shot("b2b-desk-live-1440-buy.png")

        page.goto("https://b2b.aidodo.kr/supplier/", wait_until="domcontentloaded", timeout=60000)
        page.wait_for_timeout(2000)
        check("L25 /supplier/ → 통합 데스크 공급 기본", "내 단가표" in page.locator(".um-panel").inner_text() and page.locator(".um-tabs button[data-umtab='supply'].on").count() == 1)
        page.goto("https://b2b.aidodo.kr/buyer/", wait_until="domcontentloaded", timeout=60000)
        page.wait_for_timeout(2000)
        check("L26 /buyer/ → 통합 데스크 바이어 기본", "내 견적 요청" in page.locator(".um-panel").inner_text() and page.locator(".um-tabs button[data-umtab='buy'].on").count() == 1)

        # ── 4. 390 모바일 (b2b MY · BPO MY · b2b /my/) ─────────────
        m = browser.new_context(viewport={"width": 390, "height": 844}, device_scale_factor=1)
        mp = m.new_page()
        mp.on("console", lambda x: res["console_errors"].append(x.text[:200]) if x.type == "error" else None)
        mp.on("pageerror", lambda e: res["page_errors"].append(str(e)[:200]))
        mp.goto("https://cloud.aidodo.kr/account/", wait_until="domcontentloaded", timeout=60000)
        mp.wait_for_timeout(400)
        mp.evaluate("localStorage.setItem('aidodo.sso.session', JSON.stringify({access_token:%s, refresh_token:%s, expires_at: Date.now()+3600*1000, user:%s})); localStorage.setItem('aidodo.sso.lang','ko');"
                    % (json.dumps(session["access_token"]), json.dumps(session["refresh_token"]), json.dumps(session["user"])))
        # 390 컨텍스트에도 SSO 쿠키 발급(b2b.aidodo.kr /my/ 자동 진입 검증용)
        mp.evaluate("""async () => { const s = JSON.parse(localStorage.getItem('aidodo.sso.session')||'{}');
            try { await fetch('https://api.aidodo.kr/v1/auth/session', {method:'POST', credentials:'include', headers:{'Authorization':'Bearer '+s.access_token,'Content-Type':'application/json',Accept:'application/json'}, body: JSON.stringify({refresh_token: s.refresh_token, site:'cloud'})}); } catch(e) {} }""")
        mp.wait_for_timeout(600)
        for site, tabs, name in [("b2b", ["overview", "supply", "buy"], "bm"), ("bpo", ["work", "tracks", "settle"], "bp")]:
            mp.goto(f"https://cloud.aidodo.kr/account/?site={site}&stay=1", wait_until="domcontentloaded", timeout=60000)
            mp.wait_for_selector(f"#{'b2bMy' if site == 'b2b' else 'bpoMy'}:not([hidden])", timeout=20000)
            mp.wait_for_timeout(1800)
            for tb in tabs:
                mp.locator(f"#{'bmTabs' if site == 'b2b' else 'bpTabs'} [data-{'bm' if site == 'b2b' else 'bp'}tab='{tb}']").click()
                mp.wait_for_timeout(350)
                ovr = mp.evaluate("() => ({sw: document.documentElement.scrollWidth, iw: innerWidth})")
                check(f"L27 390 site={site} {tb} 넘침 0", ovr["sw"] <= ovr["iw"], ovr)
                if tb in ("overview", "supply", "buy", "work", "tracks", "settle") and tb in (tabs[0], tabs[-1]):
                    mp.screenshot(path=os.path.join(OUT, f"{'b2b' if site == 'b2b' else 'bpo'}-my-live-390-{tb}.png"), full_page=True)
                    res["shots"].append(os.path.join(OUT, f"{'b2b' if site == 'b2b' else 'bpo'}-my-live-390-{tb}.png"))
        mp.goto("https://b2b.aidodo.kr/my/", wait_until="domcontentloaded", timeout=60000)
        mp.wait_for_timeout(2200)
        for tb in ["overview", "supply", "buy"]:
            mp.locator(f".um-tabs button[data-umtab='{tb}']").click()
            mp.wait_for_timeout(300)
            ovr = mp.evaluate("() => ({sw: document.documentElement.scrollWidth, iw: innerWidth})")
            check(f"L28 390 b2b /my/ {tb} 넘침 0", ovr["sw"] <= ovr["iw"], ovr)
            if tb == "overview":
                mp.screenshot(path=os.path.join(OUT, "b2b-desk-live-390-overview.png"), full_page=True)
                res["shots"].append(os.path.join(OUT, "b2b-desk-live-390-overview.png"))
        m.close()

        # ── 5. EN (라이브) ─────────────────────────────────────────
        page.goto("https://cloud.aidodo.kr/account/?stay=1", wait_until="domcontentloaded", timeout=60000)
        page.wait_for_timeout(600)
        page.evaluate("localStorage.setItem('aidodo.sso.lang','en')")
        page.goto("https://cloud.aidodo.kr/account/?site=b2b&stay=1", wait_until="domcontentloaded", timeout=60000)
        page.wait_for_selector("#b2bMy:not([hidden])", timeout=20000)
        page.wait_for_timeout(1800)
        tt = page.locator("#bmTabs").inner_text()
        check("L29 EN B2B MY 제목·탭", "My B2B company MY" in page.locator("#b2bMy").inner_text() and "Supply (sell · quote · order)" in tt, tt)
        page.goto("https://cloud.aidodo.kr/account/?site=bpo&stay=1", wait_until="domcontentloaded", timeout=60000)
        page.wait_for_selector("#bpoMy:not([hidden])", timeout=20000)
        page.wait_for_timeout(1500)
        check("L30 EN BPO MY 제목·탭", "My BPO outsourcing centre" in page.locator("#bpoMy").inner_text() and "Outsourced work" in page.locator("#bpTabs").inner_text(), page.locator("#bpTabs").inner_text())
        page.evaluate("localStorage.setItem('aidodo.sso.lang','ko')")

        # ── 6. 위젯 메뉴 (bpo.aidodo.kr · aidodo.kr) ────────────────
        for url, tag in [("https://bpo.aidodo.kr/", "bpo"), ("https://aidodo.kr/", "hub")]:
            page.goto(url, wait_until="domcontentloaded", timeout=60000)
            page.wait_for_timeout(1500)
            btn = page.evaluate("() => { for (const h of document.querySelectorAll('[data-aidodo-account], #aidodoAccount')) { const r=h.shadowRoot; const b=r && r.querySelector('.aw-btn'); if(b){ const x=b.getBoundingClientRect(); return {x:x.x+x.width/2, y:x.y+x.height/2}; } } return null; }")
            if not btn:
                check(f"L31 {tag} 위젯 버튼", False, "no btn")
                continue
            page.mouse.click(btn["x"], btn["y"])
            page.wait_for_timeout(500)
            menu = page.evaluate("() => { const p=document.querySelector('[data-aidodo-account-portal]'); const r=p && p.shadowRoot; const m=r && r.querySelector('.aw-menu'); if(!m||m.hidden) return null; const links=[...m.querySelectorAll('a')].map(a=>({t:a.textContent.trim(), h:a.getAttribute('href')})); const rec=m.getBoundingClientRect(); return {links, r:rec.right, w:innerWidth}; }")
            check(f"L31 {tag} 위젯 서비스 MY 메뉴", menu is not None and any("B2B" in x["t"] and "MY" in x["t"] for x in menu["links"]) and any("BPO MY" in x["t"] for x in menu["links"]) and any("Trade MY" in x["t"] for x in menu["links"]), str(menu)[:300] if menu else "closed")
            if menu:
                bpo_links = [x["h"] for x in menu["links"] if "BPO MY" in x["t"]]
                check(f"L32 {tag} BPO MY 링크 ?site=bpo", any("site=bpo" in (h or "") for h in bpo_links), bpo_links)
                check(f"L33 {tag} 메뉴 뷰포트 안", menu["r"] <= menu["w"] + 1, menu["r"])
                if tag == "hub":
                    page.screenshot(path=os.path.join(OUT, "hub-widget-menu-live-1440.png"))
                    res["shots"].append(os.path.join(OUT, "hub-widget-menu-live-1440.png"))
        # b2b.aidodo.kr 위젯 (내 공간 = B2B 통합 MY)
        page.goto("https://b2b.aidodo.kr/", wait_until="domcontentloaded", timeout=60000)
        page.wait_for_timeout(1500)
        btn = page.evaluate("() => { const h=document.getElementById('aidodoAccount'); const r=h && h.shadowRoot; const b=r && r.querySelector('.aw-btn'); if(!b) return null; const x=b.getBoundingClientRect(); return {x:x.x+x.width/2, y:x.y+x.height/2}; }")
        if btn:
            page.mouse.click(btn["x"], btn["y"])
            page.wait_for_timeout(500)
            menu = page.evaluate("() => { const p=document.querySelector('[data-aidodo-account-portal]'); const r=p && p.shadowRoot; const m=r && r.querySelector('.aw-menu'); if(!m||m.hidden) return null; return {links:[...m.querySelectorAll('a')].map(a=>({t:a.textContent.trim(), h:a.getAttribute('href')})), txt:m.innerText}; }")
            check("L34 b2b 위젯 내 공간 → B2B 통합 MY(?site=b2b)", menu is not None and any("site=b2b" in (x["h"] or "") and "B2B" in x["t"] for x in menu["links"]), str(menu)[:300] if menu else "closed")
        ctx.close()
        browser.close()

    # ── 로그아웃(남기지 않음) ────────────────────────────────────
    try:
        req = urllib.request.Request(base + "/auth/v1/logout", method="POST",
                                     headers={"apikey": key, "Authorization": "Bearer " + session["access_token"]})
        urllib.request.urlopen(req, timeout=20).read()
    except Exception:  # noqa: BLE001
        pass

    res["ok"] = len(res["fail"]) == 0 and len(res["console_errors"]) == 0 and len(res["page_errors"]) == 0
    with open("/workspace/work/kr-ax-cloud/verify_b2b_bpo_live_result.json", "w", encoding="utf-8") as f:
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
