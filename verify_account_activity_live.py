#!/usr/bin/env python3
"""cloud.aidodo.kr/account/ 라이브 검증 — 로그인 전/후 · 5탭 · 1440/390 · 넘침 0 · 에러 0.

세션: 저장된 로그인 비밀번호를 쓰지 않고, 관리자(service_role)로 그 계정의 1회용 매직링크를 발급해
      Supabase 액세스 토큰만 받아 브라우저 localStorage(aidodo.sso.session)에 넣는다.
      SSO 쿠키 세션(로그인 기기 목록)은 만들지 않고, 끝나면 그 세션을 로그아웃해 남기지 않는다.
      토큰 값은 화면·파일·로그 어디에도 출력하지 않는다.
"""
import json, os, sys, urllib.parse, urllib.request, urllib.error

os.environ.setdefault("LD_LIBRARY_PATH", "/workspace/.libs/ext/usr/lib/x86_64-linux-gnu")
from playwright.sync_api import sync_playwright

CHROME = "/workspace/tools/chrome-headless-shell-linux64/chrome-headless-shell"
ENV_FILE = "/workspace/work/kamf-places-qa/env.json"
URL = "https://cloud.aidodo.kr/account/?stay=1"
OUT = "/workspace/work/kr-ax-cloud/screenshots/account-activity"
DL = "/workspace/downloads"
EMAIL = "bitcard1@gmail.com"
os.makedirs(OUT, exist_ok=True)
os.makedirs(DL, exist_ok=True)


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

    # verify 는 303 으로 redirect_to 의 fragment(#access_token=…&refresh_token=…)에 세션을 싣는다.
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
        report["checks"].append({"name": name, "ok": bool(cond), "detail": str(detail)[:200]})
        if not cond:
            report["ok"] = False

    seed = """localStorage.setItem('aidodo.sso.session', JSON.stringify({
        access_token: %s, refresh_token: %s, expires_at: Date.now() + 3000 * 1000,
        user: %s
      }));
      localStorage.setItem('aidodo.sso.lang', 'ko');""" % (
        json.dumps(session["access_token"]),
        json.dumps(session.get("refresh_token") or ""),
        json.dumps({"id": user.get("id"), "email": user.get("email")}),
    )

    try:
        with sync_playwright() as p:
            browser = p.chromium.launch(executable_path=CHROME)
            for tag, vp in [("1440", {"width": 1440, "height": 900}), ("390", {"width": 390, "height": 844})]:
                ctx = browser.new_context(viewport=vp, device_scale_factor=1)
                page = ctx.new_page()
                errs, failed = [], []
                page.on("console", lambda m: errs.append(f"{m.type}: {m.text[:160]}") if m.type == "error" else None)
                page.on("pageerror", lambda e: errs.append(f"pageerror: {str(e)[:160]}"))
                page.on("requestfailed", lambda r: failed.append(f"{r.url} {r.failure}"))

                if tag == "1440":
                    # 로그인 전 화면 — 세션 없이
                    page.goto("https://cloud.aidodo.kr/account/", wait_until="domcontentloaded", timeout=60000)
                    page.wait_for_timeout(2500)
                    check("로그인 전: 로그인 폼", page.locator("#authView").is_visible())
                    check("로그인 전: 대시보드 숨김", not page.locator("#dashView").is_visible())
                    check("로그인 전: 콘솔 에러 0", len(errs) == 0, "; ".join(errs[:4]))
                    page.screenshot(path=os.path.join(OUT, "live-logged-out-1440.png"), full_page=False)

                page.add_init_script(seed)
                page.goto(URL, wait_until="domcontentloaded", timeout=60000)
                page.wait_for_selector("#actPanel:not([hidden])", timeout=45000)
                page.wait_for_timeout(4500)

                check(f"{tag}: 로그인 후 대시보드", page.locator("#dashView").is_visible())
                check(f"{tag}: 내 활동 패널", page.locator("#actPanel").is_visible())
                metrics = [page.locator(x).inner_text().strip() for x in ["#actMInq", "#actMActive", "#actMKeys", "#actMNotes", "#actMPayable"]]
                check(f"{tag}: 지표 5개 로드( — 아님)", all(m and m != "—" for m in metrics), metrics)
                check(f"{tag}: 접수 행 표시", page.locator("#actReqRows .row").count() > 0,
                      page.locator("#actReqRows .row").count())

                for key_name in ["geo", "delegation", "records", "settle"]:
                    page.click(f'.act-tabs button[data-act="{key_name}"]')
                    page.wait_for_timeout(500)
                    check(f"{tag}: {key_name} 탭 열림", page.locator(f'[data-act-panel="{key_name}"]').is_visible())
                    if key_name == "delegation":
                        keys = page.locator("#actKeyRows .row").count()
                        acts = page.locator("#actActionRows .row, #actActionRows .empty").count()
                        check(f"{tag}: 위임 키 목록", keys > 0 or page.locator("#actKeyRows .empty").count() == 1, keys)
                        check(f"{tag}: 실행 로그 자리", acts >= 1, acts)
                        page.screenshot(path=os.path.join(OUT, f"live-{tag}-delegation.png"), full_page=True)
                    if key_name == "geo":
                        check(f"{tag}: GEO 바로가기", page.locator('[data-act-panel="geo"] .link-card').count() == 2)
                    if key_name == "settle":
                        check(f"{tag}: 정산 지표", page.locator("#actGross").inner_text().strip() != "—")

                page.click('.act-tabs button[data-act="requests"]')
                page.wait_for_timeout(3200)
                sw = page.evaluate("({s: document.documentElement.scrollWidth, i: window.innerWidth})")
                check(f"{tag}: 가로 넘침 0", sw["s"] <= sw["i"], f'{sw["s"]}>{sw["i"]}')
                check(f"{tag}: 콘솔/페이지 에러 0", len(errs) == 0, "; ".join(errs[:4]))
                check(f"{tag}: 실패 요청 0", len(failed) == 0, "; ".join(failed[:3]))

                # 위젯 딥링크 호환 — 계정 위젯의 '내 공간' 링크(?tab=…)가 그 탭을 연다
                page.goto("https://cloud.aidodo.kr/account/?tab=invoices&stay=1", wait_until="domcontentloaded", timeout=60000)
                page.wait_for_selector("#actPanel:not([hidden])", timeout=45000)
                page.wait_for_timeout(2500)
                check(f"{tag}: 딥링크 ?tab=invoices", page.locator('[data-space-panel="invoices"]').is_visible())
                page.goto(URL, wait_until="domcontentloaded", timeout=60000)
                page.wait_for_selector("#actPanel:not([hidden])", timeout=45000)
                page.wait_for_timeout(2500)

                # 필수 스크린샷 — downloads/ : 새 대시보드가 화면에 꽉 차게(헤더 아래로 스크롤)
                page.evaluate("document.getElementById('actPanel').scrollIntoView({block:'start'})")
                page.wait_for_timeout(400)
                page.evaluate("window.scrollBy(0, -70)")
                page.wait_for_timeout(300)
                page.screenshot(path=os.path.join(DL, f"account-mypage-{tag}.png"), full_page=False)
                page.screenshot(path=os.path.join(OUT, f"live-{tag}-full.png"), full_page=True)
                ctx.close()
            browser.close()
    finally:
        # 발급한 액세스 세션만 로그아웃(전역 로그아웃 아님)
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
