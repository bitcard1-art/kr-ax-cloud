"""검수미 v2.0 — 13개 플랫폼 설계서 기반 스펙 엔진 (Spec-Driven QA).

구조
  qa_specs/
    specs/<slug>.json   13개 플랫폼 설계서 스펙 (규칙 = site:spec#<rule_id>)
    __init__.py         스펙 로더 + UI 증거 평가 엔진 (이 파일)
    rsi.py              FAIL → RSI 자가 치유(A/B 등급) 분류·큐·재발 방지 편입
    sso.py              통합 로그인(SSO) 전수 매트릭스 · 로그인/로그아웃 전파 · 관리자 메뉴 보안
    flows.py            플랫폼 간 핵심 교차 연동 플로우 · API 계약/권한 가드 · 버튼 스윕 헬퍼
    build_specs.py      specs/*.json 생성기(스펙 원문 소스)

각 규칙은 설계서의 기능 단위를 3계층으로 나눈다.
  layer = "spec"        설계 일치 (Spec Match) — 설계서에 적힌 구조·문구·권한·규칙이 구현에 있는가
  layer = "functional"  실제 작동 (Functional Working) — 버튼/탭/폼/검색/드로어가 실제로 반응하는가
  layer = "integration" 연동 상태 (Integration Live) — API·SSO·도도 광장·플랫폼 간 정합이 살아있는가
그리고 `states` 로 guest / worker / owner 3가지 로그인 상태별 기대 결과를 명시한다.
"""
from __future__ import annotations

import json
import os
import re
from datetime import datetime, timezone, timedelta

HERE = os.path.dirname(os.path.abspath(__file__))
SPECS_DIR = os.path.join(HERE, "specs")
VERSION = "2.0.0"
ALL_STATES = ["guest", "worker", "owner"]

REPO_ROOT = os.path.dirname(os.path.dirname(HERE))


def load_dotenv() -> None:
    """로컬 .env(QA_ENV_FILE 로 지정 가능)를 os.environ 으로 적재 — 자격증명 하드코딩 금지.

    우선순위: 기존 환경변수 > .env 값. .env 는 .gitignore 에 등록되어 있어 저장소에 올라가지 않는다.
    """
    path = os.environ.get("QA_ENV_FILE") or os.path.join(REPO_ROOT, ".env")
    try:
        with open(path, encoding="utf-8") as fh:
            for raw in fh:
                line = raw.strip()
                if not line or line.startswith("#") or "=" not in line:
                    continue
                key, val = line.split("=", 1)
                key = key.strip()
                val = val.strip().strip('"').strip("'")
                if key and val:
                    os.environ.setdefault(key, val)
    except OSError:
        pass


load_dotenv()

_SPEC_CACHE: dict | None = None


def load_specs(force: bool = False) -> dict:
    """specs/<slug>.json 을 모두 읽어 {slug: spec} 로 반환."""
    global _SPEC_CACHE
    if _SPEC_CACHE is not None and not force:
        return _SPEC_CACHE
    specs = {}
    if os.path.isdir(SPECS_DIR):
        for fn in sorted(os.listdir(SPECS_DIR)):
            if not fn.endswith(".json"):
                continue
            try:
                with open(os.path.join(SPECS_DIR, fn), encoding="utf-8") as f:
                    sp = json.load(f)
                if sp.get("slug"):
                    sp["_file"] = f"scripts/qa_specs/specs/{fn}"
                    specs[sp["slug"]] = sp
            except Exception as e:  # noqa: BLE001
                print(f"[qa_specs] load failed {fn}: {e}", flush=True)
    _SPEC_CACHE = specs
    return specs


def spec_index() -> dict:
    """모든 규칙을 (site, rule_id) → rule 로 펼친 인덱스. RSI 매핑·재발 방지에 쓴다."""
    idx = {}
    for slug, sp in load_specs().items():
        for r in sp.get("rules", []):
            idx[f"{slug}:spec#{r['id']}"] = {"slug": slug, "rule": r, "spec": sp}
        for r in sp.get("api_rules", []):
            idx[f"{slug}:spec#{r['id']}"] = {"slug": slug, "rule": r, "spec": sp, "api": True}
    return idx


