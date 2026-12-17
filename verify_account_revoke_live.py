#!/usr/bin/env python3
"""라이브 폐기 왕복 검증 — ③ 피클 위임 카드의 [폐기] → 확인 모달 → POST revoke.

의장 계정의 실제 키는 건드리지 않는다. **검증용 위임 키를 하나 발급 → 화면에서 폐기 → 서버 상태 확인 → 행 삭제**로
운영 원장에 아무것도 남기지 않는다. 토큰 원문은 출력하지 않는다.
"""
import json, os, sys, time, urllib.parse, urllib.request, urllib.error

os.environ.setdefault("LD_LIBRARY_PATH", "/workspace/.libs/ext/usr/lib/x86_64-linux-gnu")
from playwright.sync_api import sync_playwright

CHROME = "/workspace/tools/chrome-headless-shell-linux64/chrome-headless-shell"
ENV_FILE = "/workspace/work/kamf-places-qa/env.json"
URL = "https://cloud.aidodo.kr/account/?stay=1"
EMAIL = "bitcard1@gmail.com"
OUT = "/workspace/work/kr-ax-cloud/screenshots/account-activity"


def env():
    return {i["envVar"]["key"]: i["envVar"]["value"] for i in json.load(open(ENV_FILE))}


def req(method, url, headers, body=None):
    data = json.dumps(body).encode() if body is not None else None
    r = urllib.request.Request(url, method=method, data=data, headers=headers)
    try:
        with urllib.request.urlopen(r, timeout=30) as resp:
            raw = resp.read()
            return resp.status, (json.loads(raw) if raw.strip() else {})
    except urllib.error.HTTPError as exc:
        return exc.code, {}


