"""🎯 영실이(영업 실행) → 보내미 SNS 대기 큐 — 어드민 #outreach 화면 QA.

모드:
  mock  : admin/index.html 을 로컬 정적 서버로 열고 api.aidodo.kr 응답을 모의 데이터로 갈아끼운다.
  live  : https://cloud.aidodo.kr/admin/ 라이브 + api.aidodo.kr 실응답 (관리자 키 세션 주입).

확인 항목 (1440×900 · 390×844)
  · 4단 파이프라인 카드(캐미 → 캐리 → 영실이 → 보내미)와 값
  · 채널 필터 칩(전체/이메일/SNS) — SNS 클릭 시 queue?channel=sns 요청
  · SNS 대기 큐 — 플랫폼 배지 · 승인 대기 상태 · 원클릭 복사 · 미리보기/게시 승인 버튼
  · 가로 넘침 0px · 콘솔 에러 0 · 페이지 에러 0
스크린샷: downloads/outreach-youngsil-{1440|390|sns-1440|sns-390}.png
"""
import asyncio, functools, http.server, json, os, socketserver, sys, threading

os.environ.setdefault("LD_LIBRARY_PATH", "/workspace/.libs/ext/usr/lib/x86_64-linux-gnu")
from playwright.async_api import async_playwright  # noqa: E402

ROOT = "/workspace/work/kr-ax-cloud"
PORT = 8931
ORIGIN = "http://127.0.0.1:%d" % PORT
OUT = "/workspace/downloads"
MODE = sys.argv[1] if len(sys.argv) > 1 else "mock"
ADMIN_KEY = os.environ.get("PLATFORM_ADMIN_KEY", "")

SNS_ROW_1 = {
    "id": "11111111-1111-1111-1111-111111111111",
    "channel": "sns",
    "entity_type": "sme",
    "source": "carry_leads",
    "company_name": "Geocomply Usa",
    "country": "US",
    "country_name": "미국",
    "city": "라스베이거스",
    "sector": "Software",
    "website": "https://www.geocomply.com",
    "email": None,
    "phone": "+18888229339",
    "sns": {"linkedin": "https://www.linkedin.com/company/geocomply"},
    "sns_platform": "linkedin",
    "sns_platform_label": "LinkedIn message",
    "sns_url": "https://www.linkedin.com/company/geocomply",
    "lang": "en",
    "subject": "Geocomply Usa: a short check of your public listing",
    "copy_text": "Hello Geocomply Usa, this is AIDODO.\n\nBased on your public company information, we prepared a short preview of (1) how the company appears in AI search and (2) an AI desk that answers product, quotation and lead-time enquiries around the clock.\nhttps://cs.aidodo.kr/sample/?name=Geocomply_Usa&url=https://www.geocomply.com&type=corp&geo=Las_Vegas&lang=en\nIf this is not relevant, simply ignore this message.",
    "char_count": 452,
    "char_limit": 520,
    "over_limit": False,
    "status": "queued",
    "raw_meta": {"sns_platform": "linkedin", "sns_platform_label": "LinkedIn message", "sns_url": "https://www.linkedin.com/company/geocomply", "char_count": 452, "char_limit": 520, "generator": "영실이(영업 실행)", "carry_channel": "sns"},
    "created_at": "2026-12-18T00:52:00.000Z",
}
SNS_ROW_2 = {
    "id": "22222222-2222-2222-2222-222222222222",
    "channel": "sns",
    "entity_type": "smb",
    "source": "kamf_carry",
    "company_name": "The Coffee",
    "country": "AE",
    "country_name": "아랍에미리트",
    "city": "두바이",
    "sector": "카페",
    "website": "https://thecoffee.jp/",
    "email": None,
    "sns": {"instagram": "https://www.instagram.com/thecoffee.jp"},
    "sns_platform": "instagram",
    "sns_platform_label": "Instagram DM",
    "sns_url": "https://www.instagram.com/thecoffee.jp",
    "lang": "en",
    "subject": "The Coffee: a short check of your public listing",
    "copy_text": "Hello, this is AIDODO.\nWhen local customers search on ChatGPT or Google AI, a shop whose details are not clearly published loses them to the one next door.\nWe prepared a preview of a dedicated AI manager and your nearby comparison: 1) AI search & nearby comparison 2) dedicated AI manager 3) mobile pre-visit form & review link 4) repeat-visit CRM.\nhttps://cs.aidodo.kr/sample/?name=The_Coffee&url=https://thecoffee.jp/&type=store&sector=cafe&geo=Dubai&lang=en\nThere is no charge for checking it. Reply \"stop\" to opt out.",
    "char_count": 551,
    "char_limit": 520,
    "over_limit": True,
    "status": "ready",
    "raw_meta": {"sns_platform": "instagram", "sns_platform_label": "Instagram DM", "sns_url": "https://www.instagram.com/thecoffee.jp", "char_count": 551, "char_limit": 520, "over_limit": True, "generator": "영실이(영업 실행)", "carry_channel": "sns"},
    "created_at": "2026-12-18T00:50:00.000Z",
}
EMAIL_ROW = {
    "id": "33333333-3333-3333-3333-333333333333",
    "channel": "email",
    "entity_type": "sme",
    "source": "carry_leads",
    "company_name": "Kanzlei Stelkens",
    "country": "DE",
    "country_name": "독일",
    "city": "뮌헨",
    "sector": "Law",
    "website": "https://kanzlei-stelkens.de",
    "email": "kontakt@kanzlei-stelkens.de",
    "phone": "",
    "sns": {},
    "lang": "en",
    "subject": "Kanzlei Stelkens: a check of your public listing, AI search and customer enquiries",
    "status": "queued",
    "raw_meta": {"ai": False, "generator": "영실이(영업 실행)", "carry_channel": "email"},
    "created_at": "2026-12-18T00:51:00.000Z",
}

