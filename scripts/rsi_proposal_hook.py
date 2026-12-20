#!/usr/bin/env python3
"""♻️ AIDODO 실수 노트(Mistake Notebook) · 일일 버전 기록(versions) · RSI 유입 헬퍼.

기존 RSI 승인 흐름(/v1/dodo/rsi/proposals)은 그대로 두고, 직원(판크 명함 61명)과
워커(캐미·캐리·영실이·보내미·검수미·가르미)의 일일 실수를 `/v1/dodo/rsi/mistakes` 에
개체(actor)·영역(domain)별로 누적한다. 수정 후 검증기(재시험·재순회)를 통과하면
`/v1/dodo/rsi/versions` 에 날짜 버전(v2026.12.20-1)으로 승격, 미달 시 롤백을 기록한다.

사용 예:
  # 상시 QA(검수미) latest.json → 실수 노트(qa) + 검수미 지표
  python3 scripts/rsi_proposal_hook.py --from-qa

  # 가르미×에듀 결과 JSON → 직원 61명 명부 + 실수 노트(education) + 가르미 지표
  python3 scripts/rsi_proposal_hook.py --from-edu

  # 영업·데이터 워커(캐미·캐리·영실이·보내미) 지표 + 수집 타임아웃 실수 노트(sales)
  python3 scripts/rsi_proposal_hook.py --from-sales

  # 자정 공지(00:00)·회의 등에서 임의의 실수/버전 기록 (JSON 문자열 또는 파일)
  python3 scripts/rsi_proposal_hook.py --mistake-json '{"domain":"process","actor":{"kind":"worker","key":"godori","name":"고도리"},"title":"협의 병목","detail":"..."}'
  python3 scripts/rsi_proposal_hook.py --version-json '{"domain":"qa","actor":{"kind":"worker","key":"geomsumi","name":"검수미"},"title":"...","verify":{"by":"재순회","passed":true},"after_state":{"text":"재순회 PASS","verified":true}}'
  python3 scripts/rsi_proposal_hook.py --json-file /path/payload.json   # {"mistakes":[...],"versions":[...]}

  # (선택) 같은 FAIL 을 기존 RSI 개선 후보로도 올리기: --with-proposals
환경변수: PLATFORM_ADMIN_KEY (필수), RSI_API_BASE (기본 https://api.aidodo.kr)
"""
from __future__ import annotations

import argparse
import glob
import json
import os
import sys
import urllib.error
import urllib.request
from datetime import datetime, timezone

BASE = os.environ.get("RSI_API_BASE", "https://api.aidodo.kr").rstrip("/")
KEY = os.environ.get("PLATFORM_ADMIN_KEY", "").strip()
ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
DEFAULT_QA = os.path.join(ROOT, "qa", "auth-watcher", "latest.json")
EDU_DIR = os.path.abspath(os.path.join(ROOT, "..", "gareumi", "state"))


def post(path: str, body: dict, timeout: int = 40) -> tuple[int, dict]:
    data = json.dumps(body, ensure_ascii=False).encode("utf-8")
    req = urllib.request.Request(BASE + path, data=data, method="POST", headers={
        "Content-Type": "application/json", "X-Admin-Key": KEY,
    })
    try:
        with urllib.request.urlopen(req, timeout=timeout) as r:
            raw = r.read().decode("utf-8", "replace")
            return r.status, json.loads(raw) if raw else {}
    except urllib.error.HTTPError as e:
        raw = e.read().decode("utf-8", "replace")
        try:
            return e.code, json.loads(raw)
        except Exception:
            return e.code, {"error": raw[:300]}


def get(path: str, timeout: int = 40) -> dict:
    req = urllib.request.Request(BASE + path, headers={"X-Admin-Key": KEY})
    with urllib.request.urlopen(req, timeout=timeout) as r:
        return json.loads(r.read().decode("utf-8", "replace"))


