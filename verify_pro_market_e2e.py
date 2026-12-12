#!/usr/bin/env python3
"""5단계-1 pro.aidodo.kr 실제 전문가 마켓 · 상담 · 정산 라이브 E2E.

임시 회원 2명(전문가 신청 A · 상담 고객 B)으로 라이브에서
  1) pro.aidodo.kr 미리보기 → [실제 마켓에 등록 신청] → DB pending
  2) cloud.aidodo.kr/admin/ 「전문가 마켓」 → [승인 · 마켓 게시]
  3) pro.aidodo.kr 마켓에 실카드 노출 → [AI 분신 상담하기] → 메시지 송수신
  4) [상담 종료 및 정산 기록] → biling_events 실제 생성
까지 확인하고, 테스트 데이터를 전량 삭제한다.

환경변수: SUPABASE_SERVICE_ROLE_KEY, PLATFORM_ADMIN_KEY
실행: python3 verify_pro_market_e2e.py [--keep]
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
PRO = "https://pro.aidodo.kr/"
ACC = "https://cloud.aidodo.kr/account/"
ADM = "https://cloud.aidodo.kr/admin/"
CHROME = "/workspace/tools/chrome-headless-shell-linux64/chrome-headless-shell"
OUT = "/workspace/work/pro-aidodo/screenshots/pro-market"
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
    email = f"{label}-{int(time.time())}-{random.randint(100,999)}@example.com"
    pw = "E2e!" + "".join(random.choices(string.ascii_letters + string.digits, k=12))
    st, d = http(f"{SB}/auth/v1/admin/users", "POST", {"email": email, "password": pw, "email_confirm": True}, SBH)
    if st >= 300 or not d.get("id"):
        raise RuntimeError(f"user create failed {st} {str(d)[:200]}")
    return {"id": d["id"], "email": email, "password": pw}


def cleanup(users, expert_ids):
    for eid in expert_ids:
        st, rows = rest(f"pro_consultations?select=id&expert_id=eq.{eid}")
        if st == 200:
            for row in rows or []:
                rest(f"pro_consultation_messages?consultation_id=eq.{row['id']}", "DELETE")
        rest(f"pro_consultations?expert_id=eq.{eid}", "DELETE")
        rest(f"pro_experts?id=eq.{eid}", "DELETE")
    for u in users:
        cid = rest(f"pro_consultations?select=id&customer_member_id=eq.{u['id']}")
        if cid[0] == 200:
            for row in cid[1] or []:
                rest(f"pro_consultation_messages?consultation_id=eq.{row['id']}", "DELETE")
        rest(f"pro_consultations?customer_member_id=eq.{u['id']}", "DELETE")
        rest(f"pro_experts?member_id=eq.{u['id']}", "DELETE")
        rest(f"billing_events?member_id=eq.{u['id']}", "DELETE")
        rest(f"member_sessions?member_id=eq.{u['id']}", "DELETE")
        http(f"{SB}/auth/v1/admin/users/{u['id']}", "DELETE", None, SBH)


def watch(page, bucket):
    page.on("console", lambda m: bucket.append(f"{m.type}: {m.text[:200]}") if m.type in ("error", "warning") else None)
    page.on("pageerror", lambda e: bucket.append(f"pageerror: {str(e)[:200]}"))


def overflow(page):
    return page.evaluate("document.documentElement.scrollWidth - window.innerWidth")


def login(page, email, pw):
    page.goto(ACC, wait_until="networkidle", timeout=90000)
    page.wait_for_timeout(700)
    if page.locator("#loginEmail").count() and page.locator("#loginEmail").is_visible():
        page.fill("#loginEmail", email)
        page.fill("#loginPassword", pw)
        page.click("#loginSubmit")
        page.wait_for_selector("#dashView:not(.hidden)", timeout=30000)
    page.wait_for_timeout(500)


def main():
    if not SR or not AK:
        print("SUPABASE_SERVICE_ROLE_KEY / PLATFORM_ADMIN_KEY 가 필요합니다.")
        return 2

    expert_user = create_user("e2e-pro-expert")
    buyer_user = create_user("e2e-pro-buyer")
    users = [expert_user, buyer_user]
    expert_ids = []
    name = f"도배 기술자 E2E {int(time.time()) % 100000}"
    slug = None
    consult_id = None
    print("임시 회원 A(전문가):", expert_user["email"])
    print("임시 회원 B(고객):", buyer_user["email"])

    try:
        with sync_playwright() as p:
            b = p.chromium.launch(executable_path=CHROME)

            # ── 1) 전문가 신청 (pro.aidodo.kr / 로그인 A)
            ctx = b.new_context(viewport={"width": 1440, "height": 900}, device_scale_factor=1)
            page = ctx.new_page()
            msgs = []
            console_all["pro-1440"] = msgs
            watch(page, msgs)
            login(page, expert_user["email"], expert_user["password"])
            page.goto(PRO + "?lang=ko#preview", wait_until="networkidle", timeout=90000)
            page.wait_for_timeout(1200)
            page.fill("#twinName", name)
            page.select_option("#twinCat", label="생활 · 시공(도배·장판)")
            page.fill("#twinPrice", "5,000원")
            page.fill("#twinKnow", "24평 기준 도배·장판 견적. 현장 사진 6장과 일정만 있으면 견적표와 일정 2안을 만듭니다. 12년 경력.")
            page.check('input[name="twinWho"][value="person"]')
            page.check('input[name="twinBill"][value="time"]')
            page.check("#twinAgree", force=True)
            page.click("#twinApply")
            page.wait_for_function(
                "() => document.querySelector('#twinApplyMsg') && document.querySelector('#twinApplyMsg').textContent.includes('접수')",
                timeout=30000,
            )
            apply_msg = page.inner_text("#twinApplyMsg")
            check("접수" in apply_msg and "관리자 승인" in apply_msg, "pro — 실제 마켓 등록 신청 접수", apply_msg[:90])
            page.screenshot(path=f"{OUT}/pro-1440-01-apply.png", full_page=True)

            st, rows = rest(f"pro_experts?select=*&member_id=eq.{expert_user['id']}")
            check(st == 200 and len(rows) == 1, "DB — 신청이 pro_experts 에 저장", len(rows) if st == 200 else st)
            if not rows:
                raise RuntimeError("apply row missing")
            ex = rows[0]
            expert_ids.append(ex["id"])
            slug = ex["slug"]
            check(ex["status"] == "pending" and ex["member_id"] == expert_user["id"], "DB — status=pending · member_id(수취인) 연결", ex["status"])
            check(ex["rate_amount"] == 5000 and ex["rate_mode"] == "time", "DB — 요금 5,000원/10분 저장", f"{ex['rate_amount']} {ex['rate_mode']}")

            # 공개 카탈로그에는 아직 없어야 한다.
            st, cat = api("/v1/pro/experts")
            check(all(x["slug"] != slug for x in cat.get("experts", [])), "공개 카탈로그 — 승인 전 미노출")
            ctx.close()

            # ── 2) 관리자 승인 (/admin/ 키 모드)
            ctx = b.new_context(viewport={"width": 1440, "height": 900})
            page = ctx.new_page()
            msgs = []
            console_all["admin-1440"] = msgs
            watch(page, msgs)
            page.goto(f"{ADM}?v={int(time.time())}", wait_until="networkidle", timeout=90000)
            page.wait_for_timeout(900)
            if page.locator("#login:not(.hidden)").count() and page.locator("#loginForm").is_visible():
                page.fill("#keyInput", AK)
                page.click("#loginBtn")
                page.wait_for_selector("#app:not(.hidden)", timeout=30000)
            page.click('.nav-btn[data-view="pro"]')
            page.wait_for_timeout(1800)
            check(page.locator("#view-pro:not(.hidden)").count() == 1, "admin — 전문가 마켓 화면 열림")
            body_txt = page.inner_text("#proExpertList")
            check(name in body_txt, "admin — 신청 카드가 심사 목록에 표시", name)
            check("승인 대기" in body_txt, "admin — 상태 승인 대기")
            check(str(expert_user["id"])[:8] in body_txt, "admin — 정산 수취인 연결 표시", str(expert_user["id"])[:8])
            page.screenshot(path=f"{OUT}/admin-1440-01-pro-pending.png", full_page=True)

            page.click(f'[data-proapprove="{ex["id"]}"]')
            page.wait_for_timeout(2200)
            body_txt = page.inner_text("#proExpertList")
            check("게시 중" in body_txt, "admin — 승인 후 게시 중", body_txt[:60].replace("\n", " "))
            page.screenshot(path=f"{OUT}/admin-1440-02-pro-approved.png", full_page=True)

            st, rows = rest(f"pro_experts?select=*&id=eq.{ex['id']}")
            check(st == 200 and rows and rows[0]["status"] == "approved", "DB — status=approved", rows[0]["status"] if rows else st)
            errs = [m for m in msgs if m.startswith("error") or m.startswith("pageerror")]
            check(not errs, "admin — 콘솔 에러 0", errs[:2])
            ctx.close()

            # ── 3) 고객 상담 (pro.aidodo.kr / 로그인 B)
            ctx = b.new_context(viewport={"width": 1440, "height": 900})
            page = ctx.new_page()
            msgs = []
            console_all["pro-buyer-1440"] = msgs
            watch(page, msgs)
            page.on("dialog", lambda d: d.accept())
            login(page, buyer_user["email"], buyer_user["password"])
            page.goto(PRO + "?lang=ko#market", wait_until="networkidle", timeout=90000)
            page.wait_for_selector(f'[data-consult="{slug}"]', timeout=30000)
            page.wait_for_timeout(600)
            market = page.inner_text("#mktGrid")
            check(name in market, "pro — 승인 전문가 카드가 마켓에 노출", slug)
            check("실제 게시" in page.inner_text(".mkt-flag"), "pro — '실제 게시 N명' 표기", page.inner_text(".mkt-flag")[:60])
            check(page.locator(f'[data-consult="{slug}"]').count() == 1, "pro — [AI 분신 상담하기] 버튼")
            page.screenshot(path=f"{OUT}/pro-1440-02-market-live.png", full_page=True)

            page.click(f'[data-consult="{slug}"]')
            page.wait_for_selector("#consultSheet:not([hidden])", timeout=20000)
            page.wait_for_selector("#consultMeta .consult-badge", timeout=20000)
            page.wait_for_timeout(400)
            meta = page.inner_text("#consultMeta")
            check("정산 기록 상담" in meta, "상담 — 로그인 회원은 정산 기록 상담(billable)", meta[:60])
            check("5,000" in meta, "상담 — 요금 5,000원/10분 표시", meta[:80])
            page.screenshot(path=f"{OUT}/pro-1440-03-consult.png", full_page=True)
            page.fill("#consultInput", "24평 아파트 도배·장판이고 다음 주 화요일까지 필요합니다. 현장 사진 4장 있습니다. 문서로 견적 받고 싶습니다.")
            page.click("#consultSend")
            page.wait_for_function(
                "() => document.querySelectorAll('#consultMsgs .consult-msg').length >= 3",
                timeout=30000,
            )
            msgs_txt = page.inner_text("#consultMsgs")
            check("확인했습니다" in msgs_txt, "상담 — AI 분신이 고객 말에 응답", msgs_txt.split("\n")[-2][:60])
            check("5,000" in page.inner_text("#consultTimer") or "5,000" in page.inner_text("body"), "상담 — 경과·예상 금액 표시")
            page.wait_for_timeout(1200)

            page.click("#consultEnd")
            page.wait_for_function(
                "() => document.querySelector('#consultStatus') && (document.querySelector('#consultStatus').textContent.includes('정산 원장') || document.querySelector('#consultStatus').textContent.includes('종료'))",
                timeout=40000,
            )
            page.wait_for_timeout(600)
            status = page.inner_text("#consultStatus")
            check("정산 원장" in status, "상담 종료 — 정산 원장 기록 안내", status[:80])
            sys_txt = page.inner_text("#consultMsgs")
            check("정산 원장 기록 완료" in sys_txt, "상담 종료 — 요약에 원장 기록·수취인 몫 표시", sys_txt.split("상담 종료")[-1][:100].replace("\n", " "))
            page.screenshot(path=f"{OUT}/pro-1440-04-settled.png", full_page=True)

            st, cons = rest(f"pro_consultations?select=*&customer_member_id=eq.{buyer_user['id']}&order=created_at.desc&limit=1")
            check(st == 200 and cons and cons[0]["status"] == "completed", "DB — 상담 completed", cons[0]["status"] if cons else st)
            if cons:
                consult_id = cons[0]["id"]
                check(cons[0]["billing_status"] == "recorded", "DB — billing_status=recorded", cons[0]["billing_status"])
                ev_id = cons[0]["billing_event_id"]
                check(bool(ev_id), "DB — billing_event_id 연결")
                st, evs = rest(f"billing_events?select=*&id=eq.{ev_id}")
                check(st == 200 and len(evs) == 1, "DB — billing_events 실제 1건")
                if evs:
                    ev = evs[0]
                    check(ev["member_id"] == expert_user["id"], "과금 — 수취인=전문가 member_id", ev["member_id"][:8])
                    check(ev["site"] == "pro" and ev["kind"] == "consult", "과금 — site=pro · kind=consult", f"{ev['site']}/{ev['kind']}")
                    check(ev["event_key"] == f"pro-consult-{consult_id}", "과금 — event_key 멱등 키", ev["event_key"])
                    check(ev["gross_amount"] == 5000, "과금 — 공급가액 5,000원(1단위×5,000)", ev["gross_amount"])
                    check(ev["fee_amount"] == 750 and ev["net_amount"] == 4250, "과금 — 수수료 15% 750원 · 수취인 몫 4,250원", f"{ev['fee_amount']}/{ev['net_amount']}")
                    check(ev["ref_type"] == "pro_consultation" and ev["ref_id"] == consult_id, "과금 — 상담 세션 참조", ev["ref_id"])

            errs = [m for m in msgs if m.startswith("error") or m.startswith("pageerror")]
            check(not errs, "pro buyer — 콘솔 에러 0", errs[:2])
            check(overflow(page) <= 0, "pro-1440 — 가로 넘침 0px", overflow(page))
            ctx.close()

            # ── 4) 모바일 390 레이아웃
            ctx = b.new_context(viewport={"width": 390, "height": 844}, device_scale_factor=1)
            page = ctx.new_page()
            msgs = []
            console_all["pro-390"] = msgs
            watch(page, msgs)
            page.on("dialog", lambda d: d.accept())
            page.goto(PRO + "?lang=ko#market", wait_until="networkidle", timeout=90000)
            page.wait_for_selector(f'[data-consult="{slug}"]', timeout=30000)
            page.wait_for_timeout(800)
            check(overflow(page) <= 0, "pro-390 — 마켓 가로 넘침 0px", overflow(page))
            page.screenshot(path=f"{OUT}/pro-390-01-market.png", full_page=True)
            page.click(f'[data-consult="{slug}"]')
            page.wait_for_selector("#consultSheet:not([hidden])", timeout=20000)
            page.wait_for_timeout(700)
            check(overflow(page) <= 0, "pro-390 — 상담 드로어 가로 넘침 0px", overflow(page))
            page.screenshot(path=f"{OUT}/pro-390-02-consult.png", full_page=True)
            check("체험 상담" in page.inner_text("#consultMeta"), "pro-390 — 게스트는 체험 상담(과금 없음)", page.inner_text("#consultMeta")[:40])
            page.click("#consultEnd")
            page.wait_for_timeout(2000)
            st, gcons = rest(f"pro_consultations?select=*&expert_slug=eq.{slug}&customer_member_id=is.null&order=created_at.desc&limit=1")
            check(st == 200 and gcons and gcons[0]["mode"] == "demo", "DB — 게스트 상담 mode=demo", gcons[0]["mode"] if gcons else st)
            check(gcons and gcons[0]["status"] == "completed" and gcons[0]["billing_status"] == "none", "DB — 게스트 종료는 과금 기록 없음(none)", gcons[0]["billing_status"] if gcons else "")
            errs = [m for m in msgs if m.startswith("error") or m.startswith("pageerror")]
            check(not errs, "pro-390 — 콘솔 에러 0", errs[:2])
            ctx.close()

            b.close()

        for tag, m in console_all.items():
            errs = [x for x in m if x.startswith("error") or x.startswith("pageerror")]
            check(not errs, f"{tag} — 콘솔 에러 0(최종)", errs[:2])
    finally:
        if "--keep" not in sys.argv:
            cleanup(users, expert_ids)
        else:
            print("--keep: 테스트 데이터 유지")

    left = rest(f"pro_experts?select=id&member_id=eq.{expert_user['id']}")
    check(left[0] == 200 and left[1] == [], "정리 — 임시 전문가 삭제")
    left2 = rest(f"billing_events?select=id&member_id=eq.{expert_user['id']}")
    check(left2[0] == 200 and left2[1] == [], "정리 — 임시 과금 삭제")

    passed = sum(1 for r in results if r["pass"])
    print(f"\n{passed}/{len(results)} PASS")
    print(json.dumps({"screens": sorted(os.listdir(OUT)), "failed": [r for r in results if not r["pass"]]}, ensure_ascii=False, indent=2))
    return 0 if passed == len(results) else 1


if __name__ == "__main__":
    sys.exit(main())