MOCK_STATUS = {
    "ok": True, "apiVersion": "1.0.0", "time": "2026-12-18T01:00:00.000Z",
    "agent": {"name": "영실이", "official_name": "영실이", "label": "영실이(영업 실행)", "role": "영업 실행"},
    "pipeline": {"order": [{"key": "cami", "name": "캐미", "role": "수집"}, {"key": "carry", "name": "캐리", "role": "연락처·SNS 추출·분류"}, {"key": "youngsil", "name": "영실이", "role": "영업 실행·초안"}, {"key": "bonaemi", "name": "보내미", "role": "발송·반송·수신거부"}]},
    "config": {"enabled": True, "mode": "approval_required", "daily_cap": 50, "per_run": 10, "batch_size": 20, "channels": ["email", "sns"], "sources": ["kr_companies", "global_sme", "mined_leads", "carry_leads", "kamf_carry"], "ai_enabled": True, "last_generate_at": "2026-12-18T00:52:00.000Z", "last_send_at": None, "last_status": "generated 2 (B4)", "last_error": None},
    "counts": {"by_status": {"queued": 3, "ready": 1, "sent": 12, "failed": 1, "rejected": 2}, "by_channel": {"email": 12, "sns": 7}, "by_entity": {"smb": 5, "sme": 14}, "total": 19},
    "today": {"sent": 0, "cap": 50, "remaining_amount": 50},
    "provider": {"resend": True, "from": "AIDODO B2B Desk <b2b@aidodo.kr>", "reply_to": "bitcard1@gmail.com"},
    "identity": {"group": "AIDODO 글로벌 비즈니스 그룹", "site": "https://aidodo.kr", "sample_base": "https://cs.aidodo.kr/sample/"},
    "carry_handoff": {"sources": ["carry_leads", "kamf_carry"], "by_source": {"carry_leads": 9, "kamf_carry": 2}, "total": 11},
    "sns_queue": {"mode": "manual_approval", "auto_send": False, "webhook": {"configured": False, "ready": False, "note": "외부 발송 웹훅 미설정 — 플랫폼별 문구를 복사해 직접 DM/메시지를 보내고 [게시 완료]로 기록합니다."}, "by_platform": [{"platform": "linkedin", "queued": 2, "ready": 0, "sent": 1, "failed": 0}, {"platform": "instagram", "queued": 0, "ready": 1, "sent": 0, "failed": 0}], "total": 4},
    "sources": [{"id": "kr_companies", "label": "국내 기업 DB", "entity_type": "sme"}, {"id": "global_sme", "label": "전 세계 중소기업 DB", "entity_type": "sme"}, {"id": "mined_leads", "label": "24시 발굴 리드", "entity_type": None}, {"id": "carry_leads", "label": "캐리 보강 리드(이메일·SNS)", "entity_type": None, "carry": True}, {"id": "kamf_carry", "label": "캐리 보강 KAMF 매장", "entity_type": "smb", "carry": True}],
    "worker": {"name": "보내미", "official_name": "보내미", "role": "발송", "code": "BONAEMI · 5", "total": 5, "active": 0, "idle": 5, "started": True, "worker_count": 5, "interval_sec": 600, "running": False, "next_run_at": "2026-12-18T01:05:00.000Z", "send_owner": "BONAEMI 1", "workers": [
        {"id": "BONAEMI 1", "key": "B1", "lane": "국내 기업 DB", "purpose": "국내 기업 초안 · 발송 전담", "sources": ["kr_companies"], "send_owner": True, "active": False, "status": "idle", "totals": {"generated": 4, "sent": 12}, "last_result": {"at": "2026-12-18T00:50:00.000Z", "skipped": "queued_enough"}},
        {"id": "BONAEMI 2", "key": "B2", "lane": "전 세계 중소기업", "purpose": "전 세계 중소기업 초안", "sources": ["global_sme"], "send_owner": False, "active": False, "status": "idle", "totals": {"generated": 2}, "last_result": {"at": "2026-12-18T00:50:00.000Z", "generated": 2, "duplicates": 0}},
        {"id": "BONAEMI 3", "key": "B3", "lane": "KAMF 매장 리드", "purpose": "발굴 + 캐리 인계(smb) 초안", "sources": ["mined_leads", "carry_leads", "kamf_carry"], "send_owner": False, "active": False, "status": "idle", "totals": {"generated": 1}, "last_result": {"at": "2026-12-18T00:50:00.000Z", "generated": 1, "duplicates": 1}},
        {"id": "BONAEMI 4", "key": "B4", "lane": "중소기업·공공 리드", "purpose": "발굴 + 캐리 인계(sme·public) 초안", "sources": ["mined_leads", "carry_leads"], "send_owner": False, "active": False, "status": "idle", "totals": {"generated": 3}, "last_result": {"at": "2026-12-18T00:50:00.000Z", "generated": 3, "duplicates": 0}},
        {"id": "BONAEMI 5", "key": "B5", "lane": "통합 보충", "purpose": "모든 소스 라운드로빈 보충", "sources": ["kr_companies", "global_sme", "mined_leads"], "send_owner": False, "active": False, "status": "idle", "top_up": True, "totals": {"generated": 0}, "last_result": {"at": "2026-12-18T00:50:00.000Z", "skipped": "top_up_idle"}},
    ], "bonaemi": {"total": 5, "active": 0, "idle": 5, "workers": []}},
    "bonaemi": {"total": 5, "active": 0, "idle": 5},
}
MOCK_MINING = {"ok": True, "summary": {"total": 2601476, "smb": 4675, "sme": 2594567, "public": 2234, "today": 274057, "with_email": 636150, "verified_email": 712433, "with_sns": 850853, "countries": 67, "cities": 67}}
MOCK_SNSQ = {
    "ok": True, "total": 4, "limit": 30, "offset": 0, "has_more": False,
    "mode": "manual_approval", "auto_send": False,
    "webhook": MOCK_STATUS["sns_queue"]["webhook"],
    "by_platform": MOCK_STATUS["sns_queue"]["by_platform"],
    "policy": "SNS 초안은 승인 전까지 queued(대기)로만 머뭅니다.",
    "rows": [SNS_ROW_1, SNS_ROW_2],
}
MOCK_QUEUE = {"ok": True, "total": 19, "limit": 20, "offset": 0, "has_more": False, "rows": [SNS_ROW_1, SNS_ROW_2, EMAIL_ROW]}
MOCK_OVERVIEW = {"ok": True, "kpi": {}, "platforms": [], "inquiries": {}, "outreach": {"store": True}, "kamf": {}, "time": "2026-12-18T01:00:00.000Z"}

