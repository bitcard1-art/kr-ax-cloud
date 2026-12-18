#!/usr/bin/env python3
"""라이브 보완 검증 —
  A) 관리자 계정: 결제 탭 로드 대기(실 인보이스) + 1440/390 스크린샷 재촬영
  B) 임시 비관리자 '캄프 가입 기업(owner 역할)' 계정을 만들어 /account/?stay=1 (파라미터 없음)에서
     KAMF 전용 MY가 뜨는지 실제 확인 → 끝나면 계정·프로필·역할 행 삭제.
"""
import json, os, sys, time, random, secrets, urllib.parse, urllib.request, urllib.error

os.environ.setdefault("LD_LIBRARY_PATH", "/workspace/.libs/ext/usr/lib/x86_64-linux-gnu")
from playwright.sync_api import sync_playwright

CHROME = "/workspace/tools/chrome-headless-shell-linux64/chrome-headless-shell"
ENV_FILE = "/workspace/work/kamf-places-qa/env.json"
OUT = "/workspace/work/kr-ax-cloud/screenshots/kamf-my"
DL = "/workspace/downloads"


def env():
    return {i["envVar"]["key"]: i["envVar"]["value"] for i in json.load(open(ENV_FILE))}


def http(url, method="GET", body=None, headers=None, timeout=40):
    req = urllib.request.Request(url, method=method, data=json.dumps(body).encode() if body is not None else None, headers=headers or {})
    with urllib.request.urlopen(req, timeout=timeout) as r:
        raw = r.read()
        return r.status, (json.loads(raw) if raw else None)


def mint(e, email):
    base = e["SUPABASE_URL"].rstrip("/"); key = e["SUPABASE_SERVICE_ROLE_KEY"]
    h = {"apikey": key, "Authorization": "Bearer " + key, "Content-Type": "application/json"}
    st, link = http(base + "/auth/v1/admin/generate_link", "POST", {"type": "magiclink", "email": email}, h)

    class NR(urllib.request.HTTPRedirectHandler):
        def redirect_request(self, *a, **k):
            return None

    op = urllib.request.build_opener(NR)
    loc = ""
    try:
        op.open(urllib.request.Request(base + "/auth/v1/verify?token=" + urllib.parse.quote(link["hashed_token"]) + "&type=magiclink", headers={"apikey": key}), timeout=30)
    except urllib.error.HTTPError as ex:
        loc = ex.headers.get("Location") or ""
    p = urllib.parse.parse_qs(loc.split("#", 1)[1]) if "#" in loc else {}
    tok = (p.get("access_token") or [""])[0]; ref = (p.get("refresh_token") or [""])[0]
    if not tok:
        raise RuntimeError("mint failed")
    st, user = http(base + "/auth/v1/user", headers={"apikey": key, "Authorization": "Bearer " + tok})
    return {"access_token": tok, "refresh_token": ref, "user": user}


def seed_js(sess):
    return """localStorage.setItem('aidodo.sso.session', JSON.stringify({
        access_token: %s, refresh_token: %s, expires_at: Date.now() + 3000 * 1000, user: %s
      })); localStorage.setItem('aidodo.sso.lang','ko'); localStorage.removeItem('aidodo.active.role');
      try { Object.keys(localStorage).filter(function(k){return k.indexOf('aidodo.kamf.my')===0;}).forEach(function(k){localStorage.removeItem(k);}); } catch(e){}""" % (
        json.dumps(sess["access_token"]), json.dumps(sess.get("refresh_token") or ""),
        json.dumps({"id": sess["user"].get("id"), "email": sess["user"].get("email")}))