def _norm(s: str) -> str:
    return re.sub(r"\s+", " ", s or "").strip()


def _fill(tokens, ctx):
    out = []
    c = (ctx or {}).get("canonical") or {}
    org = (ctx or {}).get("org") or {}
    repl = {
        "{total_str}": c.get("total_str") or "",
        "{total_short}": c.get("total_short") or "",
        "{stores}": f"{c.get('stores', 0):,}" if c.get("stores") else "",
        "{leads}": f"{c.get('leads', 0):,}" if c.get("leads") else "",
        "{kr_companies}": f"{c.get('kr_companies', 0):,}" if c.get("kr_companies") else "",
        "{public_institutions}": f"{c.get('public_institutions', 0):,}" if c.get("public_institutions") else "",
        "{panc_cards}": str(org.get("panc_cards") or ""),
        "{seats}": str(org.get("seats") or ""),
        "{divisions}": str(org.get("divisions") or ""),
    }
    for t in tokens or []:
        v = t
        for k, r in repl.items():
            if k in v:
                v = v.replace(k, r)
        if v:
            out.append(v)
    return out


def _check(slug: str, rule: dict, ok: bool, detail: str) -> dict:
    level = rule.get("level", "FAIL")
    if ok:
        status = "PASS"
    elif level == "WARN":
        status = "WARN"
    else:
        status = level
    return {
        "id": f"{slug}:spec#{rule['id']}",
        "label": rule.get("label") or rule["id"],
        "status": status,
        "detail": str(detail)[:600],
        "layer": rule.get("layer", "spec"),
        "feature": rule.get("feature", ""),
        "state_scope": rule.get("states", ALL_STATES),
    }


def _recurrence_rules() -> list:
    try:
        p = os.path.join(HERE, "recurrence_rules.json")
        with open(p, encoding="utf-8") as f:
            d = json.load(f)
        return d.get("rules") or []
    except Exception:
        return []


def rules_for(slug: str, state: str, vp: str):
    sp = load_specs().get(slug) or {}
    out = []
    for r in list(sp.get("rules", [])) + [x for x in _recurrence_rules() if x.get("site") == slug]:
        st = r.get("states") or ALL_STATES
        if state not in st:
            continue
        vps = r.get("viewports") or ["1440"]
        if vp not in vps:
            continue
        out.append(r)
    return out


def selectors_needed(slug: str, state: str, vp: str):
    sels = []
    for r in rules_for(slug, state, vp):
        for k in ("selector",):
            if r.get(k):
                sels.append(r[k])
        for s in r.get("selectors") or []:
            sels.append(s)
        for s in r.get("any_selectors") or []:
            sels.append(s)
    return sorted(set(sels))


