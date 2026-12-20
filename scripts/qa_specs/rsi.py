"""검수미 v2.0 — RSI 자기 치유(Self-Healing) 파이프라인.

FAIL/WARN 을 두 등급으로 분류해 처방 큐(rsi_queue.json/md)를 만든다.
  A등급 (auto / Low-Risk)  : 순수 UI·CSS·정적 파일 결함 — 버튼 잘림, 모바일 가로 넘침,
                             본문 중복 로그인 배너, 미번역 i18n 키/한글 잔존, 깨진 이미지,
                             ☰ 서랍·언어 드롭다운 누락, 버튼 무반응(dead), sitemap 누락.
                             → 정기 워커가 즉시 자동 수정 서브에이전트/스크립트로 고치고 재실행으로 PASS 확인.
  B등급 (approval / High-Risk): 결제·과금·법률/약관·권한/인증·관리자·API/DB 스키마·삭제·외부 발송·
                             SSO/세션 정책 — 반드시 의장 승인 대기(절대 임의 수정 금지).

한 번 고친 결함은 `qa_specs/recurrence_rules.json` 에 재발 방지 체크로 편입한다.
(스펙 엔진이 실행 때마다 자동으로 읽어 `site:spec#recur_<id>` 로 검사한다.)
"""
from __future__ import annotations

import json
import os
import re
from datetime import datetime, timezone, timedelta

HERE = os.path.dirname(os.path.abspath(__file__))
RECURRENCE_FILE = os.path.join(HERE, "recurrence_rules.json")
TZ = timezone(timedelta(hours=7))

SITE_REPO = {
    "aidodo": "work/aidodo-deploy",
    "kamf": "work/kamf-aidodo",
    "job": "work/job-aidodo",
    "pay": "work/pay-aidodo",
    "pro": "work/pro-aidodo",
    "trade": "work/trade-aidodo",
    "cloud": "work/kr-ax-cloud",
    "b2b": "work/b2b-aidodo",
    "bpo": "work/kr-ai-bpo/web",
    "axc": "work/axc-aidodo",
    "geo": "work/geo-aidodo",
    "showcase": "work/showcase-aidodo",
    "cs": "work/cs-aidodo",
}

# A등급(자가 치유 가능) 체크 화이트리스트 — 순수 UI/정적 파일/CSS/i18n
A_EXACT = {"btn_clip", "overflow_x", "dup_auth_box", "occlusion", "broken_img", "i18n_key",
           "xcheck:dead_links", "asset_sitemap"}
A_SUFFIX = ("#drawer", "#lang_single", "#sweep_buttons", "#asset_sitemap")
# B등급(승인 필요) 키워드 — 하나라도 걸리면 무조건 B
B_KEYWORDS = re.compile(
    r"결제|과금|수수료|요금|가격|환불|정산|세금|법률|법적|약관|개인정보|동의|권한|인증|보안|관리자|ADMIN|계정|"
    r"세션|SSO|로그인|비밀번호|DB|스키마|삭제|외부|메일|발송|API|계약|견적|신청|승인|청구|구독|환율|송금|"
    r"legal|auth|admin|sso|session|schema|delete|payment|billing|fee|consent|privacy", re.I)

LAYER_FIX = {
    "btn_clip": ("CSS overflow/width 수정 — 잘린 컨트롤의 부모 overflow·flex-wrap·min-width 점검",
                 "output/build/css-unclip"),
}


def _now():
    return datetime.now(TZ).strftime("%Y-%m-%d %H:%M:%S %z")


