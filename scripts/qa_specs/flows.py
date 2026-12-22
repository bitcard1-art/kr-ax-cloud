"""검수미 v2.0 — 플랫폼 간 핵심 교차 연동 플로우 + 스펙 API 계약/권한 가드 실행.

  · 모든 spec.api_rules 를 guest / worker / owner 세션 쿠키로 실행 (API 계약·권한 가드).
  · 교차 연동 플로우(실제 작동):
      - 정본(/v1/public/stats · /v1/ontology/facts) 수치 합산 정합
      - Trade Go! 쇼룸: 비로그인 게이트 링크(next=?go=1) → 사장님 로그인 ?go=1 쇼룸 화면(읽기 전용)
      - KAMF 3분류 탭 전환·검색 실제 동작
      - Pay 시뮬레이터 탭 전환·수수료 계산 반응
      - B2B 수입/수출 워크플로 탭 전환
      - Showcase 미래자산 뷰 열기
      - CS 상담 AI 위젯 열기 + 도도 광장 worklog/meta 연계
"""
from __future__ import annotations

import asyncio
import json
import re
from concurrent.futures import ThreadPoolExecutor

from . import load_specs, evaluate_api_rule


def _check(cid, label, ok, detail, site="flow", state="flow", viewport="-", level="FAIL"):
    return {"id": cid, "label": label, "status": "PASS" if ok else level, "detail": str(detail)[:600],
            "site": site, "state": state, "viewport": viewport}


# ── API 계약·권한 가드 전수 실행 ─────────────────────────────────────────
def run_api_rules(http_fn, cookies: dict, baseline: dict) -> list:
    specs = load_specs()
    jobs = []
    for slug, sp in specs.items():
        for r in sp.get("api_rules", []):
            jobs.append((slug, r))

    def one(job):
        slug, r = job
        try:
            c = evaluate_api_rule(r, slug, http_fn, cookies, baseline)
            c["site"] = slug
            c["state"] = "api"
            c["viewport"] = "-"
            c["layer"] = r.get("layer", "integration")
            c["feature"] = r.get("feature", "")
            return c
        except Exception as e:  # noqa: BLE001
            return {"id": f"{slug}:spec#{r.get('id')}", "label": r.get("label", r.get("id")),
                    "status": "FAIL", "detail": f"API 평가 예외: {type(e).__name__}: {e}"[:250],
                    "site": slug, "state": "api", "viewport": "-"}

    with ThreadPoolExecutor(max_workers=4) as ex:
        return list(ex.map(one, jobs))


# ── 브라우저 교차 연동 플로우 ────────────────────────────────────────────
async def _with_page(holder, args, storage, fn, wait_ms=2200):
    browser, gen = await holder.ensure()
    ctx = await browser.new_context(viewport={"width": 1440, "height": 900}, locale="ko-KR")
    if storage and storage.get("cookies"):
        await ctx.add_cookies(storage["cookies"])
    page = await ctx.new_page()
    pe, b5, ce = [], [], []
    page.on("pageerror", lambda e: pe.append(str(e)[:140]))
    page.on("response", lambda r: b5.append(f"{r.status} {r.url[:90]}") if r.status >= 500 else None)
    page.on("console", lambda m: ce.append(m.text[:140]) if m.type == "error" else None)
    try:
        return await fn(page, pe, b5, ce)
    finally:
        try:
            await ctx.close()
        except Exception:
            pass


