#!/usr/bin/env python3
"""🗺️⑤ Global Lake 정제 현황 카드 — 로컬 QA (고정 API 응답 + 실제 admin/global-lake-stats.json)

admin/index.html 을 정적 서버(127.0.0.1:8957)로 열고, api.aidodo.kr 호출만 mock 으로 갈아끼운다.
  · 관리자 로그인: #keyInput + #loginBtn (GET /v1/platform/overview mock)
  · global-lake-stats.json 은 정적 서버에서 실제 파일을 그대로 읽는다.

확인 (1440×900 · 390×844):
  · 전체 상황판(#ovBoard)에 ⑤ Global Lake 정제 현황 카드 표시 · 기존 4대 축 카드 4장 유지(총 5장)
  · 원시(bronze) → 중복 제거 활성 고유(silver) → 마이닝 큐(gold) → 운영 DB 알짜 적재(lake_carry) 4단계 값이
    admin/global-lake-stats.json 스냅샷과 일치
  · 'Lake (중복 제거 전 원시 포함, 운영 DB와 별도)' 안내 + 운영 DB 정본(116,021,195) 미합산 문구
  · 기준 시각(generated_at) · lake_carry 시각 · 스냅샷 경로 표기
  · 가로 넘침 0px (문서 · 카드 · 단계 박스) · 콘솔 오류 0 · 페이지 오류 0
  · ☰ 접힘형 서랍 열기/닫기 정상 · KO/EN 전환 시 라벨 치환(↔) · 남은 {placeholder} 0
  · 스크린샷: downloads/admin-global-lake-card-{1440|390}.png (+ 카드 요소 크롭)
"""
import asyncio
import functools
import http.server
import json
import os
import socketserver
import threading

os.environ.setdefault("LD_LIBRARY_PATH", "/workspace/.libs/ext/usr/lib/x86_64-linux-gnu")
from playwright.async_api import async_playwright  # noqa: E402

ROOT = "/workspace/work/kr-ax-cloud"
PORT = 8957
ORIGIN = "http://127.0.0.1:%d" % PORT
FIX = os.path.join(ROOT, "qa-fixtures", "agentmap")
DAILY = os.path.join(ROOT, "qa-fixtures", "mining-daily.json")
SNAP = os.path.join(ROOT, "admin", "global-lake-stats.json")
SHOTS = "/workspace/downloads"
RESULT = os.path.join(ROOT, "qa_admin_global_lake_result.json")

ROUTES = {
    "/v1/cs/catalog": "catalog.json",
    "/v1/platform/mining/status": "mining.json",
    "/v1/platform/sales/overview": "sales.json",
    "/v1/platform/sales/pipeline": "pipeline.json",
    "/v1/platform/pro/experts": "pro.json",
    "/v1/admin/cs/summary": "cs.json",
    "/v1/platform/trace/pay/summary": "pay.json",
    "/v1/platform/overview": "overview.json",
    "/v1/admin/trace/geo": "tracegeo.json",
    "/v1/platform/outreach/status": "outreach.json",
    "/v1/admin/divisions/status": "divisions.json",
}

PUBLIC_STATS = {
    "ok": True,
    "time": "2026-12-24T15:05:00Z",
    "unified_total": 116023230,
    "unified": {
        "total": 116023230,
        "breakdown": {
            "overture_rows": 99022406,
            "stores": 7595070,
            "leads": 5278683,
            "kr_companies": 3822435,
            "public_institutions": 180,
            "g2b_awards": 304456,
        },
        "live": {"combined_total": 12873753},
        "carry": {"email": 29158, "sns": 32927},
    },
    "mining": {"total": 5278683, "today": 1234, "with_email": 29158, "with_sns": 32927, "countries": 147},
    "stores": {"total": 7595070},
    "agents": {
        "store": {"active": 4, "total": 4, "idle": 0, "cycling": True},
        "region": {"active": 1, "total": 1, "idle": 0},
    },
    "g2b": {"awards": 304456, "award_winners": 105269, "demand_orgs": 24226},
}

