#!/usr/bin/env python3
"""cloud.aidodo.kr/admin/ — ① 통합 DB 자산 카드의 Global Lake 요약 박스 · ⑤ 즉시사용 라이브 검증.

관리자 키(PLATFORM_ADMIN_KEY)로 실제 로그인해 실제 API·스냅샷으로 확인한다.
  · ① 통합 DB 자산: 운영 DB 정본(unified_total) 그대로 + Global Lake 정제(Silver 고유 193,246,693) ·
    즉시사용 이메일(53,695,505) + '단순 합산 참고치 ≈ 3.09억 · 교차 중복 미제거 · 운영 DB 정본과 별도'
  · ⑤ Global Lake 정제 현황: Silver 서브라인에 즉시사용(silver.email_usable) 표시
  · 두 카드 수치가 같은 admin/global-lake-stats.json 스냅샷과 일치
  · 1440×900 · 390×844 가로 넘침 0 · 콘솔/페이지 에러 0
스크린샷: downloads/admin-db-card1-live-{1440|390}.png · admin-db-card5-live-{1440|390}.png ·
          admin-db-board-live-{1440|390}.png
"""
import asyncio
import json
import os
import re
import urllib.request

os.environ.setdefault("LD_LIBRARY_PATH", "/workspace/.libs/ext/usr/lib/x86_64-linux-gnu")
from playwright.async_api import async_playwright  # noqa: E402

URL = "https://cloud.aidodo.kr/admin/"
SNAP_URL = "https://cloud.aidodo.kr/admin/global-lake-stats.json"
STATS_URL = "https://api.aidodo.kr/v1/public/stats"
KEY = os.environ.get("PLATFORM_ADMIN_KEY", "")
OUT = "/workspace/downloads"
RESULT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "verify_admin_db_lake_live_result.json")
os.makedirs(OUT, exist_ok=True)


def fetch_json(url):
    req = urllib.request.Request(url, headers={"cache-control": "no-cache"})
    with urllib.request.urlopen(req, timeout=30) as r:
        return json.loads(r.read().decode("utf-8"))


def fnum(n):
    return f"{int(n):,}"


def digits(txt):
    return int(re.sub(r"[^0-9]", "", txt or "0") or 0)


PROBE = """() => {
  const txt = (id) => { const e = document.getElementById(id); return e ? e.innerText.replace(/\\s+/g, ' ').trim() : null; };
  const card1 = document.querySelector('#ovBoard .ovb-card.a1');
  const card5 = document.getElementById('ovbLake');
  const box = document.getElementById('ovbDbLake');
  const r = (e) => e ? Math.round(e.getBoundingClientRect().width) : null;
  return {
    dbStores: txt('ovbDbStores'),
    dbLakeSilver: txt('ovbDbLakeSilver'), dbLakeUsable: txt('ovbDbLakeUsable'),
    dbLakeNote: txt('ovbDbLakeNote'), dbLakeNoteTitle: (document.getElementById('ovbDbLakeNote') || {}).title || '',
    dbLakeUsableTitle: (document.getElementById('ovbDbLakeUsable') || {}).title || '',
    card1Title: card1 ? (card1.querySelector('.ovb-title b') || {}).textContent : null,
    card1Html: card1 ? card1.innerText.replace(/\\s+/g, ' ').trim() : '',
    boxExists: !!box,
    boxOverflow: box ? box.scrollWidth - box.clientWidth : null,
    card1Overflow: card1 ? card1.scrollWidth - card1.clientWidth : null,
    lakeSilver: txt('ovbLakeSilver'), lakeSilverSub: txt('ovbLakeSilverSub'),
    silverSubTitle: (document.getElementById('ovbLakeSilverSub') || {}).title || '',
    card5Title: card5 ? (card5.querySelector('.ovb-title b') || {}).textContent : null,
    card5Overflow: card5 ? card5.scrollWidth - card5.clientWidth : null,
    overflow: document.documentElement.scrollWidth - innerWidth,
    bodyOverflow: document.body.scrollWidth - innerWidth,
    innerW: innerWidth,
    cells: [...document.querySelectorAll('#ovbDbLake .ovb-db-lake-cell')].map(e => { const b = e.getBoundingClientRect(); return { overflow: e.scrollWidth - e.clientWidth, left: Math.round(b.left), right: Math.round(b.right) }; }),
    steps: [...document.querySelectorAll('#ovbLake .ovb-lake-step')].map(e => ({ overflow: e.scrollWidth - e.clientWidth, right: Math.round(e.getBoundingClientRect().right) })),
    placeholderLeft: /\\{[a-zA-Z_]+\\}/.test((card1 ? card1.innerText : '') + (card5 ? card5.innerText : '')),
  };
}"""