# ── 브라우저 증거 수집 JS ───────────────────────────────────────────────
# 페이지 로드 뒤 한 번만 evaluate 해서 스펙 규칙들이 공유하는 증거를 만든다.
SPEC_EVIDENCE_JS = r"""async (opts) => {
  const vis = (e) => { if (!e) return false; const cs = getComputedStyle(e); const r = e.getBoundingClientRect();
    return cs.display !== 'none' && cs.visibility !== 'hidden' && r.width > 0 && r.height > 0 && !e.closest('[hidden]'); };
  const norm = s => String(s || '').replace(/\s+/g, ' ').trim();
  const out = { url: location.href, title: document.title, htmlLang: (document.documentElement.lang || '').toLowerCase() };
  out.text = norm(document.body ? document.body.innerText : '');
  out.sel = {};
  for (const s of (opts.selectors || [])) {
    let els = [];
    try { els = [...document.querySelectorAll(s)]; } catch (e) { out.sel[s] = { error: String(e).slice(0, 80), count: 0, visible: 0 }; continue; }
    const v = els.filter(vis);
    out.sel[s] = { count: els.length, visible: v.length, text: norm((v[0] || els[0] || {}).innerText || '').slice(0, 100) };
  }
  out.links = [...new Set([...document.querySelectorAll('a[href]')].map(a => a.href).filter(h => h.startsWith('https://') || h.startsWith('http://')))].slice(0, 320);
  out.hosts = [...new Set(out.links.map(h => { try { return new URL(h).hostname; } catch (e) { return ''; } }).filter(Boolean))];
  // 언어 드롭다운(단일 select/커스텀) — 보이는 것만
  const langCands = [...document.querySelectorAll('select')].filter(vis).map(s => ({ id: s.id || '', cls: String(s.className || ''), n: s.options ? s.options.length : 0,
    vals: s.options ? [...s.options].map(o => String(o.value || '').toLowerCase()).slice(0, 8) : [] }))
    .filter(x => /lang/i.test(x.id + ' ' + x.cls) || x.vals.some(v => ['ko', 'en', 'ja', 'vi', 'zh'].includes(v)));
  out.langSelect = { count: langCands.length, items: langCands };
  // 드로어(☰) 토글
  const drawerSel = 'button.rail-toggle, #railOpen, #placeMenuBtn, #sideToggle, #menuBtn, .rail-toggle, [aria-label*="메뉴"]';
  const drw = [...document.querySelectorAll(drawerSel)].filter(vis).map(e => ({ tag: e.tagName, id: e.id || '', cls: String(e.className || '').slice(0, 50), al: e.getAttribute('aria-label') || '', txt: norm(e.innerText).slice(0, 20) }));
  out.drawer = { visible: drw.length, items: drw.slice(0, 4) };
  // 통합회원 위젯(보이는 호스트 우선) — open shadow DOM 포함
  const hosts = [...document.querySelectorAll('#aidodoAccount, [data-aidodo-account]')];
  out.widget = { hostCount: hosts.length, has: hosts.length > 0, visible: false, blocks: [] };
  for (const h of hosts) {
    const r = h.getBoundingClientRect();
    const b = { site: h.getAttribute('data-site') || '', visible: vis(h), rect: [Math.round(r.left), Math.round(r.top), Math.round(r.width), Math.round(r.height)] };
    const sr = h.shadowRoot;
    if (sr) {
      const a = sr.querySelector('a.aw-btn'); const btn = sr.querySelector('button.aw-btn');
      b.guestLink = a ? a.getAttribute('href') : null;
      b.memberBtn = !!btn;
      b.btnText = norm(btn ? btn.innerText : (a ? a.innerText : '')).slice(0, 80);
      b.badge = norm((sr.querySelector('.aw-rb') || {}).textContent || '');
      b.myBadge = norm((sr.querySelector('.aw-my') || {}).textContent || '');
      b.adminTag = [...sr.querySelectorAll('.aw-tag')].map(e => norm(e.textContent)).filter(Boolean);
    }
    out.widget.blocks.push(b);
    if (b.visible) { out.widget.visible = true; out.widget.site = b.site; out.widget.guestLink = b.guestLink || out.widget.guestLink || null;
      out.widget.memberBtn = b.memberBtn; out.widget.btnText = b.btnText; out.widget.badge = b.badge; out.widget.myBadge = b.myBadge;
      out.widget.adminTag = b.adminTag || []; }
  }
  // 페이지 내 계정/로그인 링크
  out.accountLinks = out.links.filter(h => h.includes('cloud.aidodo.kr/account')).slice(0, 12);
  // 헤더 내비게이션 토글(☰ 등) 좌우 잘림 — 재발 방지 규칙(no_clip)용
  out.navClip = [];
  try {
    const vw = window.innerWidth;
    for (const e of document.querySelectorAll('button.rail-toggle, #railOpen, #placeMenuBtn, #sideToggle, #menuBtn, .side-toggle, .menu-btn')) {
      const cs = getComputedStyle(e); const r = e.getBoundingClientRect();
      if (cs.display === 'none' || cs.visibility === 'hidden' || r.width <= 0) continue;
      if (r.left < -2 || r.right > vw + 2) out.navClip.push((e.id ? '#' + e.id : e.className) + ' [' + Math.round(r.left) + ',' + Math.round(r.right) + '] vw=' + vw);
    }
  } catch (e) {}
  // CS 상담 AI 위젯 (cs.aidodo.kr/widget.js) — shadow host 존재
  const csw = document.querySelector('[data-aidodo-cs],[data-krsys-cs-widget]');
  out.csWidget = { host: !!csw, script: [...document.scripts].some(s => /cs\.aidodo\.kr\/widget\.js/.test(s.src || '')) };
  out.scripts = [...document.scripts].map(s => s.src || '').filter(Boolean).slice(0, 60);
  // 위젯 메뉴 열기(있고 보일 때만) → 열린 뒤 메뉴 텍스트·링크·ADMIN 배지 수집은 별도 JS
  if (opts.probeSession) {
    let lastErr = '';
    for (let attempt = 0; attempt < 3; attempt++) {
      try {
        const r = await fetch('https://api.aidodo.kr/v1/account/session?probe=1', { credentials: 'include', cache: 'no-store' });
        const j = await r.json();
        out.session = { status: r.status, authenticated: !!j.authenticated, email: (j.user && j.user.email) || '', role: (j.user && j.user.role) || '', roles: (j.roles || (j.user && j.user.roles) || []) };
        lastErr = '';
        break;
      } catch (e) { lastErr = String(e).slice(0, 120); await new Promise(res => setTimeout(res, 350 + attempt * 350)); }
    }
    if (lastErr) out.session = { error: lastErr };
  }
  return out;
}"""

