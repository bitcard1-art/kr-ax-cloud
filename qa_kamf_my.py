#!/usr/bin/env python3
"""KAMF 가입 기업·매장 전용 MY — 로컬 QA (API 응답 고정).

검사: 역할 분기(?site=kamf · owner) · 6대 탭 렌더 · GEO 실측 카드/에이전트/인용 매트릭스 ·
      CS 예외 승인 버튼 · 판크 가이드 · 사전조율(form) · 캄프 연동(form) · 요금제/결제 ·
      KO/EN · 1440/390 가로 넘침 0 · 콘솔/페이지 에러 0.
"""
import json, os, functools, http.server, socketserver, threading

os.environ.setdefault("LD_LIBRARY_PATH", "/workspace/.libs/ext/usr/lib/x86_64-linux-gnu")
from playwright.sync_api import sync_playwright

ROOT = os.path.dirname(os.path.abspath(__file__))
PORT = 8126
CHROME = "/workspace/tools/chrome-headless-shell-linux64/chrome-headless-shell"
OUT = os.path.join(ROOT, "screenshots", "kamf-my")
os.makedirs(OUT, exist_ok=True)
SCRATCH = "/workspace/work/.scratch"

GEO = json.load(open(os.path.join(SCRATCH, "geo_krsys.json"), encoding="utf-8"))
VIS = json.load(open(os.path.join(SCRATCH, "geo_vis_probe.json"), encoding="utf-8"))
# 인용 매트릭스가 3문항으로 보이도록 질문을 2개 더 채운다(실측 응답 구조 그대로).
vis_q = VIS["input"]["queries"]
for e in VIS["engines"]:
    if isinstance(e.get("queries"), list) and e["queries"]:
        base = e["queries"][0]
        for extra in ["케이알시스 서비스", "케이알시스 후기"]:
            if not any(x.get("query") == extra for x in e["queries"]):
                q = dict(base); q["query"] = extra; q["cited"] = (extra != "케이알시스 후기")
                e["queries"].append(q)
for extra in ["케이알시스 서비스", "케이알시스 후기"]:
    if extra not in vis_q:
        vis_q.append(extra)