def classify_issue(issue: dict, shots: list | None = None) -> dict:
    site = issue.get("site", "")
    check = issue.get("check", "") or issue.get("id", "")
    label = issue.get("label", "")
    detail = issue.get("detail", "")
    text = f"{check} {label} {detail}"
    is_a = False
    if check in A_EXACT or check.startswith("lang:"):
        is_a = True
    elif any(check.endswith(suf) or check.endswith(":" + suf.split("#")[-1]) and ("#"+suf.split("#")[-1]) == suf for suf in A_SUFFIX):
        is_a = True
    elif any(check.endswith(suf) for suf in A_SUFFIX):
        is_a = True
    if "sitemap" in check.lower():
        is_a = True
    # 고위험 키워드가 하나라도 보이면 A라도 B로 격상
    if B_KEYWORDS.search(text) and not (check in A_EXACT or check.startswith("lang:")):
        is_a = False
    if B_KEYWORDS.search(text) and check in ("dup_auth_box", "btn_clip", "overflow_x", "occlusion", "i18n_key", "broken_img"):
        # UI 계열 체크 자체는 B 키워드(로그인 배너 등)가 본문 설명에 있어도 A 유지
        is_a = True
    if check.startswith("lang:"):
        is_a = True
    grade = "A" if is_a else "B"
    # 원인 추정 파일·셀렉터
    selector = ""
    m = re.search(r"(#[A-Za-z0-9_\-]+|\.[A-Za-z][A-Za-z0-9_\-]+|\[[a-z\-]+=?[^\]]*\])", detail or "")
    if m:
        selector = m.group(1)
    repo = SITE_REPO.get(site, "work/kr-ax-cloud")
    if site == "xcheck":
        repo = "work/aidodo-deploy (+13개 플랫폼)"
    files = [f"{repo}/index.html"]
    if site in ("cloud",):
        files = ["work/kr-ax-cloud/index.html", "work/kr-ax-cloud/account/index.html", "work/kr-ax-cloud/assets/account-widget.js"]
    if site in ("kamf",):
        files = ["work/kamf-aidodo/index.html", "work/kamf-aidodo/my/index.html"]
    if site in ("bpo",):
        files = ["work/kr-ai-bpo/web/index.html"]
    return {
        "grade": grade,
        "category": _category(check, label),
        "auto_fix_allowed": grade == "A",
        "repo": repo,
        "files_guess": files,
        "selector": selector,
        "evidence_shots": [s for s in (shots or []) if f"-{site}." in s or f"/{site}" in s][:4],
        "fix_hint": " ".join(LAYER_FIX.get(check, ("정적 UI/CSS/i18n 수정 후 qa-auth-watcher 재실행으로 PASS 확인", ""))[0:1]).strip(),
        "verify_cmd": f"python3 work/kr-ax-cloud/scripts/qa-auth-watcher.py --sites {site} --states {issue.get('state', 'guest')} --viewports {issue.get('viewport', '1440')}" if site in SITE_REPO else "python3 work/kr-ax-cloud/scripts/qa-auth-watcher.py --only-xcheck",
    }


def _category(check: str, label: str) -> str:
    if check in ("btn_clip",):
        return "UI-버튼잘림"
    if check == "overflow_x":
        return "UI-가로넘침"
    if check == "dup_auth_box":
        return "UI-중복로그인박스"
    if check == "occlusion":
        return "UI-모바일가림"
    if check == "broken_img":
        return "정적-깨진이미지"
    if check == "i18n_key" or check.startswith("lang:"):
        return "i18n-번역누락"
    if "sitemap" in check.lower():
        return "정적-sitemap"
    if check.endswith("#drawer"):
        return "UI-드로어"
    if check.endswith("#lang_single"):
        return "UI-언어드롭다운"
    if check.endswith("#sweep_buttons"):
        return "UI-버튼무반응"
    if check.startswith("lang:"):
        return "i18n-한글잔존"
    return "기능·연동·권한"


def build_queue(report: dict, out_dir: str) -> dict:
    """report['summary']['issues'] 에서 FAIL/WARN → RSI 처방 큐 생성."""
    issues = (report.get("summary") or {}).get("issues") or []
    meta = report.get("meta") or {}
    shots = [os.path.join("/workspace", p) if not os.path.isabs(p) else p for p in (meta.get("shots") or [])]
    items, seen = [], set()
    for i in issues:
        if i.get("status") not in ("FAIL", "WARN"):
            continue
        cid = i.get("check") or i.get("id", "")
        key = f"{i.get('site')}:{i.get('state')}:{i.get('viewport')}:{cid}"
        if key in seen:
            continue
        seen.add(key)
        rec = classify_issue(i, shots)
        items.append({
            "key": key,
            "status": "open",
            "first_seen": _now(),
            "site": i.get("site"), "state": i.get("state"), "viewport": i.get("viewport"),
            "check": cid, "label": i.get("label"), "detail": i.get("detail"),
            "severity": i.get("status"),
            **rec,
        })
    items.sort(key=lambda x: (0 if x["grade"] == "A" else 1, x["site"] or "", x["check"] or ""))
    a = [x for x in items if x["grade"] == "A"]
    b = [x for x in items if x["grade"] == "B"]
    queue = {
        "version": "2.0.0",
        "generated_at": _now(),
        "run_version": meta.get("version"),
        "run_started_local": meta.get("started_local"),
        "summary": {"total": len(items), "A_auto_fixable": len(a), "B_approval_required": len(b),
                    "fail": sum(1 for x in items if x["severity"] == "FAIL"),
                    "warn": sum(1 for x in items if x["severity"] == "WARN")},
        "policy": {
            "A": "순수 UI/CSS/정적/i18n — 정기 워커가 즉시 자동 수정 → qa-auth-watcher 재실행 PASS 확인 → 재발 방지 스펙 편입",
            "B": "결제·과금·법률·권한/인증·관리자·DB스키마·삭제·외부발송 — 의장 승인 전 절대 수정 금지",
        },
        "items": items,
    }
    try:
        os.makedirs(out_dir, exist_ok=True)
        jp = os.path.join(out_dir, "rsi_queue.json")
        with open(jp + ".tmp", "w", encoding="utf-8") as f:
            json.dump(queue, f, ensure_ascii=False, indent=1)
        os.replace(jp + ".tmp", jp)
        with open(os.path.join(out_dir, "rsi_queue.md"), "w", encoding="utf-8") as f:
            f.write(render_queue_md(queue))
    except Exception as e:  # noqa: BLE001
        queue["write_error"] = str(e)[:150]
    return queue


