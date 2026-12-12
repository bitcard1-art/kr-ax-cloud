#!/usr/bin/env python3
"""4단계-2 정산 · 배분 라이브 E2E — cloud.aidodo.kr/account/ · /admin/.

임시 회원(개인)을 만들어 실제 UI 로그인 → 정산 명세서 탭 → 관리자 지급 확정 → 회원 화면 반영까지
실제 라이브 페이지에서 확인한다. 1440x900 / 390x844 콘솔 에러 0, 가로 넘침 0px.

환경변수: SUPABASE_SERVICE_ROLE_KEY, PLATFORM_ADMIN_KEY (없으면 즉시 종료)
실행: python3 verify_settle_e2e.py [--keep]
"""
import json
import os
import random
import string
import sys
import time
import urllib.request
import urllib.error

from playwright.sync_api import sync_playwright

API = "https://api.aidodo.kr"
SB = "https://gpuqbakwiktozqaidzck.supabase.co"
ACC = "https://cloud.aidodo.kr/account/"
ADM = "https://cloud.aidodo.kr/admin/"
CHROME = "/workspace/tools/chrome-headless-shell-linux64/chrome-headless-shell"
OUT = "/workspace/work/kr-ax-cloud/screenshots/settle"
SR = os.environ.get("SUPABASE_SERVICE_ROLE_KEY", "")
AK = os.environ.get("PLATFORM_ADMIN_KEY", "")
os.makedirs(OUT, exist_ok=True)

results = []
console_all = {}


def ok(name, detail=""):
    results.append({"pass": True, "name": name})
    print(f"✔ {name}{' — ' + str(detail) if detail else ''}")


def fail(name, detail=""):
    results.append({"pass": False, "name": name})
    print(f"✘ {name}{' — ' + str(detail) if detail else ''}")


def check(cond, name, detail=""):
    (ok if cond else fail)(name, detail)


def http(url, method="GET", body=None, headers=None):
    data = json.dumps(body).encode() if body is not None else None
    req = urllib.request.Request(url, data=data, method=method)
    h = {"Content-Type": "application/json"}
    h.update(headers or {})
    for k, v in h.items():
        req.add_header(k, v)
    try:
        with urllib.request.urlopen(req, timeout=40) as r:
            raw = r.read().decode()
            return r.status, (json.loads(raw) if raw.strip().startswith(("{", "[")) else raw)
    except urllib.error.HTTPError as e:
        raw = e.read().decode()
        try:
            return e.code, json.loads(raw)
        except Exception:
            return e.code, raw


SBH = {"apikey": SR, "Authorization": f"Bearer {SR}"}
AH = {"X-Admin-Key": AK}


def rest(path, method="GET", body=None, prefer=None):
    h = dict(SBH)
    if prefer:
        h["Prefer"] = prefer
    return http(f"{SB}/rest/v1/{path}", method, body, h)


def api(path, method="GET", body=None):
    return http(f"{API}{path}", method, body, AH)


def create_user(label):
    email = f"{label}-{int(time.time())}@example.com"
    pw = "E2e!" + "".join(random.choices(string.ascii_letters + string.digits, k=12))
    st, d = http(f"{SB}/auth/v1/admin/users", "POST", {"email": email, "password": pw, "email_confirm": True}, SBH)
    if st >= 300 or not d.get("id"):
        raise RuntimeError(f"user create failed {st} {str(d)[:200]}")
    return {"id": d["id"], "email": email, "password": pw}


def cleanup(uid):
    for t in ("billing_events", "settlements", "settlement_trace", "settlement_accounts", "tax_profiles", "member_sessions"):
        rest(f"{t}?member_id=eq.{uid}", "DELETE")
    http(f"{SB}/auth/v1/admin/users/{uid}", "DELETE", None, SBH)


def watch(page, bucket):
    page.on("console", lambda m: bucket.append(f"{m.type}: {m.text[:200]}") if m.type in ("error", "warning") else None)
    page.on("pageerror", lambda e: bucket.append(f"pageerror: {str(e)[:200]}"))


