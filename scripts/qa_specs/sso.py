"""검수미 v2.0 — 통합 로그인(SSO) 전수 매트릭스 · 로그인 next 복귀 · 로그아웃 전파 · 관리자 메뉴 격리.

- base 단계(13개 도메인 × 3상태 × 1440)에서 수집한 증거(result["sso"])로 매트릭스를 만든다(추가 페이지 로드 0).
- 샘플 도메인(kamf·job·pro·pay·trade)은 비로그인 → 통합회원 로그인 → next 원래 페이지 복귀를 실제로 돈다.
- 한 도메인에서 위젯 로그아웃 → 다른 도메인 세션 해제 + 위젯 게스트 복귀를 확인한다.
- cloud.aidodo.kr/account/ 3상태에서 관리자 전용 메뉴·ADMIN 배지가 1건이라도 보이면 CRITICAL FAIL.
"""
from __future__ import annotations

import asyncio
import json
import os
import re
import urllib.parse

from . import SPEC_EVIDENCE_JS, WIDGET_MENU_OPEN_JS, WIDGET_MENU_READ_JS, _check, load_specs

# 자격증명은 저장소에 하드코딩하지 않는다 — .env(gitignore) 또는 환경변수에서 읽는다.
ACCOUNTS = {
    "owner": {"email": os.environ.get("QA_KAMF_OWNER_EMAIL", "qa-kamf-owner-1219@aidodo.kr"),
              "password": os.environ.get("QA_KAMF_OWNER_PASSWORD", ""), "badge": "사장님"},
    "worker": {"email": os.environ.get("QA_KAMF_WORKER_EMAIL", "qa-kamf-worker-1220@aidodo.kr"),
               "password": os.environ.get("QA_KAMF_WORKER_PASSWORD", ""), "badge": "손님"},
}
ADMIN_HITS_RE = re.compile(r"관리자\s*콘솔|역할\s*전환\s*테스트|통합\s*관리자|ADMIN|관리자\s*전용|/admin", re.I)
ADMIN_TOKENS = ["관리자 콘솔", "역할 전환 테스트", "통합 관리자 콘솔", "ADMIN", "관리자 전용", "/admin"]

# 계정 페이지·메뉴 보안 감사 — 비관리자에게 절대 보이면 안 되는 것
ADMIN_MENU_TOKENS = ["관리자 콘솔", "역할 전환 테스트", "통합 관리자 콘솔", "ADMIN", "관리자 미리보기", "관리자 배지"]
ADMIN_LINK_RX = re.compile(r"cloud\.aidodo\.kr/admin|#/admin|/admin/#", re.I)

WIDGET_CLOSE_JS = r"""() => {
  const hosts = [...document.querySelectorAll('#aidodoAccount, [data-aidodo-account]')];
  for (const h of hosts) {
    const sr = h.shadowRoot; if (!sr) continue;
    const b = sr.querySelector('button.aw-btn[aria-expanded="true"]');
    if (b) { try { b.click(); } catch (e) {} return true; }
  }
  return false;
}"""

WIDGET_LOGOUT_JS = r"""() => {
  const hosts = [...document.querySelectorAll('#aidodoAccount, [data-aidodo-account]')];
  for (const h of hosts) {
    const r = h.getBoundingClientRect(); if (r.width <= 0) continue;
    const sr = h.shadowRoot; if (!sr) continue;
    const b = sr.querySelector('button.aw-btn'); if (!b) continue;
    try { b.click(); } catch (e) {}
    return { clicked: true };
  }
  return { clicked: false };
}"""

WIDGET_LOGOUT_CLICK2_JS = r"""() => {
  let menu = null;
  const roots = [document, ...document.querySelectorAll('*')].filter(e => e.shadowRoot);
  for (const e of roots) { const m = e.shadowRoot.querySelector('.aw-menu'); if (m && !m.hidden) { menu = m; break; } }
  if (!menu) return { found: false };
  const out = menu.querySelector('.aw-out') || [...menu.querySelectorAll('button, a')].find(e => /로그아웃|Sign out|Đăng xuất|ログアウト|登出/.test(e.innerText || ''));
  if (!out) return { found: true, clicked: false };
  try { out.click(); } catch (e) {}
  return { found: true, clicked: true };
}"""