def short(s, n=240):
    s = " ".join(str(s or "").split())
    return s if len(s) <= n else s[: n - 1] + "…"


def post_mistakes(items: list, dry: bool) -> dict:
    if dry or not items:
        return {"created": 0, "updated": 0, "count": len(items)}
    code, res = post("/v1/dodo/rsi/mistakes", {"items": items})
    if code not in (200, 201) or not res.get("ok"):
        return {"error": res.get("error") or f"HTTP {code}", "count": len(items)}
    return {"created": res.get("created", 0), "updated": res.get("updated", 0), "count": len(items)}


# ── 1) 상시 QA 워커(검수미) ───────────────────────────────────────────────

def run_qa(path: str, dry: bool, is_test: bool, quiet: bool, with_proposals: bool) -> dict:
    d = json.load(open(path, encoding="utf-8"))
    meta = d.get("meta") or {}
    s = d.get("summary") or {}
    issues = [i for i in (s.get("issues") or []) if i.get("status") == "FAIL"]
    groups: dict[str, list] = {}
    for i in issues:
        groups.setdefault(f"{i.get('site')}:{i.get('check')}", []).append(i)
    out = {"source": "qa", "file": path, "status": s.get("status"), "checks": s.get("checks"), "fail": s.get("fail"), "warn": s.get("warn"),
           "groups": len(groups), "mistakes": 0, "proposals_created": 0, "proposals_existing": 0, "failed": 0, "api_calls": 0, "items": []}
    finished = meta.get("finished_at") or datetime.now(timezone.utc).isoformat()
    day = finished[:10]
    mistakes = []
    for k, arr in groups.items():
        site, check = k.split(":", 1)
        check_short = check[len(site) + 1:] if check.startswith(site + ":") else check
        locs = sorted({f"{x.get('state')}/{x.get('viewport')}" for x in arr})
        label = arr[0].get("label") or check
        detail = arr[0].get("detail") or ""
        title = short(f"[상시 QA FAIL] {site} · {label} — {', '.join(locs[:4])}", 150)
        mistakes.append({
            "day": day, "source_kind": "qa_watcher", "domain": "qa",
            "actor": {"kind": "worker", "key": "geomsumi", "name": "검수미", "role": "상시 QA·로그인 검수 워커"},
            "title": title, "detail": short(f"{detail} ({len(arr)}곳: {', '.join(locs)})", 600),
            "severity": "high" if any(x.get("check") == "pageerror" for x in arr) else "medium",
            "metric": {"name": "FAIL 검사", "value": len(arr)}, "dedupe_key": f"qa:{site}:{check_short}",
            "evidence_ref": f"qa-watcher:{finished}", "at": finished,
        })
        if with_proposals:
            body = {
                "source_kind": "qa_watcher", "domain": "qa", "dedupe_key": f"qa:{site}:{check_short}",
                "title": title, "summary": short(detail or label, 600),
                "before_state": {"text": f"{label} — {detail} ({len(arr)}곳: {', '.join(locs)})", "source": "상시 QA 워커(검수미) qa/auth-watcher/latest.json", "ref": finished, "observed_at": finished},
                "details": [{"site": x.get("site"), "state": x.get("state"), "viewport": x.get("viewport"), "check": x.get("check"), "label": x.get("label"), "status": x.get("status"), "detail": short(x.get("detail"), 280)} for x in arr[:20]],
                "actor": {"kind": "worker", "key": "geomsumi", "name": "검수미", "role": "상시 QA·로그인 검수 워커"},
                "ref": f"qa-watcher:{finished}", "is_test": bool(is_test or meta.get("test")), "visibility": "internal",
            }
            if dry:
                out["items"].append({"proposal": title})
            else:
                code, res = post("/v1/dodo/rsi/proposals", body)
                out["api_calls"] += 1
                if code in (200, 201) and res.get("ok"):
                    out["proposals_created" if res.get("created") else "proposals_existing"] += 1
                else:
                    out["failed"] += 1
    mr = post_mistakes(mistakes, dry)
    out["mistakes"] = mr.get("count", 0)
    out["mistake_created"] = mr.get("created", 0)
    out["mistake_updated"] = mr.get("updated", 0)
    if mr.get("error"):
        out["failed"] += 1
        out["mistake_error"] = mr["error"]

    checks = int(s.get("checks") or 0)
    passed = int(s.get("pass") or 0)
    worker = {
        "code": "geomsumi", "name": "검수미", "role": "상시 QA·로그인 검수 워커", "domain": "qa",
        "stats": {"checks": checks, "pass": passed, "warn": int(s.get("warn") or 0), "fail": int(s.get("fail") or 0),
                  "pass_rate_pct": round(passed * 100.0 / checks, 1) if checks else None, "fail_groups": len(groups)},
        "summary": f"검사 {checks} · PASS {passed} · WARN {s.get('warn', 0)} · FAIL {s.get('fail', 0)} · FAIL그룹 {len(groups)}",
        "checked_at": finished,
    }
    if not dry:
        code, res = post("/v1/dodo/rsi/actors/roster", {"workers": [worker], "sources": {"qa_watcher": path}})
        out["api_calls"] += 1
        out["roster"] = code, res.get("updated_at")
    return out


