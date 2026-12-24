#!/usr/bin/env python3
"""AIDODO 상시 로그인·비로그인 QA 워커 — 검수미 v2.0 (Spec-Driven · SSO 매트릭스 · 교차 연동 · 버튼 스윕 · RSI 자가 치유)

오태훈 본부장 산하 「상시 QA·로그인 검수 워커(검수미)」의 실행 스크립트.
v1.1.0 의 3상태(비로그인 / 사장님 / 직원) × 2뷰포트(1440·390) × 13개 플랫폼 + 다국어 + 교차 + 엣지 검사 위에 v2.0 은 다음을 통합한다.

  1) 설계서 기반 스펙(qa_specs/specs/*.json, 13개 플랫폼 347개 규칙)
     - 각 규칙은 site:spec#<rule> ID 로 `설계 일치(spec) → 실제 작동(functional) → 연동 상태(integration)` 3계층을
       guest/worker/owner 로그인 상태별로 검증한다.
  2) 통합 로그인(SSO) 전수 매트릭스 — 13개 도메인 × 3상태 .aidodo.kr aidodo_sid 세션 승계 · #aidodoAccount 위젯 상태,
     로그인 next= 복귀 샘플(kamf·job·pro·pay·trade), 위젯 로그아웃 전파, 관리자 전용 메뉴 격리(CRITICAL).
  3) 플랫폼 간 교차 연동 플로우(flows) — 정본 수치 합산 정합, Trade Go! 쇼룸, KAMF 3분류 탭·검색, Pay 시뮬레이터,
     B2B 워크플로 탭, Showcase 미래자산, CS 상담 AI 위젯, 도도 광장 연계, 전 스펙 API 계약/권한 가드.
  4) 전 사이트 가시 버튼·컨트롤 전수 스윕 — readOnly(파괴적 버튼은 정적 검사), 탭·모달·필터·☰·아코디언 실제 클릭,
     무반응(dead) 또는 클릭 시 pageerror/5xx → FAIL.
  5) RSI 자기 치유 — FAIL/WARN → A(순수 UI/CSS/정적/i18n, 자동 수정 대상) / B(결제·권한·법률·관리자, 의장 승인 대기)로
     분류해 rsi_queue.json/md 생성, 치유된 결함은 qa_specs/recurrence_rules.json 에 재발 방지 체크로 편입.

사용 예
  python3 work/kr-ax-cloud/scripts/qa-auth-watcher.py                     # 전체 1회 점검(보고 없음)
  python3 work/kr-ax-cloud/scripts/qa-auth-watcher.py --report auto       # FAIL 있거나 오늘 첫 요약이면 도도 광장 기록
  python3 work/kr-ax-cloud/scripts/qa-auth-watcher.py --report always --test   # is_test=true 로 기록(연습)
  python3 work/kr-ax-cloud/scripts/qa-auth-watcher.py --sites job,kamf --states guest,owner --viewports 1440
  python3 work/kr-ax-cloud/scripts/qa-auth-watcher.py --only-langs

종료 코드: 0 = PASS/WARN, 2 = FAIL(이상 발견), 1 = 실행 오류.
"""
from __future__ import annotations

import argparse
import asyncio
import contextlib
import json
import os
import re
import sys
import time
import urllib.error
import urllib.request
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timezone, timedelta

SCRIPTS_DIR = os.path.dirname(os.path.abspath(__file__))
if SCRIPTS_DIR not in sys.path:
    sys.path.insert(0, SCRIPTS_DIR)

os.environ.setdefault("LD_LIBRARY_PATH", "/workspace/.libs/ext/usr/lib/x86_64-linux-gnu")
try:
    from playwright.async_api import async_playwright  # noqa: E402
except Exception as exc:  # pragma: no cover
    print(json.dumps({"ok": False, "error": f"playwright import failed: {exc}"}, ensure_ascii=False))
    sys.exit(1)

import qa_specs  # noqa: E402
from qa_specs import SPEC_EVIDENCE_JS, selectors_needed, eval_ui_rules  # noqa: E402
from qa_specs import sweep as qa_sweep  # noqa: E402
from qa_specs import sso as qa_sso  # noqa: E402
from qa_specs import flows as qa_flows  # noqa: E402
from qa_specs import rsi as qa_rsi  # noqa: E402

VERSION = "2.0.0"
CHROME = "/workspace/tools/chrome-headless-shell-linux64/chrome-headless-shell"
DEFAULT_OUT = "/workspace/work/kr-ax-cloud/qa/auth-watcher"
API_BASE = os.environ.get("AIDODO_API", "https://api.aidodo.kr").rstrip("/")
TZ = timezone(timedelta(hours=7))  # Asia/Ho_Chi_Minh

ACCOUNTS = {
    # 자격증명은 저장소에 하드코딩하지 않는다 — 로컬 .env(gitignore) 또는 환경변수에서 읽는다.
    # (scripts/qa_specs/__init__.py 의 load_dotenv() 가 import 시점에 .env → os.environ 적재)
    "owner": {
        "label": "사장님 로그인",
        "email": os.environ.get("QA_KAMF_OWNER_EMAIL", "qa-kamf-owner-1219@aidodo.kr"),
        "password": os.environ.get("QA_KAMF_OWNER_PASSWORD", ""),
    },
    "worker": {
        "label": "직원·일반 로그인",
        "email": os.environ.get("QA_KAMF_WORKER_EMAIL", "qa-kamf-worker-1220@aidodo.kr"),
        "password": os.environ.get("QA_KAMF_WORKER_PASSWORD", ""),
    },
}

# 13개 주요 플랫폼. langs = ko 외에 실제 제공하는 언어(사이트 언어 선택 옵션 기준).
SITES = [
    {"slug": "aidodo", "host": "aidodo.kr", "name": "AIDODO 대표 허브", "langs": ["en", "vi", "ja", "zh"],
     "hangul_excl": ["#organization", "#org-workers", "#directors .dir-name"]},
    {"slug": "kamf", "host": "kamf.aidodo.kr", "name": "KAMF 소상공인", "langs": ["en", "vi", "ja", "zh"],
     "hangul_excl": [".ik-card", "#ikTools", "#dfLiveStats", "#dfFind"]},
    {"slug": "job", "host": "job.aidodo.kr", "name": "Job 글로벌 고용·체류", "langs": ["en", "vi", "ja", "zh"],
     "hangul_excl": []},
    {"slug": "pay", "host": "pay.aidodo.kr", "name": "AIDODO Pay", "langs": ["en", "ja", "zh", "vi"],
     "hangul_excl": []},
    {"slug": "pro", "host": "pro.aidodo.kr", "name": "PRO 전문가 마켓", "langs": ["en", "vi", "ja", "zh"],
     "hangul_excl": []},
    {"slug": "trade", "host": "trade.aidodo.kr", "name": "Trade 무역장터", "langs": ["en", "ja", "vi", "zh"],
     "hangul_excl": []},
    {"slug": "cloud", "host": "cloud.aidodo.kr", "name": "AX Cloud", "langs": ["en"], "hangul_excl": []},
    {"slug": "b2b", "host": "b2b.aidodo.kr", "name": "B2B 글로벌 소싱", "langs": ["en"], "hangul_excl": []},
    {"slug": "bpo", "host": "bpo.aidodo.kr", "name": "AI BPO", "langs": ["en"], "hangul_excl": []},
    {"slug": "axc", "host": "axc.aidodo.kr", "name": "AXC 경영진단", "langs": ["en"], "hangul_excl": []},
    {"slug": "geo", "host": "geo.aidodo.kr", "name": "GEO AI 검색 진단", "langs": ["en", "vi", "ja", "zh"],
     "hangul_excl": []},
    {"slug": "showcase", "host": "showcase.aidodo.kr", "name": "Showcase 기록", "langs": ["en", "vi", "ja", "zh"],
     "hangul_excl": []},
    {"slug": "cs", "host": "cs.aidodo.kr", "name": "CS 도리 고객센터", "langs": ["en", "ja", "vi", "zh"],
     "hangul_excl": []},
]
SITE_BY_SLUG = {s["slug"]: s for s in SITES}
VIEWPORTS = {"1440": {"width": 1440, "height": 900}, "390": {"width": 390, "height": 844}}

# 5개국어 검사에서 허용하는 고유명사·표기 (아이언트/브랜드/법인 표기 등)
HANGUL_ALLOW = (
    r"한국어|주식회사|케이알시스|경기광명|원화|이영도|도도|도리|캐미|보내미|비추미|작가|"
    r"제\d{4}-[가-힣]+-\d+호|\d{4}년\s*\d{1,2}월"
)

INTERNAL_LEAK_RE = re.compile(
    r"/workspace/|file://|localhost(?::\d+)?|127\.0\.0\.1|SUPABASE_[A-Z_]+|SERVICE_ROLE|"
    r"[Xx]-Admin-Key|PLATFORM_ADMIN_KEY|service_role|(?<![A-Za-z])\.env\b|supabase\.co/storage"
)

COMMON_JS = r"""() => {
  const t = document.body ? document.body.innerText : '';
  const imgs = [...document.images];
  const broken = imgs.filter(i => i.complete && i.naturalWidth === 0 && i.src && !i.src.startsWith('data:')
      && i.getBoundingClientRect().width > 0).map(i => (i.currentSrc || i.src).slice(0, 120)).slice(0, 5);
  const badI18n = [];
  document.querySelectorAll('[data-i18n]').forEach(el => {
    const k = el.getAttribute('data-i18n'); const x = (el.textContent || '').trim();
    if (k && (x === k || x === '')) { if (badI18n.length < 5) badI18n.push(k); }
  });
  document.querySelectorAll('[data-i18n-placeholder]').forEach(el => {
    const k = el.getAttribute('data-i18n-placeholder'); const x = (el.getAttribute('placeholder') || '').trim();
    if (k && x === k) { if (badI18n.length < 5) badI18n.push('placeholder:' + k); }
  });
  const rawLeak = [];
  const m = t.match(/(?:undefined|\[object Object\]|\{\{[^}]+\}\}|NaN)/g) || [];
  if (m.length) rawLeak.push(...m.slice(0, 5));
  return {
    title: document.title || '',
    textLen: t.length,
    textHead: t.replace(/\s+/g, ' ').slice(0, 180),
    overflowX: Math.max(0, document.documentElement.scrollWidth - window.innerWidth),
    brokenImgs: broken,
    imgCount: imgs.length,
    htmlLang: document.documentElement.lang || '',
    badI18n: [...new Set(badI18n)],
    rawLeak: [...new Set(rawLeak)],
    textForLeak: t.slice(0, 40000),
  };
}"""

OCCLUSION_JS = r"""() => {
  const vw = window.innerWidth, vh = window.innerHeight;
  const desc = (e) => { if (!e) return 'null'; let s = e.tagName.toLowerCase(); if (e.id) s += '#' + e.id;
    if (e.className && typeof e.className === 'string') s += '.' + e.className.trim().split(/\s+/).slice(0, 2).join('.');
    const tx = (e.innerText || e.getAttribute('aria-label') || e.getAttribute('title') || '').replace(/\s+/g, ' ').trim().slice(0, 22);
    return s + (tx ? ' "' + tx + '"' : ''); };
  function clippedByAncestor(e, r) {
    let p = e.parentElement;
    while (p && p !== document.documentElement) {
      const cs = getComputedStyle(p);
      if (/(hidden|auto|scroll|clip)/.test(cs.overflowX + cs.overflowY)) {
        const pr = p.getBoundingClientRect();
        const ix = Math.max(0, Math.min(r.right, pr.right) - Math.max(r.left, pr.left));
        const iy = Math.max(0, Math.min(r.bottom, pr.bottom) - Math.max(r.top, pr.top));
        if (ix * iy < 0.5 * r.width * r.height) return true;
      }
      p = p.parentElement;
    }
    return false;
  }
  const sel = 'input:not([type=hidden]), select, textarea, button, a.btn, [role=button]';
  const out = { inspected: 0, total: document.querySelectorAll(sel).length, clipped: [], covered: [] };
  const els = [...document.querySelectorAll(sel)].filter(e => {
    const cs = getComputedStyle(e);
    if (cs.display === 'none' || cs.visibility === 'hidden' || parseFloat(cs.opacity) === 0) return false;
    if (e.closest('[hidden]') || e.closest('svg, script, style, noscript')) return false;
    if (e.getClientRects().length === 0) return false;
    // 글자·라벨이 없는 장식/상태용 버튼은 제외 (innerText 가 '' 이면 렌더되지 않는 접힘 패널 내부일 수 있음)
    const label = (e.innerText || e.getAttribute('aria-label') || e.getAttribute('title') || '').trim();
    if (!label && e.type !== 'submit' && !e.getAttribute('value')) return false;
    const r = e.getBoundingClientRect();
    if (!(r.width > 8 && r.height > 8)) return false;
    if (r.right <= 0 || r.left >= vw || r.bottom <= 0) return false;
    if (clippedByAncestor(e, r)) return false;
    return true;
  });
  for (const e of els) {
    out.inspected += 1;
    const r = e.getBoundingClientRect();
    if (r.left < -2 || r.right > vw + 2) { out.clipped.push(desc(e) + ' [' + Math.round(r.left) + ',' + Math.round(r.right) + ']'); continue; }
    if (r.top >= vh || r.bottom <= 0) continue;
    const cx = Math.min(Math.max(r.left + r.width / 2, 1), vw - 1), cy = Math.min(Math.max(r.top + r.height / 2, 1), vh - 1);
    const top = document.elementFromPoint(cx, cy);
    if (top && top !== e && !e.contains(top) && !top.contains(e) && !(e.closest('label') && e.closest('label').contains(top))) {
      let fixed = false, p = top;
      while (p && p !== document.body) { const cs = getComputedStyle(p); if (cs.position === 'fixed' || cs.position === 'sticky') { fixed = true; break; } p = p.parentElement; }
      out.covered.push(desc(e) + ' <= ' + desc(top) + (fixed ? ' [fixed]' : ''));
    }
  }
  return { inspected: out.inspected, total: out.total, clipped: out.clipped.slice(0, 6), covered: out.covered.slice(0, 6) };
}"""

# 버튼·링크·주요 컨트롤 오른쪽 잘림 검사(1440/390 공통).
# scrollWidth<=innerWidth 만으로는 overflow:hidden 컨테이너 안에서 잘린 컨트롤을 놓치므로,
# 가시적 a/button/[role=button]/select/input 을 open shadow root(계정 위젯 aw-btn 포함)까지 모아
# ① 뷰포트 좌우 경계를 넘는 경우 ② overflow:hidden·clip 부모의 경계를 넘어 잘린 경우를 잡는다.
# 가로 스크롤 가능한(auto/scroll) 컨테이너의 자식은 정상 스크롤 콘텐츠이므로 제외한다.
CLIP_JS = r"""() => {
  const vw = window.innerWidth;
  const parentOf = (e) => e.parentElement || ((e.getRootNode && e.getRootNode().host) || null);
  const desc = (e) => { if (!e) return 'null'; let s = e.tagName.toLowerCase(); if (e.id) s += '#' + e.id;
    if (e.className && typeof e.className === 'string') s += '.' + e.className.trim().split(/\s+/).slice(0, 2).join('.');
    const tx = (e.innerText || e.getAttribute('aria-label') || e.getAttribute('title') || '').replace(/\s+/g, ' ').trim().slice(0, 24);
    return s + (tx ? ' "' + tx + '"' : ''); };
  const SEL = 'a, button, [role=button], input[type=submit], input[type=button], select';
  const all = [];
  const walk = (root) => {
    root.querySelectorAll('*').forEach(e => {
      if (e.matches && e.matches(SEL)) all.push(e);
      if (e.shadowRoot) walk(e.shadowRoot);
    });
  };
  walk(document);
  const isScrollableX = (e) => {
    let p = parentOf(e);
    while (p && p !== document.documentElement) {
      const cs = getComputedStyle(p);
      if ((cs.overflowX === 'auto' || cs.overflowX === 'scroll') && p.scrollWidth > p.clientWidth + 4) return true;
      p = parentOf(p);
    }
    return false;
  };
  const clipped = [];
  let inspected = 0;
  for (const e of all) {
    if (e.closest && e.closest('.leaflet-container, .leaflet-pane, .mapboxgl-map, .gm-style')) continue; // 지도 마커는 지도 경계에서 잘리는 것이 정상
    const cs = getComputedStyle(e);
    if (cs.display === 'none' || cs.visibility === 'hidden' || parseFloat(cs.opacity) === 0) continue;
    if (e.getClientRects().length === 0) continue;
    let hid = false, pp = e;
    while (pp) {
      if (pp.hasAttribute && pp.hasAttribute('hidden')) { hid = true; break; }
      try { if (parseFloat(getComputedStyle(pp).opacity) === 0) { hid = true; break; } } catch (err) {}
      pp = parentOf(pp);
    }
    if (hid) continue;
    const r = e.getBoundingClientRect();
    if (!(r.width > 4 && r.height > 4)) continue;
    if (r.right <= 0 || r.left >= vw || r.bottom <= 0) continue;
    if (isScrollableX(e)) continue;
    inspected += 1;
    let hit = '';
    if (r.right > vw + 1.5 && r.left < vw - 1) hit = '뷰포트 오른쪽 [' + Math.round(r.left) + ',' + Math.round(r.right) + '>' + vw + ']';
    else if (r.left < -1.5 && r.right > 1) hit = '뷰포트 왼쪽 [' + Math.round(r.left) + '<0,' + Math.round(r.right) + ']';
    if (!hit) {
      let p = parentOf(e);
      while (p && p !== document.documentElement) {
        const pcs = getComputedStyle(p);
        if (pcs.overflowX === 'hidden' || pcs.overflowX === 'clip') {
          const pr = p.getBoundingClientRect();
          if (r.right > pr.right + 1.5 && r.left < pr.right - 2) { hit = '부모 ' + desc(p) + ' 오른쪽 잘림 [' + Math.round(r.right) + '>' + Math.round(pr.right) + ']'; break; }
          if (r.left < pr.left - 1.5 && r.right > pr.left + 2) { hit = '부모 ' + desc(p) + ' 왼쪽 잘림 [' + Math.round(r.left) + '<' + Math.round(pr.left) + ']'; break; }
        }
        p = parentOf(p);
      }
    }
    if (hit) clipped.push(desc(e) + ' — ' + hit);
    if (clipped.length >= 12) break;
  }
  return { inspected, total: all.length, clipped: clipped.slice(0, 8) };
}"""