BUILTIN = {
    "/v1/platform/inquiries": {"ok": True, "total": 0, "inquiries": []},
    "/v1/platform/members": {"ok": True, "total": 0, "returned": 0, "members": []},
    "/v1/kamf/stats": {"ok": True},
    "/v1/platform/mining/targets": {"ok": True, "total": 0, "rows": []},
    "/v1/platform/mining/leads": {"ok": True, "total": 0, "rows": []},
    "/v1/platform/invoices": {"ok": True, "count": 0, "invoices": [], "summary": {"amount": 0}},
    "/v1/account/config": {"ok": True},
    "/v1/account/session": {"ok": True, "authenticated": False},
    "/v1/auth/session": {"ok": True, "authenticated": False},
    "/v1/admin/boardroom/meta": {"ok": True},
    "/v1/admin/boardroom/threads": {"ok": True, "threads": []},
    "/v1/admin/kamf-collect/status": {"ok": True},
    "/v1/admin/ppr/compare": {"ok": True},
    "/v1/db/stats": {"ok": True},
    "/v1/db/facets": {"ok": True, "countries": [], "sectors": [], "sources": []},
    "/v1/db/search": {"ok": True, "total": 0, "rows": []},
    "/v1/kamf/health": {"ok": True, "version": "qa"},
    "/v1/showcase/health": {"ok": True},
    "/v1/platform/billing/events": {"ok": True, "events": []},
    "/v1/platform/outreach/queue": {"ok": True, "total": 0, "rows": []},
    "/v1/platform/outreach/sns-queue": {"ok": True, "total": 0, "rows": []},
    "/v1/platform/pro/consultations": {"ok": True, "rows": []},
    "/v1/platform/sales/accounts": {"ok": True, "rows": []},
    "/v1/platform/sales/catalog": {"ok": True, "rows": []},
    "/v1/platform/sales/markets": {"ok": True, "rows": []},
    "/v1/platform/sales/opportunities": {"ok": True, "rows": []},
    "/v1/platform/settlements": {"ok": True, "rows": []},
    "/v1/platform/settlements/overview": {"ok": True},
    "/v1/platform/settlements/trace": {"ok": True, "rows": []},
    "/v1/platform/tenants": {"ok": True, "items": [], "count": 0},
    "/v1/platform/trace/pay": {"ok": True, "rows": []},
    "/v1/g2b/status": {"ok": True},
    "/v1/dodo/approvals": {"ok": True, "items": [], "total": 0},
    "/v1/dodo/rsi/actors": {"ok": True, "workers": []},
    "/v1/dodo/rsi/summary": {"ok": True},
    "/v1/public/stats": PUBLIC_STATS,
}

CORS = {
    "access-control-allow-origin": ORIGIN,
    "access-control-allow-credentials": "true",
    "access-control-allow-headers": "content-type,x-admin-key,authorization",
    "access-control-allow-methods": "GET,POST,OPTIONS",
    "cache-control": "no-store",
}


def serve():
    handler = functools.partial(http.server.SimpleHTTPRequestHandler, directory=ROOT)
    socketserver.TCPServer.allow_reuse_address = True
    httpd = socketserver.TCPServer(("127.0.0.1", PORT), handler)
    threading.Thread(target=httpd.serve_forever, daemon=True).start()
    return httpd


async def route_api(route, request):
    if request.method == "OPTIONS":
        await route.fulfill(status=204, headers=CORS, body="")
        return
    url = request.url
    path = url.split("api.aidodo.kr", 1)[1].split("?")[0]
    body = None
    if path in ("/health", "/"):
        body = {"ok": True, "service": "b2b-aidodo-api", "version": "qa-mock"}
    elif path == "/v1/admin/mining/daily-stats":
        body = json.load(open(DAILY, encoding="utf-8"))
    elif path in BUILTIN:
        body = BUILTIN[path]
    elif path in ROUTES:
        body = json.load(open(os.path.join(FIX, ROUTES[path]), encoding="utf-8"))
    if body is None:
        body = {"ok": True, "items": [], "rows": [], "total": 0}
    await route.fulfill(status=200, headers={**CORS, "content-type": "application/json"},
                        body=json.dumps(body, ensure_ascii=False))


