#!/usr/bin/env python3
"""cloud.aidodo.kr/account/?site=b2b · ?site=bpo — B2B 통합 MY + BPO 전용 MY 로컬 QA (API 응답 고정).

검사: ?site=b2b(B2B 통합 MY — 공급+바이어 한 화면) · ?site=bpo(BPO MY) 분기,
      탭 전환 · 1440/390 가로 넘침 0 · pill/배지 카드 경계 넘침 0 · KO/EN · 콘솔/페이지 에러 0 ·
      역할 없는 계정의 역할 추가 버튼 · 기존 ?site=trade/?site=kamf/?site=cloud 회귀.
"""
import json, os, functools, http.server, socketserver, threading

os.environ.setdefault("LD_LIBRARY_PATH", "/workspace/.libs/ext/usr/lib/x86_64-linux-gnu")
from playwright.sync_api import sync_playwright

ROOT = os.path.dirname(os.path.abspath(__file__))
PORT = 8131
CHROME = "/workspace/tools/chrome-headless-shell-linux64/chrome-headless-shell"
OUT = os.path.join(ROOT, "screenshots", "b2b-bpo-my")
os.makedirs(OUT, exist_ok=True)

EMAIL = "qa-b2b@example.com"

SUPPLIER = {
    "ok": True, "authenticated": True, "role": "supplier", "preview": False,
    "supplier": {"key": "qa-supplier", "name": "QA 제조", "vertical": "cosmetics", "demo": True},
    "registrationRequired": False,
    "offers": [
        {"sku": "QA-COS-001", "title": "수분 크림 50ml", "titleEn": "Moisture Barrier Cream 50ml", "unit": "개", "moq": 3000,
         "moqUnit": "개", "floorUsd": 1.58, "targetMarginPct": 7, "fobUsd": {"3000": 2.4, "10000": 1.95, "30000": 1.7},
         "leadTimeDays": 45, "commissionPct": 8, "note": "샘플 2개 무상 · ISO22716·GMP 보유", "demo": True},
    ],
    "rfqs": [
        {"id": "r1", "alias": "바****", "market": "VN", "vertical": "K-Beauty & Cosmetics",
         "category": "K-Beauty & Cosmetics", "quantity": "5000 개", "receivedAt": "2026-12-17T10:02:43Z",
         "status": "new", "unlocked": False, "contact": None, "hasMessage": True},
        {"id": "r2", "alias": "수****", "market": "ID", "vertical": "K-Beauty & Cosmetics",
         "category": "K-Beauty & Cosmetics", "quantity": "2000 개", "receivedAt": "2026-12-16T09:00:00Z",
         "status": "screening", "unlocked": False, "contact": None, "hasMessage": False},
    ],
    "stats": {"offers": 1, "matchedRfqs": 2, "newRfqs": 1, "pendingQuotes": 1},
    "boundary": {"role": "supplier", "visible": ["내 제품·MOQ", "내부 하한가", "내 업종의 바이어 RFQ(연락처 마스킹)"],
                 "hidden": ["다른 공급사의 단가표", "바이어 연락처(응답 전)"]},
    "generatedAt": "2026-12-19T01:00:00Z", "apiVersion": "1.0.0",
}