async def _flow_canonical_sum(http_fn):
    st, s = http_fn("GET", "/v1/public/stats", timeout=25)
    st2, f = http_fn("GET", "/v1/ontology/facts", timeout=25)
    if st != 200 or not isinstance(s, dict):
        return [_check("flow:canonical_stats", "[정본] /v1/public/stats 수치 합산 정합", False, f"HTTP {st}")]
    bd = ((s.get("unified") or {}).get("breakdown") or {})
    total = int(s.get("unified_total") or 0)
    parts = {k: int(bd.get(k) or 0) for k in ("overture_rows", "stores", "leads", "kr_companies", "public_institutions", "g2b_awards")}
    ssum = sum(parts.values())
    ok = total > 100_000_000 and abs(ssum - total) <= max(1000, int(total * 0.001))
    org = (f.get("organization") or {}) if st2 == 200 and isinstance(f, dict) else {}
    ok2 = bool(org.get("divisions") == 13 and org.get("expert_desks") == 2)
    return [
        _check("flow:canonical_stats", "[정본] /v1/public/stats 통합 DB 수치 = 항목 합산 정합",
               ok, f"unified_total={total:,} vs 합산={ssum:,} (Overture {parts['overture_rows']:,}+매장 {parts['stores']:,}+리드 {parts['leads']:,}+중소기업 {parts['kr_companies']:,}+공공 {parts['public_institutions']:,}+G2B {parts['g2b_awards']:,})"),
        _check("flow:canonical_org", "[정본] /v1/ontology/facts 조직 정본(13본부+2전문 데스크) — 276명 체제 화면 정본은 xcheck:org_consistency",
               ok2, f"divisions={org.get('divisions')} desks={org.get('expert_desks')} people={org.get('people')} ai_staff={org.get('ai_staff')} countries={org.get('countries')}"),
    ]


async def _flow_trade_go(holder, args, storages, guest_ctx=None):
    checks = []
    # 1) 비로그인 게이트 링크 — next=?go=1 유지
    async def guest_fn(page, pe, b5, ce):
        await page.goto("https://trade.aidodo.kr/?lang=ko", wait_until="domcontentloaded", timeout=args.timeout_ms)
        await page.wait_for_timeout(2400)
        links = await page.evaluate("()=>[...document.querySelectorAll('a[href]')].map(a=>a.href).filter(h=>h.includes('cloud.aidodo.kr/account'))")
        gl = next((u for u in links if "site=trade" in u and "go%3D1" in u), "")
        w = await page.evaluate("""()=>{const b=document.querySelector('#goOpenBtn,#heroGoBtn,#goLoginLink'); if(!b) return {vis:false}; const r=b.getBoundingClientRect(); return {vis:r.width>0&&r.height>0, id:b.id, href:b.href||''};}""")
        ok = bool((gl or w.get("href")) and not pe and not b5)
        checks.append(_check("flow:trade_go_gate", "[Trade Go!] 비로그인 — site=trade&next=?go=1 로그인 게이트",
                             ok, f"goLogin링크={gl[:90] or w.get('href')[:90]} 버튼={w} pageerr={pe[:1]} 5xx={b5[:1]}"))
    await _with_page(holder, args, None, guest_fn)

    # 2) 사장님 로그인 상태 ?go=1 — 읽기 전용(GET) 쇼룸 화면
    async def owner_fn(page, pe, b5, ce):
        await page.goto("https://trade.aidodo.kr/?go=1", wait_until="domcontentloaded", timeout=args.timeout_ms)
        await page.wait_for_timeout(3600)
        d = await page.evaluate("""()=>{const t=(document.body?document.body.innerText:'').replace(/\\s+/g,' '); const p=document.querySelector('#goPanel'); const r=p?p.getBoundingClientRect():null; return {url:location.href, len:t.length, go:(t.includes('Go!')||t.includes('쇼룸')||t.includes('SHOWROOM')), panel: !!(r&&r.height>50), hasPost:[...document.querySelectorAll('[data-go-open]')].length, head:t.slice(0,160)};}""")
        ok = bool(d.get("len", 0) > 300 and d.get("go") and d.get("panel") and not pe and not b5)
        checks.append(_check("flow:trade_go_owner", "[Trade Go!] 사장님 로그인 ?go=1 — 0원 쇼룸 패널 열림(읽기 전용)",
                             ok, f"url={d.get('url', '')[:70]} panel={d.get('panel')} go문구={d.get('go')} pageerr={pe[:1]} 5xx={b5[:1]}"))
    await _with_page(holder, args, storages.get("owner"), owner_fn)
    return checks