CORS = {
    "access-control-allow-origin": ORIGIN,
    "access-control-allow-credentials": "true",
    "access-control-allow-headers": "content-type,x-admin-key,authorization",
    "access-control-allow-methods": "GET,POST,OPTIONS",
    "cache-control": "no-store",
    "content-type": "application/json",
}
SEEN = []


def serve():
    handler = functools.partial(http.server.SimpleHTTPRequestHandler, directory=ROOT)
    socketserver.TCPServer.allow_reuse_address = True
    httpd = socketserver.TCPServer(("127.0.0.1", PORT), handler)
    threading.Thread(target=httpd.serve_forever, daemon=True).start()
    return httpd


async def route_mock(route, request):
    if request.method == "OPTIONS":
        await route.fulfill(status=204, headers=CORS, body="")
        return
    path = request.url.split("api.aidodo.kr", 1)[1]
    base = path.split("?")[0]
    SEEN.append(path)
    if base == "/health":
        body = {"ok": True, "service": "b2b-aidodo-api", "version": "qa-mock"}
    elif base == "/v1/platform/overview":
        body = MOCK_OVERVIEW
    elif base == "/v1/platform/outreach/status":
        body = MOCK_STATUS
    elif base == "/v1/platform/outreach/sns-queue":
        body = MOCK_SNSQ
    elif base == "/v1/platform/outreach/queue":
        body = MOCK_QUEUE
    elif base == "/v1/platform/mining/status":
        body = MOCK_MINING
    else:
        body = {"ok": True, "rows": [], "items": [], "total": 0, "count": 0}
    await route.fulfill(status=200, headers=CORS, body=json.dumps(body, ensure_ascii=False))


