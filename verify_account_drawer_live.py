#!/usr/bin/env python3
"""account/ 좌측 ☰ 접힘형 사이드 서랍 — 라이브 검증 (1440×900 · 390×844).

세션: 관리자(service_role)로 1회용 매직링크를 발급해 받은 Supabase 액세스 토큰만 브라우저 localStorage 에 넣는다(값 비출력, 끝나면 로그아웃).
검사: ?site=kamf · b2b · bpo · trade · ?all=1 × 1440/390 — ☰ 표시 · 기본 접힘 · 열림 · 닫기(✕·베일·ESC) ·
      서랍 내용(전용 MY 탭 / 통합 MY 5섹션 + 11대 플랫폼) · 탭/섹션 이동 · 전체 서비스 MY 보기 · KO/EN · 가로 넘침 0 · 콘솔/페이지 에러 0.
스크린샷: /workspace/downloads/account-drawer-*.png
"""
import json, os, urllib.parse, urllib.request, urllib.error

os.environ.setdefault("LD_LIBRARY_PATH", "/workspace/.libs/ext/usr/lib/x86_64-linux-gnu")
from playwright.sync_api import sync_playwright

CHROME = "/workspace/tools/chrome-headless-shell-linux64/chrome-headless-shell"
ENV_FILE = "/workspace/work/kamf-places-qa/env.json"
EMAIL = "bitcard1@gmail.com"
BASE = "https://cloud.aidodo.kr/account/"
OUT = "/workspace/downloads"
V = "9ea53c6"
os.makedirs(OUT, exist_ok=True)

SITES = {
    "kamf": {"my": "#kamfMy", "tabs": 6, "mod": "km", "pattr": "km", "tab2": "cs", "site": "https://kamf.aidodo.kr/"},
    "b2b": {"my": "#b2bMy", "tabs": 3, "mod": "bm", "pattr": "bm", "tab2": "supply", "site": "https://b2b.aidodo.kr/"},
    "bpo": {"my": "#bpoMy", "tabs": 3, "mod": "bp", "pattr": "bp", "tab2": "tracks", "site": "https://bpo.aidodo.kr/"},
    "trade": {"my": "#tradeMy", "tabs": 5, "mod": "tm", "pattr": "tm", "tab2": "listings", "site": "https://trade.aidodo.kr/"},
}
PLATFORMS = ["aidodo.kr", "axc.aidodo.kr", "cloud.aidodo.kr", "b2b.aidodo.kr", "bpo.aidodo.kr", "pay.aidodo.kr",
             "kamf.aidodo.kr", "pro.aidodo.kr", "showcase.aidodo.kr", "geo.aidodo.kr", "trade.aidodo.kr"]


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


STATE = """() => {
  const nav = document.getElementById('sideNav');
  const r = nav.getBoundingClientRect();
  const tg = document.getElementById('navToggle');
  const t = tg.getBoundingClientRect();
  const br = document.querySelector('header.top .brand').getBoundingClientRect();
  const veil = document.getElementById('sideVeil');
  return {open: document.body.classList.contains('nav-open'), navX: Math.round(r.x), navW: Math.round(r.width),
          vis: getComputedStyle(nav).visibility, toggleX: Math.round(t.x), toggleW: Math.round(t.width),
          toggleY: Math.round(t.y), brandX: Math.round(br.x), expanded: tg.getAttribute('aria-expanded'),
          navAria: nav.getAttribute('aria-hidden'), veil: veil ? !veil.hidden : null,
          overflow: document.documentElement.scrollWidth - innerWidth,
          title: (document.getElementById('sideTitle') || {}).innerText || '',
          groups: [...nav.querySelectorAll('.side-h')].map(x => x.innerText.replace(/\\s+/g, ' ').trim()),
          btns: [...nav.querySelectorAll('.nav-btn')].map(b => ({t: b.innerText.replace(/\\s+/g, ' ').trim(),
            tab: b.getAttribute('data-side-tab'), act: b.getAttribute('data-side-act'),
            cls: b.className, href: b.getAttribute('href'), target: b.getAttribute('target'), rel: b.getAttribute('rel')}))};
}"""