# ── 2) 가르미×에듀 ────────────────────────────────────────────────────────

def latest_edu(directory: str):
    """가장 많은 결과를 담은 완료 회차를 고른다(진행 중 부분 저장 파일은 건너뜀). 직전 비교용은 그 다음 회차."""
    files = sorted(glob.glob(os.path.join(directory, "edu-*.json")))
    cand = []
    for f in files:
        try:
            j = json.load(open(f, encoding="utf-8"))
            if isinstance(j, dict) and isinstance(j.get("results"), list) and j.get("results"):
                cand.append((os.path.getmtime(f), f, len(j["results"])))
        except Exception:
            continue
    if not cand:
        return None, None
    cand.sort(key=lambda x: (-x[2], -x[0]))
    best = cand[0]
    prev = next((c[1] for c in cand[1:] if c[2] >= max(5, int(best[2] * 0.6))), None)
    return best[1], prev


def run_edu(path: str | None, dry: bool, is_test: bool, quiet: bool, with_proposals: bool) -> dict:
    if not path:
        path, prev = latest_edu(EDU_DIR)
    else:
        prev = latest_edu(os.path.dirname(path))[1]
        if prev == path:
            prev = None
    if not path or not os.path.exists(path):
        return {"source": "edu", "error": f"edu json not found in {EDU_DIR}"}
    d = json.load(open(path, encoding="utf-8"))
    results = d.get("results") or []
    at = d.get("at") or datetime.now(timezone.utc).isoformat()
    day = at[:10]
    prev_scores = {}
    if prev and os.path.exists(prev):
        try:
            pj = json.load(open(prev, encoding="utf-8"))
            for r in pj.get("results") or []:
                prev_scores[r.get("cardId") or r.get("name")] = r.get("score")
        except Exception:
            pass

    out = {"source": "edu", "file": path, "prev": prev, "cards": len(results), "passed": d.get("passed"), "avgScore": d.get("avgScore"),
           "flagged": 0, "mistakes": 0, "mistake_created": 0, "mistake_updated": 0, "proposals_created": 0, "proposals_existing": 0, "failed": 0, "api_calls": 0}

    employees, mistakes, proposal_bodies = [], [], []
    for r in results:
        oa = r.get("ontology_audit") or {}
        verdict = oa.get("verdict") or ("pass" if not oa else None)
        findings = oa.get("findings") or []
        missing = []
        for q in r.get("questions") or []:
            for m in (q.get("missing") or []):
                missing.append(m if isinstance(m, str) else (m.get("label") or m.get("group") or str(m)))
        score = r.get("score")
        prev_score = prev_scores.get(r.get("cardId") or r.get("name"))
        delta = None if prev_score is None or score is None else score - prev_score
        flags = [short(f.get("message"), 120) for f in findings if f.get("message")]
        if not flags and missing:
            flags = ["필수 체크 누락: " + ", ".join(missing[:3])]
        employees.append({
            "card_id": r.get("cardId"), "name": r.get("name"), "role": r.get("title"), "area": r.get("area"), "dept": r.get("dept"),
            "score": score, "grade": r.get("grade"), "passed": bool(r.get("pass", True)), "score_delta": delta,
            "ontology_verdict": verdict, "flags": flags[:6], "checked_at": at,
        })
        is_flagged = (score is not None and score < 100) or (r.get("pass") is False) or verdict in ("warn", "fail") or bool(missing)
        if not is_flagged:
            continue
        out["flagged"] += 1
        name = r.get("name") or r.get("cardId")
        title = short(f"[가르미×에듀 감점] {name} — {score}점 · {r.get('grade') or ''}등급 · 온톨로지 복기 {verdict or '없음'}", 150)
        detail = (f"일일 시험 {score}점 · 통과 {r.get('pass')} · 필수 체크 누락 {len(missing)}건"
                  + (f" · 온톨로지 복기 {verdict}({oa.get('score')}점 · findings {len(findings)}건)" if oa else "")
                  + (f" — {' / '.join(flags[:2])}" if flags else ""))
        actor = {"kind": "employee", "card_id": r.get("cardId"), "name": r.get("name"), "role": r.get("title")}
        metric = {"name": "가르미·에듀 점수", "value": score}
        if delta is not None:
            metric["delta"] = delta
        mistakes.append({
            "day": day, "source_kind": "gareumi_edu", "domain": "education", "actor": actor,
            "title": title, "detail": short(detail, 700),
            "severity": "high" if (verdict == "fail" or (score is not None and score < 100)) else "low",
            "metric": metric, "dedupe_key": f"edu:{r.get('cardId') or name}",
            "evidence_ref": f"gareumi-edu:{at}", "at": at,
        })
        if with_proposals:
            proposal_bodies.append({
                "source_kind": "gareumi_edu", "domain": "education", "dedupe_key": f"edu:{r.get('cardId') or name}",
                "title": title, "summary": short(flags[0] if flags else f"{score}점 · 필수 체크 누락 {len(missing)}건", 600),
                "before_state": {"text": detail, "source": "가르미×에듀 일일 시험", "ref": f"edu:{at}", "observed_at": at},
                "details": ([{"rule_id": f.get("rule_id"), "severity": f.get("severity"), "message": short(f.get("message"), 240)} for f in findings[:10]]
                            + ([{"label": "필수 체크 누락", "detail": ", ".join(missing[:8])}] if missing else [])),
                "actor": actor, "ref": f"gareumi-edu:{at}", "is_test": bool(is_test), "visibility": "internal",
            })

    cards = len(results)
    worker_gareumi = {
        "code": "gareumi", "name": "가르미", "role": "학습·재교육·시험 워커", "domain": "education",
        "stats": {"cards": cards, "passed": int(d.get("passed") or 0), "avg_score": d.get("avgScore"),
                  "ontology_flagged": int(d.get("ontology_flagged") or 0), "ontology_blocked": int(d.get("ontology_blocked") or 0),
                  "deducted": out["flagged"],
                  "pass_rate_pct": round((d.get("passed") or 0) * 100.0 / cards, 1) if cards else 0},
        "summary": f"{cards}장 · 통과 {d.get('passed')}장 · 평균 {d.get('avgScore')}점 · 온톨로지 복기 flag {d.get('ontology_flagged', 0)}장 · 감점·flag {out['flagged']}명",
        "checked_at": at,
    }
    if not dry:
        code, res = post("/v1/dodo/rsi/actors/roster", {"employees": employees, "workers": [worker_gareumi], "sources": {"gareumi_edu": path}})
        out["api_calls"] += 1
        out["roster"] = {"code": code, "employees": res.get("employees"), "workers": res.get("workers"), "updated_at": res.get("updated_at")}

    mr = post_mistakes(mistakes, dry)
    out["mistakes"] = mr.get("count", 0)
    out["mistake_created"] = mr.get("created", 0)
    out["mistake_updated"] = mr.get("updated", 0)
    if mr.get("error"):
        out["failed"] += 1
        out["mistake_error"] = mr["error"]

    if with_proposals and proposal_bodies:
        for body in proposal_bodies:
            if dry:
                out["items"] = out.get("items", []) + [{"proposal": body["title"]}]
                continue
            code, res = post("/v1/dodo/rsi/proposals", body)
            out["api_calls"] += 1
            if code in (200, 201) and res.get("ok"):
                out["proposals_created" if res.get("created") else "proposals_existing"] += 1
            else:
                out["failed"] += 1
    return out


