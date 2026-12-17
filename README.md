# AX Cloud — 공식 홈페이지 (cloud.aidodo.kr)

케이알시스(KRSYS Inc.)의 중소기업용 클라우드 AX SaaS **AX Cloud** 공식 홈페이지입니다.
정적 사이트(GitHub Pages)로, 빌드 과정 없이 이 폴더의 파일이 그대로 배포됩니다.

## 구성

| 경로 | 내용 |
|---|---|
| `index.html` | 홈 (한국어가 원문, `assets/ax-en.js`의 사전으로 KO/EN 즉시 전환) |
| `assets/ax.css` | 스타일 (다크 네이비 · 골드 · 화이트, b2b.aidodo.kr과 같은 계열) |
| `assets/ax.js` | 언어 전환, 스크롤 리빌, 도입 문의 폼 전송 |
| `assets/ax-en.js` | 영어 문구 사전 (`window.AX_EN`) |
| `assets/lee-youngdo-panc.jpg` | 대표(창업자·의장) 사진 — 판크 명함 카드 |
| `assets/og-ax.jpg` | OG/Twitter 카드 (1200×630) |
| `robots.txt` · `sitemap.xml` · `llms.txt` | 검색·AI 크롤러용 |
| `CNAME` | `cloud.aidodo.kr` (GitHub Pages 커스텀 도메인) |
| `screenshots/` | 검증 스크린샷 (배포 대상 아님) |
| `make_og.py` | OG 이미지 생성 스크립트 (나눔고딕 Bold/Regular 필요 — 케이알시스 내부 `b2b-aidodo/fonts/`에서 읽음) |

## 페이지 구성 (앵커)

1. `#top` 히어로 — 핵심 메시지, 3계층 요약 카드, 4개 팩트 스트립
2. `#why` 왜 필요한가 — 3개 문제 + 순서 전환
3. `#arch` 구조 — 3계층(도메인 지식·중앙 통제·24시간 실행) + 4단계 실행 흐름
4. `#use` 업무별 적용 — 영업·조달 B2B 소싱 / 재무·경리 정산 / 아웃바운드 콜센터 / 고객 CS
5. `#proof` 1호 자사 실증 — `b2b.aidodo.kr` 3계층 표 + 가동 증빙
6. `#cases` 실증 범위 — 가동 중 3건 + EDC 콜센터 파일럿 설계 모델(구분 표기)
7. `#packages` 도입 패키지 4종 — Starter / Pro / Enterprise / 파일럿 PoC (* 제안 금액 각주)
8. `#guide` 도입 가이드 — 접수 → 범위 확인(1주) → 파일럿(1~4주) → 결과 리포트 → 테넌트 오픈 + FAQ 6문항
9. `#trust` 기반 — 회사·창업자·특허 2건·공통 인프라 + 판크 명함 카드(사진)
10. `#lineup` 라인업·확장 경로 — 5개 제품(KR OFFICE·PANC·KAMF·TRACE·AI DODO) + 엔터프라이즈 10대 업무 영역(`#enterprise`)
11. `#pickle` 판크 × 피클 연동 — 담당 판크(차수빈) AI 명함 상담 + 내 피클 연동(위임 토큰 `dt_`·도도 MCP) + **3줄 이용 가이드** + 일반 웹 폼 안내
12. `#inquiry` 도입 문의 폼 + 바로 연결(판크·이메일·krsys.net·b2b.aidodo.kr)

## 좌측 메뉴(☰ 서랍)

모든 화면 폭에서 **접힘이 기본**입니다. 헤더 왼쪽 `☰` 를 누르면 왼쪽에서 드로어가 열리고
(데스크톱 264px · 모바일 `min(300px,86vw)`), 바깥(베일)·`✕`·`ESC`·메뉴 클릭에서 닫힙니다.

- 메뉴는 5개 테마 그룹 — **클라우드 개요**(7) / **AI 직원 · 도입**(10) / **피클 · 판크 연동**(3) / **운영 · 콘솔**(4: `/lab/`·`/sales/`·`/portal/`·`/admin/`) / **AIDODO 플랫폼**(10개 사이트)
- 예전 헤더 메뉴 6개는 모두 이 서랍으로 옮겼고 앵커·링크는 그대로입니다.
- 헤더에는 `☰` · 로고 · 🥒 피클 연동 · KO/EN · 계정 · 도입 문의만 남습니다.
- 구현: `index.html`(`<aside class="ax-rail" id="axRail">`) · `assets/cloud-rail.js`(열기/닫기) · `assets/ax.css`(`.ax-rail` 절)

## 어드민 `/admin/` 좌측 메뉴(☰ 서랍)

메인과 같은 문법입니다 — 모든 화면 폭에서 **접힘이 기본**이고, 헤더 맨 왼쪽 `☰` 를 누르면
왼쪽에서 300px(`min(300px,86vw)`) 서랍이 열립니다. 바깥(베일)·`✕`·`ESC`·메뉴 클릭에서 닫힙니다.

