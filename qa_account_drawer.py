#!/usr/bin/env python3
"""account/ 좌측 ☰ 접힘형 사이드 서랍 로컬 QA (1440×900 · 390×844, API 고정).

검사 (?site=kamf · b2b · bpo · trade · ?all=1 · 비로그인):
  기본 접힘 · 헤더 좌측 로고 옆 ☰ 표시 · 열림/닫힘(✕ · 베일 · ESC) · 서랍 내용(전용 MY 탭 / 통합 MY 5섹션 + 11대 플랫폼) ·
  링크 href · 탭·섹션 이동 · 계정 설정 · 로그아웃 · EN 라벨 · 가로 넘침 0 · 콘솔 에러 0.
"""
import json, os, functools, http.server, socketserver, threading

os.environ.setdefault("LD_LIBRARY_PATH", "/workspace/.libs/ext/usr/lib/x86_64-linux-gnu")
from playwright.sync_api import sync_playwright

ROOT = os.path.dirname(os.path.abspath(__file__))
PORT = 8138
CHROME = "/workspace/tools/chrome-headless-shell-linux64/chrome-headless-shell"
OUT = os.path.join(ROOT, "screenshots", "account-drawer")
os.makedirs(OUT, exist_ok=True)
EMAIL = "qa-drawer@example.com"

ME = {
    "ok": True,
    "user": {"id": "00000000-0000-0000-0000-00000000c2", "email": EMAIL,
             "email_confirmed_at": "2026-12-10T01:00:00Z", "created_at": "2026-12-10T01:00:00Z"},
    "profile": {"name": "김대표", "company": "주식회사 케이알시스", "country": "KR", "phone": "+82 10-1234-5678",
                "preferred_lang": "ko", "created_at": "2026-12-10T01:00:00Z"},
    "roles": ["supplier", "buyer"], "activeRole": "supplier",
    "summary": {"inquiries_total": 0, "by_status": {}, "by_platform": {}}, "inquiries": [],
}
SUPPLIER = {"ok": True, "authenticated": True, "role": "supplier", "preview": False,
            "supplier": {"key": "qa", "name": "QA", "vertical": "cosmetics", "demo": True},
            "offers": [], "rfqs": [], "stats": {"offers": 0, "matchedRfqs": 0, "newRfqs": 0, "pendingQuotes": 0},
            "boundary": {"role": "supplier", "visible": [], "hidden": []}, "generatedAt": "2026-12-19T01:00:00Z"}
BUYER = {"ok": True, "authenticated": True, "role": "buyer", "preview": False, "buyer": {"email": EMAIL},
         "rfqs": [], "publicOffers": [], "samples": [], "shipments": [],
         "stats": {"rfqs": 0, "quoted": 0, "samples": 0, "shipments": 0},
         "boundary": {"role": "buyer", "visible": [], "hidden": []}, "generatedAt": "2026-12-19T01:00:00Z"}

SITES = {
    "kamf": {"my": "#kamfMy", "cfg": "kamf", "tabs": 6, "mod": "km", "pattr": "km", "tab2": "cs", "site": "https://kamf.aidodo.kr/"},
    "b2b": {"my": "#b2bMy", "cfg": "b2b", "tabs": 3, "mod": "bm", "pattr": "bm", "tab2": "supply", "site": "https://b2b.aidodo.kr/"},
    "bpo": {"my": "#bpoMy", "cfg": "bpo", "tabs": 3, "mod": "bp", "pattr": "bp", "tab2": "tracks", "site": "https://bpo.aidodo.kr/"},
    "trade": {"my": "#tradeMy", "cfg": "aidodo", "tabs": 5, "mod": "tm", "pattr": "tm", "tab2": "listings", "site": "https://trade.aidodo.kr/"},
}
PLATFORMS = ["aidodo.kr", "axc.aidodo.kr", "cloud.aidodo.kr", "b2b.aidodo.kr", "bpo.aidodo.kr", "pay.aidodo.kr",
             "kamf.aidodo.kr", "pro.aidodo.kr", "showcase.aidodo.kr", "geo.aidodo.kr", "trade.aidodo.kr"]


class Handler(http.server.SimpleHTTPRequestHandler):
    def log_message(self, *a):
        pass


