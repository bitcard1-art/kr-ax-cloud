"""검수미 v2.0 — 가시 버튼·컨트롤 전수 작동 스윕 (Button & Interaction Sweep).

readOnly 모드:
  · 파괴적/상태변경(결제·삭제·외부발송·계정변경·로그아웃·제출/저장 등) 버튼은 클릭하지 않는다.
    대신 가시성·비활성 여부·바인딩 표식(onclick/on*/form/data-*/type 등)을 정적으로 확인한다.
  · 탭·모달·필터·☰ 서랍·아코디언·칩 등 비파괴적 컨트롤은 실제로 클릭해
    DOM/오버레이/URL/aria 상태 변화(반응)와 pageerror/5xx 여부를 확인한다.
  · 무반응(dead) 또는 클릭 시 JS 예외/5xx → FAIL 근거로 반환.
"""
from __future__ import annotations

import re

# 파괴적/상태변경/외부효과 가능 컨트롤 — 절대 클릭하지 않음
DESTRUCTIVE_RE = re.compile(
    r"결제|구매|주문|삭제|지우기|초기화|로그아웃|로그인|가입|탈퇴|전송|발송|보내기|제출|신청|저장|등록|예약|취소|"
    r"해지|차단|신고|초대|업로드|복사|다운로드|인쇄|공유|설치|스캔|진단\s*실행|분석\s*시작|연결하기|해제|"
    r"\bpay\b|\bdelete\b|\bremove\b|\blogout\b|\blogin\b|\bsign\s?up\b|\bsend\b|\bsubmit\b|\bsave\b|\bapply\b|"
    r"\bbook\b|reset|subscribe|invite|report|block|upload|copy|download|print|share|install|"
    r"무료\s*오픈|오픈하기|시작하기|개통|발급|회전|교체|인증하기|문의하기|"
    r"AI\s*(?:로|상담|추천|생성|분석|진단|스캔|에게)|스캔하기|사진|photo|파일|첨부|음성|voice|녹음|마이크|\bmic\b|\bfile\b|동기화|\bsync\b",
    re.I,
)
# 위젯 드롭다운 등 페이지 밖으로 나가는 버튼 — 클릭 금지(스윕 대상 아님)
SKIP_SEL = ".leaflet-container, .leaflet-pane, .mapboxgl-map, .gm-style, #aidodoAccount, [data-aidodo-account], [role=dialog], .aw-menu"

SWEEP_COLLECT_JS = r"""(opts) => {
  const DESTR = new RegExp(opts.destr || '^$', 'i');
  const vw = window.innerWidth, vh = window.innerHeight;
  const vis = (e) => { if (!e) return false; const cs = getComputedStyle(e); const r = e.getBoundingClientRect();
    return cs.display !== 'none' && cs.visibility !== 'hidden' && parseFloat(cs.opacity) > 0 && r.width > 4 && r.height > 4 && !e.closest('[hidden]'); };
  const norm = s => String(s || '').replace(/\s+/g, ' ').trim();
  const desc = (e) => { let s = e.tagName.toLowerCase(); if (e.id) s += '#' + e.id;
    const cls = String(e.className || '').trim().split(/\s+/)[0]; if (cls) s += '.' + cls;
    return s.slice(0, 46); };
  const sel = 'button, [role=button], [role=tab], summary, .tab, [data-tab], [data-view], [aria-expanded]';
  let all = [];
  try { all = [...document.querySelectorAll(sel)]; } catch (e) { return { error: String(e).slice(0, 120) }; }
  const seenEl = new Set(); const sigCount = {}; const out = { visible: 0, destructive: 0, clickable: [], staticIssues: [], candidates: [] };
  let idx = 0;
  for (const e of all) {
    if (seenEl.has(e)) continue; seenEl.add(e);
    if (e.closest && e.closest(opts.skipSel || '.leaflet-container')) continue;
    if (!vis(e)) continue;
    const r = e.getBoundingClientRect();
    if (r.right <= 0 || r.left >= vw || r.bottom <= 0 || r.top >= vh) continue;
    const text = norm(e.innerText || e.getAttribute('aria-label') || e.getAttribute('title') || e.value || '').slice(0, 60);
    const tag = e.tagName.toLowerCase();
    // [data-view] 는 탭·버튼에도 쓰이지만 <section class="view" data-view="…"> 같은 뷰 컨테이너에도 쓰인다(PRO 등).
    // 상호작용 요소가 아닌 컨테이너를 버튼으로 오인해 클릭·무반응 판정하지 않도록 제외한다.
    if (!e.matches('button, a, summary, input, select, textarea, label, [role], [aria-expanded], [onclick], .tab, [data-tab], [tabindex]')) continue;
    if (!text && !e.id && !(e.getAttribute('aria-label'))) {
      if (tag !== 'button') continue;
    }
    const raw = (text + ' ' + e.id + ' ' + String(e.className || '') + ' ' + (e.getAttribute('data-action') || '') + ' ' + (e.getAttribute('name') || '')).slice(0, 200);
    const disabled = !!(e.disabled || e.getAttribute('aria-disabled') === 'true');
    const typeSubmit = tag === 'button' && (e.getAttribute('type') || 'submit').toLowerCase() === 'submit' && !!e.closest('form');
    const onclick = String(e.getAttribute('onclick') || '');
    const navLike = /location|window\.open|href\s*=|\.submit\(/i.test(onclick) || !!e.getAttribute('data-href');
    const isDestr = disabled || typeSubmit || DESTR.test(raw) || navLike;
    const binding = !!(onclick || typeSubmit || e.closest('form') || [...e.attributes].some(a => /^on|^data-|^aria-controls$|^type$/.test(a.name)) || e.id || e.className);
    let sig = tag + '|' + String(e.className || '').trim().split(/\s+/).slice(0, 2).join('.');
    if (e.closest && e.closest('#choiceBox, #scenarioBox, .choice-box, .scenario-box')) sig = 'chatflow';
    out.visible += 1;
    if (disabled) { if (out.staticIssues.length < 6) out.staticIssues.push('disabled:' + desc(e) + ' "' + text.slice(0, 20) + '"'); continue; }
    if (isDestr) { out.destructive += 1; if (!binding && out.staticIssues.length < 6) out.staticIssues.push('no-binding:' + desc(e) + ' "' + text.slice(0, 20) + '"'); continue; }
    sigCount[sig] = (sigCount[sig] || 0) + 1;
    if (sigCount[sig] > 1) continue;  // 같은 클래스(탭·칩·선택지 그룹)는 대표 1개만 실제 클릭 — 나머지는 정적 검사
    const clsNow = String(e.className || '');
    const active = e.getAttribute('aria-selected') === 'true' || e.getAttribute('aria-pressed') === 'true' || e.getAttribute('aria-current') === 'true'
      || /(^|\s)(active|on|is-active|is-on|selected|current|sel)(\s|$)/.test(clsNow);
    const rec = { i: idx, desc: desc(e), text: text.slice(0, 32), tag, id: e.id || '', sig, active,
      cls: clsNow.slice(0, 80), sel: e.getAttribute('aria-selected') || '', pressed: e.getAttribute('aria-pressed') || '' };
    out.candidates.push(rec);
    if (out.clickable.length < (opts.maxClick || 8)) {
      e.setAttribute('data-qa-swp', String(idx));
      rec.idx = idx; idx += 1;
      out.clickable.push(rec);
    }
  }
  return out;
}"""