def overflow(page):
    return page.evaluate("document.documentElement.scrollWidth - window.innerWidth")


def login(page, email, pw):
    page.goto(ACC, wait_until="networkidle", timeout=90000)
    page.wait_for_timeout(800)
    if page.locator("#loginEmail").count() and page.locator("#loginEmail").is_visible():
        page.fill("#loginEmail", email)
        page.fill("#loginPassword", pw)
        page.click("#loginSubmit")
        page.wait_for_selector("#dashView:not(.hidden)", timeout=30000)
    page.wait_for_timeout(600)


def main():
    if not SR or not AK:
        print("SUPABASE_SERVICE_ROLE_KEY / PLATFORM_ADMIN_KEY 가 필요합니다.")
        return 2

    user = create_user("e2e-settle")
    print("임시 회원:", user["email"])
    stmt = None

    try:
        # 0) 계좌 등록 (API) — UI 로그인 후에는 쿠키로도 가능하지만, 준비는 서비스 롤로 대신한다.
        acct = rest("settlement_accounts", "POST", {
            "member_id": user["id"], "bank_code": "004", "bank_name": "KB국민은행",
            "account_masked": "**********1234", "account_enc": "v1.e2e.test.ct", "holder_name": "E2E개인",
            "is_default": True,
        }, "return=representation")
        check(acct[0] in (200, 201), "임시 회원 정산 계좌 준비", acct[0])

        # 1) 과금 → 배분 (관리자 API, 알림 없음)
        stamp = int(time.time())
        ins = api("/v1/platform/billing/events", "POST", {"events": [
            {"memberId": user["id"], "site": "pro", "kind": "time", "subject": "AX 상담 10분 × 3 (UI E2E)",
             "units": 3, "unitLabel": "10분", "unitPrice": 3000, "eventKey": f"ui-a-time-{stamp}"},
            {"memberId": user["id"], "site": "pro", "kind": "diagnosis", "subject": "1차 진단 리포트 (UI E2E)",
             "units": 1, "unitLabel": "건", "unitPrice": 30000, "eventKey": f"ui-a-diag-{stamp}"},
        ]})
        check(ins[0] == 201 and ins[1].get("created") == 2, "UI E2E 과금 2건", ins[0])
        run = api("/v1/platform/settlements/run", "POST", {"memberId": user["id"], "notify": False})
        stmt = (run[1].get("created") or [{}])[0]
        check(run[0] == 201 and stmt.get("payableAmount") == 32058, "배분 실행 — 실지급 32,058원", stmt.get("statementNo"))
        statement_id = stmt.get("id")
        statement_no = stmt.get("statementNo")

        with sync_playwright() as p:
            b = p.chromium.launch(executable_path=CHROME)

            # ── 2) 회원 정산 명세서 탭 (데스크톱)
            for tag, vp in [("desktop-1440", {"width": 1440, "height": 900}), ("mobile-390", {"width": 390, "height": 844})]:
                ctx = b.new_context(viewport=vp, device_scale_factor=1)
                page = ctx.new_page()
                msgs = []
                console_all[tag] = msgs
                watch(page, msgs)
                login(page, user["email"], user["password"])
                page.goto(ACC + "?tab=payouts", wait_until="networkidle", timeout=90000)
                page.wait_for_timeout(1200)
                if page.locator("#dashView.hidden").count():
                    fail(f"{tag} — 로그인 유지", "login form 다시 표시")
                visible_tab = page.locator('[data-space="payouts"]').count() == 1
                check(visible_tab, f"{tag} — 정산 명세서 탭 존재")
                page.click('[data-space="payouts"]')
                page.wait_for_timeout(1500)

                gross = page.inner_text("#pyGross")
                payable = page.inner_text("#pyPayable")
                rows = page.locator("#payRows .pay-row").count()
                check(gross.replace("₩", "").replace(",", "") == "39000", f"{tag} — 총 매출 카드", gross)
                check(payable.replace("₩", "").replace(",", "") == "32058", f"{tag} — 실지급 예정 카드", payable)
                check(rows == 1, f"{tag} — 명세서 목록 1장", rows)
                check(overflow(page) <= 0, f"{tag} — 가로 넘침 0px", overflow(page))

                page.locator("#payRows .pay-row").first.click()
                page.wait_for_selector(f"#payDetail-{statement_id} .doc-links a", timeout=20000)
                page.wait_for_timeout(400)
                detail = page.locator(f"#payDetail-{statement_id}")
                check(detail.count() == 1 and detail.is_visible(), f"{tag} — 명세서 상세 펼침")
                text = detail.inner_text()
                check("32,058" in text and "소득세" in text and "지방소득세" in text, f"{tag} — 상세에 실지급·원천징수(소득세·지방소득세) 표시", text[:80].replace("\n", " "))
                tick = page.inner_text("#pyEventNote")
                ev_rows = page.locator("#payEventRows .row").count()
                check(ev_rows >= 2, f"{tag} — 건별 수익 배분 목록", f"{ev_rows}건 · {tick}")
                links = page.locator(f"#payDetail-{statement_id} .doc-links a").count()
                check(links == 3, f"{tag} — 문서 링크 3개(인쇄·CSV·MD)", links)
                page.screenshot(path=f"{OUT}/{tag}-01-payouts.png", full_page=True)
                page.locator("#space").screenshot(path=f"{OUT}/{tag}-02-payouts-panel.png")
                if overflow(page) > 0:
                    fail(f"{tag} — 상세 펼친 뒤 넘침", overflow(page))
                ctx.close()

            # ── 3) 관리자 정산 관제
            ctx = b.new_context(viewport={"width": 1440, "height": 900})
            page = ctx.new_page()
            msgs = []
            console_all["admin-1440"] = msgs
            watch(page, msgs)
            page.goto(f"{ADM}?v={int(time.time())}", wait_until="networkidle", timeout=90000)
            page.wait_for_timeout(1000)
            if page.locator("#login:not(.hidden)").count() and page.locator("#loginForm").is_visible():
                page.fill("#keyInput", AK)
                page.click("#loginBtn")
                page.wait_for_selector("#app:not(.hidden)", timeout=30000)
            else:
                page.wait_for_selector("#app:not(.hidden)", timeout=30000)
            page.click('.nav-btn[data-view="settlements"]')
            page.wait_for_timeout(1800)
            check(page.locator("#view-settlements:not(.hidden)").count() == 1, "관리자 — 정산 · 배분 화면 열림")
            check(page.locator("#stlList table").count() == 1, "관리자 — 명세서 표 렌더")
            list_text = page.inner_text("#stlList")
            check(statement_no in list_text, "관리자 — 방금 만든 명세서 표시", statement_no)
            check("3.3% 원천징수" in list_text, "관리자 — 개인 3.3% 세무 구분 표시")
            check("KB국민은행" in list_text, "관리자 — 정산 계좌 표시")
            check(user["email"] in list_text, "관리자 — 수취인 이메일 표시", user["email"])
            check(overflow(page) <= 0, "admin-1440 — 가로 넘침 0px", overflow(page))
            page.screenshot(path=f"{OUT}/admin-1440-01-settlements.png", full_page=True)

            # 지급 확정
            page.click(f'[data-stlpay="{statement_id}"]')
            page.wait_for_selector("#stlPayGo", timeout=10000)
            page.fill("#stlPayRef", "KB-UI-E2E-001")
            page.fill("#stlPayMemo", "UI E2E 지급 확정")
            page.click("#stlPayGo")
            page.wait_for_timeout(2200)
            list_text = page.inner_text("#stlList")
            check("지급 완료" in list_text, "관리자 — 지급 확정 후 상태 paid")
            page.locator("#view-settlements").screenshot(path=f"{OUT}/admin-1440-02-paid.png")

            # 과금 기록 모달 → 저장 → 대기 목록 확인 → 취소
            page.on("dialog", lambda d: d.accept())
            page.click("#stlNewEvent")
            page.wait_for_selector("#stlEvSubmit", timeout=10000)
            page.select_option("#stlEvMember", value=user["id"])
            page.fill("#stlEvSubject", "모달 과금 테스트 (UI E2E)")
            page.fill("#stlEvUnits", "2")
            page.fill("#stlEvUnit", "10분")
            page.fill("#stlEvPrice", "3000")
            page.click("#stlEvSubmit")
            page.wait_for_timeout(2000)
            ev_text = page.inner_text("#stlEvents")
            check("모달 과금 테스트" in ev_text, "관리자 — 모달로 과금 기록")
            page.click('[data-evvoid]')
            page.wait_for_function("() => !document.querySelector('#stlEvents').innerText.includes('모달 과금 테스트')", timeout=20000)
            page.wait_for_timeout(300)
            ev_text = page.inner_text("#stlEvents")
            check("모달 과금 테스트" not in ev_text, "관리자 — 과금 취소 후 대기 목록에서 제거")
            errs = [m for m in msgs if m.startswith("error") or m.startswith("pageerror")]
            check(not errs, "admin-1440 — 콘솔 에러 0", errs[:2])
            ctx.close()

            # ── 4) 회원 화면에 지급 완료 반영
            ctx = b.new_context(viewport={"width": 1440, "height": 900})
            page = ctx.new_page()
            msgs = []
            console_all["member-1440"] = msgs
            watch(page, msgs)
            login(page, user["email"], user["password"])
            page.goto(ACC + "?tab=payouts", wait_until="networkidle", timeout=90000)
            page.wait_for_timeout(1500)
            paid = page.inner_text("#pyPaid")
            check(paid.replace("₩", "").replace(",", "") == "32058", "회원 — 지급 완료 카드 반영", paid)
            body = page.inner_text("#payRows")
            check("지급 완료" in body, "회원 — 명세서 상태 지급 완료")
            # 문서 링크 실제 동작 (인쇄용 HTML 새 탭)
            page.locator("#payRows .pay-row").first.click()
            page.wait_for_selector(f"#payDetail-{statement_id} .doc-links a", timeout=20000)
            page.wait_for_timeout(400)
            with ctx.expect_page(timeout=20000) as newp:
                page.locator(f"#payDetail-{statement_id} .doc-links a").first.click()
            doc = newp.value
            doc.wait_for_load_state("domcontentloaded", timeout=30000)
            doc_text = doc.content()
            check(statement_no in doc_text and "실지급액" in doc_text, "회원 — 명세서 인쇄 문서 열림", doc.title()[:40])
            doc.screenshot(path=f"{OUT}/member-1440-03-statement-doc.png", full_page=True)
            doc.close()
            errs = [m for m in msgs if m.startswith("error") or m.startswith("pageerror")]
            check(not errs, "member-1440 — 콘솔 에러 0", errs[:2])
            page.screenshot(path=f"{OUT}/member-1440-04-paid.png", full_page=True)
            ctx.close()

            b.close()

        for tag, msgs in console_all.items():
            errs = [m for m in msgs if m.startswith("error") or m.startswith("pageerror")]
            check(not errs, f"{tag} — 콘솔 에러 0", errs[:2])
    finally:
        cleanup(user["id"])

    left = rest("settlements?select=id&member_id=eq." + user["id"])
    check(left[0] == 200 and left[1] == [], "정리 — 임시 회원 데이터 삭제")
    left_ev = rest("billing_events?select=id&member_id=eq." + user["id"])
    check(left_ev[0] == 200 and left_ev[1] == [], "정리 — 임시 과금 삭제")

    passed = sum(1 for r in results if r["pass"])
    print(f"\n{passed}/{len(results)} PASS")
    print(json.dumps({"screens": sorted(os.listdir(OUT)), "failed": [r for r in results if not r["pass"]]}, ensure_ascii=False, indent=2))
    return 0 if passed == len(results) else 1


if __name__ == "__main__":
    sys.exit(main())