def render_queue_md(q: dict) -> str:
    s = q["summary"]
    lines = ["# ♻️ 검수미 v2.0 — RSI 자기 치유 처방 큐", "",
             f"- 생성: {q['generated_at']} · 실행 {q.get('run_started_local')} · 검사 엔진 v{q.get('run_version')}",
             f"- 총 {s['total']}건 · **A등급 자가 치유 {s['A_auto_fixable']}건** · B등급 의장 승인 대기 {s['B_approval_required']}건 (FAIL {s['fail']} / WARN {s['warn']})",
             "", "- 정책: A = 순수 UI·CSS·정적·i18n(즉시 자동 수정 → 재실행 PASS 확인 → 재발 방지 스펙 편입) · B = 결제·과금·법률·권한/인증·관리자·DB·삭제·외부발송(절대 임의 수정 금지)", ""]
    for grade, title in (("A", "## A등급 — 자가 치유 대상 (Low-Risk)"), ("B", "## B등급 — 의장 승인 대기 (High-Risk)")):
        rows = [x for x in q["items"] if x["grade"] == grade]
        lines.append(title)
        lines.append("")
        if not rows:
            lines.append("- 없음")
            lines.append("")
            continue
        for x in rows[:30]:
            lines.append(f"- **[{x['site']} · {x['state']} · {x['viewport']}]** `{x['check']}` ({x['category']}, {x['severity']}) — {x['label']} — {str(x['detail'])[:140]}")
            lines.append(f"  - 원인 추정: `{x['repo']}` {', '.join(os.path.basename(f) for f in x['files_guess'])}" + (f" · selector `{x['selector']}`" if x['selector'] else "") + f" · 재검증: `{x['verify_cmd']}`")
        lines.append("")
    return "\n".join(lines)


# ── 재발 방지 스펙 자동 편입 ─────────────────────────────────────────────
def load_recurrence() -> dict:
    try:
        with open(RECURRENCE_FILE, encoding="utf-8") as f:
            d = json.load(f)
        return d if isinstance(d, dict) else {"rules": []}
    except Exception:
        return {"rules": []}


def promote_recurrence(items: list, note: str = "") -> dict:
    """치유 완료된 A등급 결함을 재발 방지 규칙으로 qa_specs/recurrence_rules.json 에 편입.

    items: [{site, rule_id, kind, ...rule fields...}] — 같은 id 는 중복 편입하지 않는다.
    """
    cur = load_recurrence()
    rules = cur.get("rules") or []
    have = {r.get("id") for r in rules}
    added = []
    for it in items or []:
        rid = it.get("id")
        if not rid:
            continue
        full = "recur_" + rid.replace("recur_", "")
        if full in have:
            continue
        r = {**it, "id": full, "origin": "recurrence", "added_at": _now(), "note": note or "치유된 결함 재발 방지 체크"}
        r.setdefault("states", ["guest", "worker", "owner"])
        r.setdefault("viewports", ["1440", "390"])
        r.setdefault("level", "FAIL")
        rules.append(r)
        have.add(full)
        added.append(full)
    cur["rules"] = rules
    cur["version"] = "2.0.0"
    cur["updated_at"] = _now()
    os.makedirs(os.path.dirname(RECURRENCE_FILE), exist_ok=True)
    with open(RECURRENCE_FILE + ".tmp", "w", encoding="utf-8") as f:
        json.dump(cur, f, ensure_ascii=False, indent=1)
    os.replace(RECURRENCE_FILE + ".tmp", RECURRENCE_FILE)
    return {"added": added, "total": len(rules)}