async def _flow_kamf(holder, args):
    async def fn(page, pe, b5, ce):
        await page.goto("https://kamf.aidodo.kr/?lang=ko", wait_until="domcontentloaded", timeout=args.timeout_ms)
        await page.wait_for_timeout(2600)
        # 1) 구글 지도 중심(Map-first) 첫 화면 — 검색창·지도·접힌 필터, 3분류 탭·내부 DB 숫자판·모집 배너 없음
        base = await page.evaluate("""()=>{const q=(s)=>{const e=document.querySelector(s); if(!e) return false; const cs=getComputedStyle(e); const r=e.getBoundingClientRect(); return cs.display!=='none'&&cs.visibility!=='hidden'&&!e.closest('[hidden]')&&r.width>0&&r.height>0;};
          return {search:q('#dirSearch'), map:q('#dfMap'), fold:q('#dfRegionFold'), tabs:document.querySelectorAll('#secTab-local,#secTab-enterprise,#secTab-public').length,
           removed:document.querySelectorAll('#dfLiveStats,#ikSourceLine,#dfMore,.df-pilotnote').length, sidoVis:q('#ikSido')};}""")
        map_first_ok = bool(base.get("search") and base.get("map") and base.get("fold") and not base.get("tabs") and not base.get("removed") and not base.get("sidoVis"))
        # 2) 검색 실행
        sres = {}
        try:
            await page.fill("#dirSearch", "한식")
            await page.press("#dirSearch", "Enter")
            await page.wait_for_timeout(2600)
            sres = await page.evaluate("""()=>{const t=(document.body?document.body.innerText:''); const grid=document.querySelector('#ikGrid'); return {url:location.href, gridCards: grid?grid.children.length:0, hasHangul:/[\\uAC00-\\uD7A3]/.test(t), countText:((document.querySelector('#ikCount')||{}).innerText||'').trim().slice(0,30)};}""")
        except Exception as e:  # noqa: BLE001
            sres = {"error": str(e)[:100]}
        search_ok = bool(not sres.get("error") and (sres.get("gridCards", 0) > 0 or sres.get("countText")) and not pe and not b5)
        # 3) 자동완성 → 1곳 상세(상호 라벨·구글 연결) → 하단 시트 접기/펼치기
        mf = {}
        try:
            await page.fill("#dirSearch", "안토이")
            await page.dispatch_event("#dirSearch", "input")
            await page.wait_for_selector("#dfSuggest .df-sg-row", timeout=12000)
            await page.wait_for_timeout(600)
            sg = await page.evaluate("""()=>{const e=document.querySelector('#dfSuggest'); const rows=[...document.querySelectorAll('#dfSuggest .df-sg-row')]; return {open:!!(e && !e.hidden && getComputedStyle(e).display!=='none'), rows:rows.length, sample:(rows[0]?rows[0].innerText:'').replace(/\\s+/g,' ').slice(0,60)};}""")
            clicked = await page.evaluate("""()=>{const rows=[...document.querySelectorAll('#dfSuggest .df-sg-row')]; const r=rows.find(x=>(x.innerText||'').includes('안토이'))||rows[0]; if(!r) return ''; const t=(r.innerText||'').replace(/\\s+/g,' ').trim().slice(0,40); r.click(); return t;}""")
            await page.wait_for_timeout(2400)
            de = await page.evaluate("""()=>{const e=document.getElementById('dfDetail'); const r=e?e.getBoundingClientRect():null; const cs=e?getComputedStyle(e):null; const labels=[...document.querySelectorAll('.kamf-pin-label')].map(x=>(x.innerText||'').replace(/\\s+/g,' ').trim()).filter(Boolean); const links=[...document.querySelectorAll('#dfDetail a[href]')].map(a=>a.href).filter(h=>/google\\.com\\/(maps|search)|maps\\.google/.test(h)); return {detailVis:!!(e&&cs.display!=='none'&&!e.hidden&&r&&r.height>20), detailTxt:(e?(e.innerText||''):'').replace(/\\s+/g,' ').slice(0,200), labels, googleLinks:links.length, zoom:(window.KAMF_MAP_STATE&&window.KAMF_MAP_STATE().zoom)||0, suggestHidden:!!(document.getElementById('dfSuggest')||{}).hidden};}""")
            pt = await page.evaluate("""()=>{const m=document.getElementById('dfMap'); if(!m) return null; const r=m.getBoundingClientRect(); for(let y=r.top+70; y<r.bottom-30; y+=30){ for(let x=r.left+30; x<r.right-30; x+=30){ const e=document.elementFromPoint(x,y); if(e && e.closest('#dfMap') && !e.closest('.leaflet-marker-icon,.kamf-pin-label,.leaflet-popup,.leaflet-control,.leaflet-tooltip')) return {x,y}; } } return null; }""")
            collapsed = {}
            if pt:
                await page.mouse.click(pt["x"], pt["y"])
                await page.wait_for_timeout(600)
                collapsed = await page.evaluate("""()=>{const f=document.getElementById('dirFront'); const p=document.getElementById('dfSheetPeek'); const r=p?p.getBoundingClientRect():null; const vis=!!(p && getComputedStyle(p).display!=='none' && !p.closest('[hidden]') && r && r.height>0); return {cls:f?f.className:'', peekVis:vis};}""")
                if collapsed.get("peekVis"):
                    await page.click("#dfSheetPeek")
                    await page.wait_for_timeout(500)
                    collapsed["expanded"] = await page.evaluate("()=>{const f=document.getElementById('dirFront'); const e=document.getElementById('dfDetail'); return {collapsed:!!(f&&f.classList.contains('df-sheet-collapsed')), detailVis:!!(e && getComputedStyle(e).display!=='none' && !e.hidden)};}")
            mf = {"suggest": sg, "clicked": clicked, "detail": de, "collapse": collapsed}
        except Exception as e:  # noqa: BLE001
            mf = {"error": f"{type(e).__name__}: {str(e)[:140]}"}
        de = mf.get("detail") or {}
        sg = mf.get("suggest") or {}
        cl = mf.get("collapse") or {}
        map_ok = bool(not mf.get("error") and sg.get("open") and (sg.get("rows") or 0) >= 1 and de.get("detailVis")
                      and "안토이" in (de.get("detailTxt") or "") and (de.get("labels") or [])
                      and de.get("googleLinks", 0) >= 1 and de.get("zoom", 0) >= 15 and de.get("suggestHidden")
                      and cl.get("peekVis") and (cl.get("expanded") or {}).get("detailVis")
                      and not pe and not b5)
        checks = [
            _check("flow:kamf_tabs", "[KAMF 지도 중심] 구글 지도형 첫 화면 — 검색창·지도·필터 접기, 3분류 탭·DB 숫자판 제거", map_first_ok,
                   f"base={base} pageerr={pe[:1]} 5xx={b5[:1]}"),
            _check("flow:kamf_search", "[KAMF 검색] '한식' 검색 실행 → 결과 카드 렌더", search_ok,
                   f"{sres} pageerr={pe[:1]} 5xx={b5[:1]} console={ce[:1]}"),
            _check("flow:kamf_map_first", "[KAMF 지도 중심] 자동완성 → 1곳 상세(상호 라벨·구글 연결) → 하단 시트 접기/펼치기", map_ok,
                   f"suggest={sg} clicked={mf.get('clicked')!r} detail={{vis:{de.get('detailVis')}, zoom:{de.get('zoom')}, labels:{de.get('labels')}, google:{de.get('googleLinks')}}} collapse={cl} err={mf.get('error')} pageerr={pe[:1]} 5xx={b5[:1]}"),
        ]
        return checks
    return await _with_page(holder, args, None, fn)