def _mk_check(cid: str, label: str, ok: bool, detail: str, level: str = "FAIL", site: str = "sso", state: str = "sso", viewport: str = "-") -> dict:
    c = {"id": cid, "label": label, "status": "PASS" if ok else level, "detail": str(detail)[:600],
         "site": site, "state": state, "viewport": viewport}
    return c


async def widget_menu_audit(page) -> dict:
    """위젯 드롭다운을 열어 메뉴 텍스트·링크·ADMIN 표식을 읽고 닫는다(비관리자 메뉴 감사)."""
    res = {"opened": False, "admin_hits": [], "clean": True, "text": "", "items": 0, "links_admin": 0, "tags": [], "role_test": 0}
    try:
        op = await page.evaluate(WIDGET_MENU_OPEN_JS)
        if not op.get("opened"):
            res["reason"] = op.get("reason") or "not-opened"
            return res
        res["opened"] = True
        await page.wait_for_timeout(180)
        m = await page.evaluate(WIDGET_MENU_READ_JS)
        if not m.get("found"):
            res["reason"] = "menu-not-found"
            return res
        text = m.get("text") or ""
        links = m.get("links") or []
        tags = m.get("tags") or []
        items = m.get("items") or []
        hits = []
        for tok in ADMIN_MENU_TOKENS:
            if tok.lower() == "admin":
                continue
            if tok in text:
                hits.append(tok)
        if re.search(r"\bADMIN\b", text):
            hits.append("ADMIN")
        if any(t.strip().upper() == "ADMIN" for t in tags):
            hits.append("ADMIN tag")
        admin_links = [u for u in links if ADMIN_LINK_RX.search(u)]
        role_test = sum(1 for it in items if "aw-role" in (it.get("cls") or "") or it.get("t") in ("사장님", "손님", "전문가", "의뢰인", "관리자", "B2B 공급(판매)", "B2B 바이어(구매)"))
        if admin_links:
            hits.append("admin-link")
        if role_test >= 3:
            hits.append("역할 전환 테스트")
        res.update({"text": text[:600], "items": len(items), "links_admin": len(admin_links), "tags": tags,
                    "role_test": role_test, "admin_hits": sorted(set(hits)), "clean": not hits})
    except Exception as e:  # noqa: BLE001
        res["error"] = str(e)[:150]
    finally:
        try:
            await page.evaluate(WIDGET_CLOSE_JS)
        except Exception:
            pass
    return res


