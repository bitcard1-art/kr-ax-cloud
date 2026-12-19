#!/usr/bin/env python3
"""포털 비로그인 진입점(P0-3) · Trade MY 390 배지 넘침 · 로그인 화면 11대 플랫폼 — 라이브 검증.

① cloud.aidodo.kr/portal/ 비로그인(390·1440): ☰·Trade·Trade MY 표시 → 서랍 열림 → 링크 확인 → 넘침 0
   스크린샷 downloads/live-portal-login-390.png · live-portal-login-drawer-390.png · live-portal-login-1440.png
② cloud.aidodo.kr/account/ 비로그인(390·1440 · KO/EN): 11대 플랫폼 · trade.aidodo.kr 나열 · 칩 AIDODO Trade
③ cloud.aidodo.kr/account/?site=trade 로그인(대표님 계정 · 390·1440): Trade MY 입점 탭 2열→1열 · pill 카드 경계 넘침 0
   스크린샷 downloads/live-trade-my-badge-fixed-390.png
세션은 저장 비밀번호 없이 service_role 로 그 계정 1회용 매직링크를 발급해 localStorage 에만 넣고, 끝나면 그 세션만 로그아웃한다.
"""
import json, os, sys, urllib.parse, urllib.request, urllib.error

os.environ.setdefault("LD_LIBRARY_PATH", "/workspace/.libs/ext/usr/lib/x86_64-linux-gnu")
from playwright.sync_api import sync_playwright