async def _flow_pay(holder, args):
    async def fn(page, pe, b5, ce):
        await page.goto("https://pay.aidodo.kr/?lang=ko", wait_until="domcontentloaded", timeout=args.timeout_ms)
        await page.wait_for_timeout(2400)
        d0 = await page.evaluate("""()=>{const f=document.querySelector('#simFee'); const m=document.querySelector('#panelMicro'); return {fee:((f||{}).innerText||'').trim(), microVis:!!(m && getComputedStyle(m).display!=='none' && !m.hidden), b2bVis:!!(document.querySelector('#panelB2B') && getComputedStyle(document.querySelector('#panelB2B')).display!=='none')};}""")
        try:
            await page.evaluate("""()=>{const a=document.querySelector('#simAmount'); if(a){ a.value=a.max||'1000000'; a.dispatchEvent(new Event('input',{bubbles:true})); a.dispatchEvent(new Event('change',{bubbles:true})); }}""")
            await page.wait_for_timeout(350)
            d1 = await page.evaluate("""()=>{const f=document.querySelector('#simFee'); return ((f||{}).innerText||'').trim();}""")
            await page.click("#tabMicro", timeout=2500)
            await page.wait_for_timeout(350)
            d2 = await page.evaluate("""()=>{const m=document.querySelector('#panelMicro'); const b=document.querySelector('#panelB2B'); const v=e=>!!(e && getComputedStyle(e).display!=='none' && !e.hidden); return {micro:v(m), b2b:v(b)};}""")
            await page.click("#tabB2B", timeout=2500)
            await page.wait_for_timeout(250)
            calc_react = (d1 and d1 != d0.get("fee")) or bool(d2.get("micro"))
            ok = bool(d2.get("micro") and not d2.get("b2b") and calc_react and not pe and not b5)
            return [_check("flow:pay_sim", "[Pay 시뮬레이터] 금액 입력 반응·B2B/x402 탭 전환 실제 동작", ok,
                           f"fee={d0.get('fee')!r}→{d1!r} micro탭={d2} pageerr={pe[:1]} 5xx={b5[:1]}")]
        except Exception as e:  # noqa: BLE001
            return [_check("flow:pay_sim", "[Pay 시뮬레이터] 금액 입력 반응·탭 전환 실제 동작", False, f"예외 {type(e).__name__}: {str(e)[:120]}")]
    return await _with_page(holder, args, None, fn)