def build_sso_checks(base_results: list, login_infos: dict) -> dict:
    """base 결과(1440)에서 13개 도메인 × 3상태 SSO 전수 매트릭스를 만든다."""
    specs = load_specs()
    hosts = {slug: sp["host"] for slug, sp in specs.items()}
    ev = {}
    for r in base_results:
        if r.get("viewport") != "1440":
            continue
        s = r.get("site")
        st = r.get("state")
        ev[(s, st)] = r.get("sso") or {}
    checks = []
    matrix = {}
    # 1) 쿠키(.aidodo.kr HttpOnly aidodo_sid) 발급 확인
    cookie_ok = {}
    for st in ("owner", "worker"):
        li = login_infos.get(st) or {}
        ck = li.get("sid") or {}
        cookie_ok[st] = bool(ck.get("domain") == ".aidodo.kr" and ck.get("httpOnly") and ck.get("present"))
    checks.append(_mk_check("sso:login_cookie_httponly",
                            "통합 로그인 → .aidodo.kr HttpOnly aidodo_sid 쿠키 발급(owner·worker)",
                            all(cookie_ok.values()), f"owner={cookie_ok.get('owner')} worker={cookie_ok.get('worker')}"))
    # 2) 13개 도메인 세션 승계 (API probe)
    for st in ("owner", "worker"):
        bad = []
        for slug, host in hosts.items():
            e = ev.get((slug, st)) or {}
            sess = e.get("session") or {}
            want = ACCOUNTS[st]["email"]
            if not (sess.get("status") == 200 and sess.get("authenticated") and sess.get("email") == want):
                bad.append(f"{slug}:{sess.get('status')}/{sess.get('authenticated')}/{sess.get('email') or sess.get('error') or '-'}")
        checks.append(_mk_check(f"sso:matrix_{st}_inherit",
                                f"13개 도메인 전부 — {'사장님' if st == 'owner' else '직원'} .aidodo.kr 세션 승계(API probe 인증)",
                                not bad, ("미승계: " + "; ".join(bad[:6])) if bad else f"13/13 도메인 인증 일치({ACCOUNTS[st]['email']})"))
    bad_g = []
    for slug in hosts:
        sess = (ev.get((slug, "guest")) or {}).get("session") or {}
        if not (sess.get("status") == 200 and not sess.get("authenticated")):
            bad_g.append(f"{slug}:{sess}")
    checks.append(_mk_check("sso:matrix_guest_unauth", "비로그인 13개 도메인 — 세션 미인증(누출 0)",
                            not bad_g, ("인증됨: " + "; ".join(bad_g[:4])) if bad_g else "13/13 비인증"))
    # 3) 위젯 상태 — 위젯 탑재 도메인 + 위젯 미탑재 정본 도메인(trade·cs: 스펙 allow_no_widget, 정적 링크·API 세션 승계)
    def _no_widget(slug: str) -> bool:
        sp = specs.get(slug) or {}
        return any(r.get("kind") == "widget_state" and r.get("allow_no_widget") for r in sp.get("rules", []))
    widget_sites = [s for s in hosts if not _no_widget(s)]
    no_widget = [s for s in hosts if _no_widget(s)]
    # guest: 로그인 진입 링크 + next=
    bad_entry = []
    for slug in hosts:
        e = ev.get((slug, "guest")) or {}
        w = e.get("widget") or {}
        link = w.get("guestLink") or ""
        links = e.get("accountLinks") or []
        ok_next = ("next=" in link) or any("next=" in u for u in links)
        ok = ok_next and (link or links)
        if not ok:
            bad_entry.append(slug)
    checks.append(_mk_check("sso:entry_next_all", "13개 도메인 로그인 진입 링크 — next=(원래 페이지) 파라미터 유지",
                            not bad_entry, ("next 없음: " + ", ".join(bad_entry)) if bad_entry else "13/13 next= 확인(위젯 링크는 site= 생략 시 account 페이지가 next 호스트로 사이트 문맥 유도)"))
    for st, badge_word in (("owner", "사장님"), ("worker", "손님")):
        bad_w = []
        for slug in widget_sites:
            e = ev.get((slug, st)) or {}
            w = e.get("widget") or {}
            sess = e.get("session") or {}
            if not (w.get("visible") and w.get("memberBtn") and sess.get("authenticated") and
                    ((badge_word in (w.get("badge") or "")) or (st == "worker" and ("손님" in (w.get("badge") or "") or "직원" in (w.get("badge") or ""))))):
                bad_w.append(f"{slug}:vis={w.get('visible')},btn={w.get('memberBtn')},badge={w.get('badge')!r}")
        checks.append(_mk_check(f"sso:widget_{st}", f"위젯 탑재 {len(widget_sites)}개 도메인 — {'사장님' if st == 'owner' else '직원'} 로그인 시 #aidodoAccount 위젯 상태({badge_word})",
                                not bad_w, ("불일치: " + "; ".join(bad_w[:6])) if bad_w else f"{len(widget_sites)}/{len(widget_sites)} 위젯 {badge_word} 배지·로그인 메뉴 확인 · 미탑재 {','.join(no_widget)}는 현행 정본(정적 링크·API 세션 승계)"))
    # guest widget
    bad_gw = []
    for slug in widget_sites:
        e = ev.get((slug, "guest")) or {}
        w = e.get("widget") or {}
        links = e.get("accountLinks") or []
        vis_ok = bool(w.get("visible") and (w.get("guestLink") or "").find("next=") >= 0)
        static_ok = bool(any("next=" in u for u in links))
        if not (vis_ok or (not w.get("visible") and static_ok)):
            bad_gw.append(f"{slug}:vis={w.get('visible')},link={(w.get('guestLink') or '')[:40]} static_next={static_ok}")
    checks.append(_mk_check("sso:widget_guest", f"위젯 탑재 {len(widget_sites)}개 도메인 — 비로그인 시 통합회원 로그인 진입(next=)",
                            not bad_gw, ("불일치: " + "; ".join(bad_gw[:5])) if bad_gw else f"{len(widget_sites)}/{len(widget_sites)} 게스트 로그인 진입 확인(위젯 또는 정적 계정 링크 next= — kamf는 위젯 숨김·정적 링크)"))
    # 4) CRITICAL — 비관리자(guest/worker/owner) 관리자 전용 메뉴 격리 (13개 도메인 위젯 메뉴 감사)
    for st in ("guest", "worker", "owner"):
        leaks = []
        for slug in hosts:
            e = ev.get((slug, st)) or {}
            am = e.get("admin_menu") or {}
            hits = am.get("admin_hits") or []
            if hits:
                leaks.append(f"{slug}:{','.join(hits)}")
        checks.append(_mk_check(f"sso:admin_menu_clean_{st}",
                                f"CRITICAL 관리자 전용 메뉴 격리 — {st} 13개 도메인 위젯 드롭다운에 ADMIN·관리자 콘솔·역할 전환 테스트 0",
                                not leaks, ("노출: " + "; ".join(leaks[:6])) if leaks else "13개 도메인 위젯 메뉴 감사 — 관리자 표식 0"))
    # 5) 매트릭스 상세
    for slug in hosts:
        matrix[slug] = {}
        for st in ("guest", "worker", "owner"):
            e = ev.get((slug, st)) or {}
            w = e.get("widget") or {}
            sess = e.get("session") or {}
            am = e.get("admin_menu") or {}
            entry_next = bool("next=" in (w.get("guestLink") or "") or any("next=" in u for u in (e.get("accountLinks") or [])))
            matrix[slug][st] = {
                "session": bool(sess.get("authenticated")),
                "email": sess.get("email") or "",
                "widget": bool(w.get("visible")),
                "member": bool(w.get("memberBtn")),
                "badge": w.get("badge") or "",
                "guest_next": bool("next=" in (w.get("guestLink") or "")),
                "entry_next": entry_next,
                "admin_clean": not (am.get("admin_hits") or []),
                "menu_opened": bool(am.get("opened")),
            }
    return {"checks": checks, "matrix": matrix}