# 위젯 드롭다운 메뉴를 실제로 열어 메뉴 텍스트·링크·ADMIN 표식을 읽는다(관리자 메뉴 보안 감사).
WIDGET_MENU_OPEN_JS = r"""() => {
  const hosts = [...document.querySelectorAll('#aidodoAccount, [data-aidodo-account]')];
  for (const h of hosts) {
    const r = h.getBoundingClientRect(); const cs = getComputedStyle(h);
    if (cs.display === 'none' || cs.visibility === 'hidden' || r.width <= 0 || r.height <= 0) continue;
    const sr = h.shadowRoot; if (!sr) continue;
    const btn = sr.querySelector('button.aw-btn');
    if (!btn) return { opened: false, reason: 'guest' };
    try { btn.click(); } catch (e) {}
    return { opened: true };
  }
  return { opened: false, reason: 'no-visible-widget' };
}"""

WIDGET_MENU_READ_JS = r"""() => {
  // 위젯 메뉴는 body 쪽 portal 의 shadow root (.aw-menu) 에 그려진다.
  let menu = null;
  const roots = [document, ...document.querySelectorAll('*')].filter(e => e.shadowRoot);
  for (const e of roots) {
    const m = e.shadowRoot.querySelector('.aw-menu:not([hidden])') || e.shadowRoot.querySelector('.aw-menu');
    if (m) { menu = m; break; }
  }
  if (!menu) return { found: false };
  const items = [...menu.querySelectorAll('.aw-item, .aw-role, a, button')].map(e => ({ t: (e.innerText || '').replace(/\s+/g, ' ').trim().slice(0, 60), href: e.href || e.getAttribute('href') || '', cls: String(e.className || '').slice(0, 40) }));
  const tags = [...menu.querySelectorAll('.aw-tag')].map(e => (e.textContent || '').trim());
  const links = [...menu.querySelectorAll('a[href]')].map(a => a.href);
  return { found: true, hidden: !!menu.hidden, text: (menu.innerText || '').replace(/\s+/g, ' ').trim().slice(0, 1500), items: items.slice(0, 40), tags, links };
}"""