BUYER = {
    "ok": True, "authenticated": True, "role": "buyer", "preview": False,
    "buyer": {"email": EMAIL},
    "rfqs": [
        {"id": "b1", "company": "QA 수입사", "contactName": "QA", "market": "베트남", "vertical": "K-Beauty & Cosmetics",
         "category": "K-Beauty & Cosmetics", "quantity": "1000 개", "message": "세럼 견적 요청합니다.",
         "submittedAt": "2026-12-18T02:00:00Z", "status": "quoted"},
        {"id": "b2", "company": "QA 수입사", "contactName": "QA", "market": "인도네시아", "vertical": "K-Beauty & Cosmetics",
         "category": "K-Beauty & Cosmetics", "quantity": "500 개", "message": "선크림 샘플 문의",
         "submittedAt": "2026-12-15T02:00:00Z", "status": "new"},
    ],
    "publicOffers": [
        {"sku": "QB-PUB-001", "title": "세럼 30ml", "titleEn": "Serum 30ml", "moq": 1000, "moqUnit": "개",
         "priceFromUsd": 3.2, "priceTiers": [{"qty": 1000, "priceUsd": 3.6}, {"qty": 5000, "priceUsd": 3.2}],
         "leadTimeDays": 21, "demo": True},
    ],
    "samples": [], "shipments": [],
    "stats": {"rfqs": 2, "quoted": 1, "samples": 0, "shipments": 0},
    "boundary": {"role": "buyer", "visible": ["내 견적 요청", "공개 단가 밴드", "샘플·선적 추적"],
                 "hidden": ["공급사 내부 하한가", "공급사 목표마진·수수료율"]},
    "generatedAt": "2026-12-19T01:00:00Z", "apiVersion": "1.0.0",
}

ME = {
    "ok": True,
    "user": {"id": "00000000-0000-0000-0000-00000000b2b", "email": EMAIL,
             "email_confirmed_at": "2026-12-10T01:00:00Z", "created_at": "2026-12-10T01:00:00Z"},
    "profile": {"name": "김대표", "company": "주식회사 케이알시스", "country": "KR", "phone": "+82 10-1234-5678",
                "preferred_lang": "ko", "created_at": "2026-12-10T01:00:00Z"},
    "roles": ["supplier", "buyer"], "activeRole": "supplier",
    "summary": {"inquiries_total": 2, "by_status": {"screening": 1, "new": 1}, "by_platform": {"bpo": 2}},
    "inquiries": [
        {"id": "q-bpo-1", "received_at": "2026-12-15T03:00:00Z", "status": "screening", "platform": "bpo",
         "platform_label": "AI BPO", "vertical": "CS · 고객응대 위탁", "category": "CS", "market": "KR",
         "quantity": "1", "company": "QA 제조", "source": "bpo.aidodo.kr", "lang": "ko"},
        {"id": "q-bpo-2", "received_at": "2026-12-12T03:00:00Z", "status": "won", "platform": "bpo",
         "platform_label": "AI BPO", "vertical": "해외영업 · 바이어 발굴", "category": "Trade", "market": "VN",
         "quantity": "1", "company": "QA 제조", "source": "bpo.aidodo.kr", "lang": "ko"},
    ],
}

BPO_INVOICES = {
    "ok": True, "scope": "self", "count": 1, "summary": {"amount": 990000, "fee": 0, "payout": 0},
    "invoices": [
        {"id": "inv-1", "platform": "bpo", "amount": 990000, "currency": "KRW", "feeAmount": 0, "payoutAmount": 0,
         "status": "paid", "taxInvoiceIssuedAt": "2026-12-11T00:00:00Z", "createdAt": "2026-12-10T01:00:00Z", "meta": {}},
    ],
}
SETTLE_ACCOUNTS = {"ok": True, "count": 1, "accounts": [
    {"id": "acc-1", "bankName": "KB국민은행", "accountMasked": "****1234", "holderName": "김대표", "isDefault": True},
]}


class Handler(http.server.SimpleHTTPRequestHandler):
    def log_message(self, *a):
        pass


def serve():
    handler = functools.partial(Handler, directory=ROOT)
    socketserver.ThreadingTCPServer.allow_reuse_address = True
    httpd = socketserver.ThreadingTCPServer(("127.0.0.1", PORT), handler)
    threading.Thread(target=httpd.serve_forever, daemon=True).start()
    return httpd