def main():
    e = env(); base = e["SUPABASE_URL"].rstrip("/"); key = e["SUPABASE_SERVICE_ROLE_KEY"]
    svc = {"apikey": key, "Authorization": "Bearer " + key, "Content-Type": "application/json"}
    report = {"checks": [], "ok": True}

    def check(name, cond, detail=""):
        report["checks"].append({"name": name, "ok": bool(cond), "detail": str(detail)[:240]})
        if not cond:
            report["ok"] = False

    # ── A) 관리자 계정: 결제 탭 로드 ──
    admin = mint(e, "bitcard1@gmail.com")
    try:
        with sync_playwright() as p:
            browser = p.chromium.launch(executable_path=CHROME)
            for tag, vp in [("1440", {"width": 1440, "height": 900}), ("390", {"width": 390, "height": 844})]:
                ctx = browser.new_context(viewport=vp, device_scale_factor=1)
                page = ctx.new_page()
                errs = []
                page.on("console", lambda m: errs.append(m.text[:140]) if m.type == "error" else None)
                page.on("pageerror", lambda ex: errs.append(str(ex)[:140]))
                page.add_init_script(seed_js(admin))
                page.goto("https://cloud.aidodo.kr/account/?site=kamf&stay=1#km-billing", wait_until="domcontentloaded", timeout=60000)
                page.wait_for_selector("#kamfMy:not([hidden])", timeout=30000)
                page.wait_for_selector("#kmPanels [data-km-panel='billing'] .km-plan", timeout=30000)
                try:
                    page.wait_for_function("() => { const el = document.querySelector('#kmPanels [data-km-panel=\\'billing\\']'); return el && !el.innerText.includes('불러오는 중'); }", timeout=25000)
                except Exception:
                    pass
                page.wait_for_timeout(500)
                bt = page.locator("#kmPanels [data-km-panel='billing']").inner_text()
                check(f"A {tag}: 결제 탭 로드 완료", "불러오는 중" not in bt and ("결제 · 영수증" in bt))
                check(f"A {tag}: 요금제 3개·29,000원", page.locator("#kmPanels [data-km-panel='billing'] .km-plan").count() == 3 and "29,000" in bt)
                ow = page.evaluate("() => Math.max(document.documentElement.scrollWidth, document.body.scrollWidth) - window.innerWidth")
                check(f"A {tag}: 결제 탭 넘침 0", ow <= 0, ow)
                check(f"A {tag}: 콘솔 에러 0", len(errs) == 0, "; ".join(errs[:3]))
                page.evaluate("window.scrollTo(0,0)")
                page.screenshot(path=os.path.join(OUT, f"live-billing-{tag}.png"), full_page=True)
                ctx.close()
            browser.close()
    finally:
        try:
            http(base + "/auth/v1/logout", "POST", None, {"apikey": key, "Authorization": "Bearer " + admin["access_token"]})
        except Exception:
            pass

    # ── B) 임시 비관리자 owner 계정 라이브 ──
    email = f"qa-kamf-my-{int(time.time())}-{random.randint(100,999)}@example.com"
    pw = secrets.token_urlsafe(18) + "Aa1!"
    created = None
    try:
        st, created = http(base + "/auth/v1/admin/users", "POST", {"email": email, "password": pw, "email_confirm": True}, svc)
        uid = created.get("id") or (created.get("user") or {}).get("id")
        sess = mint(e, email)
        authh = {"Authorization": "Bearer " + sess["access_token"], "Content-Type": "application/json", "Accept": "application/json"}
        st, me0 = http("https://api.aidodo.kr/v1/account/me?site=kamf", headers=authh)
        st, _ = http("https://api.aidodo.kr/v1/account/profile", "PATCH", {"name": "QA대표", "company": "주식회사 케이알시스", "country": "KR", "phone": "+82 10-0000-0000", "preferred_lang": "ko"}, authh)
        st, roles = http("https://api.aidodo.kr/v1/account/roles", "POST", {"role": "owner", "site": "kamf"}, authh)
        st, me = http("https://api.aidodo.kr/v1/account/me?site=kamf", headers=authh)
        check("B: 임시 계정 역할 owner", roles.get("roles") == ["owner"], roles.get("roles"))
        with sync_playwright() as p:
            browser = p.chromium.launch(executable_path=CHROME)
            ctx = browser.new_context(viewport={"width": 1440, "height": 900}, device_scale_factor=1)
            page = ctx.new_page()
            errs = []
            page.on("console", lambda m: errs.append(m.text[:140]) if m.type == "error" else None)
            page.on("pageerror", lambda ex: errs.append(str(ex)[:140]))
            page.add_init_script(seed_js(sess))
            page.goto("https://cloud.aidodo.kr/account/?stay=1", wait_until="domcontentloaded", timeout=60000)
            page.wait_for_selector("#kamfMy:not([hidden])", timeout=30000)
            page.wait_for_selector("#kmPanels [data-km-panel='geo'] .km-grid3", timeout=90000)
            page.wait_for_timeout(600)
            pill = page.locator("#kmRolePill").inner_text()
            geo_txt = page.locator("#kmPanels [data-km-panel='geo']").inner_text()
            check("B: 파라미터 없이 owner 역할 → KAMF MY", page.locator("#kamfMy").is_visible() and not page.locator("#axMyBody").is_visible())
            check("B: 일반 회원 배지(관리자 아님)", pill.strip() == "KAMF 기업 회원", pill)
            check("B: 관리자 밴드 없음", not page.locator("#adminBand").is_visible())
            check("B: 탭 6개", page.locator("#kmTabs [data-kmtab]").count() == 6)
            check("B: 실 GEO 실측 로드", "GEO 종합 점수" in geo_txt and "/ 100" in geo_txt, geo_txt[:120])
            check("B: 콘솔 에러 0", len(errs) == 0, "; ".join(errs[:3]))
            page.evaluate("window.scrollTo(0,0)")
            page.screenshot(path=os.path.join(OUT, "live-owner-nonadmin-1440.png"), full_page=True)
            ctx.close()
            browser.close()
    finally:
        # 정리: 역할·프로필·인증 사용자 삭제
        try:
            if created:
                uid = created.get("id") or (created.get("user") or {}).get("id")
                if uid:
                    try:
                        http(f"{base}/rest/v1/member_roles?member_id=eq.{urllib.parse.quote(uid)}", "DELETE", None, svc)
                    except Exception:
                        pass
                    try:
                        http(f"{base}/rest/v1/member_profiles?id=eq.{urllib.parse.quote(uid)}", "DELETE", None, svc)
                    except Exception:
                        pass
                    try:
                        http(f"{base}/auth/v1/admin/users/{urllib.parse.quote(uid)}", "DELETE", None, svc)
                    except Exception:
                        pass
                    # 삭제 확인
                    try:
                        http(f"{base}/auth/v1/admin/users/{urllib.parse.quote(uid)}", headers=svc)
                        print("CLEANUP_WARN: user still present", uid)
                    except Exception:
                        print("CLEANUP_OK: temp user deleted")
        except Exception as ex:
            print("CLEANUP_ERR", ex)

    json.dump(report, open(os.path.join(OUT, "live-owner-report.json"), "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    bad = [c for c in report["checks"] if not c["ok"]]
    print("TOTAL", len(report["checks"]), "FAIL", len(bad))
    for c in bad:
        print("FAIL:", c["name"], "|", c["detail"])
    print("OK" if report["ok"] else "NOT_OK")


if __name__ == "__main__":
    main()
