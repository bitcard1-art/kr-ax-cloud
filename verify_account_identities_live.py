#!/usr/bin/env python3
"""cloud.aidodo.kr/account/ '연결된 로그인 수단' — 라이브 검증 (2026-12-19).

세션: 저장된 비밀번호를 쓰지 않고, 관리자(service_role)로 그 계정의 1회용 매직링크를 발급해
      Supabase 액세스 토큰만 받아 브라우저 localStorage(aidodo.sso.session)에 넣는다.
      토큰 값은 화면·파일·로그 어디에도 출력하지 않는다. 끝나면 그 세션만 로그아웃한다.

검사
 1) 로그인 전(1440): 로그인 폼, 패널은 대시보드 안(hidden), 콘솔 에러 0.
 2) 로그인 후(1440·390): #identitiesPanel · 제목 · 4행 · N개 연결됨 — 실제 Supabase GET /auth/v1/user 의
    identities 와 행·이메일 대조, 연결 해제 버튼 수(2개 이상일 때만) · 연결하기(활성·미연결) · 준비 중 표시.
    가로 넘침 0, 콘솔/페이지 에러 0, 스크린샷 downloads/account-linked-identities-live-*.png.
 3) (읽기 성격) Google '연결하기'를 눌러 GET /auth/v1/user/identities/authorize 응답을 확인 —
    {url} 이면 mock Google 로 이동해 sessionStorage 연결 표시 확인(동의하지 않으므로 실제 연결 없음),
    manual_linking_disabled 면 '아직 준비 중' 안내 확인. Gmail 동의 완료·연결 해제는 실제 계정에 하지 않는다.
결과: /workspace/work/kr-ax-cloud/verify_account_identities_live_result.json
"""
import json, os, sys, urllib.parse, urllib.request, urllib.error

os.environ.setdefault("LD_LIBRARY_PATH", "/workspace/.libs/ext/usr/lib/x86_64-linux-gnu")
from playwright.sync_api import sync_playwright