SWEEP_SNAP_JS = r"""() => {
  const visCount = (s) => { try { return [...document.querySelectorAll(s)].filter(e => { const cs = getComputedStyle(e); const r = e.getBoundingClientRect(); return cs.display !== 'none' && cs.visibility !== 'hidden' && r.width > 0 && r.height > 0; }).length; } catch (e) { return 0; } };
  let inputVal = 0;
  try { document.querySelectorAll('input, textarea').forEach(e => { inputVal += String(e.value || '').length; }); } catch (e) {}
  return {
    url: location.href,
    textLen: document.body ? document.body.innerText.length : 0,
    nodes: document.querySelectorAll('*').length,
    htmlLen: document.documentElement ? document.documentElement.innerHTML.length : 0,
    inputVal,
    expanded: visCount('[aria-expanded="true"]'),
    selected: visCount('[aria-selected="true"], [aria-pressed="true"], [aria-checked="true"], .active, .on, .is-active, .is-on, .selected, .sel, .current, .chosen'),
    overlays: visCount('[role=dialog], dialog[open], .modal, .open, .show, .drawer.open, .panel.open'),
    hiddenState: document.querySelectorAll('[hidden]').length,
  };
}"""

SWEEP_EL_STATE_JS = r"""(i) => { const e = document.querySelector('[data-qa-swp="' + i + '"]'); if (!e) return null;
  return { cls: String(e.className || '').slice(0, 80), sel: e.getAttribute('aria-selected') || '', pressed: e.getAttribute('aria-pressed') || '', expanded: e.getAttribute('aria-expanded') || '' }; }"""

SNAP_KEYS = ("textLen", "nodes", "htmlLen", "inputVal", "expanded", "selected", "overlays", "hiddenState")