# ── 실제 로그인 → next 복귀·로그아웃 전파·계정 페이지 관리자 격리 ───────────
LOGIN_EVAL_JS = r"""() => {
  const acc = [...document.querySelectorAll('#aidodoAccount,[data-aidodo-account]')].filter(h => h.getBoundingClientRect().width > 0);
  for (const h of acc) { const sr = h.shadowRoot; if (!sr) continue; const a = sr.querySelector('a.aw-btn'); if (a) return { link: a.getAttribute('href') }; }
  const links = [...document.querySelectorAll('a[href]')].map(a => a.href).filter(h => h.includes('cloud.aidodo.kr/account'));
  return { link: links.find(h => h.includes('next=')) || links[0] || '' };
}"""

SESSION_PROBE_JS = r"""async () => { try { const r = await fetch('https://api.aidodo.kr/v1/account/session?probe=1',{credentials:'include',cache:'no-store'}); const j = await r.json(); return {status:r.status, authenticated:!!j.authenticated, email:(j.user&&j.user.email)||''}; } catch(e){ return {error:String(e)}; } }"""


async def _login_next_sample(holder, args, slug: str, host: str):
    browser, gen = await holder.ensure()
    ctx = await browser.new_context(viewport={"width": 1440, "height": 900}, locale="ko-KR")
    out = {"id": f"flow:sso_next:{slug}", "label": f"[SSO 복귀] {slug} 비로그인 → 통합 로그인 → next 원래 페이지 복귀",
           "site": "flow", "state": "sso", "viewport": "-"}
    try:
        page = await ctx.new_page()
        pe = []; b5 = []
        page.on("pageerror", lambda e: pe.append(str(e)[:120]))
        page.on("response", lambda r: b5.append(f"{r.status} {r.url[:80]}") if r.status >= 500 else None)
        await page.goto(f"https://{host}/?lang=ko", wait_until="domcontentloaded", timeout=args.timeout_ms)
        await page.wait_for_timeout(2200)
        ent = {}
        for _ in range(4):
            try:
                ent = await page.evaluate(LOGIN_EVAL_JS)
                break
            except Exception:
                await page.wait_for_timeout(700)  # 페이지 자체 리다이렉트 중일 수 있음
        link = (ent or {}).get("link") or ""
        if "cloud.aidodo.kr/account" not in link or "next=" not in link:
            out.update({"status": "FAIL", "detail": f"로그인 진입 링크(next=) 없음: {link[:100]}"}); return out
        parsed = urllib.parse.urlparse(link)
        qs = urllib.parse.parse_qs(parsed.query)
        next_raw = (qs.get("next") or [""])[0]
        next_url = urllib.parse.unquote(next_raw)
        await page.goto(link, wait_until="domcontentloaded", timeout=args.timeout_ms)
        await page.wait_for_selector("#loginEmail", timeout=18000)
        accq = urllib.parse.parse_qs(urllib.parse.urlparse(page.url).query)
        url_ok = bool(accq.get("next")) and ("site" in accq or host in urllib.parse.unquote(accq.get("next", [""])[0]))
        await page.fill("#loginEmail", ACCOUNTS["owner"]["email"])
        await page.fill("#loginPassword", ACCOUNTS["owner"]["password"])
        await page.click("#loginSubmit")
        back = False
        for _ in range(40):
            await page.wait_for_timeout(500)
            try:
                u = page.url
            except Exception:
                continue
            if host in u and "cloud.aidodo.kr" not in u:
                back = True; break
            if "cloud.aidodo.kr/account" in u and next_url and host not in next_url:
                back = True; break
        try:
            await page.wait_for_load_state("domcontentloaded", timeout=5000)
        except Exception:
            pass
        final_url = page.url
        host_ok = host in final_url and "cloud.aidodo.kr" not in final_url
        # next 의 경로·쿼리 유지 — lang=ko 는 사이트가 기본값으로 정규화(제거)할 수 있어 제외, ?go=1 같은 핵심 파라미터는 유지 확인
        want_q = urllib.parse.parse_qs(urllib.parse.urlparse(next_url).query)
        got_q = urllib.parse.parse_qs(urllib.parse.urlparse(final_url).query)
        need_q = {k: v for k, v in want_q.items() if k != "lang"}
        query_ok = all(got_q.get(k) == v for k, v in need_q.items())
        ok = bool(back and host_ok and query_ok and url_ok and not pe and not b5)
        out.update({"status": "PASS" if ok else "FAIL",
                    "detail": f"entry={link[:95]} → account next유지={url_ok} → 최종 {final_url[:95]} host_ok={host_ok} query_ok={query_ok} pageerr={pe[:1]} 5xx={b5[:1]}"})
    except Exception as e:  # noqa: BLE001
        out.update({"status": "FAIL", "detail": f"예외: {type(e).__name__}: {str(e)[:160]}"})
    finally:
        try:
            await ctx.close()
        except Exception:
            pass
    return out