PROBE = """() => {
  const card = document.getElementById('ovbLake');
  if (!card) return { has: false };
  const txt = (id) => { const e = document.getElementById(id); return e ? e.innerText.replace(/\\s+/g, ' ').trim() : null; };
  const r = card.getBoundingClientRect();
  const flow = card.querySelector('.ovb-lake-flow');
  const stepEls = [...card.querySelectorAll('.ovb-lake-step')];
  const steps = stepEls.map(e => {
    const b = e.getBoundingClientRect();
    return {
      k: (e.querySelector('.k')?.innerText || '').replace(/\\s+/g, ' ').trim(),
      v: (e.querySelector('.v')?.innerText || '').trim(),
      s: (e.querySelector('.s')?.innerText || '').replace(/\\s+/g, ' ').trim(),
      overflow: e.scrollWidth - e.clientWidth,
      left: Math.round(b.left), right: Math.round(b.right),
    };
  });
  const cards = [...document.querySelectorAll('#ovBoard .ovb-card')].map(c => ({
    axis: c.dataset.axis, visible: c.offsetParent !== null,
    w: Math.round(c.getBoundingClientRect().width), overflow: c.scrollWidth - c.clientWidth,
  }));
  return {
    has: true, visible: card.offsetParent !== null,
    cardTop: Math.round(r.top), cardBottom: Math.round(r.bottom),
    cardW: Math.round(r.width), cardLeft: Math.round(r.left), cardRight: Math.round(r.right),
    docW: document.documentElement.scrollWidth, innerW: innerWidth,
    overflow: document.documentElement.scrollWidth - innerWidth,
    bodyOverflow: document.body.scrollWidth - innerWidth,
    cardOverflow: card.scrollWidth - card.clientWidth,
    flowOverflow: flow ? flow.scrollWidth - flow.clientWidth : null,
    steps,
    raw: txt('ovbLakeRaw'), silver: txt('ovbLakeSilver'), queue: txt('ovbLakeQueue'), op: txt('ovbLakeOp'),
    rawSub: txt('ovbLakeRawSub'), silverSub: txt('ovbLakeSilverSub'),
    queueSub: txt('ovbLakeQueueSub'), opSub: txt('ovbLakeOpSub'),
    note: txt('ovbLakeNote'), meta: txt('ovbLakeMeta'),
    metaTitle: (document.getElementById('ovbLakeMeta') || {}).title || '',
    dbStores: txt('ovbDbStores'),
    dbLakeBox: !!document.getElementById('ovbDbLake'),
    dbLakeSilver: txt('ovbDbLakeSilver'), dbLakeUsable: txt('ovbDbLakeUsable'), dbLakeNote: txt('ovbDbLakeNote'),
    dbLakeNoteHtml: (document.getElementById('ovbDbLakeNote') || {}).innerHTML || '',
    dbLakeNoteTitle: (document.getElementById('ovbDbLakeNote') || {}).title || '',
    dbLakeSilverTitle: (document.getElementById('ovbDbLakeSilver') || {}).title || '',
    silverSubTitle: (document.getElementById('ovbLakeSilverSub') || {}).title || '',
    dbLakeOverflow: (() => { const e = document.getElementById('ovbDbLake'); return e ? e.scrollWidth - e.clientWidth : null; })(),
    dbLakeCells: [...document.querySelectorAll('#ovbDbLake .ovb-db-lake-cell')].map(e => { const b = e.getBoundingClientRect(); return { w: Math.round(b.width), left: Math.round(b.left), right: Math.round(b.right), overflow: e.scrollWidth - e.clientWidth }; }),
    title: (card.querySelector('.ovb-title b') || {}).textContent,
    small: (card.querySelector('.ovb-title small') || {}).textContent,
    chip: (card.querySelector('.ovb-chip') || {}).textContent,
    gridCols: getComputedStyle(document.querySelector('#ovBoard .ovb-grid')).gridTemplateColumns.split(' ').length,
    cards,
    placeholderLeft: /\\{[a-zA-Z_]+\\}/.test(card.innerText),
    dataOvPlaceholder: [...card.querySelectorAll('[data-ov]')].filter(e => /\\{[a-zA-Z_]+\\}/.test(e.textContent)).map(e => e.textContent),
    drawerOpen: document.body.classList.contains('nav-open'),
    sideVisible: (() => { const s = document.getElementById('sideNav'); if (!s) return null; const b = s.getBoundingClientRect(); return s.getAttribute('aria-hidden') === 'false' && b.width > 0; })(),
  };
}"""