def eval_ui_rules(slug: str, state: str, vp: str, ev: dict, ctx: dict | None = None, extra: dict | None = None) -> list:
    """수집된 증거(ev)로 spec UI 규칙을 평가해 체크 목록을 반환."""
    out = []
    text = _norm(ev.get("text", ""))
    text_l = text.lower()
    links = ev.get("links") or []
    hosts = set(ev.get("hosts") or [])
    sel = ev.get("sel") or {}
    extra = extra or {}

    for rule in rules_for(slug, state, vp):
        kind = rule.get("kind", "text")
        try:
            if kind == "text":
                toks = _fill(rule.get("tokens") or [], ctx)
                miss = [t for t in toks if t not in text]
                if rule.get("tokens_any"):
                    anyt = _fill(rule["tokens_any"], ctx)
                    if not any(t in text for t in anyt):
                        miss.append("any:" + "|".join(anyt[:3]))
                ok = not miss
                out.append(_check(slug, rule, ok, ("누락: " + ", ".join(miss[:6])).strip() if not ok else f"확인 {len(toks)}개 토큰"))
            elif kind == "forbidden":
                pats = _fill(rule.get("tokens") or [], ctx) + _fill(rule.get("patterns") or [], ctx)
                hits = []
                for p in pats:
                    try:
                        if re.search(p, text, re.I):
                            hits.append(p)
                    except Exception:
                        if p and p in text:
                            hits.append(p)
                out.append(_check(slug, rule, not hits, ("금지 문구 발견: " + ", ".join(hits[:5])) if hits else "금지 문구 0"))
            elif kind in ("selector", "selector_absent"):
                sels = [_fill([rule["selector"]], ctx)[0] if rule.get("selector") else None] if rule.get("selector") else []
                sels = [s for s in sels if s] + [s for s in (rule.get("selectors") or [])]
                need_vis = rule.get("visible", kind == "selector")
                min_count = rule.get("min_count")
                bad = []
                good = 0
                matched = 0
                for s in sels:
                    info = sel.get(s) or {}
                    if rule.get("exist_only"):
                        n = info.get("count", 0)
                    else:
                        n = info.get("visible", 0) if need_vis else info.get("count", 0)
                    if n >= (min_count or 1):
                        good += 1; matched += 1
                    else:
                        got = ('?' if not info else (info.get('count', 0) if rule.get("exist_only") else (info.get('visible', 0) if need_vis else info.get('count', 0))))
                        bad.append(f"{s}({'dom' if rule.get('exist_only') or not need_vis else 'visible'}={got})")
                if kind == "selector_absent":
                    presents = []
                    for s in sels:
                        info = sel.get(s) or {}
                        n = info.get("count", 0) if rule.get("exist_only") else info.get("visible", 0)
                        if n >= 1:
                            presents.append(f"{s}(text={info.get('text', '')[:30]!r})")
                    out.append(_check(slug, rule, not presents, ("노출됨: " + " | ".join(presents[:4])) if presents else "미노출 확인"))
                else:
                    if min_count is not None and len(sels) > 1:
                        ok = matched >= min_count
                        detail_ok = f"셀렉터 {matched}/{len(sels)} 일치(필요 {min_count})"
                    else:
                        ok = not bad
                        detail_ok = f"확인 {good}/{len(sels)} 셀렉터"
                    out.append(_check(slug, rule, ok, ("누락/비노출: " + ", ".join(bad[:5])) if not ok else detail_ok))
            elif kind == "any_selector":
                sels = rule.get("any_selectors") or rule.get("selectors") or []
                need_vis = rule.get("visible", True)
                hits = []
                for s in sels:
                    info = sel.get(s) or {}
                    if (info.get("visible", 0) if need_vis else info.get("count", 0)) >= 1:
                        hits.append(s)
                out.append(_check(slug, rule, bool(hits), ("발견: " + ", ".join(hits[:3])) if hits else f"후보 {len(sels)}개 모두 없음"))
            elif kind == "link":
                hpat = rule.get("host") or ""
                ppat = rule.get("path_contains") or rule.get("path") or ""
                rx = rule.get("href_regex")
                hits = []
                for u in links:
                    ok = True
                    if hpat and hpat not in u:
                        ok = False
                    if ppat and ppat not in u:
                        ok = False
                    if rx:
                        try:
                            if not re.search(rx, u):
                                ok = False
                        except Exception:
                            pass
                    if ok:
                        hits.append(u)
                m = rule.get("min", 1)
                out.append(_check(slug, rule, len(hits) >= m, f"일치 링크 {len(hits)}개" + (f" 예: {hits[0][:90]}" if hits else "") + ("" if len(hits) >= m else f" (필요 {m})")))
            elif kind == "link_hosts":
                need = rule.get("hosts") or []
                miss = [h for h in need if h not in hosts]
                out.append(_check(slug, rule, not miss, ("누락 호스트: " + ", ".join(miss)) if miss else f"호스트 {len(need)}개 링크 확인"))
            elif kind == "lang_select":
                ls = ev.get("langSelect") or {}
                cnt = ls.get("count", 0)
                items = ls.get("items") or []
                max_opts = max((x.get("n", 0) for x in items), default=0)
                min_opts = rule.get("min_options", 2)
                ok = (rule.get("max_count", 1) >= cnt >= 1) and max_opts >= min_opts
                detail = f"언어 드롭다운 {cnt}개 (옵션 {max_opts})" + (f" ids={[x.get('id') for x in items][:3]}" if items else "")
                out.append(_check(slug, rule, ok, detail))
            elif kind == "drawer":
                dr = ev.get("drawer") or {}
                n = dr.get("visible", 0)
                ok = n >= 1
                detail = f"☰ 토글 {n}개" + (f" 예: {dr['items'][0]}" if dr.get("items") else "")
                out.append(_check(slug, rule, ok, detail))
            elif kind == "widget_state":
                out.append(_eval_widget(slug, rule, state, ev))
            elif kind == "session":
                s = ev.get("session") or {}
                want_auth = rule.get("authenticated", state != "guest")
                email = (ctx or {}).get("email_by_state", {}).get(state, "")
                if want_auth:
                    ok = bool(s.get("authenticated") and (not rule.get("match_email", True) or s.get("email") == email))
                else:
                    ok = bool(s.get("status") == 200 and not s.get("authenticated"))
                out.append(_check(slug, rule, ok, f"session probe {s}"))
            elif kind == "sweep":
                sw = ev.get("sweep") or {}
                if not sw:
                    out.append(_check(slug, rule, False, "스윕 결과 없음"))
                else:
                    dead = sw.get("dead") or []
                    errs = sw.get("errors") or []
                    max_dead = rule.get("max_dead", 0)
                    ok = (len(dead) <= max_dead) and (not errs)
                    detail = f"보임 {sw.get('visible', 0)} · 클릭 {sw.get('clicked', 0)} · 무반응 {len(dead)} · 오류 {len(errs)} · 파괴적(정적확인) {sw.get('destructive', 0)}"
                    if dead:
                        detail += " | 무반응: " + "; ".join(dead[:4])
                    if errs:
                        detail += " | 오류: " + "; ".join(errs[:4])
                    out.append(_check(slug, rule, ok, detail))
            elif kind == "no_clip":
                nc = ev.get("navClip") or []
                out.append(_check(slug, rule, not nc, ("☰ 잘림: " + " | ".join(nc[:3])) if nc else "☰ 헤더 토글 좌우 잘림 0"))
            elif kind == "cs_widget":
                cw = ev.get("csWidget") or {}
                if rule.get("expect_absent"):
                    # 현행 정본(trade): cs.aidodo.kr/widget.js 미탑재 — 붙으면 이중 상담 위젯이므로 FAIL
                    present = bool(cw.get("host") or cw.get("script"))
                    out.append(_check(slug, rule, not present, f"cs 위젯 미탑재(현행 정본) host={cw.get('host')} script={cw.get('script')}"))
                else:
                    ok = bool(cw.get("host") and cw.get("script"))
                    out.append(_check(slug, rule, ok, f"cs 위젯 host={cw.get('host')} script={cw.get('script')}"))
            elif kind == "flag":
                key = rule.get("flag") or rule["id"]
                val = extra.get(key)
                ok = bool(val) if rule.get("expect", True) else not bool(val)
                out.append(_check(slug, rule, ok, f"{key}={val}"))
            else:
                out.append(_check(slug, rule, False, f"알 수 없는 규칙 kind={kind}"))
        except Exception as e:  # noqa: BLE001
            out.append(_check(slug, rule, False, f"평가 예외: {type(e).__name__}: {e}"[:200]))
    return out


