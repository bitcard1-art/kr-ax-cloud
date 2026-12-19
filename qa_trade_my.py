#!/usr/bin/env python3
"""cloud.aidodo.kr/account/?site=trade — AIDODO Trade 입점 기업 전용 MY 로컬 QA (API 응답 고정).

검사: ?site=trade 분기(Trade MY 표시 · AX Cloud MY 숨김 · KAMF MY 보다 우선) ·
      5대 탭(입점·KYB·판크 / 내 호가·등록 / AI 협상·PPR 승인함 / 비공개 정책 한도 / 결제 조건·수수료) ·
      PPR 승인·반려·정정·취소 · TRACE · 정책 저장 · 새 호가 등록(비공개 정책 포함) ·
      KO/EN · 1440/390 가로 넘침 0 · 콘솔/페이지 에러 0.
"""
import json, os, functools, http.server, socketserver, threading

os.environ.setdefault("LD_LIBRARY_PATH", "/workspace/.libs/ext/usr/lib/x86_64-linux-gnu")
from playwright.sync_api import sync_playwright

ROOT = os.path.dirname(os.path.abspath(__file__))
PORT = 8128
CHROME = "/workspace/tools/chrome-headless-shell-linux64/chrome-headless-shell"
OUT = os.path.join(ROOT, "screenshots", "trade-my")
os.makedirs(OUT, exist_ok=True)

EMAIL = "qa-trade@example.com"
MASK = "q****@example.com"

LISTINGS = [
    {"ref": "TL-QA0001", "kind": "supply", "title": "K-뷰티 세럼 30ml OEM 공급", "product": "스킨케어 세럼",
     "fob_unit_price": 4.2, "currency": "USD", "incoterms": "FOB", "moq_qty": 1000, "lead_time_days": 21,
     "status": "in_negotiation", "kyb_verified": True, "panc_verified": True, "contact_masked": MASK,
     "company": {"name": "QA K-Beauty Co.", "country": "KR", "trust": {"key": "ai_negotiable", "ko": "AI 협상 가능", "en": "AI-negotiable"}}},
    {"ref": "TL-QA0002", "kind": "demand", "title": "베트남 바이어 화장품 구매 요청", "product": "화장품",
     "fob_unit_price": 3.0, "currency": "USD", "incoterms": "FOB", "moq_qty": 500, "lead_time_days": 14,
     "status": "open", "kyb_verified": False, "panc_verified": False, "contact_masked": "n****@vietmail.vn",
     "company": {"name": "Viet Beauty Import", "country": "VN", "trust": {"key": "unverified_invite", "ko": "미인증(초대 대상)", "en": "Unverified (invitable)"}}},
]

NEGS = [
    {"ref": "TN-QA0001", "stage": "terms_agreed", "round": 2, "version": 2,
     "terms": {"unit_price": 3.8, "currency": "USD", "incoterms": "FOB", "moq_qty": 1000, "lead_time_days": 21,
               "payment_method": "T/T", "payment_schedule": {"deposit_pct": 30, "mid_pct": 40, "balance_pct": 30},
               "inspection": "SGS pre-shipment"},
     "ppr": {"supplier": None, "buyer": None},
     "supply": LISTINGS[0], "demand": LISTINGS[1]},
    {"ref": "TN-QA0002", "stage": "pending_ppr", "round": 3, "version": 4,
     "terms": {"unit_price": 4.0, "currency": "USD", "incoterms": "FOB", "moq_qty": 2000, "lead_time_days": 25,
               "payment_method": "L/C", "payment_schedule": {"deposit_pct": 20, "mid_pct": 0, "balance_pct": 80},
               "inspection": "SGS pre-shipment"},
     "ppr": {"supplier": {"decision": "approved", "approver_name": "김대표", "approver_title": "대표", "decided_at": "2026-12-19T01:00:00Z"}, "buyer": None},
     "supply": LISTINGS[0], "demand": LISTINGS[1]},
]

