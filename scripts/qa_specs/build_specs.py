#!/usr/bin/env python3
"""검수미 v2.0 — 13개 플랫폼 설계서 스펙 생성기.

design doc 원문: memory/topics/aidodo-platforms/TOPIC.md + docs/*.md
실행: python3 work/kr-ax-cloud/scripts/qa_specs/build_specs.py
출력: work/kr-ax-cloud/scripts/qa_specs/specs/<slug>.json (13개)
"""
from __future__ import annotations

import json
import os

HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(HERE, "specs")
ALL = ["guest", "worker", "owner"]
OWNER_EMAIL = "qa-kamf-owner-1219@aidodo.kr"
WORKER_EMAIL = "qa-kamf-worker-1220@aidodo.kr"
VERSION = "2.0.0"
UPDATED = "2026-12-21"

SITES = {
    "aidodo": {"host": "aidodo.kr", "name": "AIDODO 대표 허브", "langs": 5, "doc": "memory/topics/aidodo-platforms/TOPIC.md"},
    "kamf": {"host": "kamf.aidodo.kr", "name": "KAMF 소상공인", "langs": 5, "doc": "memory/topics/aidodo-platforms/docs/kamf-store-directory.md"},
    "job": {"host": "job.aidodo.kr", "name": "Job 글로벌 고용·체류", "langs": 5, "doc": "memory/topics/aidodo-platforms/TOPIC.md"},
    "pay": {"host": "pay.aidodo.kr", "name": "AIDODO Pay", "langs": 5, "doc": "memory/topics/aidodo-platforms/TOPIC.md"},
    "pro": {"host": "pro.aidodo.kr", "name": "PRO 전문가 마켓", "langs": 5, "doc": "memory/topics/aidodo-platforms/TOPIC.md"},
    "trade": {"host": "trade.aidodo.kr", "name": "Trade 글로벌 AI 무역장터", "langs": 5, "doc": "memory/topics/aidodo-platforms/docs/trade-ai-market.md"},
    "cloud": {"host": "cloud.aidodo.kr", "name": "AX Cloud · 통합회원·관리자", "langs": 2, "doc": "memory/topics/aidodo-platforms/docs/integrated-account-sso.md"},
    "b2b": {"host": "b2b.aidodo.kr", "name": "B2B 글로벌 소싱", "langs": 2, "doc": "memory/topics/aidodo-platforms/TOPIC.md"},
    "bpo": {"host": "bpo.aidodo.kr", "name": "AI BPO", "langs": 2, "doc": "memory/topics/aidodo-platforms/docs/bpo-service.md"},
    "axc": {"host": "axc.aidodo.kr", "name": "AXC AX 경영진단", "langs": 2, "doc": "memory/topics/aidodo-platforms/TOPIC.md"},
    "geo": {"host": "geo.aidodo.kr", "name": "GEO AI 검색 진단", "langs": 5, "doc": "memory/topics/aidodo-platforms/docs/geo-front-door.md"},
    "showcase": {"host": "showcase.aidodo.kr", "name": "Showcase 하루 일기", "langs": 5, "doc": "memory/topics/aidodo-platforms/docs/showcase-diary.md"},
    "cs": {"host": "cs.aidodo.kr", "name": "CS 도리 고객센터", "langs": 5, "doc": "memory/topics/aidodo-platforms/docs/customer-center.md"},
}

# 위젯(#aidodoAccount) 미탑재 정본 도메인 — 2026-12-21 의장 확정("기존대로 하자"):
# 상단 통합회원 위젯 대신 정적 로그인 링크(cloud.aidodo.kr/account/?…next=) + API 세션 승계가 현행 정상 기준.
NO_WIDGET = {"trade", "cs"}
# CS 상담 AI 위젯(cs.aidodo.kr/widget.js) 미탑재 정본 — cs(상담 사이트 자체) · trade(자체 AI 상담 #aiFab·#aiPanel 사용)
NO_CS_WIDGET = {"cs", "trade"}

# 사이트별 도도 광장·TRACE·허브 링크 기대 호스트(연동)
HUB_HOSTS = ["aidodo.kr", "kamf.aidodo.kr", "job.aidodo.kr", "pay.aidodo.kr", "pro.aidodo.kr", "trade.aidodo.kr",
             "cloud.aidodo.kr", "b2b.aidodo.kr", "bpo.aidodo.kr", "axc.aidodo.kr", "geo.aidodo.kr", "showcase.aidodo.kr", "cs.aidodo.kr"]


def R(id, feature, layer, kind, label, **kw):
    d = {"id": id, "feature": feature, "layer": layer, "kind": kind, "label": label}
    d.update(kw)
    return d