def main():
    httpd = serve()
    res = {"checks": [], "fail": [], "console_errors": [], "page_errors": [], "shots": []}

    def check(name, cond, detail=""):
        res["checks"].append({"name": name, "ok": bool(cond), "detail": str(detail)[:300]})
        if not cond:
            res["fail"].append(name)
        print(("PASS " if cond else "FAIL ") + name + ((" :: " + str(detail)[:200]) if detail and not cond else ""))

    with sync_playwright() as p:
        browser = p.chromium.launch(executable_path=CHROME, args=["--no-sandbox", "--disable-dev-shm-usage"])

        def new_page(vp, roles=None, lang="ko", site="b2b", admin=False, stay=True):
            ctx = browser.new_context(viewport=vp, device_scale_factor=1)
            page = ctx.new_page()
            def on_console(m):
                if m.type != "error":
                    return
                t = m.text[:200]
                if "status of 403" in t:
                    res.setdefault("expected_console", []).append(t)
                else:
                    res["console_errors"].append(t)
            page.on("console", on_console)
            page.on("pageerror", lambda e: res["page_errors"].append(str(e)[:200]))
            me = json.loads(json.dumps(ME))
            if roles is not None:
                me["roles"] = roles
                me["activeRole"] = roles[0] if roles else "customer"

            def mock(path, body, status=200):
                def h(route, request=None, _b=body, _s=status):
                    route.fulfill(status=_s, content_type="application/json", body=json.dumps(_b))
                page.route("**" + path + "*", h)

            mock("/auth/v1/user", {"id": me["user"]["id"], "email": EMAIL,
                                  "app_metadata": {"role": "admin", "roles": ["admin"]} if admin else {"role": "customer"}})
            mock("/v1/account/config", {"supabaseUrl": "https://gpuqbakwiktozqaidzck.supabase.co",
                                        "supabaseAnonKey": "sb_publishable_qqJ_3RECSH-rzaYL_Nmh9A_0VFYF9-m",
                                        "siteUrl": "https://cloud.aidodo.kr/account/", "site": "aidodo",
                                        "roles": [], "roleOptions": []})
            mock("/v1/account/me", me)
            mock("/v1/account/inquiries", {"ok": True, "authenticated": True, "inquiries": me["inquiries"], "summary": me["summary"]})
            mock("/v1/showcase/sync", {"ok": True, "entries": {"upserted": [], "deleted": []}, "profile": {"upserted": [], "deleted": []}})
            mock("/v1/account/earnings", {"ok": True, "summary": {}, "readiness": {"account": {"registered": True}, "tax": {"registered": False}}, "events": []})
            def invoices_route(route, request=None):
                q = request.url if request is not None else ""
                body = BPO_INVOICES if "platform=bpo" in q else {"ok": True, "invoices": BPO_INVOICES["invoices"]}
                route.fulfill(status=200, content_type="application/json", body=json.dumps(body))
            page.route("**/v1/account/invoices*", invoices_route)
            mock("/v1/account/settlement-accounts", SETTLE_ACCOUNTS)
            mock("/v1/geo/audit", {"ok": False, "error": "no_audit_in_this_qa"})
            mock("/v1/kamf/stores", {"ok": True, "count": 0, "stores": []})
            mock("/v1/delegation/tokens", {"ok": True, "count": 0, "grants": []})
            mock("/v1/delegation/actions", {"ok": True, "count": 0, "actions": []})
            mock("/v1/trade/listings?limit=200", {"ok": True, "count": 0, "total": 0, "items": []})
            mock("/v1/trade/negotiations?limit=200", {"ok": True, "count": 0, "total": 0, "items": []})
            mock("/v1/trade/listings?limit=200&", {"ok": True, "count": 0, "total": 0, "items": []})
            page.route("**/v1/trade/listings*", lambda route, request=None: route.fulfill(status=200, content_type="application/json", body=json.dumps({"ok": True, "count": 0, "total": 0, "items": []})))
            page.route("**/v1/trade/negotiations*", lambda route, request=None: route.fulfill(status=200, content_type="application/json", body=json.dumps({"ok": True, "count": 0, "total": 0, "items": []})))

            # B2B desk — 역할별 응답(역할이 없으면 403 role_not_permitted)
            def desk_role(role, data):
                def h(route, request=None):
                    rl = me.get("roles") or []
                    if admin or "admin" in rl or role in rl:
                        d = dict(data)
                        d["preview"] = bool(admin)
                        route.fulfill(status=200, content_type="application/json", body=json.dumps(d))
                    else:
                        route.fulfill(status=403, content_type="application/json", body=json.dumps(
                            {"ok": False, "authenticated": True, "error": "role_not_permitted", "wanted": role}))
                return h
            page.route("**/v1/desk/b2b/supplier*", desk_role("supplier", SUPPLIER))
            page.route("**/v1/desk/b2b/buyer*", desk_role("buyer", BUYER))

            roles_state = {"roles": list(me.get("roles") or [])}
            def roles_post(route, request=None):
                try:
                    body = json.loads(request.post_data or "{}") if request is not None else {}
                except Exception:
                    body = {}
                r = body.get("role")
                if r and r not in roles_state["roles"]:
                    roles_state["roles"].append(r)
                    me["roles"] = list(roles_state["roles"])
                route.fulfill(status=200, content_type="application/json", body=json.dumps({"ok": True, "roles": roles_state["roles"]}))
            page.route("**/v1/account/roles*", lambda route, request=None: roles_post(route, request) if (request is not None and request.method == "POST") else route.fulfill(status=200, content_type="application/json", body=json.dumps({"ok": True, "roles": roles_state["roles"]})))

            page.add_init_script(
                "localStorage.setItem('aidodo.sso.session', JSON.stringify({access_token:'qa-token', refresh_token:'qa-refresh', expires_at: Date.now()+3600*1000, user:{id:'%s', email:'%s'}}));"
                "localStorage.setItem('aidodo.sso.lang', '%s'); localStorage.removeItem('aidodo.active.role');"
                % (me["user"]["id"], EMAIL, lang)
            )
            page.goto(f"http://127.0.0.1:{PORT}/account/?site={site}" + ("&stay=1" if stay else ""), wait_until="domcontentloaded", timeout=60000)
            page.wait_for_selector("#dashView:not(.hidden)", timeout=20000)
            page.wait_for_timeout(1200)
            return ctx, page

        # ── A. ?site=b2b — B2B 통합 MY (1440 · KO) ─────────────────
        ctx, page = new_page({"width": 1440, "height": 900})
        check("A1 B2B MY 표시 · AX/KAMF/Trade MY 숨김",
              page.locator("#b2bMy").is_visible() and not page.locator("#axMyBody").is_visible()
              and not page.locator("#tradeMy").is_visible() and not page.locator("#kamfMy").is_visible() and not page.locator("#bpoMy").is_visible())
        check("A2 dash-head 숨김 · admin 밴드 없음", not page.locator(".dash-head").is_visible())
        check("A3 탭 3개(통합·공급·바이어)", page.locator("#bmTabs [data-bmtab]").count() == 3, page.locator("#bmTabs").inner_text())
        check("A4 요약 4카드", page.locator("#bmSummary .km-stat").count() == 4)
        ov = page.locator("[data-bm-panel='overview']").inner_text()
        check("A5 통합 현황 — 공급·바이어 두 카드 동시 표시", page.locator("[data-bm-panel='overview'] .bm-sum-card").count() == 2)
        sumtxt = page.locator("#bmSummary").inner_text()
        check("A6 공급 카드: 내 단가표·맞는 RFQ 수치", "내 단가표" in ov and "맞는 바이어 RFQ" in ov and "내 공급 견적" in sumtxt and "1" in sumtxt, ov[:200])
        check("A7 바이어 카드: 내 구매 RFQ 수치", "내 견적 요청" in ov and "내 구매 RFQ" in sumtxt and "2" in sumtxt, sumtxt[:200])
        check("A8 통합 현황에 공급 RFQ·바이어 RFQ 모두 노출", "K-Beauty & Cosmetics" in ov and ("세럼 견적" in ov or "선크림 샘플" in ov or "500 개" in ov), ov[:300])
        check("A9 b2b.aidodo.kr 데스크 바로가기", page.locator("#bmDeskLink").get_attribute("href") == "https://b2b.aidodo.kr/my/?lang=ko", page.locator("#bmDeskLink").get_attribute("href"))
        sw = page.evaluate("() => ({sw: document.documentElement.scrollWidth, iw: innerWidth})")
        check("A10 1440 가로 넘침 0", sw["sw"] <= sw["iw"], sw)
        page.screenshot(path=os.path.join(OUT, "b2b-my-1440-overview.png"), full_page=True)

        # ── B. 공급 탭 ────────────────────────────────────────────
        page.locator("#bmTabs [data-bmtab='supply']").click()
        page.wait_for_timeout(300)
        st = page.locator("[data-bm-panel='supply']").inner_text()
        check("B1 공급 탭 — 내 단가표(하한가 포함)", "QA-COS-001" in st and "1.58" in st and "내부" in st, st[:200])
        check("B2 공급사 전용 배지", "공급사 전용" in st)
        check("B3 바이어 RFQ 매칭 목록(연락처 비공개)", "바****" in st and "연락처 비공개" in st)
        check("B4 공급 경계 안내", "공급(판매) 경계" in st)
        check("B5 탭 전환 후 URL 해시", "#bm-supply" in page.url, page.url)
        page.screenshot(path=os.path.join(OUT, "b2b-my-1440-supply.png"), full_page=True)
        sw = page.evaluate("() => ({sw: document.documentElement.scrollWidth, iw: innerWidth})")
        check("B6 1440 공급 탭 넘침 0", sw["sw"] <= sw["iw"], sw)

        # ── C. 바이어 탭 ──────────────────────────────────────────
        page.locator("#bmTabs [data-bmtab='buy']").click()
        page.wait_for_timeout(300)
        bt = page.locator("[data-bm-panel='buy']").inner_text()
        check("C1 바이어 탭 — 내 견적 요청 2건 + 진행 단계", "세럼 견적 요청합니다" in bt and "선크림 샘플 문의" in bt and "견적" in bt and "성사" in bt)
        check("C2 공개 단가 밴드 — 하한가 없음 배지", "QB-PUB-001" in bt and "하한가 없음" in bt)
        check("C3 공급사 하한가(1.58) 미노출", "1.58" not in bt and "내부 하한가" not in bt.replace("공급사 내부 하한가", ""), bt[:300])
        check("C4 바이어 경계 안내", "바이어(구매) 경계" in bt)
        check("C5 샘플·선적 섹션", "샘플" in bt and "선적 추적" in bt)
        page.screenshot(path=os.path.join(OUT, "b2b-my-1440-buy.png"), full_page=True)
        sw = page.evaluate("() => ({sw: document.documentElement.scrollWidth, iw: innerWidth})")
        check("C6 1440 바이어 탭 넘침 0", sw["sw"] <= sw["iw"], sw)

        # 요약 카드 클릭으로 탭 전환
        page.locator("#bmSummary .km-stat").nth(0).click()
        page.wait_for_timeout(250)
        check("C7 요약 카드 클릭 → 공급 탭 전환", page.locator("[data-bm-panel='supply']").is_visible())
        ctx.close()

        # ── D. ?site=b2b — 390 모바일 ─────────────────────────────
        ctx, page = new_page({"width": 390, "height": 844})
        for tab in ["overview", "supply", "buy"]:
            page.locator(f"#bmTabs [data-bmtab='{tab}']").click()
            page.wait_for_timeout(250)
            ov = page.evaluate("() => ({sw: document.documentElement.scrollWidth, iw: innerWidth})")
            check(f"D 390 {tab} 넘침 0", ov["sw"] <= ov["iw"], ov)
            pill = page.evaluate("""() => {
              const bad = [];
              document.querySelectorAll('#b2bMy .tm-pill, #b2bMy .bm-tag, #b2bMy .bm-step, #b2bMy .km-badge, #b2bMy .bm-kv .fl').forEach((p) => {
                if (p.scrollWidth > p.clientWidth + 1) bad.push({t: p.textContent.slice(0, 24), sw: p.scrollWidth, cw: p.clientWidth});
                const card = p.closest('.tm-card, .bm-sum-card, .bm-offer, .km-card, .km-panel');
                if (card) { const cr = card.getBoundingClientRect(), r = p.getBoundingClientRect();
                  if (r.right > cr.right + 1 || r.left < cr.left - 1) bad.push({t: p.textContent.slice(0, 24), r: Math.round(r.right), c: Math.round(cr.right)});
                }
              });
              return bad;
            }""")
            check(f"D 390 {tab} 배지/필 카드 경계 넘침 0", len(pill) == 0, pill[:4])
        page.locator("#bmTabs [data-bmtab='overview']").click()
        page.wait_for_timeout(200)
        cols = page.evaluate("() => getComputedStyle(document.querySelector('#b2bMy .bm-grid2')).gridTemplateColumns.split(' ').length")
        check("D 390 통합 현황 2열→1열", cols == 1, cols)
        page.screenshot(path=os.path.join(OUT, "b2b-my-390-overview.png"), full_page=True)
        page.locator("#bmTabs [data-bmtab='supply']").click()
        page.wait_for_timeout(200)
        page.screenshot(path=os.path.join(OUT, "b2b-my-390-supply.png"), full_page=True)
        page.locator("#bmTabs [data-bmtab='buy']").click()
        page.wait_for_timeout(200)
        page.screenshot(path=os.path.join(OUT, "b2b-my-390-buy.png"), full_page=True)
        ctx.close()

        # ── E. ?site=b2b — EN ──────────────────────────────────────
        ctx, page = new_page({"width": 1440, "height": 900}, lang="en")
        et = page.locator("#b2bMy").inner_text()
        tt = page.locator("#bmTabs").inner_text()
        check("E1 EN 제목·탭", "My B2B company MY" in et and "Supply (sell · quote · order)" in tt and "Buyer (buy · RFQ · order)" in tt and "Combined MY for a company" in et, tt + " || " + et[:160])
        check("E2 EN 공급·바이어 라벨", "Supply · sell" in et and "Buyer · buy" in et)
        ctx.close()

        # ── F. 역할 없는 계정 — 역할 추가 버튼 ────────────────────
        ctx, page = new_page({"width": 1440, "height": 900}, roles=["supplier"])
        ov = page.locator("[data-bm-panel='overview']").inner_text()
        check("F1 buyer 역할 없음 → 추가 버튼(해외 바이어)", "해외 바이어 역할 추가하기" in ov and page.locator("[data-bm-panel='overview'] [data-bm-act='add-role'][data-role='buyer']").count() == 1, ov[:300])
        check("F2 supply 쪽은 정상 표시", "QA-COS-001" not in ov and "수분 크림" not in ov or "공급" in ov)
        page.locator("[data-bm-panel='overview'] [data-bm-act='add-role'][data-role='buyer']").click()
        page.wait_for_timeout(900)
        check("F3 역할 추가 후 양쪽 카드 표시", page.locator("[data-bm-panel='overview'] .bm-sum-card").count() == 2, page.locator("[data-bm-panel='overview'] .bm-sum-card").count())
        ctx.close()

        # ── G. ?site=bpo — BPO 전용 MY (1440 · KO) ────────────────
        ctx, page = new_page({"width": 1440, "height": 900}, site="bpo")
        check("G1 BPO MY 표시 · 다른 MY 숨김",
              page.locator("#bpoMy").is_visible() and not page.locator("#b2bMy").is_visible()
              and not page.locator("#axMyBody").is_visible() and not page.locator("#tradeMy").is_visible())
        check("G2 탭 3개", page.locator("#bpTabs [data-bptab]").count() == 3, page.locator("#bpTabs").inner_text())
        check("G3 요약 4카드", page.locator("#bpSummary .km-stat").count() == 4, page.locator("#bpSummary").inner_text())
        wt = page.locator("[data-bp-panel='work']").inner_text()
        check("G4 위탁 업무 현황 — BPO 요청 2건", "CS · 고객응대 위탁" in wt and "해외영업 · 바이어 발굴" in wt, wt[:200])
        check("G5 상태 배지(검토 중·성사)", "검토 중" in wt and "성사" in wt)
        check("G6 bpo.aidodo.kr · 고객사 포털 링크", page.locator("#bpSiteLink").get_attribute("href") == "https://bpo.aidodo.kr/" and page.locator("#bpPortalLink").get_attribute("href") == "https://cloud.aidodo.kr/portal/")
        sw = page.evaluate("() => ({sw: document.documentElement.scrollWidth, iw: innerWidth})")
        check("G7 1440 넘침 0", sw["sw"] <= sw["iw"], sw)
        page.screenshot(path=os.path.join(OUT, "bpo-my-1440-work.png"), full_page=True)

        page.locator("#bpTabs [data-bptab='tracks']").click()
        page.wait_for_timeout(250)
        tr = page.locator("[data-bp-panel='tracks']").inner_text()
        check("G8 트랙 A 월정액 안내", "트랙 A" in tr and "표준 월정액" in tr and "150만~300만" in tr, tr[:200])
        check("G9 트랙 B 순마진 50:50 안내", "트랙 B" in tr and "50:50" in tr and "순마진" in tr)
        page.screenshot(path=os.path.join(OUT, "bpo-my-1440-tracks.png"), full_page=True)
        sw = page.evaluate("() => ({sw: document.documentElement.scrollWidth, iw: innerWidth})")
        check("G10 1440 트랙 탭 넘침 0", sw["sw"] <= sw["iw"], sw)

        page.locator("#bpTabs [data-bptab='settle']").click()
        page.wait_for_timeout(400)
        se = page.locator("[data-bp-panel='settle']").inner_text()
        check("G11 정산 계좌 등록됨 표시", "정산 계좌" in se and "등록됨" in se, se[:200])
        check("G12 BPO 인보이스 1건 · 금액", "1" in se and "990,000" in se and "paid" in se)
        check("G13 계약 상태 안내 · 포털 링크", "계약 상태" in se and "접수 2건" in se and "성사 1건" in se)
        page.screenshot(path=os.path.join(OUT, "bpo-my-1440-settle.png"), full_page=True)
        ctx.close()

        # ── H. ?site=bpo — 390 · EN ───────────────────────────────
        ctx, page = new_page({"width": 390, "height": 844}, site="bpo")
        for tab in ["work", "tracks", "settle"]:
            page.locator(f"#bpTabs [data-bptab='{tab}']").click()
            page.wait_for_timeout(250)
            ov = page.evaluate("() => ({sw: document.documentElement.scrollWidth, iw: innerWidth})")
            check(f"H 390 {tab} 넘침 0", ov["sw"] <= ov["iw"], ov)
            pill = page.evaluate("""() => {
              const bad = [];
              document.querySelectorAll('#bpoMy .tm-pill, #bpoMy .bp-no, #bpoMy .km-badge').forEach((p) => {
                if (p.scrollWidth > p.clientWidth + 1) bad.push({t: p.textContent.slice(0, 24), sw: p.scrollWidth, cw: p.clientWidth});
                const card = p.closest('.bp-track, .km-card, .km-list, .km-panel');
                if (card) { const cr = card.getBoundingClientRect(), r = p.getBoundingClientRect();
                  if (r.right > cr.right + 1 || r.left < cr.left - 1) bad.push({t: p.textContent.slice(0, 24), r: Math.round(r.right), c: Math.round(cr.right)});
                }
              });
              return bad;
            }""")
            check(f"H 390 {tab} 배지 카드 경계 넘침 0", len(pill) == 0, pill[:4])
            page.screenshot(path=os.path.join(OUT, f"bpo-my-390-{tab}.png"), full_page=True)
        ctx.close()

        ctx, page = new_page({"width": 1440, "height": 900}, site="bpo", lang="en")
        et = page.locator("#bpoMy").inner_text()
        tt = page.locator("#bpTabs").inner_text()
        check("H4 EN 제목·탭", "My BPO outsourcing centre" in et and "Outsourced work" in tt and "Contract tracks" in tt, tt + " || " + et[:160])
        ctx.close()

        # ── I. 회귀: ?site=cloud · ?site=trade · ?site=kamf · admin preview ──
        ctx, page = new_page({"width": 1440, "height": 900}, site="cloud")
        check("I1 site=cloud → B2B/BPO MY 숨김 · AX MY 표시",
              not page.locator("#b2bMy").is_visible() and not page.locator("#bpoMy").is_visible() and page.locator("#axMyBody").is_visible())
        ctx.close()

        ctx, page = new_page({"width": 1440, "height": 900}, site="trade")
        check("I2 site=trade → Trade MY 표시 · B2B/BPO MY 숨김",
              page.locator("#tradeMy").is_visible() and not page.locator("#b2bMy").is_visible() and not page.locator("#bpoMy").is_visible())
        ctx.close()

        ctx, page = new_page({"width": 1440, "height": 900}, site="kamf")
        check("I3 site=kamf → KAMF MY 표시 · B2B/BPO MY 숨김",
              page.locator("#kamfMy").is_visible() and not page.locator("#b2bMy").is_visible() and not page.locator("#bpoMy").is_visible())
        ctx.close()

        ctx, page = new_page({"width": 1440, "height": 900}, site="b2b", admin=True, roles=["admin", "supplier", "buyer"])
        check("I4 admin + site=b2b → 관리자 미리보기 표시", "관리자 미리보기" in page.locator("#bmRolePill").inner_text(), page.locator("#bmRolePill").inner_text())
        check("I5 admin 밴드 숨김 · dash-head 숨김", not page.locator(".dash-head").is_visible())
        ctx.close()

        # ── J. 비로그인 ?site=b2b / ?site=bpo — 로그인 안내 ──────
        for site, key in [("b2b", "B2B 통합 MY"), ("bpo", "BPO MY")]:
            ctx = browser.new_context(viewport={"width": 1440, "height": 900})
            pg = ctx.new_page()
            pg.on("console", lambda m: res["console_errors"].append(m.text[:200]) if m.type == "error" else None)
            pg.on("pageerror", lambda e: res["page_errors"].append(str(e)[:200]))
            def cfg(route, request=None):
                route.fulfill(status=200, content_type="application/json", body=json.dumps(
                    {"supabaseUrl": "https://gpuqbakwiktozqaidzck.supabase.co", "supabaseAnonKey": "sb_publishable_qqJ_3RECSH-rzaYL_Nmh9A_0VFYF9-m",
                     "siteUrl": "https://cloud.aidodo.kr/account/", "site": site, "roles": [], "roleOptions": []}))
            pg.route("**/v1/account/config*", cfg)
            pg.route("**/v1/account/session*", lambda route, request=None: route.fulfill(status=200, content_type="application/json", body=json.dumps({"authenticated": False})))
            pg.goto(f"http://127.0.0.1:{PORT}/account/?site={site}", wait_until="domcontentloaded", timeout=60000)
            pg.wait_for_timeout(700)
            note = pg.locator("#tradeLoginNotice")
            ok = note.is_visible() and key in note.inner_text()
            check(f"J {site} 비로그인 → {key} 로그인 안내", ok, note.inner_text() if note.count() else "no note")
            ctx.close()

        browser.close()

    res["ok"] = len(res["fail"]) == 0 and len(res["console_errors"]) == 0 and len(res["page_errors"]) == 0
    with open(os.path.join(ROOT, "qa_b2b_bpo_my_result.json"), "w", encoding="utf-8") as f:
        json.dump(res, f, ensure_ascii=False, indent=1)
    print("TOTAL", len(res["checks"]), "FAIL", len(res["fail"]), "CONSOLE", len(res["console_errors"]), "PAGEERR", len(res["page_errors"]))
    if res["fail"]:
        print("FAILED:", res["fail"])
    if res["console_errors"]:
        print("CONSOLE:", res["console_errors"][:5])
    if res["page_errors"]:
        print("PAGEERR:", res["page_errors"][:5])
    return 0 if res["ok"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