def _eval_widget(slug: str, rule: dict, state: str, ev: dict) -> dict:
    w = ev.get("widget") or {}
    has = bool(w.get("has"))
    visible = bool(w.get("visible"))
    ctx_note = []
    if state == "guest":
        link = w.get("guestLink") or ""
        acc_links = ev.get("accountLinks") or []
        # 로그인 링크에 next= (원래 페이지 복귀) 가 있는지
        has_next = "next=" in link or any("next=" in u for u in acc_links)
        site_ok = False
        for u in ([link] if link else []) + acc_links:
            if not u:
                continue
            try:
                import urllib.parse as _up
                qs = _up.parse_qs(_up.urlparse(u).query)
                if qs.get("site") or any("next=" in x and "aidodo.kr" in _up.unquote(x.split("next=", 1)[1]) for x in [u]):
                    site_ok = True
            except Exception:
                pass
        allow_no = rule.get("allow_no_widget", False)
        if has and visible:
            ok = bool(link) and has_next
            detail = f"게스트 위젯 로그인 링크 next={'next=' in (link or '')} site_ok={site_ok} href={(link or '')[:90]}"
            if rule.get("require_site", False) and "site=" not in (link or ""):
                ok = False
                detail += " (site= 파라미터 없음)"
        elif has_next and (allow_no or rule.get("allow_hidden_widget", True)):
            ok = bool(acc_links) and has_next
            detail = f"위젯 비노출(hosts={w.get('hostCount', 0)}) — 정적 계정 링크 {len(acc_links)}개에 next= 유지 site_ok={site_ok}"
        elif allow_no:
            ok = bool(acc_links) and has_next
            detail = f"위젯 호스트 없음(정적 로그인 링크 {len(acc_links)}개) next={has_next} site_ok={site_ok}"
        else:
            ok = False
            detail = f"위젯 없음/비노출 (hosts={w.get('hostCount', 0)}) next={has_next} links={len(acc_links)}"
        return _check(slug, rule, ok, detail)
    # owner / worker
    want_badge = rule.get("badge") or ("사장님" if state == "owner" else "손님")
    sess = ev.get("session") or {}
    email = (rule.get("email") or "")
    allow_no = rule.get("allow_no_widget", False)
    sess_ok = bool(sess.get("authenticated")) and (not email or sess.get("email") == email)
    if has and visible and w.get("memberBtn"):
        badge = w.get("badge") or ""
        badge_ok = (want_badge in badge) if want_badge else True
        if state == "worker":
            badge_ok = ("손님" in badge or "직원" in badge)
        ok = bool(sess_ok and badge_ok)
        detail = f"위젯 로그인됨 badge={badge!r} btn={w.get('btnText', '')[:40]!r} session={sess.get('email') or sess.get('error') or sess.get('status')} auth={sess.get('authenticated')}"
    elif allow_no:
        # 위젯 없는 도메인(trade/cs) — 세션 승계는 API probe 로 확인
        ok = sess_ok and (not rule.get("require_widget", False))
        detail = f"위젯 호스트 없음(허용) 세션승계={sess_ok} email={sess.get('email') or sess.get('error') or sess.get('status')} auth={sess.get('authenticated')}"
    else:
        ok = False
        detail = f"위젯 미노출/비로그인 상태 (visible={visible} memberBtn={w.get('memberBtn')} has={has}) session={sess.get('authenticated')}"
    return _check(slug, rule, ok, detail)