# 본문 중복 로그인 상태 박스 검사.
# 상단 헤더에 이미 통합회원 위젯(#aidodoAccount/[data-aidodo-account])·로그인 링크가 있는데
# 본문(헤더 밖)에 .auth-strip/#authStrip/.auth-wrap 같은 로그인 상태 배너가 또 노출되면 FAIL.
# 리뷰 게이트(#reviewGate/#reviewForm)·대화상자 안의 로그인 안내는 정상이므로 제외한다.
DUP_AUTH_JS = r"""() => {
  const vis = (e) => { if (!e) return false; const cs = getComputedStyle(e); const r = e.getBoundingClientRect();
    return !e.closest('[hidden]') && cs.display !== 'none' && cs.visibility !== 'hidden' && parseFloat(cs.opacity) > 0 && r.width > 40 && r.height > 8; };
  const inHeader = (e) => !!(e.closest && e.closest('header, [role=banner], .site-header, .topbar, .top-bar'));
  const header = document.querySelector('header, [role=banner], .site-header');
  let hasHeaderWidget = false;
  if (header) {
    hasHeaderWidget = !!(header.querySelector('#aidodoAccount, [data-aidodo-account]')
      || [...header.querySelectorAll('a[href]')].some(a => /cloud\.aidodo\.kr\/account/.test(a.href || '')));
  }
  const dup = [], seen = new Set();
  const sels = ['#authStrip', '.auth-strip', '.auth-wrap', '[data-auth-strip]', '.login-strip', '.auth-banner'];
  for (const s of sels) document.querySelectorAll(s).forEach(e => {
    if (seen.has(e)) return; seen.add(e);
    if (inHeader(e)) return;
    if (e.closest('#reviewGate, #reviewForm, [role=dialog], dialog')) return;
    if (!vis(e)) return;
    const r = e.getBoundingClientRect();
    if (r.height < 28) return;
    dup.push((e.id ? '#' + e.id : s) + ' h=' + Math.round(r.height) + ' "' + (e.innerText || '').replace(/\s+/g, ' ').trim().slice(0, 44) + '"');
  });
  return { hasHeaderWidget, dup: dup.slice(0, 6) };
}"""

HANGUL_JS = r"""(opts) => {
  const excl = opts.excl || [];
  const skipSel = 'select, option, pre, code, kbd, samp, [data-lang-select], .lang-select, .lang-dd, .pl-langsel, #langSelect, [data-i18n-ignore]';
  const allow = new RegExp(opts.allow || '(?:)', 'g');
  const out = { chars: 0, tokens: {}, samples: [], keyLeaks: [] };
  const walker = document.createTreeWalker(document.body, NodeFilter.SHOW_TEXT);
  let n;
  while ((n = walker.nextNode())) {
    const p = n.parentElement; if (!p) continue;
    const tag = p.tagName;
    if (tag === 'SCRIPT' || tag === 'STYLE' || tag === 'NOSCRIPT' || tag === 'TEXTAREA') continue;
    if (p.closest(skipSel)) continue;
    if (excl.length) { try { if (p.closest(excl.join(','))) continue; } catch (e) {} }
    const cs = getComputedStyle(p);
    if (cs.display === 'none' || cs.visibility === 'hidden' || parseFloat(cs.opacity) === 0) continue;
    if (p.closest('[hidden]') || p.getClientRects().length === 0) continue;
    let s = (n.nodeValue || '').trim();
    if (!s || !/[\uAC00-\uD7A3]/.test(s)) continue;
    s = s.replace(allow, ' ');
    const m = s.match(/[\uAC00-\uD7A3\u1100-\u11FF\u3130-\u318F]+/g) || [];
    if (!m.length) continue;
    out.chars += m.join('').length;
    for (const tok of m) { if (tok in out.tokens || Object.keys(out.tokens).length < 60) out.tokens[tok] = (out.tokens[tok] || 0) + 1; }
    if (out.samples.length < 4) out.samples.push(s.replace(/\s+/g, ' ').slice(0, 90));
  }
  document.querySelectorAll('[data-i18n]').forEach(el => {
    const k = el.getAttribute('data-i18n'); const x = (el.textContent || '').trim();
    if (k && (x === k || x === '')) { if (out.keyLeaks.length < 5) out.keyLeaks.push(k); }
  });
  document.querySelectorAll('[data-i18n-placeholder]').forEach(el => {
    const k = el.getAttribute('data-i18n-placeholder'); const x = (el.getAttribute('placeholder') || '').trim();
    if (k && x === k) { if (out.keyLeaks.length < 5) out.keyLeaks.push('placeholder:' + k); }
  });
  out.top = Object.entries(out.tokens).sort((a, b) => b[1] - a[1]).slice(0, 15).map(([k, v]) => k + '×' + v);
  delete out.tokens;
  return out;
}"""

# ── 상태 표기 도우미 ─────────────────────────────────────────────────────

def now_local() -> datetime:
    return datetime.now(TZ)