ME = {
    "ok": True,
    "user": {"id": "00000000-0000-0000-0000-0000000000dd", "email": EMAIL,
             "email_confirmed_at": "2026-12-10T01:00:00Z", "created_at": "2026-12-10T01:00:00Z"},
    "profile": {"name": "김대표", "company": "주식회사 케이알시스", "country": "KR", "phone": "+82 10-1234-5678",
                "preferred_lang": "ko", "created_at": "2026-12-10T01:00:00Z"},
    "roles": ["supplier"], "activeRole": "supplier", "roleHome": "https://b2b.aidodo.kr/supplier/",
    "summary": {"inquiries_total": 0, "by_status": {}, "by_platform": {}}, "inquiries": [],
}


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

        def new_page(vp, roles=None, lang="ko", site="trade", admin=False):
            ctx = browser.new_context(viewport=vp, device_scale_factor=1)
            page = ctx.new_page()
            page.on("console", lambda m: res["console_errors"].append(m.text[:200]) if m.type == "error" else None)
            page.on("pageerror", lambda e: res["page_errors"].append(str(e)[:200]))
            me = dict(ME)
            if roles:
                me = dict(ME, roles=roles, activeRole=roles[0])
            state = {"listings": json.loads(json.dumps(LISTINGS)), "negs": json.loads(json.dumps(NEGS))}

            def mock(path, body):
                def h(route, request=None, _b=body):
                    route.fulfill(status=200, content_type="application/json", body=json.dumps(_b))
                page.route("**" + path + "*", h)

            def mock_fn(path, fn):
                def h(route, request=None):
                    try:
                        out = fn(request)
                    except Exception as e:  # noqa
                        out = {"ok": False, "error": str(e)}
                    route.fulfill(status=200, content_type="application/json", body=json.dumps(out))
                page.route("**" + path + "*", h)

            mock("/auth/v1/user", {"id": me["user"]["id"], "email": EMAIL,
                                  "app_metadata": {"role": "admin", "roles": ["admin"]} if admin else {"role": "customer"}})
            # 실제 API(/v1/account/config?site=trade)는 site:"aidodo" 를 돌려줘 state.site 를 덮어쓴다 — 그 조건 그대로 재현.
            mock("/v1/account/config", {"supabaseUrl": "https://gpuqbakwiktozqaidzck.supabase.co",
                                        "supabaseAnonKey": "sb_publishable_qqJ_3RECSH-rzaYL_Nmh9A_0VFYF9-m",
                                        "siteUrl": "https://cloud.aidodo.kr/account/", "site": "aidodo", "roles": [], "roleOptions": []})
            mock("/v1/account/me", me)
            mock("/v1/account/inquiries", {"ok": True, "authenticated": True, "inquiries": [], "summary": me["summary"]})
            mock("/v1/showcase/sync", {"ok": True, "entries": {"upserted": [], "deleted": []}, "profile": {"upserted": [], "deleted": []}})
            mock("/v1/account/earnings", {"ok": True, "summary": {}, "readiness": {"account": {"registered": False}, "tax": {"registered": False}}, "events": []})
            mock("/v1/account/invoices", {"ok": True, "invoices": []})
            mock("/v1/geo/audit", {"ok": False, "error": "no_audit_in_this_qa"})
            mock("/v1/kamf/stores", {"ok": True, "count": 0, "stores": []})
            mock("/v1/delegation/tokens", {"ok": True, "count": 0, "grants": []})
            mock("/v1/delegation/actions", {"ok": True, "count": 0, "actions": []})

            def listings_route(request=None):
                return {"ok": True, "count": len(state["listings"]), "total": len(state["listings"]), "items": state["listings"]}

            def negs_route(request=None):
                return {"ok": True, "count": len(state["negs"]), "total": len(state["negs"]), "items": state["negs"]}

            mock_fn("/v1/trade/listings?", listings_route)
            mock_fn("/v1/trade/negotiations?", negs_route)
            mock_fn("/v1/trade/listings", lambda rq: ({"ok": True, "item": {"ref": "TL-QA0003", "kind": "supply", "title": "새 오퍼", "product": "마스크", "status": "open", "contact_masked": MASK},
                                                      "policy_token": "qa-policy-token-123"}) if (rq and rq.method == "POST") else listings_route())
            mock_fn("/v1/trade/negotiations/", lambda rq: {"ok": True, "ref": "TN-QA0001", "introduction_record": {"ref": "IR-QA1"},
                                                          "agreement_log": None, "fee_claim_basis": "소개 기록 + 합의 기록", "trace": [{"event": "ppr_recorded"}],
                                                          "item": {"stage": "confirmed"}})
            mock_fn("/v1/trade/negotiations/TN-QA0001/trace", lambda rq: {"ok": True, "ref": "TN-QA0001", "introduction_record": {"ref": "IR-QA1"}, "agreement_log": None, "fee_claim_basis": "소개 기록 + 합의 기록", "trace": [{"event": "ppr_recorded"}]})
            mock_fn("/v1/trade/negotiations/TN-QA0001/ppr", lambda rq: {"ok": True, "item": {"stage": "pending_ppr"}})
            mock_fn("/v1/trade/negotiations/TN-QA0001/correct", lambda rq: {"ok": True})
            mock_fn("/v1/trade/negotiations/TN-QA0001/cancel", lambda rq: {"ok": True})

            page.add_init_script(
                "localStorage.setItem('aidodo.sso.session', JSON.stringify({access_token:'qa-token', refresh_token:'qa-refresh', expires_at: Date.now()+3600*1000, user:{id:'%s', email:'%s'}}));"
                "localStorage.setItem('aidodo.sso.lang', '%s'); localStorage.removeItem('aidodo.active.role');" % (me["user"]["id"], EMAIL, lang)
            )
            page.goto(f"http://127.0.0.1:{PORT}/account/?site={site}&stay=1", wait_until="domcontentloaded", timeout=60000)
            page.wait_for_selector("#dashView:not(.hidden)", timeout=20000)
            page.wait_for_timeout(1200)
            return ctx, page, state

        # ── A. 기본 분기 (1440 · KO) ───────────────────────────────
        ctx, page, st = new_page({"width": 1440, "height": 900})
        check("A1 Trade MY 표시 · AX Cloud MY 숨김", page.locator("#tradeMy").is_visible() and not page.locator("#axMyBody").is_visible())
        check("A2 dash-head 숨김", not page.locator(".dash-head").is_visible())
        check("A3 탭 5개", page.locator("#tmTabs [data-tmtab]").count() == 5, page.locator("#tmTabs").inner_text())
        check("A4 요약 4카드", page.locator("#tmSummary .km-stat").count() == 4)
        check("A5 내 호가 1건(마스킹 이메일 일치)", "1" in page.locator("#tmSummary .km-stat").nth(0).inner_text())
        check("A6 입점 탭 KYB 인증 표시", "KYB 인증 완료" in page.locator("[data-tm-panel='entry']").inner_text())
        check("A7 판크 배지 표시", "AIDODO AI 검증 통과" in page.locator("[data-tm-panel='entry']").inner_text())
        page.screenshot(path=os.path.join(OUT, "trade-my-1440-entry.png"), full_page=True)
        sw = page.evaluate("() => ({sw: document.documentElement.scrollWidth, iw: innerWidth})")
        check("A8 1440 가로 넘침 0", sw["sw"] <= sw["iw"], sw)

        # ── B. 내 호가 탭: 목록 + 새 호가 등록 ───────────────────────
        page.locator("#tmTabs [data-tmtab='listings']").click()
        page.wait_for_timeout(300)
        txt = page.locator("[data-tm-panel='listings']").inner_text()
        check("B1 내 호가 목록(TL-QA0001)", "TL-QA0001" in txt and "TL-QA0002" not in txt, txt[:200])
        page.locator("[data-tmact='new-supply']").click()
        page.wait_for_timeout(200)
        check("B2 새 호가 폼 열림", page.locator("#tmListingForm").count() == 1)
        page.fill("#tmListingForm [data-tmf='title']", "QA 마스크 시트 공급")
        page.fill("#tmListingForm [data-tmf='product']", "마스크 시트")
        page.fill("#tmListingForm [data-tmf='fob_unit_price']", "2.5")
        page.fill("#tmListingForm [data-tmf='moq_qty']", "500")
        page.locator("#tmListingForm details summary").click()
        page.locator("#tmListingForm [data-tmf='pol_min_unit_price']").fill("2.2")
        page.locator("#tmListingForm button[type='submit']").click()
        page.wait_for_timeout(900)
        t2 = page.locator("[data-tm-panel='listings']").inner_text()
        check("B3 등록 후 policy_token 안내", "policy_token" in t2 or "policy-token-123" in t2, t2[:200])
        page.screenshot(path=os.path.join(OUT, "trade-my-1440-listings.png"), full_page=True)

        # ── C. AI 협상·PPR 승인함 ────────────────────────────────
        page.locator("#tmTabs [data-tmtab='neg']").click()
        page.wait_for_timeout(300)
        nt = page.locator("[data-tm-panel='neg']").inner_text()
        check("C1 협상 2건 표시", "TN-QA0001" in nt and "TN-QA0002" in nt, nt[:200])
        check("C2 PPR 상태 표시(승인됨/미승인)", "승인됨" in nt and "미승인" in nt)
        check("C3 승인 폼(TN-QA0001)", page.locator("[data-tmneg='TN-QA0001'] [data-tm='approver_name']").count() == 1)
        check("C4 TN-QA0002 는 이미 승인 → 승인 버튼 없음", page.locator("[data-tmneg='TN-QA0002'] [data-tmact='ppr-approve']").count() == 0)
        page.locator("[data-tmneg='TN-QA0001'] [data-tm='approver_name']").fill("김대표")
        page.locator("[data-tmneg='TN-QA0001'] [data-tm='approver_title']").fill("대표")
        page.locator("[data-tmneg='TN-QA0001'] [data-tmact='ppr-approve']").click()
        page.wait_for_timeout(800)
        check("C5 PPR 승인 후 토스트", page.locator("#toast").is_visible())
        page.locator("[data-tmneg='TN-QA0001'] [data-tmact='dlg-correct']").click()
        page.wait_for_timeout(200)
        check("C6 정정 폼 열림", page.locator("[data-tmneg='TN-QA0001'] [data-tm='correctReason']").count() == 1)
        page.locator("[data-tmneg='TN-QA0001'] [data-tm='correctReason']").fill("단가 재조정")
        page.locator("[data-tmneg='TN-QA0001'] [data-tm='correctPrice']").fill("3.7")
        page.locator("[data-tmneg='TN-QA0001'] [data-tmact='do-correct']").click()
        page.wait_for_timeout(800)
        page.locator("[data-tmneg='TN-QA0001'] [data-tmact='dlg-cancel']").click()
        page.wait_for_timeout(200)
        page.locator("[data-tmneg='TN-QA0001'] [data-tm='cancelReason']").fill("협상 종료")
        page.locator("[data-tmneg='TN-QA0001'] [data-tmact='do-cancel']").click()
        page.wait_for_timeout(800)
        check("C7 정정·취소 동작(에러 없음)", len(res["page_errors"]) == 0 and len(res["console_errors"]) == 0, res["console_errors"][:2])
        page.screenshot(path=os.path.join(OUT, "trade-my-1440-neg.png"), full_page=True)

        # ── D. 비공개 정책 한도 ─────────────────────────────────
        page.locator("#tmTabs [data-tmtab='policy']").click()
        page.wait_for_timeout(200)
        page.fill("#tradeMy [data-tmpol='min_unit_price']", "3.5")
        page.fill("#tradeMy [data-tmpol='max_deposit_pct']", "30")
        page.locator("[data-tmact='save-policy']").click()
        page.wait_for_timeout(300)
        check("D1 정책 저장 토스트", "저장" in page.locator("#toast").inner_text(), page.locator("#toast").inner_text())
        ls = page.evaluate("() => Object.keys(localStorage).filter(k => k.includes('aidodo.trade.my.v1')).map(k => localStorage.getItem(k))")
        check("D2 정책 localStorage 저장", any("min_unit_price" in x for x in ls), str(ls)[:200])

        # ── E. 결제 조건·수수료 ─────────────────────────────────
        page.locator("#tmTabs [data-tmtab='pay']").click()
        page.wait_for_timeout(200)
        pt = page.locator("[data-tm-panel='pay']").inner_text()
        check("E1 비수탁 원칙 문구", "비수탁" in pt and "에스크로" in pt)
        check("E2 결제 조건(T/T · 30/40/30)", "T/T" in pt and "30/40/30" in pt, pt[:200])
        check("E3 수수료 내역(FOB 2~3%)", "FOB" in pt and "2~3%" in pt)
        page.screenshot(path=os.path.join(OUT, "trade-my-1440-pay.png"), full_page=True)
        page.locator("[data-tmact='trace']").first.click()
        page.wait_for_timeout(600)
        check("E4 TRACE 표시", "TRACE" in page.locator("[data-tm-panel='pay']").inner_text() or "TRACE" in page.locator("[data-tm-panel='neg']").inner_text())
        ctx.close()

        # ── F. 모바일 390 (KO) ──────────────────────────────────
        ctx, page, st = new_page({"width": 390, "height": 844})
        for tab in ["entry", "listings", "neg", "policy", "pay"]:
            page.locator(f"#tmTabs [data-tmtab='{tab}']").click()
            page.wait_for_timeout(200)
            ov = page.evaluate("() => ({sw: document.documentElement.scrollWidth, iw: innerWidth})")
            check(f"F tab {tab} 390 넘침 0", ov["sw"] <= ov["iw"], ov)
        page.locator("#tmTabs [data-tmtab='neg']").click()
        page.wait_for_timeout(200)
        page.screenshot(path=os.path.join(OUT, "trade-my-390-neg.png"), full_page=True)
        # F2. 390 입점 탭 — 2열 카드가 1열로 쌓이고 pill 배지가 카드 경계를 넘지 않는다(라이브 스크린샷 넘침 회귀)
        page.locator("#tmTabs [data-tmtab='entry']").click()
        page.wait_for_timeout(200)
        pill = page.evaluate("""() => {
          const cards = [...document.querySelectorAll("[data-tm-panel='entry'] .km-card")];
          const bad = [];
          cards.forEach((c) => { const cr = c.getBoundingClientRect();
            c.querySelectorAll('.tm-pill').forEach((p) => { const r = p.getBoundingClientRect();
              if (r.right > cr.right + 0.5 || r.left < cr.left - 0.5 || p.scrollWidth > p.clientWidth + 1)
                bad.push({t: p.textContent.slice(0, 30), pr: Math.round(r.right), cr: Math.round(cr.right), sw: p.scrollWidth, cw: p.clientWidth});
            });
          });
          return {cols: getComputedStyle(document.querySelector("[data-tm-panel='entry'] .km-grid2")).gridTemplateColumns.split(' ').length, bad};
        }""")
        check("F2 390 입점 2열→1열", pill["cols"] == 1, pill["cols"])
        check("F3 390 pill 카드 경계 넘침 0", len(pill["bad"]) == 0, pill["bad"])
        page.screenshot(path=os.path.join(OUT, "trade-my-390-entry.png"), full_page=True)
        ctx.close()

        # ── G. EN ───────────────────────────────────────────────
        ctx, page, st = new_page({"width": 1440, "height": 900}, lang="en")
        et = page.locator("#tradeMy").inner_text()
        check("G1 EN 문구", "My Trade listing MY" in et and "KyB" not in et.replace("KYB", ""), et[:120])
        ctx.close()

        # ── H. ?site=cloud 이면 Trade MY 숨김 ─────────────────────
        ctx, page, st = new_page({"width": 1440, "height": 900}, site="cloud")
        check("H1 site=cloud → Trade MY 숨김 · AX MY 표시", not page.locator("#tradeMy").is_visible() and page.locator("#axMyBody").is_visible())
        ctx.close()

        # ── I. owner 역할 + ?site=trade → Trade MY (KAMF MY 보다 우선) ──
        ctx, page, st = new_page({"width": 1440, "height": 900}, roles=["owner", "supplier"])
        check("I1 owner + site=trade → Trade MY", page.locator("#tradeMy").is_visible() and not page.locator("#kamfMy").is_visible())
        ctx.close()

        # ── J. 관리자(대표님) 계정 + KAMF 권한 + ?site=trade → Trade MY 최우선 · 관리자 밴드 숨김 ──
        ctx, page, st = new_page({"width": 1440, "height": 900}, roles=["owner", "kamf", "supplier"], admin=True)
        check("J1 admin+KAMF + site=trade → Trade MY 표시 · KAMF MY 숨김",
              page.locator("#tradeMy").is_visible() and not page.locator("#kamfMy").is_visible())
        check("J2 admin 밴드 숨김", not page.locator("#adminBand").is_visible())
        check("J3 dash-head 숨김", not page.locator(".dash-head").is_visible())
        check("J4 Trade MY 제목·5탭 표시", page.locator("#tmH1").is_visible() and page.locator("#tmTabs [data-tmtab]").count() == 5
              and all(page.locator("#tmTabs [data-tmtab]").nth(i).is_visible() for i in range(5)))
        b_top = page.evaluate("() => { const r = document.querySelector('#tradeMy').getBoundingClientRect(); return {y: r.y, h: r.height}; }")
        check("J5 Trade MY 가 화면 맨 위(전환 바 아래, y < 260)", b_top["y"] < 260, b_top)
        page.screenshot(path=os.path.join(OUT, "trade-my-admin-1440.png"), full_page=True)
        ctx.close()

        ctx, page, st = new_page({"width": 390, "height": 844}, roles=["owner", "kamf", "supplier"], admin=True)
        b_top = page.evaluate("() => { const r = document.querySelector('#tradeMy').getBoundingClientRect(); return {y: r.y}; }")
        check("J6 admin 390: Trade MY 표시 · 밴드 숨김 · 맨 위",
              page.locator("#tradeMy").is_visible() and not page.locator("#adminBand").is_visible() and not page.locator("#kamfMy").is_visible() and b_top["y"] < 220, b_top)
        ov = page.evaluate("() => ({sw: document.documentElement.scrollWidth, iw: innerWidth})")
        check("J7 admin 390 가로 넘침 0", ov["sw"] <= ov["iw"], ov)
        page.screenshot(path=os.path.join(OUT, "trade-my-admin-390.png"), full_page=True)
        ctx.close()

        # ── K. KAMF 권한만 있고 ?site=trade 가 아니면 KAMF MY 유지 ──
        ctx, page, st = new_page({"width": 1440, "height": 900}, roles=["owner", "kamf", "supplier"], site="cloud")
        check("K1 site=cloud + KAMF 권한 → KAMF MY 표시 · Trade MY 숨김",
              page.locator("#kamfMy").is_visible() and not page.locator("#tradeMy").is_visible())
        ctx.close()

        browser.close()
    httpd.shutdown()

    check("Z 콘솔 에러 0", len(res["console_errors"]) == 0, res["console_errors"][:3])
    check("Z 페이지 에러 0", len(res["page_errors"]) == 0, res["page_errors"][:3])
    res["ok"] = len(res["fail"]) == 0
    out = os.path.join(ROOT, "qa_trade_my_result.json")
    json.dump(res, open(out, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    print(("ALL_OK" if res["ok"] else "HAS_FAIL") + f" · {len(res['checks'])} checks · {out}")


if __name__ == "__main__":
    main()