# ── 3) 영업·데이터 (캐미·캐리·영실이·보내미) ─────────────────────────────

def run_sales(mining_path: str | None, outreach_path: str | None, dry: bool, is_test: bool, quiet: bool, with_proposals: bool) -> dict:
    mining = json.load(open(mining_path, encoding="utf-8")) if mining_path else get("/v1/platform/mining/status")
    outreach = json.load(open(outreach_path, encoding="utf-8")) if outreach_path else get("/v1/platform/outreach/status")
    out = {"source": "sales", "mistakes": 0, "mistake_created": 0, "mistake_updated": 0, "proposals_created": 0, "proposals_existing": 0, "failed": 0, "api_calls": 0}

    runs = mining.get("runs") or []
    err_runs: dict[str, list] = {}
    ok_runs = 0
    for r in runs:
        err = (r.get("error") or "").strip()
        if err:
            err_runs.setdefault(err, []).append(r)
        else:
            ok_runs += 1
    msum = mining.get("summary") or {}
    pool = msum.get("overture_pool") or {}
    worker = mining.get("worker") or {}
    day_stats = worker.get("day") or {}
    at = mining.get("time") or datetime.now(timezone.utc).isoformat()
    day = at[:10]
    cami_stats = {
        "runs_recent": len(runs), "error_runs": sum(len(v) for v in err_runs.values()), "ok_runs": ok_runs,
        "overture_pending": pool.get("pending"), "overture_done": pool.get("done"), "overture_failed": pool.get("failed"),
        "day_stored": day_stats.get("stored"), "day_enriched": day_stats.get("enriched"), "worker_count": worker.get("worker_count"),
    }
    mistakes, proposal_bodies = [], []
    for err, arr in err_runs.items():
        targets = [f"{((x.get('target') or {}).get('city') or '')} {x.get('entity_type') or ''}".strip() for x in arr]
        key = "timeout" if "timeout" in err.lower() else err.lower()[:40]
        title = short(f"[영업·데이터] 캐미 수집 오류 — {short(err, 70)} · {len(arr)}회 ({', '.join(targets[:3])})", 150)
        detail = f"캐미-권역 수집 run {len(arr)}회 오류: {err} · 대상 {', '.join(targets[:4])} · 예: {arr[0].get('summary')}"
        actor = {"kind": "worker", "key": "cami", "name": "캐미", "role": "발굴·수집 (캐미-권역 4워커)"}
        mistakes.append({
            "day": day, "source_kind": "outreach_agent", "domain": "sales", "actor": actor,
            "title": title, "detail": short(detail, 700), "severity": "medium",
            "metric": {"name": "수집 오류 run", "value": len(arr)}, "dedupe_key": f"sales:mining:{key}",
            "evidence_ref": f"mining:{at}", "at": at,
        })
        if with_proposals:
            proposal_bodies.append({
                "source_kind": "outreach_agent", "domain": "sales", "dedupe_key": f"sales:mining:{key}",
                "title": title, "summary": short(f"{err} — {len(arr)}회 반복 · 예: {arr[0].get('summary')}", 600),
                "before_state": {"text": detail, "source": "캐미 수집 상태 /v1/platform/mining/status runs", "ref": at, "observed_at": at},
                "details": [{"site": (x.get("target") or {}).get("city"), "check": x.get("entity_type"), "state": x.get("trigger"), "label": (x.get("target") or {}).get("id"), "detail": short(x.get("summary"), 240), "status": "FAIL"} for x in arr[:10]],
                "actor": actor, "ref": f"mining:{at}", "is_test": bool(is_test), "visibility": "internal",
            })

    counts = outreach.get("counts") or {}
    today = outreach.get("today") or {}
    wh = outreach.get("worker") or {}
    carry = outreach.get("carry_handoff") or {}
    workers = [
        {"code": "cami", "name": "캐미", "role": "발굴·수집 (캐미-권역 4워커)", "domain": "sales", "stats": cami_stats,
         "summary": f"최근 run {len(runs)}(오류 {cami_stats['error_runs']}) · Overture 잔여 {pool.get('pending')}·완료 {pool.get('done')}·실패 {pool.get('failed')} · 오늘 적재 {day_stats.get('stored')}·보강 {day_stats.get('enriched')}",
         "checked_at": at},
        {"code": "carry", "name": "캐리", "role": "연락처·SNS 추출·분류", "domain": "sales",
         "stats": {"handoff_total": carry.get("total"), **(carry.get("by_source") or {})},
         "summary": f"캐리 보강 리드 인계 {carry.get('total', 0)}건", "checked_at": outreach.get("time")},
        {"code": "youngsil", "name": "영실이", "role": "영업 실행·초안", "domain": "sales",
         "stats": {"queued": counts.get("total"), "sent_today": today.get("sent"), "daily_cap": today.get("cap")},
         "summary": f"대기 {counts.get('total', 0)}건 · 오늘 발송 {today.get('sent', 0)}/{today.get('cap', 0)}", "checked_at": outreach.get("time")},
        {"code": "bonaemi", "name": "보내미", "role": "발송·반송·수신거부 (5워커)", "domain": "sales",
         "stats": {"total": wh.get("total"), "active": wh.get("active"), "idle": wh.get("idle"), "mode": wh.get("mode")},
         "summary": f"보내미 {wh.get('total', 0)}명(활성 {wh.get('active', 0)}) · 모드 {wh.get('mode')}", "checked_at": wh.get("last_run_at")},
    ]
    if not dry:
        code, res = post("/v1/dodo/rsi/actors/roster", {"workers": workers, "sources": {"outreach_agent": os.path.basename(mining_path or "api:mining/status")}})
        out["api_calls"] += 1
        out["roster"] = code, res.get("updated_at")

    mr = post_mistakes(mistakes, dry)
    out["mistakes"] = mr.get("count", 0)
    out["mistake_created"] = mr.get("created", 0)
    out["mistake_updated"] = mr.get("updated", 0)
    if mr.get("error"):
        out["failed"] += 1
        out["mistake_error"] = mr["error"]

    if with_proposals:
        for body in proposal_bodies:
            if dry:
                out.setdefault("items", []).append({"proposal": body["title"]})
                continue
            code, res = post("/v1/dodo/rsi/proposals", body)
            out["api_calls"] += 1
            if code in (200, 201) and res.get("ok"):
                out["proposals_created" if res.get("created") else "proposals_existing"] += 1
            else:
                out["failed"] += 1
    return out