def serve():
    handler = functools.partial(Handler, directory=ROOT)
    socketserver.ThreadingTCPServer.allow_reuse_address = True
    httpd = socketserver.ThreadingTCPServer(("127.0.0.1", PORT), handler)
    threading.Thread(target=httpd.serve_forever, daemon=True).start()
    return httpd


STATE = """() => {
  const nav = document.getElementById('sideNav');
  const r = nav.getBoundingClientRect();
  const tg = document.getElementById('navToggle');
  const t = tg.getBoundingClientRect();
  const br = document.querySelector('header.top .brand').getBoundingClientRect();
  const hd = document.querySelector('header.top').getBoundingClientRect();
  const veil = document.getElementById('sideVeil');
  return {open: document.body.classList.contains('nav-open'), navX: Math.round(r.x), navW: Math.round(r.width),
          vis: getComputedStyle(nav).visibility, toggleX: Math.round(t.x), toggleW: Math.round(t.width),
          toggleY: Math.round(t.y), brandX: Math.round(br.x), headerW: Math.round(hd.width),
          expanded: tg.getAttribute('aria-expanded'), navAria: nav.getAttribute('aria-hidden'),
          veil: veil ? !veil.hidden : null,
          overflow: document.documentElement.scrollWidth - innerWidth,
          docW: document.documentElement.scrollWidth, innerW: innerWidth,
          title: (document.getElementById('sideTitle') || {}).innerText || '',
          groups: [...nav.querySelectorAll('.side-h')].map(x => x.innerText.replace(/\\s+/g, ' ').trim()),
          btns: [...nav.querySelectorAll('.nav-btn')].map(b => ({t: b.innerText.replace(/\\s+/g, ' ').trim(),
            tab: b.getAttribute('data-side-tab'), act: b.getAttribute('data-side-act'),
            cls: b.className, href: b.getAttribute('href'), target: b.getAttribute('target'), rel: b.getAttribute('rel')}))};
}"""