def common_rules(slug: str, info: dict) -> list:
    """전 13개 도메인 공통 표준 — UI 표준(☰·단일 언어 드롭다운), 통합로그인 위젯/세션, 버튼 스윕, 관리자 메뉴 격리."""
    no_w = slug in NO_WIDGET
    rules = [
        R("drawer", "UI 표준", "spec", "drawer", f"{info['name']} 전 화면 ☰ 접힘형 서랍 토글",
          states=ALL, viewports=["1440", "390"], level="FAIL"),
        R("lang_single", "UI 표준", "spec", "lang_select", f"{info['name']} 단일 언어 드롭다운(중복 없음)",
          states=["guest"], viewports=["1440", "390"], min_options=2, max_count=1, level="FAIL"),
        R("sweep_buttons", "버튼 전수 스윕", "functional", "sweep", f"{info['name']} 가시 버튼·탭 전수 작동 스윕",
          states=ALL, viewports=["1440", "390"], max_dead=0, level="FAIL"),
        R("sweep_errors", "버튼 전수 스윕", "functional", "sweep", f"{info['name']} 클릭 시 JS 예외·5xx 0",
          states=ALL, viewports=["1440", "390"], max_dead=99, level="FAIL"),
        R("sso_guest_entry", "통합 로그인", "integration", "widget_state",
          f"{info['name']} 비로그인 통합회원 로그인 진입(next= 원래 페이지 복귀)",
          states=["guest"], viewports=["1440"], allow_no_widget=no_w, level="FAIL"),
        R("sso_owner_session", "통합 로그인", "integration", "widget_state",
          f"{info['name']} 사장님 로그인 시 .aidodo.kr 세션 승계·위젯 상태(사장님)",
          states=["owner"], viewports=["1440"], badge="사장님", email=OWNER_EMAIL, allow_no_widget=no_w, level="FAIL"),
        R("sso_worker_session", "통합 로그인", "integration", "widget_state",
          f"{info['name']} 직원 로그인 시 .aidodo.kr 세션 승계·위젯 상태(손님)",
          states=["worker"], viewports=["1440"], badge="손님", email=WORKER_EMAIL, allow_no_widget=no_w, level="FAIL"),
        R("session_guest", "통합 로그인", "integration", "session", f"{info['name']} 비로그인 세션 probe 미인증",
          states=["guest"], viewports=["1440"], authenticated=False, level="FAIL"),
        R("session_owner", "통합 로그인", "integration", "session", f"{info['name']} 사장님 세션 probe 인증 일치",
          states=["owner"], viewports=["1440"], authenticated=True, match_email=True, level="FAIL"),
        R("session_worker", "통합 로그인", "integration", "session", f"{info['name']} 직원 세션 probe 인증 일치",
          states=["worker"], viewports=["1440"], authenticated=True, match_email=True, level="FAIL"),
    ]
    # 관리자 전용 메뉴 격리(비관리자 상태) — 위젯 드롭다운 감사 extra['admin_menu_clean']
    for st in ALL:
        rules.append(R(f"admin_menu_hidden_{st}", "보안·관리자 격리", "integration", "flag",
                       f"CRITICAL {info['name']} {'비로그인' if st == 'guest' else ('직원' if st == 'worker' else '사장님')} — 관리자 전용 메뉴 0",
                       states=[st], viewports=["1440"], flag=f"admin_menu_clean_{st}", expect=True, level="FAIL"))
    if no_w:
        # 현행 정본: 상단 #aidodoAccount 위젯 미탑재(정적 링크·API 세션 승계) — 미탑재가 정상, 위젯이 붙으면 정본 이탈로 FAIL
        rules.append(R("no_account_widget", "통합 로그인", "integration", "selector_absent",
                       f"{info['name']} 상단 통합회원 위젯(#aidodoAccount) 미탑재 — 정적 링크·API 세션 승계 현행 정본",
                       states=["owner"], viewports=["1440"], selector="#aidodoAccount", exist_only=True, level="FAIL"))
    if slug not in NO_CS_WIDGET:
        rules.append(R("cs_widget", "CS 상담 AI 위젯", "integration", "cs_widget",
                       f"{info['name']} CS 상담 AI 위젯(cs.aidodo.kr/widget.js) 탑재",
                       states=["guest"], viewports=["1440"], level="FAIL"))
    elif slug != "cs":
        # 현행 정본: trade 는 cs 위젯 미탑재, 자체 AI 상담(#aiFab·#aiPanel — ai_consult 규칙) 사용
        rules.append(R("cs_widget_absent", "CS 상담 AI 위젯", "integration", "cs_widget",
                       f"{info['name']} CS 상담 AI 위젯(cs.aidodo.kr/widget.js) 미탑재 — 자체 AI 상담 위젯 현행 정본",
                       states=["guest"], viewports=["1440"], expect_absent=True, level="FAIL"))
    return rules


def api_common(slug: str, host: str) -> list:
    out = []
    # 정적 자산 — robots / sitemap / llms.txt(있으면). 실패는 WARN 아닌 FAIL(SEO·발견성)
    for rid, path, label, level in [
        ("asset_robots", f"https://{host}/robots.txt", f"{host} robots.txt 200", "FAIL"),
        ("asset_sitemap", f"https://{host}/sitemap.xml", f"{host} sitemap.xml 200", "WARN"),
    ]:
        out.append({"id": rid, "feature": "발견성 자산", "layer": "integration", "label": label,
                    "method": "GET", "path": path, "auth": "guest", "expect_status": [200], "level": level})
    return out