async def run(browser, width, height, tag, exp):
    res = {"tag": tag, "w": width, "h": height, "checks": [], "fail": [], "errors": []}

    def check(name, ok, detail=""):
        res["checks"].append({"name": name, "ok": bool(ok), "detail": str(detail)[:500]})
        if not ok:
            res["fail"].append(name)
        print(("PASS " if ok else "FAIL ") + f"[{tag}] " + name + ((" :: " + str(detail)[:260]) if detail and not ok else ""))

    ctx = await browser.new_context(viewport={"width": width, "height": height}, device_scale_factor=1, locale="ko-KR")
    pg = await ctx.new_page()
    errors = []
    pg.on("console", lambda m: errors.append(("console: " + m.text)[:200]) if m.type == "error" else None)
    pg.on("pageerror", lambda e: errors.append(("pageerror: " + str(e))[:200]))

    await pg.goto(URL, wait_until="domcontentloaded", timeout=90000)
    await pg.fill("#keyInput", KEY)
    await pg.click("#loginBtn")
    await pg.wait_for_selector("#app:not(.hidden)", timeout=90000)
    try:
        await pg.wait_for_function(
            "() => { const a = document.getElementById('ovbDbLakeSilver'); const b = document.getElementById('ovbLakeSilver');"
            " return a && b && /\\d/.test(a.textContent) && /\\d/.test(b.textContent) && /\\d/.test((document.getElementById('ovbDbStores')||{}).textContent||''); }",
            timeout=30000)
    except Exception:
        pass
    await pg.wait_for_timeout(2500)
    p = await pg.evaluate(PROBE)
    res["probe"] = p

    snap = exp["snap"]
    s = snap["silver"]
    exp_silver = fnum(s["active_unique"]) + "건"
    exp_usable = fnum(s["email_usable"]) + "건"

    check("① 통합 DB 자산 카드 제목", p.get("card1Title") == "통합 DB 자산", p.get("card1Title"))
    check("① Global Lake 요약 박스 존재", p.get("boxExists") is True, p.get("boxExists"))
    db_stores_n = digits(p.get("dbStores"))
    check("① 운영 DB 정본 숫자 = 실 API unified_total", str(db_stores_n) in [str(exp["uni_before"]), str(exp["uni_after"])],
          f'{p.get("dbStores")} vs {exp["uni_before"]}/{exp["uni_after"]}')
    check("① Lake 정제(Silver 고유) = 스냅샷 active_unique", p.get("dbLakeSilver") == exp_silver, f'{p.get("dbLakeSilver")} vs {exp_silver}')
    check("① 즉시사용 이메일 = 스냅샷 email_usable", p.get("dbLakeUsable") == exp_usable, f'{p.get("dbLakeUsable")} vs {exp_usable}')
    exp_sum = db_stores_n + int(s["active_unique"])
    exp_sum_txt = "≈ " + f"{exp_sum / 1e8:.2f}" + "억"
    note = p.get("dbLakeNote") or ""
    check("① 단순 합산 참고치 ≈ 3.1억 표시", exp_sum_txt in note and "단순 합산 참고치" in note, f"{note} | exp {exp_sum_txt}")
    check("① 정직한 라벨(교차 중복 미제거 · 운영 DB 정본과 별도)", "교차 중복 미제거" in note and "운영 DB 정본과 별도" in note, note)
    check("① 산식 툴팁 정확", fnum(db_stores_n) in (p.get("dbLakeNoteTitle") or "") and fnum(s["active_unique"]) in (p.get("dbLakeNoteTitle") or "")
          and fnum(exp_sum) in (p.get("dbLakeNoteTitle") or "") and "교차 중복 미제거" in (p.get("dbLakeNoteTitle") or ""), p.get("dbLakeNoteTitle"))
    check("⑤ Global Lake 카드 제목", "Global Lake" in (p.get("card5Title") or ""), p.get("card5Title"))
    check("⑤ Silver 값 = 스냅샷 active_unique", p.get("lakeSilver") == exp_silver, f'{p.get("lakeSilver")} vs {exp_silver}')
    check("⑤ Silver 서브라인에 즉시사용 표시", f"즉시사용 {fnum(s['email_usable'])}" in (p.get("lakeSilverSub") or ""), p.get("lakeSilverSub"))
    check("①·⑤ Silver 값 일치", p.get("dbLakeSilver") == p.get("lakeSilver"), f'{p.get("dbLakeSilver")} vs {p.get("lakeSilver")}')

    check("문서 가로 넘침 0px", p.get("overflow") == 0 and p.get("bodyOverflow") == 0, f'{p.get("overflow")} / {p.get("bodyOverflow")}')
    check("카드 ①·⑤ · 박스 가로 넘침 0px", (p.get("card1Overflow") or 0) <= 0 and (p.get("boxOverflow") or 0) <= 0 and (p.get("card5Overflow") or 0) <= 0,
          f'{p.get("card1Overflow")} / {p.get("boxOverflow")} / {p.get("card5Overflow")}')
    check("① 박스 셀 · ⑤ 단계 박스 화면 안", all(c["overflow"] <= 0 and c["right"] <= p["innerW"] and c["left"] >= 0 for c in p.get("cells", []))
          and all(st["overflow"] <= 0 and st["right"] <= p["innerW"] for st in p.get("steps", [])), (p.get("cells"), p.get("steps")))
    check("남은 {placeholder} 0", not p.get("placeholderLeft"), p.get("placeholderLeft"))

    # 스크린샷 — 카드 ①(지정 파일명) · 카드 ⑤ · 보드 상단
    await pg.evaluate("() => { const el = document.querySelector('#ovBoard .ovb-card.a1'); const h = document.querySelector('header.top'); const hh = h ? h.getBoundingClientRect().height : 0; const top = el.getBoundingClientRect().top + window.scrollY; window.scrollTo(0, Math.max(0, top - hh - 12)); }")
    await pg.wait_for_timeout(400)
    await pg.screenshot(path=os.path.join(OUT, f"admin-db-board-live-{tag}.png"))
    el1 = await pg.query_selector("#ovBoard .ovb-card.a1")
    if el1:
        await el1.screenshot(path=os.path.join(OUT, f"admin-db-card1-live-{tag}.png"))
    res["screenshotCard1"] = os.path.join(OUT, f"admin-db-card1-live-{tag}.png")
    el5 = await pg.query_selector("#ovbLake")
    if el5:
        await el5.scroll_into_view_if_needed()
        await pg.wait_for_timeout(300)
        await el5.screenshot(path=os.path.join(OUT, f"admin-db-card5-live-{tag}.png"))
    res["screenshotCard5"] = os.path.join(OUT, f"admin-db-card5-live-{tag}.png")

    # EN 전환 확인 후 KO 복귀
    await pg.select_option("#adminLang", "en")
    await pg.wait_for_timeout(700)
    pen = await pg.evaluate(PROBE)
    check("EN 전환: ① 라벨·참고치 · ⑤ 즉시사용",
          "Simple-sum reference" in (pen.get("dbLakeNote") or "") and "cross-duplicates not removed" in (pen.get("dbLakeNote") or "")
          and f"usable now {fnum(s['email_usable'])}" in (pen.get("lakeSilverSub") or "") and pen.get("overflow") == 0,
          (pen.get("dbLakeNote"), pen.get("lakeSilverSub"), pen.get("overflow")))
    await pg.select_option("#adminLang", "ko")
    await pg.wait_for_timeout(400)

    res["errors"] = errors[:10]
    check("콘솔 오류 0", len([e for e in errors if e.startswith("console")]) == 0, errors[:5])
    check("페이지 오류 0", len([e for e in errors if e.startswith("pageerror")]) == 0, errors[:5])
    await ctx.close()
    return res