async def run_button_sweep(page, ev, max_click: int = 8, click_enabled: bool = True) -> dict:
    """현재 페이지의 가시 버튼·컨트롤을 스윕. ev 는 PageEvents(page.console/page_errors/bad5xx)."""
    try:
        col = await page.evaluate(SWEEP_COLLECT_JS, {"destr": DESTRUCTIVE_RE.pattern, "maxClick": max_click, "skipSel": SKIP_SEL})
    except Exception as e:  # noqa: BLE001
        return {"error": str(e)[:150], "visible": 0, "clicked": 0, "dead": [], "errors": [], "destructive": 0}
    if col.get("error"):
        return {"error": col["error"], "visible": 0, "clicked": 0, "dead": [], "errors": [], "destructive": 0}
    out = {"visible": col.get("visible", 0), "destructive": col.get("destructive", 0),
           "candidates": len(col.get("candidates") or []), "clicked": 0, "dead": [], "errors": [],
           "navigated": None, "static_issues": col.get("staticIssues") or [], "reactions": 0, "api_react": 0}
    if not click_enabled:
        return out
    for rec in (col.get("clickable") or [])[:max_click]:
        idx = rec.get("idx")
        loc = page.locator(f'[data-qa-swp="{idx}"]').first
        try:
            before = await page.evaluate(SWEEP_SNAP_JS)
        except Exception:
            break
        pe_before, b5_before = len(ev.page_errors), len(ev.bad5xx)
        api_req_before = len(getattr(ev, "api_requests", []) or [])
        api_res_before = len(getattr(ev, "api_calls", []) or [])
        try:
            try:
                await loc.scroll_into_view_if_needed(timeout=500)
            except Exception:
                pass
            try:
                await loc.click(timeout=900, no_wait_after=True)
            except Exception as e1:  # noqa: BLE001
                msg1 = str(e1)
                if "detached" in msg1.lower() or "not attached" in msg1.lower():
                    continue
                # 오버레이·가림·리렌더로 일반 클릭이 막히면 JS 클릭으로 기능만 확인(가림은 occlusion/clip 이 따로 잡는다)
                try:
                    did = await page.evaluate("""(i) => { const e = document.querySelector('[data-qa-swp="' + i + '"]'); if (!e) return 'missing'; try { e.click(); return 'ok'; } catch (err) { return 'err:' + String(err).slice(0, 60); } }""", idx)
                except Exception as e2:  # noqa: BLE001
                    did = "err:" + str(e2)[:60]
                if did == "missing":
                    continue  # 리렌더로 교체된 버튼 — 오류 아님
                if did != "ok":
                    out["errors"].append(f"click:{rec['desc']} '{rec['text'][:18]}' {did[:60]}")
                    continue
            await page.wait_for_timeout(130)
            out["clicked"] += 1
        except Exception as e:  # noqa: BLE001
            out["errors"].append(f"click:{rec['desc']} '{rec['text'][:18]}' {str(e)[:60]}")
            continue
        try:
            after = await page.evaluate(SWEEP_SNAP_JS)
        except Exception as e:  # noqa: BLE001
            out["errors"].append(f"eval:{rec['desc']} '{rec['text'][:18]}' {str(e)[:50]}")
            break
        if len(ev.page_errors) > pe_before:
            out["errors"].append(f"pageerror:{rec['desc']} '{rec['text'][:18]}' — {ev.page_errors[-1][:70]}")
        if len(ev.bad5xx) > b5_before:
            out["errors"].append(f"5xx:{rec['desc']} '{rec['text'][:18]}' — {ev.bad5xx[-1][:70]}")
        reacted = False
        if after.get("url") != before.get("url"):
            bno = str(before.get("url") or "").split("#")[0]
            ano = str(after.get("url") or "").split("#")[0]
            if bno != ano:
                out["navigated"] = after.get("url")
                break  # 다른 페이지로 이동한 버튼 — 클릭은 정상 반응, 이후 컨트롤은 다른 화면이므로 중단
            reacted = True  # 해시 이동(#anchor)은 같은 페이지 반응
        reacted = reacted or any(after.get(k) != before.get(k) for k in SNAP_KEYS)
        if not reacted:
            try:
                st = await page.evaluate(SWEEP_EL_STATE_JS, idx)
                if st and (st.get("sel") != rec.get("sel") or st.get("pressed") != rec.get("pressed") or st.get("cls") != rec.get("cls")):
                    reacted = True
            except Exception:
                pass
        if reacted:
            out["reactions"] += 1
        else:
            # 비동기 렌더(필터·AI 응답)일 수 있으니 한 번 더 확인
            await page.wait_for_timeout(420)
            try:
                after2 = await page.evaluate(SWEEP_SNAP_JS)
                reacted = any(after2.get(k) != before.get(k) for k in SNAP_KEYS)
            except Exception:
                reacted = True
            if reacted:
                out["reactions"] += 1
            elif rec.get("active"):
                pass  # 이미 선택된 탭·칩 클릭은 반응이 없는 게 정상
            else:
                # 클릭이 자사 fetch/xhr 요청을 보내고 응답을 받았으면 반응으로 인정
                # (예: 검색 버튼이 같은 목록(0건)·같은 빈 상태를 다시 그리는 경우 — 핸들러는 정상 동작)
                if (len(getattr(ev, "api_requests", []) or []) > api_req_before
                        or len(getattr(ev, "api_calls", []) or []) > api_res_before):
                    for _ in range(8):
                        if len(getattr(ev, "api_calls", []) or []) > api_res_before:
                            break
                        await page.wait_for_timeout(150)
                    if len(getattr(ev, "api_calls", []) or []) > api_res_before:
                        reacted = True
                        out["api_react"] = out.get("api_react", 0) + 1
                if reacted:
                    out["reactions"] += 1
                else:
                    out["dead"].append(f"{rec['desc']} '{rec['text'][:22] or rec.get('id', '')}'")
        # 열린 오버레이·메뉴 닫기(다음 클릭에 간섭하지 않게)
        try:
            await page.keyboard.press("Escape")
            await page.wait_for_timeout(40)
        except Exception:
            pass
    return out
