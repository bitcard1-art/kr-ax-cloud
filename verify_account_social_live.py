#!/usr/bin/env python3
"""account/ 간편 로그인(Google · 카카오 · 네이버) — 라이브 검증 (2026-12-19).

검사
 1) 데스크톱(1440×900)·모바일(390×844): 버튼 3종 배치, 가로 넘침 0, 콘솔·페이지 에러 0, 스크린샷 저장.
 2) auth/v1/settings 실측(google·kakao)과 버튼 data-ready 일치 — 미연결 제공자는 클릭 시
    깨진 OAuth 화면으로 가지 않고 "아직 연동 설정 중입니다…" 안내만 뜬다(URL 그대로).
 3) 회원가입 탭에서도 보이고, 비밀번호 재설정 탭에서는 숨김.
 4) 5개국어(ko·en·ja·vi·zh) 문구·안내·가로 넘침.
 5) (모의) OAuth 암시적 콜백(#access_token, type 없음) → afterAuth → /v1/auth/session(SSO) → ?redirect= 이동.
 6) (모의) 동의 취소 콜백(#error=access_denied) → 로그인 화면 + 안내.

스크린샷: /workspace/downloads/account-social-1440.png, account-social-390.png 등
결과: /workspace/work/kr-ax-cloud/verify_account_social_live_result.json
"""
import os, sys, json, time, urllib.request

os.environ.setdefault("LD_LIBRARY_PATH", "/workspace/.libs/ext/usr/lib/x86_64-linux-gnu")
from playwright.sync_api import sync_playwright

CHROME = "/workspace/tools/chrome-headless-shell-linux64/chrome-headless-shell"
BASE = "https://cloud.aidodo.kr/account/"
URL = BASE + "?site=kamf"
OUT = "/workspace/downloads"
RESULT = "/workspace/work/kr-ax-cloud/verify_account_social_live_result.json"

res = {"checks": [], "fail": [], "console_errors": [], "page_errors": [], "shots": [], "settings": None}


def check(name, cond, detail=""):
    res["checks"].append({"name": name, "ok": bool(cond), "detail": str(detail)[:300]})
    if not cond:
        res["fail"].append(name)
    print(("PASS " if cond else "FAIL ") + name + (("" if cond else " :: " + str(detail)[:200])))


def get_settings():
    html = urllib.request.urlopen(URL, timeout=30).read().decode("utf-8", "ignore")
    import re
    key = re.search(r"sb_publishable_[A-Za-z0-9_-]+", html)
    key = key.group(0) if key else "sb_publishable_qqJ_3RECSH-rzaYL_Nmh9A_0VFYF9-m"
    req = urllib.request.Request("https://gpuqbakwiktozqaidzck.supabase.co/auth/v1/settings",
                                 headers={"apikey": key, "Accept": "application/json"})
    data = json.loads(urllib.request.urlopen(req, timeout=30).read().decode("utf-8"))
    return {k: bool((data.get("external") or {}).get(k)) for k in ("google", "kakao", "naver", "email")}