def main():
    base, key, session = mint_session()
    res = {"checks": [], "fail": [], "console_errors": [], "page_errors": [], "bad_requests": [], "shots": []}

    def check(name, cond, detail=""):
        res["checks"].append({"name": name, "ok": bool(cond), "detail": str(detail)[:300]})
        if not cond:
            res["fail"].append(name)
        print(("PASS " if cond else "FAIL ") + name + ((" :: " + str(detail)[:220]) if detail and not cond else ""))

    def shot(page, name, full=False):
        path = os.path.join(OUT, name)
        page.screenshot(path=path, full_page=full)
        res["shots"].append(path)

    with sync_playwright() as p:
        browser = p.chromium.launch(executable_path=CHROME, args=["--no-sandbox", "--disable-dev-shm-usage"])
        ctx = browser.new_context(viewport={"width": 1440, "height": 900}, device_scale_factor=1, locale="ko-KR")
        page = ctx.new_page()
        teardown = [False]  # 로그아웃 정리 단계 — 끊긴 세션으로 이미 떠 있던 요청의 401/403 은 제외
        page.on("console", lambda m: res["console_errors"].append(m.text[:200]) if (not teardown[0] and m.type == "error" and "status of 401" not in m.text and "ERR_FAILED" not in m.text) else None)
        page.on("pageerror", lambda e: res["page_errors"].append(str(e)[:200]))
        page.on("response", lambda r: res["bad_requests"].append([r.status, r.url[:140]]) if (not teardown[0] and r.status >= 400) else None)

        page.goto(BASE + "?stay=1", wait_until="domcontentloaded", timeout=60000)
        page.wait_for_timeout(600)
        js = ("localStorage.setItem('aidodo.sso.session', JSON.stringify({access_token:%s, refresh_token:%s, expires_at: Date.now()+3600*1000, user:%s}));"
              "localStorage.setItem('aidodo.sso.lang', 'ko'); localStorage.removeItem('aidodo.active.role');"
              % (json.dumps(session["access_token"]), json.dumps(session["refresh_token"]), json.dumps(session["user"])))
        page.evaluate(js)
        page.reload(wait_until="domcontentloaded", timeout=60000)
        page.wait_for_selector("#dashView:not(.hidden)", timeout=30000)
        page.wait_for_timeout(1200)
        sso = page.evaluate("""async () => { const s = JSON.parse(localStorage.getItem('aidodo.sso.session')||'{}');
            try { const r = await fetch('https://api.aidodo.kr/v1/auth/session', {method:'POST', credentials:'include',
              headers:{'Authorization':'Bearer '+s.access_token,'Content-Type':'application/json',Accept:'application/json'},
              body: JSON.stringify({refresh_token: s.refresh_token, site:'cloud'})});
              const d = await r.json().catch(()=>({})); return {status:r.status, authed: !!d.authenticated}; } catch(e) { return {status:0, authed:false}; } }""")
        check("V0 로그인 세션 · SSO 쿠키", sso.get("authed"), sso)

        # ══ A. ?site=kamf · b2b · bpo · trade × 1440/390 ══════════════════════════
        for vp, tag in [({"width": 1440, "height": 900}, "1440"), ({"width": 390, "height": 844}, "390")]:
            page.set_viewport_size(vp)
            for site, info in SITES.items():
                nm = f"A {tag} {site}"
                page.goto(f"{BASE}?site={site}&stay=1&v={V}", wait_until="domcontentloaded", timeout=60000)
                page.wait_for_selector("#dashView:not(.hidden)", timeout=30000)
                try:
                    page.wait_for_selector(f"{info['my']}:not([hidden])", timeout=20000)
                except Exception:  # noqa: BLE001
                    pass
                page.wait_for_timeout(1900)
                st = page.evaluate(STATE)
                check(f"{nm} 기본 접힘 · 헤더 ☰", st["vis"] == "hidden" and not st["open"] and st["expanded"] == "false" and st["navAria"] == "true" and 36 <= st["toggleW"] <= 44, st)
                check(f"{nm} ☰ 로고 왼쪽 · 헤더 안", 0 <= st["toggleX"] < st["brandX"] and st["toggleY"] >= 0, {"tx": st["toggleX"], "bx": st["brandX"]})
                check(f"{nm} 넘침 0(닫힘)", st["overflow"] <= 0, st)
                shot(page, f"account-drawer-{site}-{tag}-default.png")
                page.locator("#navToggle").click()
                page.wait_for_timeout(450)
                st = page.evaluate(STATE)
                check(f"{nm} ☰ 클릭 → 서랍 열림", st["open"] and st["navX"] == 0 and 280 <= st["navW"] <= 300 and st["veil"] and st["expanded"] == "true" and st["navAria"] == "false" and st["vis"] == "visible", st)
                check(f"{nm} 넘침 0(열림)", st["overflow"] <= 0, st)
                tabs = [b for b in st["btns"] if b["tab"]]
                acts = [b["act"] for b in st["btns"] if b["act"]]
                plats = [b for b in st["btns"] if "plat" in b["cls"]]
                back = [b for b in st["btns"] if b.get("href") == info["site"]]
                check(f"{nm} 전용 MY 탭 {info['tabs']}개 · 11대 플랫폼 목록 없음(심플)", len(tabs) == info["tabs"] and len(plats) == 0, [b["t"] for b in tabs])
                check(f"{nm} 이동/계정 항목 (전체 서비스 MY · 사이트 · 계정 설정 · 로그아웃)", acts == ["all", "account", "logout"], acts)
                check(f"{nm} 해당 사이트로 돌아가기 → {info['site']}", len(back) == 1 and back[0]["target"] == "_blank" and "rel" in back[0], back)
                check(f"{nm} 그룹 헤딩 3개", len(st["groups"]) == 3, st["groups"])
                shot(page, f"account-drawer-{site}-{tag}-open.png")
                # 닫기 3경로
                page.locator("#navClose").click()
                page.wait_for_timeout(380)
                st = page.evaluate(STATE)
                check(f"{nm} ✕ 닫기", not st["open"] and st["vis"] == "hidden" and not st["veil"], st)
                page.locator("#navToggle").click()
                page.wait_for_timeout(340)
                page.locator("#sideVeil").click(position={"x": vp["width"] - 24, "y": 220})
                page.wait_for_timeout(380)
                st = page.evaluate(STATE)
                check(f"{nm} 베일 바깥 클릭 닫기", not st["open"] and st["vis"] == "hidden", st)
                page.locator("#navToggle").click()
                page.wait_for_timeout(340)
                page.keyboard.press("Escape")
                page.wait_for_timeout(380)
                st = page.evaluate(STATE)
                check(f"{nm} ESC 닫기", not st["open"] and st["vis"] == "hidden" and st["expanded"] == "false", st)
                # 서랍 탭 이동
                page.locator("#navToggle").click()
                page.wait_for_timeout(340)
                page.locator(f"#sideNav [data-side-tab='{info['mod']}:{info['tab2']}']").click()
                page.wait_for_timeout(700)
                st = page.evaluate(STATE)
                vis2 = page.evaluate("(a) => { const e = document.querySelector('[data-' + a[0] + '-panel=\"' + a[1] + '\"]'); return !!(e && !e.hidden); }", [info["pattr"], info["tab2"]])
                check(f"{nm} 서랍 탭 클릭 → 패널 전환 · 서랍 닫힘", vis2 and not st["open"], {"vis2": vis2, "open": st["open"]})
                page.locator("#navToggle").click()
                page.wait_for_timeout(340)
                st = page.evaluate(STATE)
                on = [b["tab"] for b in st["btns"] if b["tab"] and "on" in b["cls"]]
                check(f"{nm} 서랍 활성 탭 = {info['tab2']}", len(on) == 1 and on[0].endswith(":" + info["tab2"]), on)
                # 전체 서비스 MY 보기 → 통합 MY
                page.locator("#sideNav [data-side-act='all']").click()
                page.wait_for_timeout(900)
                st = page.evaluate(STATE)
                ok = page.locator("#axMyBody").is_visible() and "all=1" in page.url and not st["open"]
                check(f"{nm} 전체 서비스 MY 보기 → 통합 MY(?all=1)", ok, {"url": page.url, "open": st["open"]})
                page.locator("#navToggle").click()
                page.wait_for_timeout(420)
                st = page.evaluate(STATE)
                hosts = [(b["href"] or "").split("//")[-1].rstrip("/") for b in st["btns"] if "plat" in b["cls"]]
                check(f"{nm} 통합 MY 서랍 5섹션 + 11대 플랫폼", [b["act"] for b in st["btns"] if b["act"]][:5] == ["inq", "activity", "profile", "settle", "devices"] and hosts == PLATFORMS, hosts)
                if site == "kamf":
                    shot(page, f"account-drawer-all-{tag}-open.png")
                page.keyboard.press("Escape")
                page.wait_for_timeout(250)
                check(f"{nm} 복귀 후 넘침 0", page.evaluate("() => document.documentElement.scrollWidth - innerWidth") <= 0)

        # ══ B. ?all=1 (일반 진입) ══════════════════════════════════════════════════
        for vp, tag in [({"width": 1440, "height": 900}, "1440"), ({"width": 390, "height": 844}, "390")]:
            page.set_viewport_size(vp)
            nm = f"B {tag} all"
            page.goto(f"{BASE}?all=1&stay=1&v={V}", wait_until="domcontentloaded", timeout=60000)
            page.wait_for_selector("#dashView:not(.hidden)", timeout=30000)
            page.wait_for_timeout(1900)
            st = page.evaluate(STATE)
            check(f"{nm} 기본 접힘 · ☰ · 넘침 0", st["vis"] == "hidden" and not st["open"] and 36 <= st["toggleW"] <= 44 and st["overflow"] <= 0, st)
            shot(page, f"account-drawer-all-{tag}-default.png")
            page.locator("#navToggle").click()
            page.wait_for_timeout(450)
            st = page.evaluate(STATE)
            hosts = [(b["href"] or "").split("//")[-1].rstrip("/") for b in st["btns"] if "plat" in b["cls"]]
            acts = [b["act"] for b in st["btns"] if b["act"]]
            check(f"{nm} 열림 · 내 MY 5섹션 · 11대 플랫폼 · 계정/로그아웃", st["open"] and st["navX"] == 0 and acts[:5] == ["inq", "activity", "profile", "settle", "devices"] and hosts == PLATFORMS and acts[5:] == ["account", "logout"], acts)
            check(f"{nm} 넘침 0(열림)", st["overflow"] <= 0, st)
            shot(page, f"account-drawer-all-{tag}-open.png")
            # 섹션 이동: 로그인 기기 → sessions 패널
            page.locator("#sideNav [data-side-act='devices']").click()
            page.wait_for_timeout(1200)
            shown = page.evaluate("() => { const e = document.querySelector('[data-space-panel=\"sessions\"]'); return !!(e && !e.hidden); }")
            y = page.evaluate("() => Math.round(document.getElementById('space').getBoundingClientRect().top)")
            st = page.evaluate(STATE)
            check(f"{nm} '로그인 기기' → sessions 패널 · 스크롤 · 서랍 닫힘", shown and not st["open"] and -60 <= y <= 300, {"shown": shown, "y": y, "open": st["open"]})
            # 섹션 이동: 프로필
            page.locator("#navToggle").click()
            page.wait_for_timeout(340)
            page.locator("#sideNav [data-side-act='profile']").click()
            page.wait_for_timeout(900)
            y = page.evaluate("() => Math.round(document.getElementById('profilePanel').getBoundingClientRect().top)")
            check(f"{nm} '프로필' → 프로필 패널 상단 스크롤", -60 <= y <= 240, y)

        # ══ C. EN 라벨 ═════════════════════════════════════════════════════════════
        page.set_viewport_size({"width": 1440, "height": 900})
        page.goto(f"{BASE}?site=kamf&stay=1&lang=en&v={V}", wait_until="domcontentloaded", timeout=60000)
        page.wait_for_selector("#dashView:not(.hidden)", timeout=30000)
        page.wait_for_timeout(1900)
        page.locator("#navToggle").click()
        page.wait_for_timeout(450)
        txt = page.locator("#sideNav").inner_text()
        need = ["My page", "This service menu", "View all services MY →", "Back to the site", "Account settings", "Sign out"]
        missing = [k for k in need if k not in txt]
        check("C EN 라벨 (?site=kamf&lang=en)", not missing, {"missing": missing, "txt": txt[:200]})
        shot(page, "account-drawer-kamf-1440-open-en.png")
        page.keyboard.press("Escape")
        page.wait_for_timeout(250)
        # 언어 되돌리기
        page.goto(f"{BASE}?stay=1&lang=ko", wait_until="domcontentloaded", timeout=60000)
        page.wait_for_timeout(900)

        # 끝나면 로그아웃(매직링크 세션 정리) — 정리 단계의 끊긴 세션 요청은 계산하지 않는다
        teardown[0] = True
        try:
            page.locator("#logoutBtn").click()
            page.wait_for_timeout(1200)
            res["logged_out"] = page.locator("#authView").is_visible()
        except Exception:  # noqa: BLE001
            pass
        ctx.close()
        browser.close()

    res["ok"] = len(res["fail"]) == 0 and len(res["console_errors"]) == 0 and len(res["page_errors"]) == 0
    with open("/workspace/work/kr-ax-cloud/verify_account_drawer_live_result.json", "w", encoding="utf-8") as f:
        json.dump(res, f, ensure_ascii=False, indent=1)
    print("TOTAL", len(res["checks"]), "FAIL", len(res["fail"]), "CONSOLE", len(res["console_errors"]), "PAGEERR", len(res["page_errors"]), "BADREQ", len(res["bad_requests"]))
    if res["fail"]:
        print("FAILED:", res["fail"])
    if res["console_errors"]:
        print("CONSOLE:", res["console_errors"][:5])
    if res["page_errors"]:
        print("PAGEERR:", res["page_errors"][:5])
    if res["bad_requests"]:
        print("BADREQ:", res["bad_requests"][:8])
    return 0 if res["ok"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
