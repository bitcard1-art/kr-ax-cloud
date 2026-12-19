#!/usr/bin/env python3
"""cloud.aidodo.kr/account/?site=trade 라이브 검증 — 대표님 계정(bitcard1@gmail.com) · Trade MY 최우선.

세션: 저장된 비밀번호를 쓰지 않고 service_role 로 그 계정의 1회용 매직링크를 발급해 Supabase 액세스 토큰만 받아
      브라우저 localStorage(aidodo.sso.session)에 넣는다. SSO 쿠키 세션(로그인 기기 목록)은 만들지 않고,
      끝나면 그 세션만 로그아웃한다. 토큰 값은 화면·파일·로그 어디에도 출력하지 않는다.
"""
import json, os, sys, urllib.parse, urllib.request, urllib.error

os.environ.setdefault("LD_LIBRARY_PATH", "/workspace/.libs/ext/usr/lib/x86_64-linux-gnu")
from playwright.sync_api import sync_playwright

CHROME = "/workspace/tools/chrome-headless-shell-linux64/chrome-headless-shell"
ENV_FILE = "/workspace/work/kamf-places-qa/env.json"
OUT = "/workspace/downloads"
EMAIL = "bitcard1@gmail.com"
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
    user = session.get("user") or {}
    report = {"checks": [], "ok": True}

    def check(name, cond, detail=""):
        report["checks"].append({"name": name, "ok": bool(cond), "detail": str(detail)[:300]})
        if not cond:
            report["ok"] = False
        print(("PASS " if cond else "FAIL ") + name + ((" :: " + str(detail)[:200]) if detail and not cond else ""))

    seed = """localStorage.setItem('aidodo.sso.session', JSON.stringify({
        access_token: %s, refresh_token: %s, expires_at: Date.now() + 3000 * 1000,
        user: %s
      }));
      localStorage.setItem('aidodo.sso.lang', 'ko');
      localStorage.removeItem('aidodo.active.role');""" % (
        json.dumps(session["access_token"]),
        json.dumps(session.get("refresh_token") or ""),
        json.dumps({"id": user.get("id"), "email": user.get("email")}),
    )

    try:
        with sync_playwright() as p:
            browser = p.chromium.launch(executable_path=CHROME, args=["--no-sandbox", "--disable-dev-shm-usage"])
            for tag, vp in [("1440", {"width": 1440, "height": 900}), ("390", {"width": 390, "height": 844})]:
                ctx = browser.new_context(viewport=vp, device_scale_factor=1)
                page = ctx.new_page()
                errs, failed = [], []
                page.on("console", lambda m: errs.append(f"{m.type}: {m.text[:160]}") if m.type == "error" else None)
                page.on("pageerror", lambda e: errs.append(f"pageerror: {str(e)[:160]}"))
                page.on("requestfailed", lambda r: failed.append(f"{r.url} {r.failure}"))
                page.add_init_script(seed)
                page.goto("https://cloud.aidodo.kr/account/?site=trade", wait_until="domcontentloaded", timeout=60000)
                page.wait_for_selector("#dashView:not(.hidden)", timeout=45000)
                page.wait_for_timeout(3500)

                check(f"{tag}: Trade MY 표시", page.locator("#tradeMy").is_visible())
                check(f"{tag}: KAMF MY 숨김", not page.locator("#kamfMy").is_visible())
                check(f"{tag}: 관리자 밴드 숨김", not page.locator("#adminBand").is_visible())
                check(f"{tag}: dash-head 숨김", not page.locator(".dash-head").is_visible())
                h1 = page.locator("#tmH1").inner_text().strip() if page.locator("#tmH1").count() else ""
                check(f"{tag}: Trade MY 제목", "Trade" in h1, h1)
                tab_n = page.locator("#tmTabs [data-tmtab]").count()
                check(f"{tag}: 5탭 표시", tab_n == 5 and all(page.locator("#tmTabs [data-tmtab]").nth(i).is_visible() for i in range(5)), tab_n)
                b_top = page.evaluate("() => { const r = document.querySelector('#tradeMy').getBoundingClientRect(); return Math.round(r.y); }")
                check(f"{tag}: Trade MY 최상단(y<220)", b_top < 220, b_top)
                sw = page.evaluate("() => ({s: document.documentElement.scrollWidth, i: innerWidth})")
                check(f"{tag}: 가로 넘침 0", sw["s"] <= sw["i"], sw)
                check(f"{tag}: 콘솔/페이지 에러 0", len(errs) == 0, "; ".join(errs[:4]))
                check(f"{tag}: 실패 요청 0", len(failed) == 0, "; ".join(failed[:3]))
                if tag == "390":
                    page.evaluate("window.scrollTo(0,0)")
                    page.wait_for_timeout(300)
                    page.screenshot(path=os.path.join(OUT, "live-trade-my-fixed-390.png"), full_page=False)
                    page.screenshot(path=os.path.join(OUT, "live-trade-my-fixed-390-full.png"), full_page=True)
                else:
                    page.screenshot(path=os.path.join(OUT, "live-trade-my-fixed-1440.png"), full_page=False)
                ctx.close()

            # trade.aidodo.kr/?my=1 — 비로그인(SSO 쿠키 없음) 이면 통합 계정 로그인으로 안내하는지 확인
            ctx = browser.new_context(viewport={"width": 390, "height": 844}, device_scale_factor=1)
            page = ctx.new_page()
            page.goto("https://trade.aidodo.kr/?my=1", wait_until="domcontentloaded", timeout=60000)
            page.wait_for_timeout(4000)
            url = page.url
            check("trade ?my=1: 비로그인 → cloud account ?site=trade 로그인으로 이동", "cloud.aidodo.kr/account/" in url and "site=trade" in url, url)
            ctx.close()
            browser.close()
    finally:
        try:
            req = urllib.request.Request(
                base + "/auth/v1/logout",
                method="POST",
                headers={"apikey": key, "Authorization": "Bearer " + session["access_token"], "Content-Type": "application/json"},
                data=b"{}",
            )
            urllib.request.urlopen(req, timeout=20).read()
            report["session_revoked"] = True
        except Exception as exc:  # noqa: BLE001
            report["session_revoked"] = f"fail: {type(exc).__name__}"

    print(json.dumps(report, ensure_ascii=False, indent=1))
    sys.exit(0 if report["ok"] else 1)


if __name__ == "__main__":
    main()