def run_collab(dry: bool, include_test: bool) -> dict:
    """도도 광장 TRACE 협업 누락·지연·정체를 감지해 실수 노트(collab)로 기록한다."""
    q = "/v1/dodo/rsi/collab-watch?include_test=1" if include_test else "/v1/dodo/rsi/collab-watch"
    d = get(q)
    issues = d.get("issues") or []
    out = {"source": "collab", "checked": (d.get("summary") or {}).get("consults_checked", 0), "issues": len(issues),
           "mistakes": 0, "mistake_created": 0, "mistake_updated": 0, "failed": 0}
    day = (d.get("time") or datetime.now(timezone.utc).isoformat())[:10]
    items = []
    for it in issues:
        root = it.get("root_id"); tr = it.get("trace_ref") or f"TRACE-{root}"
        flags = it.get("flags") or []
        if "unanswered" in flags:
            for md in (it.get("missing_divisions") or []):
                items.append({
                    "day": day, "source_kind": "collab_watch", "domain": "collab",
                    "actor": {"kind": "team", "key": f"div:{md.get('code')}", "name": f"{md.get('name') or md.get('code')} ({md.get('code')})", "role": "협조 본부 미응답"},
                    "title": short(f"[협업 누락] {tr} 협조 미응답 — {md.get('code')} {md.get('name') or ''}", 150),
                    "detail": short(f"{it.get('division_name') or ''} {it.get('employee_name') or ''} 발의 '{it.get('title')}' → 협조 요청 {md.get('code')} 미응답 · 의견 {it.get('opinions')}건 · 경과 {it.get('age_hours')}h · 상태 {it.get('status')}", 600),
                    "severity": "medium" if (it.get("idle_hours") or 0) >= 24 else "low",
                    "metric": {"name": "협조 미응답 본부", "value": len(it.get("missing_divisions") or [])},
                    "dedupe_key": f"collab:trace:{root}:unanswered:{md.get('code')}", "evidence_ref": tr, "at": it.get("last_at") or d.get("time"),
                })
        if "stalled" in flags:
            items.append({
                "day": day, "source_kind": "collab_watch", "domain": "collab",
                "actor": {"kind": "team", "key": f"div:{it.get('division_code') or 'ops'}", "name": f"{it.get('division_name') or '발의 본부'} ({it.get('division_code') or '-'})", "role": "협의 장기 정체(헛도는 협업)"},
                "title": short(f"[협업 정체] {tr} {it.get('idle_hours')}시간째 갱신 없음 — {it.get('title')}", 150),
                "detail": short(f"'{it.get('title')}' 이 {it.get('idle_hours')}시간 동안 '{it.get('status')}' 상태로 정체 · 의견 {it.get('opinions')}건 · 협조 대상 {', '.join(x.get('code') for x in (it.get('target_divisions') or []))}", 600),
                "severity": "high" if (it.get("idle_hours") or 0) >= 48 else "medium",
                "metric": {"name": "정체 시간(h)", "value": it.get("idle_hours")},
                "dedupe_key": f"collab:trace:{root}:stalled", "evidence_ref": tr, "at": it.get("last_at") or d.get("time"),
            })
        if "pingpong" in flags:
            items.append({
                "day": day, "source_kind": "collab_watch", "domain": "collab",
                "actor": {"kind": "team", "key": f"div:{it.get('division_code') or 'ops'}", "name": f"{it.get('division_name') or '발의 본부'} ({it.get('division_code') or '-'})", "role": "협의 핑퐁(헛도는 협업)"},
                "title": short(f"[협업 핑퐁] {tr} 의견 {it.get('opinions')}건 오갔는데 합의 미도달 — {it.get('title')}", 150),
                "detail": short(f"'{it.get('title')}' · 상태 {it.get('status')} · 의견 {it.get('opinions')}건 · 경과 {it.get('age_hours')}h", 600),
                "severity": "medium", "metric": {"name": "의견 수", "value": it.get("opinions")},
                "dedupe_key": f"collab:trace:{root}:pingpong", "evidence_ref": tr, "at": it.get("last_at") or d.get("time"),
            })
    mr = post_mistakes(items, dry)
    out["mistakes"] = mr.get("count", 0)
    out["mistake_created"] = mr.get("created", 0)
    out["mistake_updated"] = mr.get("updated", 0)
    if mr.get("error"):
        out["failed"] += 1
        out["mistake_error"] = mr["error"]
    return out