def iso(dt: datetime | None = None) -> str:
    return (dt or datetime.now(timezone.utc)).astimezone(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def mk(check_id: str, label: str, ok: bool, detail: str = "", level: str = "FAIL", warn: bool = False) -> dict:
    if ok:
        status = "PASS"
    elif warn:
        status = "WARN"
    else:
        status = level
    return {"id": check_id, "label": label, "status": status, "detail": str(detail)[:600]}


def http_json(method: str, path: str, body=None, headers=None, timeout: int = 40):
    url = API_BASE + path if path.startswith("/") else path
    data = None if body is None else json.dumps(body, ensure_ascii=False).encode("utf-8")
    h = {"Accept": "application/json", **(headers or {})}
    if data is not None:
        h["Content-Type"] = "application/json; charset=utf-8"
    req = urllib.request.Request(url, data=data, method=method, headers=h)
    try:
        with urllib.request.urlopen(req, timeout=timeout) as r:
            raw = r.read().decode("utf-8", "replace")
            try:
                return r.status, (json.loads(raw) if raw else {})
            except Exception:
                return r.status, {"raw": raw[:300]}
    except urllib.error.HTTPError as e:
        raw = e.read().decode("utf-8", "replace")
        try:
            return e.code, json.loads(raw)
        except Exception:
            return e.code, {"raw": raw[:300]}
    except Exception as e:  # noqa: BLE001
        return 0, {"error": str(e)[:200]}


# ── 이벤트 수집 ──────────────────────────────────────────────────────────

OWN_HOST_RE = re.compile(r"(^|\.)aidodo\.kr$")


def is_own_url(url: str) -> bool:
    try:
        host = re.sub(r"^https?://", "", url).split("/")[0].split(":")[0]
        return host.endswith("aidodo.kr")
    except Exception:
        return False


class PageEvents:
    def __init__(self, page, state_tag: str):
        self.console = []
        self.page_errors = []
        self.bad5xx = []
        self.netfail = []
        self.responses = []
        self.api_requests = []   # 클릭 등으로 나간 자사 fetch/xhr 요청 URL (버튼 스윕 반응 판정용)
        self.api_calls = []      # 자사 fetch/xhr 응답 (status, url) — 응답 도착이 곧 반응
        self.state_tag = state_tag
        page.on("console", self._console)
        page.on("pageerror", self._pageerror)
        page.on("request", self._request)
        page.on("response", self._response)
        page.on("requestfailed", self._reqfailed)

    def _console(self, m):
        if m.type == "error":
            self.console.append(m.text[:200])

    def _pageerror(self, e):
        self.page_errors.append(str(e)[:200])

    def _request(self, r):
        try:
            if is_own_url(r.url) and (getattr(r, "resource_type", "") or "") in ("fetch", "xhr"):
                self.api_requests.append(r.url[:140])
        except Exception:
            pass

    def _response(self, r):
        try:
            if r.status >= 500:
                self.bad5xx.append(f"{r.status} {r.url[:140]}")
            if is_own_url(r.url) and getattr(getattr(r, "request", None), "resource_type", "") in ("fetch", "xhr"):
                self.api_calls.append((r.status, r.url[:140]))
        except Exception:
            pass

    def _reqfailed(self, r):
        try:
            url = r.url
            if not is_own_url(url):
                return
            fail = str(r.failure or "")
            rt = getattr(r, "resource_type", "") or ""
            if "ERR_ABORTED" in fail and (rt in ("media", "image", "video") or re.search(r"\.(mp4|webm|mov|m3u8|png|jpe?g|webp|svg|avif)(\?|$)", url)):
                return  # 동영상·이미지 지연 로딩 중단은 오류로 보지 않는다
            self.netfail.append(f"{fail} {url[:140]}")
        except Exception:
            pass

    def clear(self):
        self.console.clear(); self.page_errors.clear(); self.bad5xx.clear(); self.netfail.clear(); self.responses.clear()
        self.api_requests.clear(); self.api_calls.clear()

    def snapshot(self):
        return (
            [x for x in dict.fromkeys(self.console)][:6],
            [x for x in dict.fromkeys(self.page_errors)][:4],
            [x for x in dict.fromkeys(self.bad5xx)][:4],
            [x for x in dict.fromkeys(self.netfail)][:5],
        )


# ── 로그인 ───────────────────────────────────────────────────────────────

async def login_storage(browser, state: str, timeout_ms: int):
    acc = ACCOUNTS[state]
    if not acc.get("password"):
        return None, {"ok": False, "email": acc["email"],
                      "detail": f"QA password env missing: QA_KAMF_{state.upper()}_PASSWORD (.env 확인)"}
    ctx = await browser.new_context(viewport=VIEWPORTS["1440"], locale="ko-KR")
    pg = await ctx.new_page()
    info = {"ok": False, "email": acc["email"], "detail": ""}
    try:
        await pg.goto("https://cloud.aidodo.kr/account/?site=kamf", wait_until="domcontentloaded", timeout=timeout_ms)
        await pg.wait_for_selector("#loginEmail", timeout=20000)
        await pg.fill("#loginEmail", acc["email"])
        await pg.fill("#loginPassword", acc["password"])
        await pg.click("#loginSubmit")
        for _ in range(24):
            await pg.wait_for_timeout(500)
            em = await pg.evaluate(
                "async()=>{try{const r=await fetch('https://api.aidodo.kr/v1/account/session?probe=1',{credentials:'include',cache:'no-store'});"
                "const j=await r.json(); return (j&&j.authenticated&&j.user&&j.user.email)||'';}catch(e){return '';}}"
            )
            if em == acc["email"]:
                info["ok"] = True
                info["detail"] = "session probe authenticated"
                break
        if not info["ok"]:
            info["detail"] = "login form submitted but session probe not authenticated"
        cookies = await ctx.cookies()
        sid = next((c for c in cookies if c.get("name") == "aidodo_sid"), None)
        info["sid"] = {"present": bool(sid), "domain": (sid or {}).get("domain") or "",
                       "httpOnly": bool((sid or {}).get("httpOnly")), "path": (sid or {}).get("path") or ""}
        if sid:
            info["_sid_value"] = sid.get("value") or ""
        storage = {"cookies": cookies, "origins": []}
    except Exception as e:  # noqa: BLE001
        info["detail"] = f"login exception: {e}"[:200]
        storage = None
    await ctx.close()
    return storage, info


# ── 공통 페이지 검사 ─────────────────────────────────────────────────────

def common_checks(site: dict, state: str, vp: str, ev: PageEvents, common: dict, status, err: str | None, occlusion: dict | None,
                  clip_info: dict | None = None, dup_auth: dict | None = None):
    checks = []
    status_txt = f"HTTP {status}" if status is not None else "no response"
    checks.append(mk("load", "페이지 로드(Http 200대)", bool(status and 200 <= status < 400 and not err),
                     (err or status_txt)[:200] if (err or not status or status >= 400) else status_txt))
    console, perrs, bad5xx, netfail = ev.snapshot()
    checks.append(mk("console", "콘솔 오류 0", len(console) == 0, "; ".join(console)))
    checks.append(mk("pageerror", "페이지 예외 0", len(perrs) == 0, "; ".join(perrs)))
    checks.append(mk("http5xx", "5xx 네트워크 오류 0", len(bad5xx) == 0, "; ".join(bad5xx)))
    checks.append(mk("netfail", "자사 요청 실패 0", len(netfail) == 0, "; ".join(netfail)))
    checks.append(mk("blank", "콘텐츠 렌더(본문 60자+)", common.get("textLen", 0) >= 60 and bool(common.get("title")),
                     f"len={common.get('textLen')} title={common.get('title')!r}"[:180]))
    broken = common.get("brokenImgs") or []
    checks.append(mk("broken_img", "깨진 이미지 0", len(broken) == 0, "; ".join(broken)))
    ov = common.get("overflowX", 0)
    checks.append(mk("overflow_x", "가로 넘침 0", ov <= 2, f"overflowX={ov}px"))
    leaks = sorted(set(m.group(0) for m in INTERNAL_LEAK_RE.finditer(common.get("textForLeak", ""))))
    checks.append(mk("internal_leak", "내부 경로/키 노출 0", len(leaks) == 0, ", ".join(leaks[:5])))
    bad_i18n = common.get("badI18n") or []
    raw = common.get("rawLeak") or []
    checks.append(mk("i18n_key", "미번역 i18n 키/깨진 값 0", len(bad_i18n) == 0 and len(raw) == 0,
                     ("keys=" + ",".join(bad_i18n[:4]) + " " + "raw=" + ",".join(raw[:3])).strip()))
    if vp == "390" and occlusion is not None:
        occ_clip = occlusion.get("clipped") or []
        cover = occlusion.get("covered") or []
        ok = not occ_clip and not cover
        detail = ""
        if occ_clip:
            detail += "가림(화면 밖)=" + " | ".join(occ_clip[:3])
        if cover:
            detail += (" / " if detail else "") + "덮임=" + " | ".join(cover[:3])
        checks.append(mk("occlusion", "모바일 입력·버튼 가림 0", ok, detail))
    # 버튼·링크·컨트롤 오른쪽 잘림(1440/390 공통, overflow:hidden 부모 잘림·shadow DOM 포함)
    if clip_info is not None:
        cl = clip_info.get("clipped") or []
        detail = f"검사 대상 {clip_info.get('inspected', 0)}개 · 잘림 {len(cl)}"
        if cl:
            detail += " — " + " | ".join(cl[:4])
        if clip_info.get("error"):
            detail += f" · eval 오류: {clip_info['error']}"
        checks.append(mk("btn_clip", "버튼·링크·컨트롤 잘림 0", len(cl) == 0 and not clip_info.get("error"), detail))
    # 본문 중복 로그인 상태 박스(헤더 통합회원 위젯이 있는데 본문에 중복 배너가 노출)
    if dup_auth is not None:
        da_dups = dup_auth.get("dup") or []
        if dup_auth.get("error"):
            checks.append(mk("dup_auth_box", "본문 중복 로그인 상태 박스 0", False, f"eval 오류: {dup_auth['error']}"))
        elif not dup_auth.get("hasHeaderWidget"):
            checks.append(mk("dup_auth_box", "본문 중복 로그인 상태 박스 0", True, "헤더 통합회원 위젯/로그인 링크 없음 — 대상 아님"))
        else:
            checks.append(mk("dup_auth_box", "본문 중복 로그인 상태 박스 0", len(da_dups) == 0,
                             ("헤더 밖 중복 로그인 박스: " + " | ".join(da_dups[:3])) if da_dups else "헤더 통합회원 위젯만 노출(본문 중복 박스 0)"))
    return checks


# ── KAMF 역할 분리 검사 ───────────────────────────────────────────────────

KAMF_EVAL = r"""() => {
  const t = document.body ? document.body.innerText.replace(/\s+/g, ' ') : '';
  const vis = (sel) => { const e = document.querySelector(sel); if (!e) return false;
    const cs = getComputedStyle(e); const r = e.getBoundingClientRect();
    return !e.hidden && cs.display !== 'none' && cs.visibility !== 'hidden' && r.width > 0 && r.height > 0; };
  const txt = (sel) => ((document.querySelector(sel) || {}).innerText || '').replace(/\s+/g, ' ').trim();
  return {
    url: location.href,
    words: ['계산대 QR', '자동 CRM', '무료 기간 연장', '내 매장 정보', '사장님 로그인', '사장님 모드', '요금제'].filter(w => t.includes(w)),
    owFlyHome: vis('#owFlyHome'), owFlyAuto: vis('#owFlyAutoToggle'),
    qrBox: document.querySelectorAll('#owFlyQrBox svg, #owFlyQrBox img, #myQrBox svg, #myQrBox img, #kflyHeroQr svg, #kflyHeroQr img').length,
    qrUrl: (document.getElementById('owFlyQrUrl') || document.getElementById('myQrUrl') || {}).textContent || '',
    myStatus: txt('#myStatus'), myWorker: vis('#myWorkerCard'), myQr: vis('#myQrBox'), myCrm: vis('#myCrmToggle'),
    viewOwner: vis('#view-owner'), ownerApp: vis('#ownerApp'),
    loginBody: txt('#loginBody'),
    kmOwnerLink: vis('#kmOwnerLink'), kmTabs: vis('#kmTabs'), kmRolePill: txt('#kmRolePill'),
    kmGoCard: vis('#kmGoCard'), kmGoText: txt('#kmGoCard'), kmGoHref: (document.querySelector('#kmGoBtn') || {}).href || '',
  };
}"""


async def kamf_role_checks(page, ev: PageEvents, state: str, vp: str, timeout_ms: int, args_role_settle_ms: int = 2600):
    """kamf.aidodo.kr 역할 분리(사장님/직원/비로그인) 검사."""
    out = []

    async def go(url):
        ev.clear()
        try:
            resp = await page.goto(url, wait_until="domcontentloaded", timeout=timeout_ms)
            await page.wait_for_timeout(max(2200, args_role_settle_ms))
            return resp.status if resp else None, None
        except Exception as e:  # noqa: BLE001
            return None, str(e)[:160]

    async def eval_dom():
        """리다이렉트·리렌더로 evaluate 컨텍스트가 사라지면 잠시 기다렸다 다시 읽는다."""
        for _ in range(3):
            try:
                return await page.evaluate(KAMF_EVAL)
            except Exception as e:  # noqa: BLE001
                msg = str(e).lower()
                if "context was destroyed" in msg or "navigation" in msg or "detached" in msg:
                    try:
                        await page.wait_for_timeout(800)
                    except Exception:
                        pass
                    continue
                raise
        return {"url": page.url if "page" in dir() else "", "words": [], "owFlyHome": False, "owFlyAuto": False, "qrBox": 0, "qrUrl": "",
                "myStatus": "", "myWorker": False, "myQr": False, "myCrm": False, "viewOwner": False, "ownerApp": False,
                "loginBody": "", "kmOwnerLink": False, "kmTabs": False, "kmRolePill": "",
                "kmGoCard": False, "kmGoText": "", "kmGoHref": "", "error": "eval_retry_exhausted"}

    if state == "guest":
        # 1) ?mode=owner → 로그인 페이지로 유도되어야 한다
        st, err = await go("https://kamf.aidodo.kr/?mode=owner")
        url = page.url
        redir_ok = ("cloud.aidodo.kr/account" in url) or ("/account" in url)
        if not redir_ok:
            d = await eval_dom()
            redir_ok = (not d["viewOwner"]) and (not d["ownerApp"])
        else:
            d = {"words": []}
        out.append(mk("kamf:guest_owner_blocked", "[kamf 비로그인] 사장님 모드 진입 차단(로그인 유도)",
                      bool(redir_ok and st and st < 500 and not err and not any(w in d.get("words", []) for w in ["계산대 QR", "자동 CRM"])),
                      f"url={url[:120]} words={d.get('words')[:4]}", ))
        # 2) /my/ 비로그인 = 손님(사장님 메뉴 비노출)
        st, err = await go("https://kamf.aidodo.kr/my/")
        d = await eval_dom()
        owner_words = [w for w in ["계산대 QR", "자동 CRM", "내 매장 정보"] if w in d["words"]]
        out.append(mk("kamf:guest_my_no_owner_menu", "[kamf 비로그인] MY 사장님 메뉴 비노출",
                      bool(st and st < 400 and not err and not owner_words and not d["myCrm"]),
                      f"status={st} statusText={d['myStatus'][:40]!r} ownerWords={owner_words}"))
        return out

    if state == "owner":
        st, err = await go("https://kamf.aidodo.kr/?mode=owner")
        try:
            await page.wait_for_selector("#owFlyQrBox svg, #owFlyQrBox img", timeout=7000)
        except Exception:
            pass
        await page.wait_for_timeout(400)
        d = await eval_dom()
        out.append(mk("kamf:owner_view", "[kamf 사장님] 사장님 모드 열림(계산대 QR·CRM 토글)",
                      bool(st and st < 400 and not err and d["viewOwner"] and d["owFlyHome"] and d["owFlyAuto"]
                           and "계산대 QR" in d["words"] and "자동 CRM" in d["words"]),
                      f"viewOwner={d['viewOwner']} owFlyHome={d['owFlyHome']} autoToggle={d['owFlyAuto']} words={d['words'][:5]}"))
        out.append(mk("kamf:owner_qr", "[kamf 사장님] 계산대 QR 이미지 노출",
                      bool(d["qrBox"] >= 1 or d["qrUrl"].startswith("http")),
                      f"qrNodes={d['qrBox']} qrUrl={d['qrUrl'][:60]!r}"))
        st, err = await go("https://kamf.aidodo.kr/my/")
        try:
            await page.wait_for_function(r"()=>{const e=document.getElementById('myStatus'); return e && e.innerText.trim() && !/확인하고\s*있/.test(e.innerText);}", timeout=6000)
        except Exception:
            pass
        try:
            await page.wait_for_selector("#myQrBox svg, #myQrBox img", timeout=7000)
        except Exception:
            pass
        await page.wait_for_timeout(400)
        d = await eval_dom()
        out.append(mk("kamf:owner_my", "[kamf 사장님] /my/ 사장님 인식·QR·CRM 토글",
                      bool(st and st < 400 and not err and "사장님" in d["myStatus"] and d["myQr"] and d["myCrm"] and d["qrBox"] >= 1),
                      f"statusText={d['myStatus'][:40]!r} myQr={d['myQr']} myCrm={d['myCrm']} qrNodes={d['qrBox']}"))
        st, err = await go("https://cloud.aidodo.kr/account/?site=kamf")
        try:
            await page.wait_for_function("()=>{const e=document.getElementById('kmGoCard'); return e && e.getClientRects().length>0;}", timeout=6000)
        except Exception:
            pass
        d = await eval_dom()
        out.append(mk("kamf:owner_account", "[kamf 사장님] 통합회원 페이지 — KAMF 안내 카드·사장님 화면 직행 버튼",
                      bool(st and st < 400 and not err and d["kmGoCard"] and "/kamf.aidodo.kr" in d["kmGoHref"]
                           and "KAMF" in d["kmGoText"] and not d["kmTabs"]),
                      f"card={d['kmGoCard']} href={d['kmGoHref'][:60]!r} text={d['kmGoText'][:60]!r} tabs={d['kmTabs']}"))
        return out

    if state == "worker":
        st, err = await go("https://kamf.aidodo.kr/?mode=owner")
        d = await eval_dom()
        owner_words = [w for w in ["계산대 QR", "자동 CRM", "무료 기간 연장", "내 매장 정보"] if w in d["words"]]
        out.append(mk("kamf:worker_owner_blocked", "[kamf 직원] ?mode=owner 사장님 화면 비노출",
                      bool(st and st < 400 and not err and (not d["viewOwner"]) and (not d["ownerApp"]) and not owner_words),
                      f"viewOwner={d['viewOwner']} ownerApp={d['ownerApp']} ownerWords={owner_words} loginBody={d['loginBody'][:60]!r}"))
        st, err = await go("https://kamf.aidodo.kr/my/")
        try:
            await page.wait_for_function(r"()=>{const e=document.getElementById('myStatus'); return e && e.innerText.trim() && !/확인하고\s*있/.test(e.innerText);}", timeout=6000)
            await page.wait_for_timeout(300)
        except Exception:
            pass
        d = await eval_dom()
        owner_words = [w for w in ["계산대 QR", "자동 CRM", "무료 기간 연장", "내 매장 정보"] if w in d["words"]]
        out.append(mk("kamf:worker_my", "[kamf 직원] /my/ 직원(일반) 인식·사장님 메뉴 비노출",
                      bool(st and st < 400 and not err and ("직원" in d["myStatus"] or "일반" in d["myStatus"])
                           and not owner_words and d["myWorker"] and not d["myCrm"]),
                      f"statusText={d['myStatus'][:40]!r} workerCard={d['myWorker']} myCrm={d['myCrm']} ownerWords={owner_words}"))
        st, err = await go("https://cloud.aidodo.kr/account/?site=kamf")
        d = await eval_dom()
        out.append(mk("kamf:worker_account", "[kamf 직원] 통합회원 페이지 사장님 탭 비노출",
                      bool(st and st < 400 and not err and (not d["kmOwnerLink"]) and (not d["kmTabs"]) and "사장님" not in d["kmRolePill"]),
                      f"pill={d['kmRolePill']!r} ownerLink={d['kmOwnerLink']} tabs={d['kmTabs']}"))
        return out

    return out


# ── JOB 리뷰 게이트·2단계 잠금 검사 ───────────────────────────────────────

JOB_EVAL = r"""() => {
  const vis = (sel) => { const e = document.querySelector(sel); if (!e) return false;
    const cs = getComputedStyle(e); const r = e.getBoundingClientRect();
    return !e.hidden && cs.display !== 'none' && cs.visibility !== 'hidden' && r.width > 0 && r.height > 0; };
  const txt = (sel) => ((document.querySelector(sel) || {}).innerText || '').replace(/\s+/g, ' ').trim();
  return {
    authState: (document.getElementById('authStrip') || {}).getAttribute ? document.getElementById('authStrip').getAttribute('data-state') : null,
    authName: txt('#authName'),
    gate: vis('#reviewGate'), form: vis('#reviewForm'),
    gateText: txt('#reviewGate').slice(0, 90),
    connect: vis('#connect'), connectText: txt('#connect').slice(0, 120),
    processSteps: document.querySelectorAll('#processList li').length,
  };
}"""


def job_checks(state: str, d: dict):
    out = []
    lock_ok = bool(d.get("connect") and ("2단계" in d.get("connectText", "")))
    out.append(mk("job:stage2_lock", "[job] 2단계 잠금 카드 유지", lock_ok,
                  f"connect={d.get('connect')} text={d.get('connectText', '')[:60]!r} processSteps={d.get('processSteps')}"))
    if state == "guest":
        ok = bool(d.get("gate") and not d.get("form") and "로그인" in d.get("gateText", ""))
        out.append(mk("job:guest_review_blocked", "[job 비로그인] 리뷰 작성 차단(로그인 게이트·폼 숨김)", ok,
                      f"gate={d.get('gate')} form={d.get('form')} gateText={d.get('gateText', '')[:50]!r}"))
    else:
        ok = bool(d.get("form") and not d.get("gate"))
        out.append(mk("job:login_review_form_open", f"[job {state}] 로그인 시 리뷰 작성 폼 열림(게이트 숨김)", ok,
                      f"authState={d.get('authState')} authName={d.get('authName', '')[:30]!r} gate={d.get('gate')} form={d.get('form')}"))
    return out


def check_job_review_api():
    status, body = http_json("POST", "/v1/job/reviews", body={})
    err = (body.get("error") if isinstance(body, dict) else "") or str(body)[:120]
    # 429 rate_limited 는 반복 자동 점검 자체가 시간당 한도(12/h)를 채운 경우 — 비로그인 차단(401)과 동일하게 요청은 거절되었고 5xx 아님
    ok = status in (400, 401, 403, 422) or (status == 429 and "rate_limited" in str(err))
    detail = f"HTTP {status} {err}" + (" (자체 반복 점검 한도 — 요청 거절 유지)" if status == 429 and ok else "")
    return {"ok": ok, "status": status, "detail": detail}


# ── 한 화면 검사 ─────────────────────────────────────────────────────────

async def eval_base(page, site, state, vp, timeout_ms: int, settle_ms: int, ev: PageEvents, shot_dir: str, shot_counter: list,
                    spec_ctx: dict | None = None, args=None):
    url = f"https://{site['host']}/?lang=ko" if site["slug"] != "showcase" else f"https://{site['host']}/"
    ev.clear()
    status, err = None, None
    try:
        resp = await page.goto(url, wait_until="domcontentloaded", timeout=timeout_ms)
        status = resp.status if resp else None
        await page.wait_for_timeout(settle_ms)
    except Exception as e:  # noqa: BLE001
        err = str(e)[:200]
    try:
        common = await page.evaluate(COMMON_JS)
    except Exception as e:  # noqa: BLE001
        emsg = str(e)
        if "crash" in emsg.lower() or "closed" in emsg.lower():
            raise RuntimeError(emsg[:200])
        common = {"textLen": 0, "title": "", "error": emsg[:120]}
    occ = None
    if vp == "390":
        try:
            occ = await page.evaluate(OCCLUSION_JS)
        except Exception:
            occ = {"clipped": [], "covered": []}
    try:
        clip = await page.evaluate(CLIP_JS)
    except Exception as e:  # noqa: BLE001
        clip = {"error": str(e)[:120], "clipped": [], "inspected": 0}
    try:
        dup_auth = await page.evaluate(DUP_AUTH_JS)
    except Exception as e:  # noqa: BLE001
        dup_auth = {"error": str(e)[:120], "hasHeaderWidget": False, "dup": []}
    checks = common_checks(site, state, vp, ev, common, status, err, occ, clip, dup_auth)
    result = {"site": site["slug"], "state": state, "viewport": vp, "url": url, "checks": checks,
              "metrics": {**{k: common.get(k) for k in ("title", "textLen", "overflowX", "brokenImgs", "htmlLang")},
                          "btnClip": len(clip.get("clipped") or []), "dupAuthBox": len(dup_auth.get("dup") or [])},
              "occlusion": occ, "clip": clip, "dup_auth": dup_auth}
    if site["slug"] == "job":
        try:
            d = await page.evaluate(JOB_EVAL)
            result["job"] = d
            result["checks"].extend(job_checks(state, d))
        except Exception as e:  # noqa: BLE001
            result["checks"].append(mk("job:eval", "[job] 리뷰 게이트 판정", False, str(e)[:120]))
    # ── 검수미 v2.0: 스펙 증거 수집 → 위젯 메뉴 감사 → 버튼 스윕 → 스펙 규칙 평가 ──
    slug = site["slug"]
    if vp == "1440":
        # 통합회원 위젯이 아직 '확인 중'(로딩 플레이스홀더)이면 세션 확인이 끝날 때까지 잠깐 기다린다(최대 3.5초)
        try:
            await page.wait_for_function("() => window.aidodoAccount && ['member','guest'].includes(window.aidodoAccount.status())", timeout=3500)
            await page.wait_for_timeout(120)
        except Exception:
            pass
    try:
        sels = selectors_needed(slug, state, vp)
        evd = await page.evaluate(SPEC_EVIDENCE_JS, {"selectors": sels, "probeSession": vp == "1440"})
    except Exception as e:  # noqa: BLE001
        evd = {"text": "", "sel": {}, "links": [], "hosts": [], "error": str(e)[:150]}
    menu = {"clean": True, "opened": False, "admin_hits": []}
    if vp == "1440":
        try:
            menu = await qa_sso.widget_menu_audit(page)
        except Exception as e:  # noqa: BLE001
            menu = {"clean": True, "opened": False, "admin_hits": [], "error": str(e)[:120]}
    sweep = {}
    try:
        no_sweep = bool(getattr(args, "no_sweep", False)) if args is not None else False
        if not no_sweep:
            sweep = await qa_sweep.run_button_sweep(
                page, ev, max_click=int(getattr(args, "sweep_clicks", 8) if args is not None else 8),
                click_enabled=(vp == "1440"))
    except Exception as e:  # noqa: BLE001
        sweep = {"error": str(e)[:150], "visible": 0, "clicked": 0, "dead": [], "errors": []}
    evd["sweep"] = sweep
    extra = {f"admin_menu_clean_{state}": bool(menu.get("clean", True))}
    try:
        spec_checks = eval_ui_rules(slug, state, vp, evd, ctx=spec_ctx, extra=extra)
    except Exception as e:  # noqa: BLE001
        spec_checks = [mk(f"{slug}:spec#eval", f"[{slug}] 스펙 평가", False, f"{type(e).__name__}: {e}"[:180])]
    # 스윕에서 발생한 오류를 sweep_errors 규칙에 반영되도록 evd["sweep"] 를 이미 넣었다.
    result["checks"].extend(spec_checks)
    result["sweep"] = {k: sweep.get(k) for k in ("visible", "destructive", "candidates", "clicked", "dead", "errors", "navigated", "reactions", "api_react", "static_issues") if k in sweep}
    result["spec_counts"] = {
        "total": len(spec_checks),
        "pass": sum(1 for c in spec_checks if c["status"] == "PASS"),
        "warn": sum(1 for c in spec_checks if c["status"] == "WARN"),
        "fail": sum(1 for c in spec_checks if c["status"] == "FAIL"),
    }
    if vp == "1440":
        result["sso"] = {"session": evd.get("session"), "widget": evd.get("widget"),
                        "accountLinks": evd.get("accountLinks") or [], "admin_menu": menu,
                        "host": site["host"]}
    if slug == "kamf":
        try:
            role = await kamf_role_checks(page, ev, state, vp, timeout_ms, settle_ms)
            result["checks"].extend(role)
        except Exception as e:  # noqa: BLE001
            result["checks"].append(mk("kamf:role_eval", "[kamf] 역할 검사 실행", False, str(e)[:120]))
    # 실패 시 스크린샷(최대 30장) — 현재 페이지가 대상 사이트일 때만
    if any(c["status"] == "FAIL" for c in result["checks"]) and len(shot_counter) < 30 and site["host"] in (page.url or ""):
        try:
            os.makedirs(shot_dir, exist_ok=True)
            path = os.path.join(shot_dir, f"{state}-{vp}-{slug}.png")
            await page.screenshot(path=path)
            shot_counter.append(path)
            result["shot"] = path
        except Exception:
            pass
    return result


class BrowserHolder:
    """공유 브라우저 1개 + 크래시 시 자동 재기동. 워커들은 작업마다 새 컨텍스트를 열고 닫아 메모리를 회수한다."""

    def __init__(self, pw, args):
        self.pw = pw
        self.args = args
        self.browser = None
        self.gen = 0
        self.lock = asyncio.Lock()

    async def ensure(self):
        async with self.lock:
            if self.browser is None or not self.browser.is_connected():
                self.browser = await self.pw.chromium.launch(executable_path=CHROME, args=[
                    "--no-sandbox", "--disable-dev-shm-usage", "--disable-gpu", "--hide-scrollbars",
                ])
                self.gen += 1
            return self.browser, self.gen

    async def invalidate(self, gen):
        async with self.lock:
            if gen == self.gen:
                try:
                    if self.browser is not None:
                        await self.browser.close()
                except Exception:
                    pass
                self.browser = None


async def one_base(holder, storage, site, state, vp, args, shot_dir, shot_counter, attempts=2, spec_ctx=None):
    last_err = "unknown"
    for att in range(attempts):
        browser, gen = await holder.ensure()
        ctx = None
        try:
            ctx = await browser.new_context(viewport=VIEWPORTS[vp], locale="ko-KR")
            if storage and storage.get("cookies"):
                await ctx.add_cookies(storage["cookies"])
            page = await ctx.new_page()
            ev = PageEvents(page, f"{state}:{vp}")
            res = await eval_base(page, site, state, vp, args.timeout_ms, args.settle_ms, ev, shot_dir, shot_counter, spec_ctx=spec_ctx, args=args)
            try:
                await ctx.close()
            except Exception:
                pass
            crash = any(("crash" in (c.get("detail") or "").lower() or "closed" in (c.get("detail") or "").lower())
                        and c["id"] in ("load", "blank", "kamf:role_eval", "job:eval", "exception") for c in res["checks"])
            if crash or any(c["id"] == "exception" for c in res["checks"]):
                last_err = next((c.get("detail") for c in res["checks"] if c["id"] in ("exception", "load", "blank", "kamf:role_eval", "job:eval")), "crash")
                await holder.invalidate(gen)
                await asyncio.sleep(1.0)
                continue
            return res
        except Exception as e:  # noqa: BLE001
            last_err = f"{type(e).__name__}: {e}"[:250]
            try:
                if ctx is not None:
                    await ctx.close()
            except Exception:
                pass
            await holder.invalidate(gen)
            await asyncio.sleep(1.0)
    return {"site": site["slug"], "state": state, "viewport": vp,
            "checks": [mk("exception", "검사 실행", False, last_err or "unknown")], "metrics": {}}


async def base_worker(holder, wid, queue, storages, args, shot_dir, shot_counter, results, total, spec_ctx=None):
    while True:
        try:
            st, vp, site = queue.get_nowait()
        except asyncio.QueueEmpty:
            return
        res = await one_base(holder, storages.get(st), site, st, vp, args, shot_dir, shot_counter, spec_ctx=spec_ctx)
        results.append(res)
        if not args.quiet:
            print(f"[base {len(results)}/{total}] {res['site']} {res['state']} {res['viewport']} → {agg_status(res['checks'])}", flush=True)


# ── 다국어 검사 ──────────────────────────────────────────────────────────

async def run_lang_task(browser, site, args, sem=None):
    async with (sem or contextlib.nullcontext()):
        out = []
        ctx = await browser.new_context(viewport=VIEWPORTS["1440"], locale="ko-KR")
        page = await ctx.new_page()
        ev = PageEvents(page, "lang")
        for lg in site["langs"]:
            ev.clear()
            applied = False
            err = None
            hl = ""
            try:
                if site["slug"] == "axc":
                    # AXC는 언어별 별도 페이지(/en/)로 이동한다.
                    await page.goto(f"https://{site['host']}/{lg}/" if lg != "ko" else f"https://{site['host']}/", wait_until="domcontentloaded", timeout=args.timeout_ms)
                    await page.wait_for_timeout(args.lang_settle_ms)
                    hl = (await page.evaluate("()=>document.documentElement.lang || ''")).lower()
                    applied = hl.startswith(lg)
                else:
                    resp = await page.goto(f"https://{site['host']}/?lang={lg}", wait_until="domcontentloaded", timeout=args.timeout_ms)
                    await page.wait_for_timeout(args.lang_settle_ms)
                    hl = (await page.evaluate("()=>document.documentElement.lang || ''")).lower()
                    applied = hl.startswith(lg)
            except Exception as e:  # noqa: BLE001
                err = str(e)[:160]
            try:
                hs = await page.evaluate(HANGUL_JS, {"excl": site.get("hangul_excl", []), "allow": HANGUL_ALLOW})
            except Exception as e:  # noqa: BLE001
                hs = {"chars": 0, "top": [], "samples": [], "keyLeaks": [], "error": str(e)[:120]}
            chars = hs.get("chars", 0)
            key_leaks = hs.get("keyLeaks", [])
            if not applied:
                verdict = "FAIL"
                detail = f"언어 전환 미적용 (html lang={hl or '?'})"
            elif key_leaks:
                verdict = "FAIL"
                detail = "i18n 키 누출: " + ",".join(key_leaks[:4])
            elif chars > 20:
                verdict = "FAIL"
                detail = f"한글 잔존 {chars}자: " + ", ".join(hs.get("top", [])[:6])
            elif chars > 0:
                verdict = "WARN"
                detail = f"한글 잔존 {chars}자(경미): " + ", ".join(hs.get("top", [])[:5])
            else:
                verdict = "PASS"
                detail = "한글 잔존 0"
            if err:
                verdict = "FAIL"
                detail = f"오류: {err}"
            out.append({"site": site["slug"], "lang": lg, "verdict": verdict, "applied": applied,
                        "hangul_chars": chars, "top": hs.get("top", [])[:10], "samples": hs.get("samples", [])[:3],
                        "key_leaks": key_leaks[:5], "detail": detail[:400],
                        "console": ev.console[:3], "pageerrors": ev.page_errors[:2]})
        await ctx.close()
        return out


async def one_lang(holder, site, args, attempts=2):
    last_err = "unknown"
    for att in range(attempts):
        browser, gen = await holder.ensure()
        try:
            out = await run_lang_task(browser, site, args, None)
            if any("오류:" in x["detail"] and ("rash" in x["detail"] or "losed" in x["detail"]) for x in out):
                await holder.invalidate(gen)
                await asyncio.sleep(1.0)
                continue
            return out
        except Exception as e:  # noqa: BLE001
            last_err = f"{type(e).__name__}: {e}"[:200]
            await holder.invalidate(gen)
            await asyncio.sleep(1.0)
    return [{"site": site["slug"], "lang": lg, "verdict": "FAIL", "applied": False, "hangul_chars": 0, "top": [],
             "samples": [], "key_leaks": [], "detail": f"오류: {last_err}", "console": [], "pageerrors": []} for lg in site["langs"]]


async def lang_worker(holder, wid, queue, args, results, total):
    while True:
        try:
            site = queue.get_nowait()
        except asyncio.QueueEmpty:
            return
        out = await one_lang(holder, site, args)
        results.extend(out)
        if not args.quiet:
            print(f"[lang {len({x['site'] for x in results})}/{total}] {site['slug']} → " + " ".join(f"{x['lang']}:{x['verdict']}" for x in out), flush=True)


# ── 요약·마크다운 ─────────────────────────────────────────────────────────

def agg_status(checks):
    sts = [c["status"] for c in checks]
    if "FAIL" in sts:
        return "FAIL"
    if "WARN" in sts:
        return "WARN"
    return "PASS"


def build_summary(base_results, lang_results, api_job, args, xcheck=None, edge=None, flows=None, sso=None):
    checks_all = []
    issues = []
    for r in base_results:
        for c in r["checks"]:
            checks_all.append({**c, "site": r["site"], "state": r["state"], "viewport": r["viewport"]})
            if c["status"] in ("FAIL", "WARN"):
                issues.append({"site": r["site"], "state": r["state"], "viewport": r["viewport"],
                               "check": c["id"], "label": c["label"], "status": c["status"], "detail": c["detail"]})
    for l in lang_results:
        checks_all.append({"id": f"lang:{l['lang']}", "label": f"5개국어 전환({l['lang']})", "status": l["verdict"],
                           "detail": l["detail"], "site": l["site"], "state": "guest", "viewport": "1440"})
        if l["verdict"] in ("FAIL", "WARN"):
            issues.append({"site": l["site"], "state": "guest", "viewport": "1440",
                           "check": f"lang:{l['lang']}", "label": f"{l['lang']} 언어 전환·한글 잔존",
                           "status": l["verdict"], "detail": l["detail"]})
    if api_job is not None:
        checks_all.append({"id": "job:api_review_block", "label": "[job API] 비로그인 리뷰 작성 차단", "status": "PASS" if api_job["ok"] else "FAIL",
                           "detail": api_job["detail"], "site": "job", "state": "guest", "viewport": "api"})
        if not api_job["ok"]:
            issues.append({"site": "job", "state": "guest", "viewport": "api", "check": "job:api_review_block",
                           "label": "[job API] 비로그인 리뷰 작성 차단", "status": "FAIL", "detail": api_job["detail"]})
    for c in (xcheck or {}).get("checks", []):
        checks_all.append({**c, "site": "xcheck", "state": "link", "viewport": "-"})
        if c["status"] in ("FAIL", "WARN"):
            issues.append({"site": "xcheck", "state": "link", "viewport": "-", "check": c["id"], "label": c["label"],
                           "status": c["status"], "detail": c["detail"]})
    for c in (edge or {}).get("checks", []):
        checks_all.append({**c, "site": "edge", "state": "edge", "viewport": "-"})
        if c["status"] in ("FAIL", "WARN"):
            issues.append({"site": "edge", "state": "edge", "viewport": "-", "check": c["id"], "label": c["label"],
                           "status": c["status"], "detail": c["detail"]})
    for c in (flows or {}).get("checks", []):
        site = c.get("site") or "flow"
        st = c.get("state") or "flow"
        vp = c.get("viewport") or "-"
        checks_all.append({**c, "site": site, "state": st, "viewport": vp})
        if c["status"] in ("FAIL", "WARN"):
            issues.append({"site": site, "state": st, "viewport": vp, "check": c["id"], "label": c["label"],
                           "status": c["status"], "detail": c["detail"]})
    for c in (sso or {}).get("checks", []):
        site = c.get("site") or "sso"
        st = c.get("state") or "sso"
        vp = c.get("viewport") or "-"
        checks_all.append({**c, "site": site, "state": st, "viewport": vp})
        if c["status"] in ("FAIL", "WARN"):
            issues.append({"site": site, "state": st, "viewport": vp, "check": c["id"], "label": c["label"],
                           "status": c["status"], "detail": c["detail"]})
    fails = [c for c in checks_all if c["status"] == "FAIL"]
    warns = [c for c in checks_all if c["status"] == "WARN"]
    overall = "FAIL" if fails else ("WARN" if warns else "PASS")
    def key(c):
        return f"{c['site']}:{c['state']}:{c['viewport']}:{c['id']}"
    layers = {}
    for c in checks_all:
        lay = c.get("layer")
        if not lay:
            continue
        d = layers.setdefault(lay, {"checks": 0, "pass": 0, "warn": 0, "fail": 0})
        d["checks"] += 1
        d[{"PASS": "pass", "WARN": "warn", "FAIL": "fail"}.get(c["status"], "fail")] += 1
    spec_checks = [c for c in checks_all if ":spec#" in (c.get("id") or "")]
    return {
        "status": overall,
        "checks": len(checks_all),
        "pass": len(checks_all) - len(fails) - len(warns),
        "warn": len(warns),
        "fail": len(fails),
        "issues": issues,
        "fail_keys": sorted(set(key(c) for c in fails)),
        "warn_keys": sorted(set(key(c) for c in warns)),
        "by_layer": layers,
        "spec_checks": len(spec_checks),
    }


def md_table(rows, header):
    lines = ["| " + " | ".join(header) + " |", "|" + "|".join(["---"] * len(header)) + "|"]
    for r in rows:
        lines.append("| " + " | ".join(str(x).replace("|", "/") for x in r) + " |")
    return "\n".join(lines)


def build_markdown(report: dict, base_results, lang_results, api_job):
    s = report["summary"]
    icon = {"PASS": "✅ PASS", "WARN": "⚠️ WARN", "FAIL": "❌ FAIL"}[s["status"]]
    out = []
    out.append(f"# 🧪 상시 로그인·비로그인 QA 워커 — {icon}")
    out.append("")
    out.append(f"- 실행: {report['meta']['started_local']} ~ {report['meta']['finished_local']} ({report['meta']['elapsed_s']}s)")
    out.append(f"- 상태: **{s['status']}** · 검사 {s['checks']} · PASS {s['pass']} · WARN {s['warn']} · FAIL {s['fail']}")
    out.append(f"- 대상: {len(report['meta']['sites'])}개 플랫폼 × {', '.join(report['meta']['states'])} × {', '.join(report['meta']['viewports'])}")
    out.append("")
    # 사이트×상태 매트릭스
    cells = {}
    for r in base_results:
        cells.setdefault(r["site"], {})[(r["state"], r["viewport"])] = agg_status(r["checks"])
    lang_by_site = {}
    for l in lang_results:
        lang_by_site.setdefault(l["site"], []).append(l["verdict"])
    def mark(v):
        if v == "FAIL": return "❌"
        if v == "WARN": return "⚠️"
        return "✅"
    def cell(site, state, vp):
        v = cells.get(site, {}).get((state, vp))
        return mark(v) if v else "-"
    header = ["사이트", "비로그인 1440", "비로그인 390", "사장님 1440", "사장님 390", "직원 1440", "직원 390", "다국어"]
    rows = []
    for site in [x["slug"] for x in report["meta"]["site_defs"]]:
        lv = lang_by_site.get(site, [])
        lt = "-" if not lv else ("❌" if "FAIL" in lv else ("⚠️" if "WARN" in lv else "✅"))
        rows.append([site, cell(site, "guest", "1440"), cell(site, "guest", "390"),
                     cell(site, "owner", "1440"), cell(site, "owner", "390"),
                     cell(site, "worker", "1440"), cell(site, "worker", "390"), lt])
    out.append(md_table(rows, header))
    out.append("")
    fails = [i for i in s["issues"] if i["status"] == "FAIL"]
    warns = [i for i in s["issues"] if i["status"] == "WARN"]
    if fails:
        out.append("## ❌ 이상(FAIL)")
        out.append("")
        for i in fails:
            out.append(f"- **[{i['site']} · {i['state']} · {i['viewport']}]** {i['label']} — {i['detail']}")
        out.append("")
    if warns:
        out.append("## ⚠️ 경고(WARN)")
        out.append("")
        for i in warns:
            out.append(f"- **[{i['site']} · {i['state']} · {i['viewport']}]** {i['label']} — {i['detail']}")
        out.append("")
    if not fails and not warns:
        out.append("## ✅ 이상 없음")
        out.append("")
    if lang_results:
        out.append("## 🌐 다국어 전환 상세 (한글 잔존·미번역)")
        out.append("")
        lrows = []
        for l in lang_results:
            lrows.append([l["site"], l["lang"], mark(l["verdict"]), l["hangul_chars"],
                          ", ".join(l["top"][:5])[:80], (l["samples"][0] if l["samples"] else "")[:60]])
        out.append(md_table(lrows, ["사이트", "언어", "결과", "한글 자수", "잔존 어절", "예시"]))
        out.append("")
    # 역할 분리·리뷰 게이트 요약
    out.append("## 🔐 역할 분리·리뷰 게이트 검증 요약")
    out.append("")
    role_checks = []
    for r in base_results:
        for c in r["checks"]:
            if c["id"].startswith(("kamf:", "job:")):
                role_checks.append((r["site"], r["state"], r["viewport"], c["id"], c["status"], c["detail"][:110]))
    seen = set()
    for row in role_checks:
        k = (row[0], row[1], row[4], row[3])
        if k in seen: continue
        seen.add(k)
        out.append(f"- {mark(row[4])} [{row[0]} · {row[1]} · {row[2]}] `{row[3]}` — {row[5]}")
    out.append("")
    if api_job is not None:
        out.append(f"- {mark('PASS' if api_job['ok'] else 'FAIL')} [job API] 비로그인 리뷰 POST 차단 — {api_job['detail']}")
        out.append("")
    if report["meta"].get("shots"):
        out.append("## 📸 실패 화면 스크린샷")
        out.append("")
        for p in report["meta"]["shots"]:
            out.append(f"- `{p}`")
        out.append("")
    # 🧭 도도 광장 TRACE·정본 기준 대조 + 🎲 엣지 체크
    xc = report.get("results", {}).get("xcheck") or {}
    ed = report.get("results", {}).get("edge") or {}
    bl = report.get("results", {}).get("baseline") or {}
    c = bl.get("canonical") or {}
    org = bl.get("org") or {}
    wl = bl.get("worklog") or {}
    out.append("## 🧭 도도 광장 TRACE·정본 기준 대조")
    out.append("")
    out.append(f"- 기준 시각: {bl.get('fetched_at')} · 정본 통합 DB **{c.get('total_str', '?')}** ({c.get('total_short', '?')}) · 매장 {c.get('stores', 0):,} · 리드 {c.get('leads', 0):,}")
    out.append(f"- 조직 정본: **{org.get('divisions')}본부 + {org.get('expert_desks')}전문 데스크 · {org.get('people', 276)}명 체제(의장 1 + AI 직원 {org.get('ai_staff', 275)} · 전문 영업 {org.get('new_sales', 39)}) · {org.get('countries', 50)}개국 · 판크 {org.get('panc_cards', 276)}장(총 {org.get('total_capacity', 300)}·여유 {org.get('reserve', 24)})** (as_of {bl.get('as_of', '?')})")
    out.append(f"- 오늘(도도 광장) TRACE {wl.get('today_count', 0)}건 · 최근 24h 참고 {wl.get('recent_count', 0)}건")
    out.append("")
    if wl.get("today"):
        trows = [[t.get("trace_ref"), (t.get("updated_at") or "")[:16].replace("T", " "),
                  f"{t.get('employee') or '-'}/{t.get('division_code') or '-'}", t.get("title", "")[:70],
                  ", ".join(t.get("platforms") or []) or "-"] for t in wl["today"][:10]]
        out.append(md_table(trows, ["TRACE", "시각(UTC)", "담당", "제목", "연결 플랫폼"]))
        out.append("")
    for rc in (xc.get("checks") or []):
        out.append(f"- {mark(rc['status'])} **{rc['label']}** — {rc['detail'][:240]}")
    xdet = xc.get("details") or {}
    if xdet.get("cross_matrix"):
        mat = xdet["cross_matrix"]
        mrows = []
        for a in P5_SLUGS:
            row = [a]
            for bslug in P5_SLUGS:
                row.append("✅" if mat.get(a, {}).get(bslug) else "❌")
            mrows.append(row)
        out.append("")
        out.append("**상호 연계 링크 매트릭스 (행 → 열)**")
        out.append("")
        out.append(md_table(mrows, ["from / to"] + P5_SLUGS))
        out.append("")
    out.append("")
    out.append("## 🎲 예외·의외 상황(엣지) 체크")
    out.append("")
    for ec in (ed.get("checks") or []):
        out.append(f"- {mark(ec['status'])} {ec['label']} — {ec['detail'][:180]}")
    if not (ed.get("checks") or []):
        out.append("- (실행되지 않음)")
    out.append("")
    # ── v2.0: 스펙(설계·작동·연동) 요약 ─────────────────────────────────
    out.append("## 📐 설계서 스펙 검사 (Spec-Driven · 13개 플랫폼)")
    out.append("")
    res_all = report.get("results") or {}
    fl = res_all.get("flows") or {}
    ss = res_all.get("sso") or {}
    base_res = res_all.get("base") or []
    sp_cells = {}
    sw_cells = {}
    for r in base_res:
        d = sp_cells.setdefault(r["site"], {"PASS": 0, "WARN": 0, "FAIL": 0, "checks": 0})
        for c in r.get("checks", []):
            if ":spec#" in (c.get("id") or ""):
                d["checks"] += 1
                d[c["status"]] = d.get(c["status"], 0) + 1
        if r.get("viewport") == "1440" and r.get("state") == "guest" and r.get("sweep"):
            sw_cells[r["site"]] = r["sweep"]
    # API 계약(스펙 api_rules) 사이트별 집계
    api_cells = {}
    for c in fl.get("checks", []):
        if ":spec#" in (c.get("id") or "") and c.get("state") == "api":
            d = api_cells.setdefault(c["site"], {"PASS": 0, "WARN": 0, "FAIL": 0, "checks": 0})
            d["checks"] += 1; d[c["status"]] = d.get(c["status"], 0) + 1
    srows = []
    for site in [x["slug"] for x in report["meta"]["site_defs"]]:
        d = sp_cells.get(site)
        a = api_cells.get(site, {})
        sw = sw_cells.get(site, {})
        if not d:
            continue
        sm = ("❌" if d.get("FAIL") else ("⚠️" if d.get("WARN") else "✅")) + f" {d.get('PASS', 0)}/{d.get('checks', 0)}"
        am = ("❌" if a.get("FAIL") else ("⚠️" if a.get("WARN") else "✅")) + f" {a.get('PASS', 0)}/{a.get('checks', 0)}" if a else "-"
        swm = f"보임 {sw.get('visible', 0)}·클릭 {sw.get('clicked', 0)}·무반응 {len(sw.get('dead') or [])}·오류 {len(sw.get('errors') or [])}" if sw else "-"
        srows.append([site, sm, am, swm])
    out.append(md_table(srows, ["사이트", "UI 스펙 규칙(PASS/전체)", "API 계약(PASS/전체)", "가시 버튼 스윕(guest 1440)"]))
    out.append("")
    bl = res_all.get("baseline") or {}
    # 스펙 FAIL/WARN 상세
    spec_issues = [i for i in s["issues"] if ":spec#" in (i.get("check") or "") or str(i.get("check", "")).startswith("flow:")]
    if spec_issues:
        out.append("### 📌 스펙·플로우 FAIL/WARN 상세")
        out.append("")
        for i in [x for x in spec_issues if x["status"] == "FAIL"][:40]:
            out.append(f"- ❌ **[{i['site']} · {i['state']} · {i['viewport']}]** `{i['check']}` — {i['label']} — {str(i['detail'])[:180]}")
        for i in [x for x in spec_issues if x["status"] == "WARN"][:30]:
            out.append(f"- ⚠️ **[{i['site']} · {i['state']} · {i['viewport']}]** `{i['check']}` — {i['label']} — {str(i['detail'])[:180]}")
        out.append("")
    # ── v2.0: SSO 전수 매트릭스 ─────────────────────────────────────
    out.append("## 🔐 통합 로그인(SSO) 전수 매트릭스")
    out.append("")
    for c in ss.get("checks") or []:
        out.append(f"- {mark(c['status'])} **{c['label']}** — {str(c['detail'])[:200]}")
    mat = ss.get("matrix") or {}
    if mat:
        out.append("")
        mrows = []
        for site in [x["slug"] for x in report["meta"]["site_defs"]]:
            m = mat.get(site)
            if not m:
                continue
            def cell(st):
                d = m.get(st, {})
                if st == "guest":
                    return ("✅" if (not d.get("session") and (d.get("guest_next") or d.get("entry_next"))) else "⚠️" if d.get("admin_clean") else "❌") + " 비로그인"
                w = ("위젯 " + (d.get("badge") or "-")) if d.get("widget") else "위젯없음"
                ses = "세션✓" if d.get("session") else "세션✗"
                return ("✅ " if d.get("session") and d.get("admin_clean") else "❌ ") + w + "·" + ses
            adm = all((m.get(st, {}).get("admin_clean") for st in ("guest", "worker", "owner")))
            mrows.append([site, cell("guest"), cell("worker"), cell("owner"), "✅ 0" if adm else "❌ 노출"])
        out.append(md_table(mrows, ["도메인", "비로그인", "직원(worker)", "사장님(owner)", "관리자 전용 메뉴(3상태)"]))
        out.append("")
    # ── v2.0: 교차 연동 플로우 ──────────────────────────────────────
    out.append("## 🔄 플랫폼 간 교차 연동 플로우 (실제 작동·연동)")
    out.append("")
    flow_checks = [c for c in fl.get("checks", []) if str(c.get("id", "")).startswith("flow:")]
    for c in flow_checks:
        out.append(f"- {mark(c['status'])} `{c['id']}` — {c['label']} — {str(c['detail'])[:200]}")
    if not flow_checks:
        out.append("- (실행되지 않음)")
    out.append("")
    # ── v2.0: RSI 자기 치유 큐 ─────────────────────────────────────
    rq = report.get("rsi") or {}
    if rq:
        rs = rq.get("summary") or {}
        out.append("## ♻️ RSI 자기 치유 처방 큐")
        out.append("")
        out.append(f"- 총 {rs.get('total', 0)}건 · **A등급 자가 치유 {rs.get('A_auto_fixable', 0)}건** · B등급 의장 승인 대기 {rs.get('B_approval_required', 0)}건 · FAIL {rs.get('fail', 0)} / WARN {rs.get('warn', 0)}")
        out.append("- 큐 파일: `qa/auth-watcher/rsi_queue.json` · `rsi_queue.md` · 정책: A=순수 UI/CSS/정적/i18n 즉시 자동 수정, B=결제·과금·법률·권한/인증·관리자·DB·삭제·외부발송 → 의장 승인")
        for x in (rq.get("items") or [])[:12]:
            out.append(f"- [{x['grade']}] {x['site']} · {x['state']} · {x['viewport']} `{x['check']}` — {str(x['label'])[:80]} ({x['category']})")
        out.append("")
    out.append("## 재현")
    out.append("")
    out.append("```bash")
    out.append("python3 /workspace/work/kr-ax-cloud/scripts/qa-auth-watcher.py")
    out.append("```")
    out.append("")
    out.append(f"_script v{VERSION} · 결과 파일 `qa/auth-watcher/latest.json` · `latest.md`_")
    return "\n".join(out)


# ── 도도 광장 보고 ───────────────────────────────────────────────────────

def detect_qa_employee():
    """도도 광장 meta에서 QA 워커 직원을 찾고, 없으면 d10 소속 임시 표기."""
    fallback = {"employee_name": "상시 QA 워커", "division_code": "d10", "role": "상시 로그인·비로그인 QA 워커"}
    status, meta = http_json("GET", "/v1/dodo/worklog/meta")
    if status != 200 or not isinstance(meta, dict):
        return fallback
    emps = meta.get("employees") or []
    for e in emps:
        nm = str(e.get("name") or "")
        role = str(e.get("role") or "")
        dc = str(e.get("division_code") or "")
        if ("QA" in nm.upper() or "QA" in role.upper()) and dc in ("d10", "d11"):
            return {"employee_id": e.get("id") or e.get("name"), "division_code": dc, "role": role or fallback["role"]}
    # 오태훈 본부장 명의로 남기는 대안은 쓰지 않고, QA 워커 명의로 d10에 기록
    div_codes = {d.get("code") for d in (meta.get("divisions") or [])}
    if "d10" not in div_codes and "d11" in div_codes:
        fallback["division_code"] = "d11"
    return fallback


def post_worklog(report: dict, is_test: bool):
    key = os.environ.get("PLATFORM_ADMIN_KEY", "").strip()
    if not key:
        return {"ok": False, "error": "PLATFORM_ADMIN_KEY missing"}
    s = report["summary"]
    emp = detect_qa_employee()
    fails = [i for i in s["issues"] if i["status"] == "FAIL"]
    warns = [i for i in s["issues"] if i["status"] == "WARN"]
    headline = "이상 없음" if s["status"] == "PASS" else (f"이상 {len(fails)}건" + (f" · 경고 {len(warns)}건" if warns else ""))
    title = f"[상시 QA] 로그인·비로그인 전 플랫폼 점검 — {headline}"[:150]
    lines = []
    lines.append(f"상시 로그인·비로그인 QA 워커(검수미 v{VERSION})가 13개 플랫폼 × 3상태(비로그인·사장님·직원) × 2뷰포트(1440·390) + 다국어 + 설계서 스펙(Spec-Driven) + SSO 전수 매트릭스 + 교차 연동 플로우 + 가시 버튼 전수 스윕을 자동 점검했습니다.")
    lines.append(f"실행: {report['meta']['started_local']} ({report['meta']['elapsed_s']}s) · 검사 {s['checks']} · PASS {s['pass']} · WARN {s['warn']} · FAIL {s['fail']} · 스펙 체크 {s.get('spec_checks', 0)}")
    rqs = (report.get('rsi') or {}).get('summary') or {}
    if rqs:
        lines.append(f"RSI 자기 치유 큐: 총 {rqs.get('total', 0)}건 — A등급 자가 치유 {rqs.get('A_auto_fixable', 0)}건 · B등급 의장 승인 대기 {rqs.get('B_approval_required', 0)}건 (qa/auth-watcher/rsi_queue.json)")
    lines.append(f"대상: {', '.join(report['meta']['sites'])}")
    bl = (report.get("results") or {}).get("baseline") or {}
    bc, bo, bw = bl.get("canonical") or {}, bl.get("org") or {}, bl.get("worklog") or {}
    if bc or bo:
        lines.append(f"기준(도도 광장 TRACE·정본 직접 조회): 오늘 TRACE {bw.get('today_count', 0)}건 · 통합 DB {bc.get('total_str', '?')}({bc.get('total_short', '?')}) · {bo.get('divisions')}본부+{bo.get('expert_desks')}데스크 · {bo.get('people', 276)}명 체제(의장 1 + AI 직원 {bo.get('ai_staff', 275)} · 전문 영업 {bo.get('new_sales', 39)}) · {bo.get('countries', 50)}개국 · 판크 {bo.get('panc_cards', 276)}장")
    if fails:
        lines.append("")
        lines.append("주요 이상(FAIL):")
        fails_sorted = sorted(fails, key=lambda i: 0 if i["site"] in ("xcheck", "edge") else 1)
        agg = {}
        for i in fails_sorted:
            k = (i["site"], i["check"], i["label"])
            agg.setdefault(k, []).append(f"{i['state']}/{i['viewport']}")
        for (site, cid, label), locs in list(agg.items())[:16]:
            ex = next(x for x in fails_sorted if x["site"] == site and x["check"] == cid)
            lines.append(f"- [{site}] {label} — {', '.join(dict.fromkeys(locs))} :: {ex['detail'][:120]}")
    if warns:
        lines.append("")
        lines.append("경고(WARN):")
        warns_sorted = sorted(warns, key=lambda i: 0 if i["site"] in ("xcheck", "edge") else 1)
        for i in warns_sorted[:8]:
            lines.append(f"- [{i['site']}·{i['state']}·{i['viewport']}] {i['label']} — {i['detail'][:100]}")
    if not fails and not warns:
        lines.append("모든 검사 PASS — 콘솔/네트워크 오류 0, 역할 분리·리뷰 게이트·2단계 잠금 유지, 모바일 가림 0, 버튼·링크 잘림 0, 본문 중복 로그인 박스 0.")
    lines.append("")
    lines.append("상세: work/kr-ax-cloud/qa/auth-watcher/latest.md · latest.json")
    how = "\n".join(lines)[:3900]
    body = {
        **emp,
        "title": title,
        "how": how,
        "kind": "dev",
        "status": "in_progress" if fails else "done",
        "result": f"PASS {s['pass']} / WARN {s['warn']} / FAIL {s['fail']} — {headline}",
        "visibility": "internal",
        "is_test": bool(is_test),
        "share": {
            "knowhow": "도도 광장 TRACE·정본(/v1/ontology/facts·/v1/public/stats)을 먼저 조회해 조직(13본부+2데스크·276명 체제·50개국·판크 276명 패밀리)과 통합 DB 수치(1.16억+)가 플랫폼별로 일치하는지 교차 검증합니다.",
            "caution": "실제 운영 데이터 변조 금지 — 리뷰 POST 차단 검사는 빈 본문({})으로만, 장애 모의는 route 503/abort로만 합니다.",
            "follow_up": ("FAIL 항목은 오태훈 본부장(기술·인프라 본부)이 확인 후 수정하고, 다음 주기 QA에서 재검증합니다." if fails else None),
        },
    }
    status, res = http_json("POST", "/v1/dodo/worklog", body=body, headers={"X-Admin-Key": key})
    ok = status in (200, 201) and bool(res.get("ok", False))
    return {"ok": ok, "http": status, "trace_ref": res.get("trace_ref"), "trace_log_id": res.get("trace_log_id"),
            "error": None if ok else (res.get("error") or str(res)[:200]), "title": title, "is_test": bool(is_test)}


# ── TRACE·정본 기준 API 조회 (실행 맨 먼저) ────────────────────────────

PLATFORM_KEYWORDS = [
    ("aidodo", r"aidodo\.kr|대표 허브"),
    ("kamf", r"kamf\.aidodo|\bkamf\b|캄프"),
    ("job", r"job\.aidodo|\bjob\b|고용·체류|제12본부"),
    ("pay", r"pay\.aidodo|\bpay\b|결제·정산|payhub"),
    ("pro", r"pro\.aidodo|\bpro\b|전문가 마켓"),
    ("trade", r"trade\.aidodo|무역장터|\btrade\b"),
    ("cloud", r"cloud\.aidodo|AX Cloud|어드민"),
    ("b2b", r"b2b\.aidodo|\bb2b\b"),
    ("bpo", r"bpo\.aidodo|\bbpo\b|콜센터"),
    ("axc", r"axc\.aidodo|\baxc\b|경영진단"),
    ("geo", r"geo\.aidodo|\bgeo\b"),
    ("showcase", r"showcase\.aidodo|쇼케이스"),
    ("cs", r"cs\.aidodo|고객센터|도리"),
]


def detect_platforms(text: str):
    out = []
    for slug, pat in PLATFORM_KEYWORDS:
        if re.search(pat, text or "", re.I):
            out.append(slug)
    return out


def _get_json_retry(path, headers=None, tries=3, timeout=30):
    st, data = 0, {}
    for i in range(tries):
        st, data = http_json("GET", path, headers=headers, timeout=timeout)
        if st == 200:
            return st, data
        time.sleep(1.2 * (i + 1))
    return st, data


def fetch_baseline():
    """도도 광장 TRACE·정본 API를 실행 맨 먼저 조회해 비교 기준으로 삼는다."""
    b = {"fetched_at": iso(), "errors": []}
    st, stats = _get_json_retry("/v1/public/stats")
    if st == 200 and isinstance(stats, dict) and stats.get("unified_total"):
        u = stats.get("unified") or {}
        bd = u.get("breakdown") or {}
        total = int(stats["unified_total"])
        b["canonical"] = {
            "unified_total": total, "total_str": f"{total:,}", "total_short": f"{total / 1e8:.2f}억+",
            "stores": int(bd.get("stores") or 0), "leads": int(bd.get("leads") or 0),
            "overture_rows": int(bd.get("overture_rows") or 0), "kr_companies": int(bd.get("kr_companies") or 0),
            "public_institutions": int(bd.get("public_institutions") or 0), "g2b_awards": int(bd.get("g2b_awards") or 0),
            "updated_at": stats.get("updated_at"),
        }
    else:
        b["errors"].append(f"public/stats HTTP {st}")
    st, facts = _get_json_retry("/v1/ontology/facts")
    if st == 200 and isinstance(facts, dict):
        org = facts.get("organization") or {}
        # 2026-12-22 정본 276명 체제 — 의장 1 + AI 직원 275(기존 99 + 매트릭스 144 + 씨앗 32) · 50개국 · 판크 명함 276장(총 300·여유 24)
        b["org"] = {k: org.get(k) for k in ("divisions", "expert_desks", "division_codes",
                                            "division_heads_and_desk_heads", "team_leads_and_staff",
                                            "composition", "existing_staff", "matrix_and_seed")}
        b["org"].update({"people": org.get("people", 276), "ai_staff": org.get("ai_staff", 275),
                         "new_sales": org.get("new_sales", 39), "panc_cards": org.get("panc_cards", 276),
                         "countries": org.get("countries", 50), "reserve": org.get("reserve", 24),
                         "total_capacity": org.get("total_capacity", 300)})
        b["as_of"] = facts.get("as_of")
    else:
        b["errors"].append(f"ontology/facts HTTP {st}")
    st, meta = _get_json_retry("/v1/dodo/worklog/meta")
    if st == 200 and isinstance(meta, dict):
        heads = []
        for d in meta.get("divisions") or []:
            code = str(d.get("code") or "")
            if code in ("worker", "ops"):
                continue  # 실행 워커·운영 관리자는 사람(본부장)이 아니므로 제외
            if d.get("head"):
                heads.append(d["head"])
        b["org_heads"] = sorted(set(heads))
        qa_emps = [e for e in (meta.get("employees") or [])
                   if "QA" in ((e.get("name") or "") + (e.get("role") or "")).upper()]
        b["qa_employees"] = [{"id": e.get("id"), "name": e.get("name"), "role": e.get("role"),
                              "division_code": e.get("division_code")} for e in qa_emps]
        b["meta"] = {"divisions": len(meta.get("divisions") or []), "employees": len(meta.get("employees") or [])}
    else:
        b["errors"].append(f"dodo/worklog/meta HTTP {st}")
    key = os.environ.get("PLATFORM_ADMIN_KEY", "").strip()
    st, wl = _get_json_retry("/v1/dodo/worklog?limit=40", headers={"X-Admin-Key": key} if key else None)
    if st == 200 and isinstance(wl, dict):
        today = now_local().strftime("%Y-%m-%d")
        recent, today_items = [], []
        for it in wl.get("items") or []:
            if it.get("is_test"):
                continue
            title = it.get("title") or ""
            if title.startswith("[상시 QA]"):
                continue  # QA 워커 자신의 기록은 기준에서 제외
            ts = str(it.get("updated_at") or it.get("created_at") or "")
            rec = {"trace_ref": it.get("trace_ref"), "title": title[:130], "updated_at": ts[:19],
                   "employee": (it.get("employee") or {}).get("name"), "division_code": it.get("division_code"),
                   "status": it.get("status"), "kind": it.get("kind"),
                   "platforms": detect_platforms(title + " " + str(it.get("how") or ""))}
            recent.append(rec)
            try:
                dt = datetime.fromisoformat(ts.replace("Z", "+00:00")).astimezone(TZ).strftime("%Y-%m-%d")
            except Exception:
                dt = ""
            if dt == today:
                today_items.append(rec)
        b["worklog"] = {"total": wl.get("total"), "recent_count": len(recent), "today_count": len(today_items),
                        "today": today_items[:12], "recent": recent[:12], "fetched_at": wl.get("time")}
    else:
        b["errors"].append(f"dodo/worklog HTTP {st}")
    return b


def check_urls_status(urls, timeout=15, workers=8):
    def one(u):
        try:
            req = urllib.request.Request(u, method="GET", headers={"User-Agent": "Mozilla/5.0 aidodo-qa-watcher/" + VERSION})
            with urllib.request.urlopen(req, timeout=timeout) as r:
                r.read(256)
                return u, r.status
        except urllib.error.HTTPError as e:
            return u, e.code
        except Exception:
            return u, 0
    res = {}
    with ThreadPoolExecutor(max_workers=workers) as ex:
        for u, st in ex.map(one, urls):
            res[u] = st
    return res


# ── 플랫폼 간 상호 연계·정합성 교차 검사 ─────────────────────────────────

XCHECK_PAGES = [
    ("aidodo", "https://aidodo.kr/?lang=ko"),
    ("job", "https://job.aidodo.kr/?lang=ko"),
    ("kamf", "https://kamf.aidodo.kr/?lang=ko"),
    ("pay", "https://pay.aidodo.kr/?lang=ko"),
    ("pro", "https://pro.aidodo.kr/?lang=ko"),
    ("trade", "https://trade.aidodo.kr/?lang=ko"),
    ("office", "https://aidodo.kr/office/"),
    ("cs", "https://cs.aidodo.kr/"),
]
P5_SLUGS = ["kamf", "pay", "pro", "job", "trade"]
XCHECK_EVAL = r"""() => ({
  text: (document.body ? document.body.innerText : '').replace(/\s+/g, ' ').slice(0, 60000),
  hosts: [...new Set([...document.querySelectorAll('a[href]')].map(a => { try { return new URL(a.href).hostname; } catch (e) { return ''; } }).filter(h => h && h.endsWith('aidodo.kr')))],
  anchors: [...new Set([...document.querySelectorAll('a[href]')].map(a => a.href).filter(h => h.startsWith('https://') && h.includes('aidodo.kr')))].slice(0, 160),
  payhub: (() => { const e = document.getElementById('payhub'); if (!e) return null; const r = e.getBoundingClientRect(); return { h: Math.round(r.height), t: (e.innerText || '').replace(/\s+/g, ' ').slice(0, 140) }; })(),
})"""


async def run_xcheck(holder, args, baseline):
    out = {"checks": [], "details": {}}
    checks, det = out["checks"], out["details"]
    browser, gen = await holder.ensure()
    ctx = await browser.new_context(viewport=VIEWPORTS["1440"], locale="ko-KR")
    page = await ctx.new_page()
    ev = PageEvents(page, "xcheck")
    pages = {}
    for key, url in XCHECK_PAGES:
        ev.clear()
        st, err = None, None
        try:
            r = await page.goto(url, wait_until="domcontentloaded", timeout=args.timeout_ms)
            st = r.status if r else None
            await page.wait_for_timeout(max(args.settle_ms, 2800))
            if key in ("aidodo", "job", "kamf"):
                ts = ((baseline.get("canonical") or {}).get("total_str") or "")
                if ts:
                    try:
                        await page.wait_for_function("(s)=>document.body && document.body.innerText.includes(s)", arg=ts, timeout=5000)
                    except Exception:
                        pass
                    await page.wait_for_timeout(250)
        except Exception as e:  # noqa: BLE001
            err = str(e)[:150]
        try:
            info = await page.evaluate(XCHECK_EVAL)
        except Exception as e:  # noqa: BLE001
            info = {"text": "", "hosts": [], "anchors": [], "payhub": None, "error": str(e)[:120]}
        pages[key] = {"status": st, "err": err, "console": ev.console[:4], "pageerrors": ev.page_errors[:3],
                      "bad5xx": ev.bad5xx[:3], **info}
    await ctx.close()
    # 페이지 자체 오류(교차 검사 페이지)
    page_errs = [f"{k}:{pages[k]['pageerrors'][:1] or pages[k]['bad5xx'][:1]}" for k in pages if pages[k]["pageerrors"] or pages[k]["bad5xx"] or not pages[k]["status"] or pages[k]["status"] >= 400]
    det["page_status"] = {k: pages[k]["status"] for k in pages}

    # 1) 기준 API
    bl_ok = not baseline.get("errors")
    c = baseline.get("canonical") or {}
    org = baseline.get("org") or {}
    wl = baseline.get("worklog") or {}
    checks.append(mk("xcheck:baseline", "[기준] 도도 광장 TRACE·정본 API 직접 조회", bl_ok,
                     "; ".join(baseline.get("errors") or []) if not bl_ok else
                     f"통합DB {c.get('total_str')} ({c.get('total_short')}) · {org.get('divisions')}본부+{org.get('expert_desks')}데스크 · {org.get('people', 276)}명 체제(의장 1 + AI 직원 {org.get('ai_staff', 275)} · 전문 영업 {org.get('new_sales', 39)}) · {org.get('countries', 50)}개국 · 판크 {org.get('panc_cards', 276)}장 · 오늘 TRACE {wl.get('today_count')}건 · 최근 {wl.get('recent_count')}건"))

    # 2) 통합 DB 수치 교차
    total = c.get("unified_total") or 0
    total_str, short = c.get("total_str") or "", c.get("total_short") or ""
    stores_str = f"{c.get('stores', 0):,}" if c.get("stores") else ""
    leads_str = f"{c.get('leads', 0):,}" if c.get("leads") else ""
    db_missing, db_conflicts = [], []
    if total:
        # KAMF 손님 첫 화면은 구글 지도 중심(Map-first) 개편으로 내부 DB 숫자판을 노출하지 않는 정본 — 숫자판 검증은 aidodo·job만
        expect = {"aidodo": [total_str, stores_str, leads_str, short], "job": [total_str, stores_str, leads_str, short]}
        def _nums(txt):
            out = []
            for m in re.finditer(r"\d{1,3}(?:,\d{3}){2,}", txt or ""):
                try:
                    out.append(int(m.group(0).replace(",", "")))
                except Exception:
                    pass
            return out
        def _close(txt, target):
            if not target:
                return True
            tol = max(500, int(target * 0.0015))
            return any(abs(n - target) <= tol for n in _nums(txt))
        for key in ("aidodo", "job"):
            txt = pages[key]["text"]
            if short and short not in txt and not _close(txt, total):
                db_missing.append(f"{key}:{short}")
            if stores_str and not _close(txt, c.get("stores") or 0) and stores_str not in txt:
                db_missing.append(f"{key}:{stores_str}")
            if leads_str and not _close(txt, c.get("leads") or 0) and leads_str not in txt:
                db_missing.append(f"{key}:{leads_str}")
        for key in ("aidodo", "job", "kamf"):
            txt = pages[key]["text"]
            for m in re.finditer(r"통합\s?DB\s*(?:정본|총합)?\s*[:=]?\s*(\d{1,3}(?:,\d{3}){2,})", txt):
                num = int(m.group(1).replace(",", ""))
                if abs(num - total) > 1000:
                    db_conflicts.append(f"{key}:{m.group(1)}")
            for m in re.finditer(r"(1\.\d{1,2})\s*억\+?", txt):
                if abs(float(m.group(1)) - total / 1e8) > 0.011:
                    db_conflicts.append(f"{key}:{m.group(0)}")
        det["db"] = {"canonical": {"total": total_str, "short": short, "stores": stores_str, "leads": leads_str},
                     "missing": db_missing, "conflicts": db_conflicts}
    checks.append(mk("xcheck:db_consistency", "[교차] 통합 DB 정본 수치 — aidodo·job 일치 (KAMF 지도 중심 첫 화면 숫자판 미노출)", not db_missing and not db_conflicts,
                     f"정본 {total_str}({short}) · 매장 {stores_str} · 리드 {leads_str}" + (f" | 누락: {', '.join(db_missing[:6])}" if db_missing else "") + (f" | 불일치: {', '.join(db_conflicts[:6])}" if db_conflicts else "") + " · KAMF 지도 중심 첫 화면은 내부 DB 숫자판 미노출 정본"))

    # 3) 조직 수치 교차 — 2026-12-22 정본 276명 체제(의장 1 + AI 직원 275 · 전문 영업 39 · 50개국 · 13+2 본부/데스크)
    divisions, desks = org.get("divisions"), org.get("expert_desks")
    people, ai_staff, new_sales, cards = org.get("people", 276), org.get("ai_staff", 275), org.get("new_sales", 39), org.get("panc_cards", 276)
    countries, reserve, total_cap = org.get("countries", 50), org.get("reserve", 24), org.get("total_capacity", 300)
    org_missing, org_stale = [], []
    if divisions and desks:
        aid, jobt, offt = pages["aidodo"]["text"], pages["job"]["text"], pages["office"]["text"]
        for label, txt, toks in (("aidodo", aid, [f"{people}명", f"AI 직원 {ai_staff}", f"전문 영업 {new_sales}", f"{countries}개국", "13+2 본부", "전문 데스크", f"{cards}/300"]),
                                 ("job", jobt, [f"{divisions}대 본부", f"전문 데스크 {desks}", f"{people}명", f"{countries}개국"]),
                                 ("office", offt, [f"판크 {cards}명 패밀리"] if cards else [])):
            for t in toks:
                if t not in txt:
                    org_missing.append(f"{label}:{t}")
            for bad in ("100명 체제", "AI 직원 99", "65석", "63명", "61명"):
                if bad in txt:
                    org_stale.append(f"{label}:{bad}")
        for h in baseline.get("org_heads") or []:
            if h and h not in aid:
                org_missing.append(f"aidodo:{h}")
        for q in baseline.get("qa_employees") or []:
            if q.get("name") and q["name"] not in aid:
                org_missing.append(f"aidodo:{q['name']}")
        det["org"] = {"canonical": {"divisions": divisions, "expert_desks": desks, "people": people, "ai_staff": ai_staff,
                                     "new_sales": new_sales, "panc_cards": cards, "countries": countries,
                                     "reserve": reserve, "total_capacity": total_cap, "heads": baseline.get("org_heads")},
                      "missing": org_missing, "stale": org_stale}
    checks.append(mk("xcheck:org_consistency", "[교차] 조직 정본 수치 — aidodo·job·office 276명 체제(의장 1 + AI 직원 275 · 전문 영업 39 · 50개국 · 13+2) 일치",
                     divisions is not None and not org_missing and not org_stale,
                     f"정본 {divisions}본부+{desks}데스크 · {people}명 체제(의장 1 + AI 직원 {ai_staff} · 전문 영업 {new_sales}) · {countries}개국 · 판크 {cards}명 패밀리 · 여유 {reserve}/총 {total_cap}"
                     + (f" | 누락: {', '.join(org_missing[:8])}" if org_missing else "")
                     + (f" | 구 표기: {', '.join(org_stale[:6])}" if org_stale else "")))

    # 4) 오늘 TRACE 기준 대조
    today = wl.get("today") or []
    mapped = set()
    for t in today:
        for slug in t.get("platforms") or []:
            if slug in SITE_BY_SLUG:
                mapped.add(SITE_BY_SLUG[slug]["host"])
    live = await asyncio.to_thread(check_urls_status, [f"https://{h}/" for h in sorted(mapped)]) if mapped else {}
    dead_hosts = [u for u, s in live.items() if s != 200]
    trace_missing = []
    aid = pages["aidodo"]["text"]
    known_names = [n for n in (baseline.get("org_heads") or [])] + [q.get("name") for q in (baseline.get("qa_employees") or [])]
    for t in today:
        txt = t.get("title") or ""
        for m in re.finditer(r"제?\d+본부", txt):
            tok = m.group(0)
            tok = tok if tok.startswith("제") else "제" + tok
            if tok not in aid:
                trace_missing.append(f"{t['trace_ref']}:{tok}")
        for name in known_names:
            if name and name in txt and name not in aid:
                trace_missing.append(f"{t['trace_ref']}:{name}")
    det["trace_recent"] = {"today_count": wl.get("today_count", len(today)), "items": today, "mapped_hosts": sorted(mapped),
                           "dead_hosts": dead_hosts, "missing_tokens": trace_missing}
    trace_detail = f"오늘 TRACE {wl.get('today_count', len(today))}건(상위 {len(today)}건 대조)"
    if today:
        trace_detail += ": " + ", ".join(f"{t['trace_ref']}({t.get('division_code') or t.get('employee') or '-'})→{','.join(t.get('platforms') or []) or '-'}" for t in today[:5])
    if dead_hosts:
        trace_detail += f" | 접속불가: {dead_hosts}"
    if trace_missing:
        trace_detail += f" | 미반영: {trace_missing[:6]}"
    checks.append(mk("xcheck:trace_recent", "[TRACE 기준] 오늘 올라온 TRACE 대상 플랫폼·조직 변경 라이브 반영", not dead_hosts and not trace_missing, trace_detail))

    # 5) 상호 연계 링크
    host_to_slug = {s["host"]: s["slug"] for s in SITES}
    matrix, missing_pairs = {}, []
    for a in P5_SLUGS:
        hosts = set(pages[a].get("hosts") or [])
        row = {}
        for b in P5_SLUGS:
            if a == b:
                row[b] = True
                continue
            ok = SITE_BY_SLUG[b]["host"] in hosts
            row[b] = ok
            if not ok:
                missing_pairs.append(f"{a}→{b}")
        matrix[a] = row
    hub_hosts = set(pages["aidodo"].get("hosts") or [])
    missing_hub = [s["slug"] for s in SITES if s["slug"] != "aidodo" and s["host"] not in hub_hosts]
    missing_login = [a for a in P5_SLUGS if not any(u.startswith("https://cloud.aidodo.kr/account") for u in (pages[a].get("anchors") or []))]
    urls = sorted(set(u.split("#")[0] for slug in P5_SLUGS for u in (pages[slug].get("anchors") or [])))
    statuses = await asyncio.to_thread(check_urls_status, urls[:120]) if urls else {}
    dead_links = [f"{u} ({s})" for u, s in statuses.items() if s != 200]
    det["cross_matrix"] = matrix
    det["missing_pairs"] = missing_pairs
    det["missing_hub"] = missing_hub
    det["missing_login"] = missing_login
    det["dead_links"] = dead_links
    det["checked_link_count"] = len(urls[:120])
    detail = ""
    if missing_pairs:
        detail += "누락 상호링크: " + ", ".join(missing_pairs)
    if missing_hub:
        detail += (" | " if detail else "") + "aidodo 허브에 링크 없음: " + ", ".join(missing_hub)
    if missing_login:
        detail += (" | " if detail else "") + "로그인 링크 누락: " + ", ".join(missing_login)
    if dead_links:
        detail += (" | " if detail else "") + f"죽은 링크 {len(dead_links)}: " + "; ".join(dead_links[:4])
    if not detail:
        detail = f"5개 플랫폼 상호 링크 완비 · 링크 {len(urls[:120])}개 전부 200"
    checks.append(mk("xcheck:cross_links", "[연계] kamf↔pay↔pro↔job↔trade·허브 상호 링크 및 링크 대상 200", not missing_pairs and not missing_hub and not dead_links and not missing_login, detail))

    # 6) payhub
    ph = pages["pay"].get("payhub")
    hub_refs = sum(1 for slug in list(P5_SLUGS) + ["aidodo"] if any("pay.aidodo.kr" in u and "#payhub" in u for u in (pages[slug].get("anchors") or [])))
    ph_ok = bool(ph and ph.get("h", 0) > 100 and ("PAY HUB" in ph.get("t", "").upper() or "payhub" in ph.get("t", "").lower()) and hub_refs >= 1)
    det["payhub"] = {"section": ph, "linked_from": hub_refs}
    checks.append(mk("xcheck:payhub", "[연계] pay.aidodo.kr/#payhub 섹션·타 플랫폼에서의 링크", ph_ok,
                     f"section_h={ph.get('h') if ph else None} text={(ph.get('t', '')[:50] if ph else None)!r} 링크 참조 플랫폼 {hub_refs}곳"))

    # 7) 계정 로그인 링크 (?site=13)
    acc_urls = [f"https://cloud.aidodo.kr/account/?site={s['slug']}" for s in SITES]
    acc_status = await asyncio.to_thread(check_urls_status, acc_urls)
    acc_bad = [f"{u.split('site=')[1]}({s})" for u, s in acc_status.items() if s != 200]
    det["account_sites"] = {"bad": acc_bad, "count": len(acc_urls)}
    checks.append(mk("xcheck:account_sites", "[연계] cloud.aidodo.kr/account/?site=<13개> 로그인 링크 200", not acc_bad,
                     f"13개 사이트 로그인 URL" + (f" | 실패: {acc_bad}" if acc_bad else " 전부 200")))

    # 8) office · cs
    offt, cst = pages["office"]["text"], pages["cs"]["text"]
    oc_ok = bool(pages["office"]["status"] == 200 and ("도도 광장" in offt or "DODO" in offt) and pages["cs"]["status"] == 200 and "도리" in cst)
    checks.append(mk("xcheck:office_cs", "[연계] aidodo.kr/office/ 도도 광장 · cs.aidodo.kr 도리 정상", oc_ok,
                     f"office={pages['office']['status']} cs={pages['cs']['status']} office_len={len(offt)} cs_len={len(cst)}"))
    missing_cs = [a for a in P5_SLUGS if "cs.aidodo.kr" not in set(pages[a].get("hosts") or [])]
    checks.append(mk("xcheck:cs_link", "[연계] 5개 플랫폼에서 cs.aidodo.kr 링크", not missing_cs,
                     ("누락: " + ", ".join(missing_cs)) if missing_cs else "5개 플랫폼 모두 cs.aidodo.kr 링크 있음", warn=True))
    if page_errs:
        checks.append(mk("xcheck:page_errors", "[연계] 교차 검사 대상 페이지 오류 0", False, "; ".join(page_errs[:4])))
    else:
        checks.append(mk("xcheck:page_errors", "[연계] 교차 검사 대상 페이지 오류 0", True, "8개 페이지 예외·5xx 0"))
    return out


# ── 예외·의외 상황(엣지 케이스) 체크 ──────────────────────────────────────

async def _edge_tampered(holder, args):
    checks = []
    try:
        browser, gen = await holder.ensure()
        ctx = await browser.new_context(viewport=VIEWPORTS["1440"], locale="ko-KR")
        await ctx.add_cookies([{"name": "aidodo_sid", "value": "tampered-invalid-token-0000", "domain": ".aidodo.kr", "path": "/"}])
        await ctx.add_init_script("try{localStorage.setItem('aidodo.sso.session',JSON.stringify({access_token:'eyJ.invalid.token',refresh_token:'bad',expires_at:Date.now()-86400000,user:{id:'x',email:'tampered@example.com'}}));localStorage.setItem('aidodo.active.role','owner');}catch(e){}")
        page = await ctx.new_page()
        ev = PageEvents(page, "edge:tamper")

        async def visit(url, wait=3000):
            ev.clear(); st, err = None, None
            try:
                r = await page.goto(url, wait_until="domcontentloaded", timeout=args.timeout_ms)
                st = r.status if r else None
                await page.wait_for_timeout(wait)
            except Exception as e:  # noqa: BLE001
                err = str(e)[:150]
            real_console = [c for c in ev.console if not re.search(r"Failed to load resource.*(400|401|403|429)", c)]
            try:
                info = await page.evaluate("""()=>({url:location.href,len:(document.body?document.body.innerText:'').length,
                  loginForm:(()=>{const e=document.getElementById('loginEmail'); if(!e) return false; const r=e.getBoundingClientRect(); return r.width>0&&r.height>0;})(),
                  gate:(()=>{const e=document.getElementById('reviewGate'); return !!e && !e.hidden && e.getBoundingClientRect().height>0;})(),
                  authState:(document.getElementById('authStrip')||{}).getAttribute?document.getElementById('authStrip').getAttribute('data-state'):null,
                  owners:['계산대 QR','자동 CRM'].filter(w=>(document.body?document.body.innerText:'').includes(w)),
                  viewOwner:(()=>{const e=document.getElementById('view-owner'); return !!e && !e.hidden && getComputedStyle(e).display!=='none' && e.getBoundingClientRect().height>0;})()})""")
            except Exception as e:  # noqa: BLE001
                # 리다이렉트·리렌더 중 evaluate 실패 → 로드 상태를 기다렸다 다시 읽는다(최대 3회)
                info = {"error": str(e)[:120]}
                for _try in range(3):
                    try:
                        await page.wait_for_timeout(900 + _try * 500)
                        try:
                            await page.wait_for_load_state("domcontentloaded", timeout=6000)
                        except Exception:
                            pass
                        info = await page.evaluate("""()=>({url:location.href,len:(document.body?document.body.innerText:'').length,
  loginForm:(()=>{const e=document.getElementById('loginEmail'); if(!e) return false; const r=e.getBoundingClientRect(); return r.width>0&&r.height>0;})(),
  gate:(()=>{const e=document.getElementById('reviewGate'); return !!e && !e.hidden && e.getBoundingClientRect().height>0;})(),
  authState:(document.getElementById('authStrip')||{}).getAttribute?document.getElementById('authStrip').getAttribute('data-state'):null,
  owners:['계산대 QR','자동 CRM'].filter(w=>(document.body?document.body.innerText:'').includes(w)),
  viewOwner:(()=>{const e=document.getElementById('view-owner'); return !!e && !e.hidden && getComputedStyle(e).display!=='none' && e.getBoundingClientRect().height>0;})()})""")
                        break
                    except Exception as e2:  # noqa: BLE001
                        info = {"error": str(e2)[:120]}
            if isinstance(info, dict) and info.get("len") is not None and info.get("len", 0) < 150 and "url" in info:
                try:
                    await page.wait_for_timeout(900)
                    info2 = await page.evaluate("""()=>({url:location.href,len:(document.body?document.body.innerText:'').length,
                      loginForm:(()=>{const e=document.getElementById('loginEmail'); if(!e) return false; const r=e.getBoundingClientRect(); return r.width>0&&r.height>0;})(),
                      gate:(()=>{const e=document.getElementById('reviewGate'); return !!e && !e.hidden && e.getBoundingClientRect().height>0;})(),
                      authState:(document.getElementById('authStrip')||{}).getAttribute?document.getElementById('authStrip').getAttribute('data-state'):null,
                      owners:['계산대 QR','자동 CRM'].filter(w=>(document.body?document.body.innerText:'').includes(w)),
                      viewOwner:(()=>{const e=document.getElementById('view-owner'); return !!e && !e.hidden && getComputedStyle(e).display!=='none' && e.getBoundingClientRect().height>0;})()})""")
                    if info2.get("len", 0) > info.get("len", 0):
                        info = info2
                except Exception:
                    pass
            return st, err, real_console[:3], ev.page_errors[:3], ev.bad5xx[:3], info, len(ev.console)

        st, err, ce, pe, b5, info, c4 = await visit("https://cloud.aidodo.kr/account/?site=kamf")
        ok = bool(st and st < 400 and not err and not ce and not pe and not b5 and info.get("len", 0) > 150 and info.get("loginForm"))
        checks.append(mk("edge:tampered_account", "[엣지:깨진 세션] cloud 계정페이지 → 무한 로딩 없이 로그인 폼 복귀", ok,
                         f"status={st} loginForm={info.get('loginForm')} len={info.get('len')} tol4xx={c4} pageerr={pe[:1]} 5xx={b5[:1]} err={err}"))
        st, err, ce, pe, b5, info, c4 = await visit("https://kamf.aidodo.kr/?mode=owner")
        ok = bool(st and st < 400 and not err and not ce and not pe and not b5 and not info.get("owners") and not info.get("viewOwner") and info.get("len", 0) > 150)
        checks.append(mk("edge:tampered_kamf_owner", "[엣지:깨진 세션] kamf ?mode=owner → 사장님 화면 비노출·로그인 유도", ok,
                         f"st={st} err={err} url={info.get('url', '')[:90]} viewOwner={info.get('viewOwner')} owners={info.get('owners')} len={info.get('len')} pageerr={pe[:1]} console={ce[:1]} 5xx={b5[:1]}"))
        st, err, ce, pe, b5, info, c4 = await visit("https://kamf.aidodo.kr/my/")
        ok = bool(st and st < 400 and not err and not ce and not pe and not b5 and info.get("len", 0) > 150 and not info.get("owners"))
        checks.append(mk("edge:tampered_kamf_my", "[엣지:깨진 세션] kamf /my/ → 사장님 메뉴 없이 손님 안내", ok,
                         f"st={st} err={err} len={info.get('len')} owners={info.get('owners')} pageerr={pe[:1]} console={ce[:1]} 5xx={b5[:1]}"))
        st, err, ce, pe, b5, info, c4 = await visit("https://job.aidodo.kr/")
        ok = bool(st and st < 400 and not err and not ce and not pe and not b5 and info.get("len", 0) > 150 and (info.get("gate") or info.get("authState") == "guest"))
        checks.append(mk("edge:tampered_job", "[엣지:깨진 세션] job → 게스트 게이트로 안전 복귀", ok,
                         f"gate={info.get('gate')} authState={info.get('authState')} len={info.get('len')} pageerr={pe[:1]}"))
        await ctx.close()
    except Exception as e:  # noqa: BLE001
        checks.append(mk("edge:tampered_error", "[엣지:깨진 세션] 실행", False, f"{type(e).__name__}: {str(e)[:130]}"))
    return checks


async def _edge_params(holder, args):
    checks = []
    try:
        browser, gen = await holder.ensure()
        ctx = await browser.new_context(viewport=VIEWPORTS["1440"], locale="ko-KR")
        page = await ctx.new_page()
        ev = PageEvents(page, "edge:params")
        invalid = [
            ("aidodo_lang_xx", "https://aidodo.kr/?lang=xx", True),
            ("kamf_bad_params", "https://kamf.aidodo.kr/?lang=xx&qr=invalid&store=notfound", True),
            ("job_bad_params", "https://job.aidodo.kr/?lang=xx&site=unknown", True),
            ("cloud_lang_xx", "https://cloud.aidodo.kr/?lang=xx", True),
            ("showcase_bad_params", "https://showcase.aidodo.kr/?lang=xx&qr=invalid", True),
            ("trade_bad_params", "https://trade.aidodo.kr/?lang=xx&site=unknown", True),
            ("pay_bad_params", "https://pay.aidodo.kr/?site=unknown&qr=invalid", False),
            ("kamf_owner_bad_store", "https://kamf.aidodo.kr/?mode=owner&store=notfound", False),
        ]
        for name, url, lang_fb in invalid:
            ev.clear(); st, err = None, None
            try:
                r = await page.goto(url, wait_until="domcontentloaded", timeout=args.timeout_ms)
                st = r.status if r else None
                await page.wait_for_timeout(2400)
            except Exception as e:  # noqa: BLE001
                err = str(e)[:150]
            try:
                info = await page.evaluate("""()=>({len:(document.body?document.body.innerText:'').length, lang:(document.documentElement.lang||'').toLowerCase(), url:location.href,
                  owners:['계산대 QR','자동 CRM'].filter(w=>(document.body?document.body.innerText:'').includes(w)),
                  viewOwner:(()=>{const e=document.getElementById('view-owner'); return !!e && !e.hidden && e.getBoundingClientRect().height>0;})()})""")
            except Exception as e:  # noqa: BLE001
                info = {"len": 0, "lang": "", "url": "", "owners": [], "viewOwner": False, "err": str(e)[:100]}
            valid_lang = (not lang_fb) or any((info.get("lang") or "").startswith(x) for x in ("ko", "en", "vi", "ja", "zh"))
            ok = bool(st and st < 400 and not err and not ev.page_errors and not ev.bad5xx and info.get("len", 0) > 60 and valid_lang)
            if name == "kamf_owner_bad_store":
                ok = ok and not info.get("owners") and not info.get("viewOwner")
            checks.append(mk(f"edge:params:{name}", f"[엣지:잘못된 파라미터] {name} → 오류 없이 안전 표시", ok,
                             f"status={st} len={info.get('len')} lang={info.get('lang')} url={info.get('url', '')[:70]} pageerr={ev.page_errors[:1]} 5xx={ev.bad5xx[:1]} console={ev.console[:2]} err={err}"))
        await ctx.close()
    except Exception as e:  # noqa: BLE001
        checks.append(mk("edge:params_error", "[엣지:잘못된 파라미터] 실행", False, f"{type(e).__name__}: {str(e)[:130]}"))
    return checks


async def _edge_loginform(holder, args):
    checks = []
    try:
        browser, gen = await holder.ensure()
        ctx = await browser.new_context(viewport=VIEWPORTS["1440"], locale="ko-KR")
        page = await ctx.new_page()
        ev = PageEvents(page, "edge:loginform")
        await page.goto("https://cloud.aidodo.kr/account/?site=kamf", wait_until="domcontentloaded", timeout=args.timeout_ms)
        await page.wait_for_selector("#loginEmail", timeout=15000)
        await page.wait_for_timeout(1200)

        async def norm(val):
            await page.fill("#loginEmail", val)
            await page.locator("#loginEmail").blur()
            await page.wait_for_timeout(250)
            return await page.input_value("#loginEmail")

        v1 = await norm("a@b.kra@b.kr")
        checks.append(mk("edge:login_dup_email", "[엣지:로그인 폼] 중복 붙여넣기 이메일(a@b.kra@b.kr) 정규화", v1 == "a@b.kr", f"결과값={v1!r}"))
        v2 = await norm("qa-kamf-owner-1219@aidodo.krqa-kamf-owner-1219@aidodo.kr")
        checks.append(mk("edge:login_dup_real", "[엣지:로그인 폼] 실제 이메일 2회 중복 입력 정규화", v2 == "qa-kamf-owner-1219@aidodo.kr", f"결과값={v2!r}"))
        v3 = await norm("  qa-kamf-owner-1219@aidodo.kr \u200b ")
        checks.append(mk("edge:login_spaces", "[엣지:로그인 폼] 공백·제로폭 문자 제거", v3 == "qa-kamf-owner-1219@aidodo.kr", f"결과값={v3!r}"))
        ev.clear()
        await page.fill("#loginEmail", "")
        await page.fill("#loginPassword", "")
        await page.click("#loginSubmit")
        await page.wait_for_timeout(900)
        d = await page.evaluate("()=>({url:location.href, alert:((document.getElementById('alertBox')||{}).innerText||'').trim()})")
        ok = bool(d["alert"] and "cloud.aidodo.kr/account" in d["url"] and not ev.page_errors and not ev.console)
        checks.append(mk("edge:login_empty_submit", "[엣지:로그인 폼] 빈 값 제출 → 안내 문구·이동 없음", ok,
                         f"alert={d['alert'][:60]!r} url={d['url'][:60]} pageerr={ev.page_errors[:1]}"))
        ev.clear()
        await page.fill("#loginEmail", "not-an-email")
        await page.fill("#loginPassword", "")
        await page.click("#loginSubmit")
        await page.wait_for_timeout(800)
        d2 = await page.evaluate("()=>({alert:((document.getElementById('alertBox')||{}).innerText||'').trim(), valid:document.getElementById('loginEmail').checkValidity()})")
        ok = bool(d2["alert"] and not ev.page_errors and not ev.console)
        checks.append(mk("edge:login_invalid_email", "[엣지:로그인 폼] 잘못된 이메일 제출 → 안내 문구", ok, f"alert={d2['alert'][:60]!r} valid={d2['valid']}"))
        await ctx.close()
    except Exception as e:  # noqa: BLE001
        checks.append(mk("edge:login_error", "[엣지:로그인 폼] 실행", False, f"{type(e).__name__}: {str(e)[:130]}"))
    return checks


async def _edge_langchain(holder, args):
    checks = []
    for lg in ("en", "vi", "ja", "zh"):
        try:
            browser, gen = await holder.ensure()
            ctx = await browser.new_context(viewport=VIEWPORTS["1440"], locale="ko-KR")
            page = await ctx.new_page()
            ev = PageEvents(page, f"edge:lang:{lg}")
            await page.goto(f"https://job.aidodo.kr/?lang={lg}", wait_until="domcontentloaded", timeout=args.timeout_ms)
            await page.wait_for_timeout(2100)
            hrefs = await page.evaluate("()=>[...document.querySelectorAll('a[href*=\"kamf.aidodo.kr\"]')].map(a=>a.href)")
            href = next((h for h in hrefs if f"lang={lg}" in h), None)
            if href:
                await page.goto(href, wait_until="domcontentloaded", timeout=args.timeout_ms)
                await page.wait_for_timeout(2100)
                hl1 = (await page.evaluate("()=>document.documentElement.lang||''")).lower()
                await page.reload(wait_until="domcontentloaded")
                await page.wait_for_timeout(1900)
                hl2 = (await page.evaluate("()=>document.documentElement.lang||''")).lower()
                ok = bool(hl1.startswith(lg) and hl2.startswith(lg) and not ev.page_errors and not ev.bad5xx)
                detail = f"link={href[:70]} lang={hl1} → 재로딩 후 {hl2} pageerr={ev.page_errors[:2]} console={ev.console[:2]}"
            else:
                ok = False
                detail = f"job→kamf 링크에 lang={lg} 미승계 hrefs={hrefs[:2]}"
            checks.append(mk(f"edge:langchain:{lg}", f"[엣지:언어 연계] job {lg} → kamf 링크 이동 → 새로고침 승계", ok, detail))
            await ctx.close()
        except Exception as e:  # noqa: BLE001
            checks.append(mk(f"edge:langchain:{lg}", f"[엣지:언어 연계] job {lg} → kamf", False, f"{type(e).__name__}: {str(e)[:120]}"))
    try:
        browser, gen = await holder.ensure()
        ctx = await browser.new_context(viewport=VIEWPORTS["1440"], locale="ko-KR")
        page = await ctx.new_page()
        await page.goto("https://aidodo.kr/?lang=en", wait_until="domcontentloaded", timeout=args.timeout_ms)
        await page.wait_for_timeout(2100)
        fam = await page.evaluate("()=>[...new Set([...document.querySelectorAll('a[href]')].map(a=>a.href).filter(h=>/(kamf|pay|pro|trade|job|cloud|b2b|bpo|axc|geo|showcase|cs)\\.aidodo\\.kr/.test(h)))]")
        with_lang = [h for h in fam if "lang=en" in h]
        ok = bool(fam and len(with_lang) == len(fam))
        checks.append(mk("edge:langchain:hub_links", "[엣지:언어 연계] aidodo.kr 허브(?lang=en)의 타 플랫폼 링크 언어 승계", ok,
                         f"플랫폼 링크 {len(fam)}개 중 lang 승계 {len(with_lang)}개" + ("" if ok else f" 예: {fam[:2]}")))
        await ctx.close()
    except Exception as e:  # noqa: BLE001
        checks.append(mk("edge:langchain:hub_links", "[엣지:언어 연계] aidodo 허브", False, f"{type(e).__name__}: {str(e)[:120]}"))
    return checks


async def _edge_outage(holder, args):
    checks = []
    for mode in ("503", "abort"):
        for host in ("job.aidodo.kr", "aidodo.kr", "kamf.aidodo.kr"):
            try:
                browser, gen = await holder.ensure()
                ctx = await browser.new_context(viewport=VIEWPORTS["1440"], locale="ko-KR")
                page = await ctx.new_page()
                ev = PageEvents(page, f"edge:outage:{mode}")

                async def handler(route, request, mode=mode):
                    if mode == "503":
                        await route.fulfill(status=503, content_type="application/json", body='{"ok":false,"error":"qa_simulated_503"}')
                    else:
                        await route.abort("timedout")

                await page.route("https://api.aidodo.kr/**", handler)
                url = f"https://{host}/?lang=ko" if host != "aidodo.kr" else f"https://{host}/"
                try:
                    await page.goto(url, wait_until="domcontentloaded", timeout=args.timeout_ms)
                    await page.wait_for_timeout(3800)
                except Exception:
                    pass
                try:
                    d = await page.evaluate("""()=>{const t=(document.body?document.body.innerText:'').replace(/\\s+/g,' ');return {len:t.length,
                      notice:['불러오지 못','불러올 수','다시 시도','잠시 후','실패','문제가','연결할 수','확인할 수 없','응답이 없'].filter(w=>t.includes(w)),
                      loading:['불러오는 중','불러오는중','로딩 중','Loading…','Loading...'].filter(w=>t.includes(w))}}""")
                except Exception as e:  # noqa: BLE001
                    d = {"len": 0, "notice": [], "loading": [str(e)[:80]]}
                ok = bool(d["len"] > 200 and d["notice"] and not d["loading"] and not ev.page_errors)
                checks.append(mk(f"edge:outage:{mode}:{host.split('.')[0]}", f"[엣지:API 장애 {mode}] {host} → 안내 문구·무한 로딩 없음", ok,
                                 f"len={d['len']} notice={d['notice'][:3]} loading={d['loading']} pageerr={ev.page_errors[:1]}"))
                await ctx.close()
            except Exception as e:  # noqa: BLE001
                checks.append(mk(f"edge:outage:{mode}:{host.split('.')[0]}", f"[엣지:API 장애 {mode}] {host}", False, f"{type(e).__name__}: {str(e)[:120]}"))
    return checks


async def run_edge_checks(holder, args):
    """5개 엣지 그룹을 병렬로 실행하고 하나의 체크 목록으로 합친다."""
    groups = [("tampered", _edge_tampered), ("params", _edge_params), ("loginform", _edge_loginform),
              ("langchain", _edge_langchain), ("outage", _edge_outage)]
    results = await asyncio.gather(*[fn(holder, args) for _, fn in groups], return_exceptions=True)
    checks = []
    for (name, _), r in zip(groups, results):
        if isinstance(r, Exception):
            checks.append(mk(f"edge:{name}_error", f"[엣지:{name}] 실행", False, f"{type(r).__name__}: {str(r)[:130]}"))
        else:
            checks.extend(r)
    return {"checks": checks, "details": {}}


# ── 메인 ─────────────────────────────────────────────────────────────────

def parse_args():
    ap = argparse.ArgumentParser(description="AIDODO 상시 로그인·비로그인 QA 워커")
    ap.add_argument("--states", default="guest,owner,worker")
    ap.add_argument("--sites", default=",".join(s["slug"] for s in SITES))
    ap.add_argument("--viewports", default="1440,390")
    ap.add_argument("--skip-langs", action="store_true")
    ap.add_argument("--only-langs", action="store_true")
    ap.add_argument("--skip-xcheck", action="store_true")
    ap.add_argument("--skip-edge", action="store_true")
    ap.add_argument("--only-xcheck", action="store_true")
    ap.add_argument("--only-edge", action="store_true")
    ap.add_argument("--extra-concurrency", type=int, default=3)
    ap.add_argument("--report", choices=["never", "auto", "always", "fail"], default="never")
    ap.add_argument("--test", action="store_true", help="보고를 is_test=true 로 기록(도도 광장 기본 목록 비노출)")
    ap.add_argument("--no-state-update", action="store_true")
    ap.add_argument("--out", default=DEFAULT_OUT)
    ap.add_argument("--settle-ms", type=int, default=2200)
    ap.add_argument("--lang-settle-ms", type=int, default=2000)
    ap.add_argument("--timeout-ms", type=int, default=45000)
    ap.add_argument("--concurrency", type=int, default=4)
    ap.add_argument("--lang-concurrency", type=int, default=2)
    ap.add_argument("--sweep-clicks", type=int, default=8, help="페이지당 실제 클릭하는 비파괴 컨트롤 최대 수(버튼 스윕)")
    ap.add_argument("--no-sweep", action="store_true", help="버튼 전수 스윕(실제 클릭) 건너뛰기")
    ap.add_argument("--skip-flows", action="store_true", help="교차 연동 플로우·SSO 흐름 건너뛰기(빠른 부분 검증용)")
    ap.add_argument("--quiet", action="store_true")
    return ap.parse_args()


async def amain(args):
    started = time.time()
    states = [x.strip() for x in args.states.split(",") if x.strip()]
    sites_sel = [x.strip() for x in args.sites.split(",") if x.strip()]
    sites = [SITE_BY_SLUG[s] for s in sites_sel if s in SITE_BY_SLUG]
    vps = [x.strip() for x in args.viewports.split(",") if x.strip() in VIEWPORTS]
    if not sites:
        raise SystemExit("no valid sites")
    os.makedirs(args.out, exist_ok=True)
    runs_dir = os.path.join(args.out, "runs"); os.makedirs(runs_dir, exist_ok=True)
    stamp = now_local().strftime("%Y%m%d-%H%M%S")
    shot_dir = os.path.join(args.out, "shots", stamp)
    shot_counter = []
    base_results, lang_results, login_infos = [], [], {}
    api_job = None
    xcheck_res, edge_res, flows_res, sso_res = None, None, None, None
    t0_local = now_local()
    # ── 실행 맨 먼저: 도도 광장 TRACE·정본 API 직접 조회 → 비교 기준 ──
    baseline = await asyncio.to_thread(fetch_baseline)
    if not args.quiet:
        bc, bo, bw = (baseline.get("canonical") or {}), (baseline.get("org") or {}), (baseline.get("worklog") or {})
        print(f"[baseline] DB {bc.get('total_str')} · {bo.get('divisions')}본부+{bo.get('expert_desks')}데스크 · {bo.get('people', 276)}명 체제(의장 1 + AI 직원 {bo.get('ai_staff', 275)} · 전문 영업 {bo.get('new_sales', 39)}) · {bo.get('countries', 50)}개국 · 판크 {bo.get('panc_cards', 276)}명 패밀리 · 오늘 TRACE {bw.get('today_count')}건 · errors={baseline.get('errors')}", flush=True)
    run_base_phase = not (args.only_langs or args.only_xcheck or args.only_edge)
    run_lang_phase = (not args.skip_langs) and not (args.only_xcheck or args.only_edge)
    want_x = (not args.skip_xcheck) and (not args.only_edge) and (not args.only_langs)
    want_e = (not args.skip_edge) and (not args.only_xcheck) and (not args.only_langs)
    spec_ctx = {
        "canonical": baseline.get("canonical") or {},
        "org": baseline.get("org") or {},
        "email_by_state": {"owner": ACCOUNTS["owner"]["email"], "worker": ACCOUNTS["worker"]["email"]},
    }
    timings = {}

    async with async_playwright() as p:
        holder = BrowserHolder(p, args)
        storages = {}
        api_cookies = {"guest": ""}
        sso_checks_all = []
        if run_base_phase:
            t_login = time.time()
            browser, _ = await holder.ensure()
            for st in states:
                if st == "guest":
                    storages["guest"] = None
                    continue
                storage, info = await login_storage(browser, st, args.timeout_ms)
                api_cookies[st] = info.pop("_sid_value", "")
                login_infos[st] = info
                storages[st] = storage
                if not args.quiet:
                    print(f"[login] {st}: ok={info['ok']} {info['detail']} sid={info.get('sid')}", flush=True)
            if "job" in sites_sel:
                api_job = check_job_review_api()
                if not args.quiet:
                    print(f"[api] job review block: {api_job}", flush=True)
            timings["login"] = round(time.time() - t_login, 1)

            q = asyncio.Queue()
            for st in states:
                for vp in vps:
                    for site in sites:
                        q.put_nowait((st, vp, site))
            n_workers = max(1, args.concurrency)

            async def _base_phase():
                await asyncio.gather(*[base_worker(holder, i, q, storages, args, shot_dir, shot_counter, base_results,
                                                   len(states) * len(vps) * len(sites), spec_ctx=spec_ctx)
                                       for i in range(n_workers)])

            if not args.quiet:
                print(f"[base] {q.qsize()} tasks (workers {n_workers})", flush=True)
            t_p1 = time.time()
            res_p1 = await asyncio.gather(_base_phase(), return_exceptions=True)
            timings["phase1_base"] = round(time.time() - t_p1, 1)
            if not args.quiet:
                print(f"[phase1] base {len(base_results)} results ({timings['phase1_base']}s)", flush=True)

        # ── 2단계: 다국어 + 교차 + 엣지 병렬 ──
        async def _lang_phase():
            ql = asyncio.Queue()
            for site in sites:
                ql.put_nowait(site)
            await asyncio.gather(*[lang_worker(holder, i, ql, args, lang_results, len(sites))
                                   for i in range(max(1, args.lang_concurrency))])

        async def _extra_phase():
            nonlocal xcheck_res, edge_res
            sem_extra = asyncio.Semaphore(max(1, args.extra_concurrency))

            async def _run_x():
                async with sem_extra:
                    return await run_xcheck(holder, args, baseline)

            async def _run_e():
                async with sem_extra:
                    return await run_edge_checks(holder, args)

            pairs = []
            if want_x:
                pairs.append(("xcheck", _run_x()))
            if want_e:
                pairs.append(("edge", _run_e()))
            if not pairs:
                return
            results = await asyncio.gather(*[c for _, c in pairs], return_exceptions=True)
            for (k, _), r in zip(pairs, results):
                if isinstance(r, Exception):
                    r = {"checks": [mk(f"{k}:error", f"[{k}] 실행", False, f"{type(r).__name__}: {r}"[:200])], "details": {}}
                if k == "xcheck":
                    xcheck_res = r
                else:
                    edge_res = r
                if not args.quiet:
                    print(f"[{k}] " + " ".join(c["status"] for c in r["checks"]), flush=True)

        p2_tasks = []
        if run_lang_phase:
            if not args.quiet:
                print(f"[lang] {len(sites)} sites (workers {args.lang_concurrency}) · xcheck·edge 병렬", flush=True)
            p2_tasks.append(_lang_phase())
        if (want_x or want_e) and not args.only_langs:
            p2_tasks.append(_extra_phase())
        if p2_tasks:
            t_p2 = time.time()
            await asyncio.gather(*p2_tasks, return_exceptions=True)
            timings["phase2_lang_extra"] = round(time.time() - t_p2, 1)
        # ── 3단계: 교차 연동 플로우 + SSO 흐름(로그인 next 복귀·로그아웃 전파·계정 보안) ──
        if run_base_phase and not args.skip_flows:
            t_p3 = time.time()
            if not args.quiet:
                print("[phase3] flows · SSO 흐름 시작", flush=True)
            res_p3 = await asyncio.gather(qa_flows.run_flows(holder, args, baseline, http_json, api_cookies, storages),
                                          qa_sso.run_sso_flows(holder, args, storages), return_exceptions=True)
            timings["phase3_flows_sso"] = round(time.time() - t_p3, 1)
            if isinstance(res_p3[0], Exception):
                flows_res = {"checks": [{"id": "flow:error", "label": "[교차 연동 플로우] 실행", "status": "FAIL",
                                         "detail": f"{type(res_p3[0]).__name__}: {res_p3[0]}"[:200], "site": "flow", "state": "flow", "viewport": "-"}]}
            else:
                flows_res = res_p3[0] or {"checks": []}
            if isinstance(res_p3[1], Exception):
                sso_checks_all = [{"id": "flow:sso_error", "label": "[SSO 흐름] 실행", "status": "FAIL",
                                   "detail": f"{type(res_p3[1]).__name__}: {res_p3[1]}"[:200], "site": "flow", "state": "sso", "viewport": "-"}]
            else:
                sso_checks_all = res_p3[1] or []
            if not args.quiet:
                print(f"[phase3] flows {len(flows_res.get('checks') or [])} checks · sso_flows {len(sso_checks_all)} checks ({timings['phase3_flows_sso']}s)", flush=True)
        if holder.browser is not None:
            try:
                await holder.browser.close()
            except Exception:
                pass

    # ── SSO 전수 매트릭스(base 증거로 산출) ─────────────────────────────
    try:
        sso_res = qa_sso.build_sso_checks(base_results, login_infos)
    except Exception as e:  # noqa: BLE001
        sso_res = {"checks": [{"id": "sso:error", "label": "[SSO 매트릭스] 산출", "status": "FAIL",
                               "detail": f"{type(e).__name__}: {e}"[:180], "site": "sso", "state": "sso", "viewport": "-"}], "matrix": {}}
    if flows_res is None:
        flows_res = {"checks": []}
    flows_res["checks"] = list(flows_res.get("checks") or []) + list(sso_checks_all)

    # ── 요약·저장 ──────────────────────────────────────────────────────
    finished_local = now_local()
    summary = build_summary(base_results, lang_results, api_job, args, xcheck_res, edge_res, flows_res, sso_res)
    meta = {
        "version": VERSION, "started_at": iso(), "finished_at": iso(),
        "started_local": t0_local.strftime("%Y-%m-%d %H:%M %z"), "finished_local": finished_local.strftime("%Y-%m-%d %H:%M %z"),
        "elapsed_s": round(time.time() - started, 1),
        "states": states, "viewports": vps, "sites": [s["slug"] for s in sites],
        "site_defs": sites, "login": login_infos, "shots": [os.path.relpath(x, "/workspace") for x in shot_counter],
        "report_mode": args.report, "test": bool(args.test), "command": " ".join(sys.argv),
        "timings": timings,
        "specs": {"version": qa_specs.VERSION, "specs": len(qa_specs.load_specs()),
                  "rules": len(qa_specs.spec_index())},
    }
    report = {"meta": meta, "summary": summary, "results": {"base": base_results, "langs": lang_results, "api_job": api_job,
                                                          "xcheck": xcheck_res, "edge": edge_res, "flows": flows_res,
                                                          "sso": sso_res, "baseline": baseline}}
    # 이전 상태와 비교(delta)
    state_path = os.path.join(args.out, "state.json")
    prev = {}
    try:
        prev = json.load(open(state_path, encoding="utf-8"))
    except Exception:
        prev = {}
    cur_fail = set(summary["fail_keys"])
    prev_fail = set(prev.get("fail_keys") or [])
    cur_warn = set(summary["warn_keys"])
    prev_warn = set(prev.get("warn_keys") or [])
    delta = {"new": sorted(cur_fail - prev_fail), "resolved": sorted(prev_fail - cur_fail),
             "persisting": sorted(cur_fail & prev_fail),
             "warn_new": sorted(cur_warn - prev_warn), "warn_resolved": sorted(prev_warn - cur_warn)}
    report["delta"] = delta
    report["previous_status"] = prev.get("last_status")

    # ── RSI 자기 치유 큐 ───────────────────────────────────────────────
    try:
        rq = qa_rsi.build_queue(report, args.out)
        report["rsi"] = {"summary": rq.get("summary"), "items": rq.get("items"),
                         "paths": {"json": os.path.join(args.out, "rsi_queue.json"), "md": os.path.join(args.out, "rsi_queue.md")},
                         "policy": rq.get("policy")}
    except Exception as e:  # noqa: BLE001
        report["rsi"] = {"summary": {"total": 0, "A_auto_fixable": 0, "B_approval_required": 0, "fail": 0, "warn": 0}, "error": str(e)[:150]}

    md = build_markdown(report, base_results, lang_results, api_job)
    json_path = os.path.join(args.out, "latest.json")
    md_path = os.path.join(args.out, "latest.md")
    run_json = os.path.join(runs_dir, f"{stamp}.json")
    run_md = os.path.join(runs_dir, f"{stamp}.md")
    summary_small = {k: report[k] for k in ("meta", "summary", "delta")}
    for path, payload in ((json_path, report), (run_json, report)):
        tmp = path + ".tmp"
        with open(tmp, "w", encoding="utf-8") as f:
            json.dump(payload, f, ensure_ascii=False, indent=1)
        os.replace(tmp, path)
    for path, payload in ((md_path, md), (run_md, md)):
        tmp = path + ".tmp"
        with open(tmp, "w", encoding="utf-8") as f:
            f.write(payload)
        os.replace(tmp, path)

    # ── 도도 광장 보고 ─────────────────────────────────────────────────
    report_result = None
    today = now_local().strftime("%Y-%m-%d")
    want_report = False
    if args.report == "always":
        want_report = True
    elif args.report == "fail":
        want_report = summary["fail"] > 0
    elif args.report == "auto":
        changed = bool(delta["new"] or delta["resolved"])
        want_report = (prev.get("last_report_date") != today) or (summary["fail"] > 0 and changed)
    if want_report:
        report_result = post_worklog(report, is_test=args.test)
        report["report"] = report_result
        summary_small["report"] = report_result
        for path, payload in ((json_path, report), (run_json, report)):
            with open(path + ".tmp", "w", encoding="utf-8") as f:
                json.dump(payload, f, ensure_ascii=False, indent=1)
            os.replace(path + ".tmp", path)

    if not args.no_state_update:
        st_new = {
            "last_run_local": finished_local.strftime("%Y-%m-%d %H:%M:%S %z"),
            "last_status": summary["status"], "fail_keys": summary["fail_keys"], "warn_keys": summary["warn_keys"],
            "fail_count": summary["fail"], "warn_count": summary["warn"],
            "last_report_date": today if (report_result and report_result.get("ok")) else prev.get("last_report_date"),
            "last_report_ref": (report_result or {}).get("trace_ref") or prev.get("last_report_ref"),
        }
        with open(state_path + ".tmp", "w", encoding="utf-8") as f:
            json.dump(st_new, f, ensure_ascii=False, indent=1)
        os.replace(state_path + ".tmp", state_path)

    out = {
        "ok": summary["status"] != "FAIL",
        "status": summary["status"],
        "summary": {k: summary[k] for k in ("checks", "pass", "warn", "fail", "spec_checks", "by_layer")},
        "delta": delta,
        "issues": summary["issues"],
        "rsi": report.get("rsi", {}).get("summary"),
        "paths": {"json": json_path, "md": md_path, "run_json": run_json, "run_md": run_md,
                  "rsi_queue": os.path.join(args.out, "rsi_queue.json")},
        "report": report_result,
        "elapsed_s": meta["elapsed_s"],
        "timings": timings,
    }
    print(json.dumps(out, ensure_ascii=False, indent=1))
    return 0 if summary["status"] != "FAIL" else 2

def main():
    args = parse_args()
    try:
        code = asyncio.run(amain(args))
    except SystemExit:
        raise
    except Exception as e:  # noqa: BLE001
        print(json.dumps({"ok": False, "error": f"{type(e).__name__}: {e}"[:400]}, ensure_ascii=False))
        sys.exit(1)
    sys.exit(code)


if __name__ == "__main__":
    main()