async def _flow_b2b(holder, args):
    async def fn(page, pe, b5, ce):
        await page.goto("https://b2b.aidodo.kr/?lang=ko", wait_until="domcontentloaded", timeout=args.timeout_ms)
        await page.wait_for_timeout(2400)
        try:
            await page.click("#wfTabSeller", timeout=2500)
            await page.wait_for_timeout(300)
            d = await page.evaluate("""()=>{const v=e=>!!(e && getComputedStyle(e).display!=='none' && !e.hidden && e.getBoundingClientRect().height>0); return {seller:v(document.querySelector('#wfPanelSeller')), buyer:v(document.querySelector('#wfPanelBuyer'))};}""")
            await page.click("#wfTabBuyer", timeout=2500)
            await page.wait_for_timeout(250)
            ok = bool(d.get("seller") and not d.get("buyer") and not pe and not b5)
            return [_check("flow:b2b_tabs", "[B2B 워크플로] 수입↔수출 탭 전환 실제 동작", ok, f"{d} pageerr={pe[:1]} 5xx={b5[:1]}")]
        except Exception as e:  # noqa: BLE001
            return [_check("flow:b2b_tabs", "[B2B 워크플로] 수입↔수출 탭 전환 실제 동작", False, f"예외 {type(e).__name__}: {str(e)[:120]}")]
    return await _with_page(holder, args, None, fn)


async def _flow_showcase(holder, args):
    async def fn(page, pe, b5, ce):
        await page.goto("https://showcase.aidodo.kr/", wait_until="domcontentloaded", timeout=args.timeout_ms)
        await page.wait_for_timeout(2400)
        try:
            before = await page.evaluate("()=>document.body.innerText.length")
            await page.click("#futureChip", timeout=2500)
            await page.wait_for_timeout(900)
            d = await page.evaluate("""()=>{const f=document.querySelector('#view-future'); const v=f && getComputedStyle(f).display!=='none' && !f.hidden && f.getBoundingClientRect().height>0; return {futureVis:v, textHas:document.body.innerText.includes('미래자산'), len:document.body.innerText.length};}""")
            ok = bool((d.get("futureVis") or d.get("len") != before) and not pe and not b5)
            return [_check("flow:showcase_future", "[Showcase] '나의 미래자산' 칩 클릭 → 뷰 열림", ok, f"{d} beforeLen={before} pageerr={pe[:1]} 5xx={b5[:1]}")]
        except Exception as e:  # noqa: BLE001
            return [_check("flow:showcase_future", "[Showcase] '나의 미래자산' 칩 클릭 → 뷰 열림", False, f"예외 {type(e).__name__}: {str(e)[:120]}")]
    return await _with_page(holder, args, None, fn)


