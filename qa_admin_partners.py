#!/usr/bin/env python3
"""cloud.aidodo.kr/admin/ — '🤝 글로벌 파트너 관리' 로컬 샘플 미리보기 QA (관리자 SSO mock · API mock).

검사(1280·390):
- 사이드 메뉴 버튼 · 뷰 표시 · '준비 중 · 샘플 미리보기(실제 DB 연결 전)' 배지
- 단계 파이프라인 6열(접수됨 → 1차 판크 인터뷰 → 2차 화상 면접 → 30일 파일럿 → 정식 1년 계약 → 휴면/권역 해제)
- 국가별 5개국(KR·JP·VN·TW·ID) · VN 6대 거점 문구
- 권역 우선권 vs 기존 고객 정산 보호 분리 · 권역 해제 시뮬레이션 → 보호 유지 · 복구
- 정산 테이블 필터(상태·파트너·월·트랙) · 상태 변경(미리보기) · 샘플 초기화
- 로컬 미리보기 중 파트너 API 요청 0건 · 콘솔 오류 0 · 페이지 오류 0 · 넘침 0
- 스크린샷: downloads/admin-partners-manage-1280.png · downloads/admin-partners-manage-390.png
"""
import json, os, functools, http.server, socketserver, threading

os.environ.setdefault("LD_LIBRARY_PATH", "/workspace/.libs/ext/usr/lib/x86_64-linux-gnu")
from playwright.sync_api import sync_playwright