def build():
    specs = {}

    # ───────────────────────────── aidodo ─────────────────────────────
    s = SITES["aidodo"]
    rules = common_rules("aidodo", s) + [
        R("platforms_11", "허브 정체성", "spec", "text", "허브 — 11대 핵심 플랫폼·통합 고객센터 표기",
          states=["guest"], tokens=["11대 핵심 플랫폼", "통합 고객센터"]),
        R("domains_13", "허브 정체성", "spec", "text", "허브 — 13개 도메인 표기",
          states=["guest"], tokens=["13개 도메인"]),
        R("platform_links_12", "허브 정체성", "integration", "link_hosts", "허브 → 12개 플랫폼 전부 링크",
          states=["guest"], hosts=[h for h in HUB_HOSTS if h != "aidodo.kr"]),
        R("platform_cards", "허브 정체성", "spec", "selector", "허브 — 플랫폼 카드 DOM(i-axc…i-pay)",
          states=["guest"], selectors=["#i-axc", "#i-cloud", "#i-kamf", "#i-pay", "#i-job", "#i-trade", "#i-pro", "#i-geo", "#i-showcase", "#i-b2b", "#i-bpo"],
          exist_only=True, visible=False, min_count=1),
        R("apps_link", "허브 기능", "functional", "link", "허브 — 앱 다운로드(/apps/) 링크",
          states=["guest"], path_contains="aidodo.kr/apps/"),
        R("office_link", "허브 기능", "integration", "link", "허브 — 도도 광장(/office/) 링크",
          states=["guest"], path_contains="aidodo.kr/office"),
        R("knowledge_center", "허브 기능", "spec", "selector", "허브 — 지식센터(#knowledge) 섹션",
          states=["guest"], selector="#knowledge", visible=True),
        R("knowledge_text", "허브 기능", "spec", "text", "허브 — 지식센터 문구",
          states=["guest"], tokens=["지식센터"]),
        R("org_section", "조직도", "spec", "selector", "허브 — 조직도(#organization·#org-workers·13본부)",
          states=["guest"], selectors=["#organization", "#org-workers", "#org-d1", "#org-d13"], min_count=1),
        R("org_numbers", "조직도", "integration", "text", "허브 — 조직 정본 수치(276명 체제·AI 직원 275·50개국·전문 영업 39·13+2 본부/데스크)",
          states=["guest"], tokens=["276명", "AI 직원 275", "50개국", "13+2", "전문 영업 39", "전문 데스크"]),
        R("stats_canonical", "정본 수치", "integration", "text", "허브 — 통합 DB 정본 수치 표시",
          states=["guest"], tokens=["{total_short}", "통합 DB"]),
        R("goal_search", "목적 검색", "functional", "selector", "허브 — 목적 검색 폼(#goalForm·#goalInput·#chips)",
          states=["guest"], selectors=["#goalForm", "#goalInput"], visible=True),
        R("faq_section", "FAQ", "spec", "selector", "허브 — FAQ 12문항 섹션",
          states=["guest"], selector="#hub-faq", visible=True),
        R("forbidden_legacy", "금지 문구", "spec", "forbidden", "허브 — 구 표기(9대·10대 플랫폼, 1.1x억) 차단",
          states=["guest"], patterns=[r"9대\s*플랫폼", r"10대\s*플랫폼", r"1\.1(?!\d)\s*억"]),
        R("api_stats", "정본 API", "integration", "api", "허브 — GET /v1/public/stats 정본",
          states=ALL, method="GET", path="/v1/public/stats", auth="guest", expect_status=[200],
          json_has=["ok", "unified_total", "unified"]),
        R("api_facts", "정본 API", "integration", "api", "허브 — GET /v1/ontology/facts 조직 정본",
          states=ALL, method="GET", path="/v1/ontology/facts", auth="guest", expect_status=[200],
          json_has=["ok", "organization"]),
        R("api_worklog_meta", "도도 광장", "integration", "api", "허브 — 도도 광장 worklog/meta",
          states=ALL, method="GET", path="/v1/dodo/worklog/meta", auth="guest", expect_status=[200], json_has=["ok"]),
    ]
    api = api_common("aidodo", "aidodo.kr") + [
        {"id": "api_ontology_audit", "feature": "온톨로지 복기", "layer": "integration",
         "label": "POST /v1/ontology/audit — 정본 문장 감사(비저장)",
         "method": "POST", "path": "/v1/ontology/audit", "auth": "guest",
         "body": {"text": "AIDODO 통합 DB는 116,018,319건입니다."}, "expect_status": [200],
         "json_has": ["ok"], "level": "FAIL"},
    ]
    specs["aidodo"] = {"slug": "aidodo", **s, "version": VERSION, "updated": UPDATED,
        "source_docs": [s["doc"], "memory/topics/aidodo-platforms/docs/dodo-office.md", "memory/topics/aidodo-platforms/docs/edu-self-education.md"],
        "role_matrix": {"guest": "허브 공개(11대 플랫폼·13도메인·조직도 100명·정본·목적검색) + 통합 로그인 진입", "worker": "위젯 손님 배지·세션 승계", "owner": "위젯 사장님 배지·세션 승계"},
        "rules": rules, "api_rules": api}

    # ───────────────────────────── kamf ─────────────────────────────
    s = SITES["kamf"]
    rules = common_rules("kamf", s) + [
        R("search_3tabs", "지도 중심 검색", "functional", "selector", "KAMF — 구글 지도 중심(Map-first) 첫 화면(검색창·지도·지역/업종 접기)",
          states=["guest"], selectors=["#dirSearch", "#dfMap", "#dfMapWrap", "#dfRegionFold"]),
        R("search_3tabs_text", "지도 중심 검색", "spec", "text", "KAMF — 지도 중심 첫 화면 문구(동네 매장 찾기·누구랑 어떤 분위기·지역/업종 접기)",
          states=["guest"], tokens=["동네 매장 찾기", "누구랑, 어떤 분위기?", "지역·업종 직접 고르기"]),
        R("search_bar", "지도 중심 검색", "functional", "selector", "KAMF — 검색 입력·지역/업종 필터 DOM 존재(필터는 '지역·업종 직접 고르기' 접힘 상세 안)",
          states=["guest"], selectors=["#dirSearch", "#ikSido", "#ikCat"], exist_only=True, visible=False),
        R("map_panel", "지도·매장 디렉토리", "functional", "selector", "KAMF — 지도 패널·매장 카드",
          states=["guest"], selectors=["#dfMapWrap", "#dirGrid"], min_count=1),
        R("infinite_scroll", "지도·매장 디렉토리", "spec", "selector_absent", "KAMF — 더보기 버튼 제거(순수 무한 스크롤·센티널만)",
          states=["guest"], selectors=["button#ikMore", "#ikMore button", "#ikMore a", "button#ikGpMore", "#ikGpMore button"]),
        R("db_counts", "내부 DB 숫자판 제거", "spec", "selector_absent", "KAMF — 손님 첫 화면 내부 DB 숫자판·출처줄·모집 배너·기술 설명 제거",
          states=["guest"], selectors=["#dfLiveStats", "#ikSourceLine", "#dfMore", ".df-pilotnote", ".sec-infra", "#plHandoffBtn"], exist_only=True),
        R("map_first_ui", "지도 중심 검색", "functional", "selector", "KAMF — 자동완성·1곳 상세 시트·하단 시트 접기 UI 존재",
          states=["guest"], selectors=["#dfSuggest", "#dfDetail", "#dfSheetPeek", ".df-sheet-grab"], exist_only=True, visible=False),
        R("map_first_no_internal_text", "내부 DB 숫자판 제거", "spec", "forbidden", "KAMF — 내부 DB 숫자·기술 용어·모집 문구 첫 화면 노출 0",
          states=["guest"], patterns=[r"Overture", r"S3\s*실시간", r"통합\s*DB", r"모집\s*중", r"출처:\s*AIDODO", r"지자체\s*[·・]?\s*공공", r"1\.16\s*억"]),
        R("plan_text", "요금·무료", "spec", "text", "KAMF — 첫 3개월 무료·월 29,000원 표기",
          states=["guest"], tokens=["첫 3개월 무료", "29,000"]),
        R("flywheel_dom", "5단계 플라이휠", "spec", "selector", "KAMF — QR·CRM·쿠폰(플라이휠) UI 존재",
          states=["guest"], selectors=["#qrModal", "#view-crm", "#qrBody", "#crmBody"], exist_only=True, visible=False),
        R("flywheel_coupon", "4단 드롭다운 접기", "spec", "selector_absent", "KAMF — 첫 화면 4단 드롭다운(시도/시군구/업종/동)은 '지역·업종 직접 고르기' 안으로 접힘",
          states=["guest"], selectors=["#ikSido", "#ikSigungu", "#ikCat", "#ikDong"]),
        R("owner_login_entry", "사장님 로그인", "spec", "selector", "KAMF — 사장님 로그인 버튼",
          states=["guest"], selector="#ownerLoginBtn", visible=True),
        R("owner_view_hidden_guest", "역할 분리", "spec", "selector_absent", "KAMF 비로그인 — 사장님 화면 비노출",
          states=["guest"], selectors=["#view-owner", "#ownerApp"]),
        R("owner_view_hidden_worker", "역할 분리", "spec", "selector_absent", "KAMF 직원 — 사장님 화면 비노출",
          states=["worker"], selectors=["#view-owner", "#ownerApp"]),
        R("pickle_entry", "피클 연동", "spec", "text", "KAMF — 피클 연동 진입",
          states=["guest"], tokens=["피클"]),
        R("api_places_search", "검색 API", "integration", "api", "KAMF — GET /v1/kamf/places-search 라이브",
          states=ALL, method="GET", path="/v1/kamf/places-search?q=%ED%95%9C%EC%8B%9D&limit=1", auth="guest",
          expect_status=[200], json_has=["ok"]),
        R("api_kamf_health", "검색 API", "integration", "api", "KAMF — GET /v1/kamf/health",
          states=ALL, method="GET", path="/v1/kamf/health", auth="guest", expect_status=[200], json_has=["ok"]),
    ]
    api = api_common("kamf", "kamf.aidodo.kr")
    specs["kamf"] = {"slug": "kamf", **s, "version": VERSION, "updated": UPDATED, "source_docs": [s["doc"]],
        "role_matrix": {"guest": "구글 지도 중심(Map-first) 검색·지도만(내부 DB 숫자판·4단 드롭다운·모집 배너 없음), ?mode=owner → 통합로그인 유도, 사장님 화면 비노출", "worker": "일반회원 — 사장님 화면·CRM·QR 비노출", "owner": "?mode=owner 사장님 모드(계산대 QR·자동 CRM 토글)·/my/ 사장님 MY"},
        "rules": rules, "api_rules": api}

    # ───────────────────────────── job ─────────────────────────────
    s = SITES["job"]
    rules = common_rules("job", s) + [
        R("stage1", "1단계", "spec", "text", "Job — 1단계 운영 표기", states=["guest"], tokens=["1단계"]),
        R("stage2_lock", "2단계 잠금", "spec", "text", "Job — 2단계 오픈 예정 잠금 카드 문구",
          states=ALL, tokens=["2단계 오픈 예정"]),
        R("stage2_lock_ui", "2단계 잠금", "spec", "selector", "Job — 잠금 카드(#connect) 노출",
          states=ALL, selector="#connect", visible=True),
        R("career_halls_54", "채용관", "spec", "text", "Job — 대기업·외국계 공식 채용관 54개",
          states=["guest"], tokens=["54개", "채용관"]),
        R("career_dom", "채용관", "spec", "selector", "Job — 채용관 목록(#careers·#careerList)",
          states=["guest"], selectors=["#careers", "#careerList"]),
        R("cases_27", "국가별 사례", "spec", "text", "Job — 국가별 사례 44건",
          states=["guest"], tokens=["44건", "국가별 사례"]),
        R("official_channels", "공식 채널", "spec", "selector", "Job — 공식 채널 목록(#channelList)",
          states=["guest"], selector="#channelList", visible=True),
        R("settle_guide", "정착 가이드", "functional", "selector", "Job — 도시별 방값·의료·정착 가이드",
          states=["guest"], selectors=["#settle", "#settleCities", "#settleHousing", "#settleMedical"], min_count=1),
        R("settle_text", "정착 가이드", "spec", "text", "Job — 방값·의료 문구",
          states=["guest"], tokens=["방값", "의료"]),
        R("interview", "AI 모의면접", "functional", "selector", "Job — AI 모의 사전면접 UI",
          states=["guest"], selectors=["#interview", "#ivBtn"]),
        R("review_gate_guest", "리뷰 게이트", "spec", "selector", "Job 비로그인 — 리뷰 로그인 게이트",
          states=["guest"], selector="#reviewGate", visible=True),
        R("review_form_hidden_guest", "리뷰 게이트", "spec", "selector_absent", "Job 비로그인 — 리뷰 작성 폼 숨김",
          states=["guest"], selectors=["#reviewForm"]),
        R("review_form_login", "리뷰 게이트", "functional", "selector", "Job 로그인 — 리뷰 작성 폼 열림",
          states=["owner", "worker"], selector="#reviewForm", visible=True),
        R("company_search", "기업 검색", "functional", "selector", "Job — 기업 탐색 검색 폼",
          states=["guest"], selectors=["#compSearch", "#compSearchBtn"]),
        R("principles", "원칙", "spec", "selector", "Job — 운영 원칙 목록(#principleList)",
          states=["guest"], selector="#principleList", visible=True),
        R("api_job_health", "API", "integration", "api", "Job — GET /v1/job/health",
          states=ALL, method="GET", path="/v1/job/health", auth="guest", expect_status=[200], json_has=["ok"]),
        R("api_job_cases", "API", "integration", "api", "Job — GET /v1/job/cases 국가별 사례 44건",
          states=ALL, method="GET", path="/v1/job/cases?limit=1", auth="guest", expect_status=[200],
          json_equals={"ok": True, "total": 44}),
        R("api_job_connect_lock", "2단계 잠금 API", "integration", "api", "Job — POST /v1/job/connect 2단계 잠금(403)",
          states=ALL, method="POST", path="/v1/job/connect", auth="guest", body={}, expect_status=[403],
          json_equals={"ok": False, "error": "stage2_locked"}),
        R("api_job_review_guard", "리뷰 권한", "integration", "api", "Job — POST /v1/job/reviews 비로그인 401 차단",
          states=ALL, method="POST", path="/v1/job/reviews", auth="guest", body={}, expect_status=[401, 400, 422],
          json_equals={"ok": False}, accept_429=True),
    ]
    api = api_common("job", "job.aidodo.kr")
    specs["job"] = {"slug": "job", "version": VERSION, "updated": UPDATED, **s, "source_docs": [s["doc"]],
        "role_matrix": {"guest": "1단계 공개(사례44·채용관54·정착가이드·AI모의면접) + 리뷰 게이트·POST 401", "worker": "리뷰 작성 폼 열림", "owner": "리뷰 작성 폼 열림 · 2단계 잠금 유지"},
        "rules": rules, "api_rules": api}

    # ───────────────────────────── pay ─────────────────────────────
    s = SITES["pay"]
    rules = common_rules("pay", s) + [
        R("fee_05", "수수료·비수탁", "spec", "text", "Pay — 0.5% 오케스트레이션 수수료·비수탁",
          states=["guest"], tokens=["0.5%", "비수탁"]),
        R("kr_entity", "한국 법인 단일", "spec", "text", "Pay — 한국 법인 단일·Airwallex·센트비",
          states=["guest"], tokens=["한국 법인", "Airwallex", "센트비"]),
        R("x402_catalog", "x402", "spec", "text", "Pay — x402 카탈로그($0.10·$0.05)",
          states=["guest"], tokens=["x402", "$0.10", "$0.05"]),
        R("guardrails", "가드레일", "spec", "text", "Pay — 가드레일(개인키 0·긴급정지·PQC 3중)",
          states=["guest"], tokens=["가드레일", "개인키", "긴급정지", "PQC"]),
        R("payhub", "PAY HUB", "integration", "selector", "Pay — #payhub 섹션",
          states=["guest"], selector="#payhub", visible=True),
        R("payhub_text", "PAY HUB", "integration", "text", "Pay — PAY HUB 13개 도메인 문구",
          states=["guest"], tokens=["PAY HUB", "13개 도메인"]),
        R("tabs", "시뮬레이터", "functional", "selector", "Pay — B2B 정산·x402 탭",
          states=["guest"], selectors=["#tabB2B", "#tabMicro"]),
        R("calculator", "시뮬레이터", "functional", "selector", "Pay — 수수료 시뮬레이터 입력·결과",
          states=["guest"], selectors=["#simAmount", "#simFee"], min_count=1),
        R("invoices_text", "정산·인보이스", "spec", "text", "Pay — 인보이스·세금계산서·정산 계좌",
          states=["guest"], tokens=["인보이스", "세금계산서", "정산 계좌"]),
        R("api_x402_catalog", "x402 API", "integration", "api", "Pay — GET /v1/x402/catalog",
          states=ALL, method="GET", path="/v1/x402/catalog", auth="guest", expect_status=[200], json_has=["ok"]),
        R("api_x402_health", "x402 API", "integration", "api", "Pay — GET /v1/x402/health",
          states=ALL, method="GET", path="/v1/x402/health", auth="guest", expect_status=[200], json_has=["ok"]),
    ]
    api = api_common("pay", "pay.aidodo.kr")
    specs["pay"] = {"slug": "pay", "version": VERSION, "updated": UPDATED, **s, "source_docs": [s["doc"]],
        "role_matrix": {"guest": "비수탁 결제 구조 공개·시뮬레이터", "worker": "위젯 손님·세션 승계", "owner": "위젯 사장님·세션 승계"},
        "rules": rules, "api_rules": api}

    # ───────────────────────────── pro ─────────────────────────────
    s = SITES["pro"]
    rules = common_rules("pro", s) + [
        R("market_view", "전문가 마켓", "spec", "text", "PRO — AI 분신 마켓·전문가",
          states=["guest"], tokens=["AI 분신 마켓", "전문가"]),
        R("apply_form", "입점 신청", "functional", "selector", "PRO — 입점 자격·신청서(#applyForm·#twinForm)",
          states=["guest"], selectors=["#applyForm", "#apply-form", "#sideDrawer"], exist_only=True, visible=False, min_count=1),
        R("market_search", "전문가 마켓", "functional", "selector", "PRO — 마켓 검색 폼",
          states=["guest"], selectors=["#mktSearchForm", "#mktSearch"]),
        R("amateur_meter", "과금 미터", "spec", "text", "PRO — 아마추어 대화 초당 0.1원 과금 미터",
          states=["guest"], tokens=["아마추어 대화", "초당 0.1원", "테스트 포인트"]),
        R("amateur_meter_dom", "과금 미터", "spec", "selector", "PRO — #amMeter 존재",
          states=["guest"], selectors=["#view-amMeter", "#meterForm", "#amChat"], exist_only=True, visible=False, min_count=1),
        R("families", "내 서랍", "spec", "text", "PRO — 내 서랍·가족 보관함(PRO 로그인 후 열림)",
          states=["guest"], tokens=["내 서랍", "가족 보관함", "PRO 로그인"]),
        R("api_pro_health", "API", "integration", "api", "PRO — GET /v1/pro/health",
          states=ALL, method="GET", path="/v1/pro/health", auth="guest", expect_status=[200], json_has=["ok"]),
        R("api_pro_experts", "API", "integration", "api", "PRO — GET /v1/pro/experts 전문가 목록",
          states=ALL, method="GET", path="/v1/pro/experts", auth="guest", expect_status=[200],
          json_has=["ok", "experts"], json_nonempty_list=["experts"]),
        R("api_meter_config", "API", "integration", "api", "PRO — GET /v1/pro/amateur-meter/config 초당 0.1원",
          states=ALL, method="GET", path="/v1/pro/amateur-meter/config", auth="guest", expect_status=[200],
          json_equals={"ok": True, "metering.rateKrwPerSec": 0.1}),
        R("api_families_guard", "권한 가드", "integration", "api", "PRO — GET /v1/pro/me/families 비로그인 401",
          states=ALL, method="GET", path="/v1/pro/me/families", auth="guest", expect_status=[401], json_equals={"ok": False}),
        R("api_families_owner", "권한 가드", "integration", "api", "PRO — GET /v1/pro/me/families 사장님 세션 200",
          states=ALL, method="GET", path="/v1/pro/me/families", auth="owner", expect_status=[200], json_equals={"ok": True, "authenticated": True}),
    ]
    api = api_common("pro", "pro.aidodo.kr")
    specs["pro"] = {"slug": "pro", "version": VERSION, "updated": UPDATED, **s, "source_docs": [s["doc"]],
        "role_matrix": {"guest": "마켓·입점안내·과금미터 공개, /v1/pro/me/families 401", "worker": "세션 승계·손님", "owner": "세션 승계·사장님, families 200"},
        "rules": rules, "api_rules": api}

    # ───────────────────────────── trade ─────────────────────────────
    s = SITES["trade"]
    rules = common_rules("trade", s) + [
        R("headoard", "호가창", "spec", "text", "Trade — 거래소형 호가창·AI 협상 체결판",
          states=["guest"], tokens=["호가창", "AI 협상", "체결판"]),
        R("market_dom", "호가창", "functional", "selector", "Trade — 호가창 DOM(#market·#supplyList·#demandList)",
          states=["guest"], selectors=["#market", "#supplyList", "#demandList"], min_count=1),
        R("go_showroom", "Go! 쇼룸", "spec", "text", "Trade — 로그인 한 번으로 0원 AI 무역 쇼룸(Go!)",
          states=["guest"], tokens=["Go!", "쇼룸", "0원"]),
        R("go_link_next", "Go! 쇼룸", "integration", "link", "Trade — Go! 로그인 링크가 next=?go=1 유지",
          states=["guest"], path_contains="go%3D1"),
        R("go_login_link", "Go! 쇼룸", "integration", "link", "Trade — 통합회원 로그인 링크(site=trade&next=)",
          states=["guest"], href_regex=r"cloud\.aidodo\.kr/account/\?site=trade.*next="),
        R("fee_terms", "수수료·비수탁", "spec", "text", "Trade — 오픈테스트 무료·FOB 2~3% 예정·비수탁",
          states=["guest"], tokens=["FOB 2~3%", "비수탁", "오픈테스트"]),
        R("trust_layer", "안전거래", "spec", "text", "Trade — KYB·TRACE·NCNDA·Sponsored 분리",
          states=["guest"], tokens=["KYB", "TRACE", "NCNDA", "Sponsored"]),
        R("ai_consult", "AI 상담", "functional", "selector", "Trade — AI 상담 위젯(#aiFab·#aiPanel)",
          states=["guest"], selectors=["#aiFab", "#aiPanel"], min_count=1),
        R("search_form", "장터 검색", "functional", "selector", "Trade — 장터 검색 폼",
          states=["guest"], selectors=["#heroSearch", "#heroSearchBtn"]),
        R("pickle_entry", "피클 연동", "spec", "text", "Trade — 피클 연동 진입",
          states=["guest"], tokens=["피클"]),
        R("api_trade_health", "API", "integration", "api", "Trade — GET /v1/trade/health",
          states=ALL, method="GET", path="/v1/trade/health", auth="guest", expect_status=[200], json_has=["ok"]),
        R("api_market_health", "API", "integration", "api", "Trade — GET /v1/trade/market/health",
          states=ALL, method="GET", path="/v1/trade/market/health", auth="guest", expect_status=[200], json_has=["ok"]),
        R("api_standards", "AI 표준", "integration", "api", "Trade — GET /v1/trade/standards 5개국어",
          states=ALL, method="GET", path="/v1/trade/standards", auth="guest", expect_status=[200], json_has=["ok"]),
        R("api_listings", "호가 API", "integration", "api", "Trade — GET /v1/trade/listings",
          states=ALL, method="GET", path="/v1/trade/listings?limit=1", auth="guest", expect_status=[200], json_has=["ok"]),
        R("api_showroom_guard", "권한 가드", "integration", "api", "Trade — GET /v1/trade/my-showroom 비로그인 401",
          states=ALL, method="GET", path="/v1/trade/my-showroom", auth="guest", expect_status=[401],
          json_equals={"ok": False, "authenticated": False}),
        R("api_showroom_owner", "권한 가드", "integration", "api", "Trade — GET /v1/trade/my-showroom 사장님 세션 200",
          states=ALL, method="GET", path="/v1/trade/my-showroom", auth="owner", expect_status=[200],
          json_equals={"ok": True, "authenticated": True}),
    ]
    api = api_common("trade", "trade.aidodo.kr")
    specs["trade"] = {"slug": "trade", "version": VERSION, "updated": UPDATED, **s, "source_docs": [s["doc"]],
        "role_matrix": {"guest": "호가창·표준 공개, Go! → site=trade&next=?go=1 로그인 유도, my-showroom 401", "worker": "세션 승계·손님", "owner": "세션 승계·사장님, ?go=1 쇼룸·my-showroom 200"},
        "rules": rules, "api_rules": api}

    # ───────────────────────────── cloud ─────────────────────────────
    s = SITES["cloud"]
    rules = common_rules("cloud", s) + [
        R("landing", "AX Cloud", "spec", "text", "Cloud — AX Cloud 랜딩(요금·도입·계산기·FAQ)",
          states=["guest"], tokens=["AX Cloud", "요금", "도입", "계산기", "FAQ"]),
        R("plans", "요금제", "spec", "text", "Cloud — 요금제 처리량(월 1,500건·4,000건)",
          states=["guest"], tokens=["월 1,500건", "월 4,000건"]),
        R("calculator", "계산기", "functional", "selector", "Cloud — 요금·인건비 비교 계산기",
          states=["guest"], selectors=["#calc", "#calcVol", "#calcCost"], min_count=1),
        R("inquiry_form", "도입 문의", "functional", "selector", "Cloud — 도입 문의 폼",
          states=["guest"], selectors=["#rfqForm", "#submitBtn"]),
        R("lineup", "제품 라인업", "spec", "selector", "Cloud — 제품 라인업·도입 사례·FAQ 섹션",
          states=["guest"], selectors=["#lineup", "#cases", "#faq"], min_count=1),
        R("api_account_config", "통합회원 API", "integration", "api", "Cloud — GET /v1/account/config",
          states=ALL, method="GET", path="/v1/account/config", auth="guest", expect_status=[200], json_has=["ok"]),
        R("api_overview_guard", "관리자 가드", "integration", "api", "Cloud — GET /v1/platform/overview 비로그인 401",
          states=ALL, method="GET", path="/v1/platform/overview", auth="guest", expect_status=[401], json_equals={"ok": False}),
        R("api_overview_guard_owner", "관리자 가드", "integration", "api", "Cloud — GET /v1/platform/overview 사장님(비관리자) 401",
          states=ALL, method="GET", path="/v1/platform/overview", auth="owner", expect_status=[401], json_equals={"ok": False}),
        R("api_overview_guard_worker", "관리자 가드", "integration", "api", "Cloud — GET /v1/platform/overview 직원(비관리자) 401",
          states=ALL, method="GET", path="/v1/platform/overview", auth="worker", expect_status=[401], json_equals={"ok": False}),
        R("api_admin_trace_guard", "관리자 가드", "integration", "api", "Cloud — GET /v1/admin/trace/unified 사장님 401",
          states=ALL, method="GET", path="/v1/admin/trace/unified?limit=1", auth="owner", expect_status=[401]),
    ]
    api = api_common("cloud", "cloud.aidodo.kr")
    specs["cloud"] = {"slug": "cloud", "version": VERSION, "updated": UPDATED, **s,
        "source_docs": [s["doc"], "memory/topics/aidodo-platforms/docs/dodo-office.md"],
        "role_matrix": {"guest": "랜딩·계정 진입만, admin API 401", "worker": "통합회원 손님 — admin 메뉴 0·admin API 401", "owner": "통합회원 사장님 — admin 메뉴 0·admin API 401 (관리자는 bitcard1@gmail.com 만)"},
        "rules": rules, "api_rules": api}

    # ───────────────────────────── b2b ─────────────────────────────
    s = SITES["b2b"]
    rules = common_rules("b2b", s) + [
        R("two_tabs", "수입·수출 워크플로", "functional", "selector", "B2B — 수입업체/수출업체 워크플로 탭",
          states=["guest"], selectors=["#wfTabBuyer", "#wfTabSeller"]),
        R("workflow_steps", "수입·수출 워크플로", "spec", "selector", "B2B — 5단계 워크플로 스텝",
          states=["guest"], selectors=["#wf-buyer-step-1", "#wf-buyer-step-5", "#wf-seller-step-1"], exist_only=True, visible=False, min_count=1),
        R("seven_industries", "7개 업종", "spec", "text", "B2B — 7개 전용 업종",
          states=["guest"], tokens=["7개 업종"]),
        R("safety", "안전거래", "spec", "text", "B2B — 안전거래·비수탁·NCNDA",
          states=["guest"], tokens=["안전거래", "비수탁", "NCNDA"]),
        R("fee_5to7", "수수료", "spec", "text", "B2B — 성사 시 FOB 5~7%",
          states=["guest"], tokens=["FOB 5~7%"]),
        R("pre_negotiation", "사전 조율", "functional", "selector", "B2B — AI 사전 조율 UI",
          states=["guest"], selectors=["#pre-negotiation", "#pnLab"], exist_only=True, visible=False, min_count=1),
        R("inquiry_form", "RFQ·문의", "functional", "selector", "B2B — RFQ·문의 폼",
          states=["guest"], selectors=["#rfqForm", "#submitBtn"], min_count=1),
        R("my_link", "통합 MY", "integration", "link", "B2B — 공급+바이어 통합 MY 로그인 링크",
          states=["guest"], href_regex=r"cloud\.aidodo\.kr/account/\?site=b2b.*next=.*b2b\.aidodo\.kr(%2F|/)my"),
        R("api_presets", "API", "integration", "api", "B2B — GET /v1/b2b/pre-negotiation/presets 7개 업종",
          states=ALL, method="GET", path="/v1/b2b/pre-negotiation/presets", auth="guest", expect_status=[200],
          json_equals={"ok": True, "count": 7}),
        R("api_suites_health", "API", "integration", "api", "B2B — 세일즈·EDC 스위트 헬스",
          states=ALL, method="GET", path="/v1/sales-suite/health", auth="guest", expect_status=[200], json_has=["ok"]),
    ]
    api = api_common("b2b", "b2b.aidodo.kr")
    specs["b2b"] = {"slug": "b2b", "version": VERSION, "updated": UPDATED, **s, "source_docs": [s["doc"]],
        "role_matrix": {"guest": "7개 업종·워크플로·안전거래 공개, 문의 폼", "worker": "위젯 손님·세션 승계", "owner": "위젯 사장님·세션 승계, b2b /my/ 링크"},
        "rules": rules, "api_rules": api}

    # ───────────────────────────── bpo ─────────────────────────────
    s = SITES["bpo"]
    rules = common_rules("bpo", s) + [
        R("desks_9", "9대 업무 콘솔", "spec", "selector", "BPO — 01~09 데스크 콘솔 카드",
          states=["guest"], selectors=["#desk-01", "#desk-02", "#desk-03", "#desk-04", "#desk-05", "#desk-06", "#desk-07", "#desk-08", "#desk-09"],
          min_count=1),
        R("desks_text", "9대 업무 콘솔", "spec", "text", "BPO — 위탁 가능 9대 업무",
          states=["guest"], tokens=["9대 업무"]),
        R("desk_names", "9대 업무 콘솔", "spec", "text", "BPO — 아웃바운드·인바운드·해외영업·수출입·재무·리서치·영업·규제·조달",
          states=["guest"], tokens=["아웃바운드", "인바운드", "해외영업", "수출입", "재무", "리서치", "AI 영업", "규제", "조달"]),
        R("tracks", "수익 모델", "spec", "text", "BPO — 트랙 A 월정액·트랙 B 순마진 50:50",
          states=["guest"], tokens=["트랙 A", "트랙 B", "50:50", "월정액", "순마진"]),
        R("pilot_price", "파일럿 가격", "spec", "text", "BPO — 2주 파일럿 99만~150만 원",
          states=["guest"], tokens=["99만", "150만"]),
        R("inquiry_form", "위탁 문의", "functional", "selector", "BPO — 위탁 문의 폼",
          states=["guest"], selectors=["#rfqForm", "#submitBtn"]),
        R("api_bpo_suite", "API", "integration", "api", "BPO — GET /v1/bpo-suite/health",
          states=ALL, method="GET", path="/v1/bpo-suite/health", auth="guest", expect_status=[200], json_has=["ok"]),
        R("api_bpo_calls", "API", "integration", "api", "BPO — GET /v1/bpo/calls 콜센터 큐",
          states=ALL, method="GET", path="/v1/bpo/calls", auth="guest", expect_status=[200], json_has=["ok"]),
    ]
    api = api_common("bpo", "bpo.aidodo.kr")
    specs["bpo"] = {"slug": "bpo", "version": VERSION, "updated": UPDATED, **s, "source_docs": [s["doc"]],
        "role_matrix": {"guest": "9대 업무·트랙 공개, 위탁 문의", "worker": "위젯 손님·세션 승계", "owner": "위젯 사장님·세션 승계"},
        "rules": rules, "api_rules": api}

    # ───────────────────────────── axc ─────────────────────────────
    s = SITES["axc"]
    rules = common_rules("axc", s) + [
        R("hero", "정체성", "spec", "text", "AXC — 작가 리노의 AX 경영진단·24시간 AI 명함",
          states=["guest"], tokens=["AX 경영진단", "작가 리노", "24시간 AI 명함"]),
        R("report_149", "진단 상품", "spec", "text", "AXC — 4쪽 진단서 $149·Gumroad",
          states=["guest"], tokens=["$149", "4쪽", "Gumroad"]),
        R("packages", "패키지", "spec", "text", "AXC — 40만·80만·150만 원 패키지·특강",
          states=["guest"], tokens=["40만", "80만", "150만", "특강"]),
        R("self_check", "무료 자가진단", "functional", "selector", "AXC — 무료 자가진단 체크리스트",
          states=["guest"], selectors=["#check", "#checklist"], min_count=1),
        R("documents", "진단서", "spec", "selector", "AXC — 진단서·자료 섹션(#documents)",
          states=["guest"], selector="#documents", visible=False, exist_only=True),
        R("api_axc_main", "페이지", "integration", "api", "AXC — axc.aidodo.kr 200",
          states=ALL, method="GET", path="https://axc.aidodo.kr/", auth="guest", expect_status=[200]),
        R("api_axc_en", "다국어 페이지", "integration", "api", "AXC — /en/ 200",
          states=ALL, method="GET", path="https://axc.aidodo.kr/en/", auth="guest", expect_status=[200]),
    ]
    api = api_common("axc", "axc.aidodo.kr")
    specs["axc"] = {"slug": "axc", "version": VERSION, "updated": UPDATED, **s, "source_docs": [s["doc"]],
        "role_matrix": {"guest": "무료 자가진단·$149 진단서·패키지 공개", "worker": "위젯 손님·세션 승계", "owner": "위젯 사장님·세션 승계"},
        "rules": rules, "api_rules": api}

    # ───────────────────────────── geo ─────────────────────────────
    s = SITES["geo"]
    rules = common_rules("geo", s) + [
        R("diag_form", "무료 진단", "functional", "selector", "GEO — 무료 진단 폼·19개 항목",
          states=["guest"], selectors=["#diagForm", "#q", "#runBtn"]),
        R("items_19", "19항목 진단", "spec", "text", "GEO — 19항목 진단",
          states=["guest"], tokens=["19항목"]),
        R("four_ai", "4대 AI 실측", "spec", "text", "GEO — Gemini·ChatGPT·Perplexity·Claude 실측",
          states=["guest"], tokens=["Gemini", "ChatGPT", "Perplexity", "Claude"]),
        R("free_kamf", "무료 일원화", "spec", "text", "GEO — 무료 0원·캄프 일원화",
          states=["guest"], tokens=["0원", "캄프"]),
        R("agents", "자동 에이전트", "spec", "selector", "GEO — 자동 에이전트(#agents·#runnerStatus)",
          states=["guest"], selectors=["#agents", "#runnerStatus"], min_count=1),
        R("visibility", "시험성적표", "functional", "selector", "GEO — 시험성적표·인용 시각화(#visibility)",
          states=["guest"], selectors=["#visibility", "#visForm", "#visRun"], min_count=1),
        R("visibility_text", "시험성적표", "spec", "text", "GEO — 시험성적표 문구",
          states=["guest"], tokens=["시험성적표"]),
        R("data_openness", "데이터 개방", "spec", "selector", "GEO — 데이터 개방 설정(#data-openness)",
          states=["guest"], selector="#data-openness", visible=False, exist_only=True),
        R("api_geo_health", "API", "integration", "api", "GEO — GET /v1/geo/health",
          states=ALL, method="GET", path="/v1/geo/health", auth="guest", expect_status=[200], json_has=["ok"]),
        R("api_geo_trends", "페이지", "integration", "api", "GEO — /trends/ 200",
          states=ALL, method="GET", path="https://geo.aidodo.kr/trends/", auth="guest", expect_status=[200]),
    ]
    api = api_common("geo", "geo.aidodo.kr")
    specs["geo"] = {"slug": "geo", "version": VERSION, "updated": UPDATED, **s, "source_docs": [s["doc"]],
        "role_matrix": {"guest": "무료 19항목 진단·4대 AI 실측 공개", "worker": "위젯 손님·세션 승계", "owner": "위젯 사장님·세션 승계"},
        "rules": rules, "api_rules": api}

    # ───────────────────────────── showcase ─────────────────────────────
    s = SITES["showcase"]
    rules = common_rules("showcase", s) + [
        R("memo_form", "하루 일기", "functional", "selector", "Showcase — 오늘의 메모 입력·사진·음성",
          states=["guest"], selectors=["#memoForm", "#memoText", "#goBtn"]),
        R("memo_text", "하루 일기", "spec", "text", "Showcase — 오늘의 메모·일기 문구",
          states=["guest"], tokens=["오늘의", "일기", "메모"]),
        R("future", "미래자산", "spec", "text", "Showcase — 나의 미래자산·첫 평가",
          states=["guest"], tokens=["미래자산", "첫 평가"]),
        R("future_dom", "미래자산", "functional", "selector", "Showcase — 미래자산·월간 일기·판단 리포트 뷰 DOM",
          states=["guest"], selectors=["#view-future", "#view-digest", "#report", "#futureEst"], exist_only=True, visible=False, min_count=1),
        R("digest_text", "판단 리포트", "spec", "text", "Showcase — 월간 일기·오늘의 내 판단 리포트",
          states=["guest"], tokens=["월간 일기", "오늘의 내 판단 리포트"]),
        R("open_free", "오픈테스트", "spec", "text", "Showcase — 오픈테스트 무료·기업 파일럿",
          states=["guest"], tokens=["오픈테스트", "무료", "기업 파일럿"]),
        R("guest_hint", "로그인 상태", "spec", "text", "Showcase 비로그인 — 로그인하지 않았습니다 안내",
          states=["guest"], tokens=["로그인하지 않았습니다"]),
        R("api_showcase_page", "페이지", "integration", "api", "Showcase — showcase.aidodo.kr 200",
          states=ALL, method="GET", path="https://showcase.aidodo.kr/", auth="guest", expect_status=[200]),
    ]
    api = api_common("showcase", "showcase.aidodo.kr")
    specs["showcase"] = {"slug": "showcase", "version": VERSION, "updated": UPDATED, **s, "source_docs": [s["doc"]],
        "role_matrix": {"guest": "메모·미래자산·리포트 미리보기, 로그인 안내", "worker": "위젯 손님·세션 승계", "owner": "위젯 사장님·세션 승계"},
        "rules": rules, "api_rules": api}

    # ───────────────────────────── cs ─────────────────────────────
    s = SITES["cs"]
    rules = common_rules("cs", s) + [
        R("brand", "정체성", "spec", "text", "CS — 도리·고도리·도도·16개 상담 에이전트·5개국어",
          states=["guest"], tokens=["도리", "고도리", "도도", "16개 상담 에이전트", "5개국어"]),
        R("views", "고객센터 뷰", "spec", "selector", "CS — 상담·에이전트·TRACE·법인·GEO 뷰",
          states=["guest"], selectors=["#view-consult", "#view-agents", "#view-trace", "#view-corp", "#view-geo"], exist_only=True, visible=False),
        R("chat", "도리 상담", "functional", "selector", "CS — 상담 입력·대화 로그·접수 버튼",
          states=["guest"], selectors=["#chatLog", "#chatInput", "#openIntake"], min_count=1),
        R("admin_link", "관리자 연계", "integration", "link", "CS — 통합 관리자(#cs) 링크",
          states=["guest"], path_contains="cloud.aidodo.kr/admin/#cs"),
        R("site_links", "플랫폼 연계", "integration", "link_hosts", "CS — 12개 플랫폼 링크",
          states=["guest"], hosts=[h for h in HUB_HOSTS if h != "cs.aidodo.kr"]),
        R("api_cs_suite", "API", "integration", "api", "CS — GET /v1/cs-suite/health",
          states=ALL, method="GET", path="/v1/cs-suite/health", auth="guest", expect_status=[200],
          expect_text=["cs-suite"]),
        R("api_dodo_plaza", "도도 광장 연계", "integration", "api", "CS — 도도 광장 worklog/meta(승인 정본 직결)",
          states=ALL, method="GET", path="/v1/dodo/worklog/meta", auth="guest", expect_status=[200], json_has=["ok"]),
    ]
    api = api_common("cs", "cs.aidodo.kr")
    specs["cs"] = {"slug": "cs", "version": VERSION, "updated": UPDATED, **s, "source_docs": [s["doc"]],
        "role_matrix": {"guest": "도리 상담·접수 공개, 16 에이전트·12개 플랫폼 링크", "worker": "세션 승계·손님", "owner": "세션 승계·사장님"},
        "rules": rules, "api_rules": api}

    # api kind 규칙은 api_rules 목록으로 이동 (중복 제거)
    for slug, sp in specs.items():
        moved = []
        keep = []
        for r in sp["rules"]:
            if r.get("kind") == "api":
                rr = {k: v for k, v in r.items() if k not in ("kind", "states", "viewports")}
                rr.setdefault("auth", "guest")
                moved.append(rr)
            else:
                keep.append(r)
        sp["rules"] = keep
        sp["api_rules"] = list(sp.get("api_rules", [])) + moved

    os.makedirs(OUT, exist_ok=True)
    for slug, sp in specs.items():
        with open(os.path.join(OUT, f"{slug}.json"), "w", encoding="utf-8") as f:
            json.dump(sp, f, ensure_ascii=False, indent=1)
    print(f"wrote {len(specs)} specs → {OUT}")
    for slug, sp in specs.items():
        print(f"  {slug}: {len(sp['rules'])} ui rules + {len(sp['api_rules'])} api rules")


if __name__ == "__main__":
    build()
