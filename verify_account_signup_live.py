#!/usr/bin/env python3
"""account/ 회원가입 확인 메일 — 라이브 검증 (2026-12-19).

검사 1) 새 이메일(+별칭)로 회원가입 → "가입되었습니다 … 확인 메일을 보냈습니다" 안내 + 다시 받기 버튼 + 로그인 탭 이메일 채움.
검사 2) 이미 가입된(확인 완료) 이메일로 회원가입 → "이미 가입되어 있습니다" 안내(info) + 비밀번호 재설정 버튼 → 재설정 탭 이메일 채움.
검사 3) 영문(EN)에서도 같은 안내가 나오는지.
콘솔·페이지 에러 0, 가로 넘침 0.

테스트로 새로 생긴 auth.users 행은 실행 뒤 직접 삭제한다(값 비출력).
스크린샷: /workspace/downloads/account-signup-*.png
"""
import os, re, sys, time, urllib.request, json

os.environ.setdefault("LD_LIBRARY_PATH", "/workspace/.libs/ext/usr/lib/x86_64-linux-gnu")
from playwright.sync_api import sync_playwright

CHROME = "/workspace/tools/chrome-headless-shell-linux64/chrome-headless-shell"
BASE = "https://cloud.aidodo.kr/account/"
OUT = "/workspace/downloads"
EXISTING = "bitcard1@gmail.com"
FRESH = "bitcard1+accountqa%s@gmail.com" % time.strftime("%m%d%H%M", time.gmtime())
PASSWORD = os.environ.get("QA_SIGNUP_PASSWORD") or ("QaSignup-" + os.urandom(6).hex() + "!9A")  # 임시 가입 테스트용 — 하드코딩 금지


def main():
    res = {"checks": [], "fail": [], "console_errors": [], "page_errors": [], "shots": [], "fresh": FRESH}

    def check(name, cond, detail=""):
        res["checks"].append({"name": name, "ok": bool(cond), "detail": str(detail)[:300]})
        if not cond:
            res["fail"].append(name)
        print(("PASS " if cond else "FAIL ") + name + ((" :: " + str(detail)[:200]) if detail and not cond else ""))

    with sync_playwright() as p:
        browser = p.chromium.launch(executable_path=CHROME, args=["--no-sandbox", "--disable-dev-shm-usage"])
        ctx = browser.new_context(viewport={"width": 1440, "height": 900}, locale="ko-KR")
        page = ctx.new_page()
        page.on("console", lambda m: res["console_errors"].append(m.text[:200]) if m.type == "error" else None)
        page.on("pageerror", lambda e: res["page_errors"].append(str(e)[:200]))

        page.goto(BASE + "?v=" + str(int(time.time())), wait_until="domcontentloaded", timeout=60000)
        page.wait_for_timeout(800)

        def signup(name, email, pw):
            page.click('.tabs button[data-tab="signup"]')
            page.wait_for_timeout(200)
            page.fill("#signupName", name)
            page.fill("#signupEmail", email)
            page.fill("#signupPassword", pw)
            page.click("#signupSubmit")
            page.wait_for_function("document.querySelector('#alertBox').classList.contains('show')", timeout=30000)
            page.wait_for_timeout(200)
            return page.inner_text("#alertBox"), page.evaluate("document.querySelector('#alertBox').className")

        # 1) 새 이메일
        text, cls = signup("계정점검", FRESH, PASSWORD)
        check("fresh: 가입 안내 문구", "확인 메일을 보냈습니다" in text, text[:120])
        check("fresh: ok 스타일", ("ok" in cls) and ("info" not in cls), cls)
        check("fresh: 확인 메일 다시 받기 버튼", page.locator("#resendBtn").count() == 1)
        check("fresh: 로그인 탭 이메일 채움", page.input_value("#loginEmail") == FRESH)
        page.screenshot(path=os.path.join(OUT, "account-signup-fresh.png"))
        res["shots"].append(os.path.join(OUT, "account-signup-fresh.png"))

        # 2) 이미 가입된 이메일
        page.reload(wait_until="domcontentloaded")
        page.wait_for_timeout(600)
        text, cls = signup("이미가입", EXISTING, PASSWORD)
        check("existing: 이미 가입 안내", "이미 가입되어 있습니다" in text, text[:160])
        check("existing: '메일을 보냈습니다'라고 하지 않음", "확인 메일을 보냈습니다" not in text, text[:160])
        check("existing: info 스타일", "info" in cls, cls)
        check("existing: 비밀번호 재설정 버튼", page.locator("#goResetBtn").count() == 1)
        check("existing: 로그인 탭 이메일 채움", page.input_value("#loginEmail") == EXISTING)
        page.screenshot(path=os.path.join(OUT, "account-signup-existing.png"))
        res["shots"].append(os.path.join(OUT, "account-signup-existing.png"))
        page.click("#goResetBtn")
        page.wait_for_timeout(200)
        check("existing: 재설정 탭 이동 + 이메일 채움",
              page.input_value("#resetEmail") == EXISTING and "[hidden]" not in (page.get_attribute("#resetForm", "class") or ""))
        # 재설정은 요청하지 않는다(실제 메일 발송 방지).

        # 3) EN
        page.reload(wait_until="domcontentloaded")
        page.wait_for_timeout(600)
        page.select_option("#langSelect", "en")
        page.wait_for_timeout(200)
        text, cls = signup("Existing", EXISTING, PASSWORD)
        check("EN existing: already registered 안내", "already registered" in text, text[:160])
        page.select_option("#langSelect", "ko")
        page.wait_for_timeout(200)
        page.screenshot(path=os.path.join(OUT, "account-signup-existing-en.png"))
        res["shots"].append(os.path.join(OUT, "account-signup-existing-en.png"))

        res["overflow"] = page.evaluate("document.documentElement.scrollWidth - innerWidth")
        check("가로 넘침 0", res["overflow"] <= 0, res["overflow"])
        check("콘솔 에러 0", len(res["console_errors"]) == 0, res["console_errors"][:3])
        check("페이지 에러 0", len(res["page_errors"]) == 0, res["page_errors"][:3])
        browser.close()

    print(json.dumps({"fresh": FRESH, "pass": sum(1 for c in res["checks"] if c["ok"]), "total": len(res["checks"]),
                      "fail": res["fail"]}, ensure_ascii=False))
    out = "/workspace/work/kr-ax-cloud/verify_account_signup_live_result.json"
    with open(out, "w") as f:
        json.dump(res, f, ensure_ascii=False, indent=2)
    sys.exit(1 if res["fail"] else 0)


if __name__ == "__main__":
    main()