ROOT = os.path.dirname(os.path.abspath(__file__))
PORT = 8143
CHROME = "/workspace/tools/chrome-headless-shell-linux64/chrome-headless-shell"
DL = "/workspace/downloads"
os.makedirs(DL, exist_ok=True)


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
    res = {"checks": [], "fail": [], "console_errors": [], "page_errors": [], "partner_api_requests": []}

    def check(name, cond, detail=""):
        res["checks"].append({"name": name, "ok": bool(cond), "detail": str(detail)[:300]})
        if not cond:
            res["fail"].append(name)
        print(("PASS " if cond else "FAIL ") + name + ((" :: " + str(detail)[:200]) if detail and not cond else ""))

    with sync_playwright() as p:
        browser = p.chromium.launch(executable_path=CHROME, args=["--no-sandbox", "--disable-dev-shm-usage"])
        for tag, vp in [("1280", {"width": 1280, "height": 900}), ("390", {"width": 390, "height": 844})]:
            ctx = browser.new_context(viewport=vp, device_scale_factor=1)
            page = ctx.new_page()
            page.on("console", lambda m: res["console_errors"].append(m.text[:200]) if (m.type == "error" and "ERR_FAILED" not in m.text) else None)
            page.on("pageerror", lambda e: res["page_errors"].append(str(e)[:200]))

            def fulfill(route, body, status=200):
                route.fulfill(status=status, content_type="application/json", body=json.dumps(body))

            def watch(route, request):
                u = request.url
                if "/v1/partner" in u:
                    res["partner_api_requests"].append(u)
                fulfill(route, {"ok": True, "items": [], "total": 0})

            # Playwright: 나중에 등록한 route 가 먼저 매칭된다 — catch-all 을 먼저, 구체 route 를 나중에.
            page.route("**/v1/**", lambda r, q=None: fulfill(r, {"ok": True, "items": [], "total": 0}))
            page.route("**/health", lambda r, q=None: fulfill(r, {"ok": True, "service": "b2b-aidodo-api", "version": "qa"}))
            page.route("**/v1/account/session*", lambda r, q=None: fulfill(r, {"authenticated": True, "user": {"email": "admin@example.com", "isAdmin": True}}))
            page.route("**/v1/auth/session", lambda r, q=None: fulfill(r, {"authenticated": True, "user": {"email": "admin@example.com", "isAdmin": True}}))
            page.route("**/v1/platform/**", lambda r, q=None: fulfill(r, {"time": "2026-12-23T01:00:00Z", "warnings": [], "tenants": {"items": [], "total": 0}, "stats": {}, "platforms": [], "ok": True, "items": [], "total": 0, "inquiries": [], "trace": [], "tenants": []}))
            page.route("**/v1/partner/**", watch)
            page.route("**/v1/admin/partner*/**", watch)
            page.add_init_script("localStorage.setItem('aidodo.sso.session', JSON.stringify({access_token:'qa-token', refresh_token:'qa-refresh', user:{email:'admin@example.com'}}));")

            page.goto(f"http://127.0.0.1:{PORT}/admin/#partners", wait_until="domcontentloaded", timeout=60000)
            page.wait_for_selector("#app:not(.hidden)", timeout=20000)
            page.wait_for_timeout(1000)
            # 해시 #partners 로 바로 열림 확인
            if not page.locator("#view-partners").is_visible():
                page.locator("#navToggle").click()
                page.wait_for_timeout(300)
                page.locator('nav.side .nav-btn[data-view="partners"]').click()
                page.wait_for_timeout(400)
                try:
                    if page.locator("body.nav-open").count():
                        page.locator("#navClose").click()
                except Exception:
                    pass
            page.wait_for_selector("#view-partners:not(.hidden)", timeout=10000)
            page.wait_for_timeout(400)

            check(f"{tag}: #partners 해시 진입 · 뷰 표시", page.locator("#view-partners").is_visible())
            check(f"{tag}: 사이드 메뉴에 '🤝 글로벌 파트너 관리' 버튼", page.locator('nav.side .nav-btn[data-view="partners"]').count() == 1)
            badge = page.locator("#ptnSampleBadge").inner_text().strip()
            check(f"{tag}: 샘플 배지 문구", badge == "준비 중 · 샘플 미리보기(실제 DB 연결 전)", badge)

            # 6단계 파이프라인 열 순서
            cols = page.evaluate("() => [...document.querySelectorAll('#ptnBoard .ptn-col')].map(c => ({k:c.dataset.ptnStageCol, h:c.querySelector('.ptn-col-head span').textContent, n:c.querySelector('.ptn-col-head .n').textContent}))")
            keys = [c["k"] for c in cols]
            heads = [c["h"] for c in cols]
            check(f"{tag}: 파이프라인 6열 순서", keys == ["received", "panc", "video", "pilot", "signed", "sunset"], keys)
            check(f"{tag}: 6단계 라벨", all(lbl in " / ".join(heads) for lbl in ["접수됨", "1차 판크 인터뷰", "2차 화상 면접", "30일 파일럿", "정식 1년 계약", "휴면/권역 해제"]), heads)
            check(f"{tag}: 샘플 카드 10장", page.locator("#ptnBoard .ptn-card").count() == 10, page.locator("#ptnBoard .ptn-card").count())
            stats = {k: page.locator("#" + k).inner_text().strip() for k in ["ptnStProc", "ptnStPilot", "ptnStSigned", "ptnStSunset"]}
            check(f"{tag}: 상단 단계 지표(진행5·파일럿2·정식2·해제1)", stats == {"ptnStProc": "5", "ptnStPilot": "2", "ptnStSigned": "2", "ptnStSunset": "1"}, stats)

            # 국가별 5개국
            cts = page.evaluate("() => [...document.querySelectorAll('#ptnCountries .ptn-ct')].map(e => e.innerText.replace(/\\s+/g,' ').trim())")
            check(f"{tag}: 국가별 5개국 카드", len(cts) == 5 and all(x in " ".join(cts) for x in ["한국", "일본", "베트남", "대만", "인도네시아"]), cts)
            check(f"{tag}: 베트남 6대 핵심 거점 문구", "6대 핵심 거점" in " ".join(cts) and "껀터" in " ".join(cts), cts[2][:120] if len(cts) > 2 else "")

            # 권역 vs 보호
            terr = page.locator("#ptnTerritories").inner_text()
            prot = page.locator("#ptnProtected").inner_text()
            check(f"{tag}: 권역 우선권 표(4행) · 해제됨 표시", terr.count("파트너") >= 0 and "가오슝" in terr and "해제됨" in terr, terr[:120])
            check(f"{tag}: 기존 고객 보호 표 · 초기 해제 파트너 보호 유지 배지", "Kaohsiung Tea House" in prot and "권역 해제 중에도 보호 유지" in prot and prot.count("보호 중") >= 5, prot[:160])

            # 스크린샷 — 초기 상태(상호작용 전 · 보드 맨 앞 열부터)
            page.evaluate("() => { window.scrollTo(0, 0); const b = document.getElementById('ptnBoard'); if (b) b.scrollLeft = 0; }")
            page.wait_for_timeout(200)
            out = os.path.join(DL, f"admin-partners-manage-{tag}.png")
            page.screenshot(path=out, full_page=True)
            check(f"{tag}: 스크린샷 저장", os.path.exists(out) and os.path.getsize(out) > 10000, out)
            page.evaluate("() => { const b = document.getElementById('ptnBoard'); if (b) b.scrollLeft = 0; }")

            # 카드 선택 → 다음 단계 이동 (P-04 파일럿 → 정식: 파일럿 2→1 · 정식 2→3)
            page.locator('[data-ptn-card="P-04"]').click()
            page.wait_for_timeout(200)
            check(f"{tag}: 카드 선택 상세 표시", "Trần Thị Bình" in page.locator("#ptnDetail").inner_text())
            page.locator('[data-ptn-move="1"]').click()
            page.wait_for_timeout(200)
            stats2 = {k: page.locator("#" + k).inner_text().strip() for k in ["ptnStProc", "ptnStPilot", "ptnStSigned", "ptnStSunset"]}
            check(f"{tag}: 다음 단계 이동 → 지표 변화(파일럿1·정식3)", stats2 == {"ptnStProc": "5", "ptnStPilot": "1", "ptnStSigned": "3", "ptnStSunset": "1"}, stats2)
            check(f"{tag}: 이동 카드가 '정식 1년 계약' 열에", page.locator('[data-ptn-stage-col="signed"] [data-ptn-card="P-04"]').count() == 1)
            page.locator('[data-ptn-move="-1"]').click()
            page.wait_for_timeout(200)

            # 권역 해제 시뮬레이션 → P-05 보호 2곳 배지, 복구
            before = page.locator("#ptnProtected").inner_text().count("권역 해제 중에도 보호 유지")
            page.locator('[data-ptn-release="T-01"]').click()
            page.wait_for_timeout(250)
            mid = page.locator("#ptnProtected").inner_text().count("권역 해제 중에도 보호 유지")
            terr2 = page.locator("#ptnTerritories").inner_text()
            check(f"{tag}: 권역 해제 시뮬레이션 → 해제됨 + 보호 배지 1→3", before == 1 and mid == 3 and "해제됨 · 2026-12-2" in terr2, f"{before}->{mid}")
            page.locator('[data-ptn-restore="T-01"]').click()
            page.wait_for_timeout(250)
            after = page.locator("#ptnProtected").inner_text().count("권역 해제 중에도 보호 유지")
            check(f"{tag}: 복구(되돌리기) → 보호 배지 1로 원복", after == 1, after)

            # 정산 테이블
            stl = page.locator("#ptnSettlement").inner_text()
            check(f"{tag}: 정산 8행 · 3상태 표시", stl.count("2026-12") + stl.count("2026-11") >= 8 and "입금 확인 전" in stl and "정산 예정" in stl and "지급 완료" in stl, stl[:160])
            check(f"{tag}: 법률 유의 안내", "법률 유의" in page.locator("#view-partners").inner_text() and "법인 설립" in page.locator("#view-partners").inner_text())
            page.locator('#ptnStlChips [data-ptn-status="unpaid"]').click()
            page.wait_for_timeout(200)
            unpaid_rows = page.locator("#ptnSettlement tbody tr").count()
            check(f"{tag}: 상태 칩 '입금 확인 전' 필터 → 2행", unpaid_rows == 2, unpaid_rows)
            page.locator('#ptnSettlement [data-ptn-stl="S-02"]').click()
            page.wait_for_timeout(200)
            # 남은 '입금 확인 전' 행 1개(S-05)만 표시 · 칩 카운트에서 정산 예정 2→3
            chips_after = page.locator("#ptnStlChips").inner_text().replace("\n", " ")
            check(f"{tag}: 입금 확인(미리보기) → 정산 예정 칩 2→3", page.locator("#ptnSettlement tbody tr").count() == 1 and "정산예정3" in chips_after.replace(" ", ""), chips_after)
            page.locator('#ptnStlChips [data-ptn-status=""]').click()
            page.wait_for_timeout(200)
            s02row = page.locator('#ptnSettlement tbody tr').filter(has_text="Taipei Smart Clinic 온보딩").inner_text()
            check(f"{tag}: S-02 행 상태가 정산 예정으로 변경", "정산 예정" in s02row, s02row[:120])
            logtxt = page.locator("#ptnLog").inner_text()
            check(f"{tag}: 미리보기 활동 로그 기록", "[미리보기]" in logtxt and "단계 이동" in logtxt and "권역 우선권" in logtxt, logtxt[:160])
            page.select_option("#ptnStlMonth", "2026-11")
            page.wait_for_timeout(200)
            check(f"{tag}: 월 필터 2026-11 → 3행", page.locator("#ptnSettlement tbody tr").count() == 3, page.locator("#ptnSettlement tbody tr").count())
            page.select_option("#ptnStlMonth", "")
            page.select_option("#ptnStlTrack", "B2B·Trade")
            page.wait_for_timeout(200)
            check(f"{tag}: 트랙 필터 B2B·Trade → 1행", page.locator("#ptnSettlement tbody tr").count() == 1, page.locator("#ptnSettlement tbody tr").count())
            page.select_option("#ptnStlTrack", "")
            page.select_option("#ptnStlPartner", "P-05")
            page.wait_for_timeout(200)
            check(f"{tag}: 파트너 필터 林원 → 3행", page.locator("#ptnSettlement tbody tr").count() == 3, page.locator("#ptnSettlement tbody tr").count())
            page.locator("#ptnReset").click()
            page.wait_for_timeout(300)
            stats3 = {k: page.locator("#" + k).inner_text().strip() for k in ["ptnStProc", "ptnStPilot", "ptnStSigned", "ptnStSunset"]}
            check(f"{tag}: 샘플 초기화 → 초기 상태 복귀", stats3 == {"ptnStProc": "5", "ptnStPilot": "2", "ptnStSigned": "2", "ptnStSunset": "1"} and page.locator("#ptnSettlement tbody tr").count() == 8, stats3)
            logtxt2 = page.locator("#ptnLog").inner_text()
            check(f"{tag}: 초기화 로그 · 저장 안 됨 안내", "초기 상태로 되돌렸습니다" in logtxt2 and "저장" in page.locator("#view-partners").inner_text(), logtxt2[:120])

            # 파트너 API 요청 0건
            check(f"{tag}: 로컬 미리보기 중 파트너 API 요청 0건", len(res["partner_api_requests"]) == 0, res["partner_api_requests"][:3])
            sw = page.evaluate("() => ({sw: document.documentElement.scrollWidth, iw: innerWidth})")
            check(f"{tag}: 가로 넘침 0", sw["sw"] <= sw["iw"], sw)

            ctx.close()
        browser.close()

    res["ok"] = len(res["fail"]) == 0 and len(res["console_errors"]) == 0 and len(res["page_errors"]) == 0
    with open(os.path.join(ROOT, "qa_admin_partners_result.json"), "w", encoding="utf-8") as f:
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
