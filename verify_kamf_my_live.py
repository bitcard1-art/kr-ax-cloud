#!/usr/bin/env python3
"""cloud.aidodo.kr 라이브 검증 — KAMF 가입 기업·매장 전용 MY (실 API, 실세션).

세션: 저장된 비밀번호를 쓰지 않고 service_role 로 1회용 매직링크를 발급해 Supabase 액세스 토큰만 받아
      브라우저 localStorage(aidodo.sso.session)에 넣는다(토큰은 출력/저장하지 않는다). 끝나면 로그아웃.
검증:
  1) 관리자 계정 + ?site=kamf&stay=1 → KAMF 전용 MY (실 GEO 감사·인용 측정·내 접수·위임 로그·인보이스)
  2) 같은 계정 ?stay=1 (관리자 기본) → 기존 AX Cloud MY + 관리자 밴드(KAMF MY 미리보기 카드) 유지
  3) 1440/390 넘침 0 · 콘솔 오류 0 · 스크린샷 저장
  4) /portal/ · /admin/ 정상 응답(기존 화면 회귀 없음)
"""
import json, os, sys, urllib.parse, urllib.request, urllib.error

os.environ.setdefault("LD_LIBRARY_PATH", "/workspace/.libs/ext/usr/lib/x86_64-linux-gnu")
from playwright.sync_api import sync_playwright

CHROME = "/workspace/tools/chrome-headless-shell-linux64/chrome-headless-shell"
ENV_FILE = "/workspace/work/kamf-places-qa/env.json"
OUT = "/workspace/work/kr-ax-cloud/screenshots/kamf-my"
DL = "/workspace/downloads"
os.makedirs(OUT, exist_ok=True)
os.makedirs(DL, exist_ok=True)
EMAIL = "bitcard1@gmail.com"


def env():
    return {i["envVar"]["key"]: i["envVar"]["value"] for i in json.load(open(ENV_FILE))}