def main():
    httpd = serve()
    res = {"checks": [], "fail": [], "console_errors": [], "page_errors": []}

    def check(name, cond, detail=""):
        res["checks"].append({"name": name, "ok": bool(cond), "detail": str(detail)[:300]})
        if not cond:
            res["fail"].append(name)
        print(("PASS " if cond else "FAIL ") + name + ((" :: " + str(detail)[:220]) if detail and not cond else ""))

    with sync_playwright() as p:
        browser = p.chromium.launch(executable_path=CHROME, args=["--no-sandbox", "--disable-dev-shm-usage"])

        def new_page(vp=None, site="cloud", lang="ko", authed=True):
            ctx = browser.new_context(viewport=vp or {"width": 1440, "height": 900}, device_scale_factor=1)
            page = ctx.new_page()
            page.on("console", lambda m: res["console_errors"].append(m.text[:200]) if (m.type == "error" and "status of 403" not in m.text and "status of 429" not in m.text) else None)
            page.on("pageerror", lambda e: res["page_errors"].append(str(e)[:200]))

            def mock(path, body, status=200):
                def h(route, request=None, _b=body, _s=status):
                    route.fulfill(status=_s, content_type="application/json", body=json.dumps(_b))
                page.route("**" + path + "*", h)

            mock("/auth/v1/user", {"id": ME["user"]["id"], "email": EMAIL, "app_metadata": {"role": "customer"}})
            mock("/v1/account/config", {"supabaseUrl": "https://gpuqbakwiktozqaidzck.supabase.co",
                                        "supabaseAnonKey": "sb_publishable_qqJ_3RECSH-rzaYL_Nmh9A_0VFYF9-m",
                                        "siteUrl": "https://cloud.aidodo.kr/account/", "site": SITES.get(site, {}).get("cfg", "cloud"),
                                        "roles": [], "roleOptions": []})
            mock("/v1/account/me", ME)
            mock("/v1/account/inquiries", {"ok": True, "authenticated": True, "inquiries": [], "summary": ME["summary"]})
            mock("/v1/showcase/sync", {"ok": True, "entries": {"upserted": [], "deleted": []}, "profile": {"upserted": [], "deleted": []}})
            mock("/v1/account/earnings", {"ok": True, "summary": {}, "readiness": {"account": {"registered": False}, "tax": {"registered": False}}, "events": []})
            mock("/v1/account/invoices", {"ok": True, "invoices": []})
            mock("/v1/account/settlement-accounts", {"ok": True, "count": 0, "accounts": []})
            mock("/v1/account/settlements", {"ok": True, "summary": {}, "settlements": [], "readiness": {"account": {"registered": False}, "tax": {"registered": False}}})
            mock("/v1/account/sessions", {"ok": True, "sessions": []})
            mock("/v1/auth/logout", {"ok": True})
            mock("/v1/geo/audit", {"ok": False, "error": "no_audit"})
            mock("/v1/geo/visibility-check", {"ok": False, "error": "no_vis"})
            mock("/v1/kamf/stores", {"ok": True, "count": 0, "stores": []})
            mock("/v1/delegation/tokens", {"ok": True, "count": 0, "grants": []})
            mock("/v1/delegation/actions", {"ok": True, "count": 0, "actions": []})
            page.route("**/v1/trade/listings*", lambda r, q=None: r.fulfill(status=200, content_type="application/json", body=json.dumps({"ok": True, "items": []})))
            page.route("**/v1/trade/negotiations*", lambda r, q=None: r.fulfill(status=200, content_type="application/json", body=json.dumps({"ok": True, "items": []})))
            page.route("**/v1/desk/b2b/supplier*", lambda r, q=None: r.fulfill(status=200, content_type="application/json", body=json.dumps(SUPPLIER)))
            page.route("**/v1/desk/b2b/buyer*", lambda r, q=None: r.fulfill(status=200, content_type="application/json", body=json.dumps(BUYER)))
            mock("/v1/account/session", {"authenticated": bool(authed), "user": {"isAdmin": False}})
            if authed:
                page.add_init_script(
                    "localStorage.setItem('aidodo.sso.session', JSON.stringify({access_token:'qa-token', refresh_token:'qa-refresh', expires_at: Date.now()+3600*1000, user:{id:'%s', email:'%s'}}));"
                    "localStorage.setItem('aidodo.sso.lang', '%s'); localStorage.removeItem('aidodo.active.role');" % (ME["user"]["id"], EMAIL, lang))
            else:
                page.add_init_script("localStorage.removeItem('aidodo.sso.session'); localStorage.setItem('aidodo.sso.lang', '%s');" % lang)
            return ctx, page

        # ══ A. 전용 MY 4곳 + 통합 MY(?all=1) × 1440/390 ═══════════════════════════
        for vp, tag in [({"width": 1440, "height": 900}, "1440"), ({"width": 390, "height": 844}, "390")]:
            for site, info in SITES.items():
                nm = f"A {tag} {site}"
                ctx, page = new_page(vp, site=site)
                page.goto(f"http://127.0.0.1:{PORT}/account/?site={site}&stay=1", wait_until="domcontentloaded", timeout=60000)
                page.wait_for_selector(f"{info['my']}:not([hidden])", timeout=20000)
                page.wait_for_timeout(1200)
                st = page.evaluate(STATE)
                check(f"{nm} 기본 접힘 · 헤더 ☰ 표시", st["vis"] == "hidden" and not st["open"] and st["expanded"] == "false" and st["navAria"] == "true" and st["toggleW"] >= 36 and st["toggleW"] <= 44, st)
                check(f"{nm} ☰ 로고 왼쪽 · 헤더 안", st["toggleX"] < st["brandX"] and st["toggleX"] >= 0 and st["toggleY"] >= 0, {"tx": st["toggleX"], "bx": st["brandX"], "ty": st["toggleY"]})
                check(f"{nm} 1440/390 가로 넘침 0(닫힘)", st["overflow"] <= 0, st)
                page.screenshot(path=os.path.join(OUT, f"acct-{site}-{tag}-default.png"))
                # 열기
                page.locator("#navToggle").click()
                page.wait_for_timeout(420)
                st = page.evaluate(STATE)
                check(f"{nm} ☰ 클릭 → 서랍 열림(x=0 · 300px · 베일 · aria)", st["open"] and st["navX"] == 0 and 280 <= st["navW"] <= 300 and st["veil"] and st["expanded"] == "true" and st["navAria"] == "false" and st["vis"] == "visible", st)
                check(f"{nm} 가로 넘침 0(열림)", st["overflow"] <= 0, st)
                tabs = [b for b in st["btns"] if b["tab"]]
                check(f"{nm} 전용 MY 탭 {info['tabs']}개", len(tabs) == info["tabs"] and all(b["tab"].startswith("") for b in tabs), [b["t"] for b in tabs])
                acts = [b["act"] for b in st["btns"] if b["act"]]
                check(f"{nm} 이동/계정 항목", acts == ["all", "account", "logout"], acts)
                plats = [b for b in st["btns"] if "plat" in b["cls"]]
                check(f"{nm} 전용 MY 는 11대 플랫폼 목록 없음(심플)", len(plats) == 0, len(plats))
                back = [b for b in st["btns"] if b.get("href") == info["site"]]
                check(f"{nm} 해당 사이트로 돌아가기 href={info['site']}", len(back) == 1 and back[0]["target"] == "_blank" and "rel" in back[0], back)
                check(f"{nm} 그룹 헤딩 3개(이 서비스/이동/계정)", len(st["groups"]) == 3, st["groups"])
                if tag == "1440" and site == "kamf":
                    page.screenshot(path=os.path.join(OUT, f"acct-{site}-{tag}-open.png"))
                if tag == "390" and site == "kamf":
                    page.screenshot(path=os.path.join(OUT, f"acct-{site}-{tag}-open.png"))
                # 닫기: ✕
                page.locator("#navClose").click()
                page.wait_for_timeout(350)
                st = page.evaluate(STATE)
                check(f"{nm} ✕ 닫기", not st["open"] and st["vis"] == "hidden" and not st["veil"] and st["expanded"] == "false", st)
                # 닫기: 베일 바깥 클릭
                page.locator("#navToggle").click()
                page.wait_for_timeout(320)
                page.locator("#sideVeil").click(position={"x": 360 if tag == "390" else 800, "y": 300})
                page.wait_for_timeout(350)
                st = page.evaluate(STATE)
                check(f"{nm} 베일 클릭 닫기", not st["open"] and st["vis"] == "hidden", st)
                # 닫기: ESC
                page.locator("#navToggle").click()
                page.wait_for_timeout(320)
                page.keyboard.press("Escape")
                page.wait_for_timeout(350)
                st = page.evaluate(STATE)
                check(f"{nm} ESC 닫기", not st["open"] and st["vis"] == "hidden" and st["expanded"] == "false", st)
                # 탭 이동: 서랍에서 두 번째 탭 클릭 → 해당 탭 패널 표시 · 서랍 닫힘 · 서랍 활성 탭 동기화
                page.locator("#navToggle").click()
                page.wait_for_timeout(320)
                page.locator(f"#sideNav [data-side-tab='{info['mod']}:{info['tab2']}']").click()
                page.wait_for_timeout(500)
                st = page.evaluate(STATE)
                vis2 = page.evaluate("(a) => { const p = document.querySelector('[data-' + a[0] + '-panel=\"' + a[1] + '\"]'); return !!(p && !p.hidden); }", [info["pattr"], info["tab2"]])
                check(f"{nm} 서랍 탭 클릭 → 패널 전환 · 서랍 닫힘", vis2 and not st["open"], {"vis2": vis2, "open": st["open"]})
                page.locator("#navToggle").click()
                page.wait_for_timeout(300)
                st = page.evaluate(STATE)
                on = [b["tab"] for b in st["btns"] if b["tab"] and "on" in b["cls"]]
                check(f"{nm} 서랍 활성 탭 = {info['tab2']}", len(on) == 1 and on[0].endswith(":" + info["tab2"]), on)
                page.keyboard.press("Escape")
                page.wait_for_timeout(250)
                # 전체 서비스 MY 보기 → 통합 MY · all=1
                page.locator("#navToggle").click()
                page.wait_for_timeout(300)
                page.locator("#sideNav [data-side-act='all']").click()
                page.wait_for_timeout(700)
                st = page.evaluate(STATE)
                axv = page.locator("#axMyBody").is_visible() and "all=1" in page.url and not st["open"]
                check(f"{nm} 전체 서비스 MY 보기 → 통합 MY(?all=1)", axv, {"url": page.url, "open": st["open"]})
                # 통합 MY 서랍: 5섹션 + 11대 플랫폼
                page.locator("#navToggle").click()
                page.wait_for_timeout(350)
                st = page.evaluate(STATE)
                check(f"{nm} 통합 MY 서랍 = 내 MY 5항목 + 11대 플랫폼 + 계정", [b["act"] for b in st["btns"] if b["act"]][:5] == ["inq", "activity", "profile", "settle", "devices"]
                      and len([b for b in st["btns"] if "plat" in b["cls"]]) == 11 and len([b for b in st["btns"] if b.get("tab")]) == 0, [b["t"] for b in st["btns"]][:8])
                hosts = [b["href"].split("//")[-1].rstrip("/") for b in st["btns"] if "plat" in b["cls"]]
                check(f"{nm} 11대 플랫폼 href 정확", hosts == PLATFORMS, hosts)
                page.keyboard.press("Escape")
                page.wait_for_timeout(250)
                ctx.close()

            # ── ?all=1 (일반 진입) ──
            nm = f"A {tag} all"
            ctx, page = new_page(vp)
            page.goto(f"http://127.0.0.1:{PORT}/account/?all=1&stay=1", wait_until="domcontentloaded", timeout=60000)
            page.wait_for_selector("#dashView:not(.hidden)", timeout=20000)
            page.wait_for_timeout(1400)
            st = page.evaluate(STATE)
            check(f"{nm} 기본 접힘 · ☰ 표시 · 넘침 0", st["vis"] == "hidden" and not st["open"] and st["toggleW"] >= 36 and st["overflow"] <= 0, st)
            page.screenshot(path=os.path.join(OUT, f"acct-all-{tag}-default.png"))
            page.locator("#navToggle").click()
            page.wait_for_timeout(420)
            st = page.evaluate(STATE)
            check(f"{nm} 열림 · 5섹션 · 11대 플랫폼 · 계정", st["open"] and st["navX"] == 0 and [b["act"] for b in st["btns"] if b["act"]][:5] == ["inq", "activity", "profile", "settle", "devices"]
                  and len([b for b in st["btns"] if "plat" in b["cls"]]) == 11 and "account" in [b["act"] for b in st["btns"]] and "logout" in [b["act"] for b in st["btns"]], [b["t"] for b in st["btns"]][:8])
            hosts = [b["href"].split("//")[-1].rstrip("/") for b in st["btns"] if "plat" in b["cls"]]
            check(f"{nm} 11대 플랫폼 href 정확", hosts == PLATFORMS, hosts)
            check(f"{nm} 넘침 0(열림)", st["overflow"] <= 0, st)
            page.screenshot(path=os.path.join(OUT, f"acct-all-{tag}-open.png"))
            ctx.close()

        # ══ B. 통합 MY 서랍 5섹션 이동 + 계정 설정 ════════════════════════════════
        ctx, page = new_page()
        page.goto(f"http://127.0.0.1:{PORT}/account/?all=1&stay=1", wait_until="domcontentloaded", timeout=60000)
        page.wait_for_selector("#dashView:not(.hidden)", timeout=20000)
        page.wait_for_timeout(1400)
        for act, sel, attr, val in [("inq", "[data-space-panel='inquiries']", "data-space", "inquiries"),
                                    ("activity", "#actPanel", "", ""),
                                    ("settle", "[data-space-panel='payouts']", "data-space", "payouts"),
                                    ("devices", "[data-space-panel='sessions']", "data-space", "sessions")]:
            page.locator("#navToggle").click()
            page.wait_for_timeout(280)
            page.locator(f"#sideNav [data-side-act='{act}']").click()
            page.wait_for_timeout(800)
            shown = page.evaluate("(s) => { const e = document.querySelector(s); return !!(e && !e.hidden && e.getBoundingClientRect().height > 0); }", sel)
            st = page.evaluate(STATE)
            y = page.evaluate("(s) => Math.round(document.querySelector(s).getBoundingClientRect().top)", sel)
            check(f"B {act} → 섹션 표시 · 스크롤 · 서랍 닫힘", shown and not st["open"] and -40 <= y <= 260, {"shown": shown, "y": y, "open": st["open"]})
        # 프로필
        page.locator("#navToggle").click()
        page.wait_for_timeout(280)
        page.locator("#sideNav [data-side-act='profile']").click()
        page.wait_for_timeout(800)
        y = page.evaluate("() => Math.round(document.getElementById('profilePanel').getBoundingClientRect().top)")
        check("B profile → 프로필 패널 상단으로 스크롤", -40 <= y <= 200, y)
        page.screenshot(path=os.path.join(OUT, "acct-all-profile.png"))
        ctx.close()

        # ══ C. 전용 MY → 계정 설정 → 통합 MY 프로필 · 로그아웃 → 게스트 서랍 ═══════
        ctx, page = new_page(site="bpo")
        page.goto(f"http://127.0.0.1:{PORT}/account/?site=bpo&stay=1", wait_until="domcontentloaded", timeout=60000)
        page.wait_for_selector("#bpoMy:not([hidden])", timeout=20000)
        page.wait_for_timeout(1200)
        page.locator("#navToggle").click()
        page.wait_for_timeout(300)
        page.locator("#sideNav [data-side-act='account']").click()
        page.wait_for_timeout(900)
        ok = page.evaluate("() => ({all: location.search.includes('all=1'), ax: !document.getElementById('axMyBody').hidden, y: Math.round(document.getElementById('profilePanel').getBoundingClientRect().top), open: document.body.classList.contains('nav-open')})")
        check("C 전용 MY → 계정 설정 → 통합 MY 전환 · 프로필 스크롤", ok["all"] and ok["ax"] and -40 <= ok["y"] <= 260 and not ok["open"], ok)
        # 로그아웃
        page.locator("#navToggle").click()
        page.wait_for_timeout(300)
        page.locator("#sideNav [data-side-act='logout']").click()
        page.wait_for_timeout(900)
        guest = page.evaluate("() => ({auth: !document.getElementById('authView').hidden, dash: document.getElementById('dashView').classList.contains('hidden'), open: document.body.classList.contains('nav-open')})")
        check("C 로그아웃 → 로그인 화면 · 서랍 닫힘", guest["auth"] and guest["dash"] and not guest["open"], guest)
        page.locator("#navToggle").click()
        page.wait_for_timeout(350)
        st = page.evaluate(STATE)
        check("C 비로그인 서랍 = 11대 플랫폼 · 안내 문구", len([b for b in st["btns"] if "plat" in b["cls"]]) == 11 and "로그인하면" in page.locator("#sideBody").inner_text(), [b["t"] for b in st["btns"]][:3])
        page.screenshot(path=os.path.join(OUT, "acct-guest-1440-open.png"))
        ctx.close()

        # ══ D. EN 라벨 ════════════════════════════════════════════════════════════
        for site, expect in [("kamf", ["This service menu", "View all services MY →", "Back to the site", "Account", "Account settings", "Sign out"]),
                             ("all", ["My page", "My inquiries", "My activity", "Profile", "Payouts", "Signed-in devices", "11 platforms", "Account settings", "Sign out"])]:
            nm = f"D en {site}"
            ctx, page = new_page(site="kamf" if site == "kamf" else "cloud", lang="en")
            url = f"http://127.0.0.1:{PORT}/account/?site=kamf&stay=1&lang=en" if site == "kamf" else f"http://127.0.0.1:{PORT}/account/?all=1&stay=1&lang=en"
            page.goto(url, wait_until="domcontentloaded", timeout=60000)
            page.wait_for_selector("#dashView:not(.hidden)", timeout=20000)
            page.wait_for_timeout(1300)
            page.locator("#navToggle").click()
            page.wait_for_timeout(400)
            txt = page.locator("#sideNav").inner_text()
            missing = [k for k in expect if k not in txt]
            check(f"{nm} EN 라벨", not missing, {"missing": missing, "txt": txt[:240]})
            # 그룹 헤딩 힌트(i)는 반대 언어 — 라벨 자체는 EN
            page.screenshot(path=os.path.join(OUT, f"acct-{site}-1440-open-en.png"))
            sw = page.evaluate("() => document.documentElement.scrollWidth - innerWidth")
            check(f"{nm} 넘침 0", sw <= 0, sw)
            ctx.close()

        browser.close()

    res["ok"] = len(res["fail"]) == 0 and len(res["console_errors"]) == 0 and len(res["page_errors"]) == 0
    with open(os.path.join(ROOT, "qa_account_drawer_result.json"), "w", encoding="utf-8") as f:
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