def run_json(payload: dict, dry: bool) -> dict:
    out = {"source": "json", "mistakes": 0, "versions": 0, "failed": 0, "api_calls": 0}
    ms = payload.get("mistakes") or []
    vs = payload.get("versions") or []
    if ms:
        mr = post_mistakes(ms if isinstance(ms, list) else [ms], dry)
        out["mistakes"] = mr.get("count", 0)
        if mr.get("error"):
            out["failed"] += 1
            out["mistake_error"] = mr["error"]
    for v in (vs if isinstance(vs, list) else [vs]):
        if dry:
            out["versions"] += 1
            continue
        code, res = post("/v1/dodo/rsi/versions", v)
        out["api_calls"] += 1
        if code in (200, 201) and res.get("ok"):
            out["versions"] += 1
        else:
            out["failed"] += 1
    return out


def main():
    ap = argparse.ArgumentParser(description="AIDODO 실수 노트·일일 버전·RSI 유입 헬퍼")
    g = ap.add_mutually_exclusive_group(required=True)
    g.add_argument("--from-qa", action="store_true", help="상시 QA(검수미) latest.json → 실수 노트 + 워커 지표")
    g.add_argument("--from-edu", action="store_true", help="가르미×에듀 결과 → 직원 명부 + 실수 노트")
    g.add_argument("--from-sales", action="store_true", help="캐미·캐리·영실이·보내미 → 실수 노트 + 워커 지표")
    g.add_argument("--from-collab", action="store_true", help="도도 광장 TRACE 협조 본부 미응답·장기 정체·핑퐁 → 실수 노트(collab)")
    g.add_argument("--mistake-json", default="", help="실수 1건 JSON 문자열")
    g.add_argument("--version-json", default="", help="버전 1건 JSON 문자열")
    g.add_argument("--json-file", default="", help='{"mistakes":[...],"versions":[...]} JSON 파일')
    ap.add_argument("--path", default="", help="QA latest.json 또는 edu JSON 경로")
    ap.add_argument("--mining", default="", help="mining/status JSON 파일(없으면 API 조회)")
    ap.add_argument("--outreach", default="", help="outreach/status JSON 파일(없으면 API 조회)")
    ap.add_argument("--with-proposals", action="store_true", help="같은 FAIL 을 기존 RSI 개선 후보(/proposals)로도 등록")
    ap.add_argument("--dry-run", action="store_true")
    ap.add_argument("--is-test", action="store_true")
    ap.add_argument("--quiet", action="store_true")
    args = ap.parse_args()
    if not args.dry_run and not KEY:
        print("PLATFORM_ADMIN_KEY missing", file=sys.stderr)
        sys.exit(1)
    if args.from_qa:
        res = run_qa(args.path or DEFAULT_QA, args.dry_run, args.is_test, args.quiet, args.with_proposals)
    elif args.from_edu:
        res = run_edu(args.path or None, args.dry_run, args.is_test, args.quiet, args.with_proposals)
    elif args.from_sales:
        res = run_sales(args.mining or None, args.outreach or None, args.dry_run, args.is_test, args.quiet, args.with_proposals)
    elif args.from_collab:
        res = run_collab(args.dry_run, args.is_test)
    elif args.mistake_json:
        res = run_json({"mistakes": [json.loads(args.mistake_json)]}, args.dry_run)
    elif args.version_json:
        res = run_json({"versions": [json.loads(args.version_json)]}, args.dry_run)
    else:
        res = run_json(json.load(open(args.json_file, encoding="utf-8")), args.dry_run)
    print(json.dumps(res, ensure_ascii=False, indent=1))
    if res.get("error"):
        sys.exit(2)
    if res.get("failed"):
        sys.exit(3)


if __name__ == "__main__":
    main()