CHROME = "/workspace/tools/chrome-headless-shell-linux64/chrome-headless-shell"
ENV_FILE = "/workspace/work/kamf-places-qa/env.json"
OUT = "/workspace/downloads"
EMAIL = "bitcard1@gmail.com"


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
    report = {"checks": [], "ok": True}

    def check(name, cond, detail=""):
        report["checks"].append({"name": name, "ok": bool(cond), "detail": str(detail)[:300]})
        if not cond:
            report["ok"] = False
        print(("PASS " if cond else "FAIL ") + name + ((" :: " + str(detail)[:200]) if detail and not cond else ""))

    with sync_playwright() as p:
        browser = p.chromium.launch(executable_path=CHROME, args=["--no-sandbox", "--disable-dev-shm-usage"])

        # ── ① 포털 로그인 화면(비로그인) ───────────────────────────
        for tag, vp in [("390", {"width": 390, "height": 844}), ("1440", {"width": 1440, "height": 900})]:
            ctx = browser.new_context(viewport=vp, device_scale_factor=1)
            page = ctx.new_page()
            errs, failed = [], []
            page.on("console", lambda m: errs.append(m.text[:160]) if m.type == "error" else None)
            page.on("pageerror", lambda e: errs.append("pageerror: " + str(e)[:160]))
            page.on("requestfailed", lambda r: failed.append(r.url[:120]))
            page.goto("https://cloud.aidodo.kr/portal/", wait_until="domcontentloaded", timeout=60000)
            page.wait_for_selector("#login:not(.hidden)", timeout=30000)
            page.wait_for_timeout(1800)
            check(f"①{tag} 로그인 화면 ☰ · Trade · Trade MY 표시",
                  page.locator("#railOpenLogin").is_visible() and page.locator("#loginTrade").is_visible() and page.locator("#loginTradeMy").is_visible())
            href_ok = (page.locator("#loginTrade").get_attribute("href") == "https://trade.aidodo.kr/"
                       and page.locator("#loginTradeMy").get_attribute("href") == "https://trade.aidodo.kr/?my=1")
            check(f"①{tag} Trade / Trade MY 링크 href", href_ok)
            ov = page.evaluate("() => ({sw: document.documentElement.scrollWidth, iw: innerWidth})")
            check(f"①{tag} 가로 넘침 0", ov["sw"] <= ov["iw"], ov)
            if tag == "390":
                page.screenshot(path=os.path.join(OUT, "live-portal-login-390.png"))
            else:
                page.screenshot(path=os.path.join(OUT, "live-portal-login-1440.png"))
            page.locator("#railOpenLogin").click()
            page.wait_for_timeout(500)
            check(f"①{tag} ☰ 클릭 → 서랍 열림", page.evaluate("() => document.querySelector('#sideNav').classList.contains('open')"))
            vis_views = page.evaluate("() => [...document.querySelectorAll('#sideNav [data-view]')].filter(e => e.offsetParent !== null).length")
            check(f"①{tag} 로그인 전 서랍 고객사 전용 메뉴 숨김", vis_views == 0, vis_views)
            check(f"①{tag} 서랍 Trade / Trade MY 링크 표시",
                  page.locator("#navTradeMy").is_visible() and page.locator("#sideNav a[href='https://trade.aidodo.kr/']").is_visible())
            if tag == "390":
                page.screenshot(path=os.path.join(OUT, "live-portal-login-drawer-390.png"))
                # Trade MY 링크를 실제로 눌러 trade.aidodo.kr 로 이동하는지(비로그인 → 통합 계정 로그인 안내)
                page.locator("#navTradeMy").click()
                page.wait_for_url("**trade.aidodo.kr/**", timeout=30000)
                page.wait_for_timeout(2500)
                check("①390 서랍 Trade MY 클릭 → trade.aidodo.kr 도착", "trade.aidodo.kr" in page.url, page.url)
            check(f"①{tag} 콘솔/페이지 에러 0", len(errs) == 0, "; ".join(errs[:3]))
            ctx.close()

        # ── ② 계정 로그인 화면(비로그인) — 11대 플랫폼 · Trade ────────
        for tag, vp in [("390", {"width": 390, "height": 844}), ("1440", {"width": 1440, "height": 900})]:
            for lang in ("ko", "en"):
                ctx = browser.new_context(viewport=vp, device_scale_factor=1)
                page = ctx.new_page()
                errs = []
                page.on("console", lambda m: errs.append(m.text[:160]) if m.type == "error" else None)
                page.on("pageerror", lambda e: errs.append("pageerror: " + str(e)[:160]))
                page.add_init_script("localStorage.setItem('aidodo.sso.lang','%s');" % lang)
                page.goto("https://cloud.aidodo.kr/account/", wait_until="domcontentloaded", timeout=60000)
                page.wait_for_timeout(3500)
                vis = page.locator("#authView").is_visible()
                h1 = page.locator(".auth-hero h1").inner_text() if vis else ""
                lead = page.locator(".auth-hero .lead").inner_text() if vis else ""
                chips = page.locator("#platformChips .pchip").all_inner_texts()
                check(f"②{tag} {lang} 로그인 화면 표시", vis)
                check(f"②{tag} {lang} 제목 11대/eleven", ("11대 플랫폼" in h1) if lang == "ko" else ("eleven platforms" in h1), h1)
                check(f"②{tag} {lang} 리드에 trade.aidodo.kr", "trade.aidodo.kr" in lead, lead[:80])
                check(f"②{tag} {lang} 칩에 AIDODO Trade · GEO", "AIDODO Trade" in chips and "AIDODO GEO" in chips, chips)
                ov = page.evaluate("() => ({sw: document.documentElement.scrollWidth, iw: innerWidth})")
                check(f"②{tag} {lang} 가로 넘침 0", ov["sw"] <= ov["iw"], ov)
                if lang == "ko":
                    page.screenshot(path=os.path.join(OUT, f"live-account-login-{tag}.png"), full_page=(tag == "390"))
                check(f"②{tag} {lang} pageerror 0", len([e for e in errs if e.startswith("pageerror")]) == 0, errs[:2])
                ctx.close()

        # ── ③ Trade MY 로그인(대표님 계정) ─────────────────────────
        base, key, session = mint_session()
        try:
            req = urllib.request.Request(base + "/auth/v1/user",
                                         headers={"apikey": key, "Authorization": "Bearer " + session["access_token"]})
            try:
                with urllib.request.urlopen(req, timeout=20) as r:
                    session["user"] = json.loads(r.read())
            except Exception:  # noqa: BLE001
                pass
            user = session.get("user") or {}
            seed = """localStorage.setItem('aidodo.sso.session', JSON.stringify({
        access_token: %s, refresh_token: %s, expires_at: Date.now() + 3000 * 1000, user: %s
      }));
      localStorage.setItem('aidodo.sso.lang', 'ko');
      localStorage.removeItem('aidodo.active.role');""" % (
                json.dumps(session["access_token"]), json.dumps(session.get("refresh_token") or ""),
                json.dumps({"id": user.get("id"), "email": user.get("email")}),
            )
            for tag, vp in [("390", {"width": 390, "height": 844}), ("1440", {"width": 1440, "height": 900})]:
                ctx = browser.new_context(viewport=vp, device_scale_factor=1)
                page = ctx.new_page()
                errs, failed = [], []
                page.on("console", lambda m: errs.append(m.text[:160]) if m.type == "error" else None)
                page.on("pageerror", lambda e: errs.append("pageerror: " + str(e)[:160]))
                page.on("requestfailed", lambda r: failed.append(r.url[:120]))
                page.add_init_script(seed)
                page.goto("https://cloud.aidodo.kr/account/?site=trade", wait_until="domcontentloaded", timeout=60000)
                page.wait_for_selector("#dashView:not(.hidden)", timeout=45000)
                page.wait_for_timeout(3500)
                check(f"③{tag} Trade MY 표시", page.locator("#tradeMy").is_visible())
                check(f"③{tag} 입점 탭 활성", page.locator("[data-tm-panel='entry']").is_visible())
                pill = page.evaluate("""() => {
                  const grid = document.querySelector("[data-tm-panel='entry'] .km-grid2");
                  const cards = [...document.querySelectorAll("[data-tm-panel='entry'] .km-card")];
                  const bad = [];
                  cards.forEach((c) => { const cr = c.getBoundingClientRect();
                    c.querySelectorAll('.tm-pill').forEach((p) => { const r = p.getBoundingClientRect();
                      if (r.right > cr.right + 0.5 || r.left < cr.left - 0.5 || p.scrollWidth > p.clientWidth + 1)
                        bad.push({t: p.textContent.slice(0, 30), pr: Math.round(r.right), cr: Math.round(cr.right)});
                    });
                  });
                  return {cols: grid ? getComputedStyle(grid).gridTemplateColumns.split(' ').length : null, bad, pills: document.querySelectorAll("[data-tm-panel='entry'] .tm-pill").length};
                }""")
                if tag == "390":
                    check("③390 입점 2열→1열", pill["cols"] == 1, pill["cols"])
                    check("③390 pill 카드 경계 넘침 0", len(pill["bad"]) == 0, pill["bad"])
                    page.screenshot(path=os.path.join(OUT, "live-trade-my-badge-fixed-390.png"))
                    page.screenshot(path=os.path.join(OUT, "live-trade-my-badge-fixed-390-full.png"), full_page=True)
                ov = page.evaluate("() => ({sw: document.documentElement.scrollWidth, iw: innerWidth})")
                check(f"③{tag} 가로 넘침 0", ov["sw"] <= ov["iw"], ov)
                check(f"③{tag} 콘솔/페이지 에러 0", len(errs) == 0, "; ".join(errs[:3]))
                ctx.close()
        finally:
            try:
                req = urllib.request.Request(
                    base + "/auth/v1/logout", method="POST",
                    headers={"apikey": key, "Authorization": "Bearer " + session["access_token"], "Content-Type": "application/json"},
                    data=b"{}")
                urllib.request.urlopen(req, timeout=20).read()
                report["session_revoked"] = True
            except Exception as exc:  # noqa: BLE001
                report["session_revoked"] = f"fail: {type(exc).__name__}"
        browser.close()

    print(json.dumps(report, ensure_ascii=False, indent=1))
    sys.exit(0 if report["ok"] else 1)


if __name__ == "__main__":
    main()