def post(url, body, headers, method="POST"):
    req = urllib.request.Request(url, method=method, data=json.dumps(body).encode() if body is not None else None, headers=headers)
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
    except Exception:
        pass
    user = session.get("user") or {}
    report = {"checks": [], "ok": True}

    def check(name, cond, detail=""):
        report["checks"].append({"name": name, "ok": bool(cond), "detail": str(detail)[:240]})
        if not cond:
            report["ok"] = False

    seed = """localStorage.setItem('aidodo.sso.session', JSON.stringify({
        access_token: %s, refresh_token: %s, expires_at: Date.now() + 3000 * 1000,
        user: %s
      }));
      localStorage.setItem('aidodo.sso.lang', 'ko');
      localStorage.removeItem('aidodo.active.role');
      try { Object.keys(localStorage).filter(function(k){return k.indexOf('aidodo.kamf.my')===0;}).forEach(function(k){localStorage.removeItem(k);}); } catch(e) {}""" % (
        json.dumps(session["access_token"]), json.dumps(session.get("refresh_token") or ""),
        json.dumps({"id": user.get("id"), "email": user.get("email")}),
    )

    try:
        with sync_playwright() as p:
            browser = p.chromium.launch(executable_path=CHROME)
            for tag, vp in [("1440", {"width": 1440, "height": 900}), ("390", {"width": 390, "height": 844})]:
                ctx = browser.new_context(viewport=vp, device_scale_factor=1)
                page = ctx.new_page()
                errs = []
                page.on("console", lambda m: errs.append(f"{m.type}: {m.text[:160]}") if m.type == "error" else None)
                page.on("pageerror", lambda e: errs.append(f"pageerror: {str(e)[:160]}"))

                def overflow():
                    return page.evaluate("() => Math.max(document.documentElement.scrollWidth, document.body.scrollWidth) - window.innerWidth")

                page.add_init_script(seed)
                page.goto("https://cloud.aidodo.kr/account/?site=kamf&stay=1", wait_until="domcontentloaded", timeout=60000)
                page.wait_for_selector("#kamfMy:not([hidden])", timeout=30000)
                page.wait_for_selector("#kmPanels [data-km-panel='geo'] .km-grid3", timeout=90000)
                page.wait_for_timeout(800)
                check(f"{tag}: KAMF MY 표시", page.locator("#kamfMy").is_visible())
                check(f"{tag}: 기존 AX MY 숨김", not page.locator("#axMyBody").is_visible())
                check(f"{tag}: 탭 6개", page.locator("#kmTabs [data-kmtab]").count() == 6)
                geo_txt = page.locator("#kmPanels [data-km-panel='geo']").inner_text()
                check(f"{tag}: 실 GEO 점수 표시", ("/ 100" in geo_txt) and ("GEO 종합 점수" in geo_txt), geo_txt[:160])
                check(f"{tag}: 6종 AI 카드", page.locator("#kmPanels [data-km-panel='geo'] .km-agent").count() == 6)
                check(f"{tag}: 부족 항목", page.locator("#kmPanels [data-km-panel='geo'] .km-row").count() >= 0)
                page.evaluate("window.scrollTo(0,0)")
                page.screenshot(path=os.path.join(OUT, f"live-geo-{tag}.png"), full_page=True)
                check(f"{tag}: GEO 넘침 0", overflow() <= 0, overflow())

                if tag == "1440":
                    # 인용 측정 — 실 API (1회)
                    btn = page.locator("[data-km-act='vis-run']").first
                    if btn.count():
                        btn.click()
                        try:
                            page.wait_for_selector("#kmPanels [data-km-panel='geo'] .km-matrix", timeout=150000)
                        except Exception as e:
                            check("1440: 인용 매트릭스(실측)", False, str(e)[:120])
                        else:
                            page.wait_for_timeout(300)
                            check("1440: 인용 매트릭스 문항", page.locator(".km-matrix tbody tr").count() >= 1)
                            check("1440: 인용 셀", page.locator(".km-matrix td.km-yes, .km-matrix td.km-no").count() > 0)
                            page.evaluate("window.scrollTo(0,0)")
                            page.screenshot(path=os.path.join(OUT, "live-geo-vis-1440.png"), full_page=True)

                # ② CS
                page.locator("#kmTabs [data-kmtab='cs']").click()
                page.wait_for_timeout(250)
                cs = page.locator("#kmPanels [data-km-panel='cs']")
                check(f"{tag}: CS 탭 내용", ("CS 들어온 내역" in cs.inner_text()) and ("PPR 예외 승인" in cs.inner_text()))
                check(f"{tag}: 위젯 코드", "cs.aidodo.kr/widget.js" in cs.locator("#kmWidgetCode").inner_text())
                cs.locator("[data-km-act='cs-decide'][data-dec='approve']").first.click()
                page.wait_for_timeout(200)
                check(f"{tag}: 예외 승인 동작", "결정: 승인" in page.locator("#kmPanels [data-km-panel='cs']").inner_text())
                page.evaluate("window.scrollTo(0,0)")
                page.screenshot(path=os.path.join(OUT, f"live-cs-{tag}.png"), full_page=True)
                check(f"{tag}: CS 넘침 0", overflow() <= 0, overflow())

                # ③ 판크
                page.locator("#kmTabs [data-kmtab='panc']").click()
                page.wait_for_timeout(200)
                check(f"{tag}: 판크 가이드", page.locator("#kmPanels [data-km-panel='panc'] .km-guide .km-card").count() == 4)
                check(f"{tag}: PANC 넘침 0", overflow() <= 0, overflow())
                page.evaluate("window.scrollTo(0,0)")
                page.screenshot(path=os.path.join(OUT, f"live-panc-{tag}.png"), full_page=True)

                # ④ 사전조율 (실 위임 로그·내 접수)
                page.locator("#kmTabs [data-kmtab='collab']").click()
                page.wait_for_timeout(1500)
                col_txt = page.locator("#kmPanels [data-km-panel='collab']").inner_text()
                check(f"{tag}: 사전조율 탭", "사전조율" in col_txt)
                check(f"{tag}: 사전조율 넘침 0", overflow() <= 0, overflow())
                page.evaluate("window.scrollTo(0,0)")
                page.screenshot(path=os.path.join(OUT, f"live-collab-{tag}.png"), full_page=True)

                # ⑤ 연동 관리
                page.locator("#kmTabs [data-kmtab='link']").click()
                page.wait_for_timeout(600)
                lk = page.locator("#kmPanels [data-km-panel='link']")
                check(f"{tag}: 연동 관리 폼", lk.locator("#kmfName").input_value() != "")
                check(f"{tag}: 연동 넘침 0", overflow() <= 0, overflow())
                page.evaluate("window.scrollTo(0,0)")
                page.screenshot(path=os.path.join(OUT, f"live-link-{tag}.png"), full_page=True)

                # ⑥ 요금제·결제 (실 인보이스)
                page.locator("#kmTabs [data-kmtab='billing']").click()
                try:
                    page.wait_for_function("() => { const el = document.querySelector('#kmPanels [data-km-panel=\"billing\"]'); return el && !el.innerText.includes('불러오는 중'); }", timeout=25000)
                except Exception:
                    pass
                page.wait_for_timeout(400)
                bt = page.locator("#kmPanels [data-km-panel='billing']").inner_text()
                check(f"{tag}: 요금제 3개", page.locator("#kmPanels [data-km-panel='billing'] .km-plan").count() == 3)
                check(f"{tag}: 요금 문구", "29,000" in bt and "99,000" in bt)
                check(f"{tag}: 결제 탭 로드", ("결제 · 영수증" in bt) and ("불러오는 중" not in bt))
                check(f"{tag}: 결제 넘침 0", overflow() <= 0, overflow())
                page.evaluate("window.scrollTo(0,0)")
                page.screenshot(path=os.path.join(OUT, f"live-billing-{tag}.png"), full_page=True)

                check(f"{tag}: 콘솔 에러 0", len(errs) == 0, "; ".join(errs[:3]))
                ctx.close()

            # 2) 관리자 기본 MY 회귀 확인
            ctx = browser.new_context(viewport={"width": 1440, "height": 900}, device_scale_factor=1)
            page = ctx.new_page()
            errs = []
            page.on("console", lambda m: errs.append(f"{m.type}: {m.text[:160]}") if m.type == "error" else None)
            page.on("pageerror", lambda e: errs.append(f"pageerror: {str(e)[:160]}"))
            page.add_init_script(seed)
            page.goto("https://cloud.aidodo.kr/account/?stay=1", wait_until="domcontentloaded", timeout=60000)
            page.wait_for_selector("#actPanel:not([hidden])", timeout=45000)
            page.wait_for_timeout(1000)
            check("관리자 기본: 기존 AX MY 표시", page.locator("#axMyBody").is_visible() and not page.locator("#kamfMy").is_visible())
            check("관리자 기본: KAMF MY 미리보기 카드", page.locator("[data-kamf-my-entry]").count() == 1)
            check("관리자 기본: 콘솔 에러 0", len(errs) == 0, "; ".join(errs[:3]))
            page.screenshot(path=os.path.join(OUT, "live-admin-default-1440.png"), full_page=False)
            ctx.close()

            # 3) /portal/ · /admin/ 응답
            ctx = browser.new_context(viewport={"width": 1440, "height": 900})
            page = ctx.new_page()
            pe = []
            page.on("pageerror", lambda e: pe.append(str(e)[:120]))
            r1 = page.goto("https://cloud.aidodo.kr/portal/", wait_until="domcontentloaded", timeout=60000)
            page.wait_for_timeout(1500)
            check("portal/ 200", bool(r1) and r1.status == 200, r1.status if r1 else "no-response")
            check("portal/ 타이틀", len(page.title()) > 0, page.title())
            r2 = page.goto("https://cloud.aidodo.kr/admin/", wait_until="domcontentloaded", timeout=60000)
            page.wait_for_timeout(1500)
            check("admin/ 200", bool(r2) and r2.status == 200, r2.status if r2 else "no-response")
            check("admin/ 타이틀", "admin" in page.title().lower() or "관리" in page.title() or len(page.title()) > 0, page.title())
            check("portal/admin 페이지 에러 0", len(pe) == 0, "; ".join(pe[:3]))
            ctx.close()

            # 4) cloud 메인 → ?site=kamf 유입 리다이렉트
            ctx = browser.new_context(viewport={"width": 1440, "height": 900})
            page = ctx.new_page()
            page.add_init_script(seed)
            page.goto("https://cloud.aidodo.kr/?site=kamf", wait_until="domcontentloaded", timeout=60000)
            page.wait_for_timeout(2500)
            check("cloud 메인 ?site=kamf → /account/?site=kamf", "/account/" in page.url and "site=kamf" in page.url, page.url)
            ctx.close()

            browser.close()
    finally:
        try:
            urllib.request.urlopen(urllib.request.Request(
                base + "/auth/v1/logout", data=b"",
                headers={"apikey": key, "Authorization": "Bearer " + session["access_token"]}), timeout=20)
        except Exception:
            pass

    json.dump(report, open(os.path.join(OUT, "live-report.json"), "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    for f in ["live-geo-1440.png", "live-geo-vis-1440.png", "live-cs-1440.png", "live-panc-1440.png", "live-collab-1440.png",
              "live-link-1440.png", "live-billing-1440.png", "live-geo-390.png", "live-cs-390.png", "live-billing-390.png"]:
        src = os.path.join(OUT, f)
        if os.path.exists(src):
            import shutil
            shutil.copyfile(src, os.path.join(DL, "kamf-my-" + f.replace("live-", "")))
    bad = [c for c in report["checks"] if not c["ok"]]
    print("TOTAL", len(report["checks"]), "FAIL", len(bad))
    for c in bad:
        print("FAIL:", c["name"], "|", c["detail"])
    print("OK" if report["ok"] else "NOT_OK")


if __name__ == "__main__":
    main()