async def _logout_propagation(holder, args, storages):
    # 주의: 공유 owner 세션을 로그아웃시키면 base 검사의 owner 세션까지 서버에서 폐기된다.
    #       그래서 이 테스트는 반드시 자체적으로 새 세션(쿠키)을 로그인해 쓰고 그것만 로그아웃한다.
    browser, gen = await holder.ensure()
    ctx = await browser.new_context(viewport={"width": 1440, "height": 900}, locale="ko-KR")
    out = {"id": "flow:sso_logout_propagation", "label": "[SSO 로그아웃 전파] kamf 위젯 로그아웃 → aidodo·cloud 세션 해제",
           "site": "flow", "state": "sso", "viewport": "-"}
    try:
        page = await ctx.new_page()
        pe = []
        page.on("pageerror", lambda e: pe.append(str(e)[:120]))
        await page.goto("https://cloud.aidodo.kr/account/?site=kamf", wait_until="domcontentloaded", timeout=args.timeout_ms)
        await page.wait_for_selector("#loginEmail", timeout=20000)
        await page.fill("#loginEmail", ACCOUNTS["owner"]["email"])
        await page.fill("#loginPassword", ACCOUNTS["owner"]["password"])
        await page.click("#loginSubmit")
        for _ in range(24):
            await page.wait_for_timeout(500)
            try:
                ss = await page.evaluate(SESSION_PROBE_JS)
            except Exception:
                continue
            if ss.get("authenticated"):
                break
        await page.goto("https://kamf.aidodo.kr/?lang=ko", wait_until="domcontentloaded", timeout=args.timeout_ms)
        await page.wait_for_timeout(2600)
        s1 = await page.evaluate(SESSION_PROBE_JS)
        c1 = await ctx.cookies()
        await page.evaluate(WIDGET_LOGOUT_JS)
        await page.wait_for_timeout(250)
        click2 = await page.evaluate(WIDGET_LOGOUT_CLICK2_JS)
        await page.wait_for_timeout(1500)
        s2 = await page.evaluate(SESSION_PROBE_JS)
        c2 = await ctx.cookies()
        sid_after = [c for c in c2 if c["name"] == "aidodo_sid"]
        # 다른 도메인(aidodo)에서도 게스트 복귀 확인
        await page.goto("https://aidodo.kr/?lang=ko", wait_until="domcontentloaded", timeout=args.timeout_ms)
        await page.wait_for_timeout(2400)
        s3 = await page.evaluate(SESSION_PROBE_JS)
        w = await page.evaluate("""() => { const h=[...document.querySelectorAll('#aidodoAccount,[data-aidodo-account]')].find(e=>e.getBoundingClientRect().width>0); if(!h||!h.shadowRoot) return {guest:false}; const a=h.shadowRoot.querySelector('a.aw-btn'); return {guest:!!a, href:a?a.getAttribute('href'):''}; }""")
        ok = bool(s1.get("authenticated") and click2.get("clicked") and not s2.get("authenticated") and not sid_after
                  and not s3.get("authenticated") and w.get("guest") and not pe)
        out.update({"status": "PASS" if ok else "FAIL",
                    "detail": f"로그인={s1.get('authenticated')} → 위젯 로그아웃 클릭={click2.get('clicked')} → kamf 인증={s2.get('authenticated')} sid잔존={len(sid_after)} → aidodo 인증={s3.get('authenticated')} 위젯게스트={w.get('guest')} pageerr={pe[:1]}"})
    except Exception as e:  # noqa: BLE001
        out.update({"status": "FAIL", "detail": f"예외: {type(e).__name__}: {str(e)[:160]}"})
    finally:
        try:
            await ctx.close()
        except Exception:
            pass
    return out