ME = {
    "ok": True,
    "user": {"id": "00000000-0000-0000-0000-0000000000bb", "email": "qa-kamf@example.com",
             "email_confirmed_at": "2026-12-10T01:00:00Z", "created_at": "2026-12-10T01:00:00Z"},
    "profile": {"name": "김대표", "company": "주식회사 케이알시스", "country": "KR", "phone": "+82 10-1234-5678",
                "preferred_lang": "ko", "created_at": "2026-12-10T01:00:00Z"},
    "roles": ["owner"], "activeRole": "owner", "roleHome": "https://kamf.aidodo.kr/?mode=owner",
    "summary": {"inquiries_total": 2, "by_status": {"new": 1, "quoted": 1}, "by_platform": {"kamf": 2}},
    "inquiries": [
        {"id": "q1", "received_at": "2026-12-17T02:00:00Z", "status": "new", "platform": "kamf", "vertical": "매장 동의 신청", "company": "주식회사 케이알시스"},
        {"id": "q2", "received_at": "2026-12-15T02:00:00Z", "status": "quoted", "platform": "kamf", "vertical": "AI 응대 파일럿", "company": "주식회사 케이알시스"},
    ],
}
ACTIONS = {"ok": True, "api": "1.0.0", "scope": "member", "count": 1, "actions": [
    {"id": "a1", "trace_id": "trc_QA1", "receipt_no": "KMB-20261217-0001", "kind": "kamf_book",
     "status": "awaiting_approval", "member_id": ME["user"]["id"], "subject_ref": "단체 예약 사전조율",
     "created_at": "2026-12-17T06:28:31Z"},
]}
INVOICES = {"ok": True, "invoices": []}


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
    report = {"checks": [], "ok": True}

    def check(name, cond, detail=""):
        report["checks"].append({"name": name, "ok": bool(cond), "detail": str(detail)[:240]})
        if not cond:
            report["ok"] = False

    with sync_playwright() as p:
        browser = p.chromium.launch(executable_path=CHROME)
        for tag, vp in [("1440", {"width": 1440, "height": 900}), ("390", {"width": 390, "height": 844})]:
            ctx = browser.new_context(viewport=vp, device_scale_factor=1)
            page = ctx.new_page()
            errs, failed = [], []
            page.on("console", lambda m: errs.append(f"{m.type}: {m.text[:160]}") if m.type == "error" else None)
            page.on("pageerror", lambda e: errs.append(f"pageerror: {str(e)[:160]}"))
            page.on("requestfailed", lambda r: failed.append(f"{r.url} {r.failure}"))

            def mock(path, body, status=200):
                def handler(route, request=None, _b=body, _s=status):
                    route.fulfill(status=_s, content_type="application/json", body=json.dumps(_b))
                page.route("**" + path + "*", handler)

            mock("/auth/v1/user", {"id": ME["user"]["id"], "email": ME["user"]["email"], "app_metadata": {"role": "owner"}})
            mock("/v1/account/config", {"supabaseUrl": "https://gpuqbakwiktozqaidzck.supabase.co",
                                        "supabaseAnonKey": "sb_publishable_qqJ_3RECSH-rzaYL_Nmh9A_0VFYF9-m",
                                        "siteUrl": "https://cloud.aidodo.kr/account/", "site": "kamf",
                                        "roles": [], "roleOptions": []})
            mock("/v1/account/me", ME)
            mock("/v1/account/inquiries", {"ok": True, "authenticated": True, "inquiries": ME["inquiries"], "summary": ME["summary"]})
            mock("/v1/geo/audit", GEO)
            mock("/v1/geo/visibility-check", VIS)
            mock("/v1/kamf/stores", {"ok": True, "count": 0, "stores": []})
            mock("/v1/delegation/actions", ACTIONS)
            mock("/v1/account/invoices", INVOICES)
            page.add_init_script(
                """localStorage.setItem('aidodo.sso.session', JSON.stringify({
                     access_token: 'qa-token', refresh_token: 'qa-refresh',
                     expires_at: Date.now() + 3600 * 1000,
                     user: { id: '00000000-0000-0000-0000-0000000000bb', email: 'qa-kamf@example.com' }
                   }));
                   localStorage.setItem('aidodo.sso.lang', 'ko');"""
            )

            page.goto(f"http://127.0.0.1:{PORT}/account/?site=kamf&stay=1", wait_until="domcontentloaded", timeout=60000)
            page.wait_for_selector("#kamfMy:not([hidden])", timeout=20000)
            page.wait_for_selector("#kmPanels [data-km-panel='geo'] .km-grid3", timeout=20000)
            page.wait_for_timeout(300)

            check(f"{tag}: KAMF 전용 MY 표시", page.locator("#kamfMy").is_visible())
            check(f"{tag}: 기존 AX Cloud 본문 숨김", not page.locator("#axMyBody").is_visible())
            check(f"{tag}: 제목에 회사명", "케이알시스" in page.locator("#kmH1").inner_text())
            check(f"{tag}: 요약 카드 4개", page.locator("#kmSummary .km-stat").count() == 4)
            check(f"{tag}: 탭 6개", page.locator("#kmTabs [data-kmtab]").count() == 6)
            geo_txt = page.locator("#kmPanels [data-km-panel='geo']").inner_text()
            check(f"{tag}: GEO 점수 96·6종 AI", ("96" in geo_txt) and ("준비됨" in geo_txt), geo_txt[:120])
            check(f"{tag}: AI 비서 6종 카드", page.locator("#kmPanels [data-km-panel='geo'] .km-agent").count() == 6)
            check(f"{tag}: 부족 항목 보완 버튼", page.locator("#kmPanels [data-km-panel='geo'] .km-row .km-btn").count() > 0)

            # 가로 넘침 0 (현재 탭)
            def overflow():
                return page.evaluate("() => Math.max(document.documentElement.scrollWidth, document.body.scrollWidth) - window.innerWidth")
            check(f"{tag}: GEO 넘침 0", overflow() <= 0, overflow())
            page.screenshot(path=os.path.join(OUT, f"local-geo-{tag}.png"), full_page=True)

            # 인용 측정 버튼 → 매트릭스
            page.locator("[data-km-act='vis-run']").first.click()
            page.wait_for_selector("#kmPanels [data-km-panel='geo'] .km-matrix", timeout=15000)
            page.wait_for_timeout(200)
            check(f"{tag}: 인용 매트릭스 3문항", page.locator(".km-matrix tbody tr").count() == 3)
            check(f"{tag}: 인용 셀 존재", page.locator(".km-matrix td.km-yes, .km-matrix td.km-no").count() > 0)
            check(f"{tag}: AI 비서(피클·뮤즈) 열 준비 ✓", page.locator(".km-matrix tbody tr td:last-child.km-yes").count() == 3)
            page.screenshot(path=os.path.join(OUT, f"local-geo-vis-{tag}.png"), full_page=True)

            # ② CS
            page.locator("#kmTabs [data-kmtab='cs']").click()
            page.wait_for_timeout(200)
            cs = page.locator("#kmPanels [data-km-panel='cs']")
            check(f"{tag}: CS 미연동 안내", "아직 CS 인박스가 연동되지 않았습니다" in cs.inner_text())
            check(f"{tag}: PPR 예외 승인 티켓", cs.locator(".km-ticket").count() == 3)
            check(f"{tag}: 위젯 코드", "https://cs.aidodo.kr/widget.js" in cs.locator("#kmWidgetCode").inner_text())
            cs.locator("[data-km-act='cs-decide'][data-dec='approve']").first.click()
            page.wait_for_timeout(150)
            check(f"{tag}: 승인 결정 배지", "결정: 승인" in page.locator("#kmPanels [data-km-panel='cs']").inner_text())
            check(f"{tag}: CS 넘침 0", overflow() <= 0, overflow())
            page.screenshot(path=os.path.join(OUT, f"local-cs-{tag}.png"), full_page=True)

            # ③ 판크·피클
            page.locator("#kmTabs [data-kmtab='panc']").click()
            page.wait_for_timeout(150)
            pan = page.locator("#kmPanels [data-km-panel='panc']")
            check(f"{tag}: 판크 가이드 4카드", pan.locator(".km-guide .km-card").count() == 4)
            check(f"{tag}: 판크 링크", "panc.krsys.net" in pan.inner_text())
            check(f"{tag}: PANC 넘침 0", overflow() <= 0, overflow())
            page.screenshot(path=os.path.join(OUT, f"local-panc-{tag}.png"), full_page=True)

            # ④ 사전조율
            page.locator("#kmTabs [data-kmtab='collab']").click()
            page.wait_for_timeout(300)
            col = page.locator("#kmPanels [data-km-panel='collab']")
            check(f"{tag}: 협업 이력(위임+접수)", "단체 예약 사전조율" in col.inner_text() and "매장 동의 신청" in col.inner_text())
            col.locator("#kmColPartner").fill("○○기업 구매팀")
            col.locator("#kmColTopic").fill("단체 예약 20명 견적 조율")
            col.locator("[data-km-act='collab-req']").click()
            page.wait_for_timeout(200)
            check(f"{tag}: 사전조율 요청 기록", "단체 예약 20명 견적 조율" in page.locator("#kmPanels [data-km-panel='collab']").inner_text())
            check(f"{tag}: 협업 넘침 0", overflow() <= 0, overflow())
            page.screenshot(path=os.path.join(OUT, f"local-collab-{tag}.png"), full_page=True)

            # ⑤ 연동 관리
            page.locator("#kmTabs [data-kmtab='link']").click()
            page.wait_for_timeout(200)
            lk = page.locator("#kmPanels [data-km-panel='link']")
            check(f"{tag}: 연동 폼 회사명", lk.locator("#kmfName").input_value() == "주식회사 케이알시스")
            check(f"{tag}: 원클릭 카탈로그 추가", (lk.locator("[data-km-act='cat-add']").click() or True) and lk.locator("[data-km-cat-row]").count() == 1)
            check(f"{tag}: 연동 넘침 0", overflow() <= 0, overflow())
            page.screenshot(path=os.path.join(OUT, f"local-link-{tag}.png"), full_page=True)

            # ⑥ 요금제·결제
            page.locator("#kmTabs [data-kmtab='billing']").click()
            page.wait_for_timeout(300)
            bl = page.locator("#kmPanels [data-km-panel='billing']")
            bt = bl.inner_text()
            check(f"{tag}: 요금제 2개 (옛 GEO 99,000 구독 카드 제거)", bl.locator(".km-plan").count() == 2)
            check(f"{tag}: 29,000원·무료 파일럿 문구", ("29,000" in bt) and ("첫 3개월 무료 파일럿" in bt))
            check(f"{tag}: 옛 GEO 월 99,000원 카드 없음", "99,000" not in bt, bt[:200])
            check(f"{tag}: GEO 무료 안내(geo.aidodo.kr)", ("GEO 진단" in bt) and ("무료" in bt) and ("geo.aidodo.kr" in bt))
            check(f"{tag}: pay.aidodo.kr 링크", "pay.aidodo.kr" in bt)
            check(f"{tag}: 결제 내역 빈 상태", "아직 결제·영수증 내역이 없습니다" in bt)
            check(f"{tag}: 결제 넘침 0", overflow() <= 0, overflow())
            page.screenshot(path=os.path.join(OUT, f"local-billing-{tag}.png"), full_page=True)
            bl.locator("[data-km-act='plan-choose'][data-plan='free']").click()
            page.wait_for_timeout(150)
            check(f"{tag}: 플랜 선택 반영", "무료 등록" in page.locator(".km-plan-current").inner_text())

            # EN 전환
            page.select_option("#langSelect", "en")
            page.wait_for_timeout(250)
            en_txt = page.locator("#kamfMy").inner_text()
            check(f"{tag}: EN 탭 제목", "Our GEO analysis" in en_txt and "Plan & billing" in en_txt, en_txt[:120])
            check(f"{tag}: EN 후 넘침 0", overflow() <= 0, overflow())
            page.screenshot(path=os.path.join(OUT, f"local-billing-en-{tag}.png"), full_page=True)

            check(f"{tag}: 콘솔/페이지 에러 0", len(errs) == 0, "; ".join(errs[:4]))
            ctx.close()
        browser.close()
    httpd.shutdown()
    out = os.path.join(OUT, "local-report.json")
    json.dump(report, open(out, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    bad = [c for c in report["checks"] if not c["ok"]]
    print("TOTAL", len(report["checks"]), "FAIL", len(bad))
    for c in bad:
        print("FAIL:", c["name"], "|", c["detail"])
    print("OK" if report["ok"] else "NOT_OK")


if __name__ == "__main__":
    main()