def main():
    e = env()
    base = e["SUPABASE_URL"].rstrip("/")
    skey = e["SUPABASE_SERVICE_ROLE_KEY"]
    adm = {"apikey": skey, "Authorization": "Bearer " + skey, "Content-Type": "application/json"}
    report = {"checks": [], "ok": True}

    def check(name, cond, detail=""):
        report["checks"].append({"name": name, "ok": bool(cond), "detail": str(detail)[:160]})
        if not cond:
            report["ok"] = False

    # 1) 1회용 세션
    link = req("POST", base + "/auth/v1/admin/generate_link", adm, {"type": "magiclink", "email": EMAIL})[1]

    class NoRedirect(urllib.request.HTTPRedirectHandler):
        def redirect_request(self, *a, **k):
            return None

    try:
        urllib.request.build_opener(NoRedirect).open(
            urllib.request.Request(base + "/auth/v1/verify?token=" + urllib.parse.quote(link["hashed_token"]) + "&type=magiclink",
                                   headers={"apikey": skey}), timeout=30)
        raise RuntimeError("verify did not redirect")
    except urllib.error.HTTPError as exc:
        frag = (exc.headers.get("Location") or "").split("#", 1)[-1]
    p = urllib.parse.parse_qs(frag)
    token, refresh = (p.get("access_token") or [""])[0], (p.get("refresh_token") or [""])[0]
    uid = req("GET", base + "/auth/v1/user", {"apikey": skey, "Authorization": "Bearer " + token})[1].get("id")
    jti = None
    try:
        # 2) 검증용 위임 키 발급 (회원 본인)
        api = "https://api.aidodo.kr"
        st, issued = req("POST", api + "/v1/delegation/tokens",
                         {"Authorization": "Bearer " + token, "Content-Type": "application/json", "Accept": "application/json"},
                         {"agent": {"id": "pickle:qa-revoke", "name": "폐기 검증"}, "scopes": ["showcase:memo"], "ttl_hours": 1})
        jti = (issued.get("grant") or {}).get("jti")
        tail = (issued.get("grant") or {}).get("jti_tail") or (jti or "")[-6:]
        check("검증용 키 발급(201)", st == 201 and bool(jti), st)
        if not jti:
            raise RuntimeError("issue failed")

        # 3) 화면에서 폐기 — 실제 클릭
        with sync_playwright() as pw:
            browser = pw.chromium.launch(executable_path=CHROME)
            ctx = browser.new_context(viewport={"width": 1440, "height": 900})
            page = ctx.new_page()
            errs = []
            page.on("console", lambda m: errs.append(f"{m.type}: {m.text[:120]}") if m.type == "error" else None)
            page.on("pageerror", lambda ex: errs.append(f"pageerror: {str(ex)[:120]}"))
            page.add_init_script("""localStorage.setItem('aidodo.sso.session', JSON.stringify({
                access_token: %s, refresh_token: %s, expires_at: Date.now() + 3000 * 1000, user: { id: %s }
              })); localStorage.setItem('aidodo.sso.lang','ko');""" % (json.dumps(token), json.dumps(refresh), json.dumps(uid)))
            page.goto(URL, wait_until="domcontentloaded", timeout=60000)
            page.wait_for_selector("#actPanel:not([hidden])", timeout=45000)
            page.wait_for_timeout(3000)
            page.click('.act-tabs button[data-act="delegation"]')
            page.wait_for_timeout(800)
            if page.locator('[data-act-keys-more]').count():
                page.click('[data-act-keys-more]')
                page.wait_for_timeout(400)
            row = page.locator(f'[data-act-revoke="{jti}"]')
            check("새 키가 목록에 보임", row.count() == 1, row.count())
            row.click()
            page.wait_for_timeout(300)
            check("확인 모달 열림", page.locator("#revokeModal").is_visible())
            with page.expect_response(lambda r: f"/tokens/{jti}/revoke" in r.url, timeout=15000) as resp_info:
                page.click("#revokeConfirm")
            check("폐기 POST 200", resp_info.value.status == 200, resp_info.value.status)
            page.wait_for_function("() => document.getElementById('revokeModal').hidden === true", timeout=15000)
            check("모달 닫힘", not page.locator("#revokeModal").is_visible())
            check("토스트 표시", "폐기" in page.locator("#toast").inner_text())
            # 목록은 '사용 중' 키만 보여 준다 — 폐기한 키는 사라진다.
            page.wait_for_function(
                "jti => !document.querySelector('[data-act-revoke=\"' + jti + '\"]')", arg=jti, timeout=15000)
            check("폐기한 키가 목록에서 사라짐", page.locator(f'[data-act-revoke="{jti}"]').count() == 0)
            check("콘솔/페이지 에러 0", len(errs) == 0, "; ".join(errs[:3]))
            page.screenshot(path=os.path.join(OUT, "live-revoke-1440.png"), full_page=False)
            ctx.close()
            browser.close()

        # 4) 서버 상태 — revoked 인지
        st, listed = req("GET", api + "/v1/delegation/tokens?active=0", {"Authorization": "Bearer " + token, "Accept": "application/json"})
        grant = next((g for g in (listed.get("grants") or []) if g.get("jti") == jti), None)
        check("서버 상태 revoked", bool(grant) and grant.get("status") == "revoked", grant.get("status") if grant else "missing")
    finally:
        # 5) 뒤처리 — 검증용 키 행 삭제 · 세션 로그아웃
        if jti:
            req("DELETE", base + "/rest/v1/delegation_grants?jti=eq." + urllib.parse.quote(jti), adm)
            st, rows = 0, []
            try:
                with urllib.request.urlopen(urllib.request.Request(
                        base + "/rest/v1/delegation_grants?select=jti&jti=eq." + urllib.parse.quote(jti),
                        headers={"apikey": skey, "Authorization": "Bearer " + skey}), timeout=20) as resp:
                    rows = json.loads(resp.read() or b"[]")
            except Exception:  # noqa: BLE001
                rows = ["check_failed"]
            report["test_key_removed"] = len(rows) == 0
        req("POST", base + "/auth/v1/logout", {"apikey": skey, "Authorization": "Bearer " + token, "Content-Type": "application/json"}, {})

    print(json.dumps(report, ensure_ascii=False, indent=1))
    sys.exit(0 if report["ok"] and report.get("test_key_removed") else 1)


if __name__ == "__main__":
    main()