ACCOUNT_SECURITY_JS = r"""() => {
  const vis = e => { if (!e) return false; const cs = getComputedStyle(e); const r = e.getBoundingClientRect(); return cs.display !== 'none' && cs.visibility !== 'hidden' && parseFloat(cs.opacity) > 0 && r.width > 0 && r.height > 0 && !e.closest('[hidden]'); };
  const t = (document.body ? document.body.innerText : '').replace(/\s+/g, ' ');
  const adminLinks = [...document.querySelectorAll('a[href]')].filter(vis).map(a => a.href).filter(h => /cloud\.aidodo\.kr\/admin|\/admin\/#/.test(h));
  const hits = [];
  for (const tok of ['관리자 콘솔', '역할 전환 테스트', '통합 관리자 콘솔', '관리자 미리보기', 'ADMIN 전용', 'ADMIN']) {
    if (t.includes(tok)) hits.push(tok);
  }
  const adminBadge = [...document.querySelectorAll('.aw-rb, [data-role-badge]')].some(e => /관리자/.test(e.textContent || ''));
  return { hits, adminLinks: [...new Set(adminLinks)].slice(0, 6), adminBadge, len: t.length, head: t.slice(0, 120) };
}"""


async def _account_security(holder, args, storages):
    """cloud.aidodo.kr/account/ — guest/worker/owner 각각 관리자 전용 메뉴 미노출(CRITICAL)."""
    checks = []
    for st in ("guest", "worker", "owner"):
        browser, gen = await holder.ensure()
        ctx = await browser.new_context(viewport={"width": 1440, "height": 900}, locale="ko-KR")
        out = {"id": f"flow:account_admin_hidden:{st}", "label": f"CRITICAL 통합회원 /account/ — {st} 관리자 전용 메뉴·ADMIN 배지 0",
               "site": "flow", "state": "sso", "viewport": "1440"}
        try:
            if st != "guest" and (storages.get(st) or {}).get("cookies"):
                await ctx.add_cookies(storages[st]["cookies"])
            page = await ctx.new_page()
            pe = []
            page.on("pageerror", lambda e: pe.append(str(e)[:120]))
            await page.goto("https://cloud.aidodo.kr/account/?site=kamf", wait_until="domcontentloaded", timeout=args.timeout_ms)
            await page.wait_for_timeout(2800)
            d = await page.evaluate(ACCOUNT_SECURITY_JS)
            # 위젯 드롭다운도 열어 감사(있으면)
            am = await widget_menu_audit(page)
            hits = list(d.get("hits") or [])
            if d.get("adminBadge"):
                hits.append("관리자 배지")
            if d.get("adminLinks"):
                hits.append("admin 링크")
            hits += [h for h in (am.get("admin_hits") or []) if h not in hits]
            ok = (not hits) and (not pe)
            out.update({"status": "PASS" if ok else "FAIL",
                        "detail": f"노출={hits or '0'} adminLinks={d.get('adminLinks')} 위젯메뉴 admin_hits={am.get('admin_hits')} pageerr={pe[:1]}"})
        except Exception as e:  # noqa: BLE001
            out.update({"status": "FAIL", "detail": f"예외: {type(e).__name__}: {str(e)[:160]}"})
        finally:
            try:
                await ctx.close()
            except Exception:
                pass
        checks.append(out)
    return checks