async def run(width, height, tag):
    async with async_playwright() as p:
        b = await p.chromium.launch()
        ctx = await b.new_context(viewport={"width": width, "height": height}, device_scale_factor=1)
        if MODE == "mock":
            await ctx.route("https://api.aidodo.kr/**", route_mock)
        else:
            await ctx.add_init_script(
                "(k) => { try { sessionStorage.setItem('krx.admin.key', k); sessionStorage.setItem('krx.admin.api', 'https://api.aidodo.kr'); } catch (e) {} }",
                ADMIN_KEY,
            )
        pg = await ctx.new_page()
        errors = []
        pg.on("console", lambda m: errors.append(("console: " + m.text)[:200]) if m.type == "error" else None)
        pg.on("pageerror", lambda e: errors.append(("pageerror: " + str(e))[:200]))
        if MODE == "mock":
            await pg.goto(ORIGIN + "/admin/", wait_until="domcontentloaded", timeout=60000)
            await pg.fill("#keyInput", "qa-local-key")
            await pg.click("#loginBtn")
        else:
            await pg.goto("https://cloud.aidodo.kr/admin/", wait_until="domcontentloaded", timeout=60000)
        await pg.wait_for_selector("#app:not(.hidden)", timeout=40000)
        await pg.wait_for_timeout(1200)

        # #outreach 뷰로 이동 — 좌측 메뉴는 ☰ 서랍을 열어서 누른다.
        await pg.click("#navToggle")
        await pg.wait_for_timeout(500)
        await pg.click('.nav-btn[data-view="outreach"]')
        await pg.wait_for_timeout(500)
        await pg.keyboard.press("Escape")
        await pg.wait_for_selector("#view-outreach:not(.hidden)", timeout=30000)
        await pg.wait_for_timeout(2200)
        await pg.screenshot(path=os.path.join(OUT, "outreach-youngsil-%s.png" % tag), full_page=False)

        metrics = await pg.evaluate(
            """() => {
              const v = document.getElementById('view-outreach');
              const r = v.getBoundingClientRect();
              const pipe = [...v.querySelectorAll('.ot-pipe .stage')].map(s => ({key: s.dataset.stage, big: s.querySelector('.big').textContent.trim(), sub: s.querySelector('.sub').textContent.trim()}));
              const cards = [...v.querySelectorAll('.ot-snscard')].map(c => ({pf: (c.querySelector('.ot-pf')||{}).textContent, company: (c.querySelector('b')||{}).textContent, status: (c.querySelector('.badge')||{}).textContent, btns: [...c.querySelectorAll('button')].map(b=>b.textContent.trim())}));
              return {overflow: document.documentElement.scrollWidth - innerWidth, viewOverflow: v.scrollWidth - v.clientWidth,
                      pipe, cards, title: (v.querySelector('h2')||{}).textContent,
                      snsBadge: (document.getElementById('otSnsBadge')||{}).textContent,
                      pipeBadge: (document.getElementById('otPipeBadge')||{}).textContent,
                      chips: [...v.querySelectorAll('#otChannelChips .chip')].map(c => ({t: c.textContent.trim(), on: c.classList.contains('on')}))};
            }"""
        )

        # 스크롤해서 SNS 대기 큐 패널이 보이게 한 장 더
        if await pg.locator("#otSnsPanel").count():
            await pg.evaluate("document.getElementById('otSnsPanel').scrollIntoView({block:'start'})")
            await pg.wait_for_timeout(500)
            await pg.screenshot(path=os.path.join(OUT, "outreach-youngsil-sns-%s.png" % tag), full_page=False)

        # SNS 채널 필터 칩 클릭
        await pg.evaluate("window.scrollTo(0,0)")
        await pg.click('#otChannelChips .chip[data-otchannel="sns"]')
        await pg.wait_for_timeout(1200)
        chip_state = await pg.evaluate("() => ({on: [...document.querySelectorAll('#otChannelChips .chip')].filter(c=>c.classList.contains('on')).map(c=>c.dataset.otchannel)})")

        # 미리보기 모달(첫 SNS 카드)
        modal = None
        if await pg.locator("#otSnsList [data-otview]").count():
            await pg.locator("#otSnsList [data-otview]").first.click()
            await pg.wait_for_timeout(700)
            modal = await pg.evaluate("() => ({open: Boolean(document.querySelector('.modal-card, .modal, [role=dialog]')), copyBtn: Boolean(document.getElementById('otCopy'))})")
            await pg.keyboard.press("Escape")
            await pg.wait_for_timeout(300)
        await pg.screenshot(path=os.path.join(OUT, "outreach-youngsil-sns-filter-%s.png" % tag), full_page=False)

        res = {"mode": MODE, "w": width, "h": height, "metrics": metrics, "chip": chip_state, "modal": modal,
               "errors": errors, "seen_sns_queue": any("/v1/platform/outreach/sns-queue" in x for x in SEEN),
               "seen_queue_sns_filter": any("/v1/platform/outreach/queue?" in x and "channel=sns" in x for x in SEEN)}
        await b.close()
        return res


async def main():
    httpd = serve() if MODE == "mock" else None
    out = []
    for (w, h, tag) in [(1440, 900, "1440"), (390, 844, "390")]:
        out.append(await run(w, h, tag))
    if httpd:
        httpd.shutdown()
    print(json.dumps(out, ensure_ascii=False, indent=1))
    json.dump(out, open("/workspace/work/kr-ax-cloud/qa_outreach_youngsil_%s.json" % MODE, "w"), ensure_ascii=False, indent=1)


asyncio.run(main())