def main():
    res["settings"] = get_settings()
    print("settings:", res["settings"])
    expect_ready = {p: "1" if res["settings"].get(p) else "0" for p in ("google", "kakao", "naver")}

    with sync_playwright() as p:
        browser = p.chromium.launch(executable_path=CHROME, args=["--no-sandbox", "--disable-dev-shm-usage"])

        # ── 1) 데스크톱 1440×900
        ctx = browser.new_context(viewport={"width": 1440, "height": 900}, locale="ko-KR")
        page = ctx.new_page()
        errs, perrs = [], []
        page.on("console", lambda m: errs.append(m.text[:200]) if m.type == "error" else None)
        page.on("pageerror", lambda e: perrs.append(str(e)[:200]))
        got_settings = []
        page.on("response", lambda r: got_settings.append(r.url) if "/auth/v1/settings" in r.url else None)
        page.goto(URL + "&v=" + str(int(time.time())), wait_until="domcontentloaded", timeout=60000)
        page.wait_for_selector("#authView:not(.hidden)", timeout=20000)
        for _ in range(50):
            if got_settings: break
            page.wait_for_timeout(200)
        check("auth/v1/settings 응답 수신", bool(got_settings), got_settings)
        page.wait_for_timeout(700)
        check("1440: 버튼 3종 보임", page.is_visible("#socialAuth") and page.locator("#socialAuth button[data-provider]").count() == 3)
        labels = page.eval_on_selector_all("#socialAuth .sbtn-label", "els => els.map(e => e.textContent.trim())")
        check("1440: 버튼 문구", labels == ["Google로 계속하기", "카카오로 계속하기", "네이버로 계속하기"], labels)
        ready = dict(x.split("=") for x in page.eval_on_selector_all("#socialAuth button[data-provider]", "els => els.map(e => e.dataset.provider + '=' + e.dataset.ready)"))
        check("1440: data-ready = auth/v1/settings 실측", ready == expect_ready, f"{ready} vs {expect_ready}")
        ov = page.evaluate("document.documentElement.scrollWidth - window.innerWidth")
        check("1440: 가로 넘침 0", ov <= 0, ov)
        boxes = page.eval_on_selector_all("#socialAuth .sbtn", "els => els.map(e => {const r=e.getBoundingClientRect(); return [Math.round(r.left), Math.round(r.top), Math.round(r.width), Math.round(r.height)]})")
        check("1440: 버튼 폭 동일·세로 배치", len({b[2] for b in boxes}) == 1 and boxes[0][1] < boxes[1][1] < boxes[2][1], boxes)
        page.screenshot(path=f"{OUT}/account-social-1440.png")
        res["shots"].append(f"{OUT}/account-social-1440.png")

        # 미연결 클릭 → 안내 (연결된 제공자는 실제 OAuth 로 넘어가므로 미연결 제공자만 클릭 검사)
        for prov, name in (("google", "Google"), ("kakao", "Kakao"), ("naver", "Naver")):
            if ready.get(prov) == "0":
                page.click(f'#socialAuth button[data-provider="{prov}"]')
                page.wait_for_timeout(400)
                ok = page.is_visible("#socialNote") and "아직 연동 설정 중입니다" in page.inner_text("#socialNote") and page.url.startswith(URL)
                check(f"1440: {name} 미연결 클릭 → 안내·이동 없음", ok, page.inner_text("#socialNote") if page.is_visible("#socialNote") else "hidden")
        page.screenshot(path=f"{OUT}/account-social-1440-note.png")
        res["shots"].append(f"{OUT}/account-social-1440-note.png")

        page.click('.tabs button[data-tab="signup"]')
        page.wait_for_timeout(300)
        check("회원가입 탭: 소셜 영역 보임·안내 초기화", page.is_visible("#socialAuth") and not page.is_visible("#socialNote"))
        page.click('.tabs button[data-tab="reset"]')
        page.wait_for_timeout(250)
        check("재설정 탭: 소셜 영역 숨김", not page.is_visible("#socialAuth"))
        page.click('.tabs button[data-tab="login"]')
        page.wait_for_timeout(200)

        exp = {
            "en": ["Or continue with", "Continue with Google", "Continue with Kakao", "Continue with Naver"],
            "ja": ["またはソーシャルログイン", "Google で続ける", "Kakao で続ける", "Naver で続ける"],
            "vi": ["Hoặc tiếp tục với", "Tiếp tục với Google", "Tiếp tục với Kakao", "Tiếp tục với Naver"],
            "zh": ["或使用快捷登录", "使用 Google 继续", "使用 Kakao 继续", "使用 Naver 继续"],
        }
        opts = page.eval_on_selector_all("#langSelect option", "els => els.map(e => e.value)")
        check("언어 선택 5종(ko·en·ja·vi·zh)", opts == ["ko", "en", "ja", "vi", "zh"], opts)
        for lg, want in exp.items():
            page.select_option("#langSelect", lg)
            page.wait_for_timeout(200)
            got = [page.inner_text("#socialAuth .social-div span")] + page.eval_on_selector_all("#socialAuth .sbtn-label", "els => els.map(e => e.textContent.trim())")
            check(f"lang {lg}: 소셜 문구", got == want, got)
            ov = page.evaluate("document.documentElement.scrollWidth - window.innerWidth")
            check(f"lang {lg}: 가로 넘침 없음", ov <= 0, ov)
        page.select_option("#langSelect", "ko")
        page.wait_for_timeout(200)
        check("1440: 콘솔 에러 0", len(errs) == 0, errs)
        check("1440: 페이지 에러 0", len(perrs) == 0, perrs)
        res["console_errors"] += errs
        res["page_errors"] += perrs
        ctx.close()

        # ── 2) 모바일 390×844
        ctx = browser.new_context(viewport={"width": 390, "height": 844}, locale="ko-KR")
        page = ctx.new_page()
        errs, perrs = [], []
        page.on("console", lambda m: errs.append(m.text[:200]) if m.type == "error" else None)
        page.on("pageerror", lambda e: perrs.append(str(e)[:200]))
        got_settings = []
        page.on("response", lambda r: got_settings.append(r.url) if "/auth/v1/settings" in r.url else None)
        page.goto(URL + "&v=" + str(int(time.time())), wait_until="domcontentloaded", timeout=60000)
        page.wait_for_selector("#authView:not(.hidden)", timeout=20000)
        for _ in range(50):
            if got_settings: break
            page.wait_for_timeout(200)
        check("auth/v1/settings 응답 수신", bool(got_settings), got_settings)
        page.wait_for_timeout(700)
        check("390: 버튼 3종 보임", page.is_visible("#socialAuth") and page.locator("#socialAuth button[data-provider]").count() == 3)
        ov = page.evaluate("document.documentElement.scrollWidth - window.innerWidth")
        check("390: 가로 넘침 0", ov <= 0, ov)
        lh = page.eval_on_selector_all("#socialAuth .sbtn-label", "els => els.map(e => Math.round(e.getBoundingClientRect().height))")
        check("390: 라벨 한 줄", all(h <= 24 for h in lh), lh)
        inside = page.eval_on_selector_all("#socialAuth .sbtn", "els => els.every(e => {const r=e.getBoundingClientRect(); return r.left >= 0 && r.right <= window.innerWidth})")
        check("390: 버튼 뷰포트 안", inside)
        page.evaluate("document.querySelector('#socialAuth').scrollIntoView({block:'center'})")
        page.wait_for_timeout(250)
        page.screenshot(path=f"{OUT}/account-social-390.png")
        res["shots"].append(f"{OUT}/account-social-390.png")
        for prov, name in (("google", "Google"), ("kakao", "Kakao"), ("naver", "Naver")):
            if ready.get(prov) == "0":
                page.click(f'#socialAuth button[data-provider="{prov}"]')
                page.wait_for_timeout(350)
                check(f"390: {name} 미연결 클릭 → 안내", "아직 연동 설정 중입니다" in page.inner_text("#socialNote"))
        page.screenshot(path=f"{OUT}/account-social-390-note.png")
        res["shots"].append(f"{OUT}/account-social-390-note.png")
        for lg in ("ja", "vi", "zh", "en"):
            page.select_option("#langSelect", lg)
            page.wait_for_timeout(200)
            ov = page.evaluate("document.documentElement.scrollWidth - window.innerWidth")
            hh = page.eval_on_selector_all("#socialAuth .sbtn", "els => els.map(e => Math.round(e.getBoundingClientRect().height))")
            check(f"390 {lg}: 넘침 0·버튼 높이 유지", ov <= 0 and all(38 <= h <= 52 for h in hh), f"{ov} {hh}")
        page.select_option("#langSelect", "ko")
        check("390: 콘솔 에러 0", len(errs) == 0, errs)
        check("390: 페이지 에러 0", len(perrs) == 0, perrs)
        res["console_errors"] += errs
        res["page_errors"] += perrs
        ctx.close()

        # ── 3) (모의) OAuth 암시적 콜백 → afterAuth(SSO) → ?redirect= 이동 — 실서버 API 대신 응답만 흉내 낸다
        ctx = browser.new_context(viewport={"width": 1440, "height": 900}, locale="ko-KR")
        page = ctx.new_page()
        fseen = {}

        def _sess(route):
            fseen["auth"] = route.request.headers.get("authorization", "")
            fseen["body"] = route.request.post_data
            route.fulfill(status=200, content_type="application/json",
                          headers={"Access-Control-Allow-Origin": "https://cloud.aidodo.kr", "Access-Control-Allow-Credentials": "true"},
                          body=json.dumps({"authenticated": True, "site": "kamf"}))

        page.route("**/v1/auth/session", _sess)
        page.route("https://kamf.aidodo.kr/**", lambda route: route.fulfill(status=200, content_type="text/html", body="<html><body>KAMF mock land</body></html>"))
        page.goto(BASE + "?site=kamf&redirect=https%3A%2F%2Fkamf.aidodo.kr%2F%3Fmode%3Downer#access_token=fake-access&refresh_token=fake-refresh&expires_in=3600&token_type=bearer",
                  wait_until="domcontentloaded", timeout=60000)
        page.wait_for_timeout(3500)
        check("콜백(#access_token, type 없음): afterAuth → /v1/auth/session", fseen.get("auth") == "Bearer fake-access" and "fake-refresh" in (fseen.get("body") or ""), fseen)
        check("콜백: ?redirect= 대상(kamf ?mode=owner)으로 이동", page.url.startswith("https://kamf.aidodo.kr/?mode=owner"), page.url)
        ctx.close()

        # ── 4) (모의) 동의 취소 콜백 → 안내
        ctx = browser.new_context(viewport={"width": 1440, "height": 900}, locale="ko-KR")
        page = ctx.new_page()
        gerrs = []
        page.on("pageerror", lambda e: gerrs.append(str(e)[:200]))
        page.goto(BASE + "?site=kamf#error=access_denied&error_description=User+denied+the+request", wait_until="domcontentloaded", timeout=60000)
        page.wait_for_timeout(1600)
        gtxt = page.inner_text("#alertBox") if page.is_visible("#alertBox") else ""
        check("취소 콜백: 로그인 화면 + 안내", "취소" in gtxt and page.is_visible("#authView"), gtxt)
        check("취소 콜백: URL 정리(error 제거·site 유지)", "error=" not in page.url and "site=kamf" in page.url, page.url)
        check("취소 콜백: 페이지 에러 0", len(gerrs) == 0, gerrs)
        ctx.close()

        browser.close()

    print("\nRESULT:", json.dumps({"checks": len(res["checks"]), "fail": res["fail"], "settings": res["settings"]}, ensure_ascii=False))
    open(RESULT, "w", encoding="utf-8").write(json.dumps(res, ensure_ascii=False, indent=1))
    sys.exit(1 if res["fail"] else 0)


if __name__ == "__main__":
    main()