async def main():
    snap = fetch_json(SNAP_URL)
    st_before = fetch_json(STATS_URL)
    out = {"checks": [], "runs": []}
    async with async_playwright() as pw:
        browser = await pw.chromium.launch()
        try:
            st_after = fetch_json(STATS_URL)
        except Exception:
            st_after = st_before
        exp = {"snap": snap, "uni_before": st_before.get("unified_total"), "uni_after": st_after.get("unified_total")}
        out["snapshot_generated_at"] = snap.get("generated_at")
        out["unified_total_before"] = st_before.get("unified_total")
        out["unified_total_after"] = st_after.get("unified_total")
        try:
            for w, h, tag in [(1440, 900, "1440"), (390, 844, "390")]:
                out["runs"].append(await run(browser, w, h, tag, exp))
        finally:
            await browser.close()
    total = sum(len(r["checks"]) for r in out["runs"])
    fails = [f"[{r['tag']}] {n}" for r in out["runs"] for n in r["fail"]]
    summary = {"ok": not fails, "checks": total, "fails": fails, **{k: out[k] for k in out if k != "runs"}, "runs": out["runs"]}
    with open(RESULT, "w", encoding="utf-8") as f:
        json.dump(summary, f, ensure_ascii=False, indent=1)
    print(json.dumps({"ok": summary["ok"], "checks": total, "fails": fails, "snapshot_generated_at": snap.get("generated_at"),
                      "unified_total": [st_before.get("unified_total"), st_after.get("unified_total")],
                      "result": RESULT}, ensure_ascii=False))
    raise SystemExit(0 if not fails else 1)


if __name__ == "__main__":
    asyncio.run(main())