async def run_sso_flows(holder, args, storages) -> list:
    """로그인 next 복귀 샘플(5개 도메인) + 로그아웃 전파 + 계정 페이지 관리자 격리 — 동시 2개로 제한해 병렬."""
    sample = [("kamf", "kamf.aidodo.kr"), ("job", "job.aidodo.kr"), ("pro", "pro.aidodo.kr"), ("pay", "pay.aidodo.kr"), ("trade", "trade.aidodo.kr")]
    sem = asyncio.Semaphore(2)

    async def _lim(coro):
        async with sem:
            return await coro

    tasks = [asyncio.create_task(_lim(_login_next_sample(holder, args, slug, host))) for slug, host in sample]
    tasks.append(asyncio.create_task(_lim(_logout_propagation(holder, args, storages))))
    tasks.append(asyncio.create_task(_lim(_account_security(holder, args, storages))))
    res = await asyncio.gather(*tasks, return_exceptions=True)
    checks = []
    for r in res:
        if isinstance(r, Exception):
            checks.append({"id": "flow:sso_error", "label": "[SSO 흐름] 실행", "status": "FAIL", "detail": f"{type(r).__name__}: {str(r)[:150]}", "site": "flow", "state": "sso", "viewport": "-"})
        elif isinstance(r, list):
            checks.extend(r)
        else:
            checks.append(r)
    return checks