# ── API 계약·권한 가드 평가 ──────────────────────────────────────────────
def eval_api_rules(state: str, vp: str = "api") -> list:
    """모든 스펙의 api_rules 를 실행. http_fn 과 쿠키는 flows 쪽에서 주입받는다."""
    return []


def get_json_path(obj, path: str):
    cur = obj
    for part in (path or "").split("."):
        if part == "":
            continue
        if isinstance(cur, list):
            try:
                cur = cur[int(part)]
            except Exception:
                return None
        elif isinstance(cur, dict):
            cur = cur.get(part)
        else:
            return None
        if cur is None:
            return None
    return cur


def evaluate_api_rule(rule: dict, slug: str, http_fn, cookies: dict, baseline: dict | None = None) -> dict:
    """rule: {id,label,method,path,auth,expect_status,json_has,json_not,body,expect_text,level}"""
    role = rule.get("auth", "guest")
    headers = {}
    sid = (cookies or {}).get(role) or ""
    if role in ("owner", "worker") and sid:
        headers["Cookie"] = f"aidodo_sid={sid}"
    elif role in ("owner", "worker") and not sid:
        return _check(slug, rule, False, f"{role} 세션 쿠키 없음")
    path = rule.get("path") or "/"
    # 스펙의 path 에 {site} 등을 치환할 수 있게
    if isinstance(baseline, dict) and "{total_str}" in path:
        path = path.replace("{total_str}", (baseline.get("canonical") or {}).get("total_str", ""))
    st, body = http_fn(rule.get("method", "GET"), path, body=rule.get("body"), headers=headers, timeout=25)
    exp = rule.get("expect_status") or ([200] if role == "guest" or rule.get("method", "GET") == "GET" else [200, 201])
    if rule.get("expect_guard"):
        exp = rule["expect_guard"]
    ok = st in exp
    rate_limited_ok = bool(rule.get("accept_429") and st == 429 and "rate_limited" in str(body))
    if rate_limited_ok:
        ok = True
    detail = f"HTTP {st} {rule.get('method', 'GET')} {path} [{role}]"
    if not ok:
        detail += f" (기대 {exp}) " + str(body)[:140]
    if ok and rule.get("json_has"):
        miss = [p for p in rule["json_has"] if get_json_path(body, p) in (None, False, "", [], {})]
        if miss:
            ok = False
            detail += " | 누락 키: " + ", ".join(miss)
    if ok and rule.get("json_equals"):
        bad = []
        for p, v in rule["json_equals"].items():
            got = get_json_path(body, p)
            if isinstance(v, str) and v.startswith("regex:"):
                if not re.search(v[6:], str(got or "")):
                    bad.append(f"{p}={got!r}")
            elif got != v:
                bad.append(f"{p}={got!r}≠{v!r}")
        if bad:
            ok = False
            detail += " | 불일치: " + ", ".join(bad[:4])
    if ok and rule.get("json_nonempty_list"):
        for p in rule["json_nonempty_list"]:
            v = get_json_path(body, p)
            if not isinstance(v, list) or len(v) < 1:
                ok = False
                detail += f" | 빈 목록 {p}"
    if ok and rule.get("expect_text"):
        raw = json.dumps(body, ensure_ascii=False)
        miss = [t for t in rule["expect_text"] if t not in raw]
        if miss:
            ok = False
            detail += " | 본문 누락: " + ", ".join(miss[:4])
    if ok and rate_limited_ok:
        detail += " (429 rate_limited — 반복 자동 점검 한도, 요청 거절 유지)"
    if ok and rule.get("forbid_5xx", True):
        if st >= 500:
            ok = False
    return _check(slug, rule, ok, detail)