def fnum(n):
    return f"{int(n):,}"


async def run(width, height, tag, snap):
    b = snap["bronze"]
    s = snap["silver"]
    q = snap["queue"]
    op = snap["operating"]["lake_carry"]
    exp_raw = fnum(b["rows"]) + "행"
    exp_silver = fnum(s["active_unique"]) + "건"
    exp_queue = fnum(q["rows"]) + "건"
    exp_op = fnum(op["inserted"]) + "건"
    exp_mb = f"{op['insert_bytes'] / (1024 * 1024):.2f}MB"

    result = {"tag": tag, "w": width, "h": height, "checks": [], "fail": [], "errors": []}

    def check(name, cond, detail=""):
        ok = bool(cond)
        result["checks"].append({"name": name, "ok": ok, "detail": str(detail)[:400]})
        if not ok:
            result["fail"].append(name)
        print(("PASS " if ok else "FAIL ") + f"[{tag}] " + name + (f" :: {str(detail)[:240]}" if detail and not ok else ""))

    async with async_playwright() as p:
        browser = await p.chromium.launch()
        ctx = await browser.new_context(viewport={"width": width, "height": height}, device_scale_factor=1,
                                        locale="ko-KR", timezone_id="Asia/Ho_Chi_Minh")
        await ctx.route("https://api.aidodo.kr/**", route_api)
        pg = await ctx.new_page()
        errors = []
        pg.on("console", lambda m: errors.append(("console: " + m.text)[:200]) if m.type == "error" else None)
        pg.on("pageerror", lambda e: errors.append(("pageerror: " + str(e))[:200]))

        await pg.goto(ORIGIN + "/admin/", wait_until="domcontentloaded", timeout=60000)
        await pg.fill("#keyInput", "qa-local-key")
        await pg.click("#loginBtn")
        await pg.wait_for_selector("#app:not(.hidden)", timeout=30000)
        # 상황판 카드가 다 그려질 때까지(스냅샷 fetch 결과가 숫자로 표시될 때까지)
        try:
            await pg.wait_for_function("() => { const e = document.getElementById('ovbLakeRaw'); return e && e.textContent.trim() !== '—' && e.textContent.trim() !== ''; }", timeout=20000)
        except Exception:
            pass
        await pg.wait_for_timeout(1600)

        probe = await pg.evaluate(PROBE)
        result["probe"] = probe

        check("⑤ Global Lake 카드 존재·표시", probe.get("has") and probe.get("visible"), probe.get("has"))
        check("기존 4대 축 카드 4장 + 신규 1장 = 5장", [c["axis"] for c in probe.get("cards", [])] == ["db", "pipeline", "cs", "office", "lake"], [c["axis"] for c in probe.get("cards", [])])
        check("기존 4장 모두 표시", all(c["visible"] for c in probe.get("cards", [])[:4]))
        check("카드 제목", "Global Lake" in (probe.get("title") or ""), probe.get("title"))
        check("카드 칩(별도 트랙 · 운영 DB 미합산)", probe.get("chip") == "별도 트랙 · 운영 DB 미합산", probe.get("chip"))
        check("4단계 라벨", len(probe.get("steps", [])) == 4 and all(x in " ".join(st["k"] for st in probe["steps"]) for x in ["bronze", "silver", "gold", "lake_carry"]), [st["k"] for st in probe.get("steps", [])])

        check("원시(bronze) 값 일치", probe.get("raw") == exp_raw, f"{probe.get('raw')} vs {exp_raw}")
        check("Silver 활성 고유 값 일치", probe.get("silver") == exp_silver, f"{probe.get('silver')} vs {exp_silver}")
        check("마이닝 큐 값 일치", probe.get("queue") == exp_queue, f"{probe.get('queue')} vs {exp_queue}")
        check("운영 DB 알짜 적재(lake_carry) 값 일치", probe.get("op") == exp_op, f"{probe.get('op')} vs {exp_op}")

        check("원시 서브(파일·용량·UK CH)", fnum(b["files"]) + "파일" in (probe.get("rawSub") or "") and "P1~P3 " + fnum(b["rows_p1_p3"]) in (probe.get("rawSub") or "") and "UK CH " + fnum(b["rows_p4_uk_ch"]) in (probe.get("rawSub") or ""), probe.get("rawSub"))
        check("Silver 서브(활성−중복·이메일/SNS)", f"활성 {fnum(s['active'])}" in (probe.get("silverSub") or "") and f"교차중복 {fnum(s['active_dup_removed'])}" in (probe.get("silverSub") or "") and f"이메일 {fnum(s['email'])}" in (probe.get("silverSub") or ""), probe.get("silverSub"))
        check("⑤ Silver 서브에 즉시사용(email_usable) 표시", f"즉시사용 {fnum(s['email_usable'])}" in (probe.get("silverSub") or ""), probe.get("silverSub"))
        # ① 통합 DB 자산 카드 안 Global Lake 요약 박스 — ⑤ 카드와 같은 스냅샷 값
        check("① 카드 안 Global Lake 요약 박스 존재", probe.get("dbLakeBox") is True, probe.get("dbLakeBox"))
        check("① 운영 DB 정본 숫자 유지(116,023,230)", probe.get("dbStores") == fnum(PUBLIC_STATS["unified_total"]), probe.get("dbStores"))
        check("① Lake 정제(Silver 고유) 값 = ⑤ 값", probe.get("dbLakeSilver") == exp_silver, f"{probe.get('dbLakeSilver')} vs {exp_silver}")
        check("① 즉시사용 이메일 값 = 스냅샷 email_usable", probe.get("dbLakeUsable") == fnum(s["email_usable"]) + "건", probe.get("dbLakeUsable"))
        exp_sum = PUBLIC_STATS["unified_total"] + s["active_unique"]
        exp_sum_txt = "≈ " + f"{exp_sum / 1e8:.2f}" + "억"
        check("① 단순 합산 참고치(≈ 3.09억) 표시", exp_sum_txt in (probe.get("dbLakeNote") or "") and "단순 합산 참고치" in (probe.get("dbLakeNote") or ""), probe.get("dbLakeNote"))
        check("① 정직한 라벨(교차 중복 미제거 · 운영 DB 정본과 별도)", "교차 중복 미제거" in (probe.get("dbLakeNote") or "") and "운영 DB 정본과 별도" in (probe.get("dbLakeNote") or ""), probe.get("dbLakeNote"))
        check("① 합산 참고치 툴팁에 정확한 산식", all(x in (probe.get("dbLakeNoteTitle") or "") for x in (fnum(PUBLIC_STATS["unified_total"]), fnum(s["active_unique"]), fnum(exp_sum), "교차 중복 미제거", "정본 아님")) and "+ " in (probe.get("dbLakeNoteTitle") or ""), probe.get("dbLakeNoteTitle"))
        check("① 박스 가로 넘침 0px · 셀 화면 안", (probe.get("dbLakeOverflow") or 0) <= 0 and all(c["overflow"] <= 0 and c["right"] <= probe["innerW"] and c["left"] >= 0 for c in probe.get("dbLakeCells", [])), (probe.get("dbLakeOverflow"), probe.get("dbLakeCells")))
        check("큐 서브(국가수·TOP3)", f"{q['countries']}개국" in (probe.get("queueSub") or "") and f"US {fnum(q['top'][0]['rows'])}" in (probe.get("queueSub") or ""), probe.get("queueSub"))
        check("적재 서브(시도·409·이메일/SNS·MB)", f"시도 {fnum(op['attempted'])}" in (probe.get("opSub") or "") and f"409중복 {fnum(op['dup409'])}" in (probe.get("opSub") or "") and f"이메일 {fnum(op['email_found'])}" in (probe.get("opSub") or "") and exp_mb in (probe.get("opSub") or ""), probe.get("opSub"))

        note = probe.get("note") or ""
        check("안내 1줄: 'Lake (중복 제거 전 원시 포함, 운영 DB와 별도)'", "Lake (중복 제거 전 원시 포함, 운영 DB와 별도)" in note, note)
        check("안내: 운영 DB 정본 116,023,230 미합산 명시", "116,023,230" in note and "합산하지 않" in note, note)
        check("안내: P4 UK CH 원시만 반영 표기", "UK CH " + fnum(b["rows_p4_uk_ch"]) in note and "원시에만" in note, note)
        check("기준 시각·스냅샷 경로 표기", "기준 " in (probe.get("meta") or "") and "admin/global-lake-stats.json" in (probe.get("meta") or "") and "lake_carry" in (probe.get("meta") or ""), probe.get("meta"))
        check("남은 {placeholder} 0", not probe.get("placeholderLeft") and not probe.get("dataOvPlaceholder"), probe.get("dataOvPlaceholder"))

        check("문서 가로 넘침 0px", probe.get("overflow") == 0 and probe.get("bodyOverflow") == 0, f"{probe.get('overflow')} / {probe.get('bodyOverflow')}")
        check("카드 가로 넘침 0px", (probe.get("cardOverflow") or 0) <= 0 and (probe.get("flowOverflow") or 0) <= 0, f"{probe.get('cardOverflow')} / {probe.get('flowOverflow')}")
        check("단계 박스 가로 넘침 0px · 화면 안", all(st["overflow"] <= 0 and st["right"] <= probe["innerW"] and st["left"] >= 0 for st in probe.get("steps", [])), [(st["overflow"], st["right"]) for st in probe.get("steps", [])])
        check("기존 카드 가로 넘침 0px", all(c["overflow"] <= 0 for c in probe.get("cards", [])), [c["overflow"] for c in probe.get("cards", [])])
        check("그리드 열 수(1440=2열 / 390=1열)", probe.get("gridCols") == (2 if width >= 900 else 1), probe.get("gridCols"))

        # ☰ 접힘형 서랍 열기/닫기
        await pg.click("#navToggle")
        await pg.wait_for_timeout(450)
        p_open = await pg.evaluate(PROBE)
        check("☰ 서랍 열기", p_open.get("drawerOpen") is True and p_open.get("sideVisible") is True, (p_open.get("drawerOpen"), p_open.get("sideVisible")))
        await pg.click("#navClose")
        await pg.wait_for_timeout(450)
        p_close = await pg.evaluate(PROBE)
        check("☰ 서랍 닫기", p_close.get("drawerOpen") is False, p_close.get("drawerOpen"))

        # 카드가 헤더 바로 아래에 오도록 스크롤 후 스크린샷(고정 헤더 높이만큼 띄운다)
        await pg.evaluate("() => { const el = document.getElementById('ovbLake'); const h = document.querySelector('header.top'); const hh = h ? h.getBoundingClientRect().height : 0; const top = el.getBoundingClientRect().top + window.scrollY; window.scrollTo(0, Math.max(0, top - hh - 12)); }")
        await pg.wait_for_timeout(350)
        probe2 = await pg.evaluate(PROBE)
        result["probeAfterScroll"] = {"cardTop": probe2.get("cardTop"), "cardBottom": probe2.get("cardBottom"), "innerH": height}
        shot = os.path.join(SHOTS, f"admin-global-lake-card-{tag}.png")
        await pg.screenshot(path=shot)
        result["screenshot"] = shot
        el = await pg.query_selector("#ovbLake")
        if el:
            elshot = os.path.join(SHOTS, f"admin-global-lake-card-{tag}-element.png")
            await el.screenshot(path=elshot)
            result["screenshotElement"] = elshot
        # ① 통합 DB 자산 카드 캡처(로컬 검증)
        await pg.evaluate("() => { const el = document.querySelector('#ovBoard .ovb-card.a1'); const h = document.querySelector('header.top'); const hh = h ? h.getBoundingClientRect().height : 0; const top = el.getBoundingClientRect().top + window.scrollY; window.scrollTo(0, Math.max(0, top - hh - 12)); }")
        await pg.wait_for_timeout(350)
        el1 = await pg.query_selector("#ovBoard .ovb-card.a1")
        if el1:
            shot1 = os.path.join(SHOTS, f"admin-db-card1-local-{tag}.png")
            await el1.screenshot(path=shot1)
            result["screenshotCard1"] = shot1
            shot5 = os.path.join(SHOTS, f"admin-db-card5-local-{tag}.png")
            el5 = await pg.query_selector("#ovbLake")
            if el5:
                await el5.screenshot(path=shot5)
                result["screenshotCard5"] = shot5

        # EN 전환 확인 (라벨 치환 · 남은 placeholder 0) 후 KO 복귀
        await pg.select_option("#adminLang", "en")
        await pg.wait_for_timeout(500)
        pen = await pg.evaluate(PROBE)
        check("EN 라벨 전환", pen.get("title") == "Global Lake refinement" and pen.get("chip") == "separate track · not in ops DB" and "Raw ingested (bronze)" in " ".join(st["k"] for st in pen.get("steps", [])), (pen.get("title"), pen.get("chip")))
        check("EN ① Lake 요약 라벨 · 즉시사용 라벨 치환", pen.get("dbLakeSilver") == fnum(s["active_unique"]) and "Simple-sum reference" in (pen.get("dbLakeNote") or "") and "cross-duplicates not removed" in (pen.get("dbLakeNote") or "") and ("usable now " + fnum(s["email_usable"])) in (pen.get("silverSub") or ""), (pen.get("dbLakeNote"), pen.get("silverSub")))
        check("EN 남은 placeholder 0 · 넘침 0", not pen.get("placeholderLeft") and pen.get("overflow") == 0, (pen.get("placeholderLeft"), pen.get("overflow")))
        await pg.select_option("#adminLang", "ko")
        await pg.wait_for_timeout(300)

        result["errors"] = errors[:10]
        check("콘솔 오류 0", len([e for e in errors if e.startswith("console")]) == 0, errors[:5])
        check("페이지 오류 0", len([e for e in errors if e.startswith("pageerror")]) == 0, errors[:5])
        await browser.close()
    return result


async def main():
    snap = json.load(open(SNAP, encoding="utf-8"))
    httpd = serve()
    try:
        out = [await run(1440, 900, "1440", snap), await run(390, 844, "390", snap)]
    finally:
        httpd.shutdown()
    total = sum(len(r["checks"]) for r in out)
    fails = [f"[{r['tag']}] {n}" for r in out for n in r["fail"]]
    summary = {"ok": not fails, "checks": total, "fails": fails, "snapshot_generated_at": snap.get("generated_at"), "runs": out}
    with open(RESULT, "w", encoding="utf-8") as f:
        json.dump(summary, f, ensure_ascii=False, indent=1)
    print(json.dumps({"ok": summary["ok"], "checks": total, "fails": fails, "result": RESULT}, ensure_ascii=False))
    print(json.dumps([{k: r.get(k) for k in ("tag", "screenshot", "screenshotElement")} for r in out], ensure_ascii=False))
    raise SystemExit(0 if not fails else 1)


if __name__ == "__main__":
    asyncio.run(main())