- 서랍 안 5개 테마 그룹 — **관제 · 회의**(3) / **영업 · 고객 · BPO**(5, `/bpo/` 외부 링크 포함) / **DB · 자동 실행**(3) / **회원 · 정산 · 마켓**(3) / **감사 · 생태계**(4). 그 아래 관리자 키·API·KAMF 통계(`.side-foot`).
- 17개 `data-view`·배지 `id` 13개·위임 클릭 핸들러·카드별 독립 로딩은 그대로입니다(여닫기만 추가).
- 접힌 동안 `aria-hidden="true"`, 열면 현재 뷰 버튼으로 포커스, 닫으면 `☰` 로 복귀.
- 구현: `admin/index.html`(`<nav class="side" id="sideNav">` + `#navToggle`·`#sideVeil`·`#navClose`)
- 검증: `qa_admin_drawer.py`(로컬 fixture) · `verify_admin_drawer_live.py`(라이브, `PLATFORM_ADMIN_KEY`)

## 피클 연동 시트

`assets/cloud-pickle.js` — b2b.aidodo.kr·bpo.aidodo.kr 과 같은 문법입니다.
통합회원으로 로그인돼 있으면 위임 토큰(`dt_`)을 조용히 발급하고, 큰 버튼 한 번으로
「연결 한 줄」(MCP `https://api.aidodo.kr/mcp` + `dt_…`)을 클립보드로 복사합니다.
연동 테스트는 **`b2b:rfq`**(도입 문의 접수 — 이 사이트 폼과 같은 `/api/rfq` 창구) 범위로 확인합니다.
결제·계약·최종 견적은 이 토큰으로도 통과하지 않습니다(서버 가드레일).

## 문의 폼

`assets/ax.js`가 다음 엔드포인트로 JSON을 전송합니다.

- `POST https://b2b-aidodo-api.onrender.com/api/rfq`
- `vertical: "AX Cloud SaaS"` (고정) · `role: "SMB"` · `source: location.href` · `lang: ko|en`
- 필수: `company`, `email` / 허니팟: `company_url` (채워지면 서버가 조용히 버림)
- 201 + `id` → 접수번호 표시. 429/400/네트워크 오류는 안내 문구 + `bitcard1@gmail.com` 대체 경로

**CORS**: API는 `ALLOWED_ORIGINS`에 있는 오리진만 허용합니다.
`https://cloud.aidodo.kr`가 Render 환경변수에 등록되어 있어야 브라우저 폼 전송이 동작합니다
(2026-12-11 등록 완료: `https://b2b.aidodo.kr,https://aidodo.kr,https://cloud.aidodo.kr`).
다른 도메인으로 옮길 때는 이 목록에 오리진을 추가해야 합니다.

## 배포

```bash
git add -A && git commit -m "..." && git push origin main
```

- GitHub Pages: `main` 브랜치 `/` 루트, 커스텀 도메인 `cloud.aidodo.kr`, Enforce HTTPS 켜짐.
- DNS(uhost): `cloud` → `bitcard1-art.github.io` CNAME 레코드.
- `https://bitcard1-art.github.io/kr-ax-cloud/`는 커스텀 도메인으로 301 리다이렉트됩니다.

## 실증 표기 원칙

가동 중인 자사 시스템(`b2b.aidodo.kr`, IT·영업 AX, 재무·경리 AX)과 설계 단계 모델(EDC 콜센터 정형 OB AX)을
화면에서 구분해 표기합니다. 확인되지 않은 고객사 실적·수치는 게재하지 않습니다.

## 고객사 포털 `/portal/`

테넌트 포털 토큰(`pp_…`) 또는 관리자 SSO 미리보기로 들어간다. 좌측 메뉴:

| 메뉴 | 내용 |
|---|---|
| 대시보드 | 승인 대기·오늘 처리·Shadow Run·전체 작업 + 승인 대기 최근 건 |
| 승인 대기함 | 작업 선택 → 요청·AI 초안·PPR 판정 근거 → 승인/반려(사유 필수), 30초 새로고침 |
| 진행 현황 · 견적(B2B/BPO) | 접수→사업성/매칭→견적 확인→계약/지원→사후관리 퍼널, 발행 견적 수락/수정 요청, 납품 자료, 유지보수 티켓, 견적 TRACE |
| **AI 아웃소싱 (6대 업무)** | 6대 위탁 업무 카드 → 서비스별 입력 폼(**예시 채우기**) → **실행 요청** → 산출물 리포트·표·CSV/MD 다운로드 → **승인/수정 요청**, 검증(sample) 작업 삭제, TRACE |
| PPR 승인선 | 모듈별 자동 승인 한도·승인 필수 행동/키워드·금지 행동·Shadow Run |
| TRACE 감사 로그 | 전체 판정 이력(액션·주체·근거 필터) |

- BPO 화면은 `api.aidodo.kr /v1/portal/bpo` 를 쓴다(6대 서비스 정의·산출물 생성·PPR·TRACE). KO/EN 지원.
- 검증: `python3 verify_bpo_live.py` (라이브, 포털 토큰 필요) · `python3 verify_bpo_local.py` (로컬 API+정적서버, `ALLOWED_ORIGINS` 에 로컬 오리진 추가)