async def _flow_cs_widget(holder, args):
    async def fn(page, pe, b5, ce):
        await page.goto("https://aidodo.kr/?lang=ko", wait_until="domcontentloaded", timeout=args.timeout_ms)
        await page.wait_for_timeout(2600)
        try:
            d = await page.evaluate("""()=>{const h=document.querySelector('[data-aidodo-cs],[data-krsys-cs-widget]'); if(!h||!h.shadowRoot) return {host:false}; const b=h.shadowRoot.querySelector('.fab,.btn'); if(!b) return {host:true, btn:false}; const r=b.getBoundingClientRect(); const vis=getComputedStyle(b).display!=='none' && r.width>0; if(vis) b.click(); return {host:true, btn:true, vis, clicked:vis};}""")
            await page.wait_for_timeout(500)
            d2 = await page.evaluate("""()=>{const h=document.querySelector('[data-aidodo-cs],[data-krsys-cs-widget]'); if(!h||!h.shadowRoot) return {}; const p=h.shadowRoot.querySelector('.panel'); const r=p?p.getBoundingClientRect():null; const ttl=(h.shadowRoot.querySelector('.h-title,.head h1')||{}).textContent||''; if(p && r && r.height>0){ const c=h.shadowRoot.querySelector('[data-act=close],.head button'); if(c) try{c.click();}catch(e){} } return {open:!!(r && r.height>100), title:ttl, hasInput:!!h.shadowRoot.querySelector('textarea,input')};}""")
            ok = bool(d.get("host") and d.get("vis") and d2.get("open") and not pe and not b5)
            return [_check("flow:cs_widget_open", "[CS 위젯] aidodo.kr 우하단 AI 상담 위젯 열기·패널 표시", ok,
                           f"host={d.get('host')} btn={d.get('vis')} open={d2.get('open')} title={d2.get('title')!r} pageerr={pe[:1]} 5xx={b5[:1]}")]
        except Exception as e:  # noqa: BLE001
            return [_check("flow:cs_widget_open", "[CS 위젯] aidodo.kr 우하단 AI 상담 위젯 열기·패널 표시", False, f"예외 {type(e).__name__}: {str(e)[:120]}")]
    return await _with_page(holder, args, None, fn)


async def _flow_cs_plaza(http_fn):
    st1, h = http_fn("GET", "/v1/cs-suite/health", timeout=25)
    st2, wl = http_fn("GET", "/v1/dodo/worklog?limit=1", timeout=25)
    ok = st1 == 200 and st2 == 200 and bool(h.get("ok")) and isinstance(wl, dict) and wl.get("ok")
    return [_check("flow:cs_dodo_plaza", "[CS↔도도광장] cs-suite health · worklog/meta 연계 살아있음", ok,
                   f"cs-suite={st1}/{h.get('version')} worklog={st2}/{wl.get('mode') or wl.get('scope')}")]


async def run_flows(holder, args, baseline, http_fn, cookies, storages) -> dict:
    """API 계약 전수(스레드) + 브라우저 교차 플로우(병렬) → 체크 목록."""
    api_task = asyncio.to_thread(run_api_rules, http_fn, cookies, baseline)
    canon_task = _flow_canonical_sum(http_fn)
    cs_plaza_task = _flow_cs_plaza(http_fn)
    br_tasks = [
        asyncio.create_task(_flow_trade_go(holder, args, storages)),
        asyncio.create_task(_flow_kamf(holder, args)),
        asyncio.create_task(_flow_pay(holder, args)),
        asyncio.create_task(_flow_b2b(holder, args)),
        asyncio.create_task(_flow_showcase(holder, args)),
        asyncio.create_task(_flow_cs_widget(holder, args)),
    ]
    br_sem = asyncio.Semaphore(2)

    async def _blim(t):
        async with br_sem:
            return await t

    br_tasks = [asyncio.create_task(_blim(t)) for t in br_tasks]
    api_checks, canon, csp = await asyncio.gather(api_task, canon_task, cs_plaza_task, return_exceptions=True)
    checks = []
    if isinstance(api_checks, Exception):
        checks.append(_check("flow:api_rules_error", "[스펙 API 계약] 실행", False, f"{type(api_checks).__name__}: {str(api_checks)[:150]}"))
    else:
        checks.extend(api_checks)
    for grp in (canon, csp):
        if isinstance(grp, Exception):
            checks.append(_check("flow:error", "[교차 플로우] 실행", False, f"{type(grp).__name__}: {str(grp)[:150]}"))
        else:
            checks.extend(grp)
    br_res = await asyncio.gather(*br_tasks, return_exceptions=True)
    for r in br_res:
        if isinstance(r, Exception):
            checks.append(_check("flow:browser_error", "[교차 플로우] 브라우저 실행", False, f"{type(r).__name__}: {str(r)[:150]}"))
        else:
            checks.extend(r or [])
    return {"checks": checks}
