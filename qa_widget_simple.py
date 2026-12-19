#!/usr/bin/env python3
"""공통 계정 위젯 메뉴 단순화 로컬 QA — 일반 회원: 현재 사이트 <플랫폼> MY + 계정 설정 + 로그아웃(+전체 서비스 보기 1개).
관리자: 기존 전체 메뉴(서비스 MY·역할 전환 테스트) 유지. 로그인 전 '로그인' → 로그인 후 '<플랫폼> MY' 표기.
"""
import json, os, functools, http.server, socketserver, threading

os.environ.setdefault("LD_LIBRARY_PATH", "/workspace/.libs/ext/usr/lib/x86_64-linux-gnu")
from playwright.sync_api import sync_playwright

ROOT = os.path.dirname(os.path.abspath(__file__))
PORT = 8140
CHROME = "/workspace/tools/chrome-headless-shell-linux64/chrome-headless-shell"
WIDGET = open(os.path.join(ROOT, "assets/account-widget.js"), encoding="utf-8").read()
OUT = os.path.join(ROOT, "screenshots", "widget-simple")
os.makedirs(OUT, exist_ok=True)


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
    res = {"checks": [], "fail": [], "console_errors": [], "page_errors": []}

    def check(name, cond, detail=""):
        res["checks"].append({"name": name, "ok": bool(cond), "detail": str(detail)[:300]})
        if not cond:
            res["fail"].append(name)
        print(("PASS " if cond else "FAIL ") + name + ((" :: " + str(detail)[:200]) if detail and not cond else ""))

    with sync_playwright() as p:
        browser = p.chromium.launch(executable_path=CHROME, args=["--no-sandbox", "--disable-dev-shm-usage"])

        def open_widget(kind, vp=None):
            ctx = browser.new_context(viewport=vp or {"width": 1440, "height": 900}, device_scale_factor=1)
            page = ctx.new_page()
            page.on("console", lambda m: res["console_errors"].append(m.text[:200]) if (m.type == "error" and "status of 401" not in m.text) else None)
            page.on("pageerror", lambda e: res["page_errors"].append(str(e)[:200]))
            page.route("**/assets/account-widget.js*", lambda r, q=None: r.fulfill(status=200, content_type="application/javascript", body=WIDGET))
            sess = {"authenticated": False} if kind == "guest" else (
                {"authenticated": True, "user": {"name": "관리자영도", "email": "admin@example.com", "isAdmin": True, "role": "admin"},
                 "roles": ["admin", "supplier", "buyer"], "activeRole": "admin", "canTestAllRoles": True} if kind == "admin" else
                {"authenticated": True, "user": {"name": "김사장", "email": "ceo@example.com", "isAdmin": False, "role": "client"},
                 "roles": ["client", "owner"], "activeRole": "client"})
            page.route("**/v1/account/session*", lambda r, q=None: r.fulfill(status=200, content_type="application/json", body=json.dumps(sess)))
            page.route("**/v1/account/roles*", lambda r, q=None: r.fulfill(status=200, content_type="application/json", body=json.dumps({"ok": True, "roles": sess.get("roles", [])})))
            page.goto(f"http://127.0.0.1:{PORT}/index.html", wait_until="domcontentloaded", timeout=60000)
            page.wait_for_timeout(1500)
            return ctx, page

        def widget_text(page):
            return page.evaluate("() => { const r=document.getElementById('aidodoAccount').shadowRoot; const b=r && r.querySelector('.aw-btn'); return b ? b.textContent.trim() : null; }")

        def open_menu(page):
            page.evaluate("() => { const r=document.getElementById('aidodoAccount').shadowRoot; const b=r && r.querySelector('.aw-btn'); b.click(); }")
            page.wait_for_timeout(350)
            return page.evaluate("""() => { const p=document.querySelector('[data-aidodo-account-portal]'); const r=p && p.shadowRoot; const m=r && r.querySelector('.aw-menu'); if(!m||m.hidden) return null;
                return {items:[...m.querySelectorAll('a.aw-item, button.aw-item')].map(x=>({t:x.textContent.trim(), h:x.getAttribute('href')||''})), text:m.innerText, secs:[...m.querySelectorAll('.aw-sec')].map(x=>x.textContent.trim())}; }""")

        # ── A. 비로그인 ─────────────────────────────────────────
        ctx, page = open_widget("guest")
        t = widget_text(page)
        check("A1 비로그인 위젯 = '로그인'", t is not None and "로그인" in t, t)
        ctx.close()

        # ── B. 일반 회원 (cloud 사이트) ──────────────────────────
        ctx, page = open_widget("member")
        t = widget_text(page)
        check("B1 로그인 후 위젯 = 'AX Cloud MY' 표기", t is not None and "AX Cloud MY" in t, t)
        m = open_menu(page)
        items = [x["t"] for x in m["items"]] if m else []
        check("B2 일반 회원 메뉴 — 3항목(AX Cloud MY·계정 설정·로그아웃)", items == ["AX Cloud MY", "계정 설정", "로그아웃"], items)
        check("B3 서비스 MY 나열·역할 그리드 없음", m is not None and not m["secs"] and "서비스 MY" not in m["text"] and "내 역할" not in m["text"], m["secs"] if m else None)
        check("B4 첫 항목 href → 내 문의 탭", m is not None and "?tab=inquiries" in m["items"][0]["h"], m["items"][0]["h"] if m else None)
        page.screenshot(path=os.path.join(OUT, "widget-member-cloud-1440.png"))
        ctx.close()

        # ── C. 관리자 — 전체 메뉴 유지 ───────────────────────────
        ctx, page = open_widget("admin")
        t = widget_text(page)
        check("C1 관리자 위젯 표기 'AX Cloud MY'", t is not None and "AX Cloud MY" in t, t)
        m = open_menu(page)
        items = [x["t"] for x in m["items"]] if m else []
        check("C2 관리자 메뉴 — 서비스 MY·관리자 콘솔 유지", m is not None and "서비스 MY" in m["text"] and any("관리자 콘솔" in i for i in items) and "역할 전환 테스트" in m["text"], items[:12])
        ctx.close()

        # ── D. 390 일반 회원 ────────────────────────────────────
        ctx, page = open_widget("member", {"width": 390, "height": 844})
        t = widget_text(page)
        check("D1 390 일반 회원 — 'AX Cloud MY' 표기", t is not None and "AX Cloud MY" in t, t)
        m = open_menu(page)
        check("D2 390 메뉴 3항목", m is not None and len(m["items"]) == 3, [x["t"] for x in m["items"]] if m else None)
        sw = page.evaluate("() => ({sw: document.documentElement.scrollWidth, iw: innerWidth})")
        check("D3 390 넘침 0", sw["sw"] <= sw["iw"], sw)
        ctx.close()

        browser.close()

    res["ok"] = len(res["fail"]) == 0 and len(res["console_errors"]) == 0 and len(res["page_errors"]) == 0
    with open(os.path.join(ROOT, "qa_widget_simple_result.json"), "w", encoding="utf-8") as f:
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