CHROME = "/workspace/tools/chrome-headless-shell-linux64/chrome-headless-shell"
ENV_FILE = "/workspace/work/kamf-places-qa/env.json"
URL = "https://cloud.aidodo.kr/account/?stay=1"
DL = "/workspace/downloads"
RESULT = "/workspace/work/kr-ax-cloud/verify_account_identities_live_result.json"
EMAIL = "bitcard1@gmail.com"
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
    ident = user.get("identities") or []
    provs = [str(i.get("provider", "")).lower() for i in ident]
    emails = {str(i.get("provider", "")).lower(): str((i.get("identity_data") or {}).get("email") or i.get("email") or "")
              for i in ident}
    report = {"checks": [], "ok": True, "live_identities": provs, "live_emails": emails, "link_click": None,
              "shots": []}

    def check(name, cond, detail=""):
        report["checks"].append({"name": name, "ok": bool(cond), "detail": str(detail)[:240]})
        if not cond:
            report["ok"] = False
        print(("PASS " if cond else "FAIL ") + name + (("" if cond else " :: " + str(detail)[:200])))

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

            # ── 1) 로그인 전 1440 ──
            ctx = browser.new_context(viewport={"width": 1440, "height": 900}, device_scale_factor=1)
            page = ctx.new_page()
            errs, perrs = [], []
            page.on("console", lambda m: errs.append(f"{m.type}: {m.text[:160]}") if m.type == "error" else None)
            page.on("pageerror", lambda e: perrs.append(str(e)[:160]))
            page.goto("https://cloud.aidodo.kr/account/?v=" + str(int(__import__("time").time())),
                      wait_until="domcontentloaded", timeout=60000)
            page.wait_for_selector("#authView:not(.hidden)", timeout=20000)
            page.wait_for_timeout(1200)
            check("1 로그인 전: 로그인 폼·대시보드 숨김", page.locator("#authView").is_visible() and not page.locator("#dashView").is_visible())
            check("1 로그인 전: 패널 대시보드 안(숨김 상태)", page.locator("#identitiesPanel").count() == 1 and not page.locator("#identitiesPanel").is_visible())
            check("1 로그인 전: 콘솔·페이지 에러 0", len(errs) == 0 and len(perrs) == 0, "; ".join((errs + perrs)[:4]))
            ctx.close()

            # ── 2) 로그인 후 1440·390 ──
            for tag, vp in (("1440", {"width": 1440, "height": 900}), ("390", {"width": 390, "height": 844})):
                ctx = browser.new_context(viewport=vp, device_scale_factor=1)
                page = ctx.new_page()
                errs, perrs = [], []
                page.on("console", lambda m: errs.append(f"{m.type}: {m.text[:160]}") if m.type == "error" else None)
                page.on("pageerror", lambda e: perrs.append(str(e)[:160]))
                page.add_init_script(seed)
                page.goto(URL, wait_until="domcontentloaded", timeout=60000)
                page.wait_for_selector("#dashView:not(.hidden)", timeout=45000)
                page.wait_for_selector("#linkedList .linked-row", timeout=30000)
                page.wait_for_timeout(1200)

                check(f"2 {tag}: 대시보드·패널 보임", page.locator("#dashView").is_visible() and page.locator("#identitiesPanel").is_visible())
                title = page.locator("#identitiesPanel h3").inner_text().strip()
                check(f"2 {tag}: 제목 '연결된 로그인 수단'", title == "연결된 로그인 수단", title)
                check(f"2 {tag}: 4행(이메일·Google·카카오·네이버)",
                      page.locator("#linkedList .linked-row").count() == 4, page.locator("#linkedList .linked-row").count())
                cnt = page.locator("#linkedCount").inner_text().strip()
                check(f"2 {tag}: 연결 수 = 실 identities {len(provs)}개와 일치", f"{len(provs)}개 연결됨" == cnt, f"{cnt} vs {len(provs)}")
                dom_linked = page.eval_on_selector_all("#linkedList .linked-row[data-identity]",
                                                       "els => els.map(e => e.getAttribute('data-linked-provider'))")
                check(f"2 {tag}: 연결된 제공자 목록 = Supabase identities", sorted(dom_linked) == sorted(provs), f"{dom_linked} vs {provs}")
                for pv in set(provs):
                    if emails.get(pv):
                        row_txt = page.locator(f'[data-linked-provider="{pv}"]').first.inner_text()
                        check(f"2 {tag}: {pv} 행 연결 이메일 표시", "연결됨" in row_txt and emails[pv] in row_txt, row_txt[:80])
                want_unlink = len(provs) if len(provs) > 1 else 0
                check(f"2 {tag}: 연결 해제 버튼 수 = {want_unlink} (2개 이상일 때만)", page.locator("[data-ident-unlink]").count() == want_unlink,
                      page.locator("[data-ident-unlink]").count())
                if "google" not in provs:
                    check(f"2 {tag}: Google 미연결 → '연결하기' 버튼", page.locator('[data-linked-provider="google"] [data-ident-link]').count() == 1)
                for pv in ("kakao", "naver"):
                    if pv not in provs:
                        check(f"2 {tag}: {pv} 미활성 → 준비 중", "준비 중" in page.locator(f'[data-linked-provider="{pv}"]').inner_text()
                              and page.locator(f'[data-linked-provider="{pv}"] button').count() == 0)
                sw = page.evaluate("({s: document.documentElement.scrollWidth, i: window.innerWidth})")
                check(f"2 {tag}: 가로 넘침 0", sw["s"] <= sw["i"], f'{sw["s"]}>{sw["i"]}')
                check(f"2 {tag}: 콘솔·페이지 에러 0", len(errs) == 0 and len(perrs) == 0, "; ".join((errs + perrs)[:4]))
                page.locator("#identitiesPanel").scroll_into_view_if_needed()
                page.wait_for_timeout(450)
                shot = os.path.join(DL, f"account-linked-identities-live-{tag}.png")
                page.screenshot(path=shot)
                report["shots"].append(shot)

                # ── 3) Google '연결하기' — authorize 응답만 확인(동의하지 않음 → 실제 연결 없음) ──
                if tag == "1440" and page.locator('[data-linked-provider="google"] [data-ident-link]').count() == 1:
                    page.route("https://accounts.google.com/**",
                               lambda r: r.fulfill(status=200, content_type="text/html; charset=utf-8",
                                                   body="<html><head><title>MOCK GOOGLE</title></head><body>mock</body></html>"))
                    page.locator('[data-linked-provider="google"] [data-ident-link]').click()
                    page.wait_for_timeout(3500)
                    if page.url.startswith("https://accounts.google.com/"):
                        # authorize 가 200 {url} 을 돌려줘 Google 동의 화면으로 이동함 — 같은 탭에서 계정 페이지로 돌아와 표시 확인
                        page.goto("https://cloud.aidodo.kr/account/?stay=1", wait_until="domcontentloaded", timeout=60000)
                        page.wait_for_selector("#linkedList .linked-row", timeout=30000)
                        pend = page.evaluate("sessionStorage.getItem('aidodo.sso.link')")
                        page.evaluate("sessionStorage.removeItem('aidodo.sso.link')")
                        report["link_click"] = "authorize_ok_redirect"
                        check("3 연결하기: authorize → Google 동의 화면 이동·연결 표시 저장", bool(pend) and "google" in pend, pend)
                    else:
                        msg_vis = page.locator("#linkedMsg").is_visible()
                        msg = page.locator("#linkedMsg").inner_text().strip() if msg_vis else ""
                        report["link_click"] = {"manual_linking_disabled": "준비 중" in msg, "message": msg}
                        check("3 연결하기: 미활성 시 '아직 준비 중' 안내(이동 없음)",
                              msg_vis and "계정 연결 기능이 아직 준비 중입니다" in msg, msg)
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

    print("\nLIVE RESULT:", json.dumps({"ok": report["ok"], "checks": len(report["checks"]),
                                        "fail": [c["name"] for c in report["checks"] if not c["ok"]],
                                        "live_identities": provs, "link_click": report["link_click"]}, ensure_ascii=False))
    open(RESULT, "w", encoding="utf-8").write(json.dumps(report, ensure_ascii=False, indent=1))
    sys.exit(0 if report["ok"] else 1)


if __name__ == "__main__":
    main()
