## 2026-12-21 (3) — 🔑 카카오 로그인 KOE205 해결 — Supabase Custom OAuth Provider(`custom:kakao`) 우회

- **요청**: AIDODO 통합회원 카카오 로그인 `KOE205`(account_email 동의항목 없음 — 비즈 앱 전환 전)를 사업자등록증 없이 지금 당장 로그인 가능하도록.
- **실측 원인**: Supabase 내장 Kakao 제공자는 authorize URL 에 `account_email` 을 하드코딩(`supabase/auth#2574`). Supabase "Allow users without an email" ON 저장 후에도 `kauth.kakao.com/oauth/authorize?...&scope=account_email+profile_image+profile_nickname` 그대로. `scopes` 옵션은 기본 scope 에 **추가**만 됨(제거 불가).
- **우회**: Supabase **Custom OAuth Provider**(OAuth2 · 수동 설정) `custom:kakao` 생성 — authorization `https://kauth.kakao.com/oauth/authorize`, token `https://kauth.kakao.com/oauth/token`, userinfo `https://api.aidodo.kr/v1/account/oauth/kakao/userinfo`, scopes `profile_nickname,profile_image`, Allow users without email ON, PKCE(S256) 기본.
- **API(`b2b-aidodo-api` `d99c156` → 서울 Lightsail 배포)**: `GET /v1/account/oauth/kakao/userinfo` 추가 — Bearer 카카오 access token → `kapi.kakao.com/v2/user/me` → GoTrue 표준 클레임(`sub`=카카오 ID, `name`/`nickname`, `picture`, `email`=`kakao-<id>@kakao-oauth.aidodo.kr` 자리표시자, `email_verified:true`). `GET /v1/account/config` 에 `oauth.kakaoProvider="custom:kakao"` 공개(account api 1.3.0). test 5건 PASS.
- **프론트(`account/index.html` `5c40466`)**: `/v1/account/config.oauth.kakaoProvider` 가 있으면 카카오 버튼(signInWithOAuth·authorize 대체 경로)과 연결된 로그인 수단 linkIdentity 를 그 프로바이더로 연다 · identities 의 `custom:kakao` 신원은 '카카오'로 표시 · Google·이메일·redirectTo 유지.
- **라이브 검증**: `cloud.aidodo.kr/account/` 에서 「카카오로 계속하기」 → `kauth.kakao.com/oauth/authorize?...&scope=profile_nickname+profile_image&code_challenge=…S256` (account_email 없음) → `accounts.kakao.com/login` 정상 도달. `api.aidodo.kr/v1/account/oauth/kakao/userinfo` 무토큰·가짜 토큰 401 확인.
- **미검증**: 실제 카카오 동의→콜백→세션 생성 끝단은 원격 브라우저 로그인 시 카카오 CAPTCHA 로 막혀 영도 님 폰에서의 1회 실로그인 확인이 필요.

## 2026-12-20 (2) — ♻️ RSI 자기개선 뷰(`#rsi`) · `#trace` 도도 광장→RSI 연결 현황

- **요청**: 사용자 "도도광장에 모인 의견이나 합리적인 판단으로 rsi가 되어야함" — 도도 광장 의견·합의·통합 TRACE 판단/피드백을 RSI(재귀적 자기 개선 1~9단계) 루프로 자동 연결.
- **사이드 메뉴**: `♻️ RSI 자기개선 (도도 광장)`(`data-view="rsi"`, 해시 `#rsi`) 추가 · `navRsi` 배지 = 의장 승인 대기(없으면 전체) 건수 · 자동 갱신 대상(`AUTO_REFRESH_VIEWS`)에 `rsi` 포함.
- **`#rsi` 뷰(`view-rsi`)**: KPI 4장(RSI 개선 후보 · 의장 승인 대기 · 적용·반영 · 효과 측정/환류) · 흐름 체인(도도 광장 협의 → 합리적 판단 → RSI 후보 → 저위험 자동/의장 PPR 승인선 A4·A5 → 적용 → 효과 측정 → 환류) · 필터(키워드·상태·RSI 단계·테스트 표시) · `지금 스캔`(POST `/v1/admin/rsi/scan`) · 후보 카드(합리성 점수·단계·기준 적중 근거·게이트 사유·출처 안건 TRACE/통합 TRACE·환류 상태·이력 + 의장 승인/보류/반려·효과 측정 입력 + 원 TRACE 점프) · 기준/1~9단계/의장 고유 권한 안내 패널.
- **`#trace` 뷰**: `🏛️ 도도 광장` 아래 `♻️ 도도 광장 → RSI 자기개선 연결` 스트립(`#wfRsiPanel`) — 4개 지표 + 최근 후보 4장(클릭 → `#rsi`) · `#traceRefresh` 가 RSI 도 함께 갱신.
- **연동 API**: `GET /v1/dodo/rsi/meta`·`summary`·`proposals`, `POST /v1/admin/rsi/scan`·`proposals/:id/decide`·`measure` (api `ad26b66`).
- **라이브 검증**: `work/verify_dodo_rsi_live.py` **34/34** (1440·390 가로 넘침 0 · 콘솔/페이지 에러 0 · `admin-rsi-live-{1440,390}.png` · `admin-trace-rsi-live-{1440,390}.png` · `office-rsi-live-{1440,390}.png` · `office-rsi-consult-{1440,390}.png`) · 테스트 데이터 정리 후 원장 원복(38/0/50).
- **커밋**: `8594bc7 feat(admin): ♻️ RSI 자기개선 뷰(#rsi) · #trace 도도 광장→RSI 연결 현황` → main push · `cloud.aidodo.kr/admin/` 라이브 확인.

## 2026-12-20 (1) — 🖥️ 어드민 `#trace` 통합 TRACE 6단계 상황판 · 🏛️ 도도 광장(본부 간 협의) · 전체 5단계 흐름 상황판

- **요청**: 이영도 의장 — "Admin 에서 내가 확인, 볼수 있게 만들고" · "도도광장은 부서간, 본분간 협의 공간을 만들어야지!"
- **커밋**: `f3bd3f4`(통합 TRACE 상황판·5단계 흐름·도도 광장) → `29efe4b`(협의 표시·폴백 배지·검증 스크립트) → `513ceef`(overview 협의 현황) → `6160fc2`(협의 집계 정확화) — `admin/index.html` 만 수정, `cloud.aidodo.kr/admin/` 배포.
- **`overview` — 🧭 AIDODO 5단계 전체 흐름(`#ovFlow`)**: 인입 창구(문의·CS·TRACE 인입) → 본부 실행·부서 협업(협업 기록·영역·🏛️ 도도 광장 협의 현황·기록) → 통합 TRACE 6단계(진행·승인 대기·종결·차단) → 자율 게이트 A0~A5·의장 PPR 승인선(A4·A5·A0~A3·도도 오피스 결재 큐) → 가르미×에듀·RSI(TRACE Feedback 기록). 값은 `/v1/platform/overview`·`/v1/admin/cs/summary`·`/v1/admin/trace/unified`·`/v1/admin/trace/dodo/queue`·`/v1/dodo/worklog` 실응답만 사용(하드코딩 없음). 카드 버튼으로 `#trace` 필터 점프.
- **`#trace` — 🧭 통합 TRACE 6단계 상황판(`#utPanel`)**: `GET /v1/admin/trace/unified?limit=500` 실데이터. 통계 카드(전체·진행 중·사람 승인 대기·종결·차단, 클릭 필터) · 필터(키워드·인입 사이트·업무 영역·상태·자율 게이트 A0~A5/자동/사람 승인 · 테스트·시뮬레이션 건 기본 숨김 토글) · 카드마다 상태·게이트 배지·담당(모듈)·6단계 진행바(상황·판단·근거·실행·결과·피드백)·판단 요약 · **펼쳐 보기**: `GET /v1/admin/trace/unified/:traceId` → 6단계 처리 과정(행위자·요약·payload) · 판단 근거(증거 목록·신뢰도·대안·미결) · 자율 게이트·PPR 승인 상태(사유·검토자·도도 오피스 결재 문서·PPR 히스토리) · 연결 원장.
- **🛡️ 자율 게이트 A0~A5 · 의장 PPR 승인선(`#utApprovePanel`)**: 승인 대기(A4·A5·`requires_human`) ↔ 승인 결과(종결·반려) 2열, `GET /v1/admin/trace/dodo/queue` 결재 대기 큐 표시, 항목 클릭 시 해당 TRACE로 점프. 네비 `navTrace` 배지 = 승인 대기 건수.
- **🏛️ 도도 광장(`#wfPanel`)**: `GET /v1/dodo/worklog`(TRACE 원장 trace_logs + 통합 TRACE 직결, admin). ① 협의 안건 — 주관 본부 ↔ 협조 본부, 협의 상태(협의중·합의완료·이관·의장 승인 요청), 안건·판단 근거·요청 결과, 주고받은 협의 의견 스레드(의견·검토·조건·산출물) + 이벤트 이력 + 의장 승인 상신 문서 ② 업무 처리·산출물 기록 — 주관·협조, 처리 내용, 결과·공유 포인트. 구분(협의/기록)·본부·유형·상태·키워드·테스트 필터. 통합 TRACE 목록·상세에서도 협의 안건이면 `consult.trace_id`로 결합해 주관↔협조·협의 상태·의견 수를 표시(미결합 시 outcome 기반 폴백 배지). API 미배포 시 통합 TRACE 폴백 안내(구현 포함).
- **기존 유지**: `☰` 좌측 서랍 · TRACE×PAY 대조 · PPR 비교 · 기록 조회 표 · 20초 자동 갱신(`trace` 뷰 추가).
- **라이브 검증**: `verify_admin_trace_live.py` **30/30** (1440×900 · 390×844) — 5단계 카드 실데이터, `#trace` 카드·6단계 진행바·게이트 배지, 상태/게이트 A4/협업 영역/키워드/테스트 토글 필터, 상세 펼치기, 승인선 패널, 도도 광장 카드(worklog 200), 가로 넘침 0, 콘솔·페이지 에러 0.
- **스크린샷**: `downloads/admin-flow-live-{1440|390}.png` · `admin-trace-live-{1440|390}.png` · `admin-trace-live-detail-{1440|390}.png` · `admin-plaza-live-{1440|390}.png` (목 협의 스레드: `admin-plaza-consult-{1440|390}.png`).

## 2026-12-19 (9) — 🦶 공용 푸터 정리(운영 법인 + AX Cloud 한 줄 · ko/en) · 모바일 잘림 방지

- **공용 푸터(aidodo-official)**: 전 플랫폼 요금표 벽·실증·브랜드 구분 문단 제거 → 운영 법인 + AX Cloud 한 줄 안내(ko/en). `<html lang>` 에 맞춰 전환, 모바일 잘림 방지 스타일.

## 2026-12-19 (8) — 🔗 통합회원 마이페이지 '연결된 로그인 수단' — 다른 이메일의 소셜 계정 추가 연결(linkIdentity)

- **요청**: 사용자가 `cloud.aidodo.kr/account/`(계정 설정 → 연결된 계정)에서 서로 다른 이메일의 소셜 계정을 한 계정으로 묶는 1번 방식 확정.
- **`account/index.html` — 연결된 로그인 수단 패널(`#identitiesPanel`)**: 프로필 패널 아래에 추가. 로그인된 사용자의 Supabase `identities`(`GET /auth/v1/user`)를 **이메일 · Google · 카카오 · 네이버** 4행으로 표시 — 각 수단의 연결 여부 배지(연결됨/연결 안 됨/준비 중)와 연결된 이메일, 상단 `N개 연결됨`.
- **추가 연결(linkIdentity)**: `auth/v1/settings`에서 활성화된 소셜 제공자(Google·Kakao) 중 아직 연결되지 않은 수단에 **연결하기** 버튼. 클릭 시 `GET /auth/v1/user/identities/authorize?provider=…&redirect_to=…?all=1&skip_http_redirect=true`(Bearer 내 access_token) → `{ url }` 로 Google 동의 화면 이동 → 콜백(`#access_token=…`)에서 계정 설정(통합 MY)에 머물며 성공 안내·identities 갱신. 미활성 제공자(Kakao·Naver)는 `준비 중` 표시(버튼 없음).
- **연결 해제(unlinkIdentity)**: `DELETE /auth/v1/user/identities/{identity_id}`. **로그인 수단이 2개 이상일 때만** 버튼을 내주고(확인 대화상자), 마지막 1개는 버튼 없음 + 안내 문구. 오류(`single_identity_not_deletable`·`manual_linking_disabled`·`email_conflict_identity_not_deletable`·`identity_not_found`)별 문구.
- **콜백 오류**: `identity_already_exists`(다른 계정/이 계정)·`access_denied`(취소)·`manual_linking_disabled` → 로그인 화면으로 내보내지 않고 대시보드 패널 안에 안내. 연결 콜백은 `afterAuth(fresh)` 역할 라우팅을 타지 않아 다른 사이트로 튕기지 않는다(`handleLinkCallbackSuccess`·`handleLinkCallbackError`).
- **SSO 쿠키 전용(ssoOnly)·사이드 서랍**: 쿠키 세션만 있으면 연결 관리 안내(직접 변경 불가). ☰ 서랍에 **연결된 계정** 메뉴 추가 → `#identitiesPanel` 이동.
- **5개국어**: ko·en·ja·vi·zh 문구·오류 메시지(변수 `{provider}`·`{n}`).
- **검증(로컬 목, Playwright)** — `qa_account_identities.py` **78/78**: 1440·390 4행·연결 수·이메일 표시·준비 중·연결 해제 2개·넘침 0, 신원 1개 해제 불가, authorize 요청(경로·provider·skip_http_redirect·redirect_to=?all=1·Bearer·apikey)→mock Google→콜백 성공(성공 안내·2개 갱신·marker 제거·역할 화면 미이동), 연결 오류 콜백 4종, 해제 성공/오류 2종, 5개국어, ssoOnly, 사이드 서랍. 콘솔·페이지 에러 0.
- **검증(라이브, Playwright)** — `verify_account_identities_live.py` **28/28**: 로그인 전 로그인 폼·패널 숨김, 로그인 후(1440·390) 실 Supabase identities(email 1개)·이메일 표시·Google '연결하기'·카카오/네이버 준비 중·가로 넘침 0·콘솔/페이지 에러 0. Google '연결하기' 클릭 → `GET /auth/v1/user/identities/authorize` 200 `{url}` → Google 동의 화면 이동 확인(**Manual Linking 활성 상태**, 동의하지 않아 실제 연결 없음). 계정 세션은 종료 시 로그아웃.
- **스크린샷**: `downloads/account-linked-identities-1440.png` · `downloads/account-linked-identities-390.png` · `downloads/account-linked-identities-390-en.png` · `downloads/account-linked-identities-live-1440.png` · `downloads/account-linked-identities-live-390.png`
- **참고**: Supabase 대시보드의 Google OAuth·Manual Linking 설정은 별도 서브에이전트 담당(이 작업은 코드·배포·프론트 검증만). Manual Linking 이 꺼져 있으면 연결 시작 시 `계정 연결 기능이 아직 준비 중입니다` 안내가 뜨고, 켜지는 순간 코드 수정 없이 작동한다.

---

## 2026-12-19 (7) — 🔐 통합회원 간편 로그인 자리(Google · 카카오 · 네이버) — auth/v1/settings 연동

- **커밋 `129a6cb`** — `account/index.html`: 로그인·회원가입 탭 아래 `또는 간편 로그인` 구분선 + **Google로 계속하기 · 카카오로 계속하기 · 네이버로 계속하기** 버튼 3종. 비밀번호 재설정 탭에서는 숨김.
- **자동 작동** — 페이지 로드 때 `GET auth/v1/settings` 의 `external.google` · `external.kakao` 를 읽어 `data-ready` 로 반영. Google · Kakao 는 `supabase.auth.signInWithOAuth({ provider, options: { redirectTo } })`(supabase-js UMD 는 클릭 때만 로드, 실패 시 같은 `/auth/v1/authorize` 주소로 대체). `redirectTo` 는 현재 URL 의 `?site=` · `?redirect=`(·`next`·`return_to`) 를 보존한 `https://cloud.aidodo.kr/account/…`. Supabase 에서 제공자를 켜는 순간 코드 수정 없이 바로 작동한다.
- **미연결 안내** — 아직 꺼진 제공자는 누르면 깨진 OAuth 화면 대신 버튼 아래 `아직 연동 설정 중입니다. 이메일로 로그인하거나 잠시 후 다시 시도해 주세요.` 안내(이동 없음).
- **Naver 자리** — `data-provider="naver"`. 서버 `/v1/account/config` 의 `oauth.naver` 플래그(또는 `external.naver`)가 켜지면 `https://api.aidodo.kr/v1/account/oauth/naver/start?redirect_to=…&site=…` 로 보낸다.
- **OAuth 복귀 콜백** — `#access_token=`(암시적 흐름, `type` 없음)도 세션으로 인식하도록 `parseRecovery` 보완, `?code=`(PKCE) 교환 유지. 콜백 처리 뒤 URL 에서 인증 파라미터만 지우고 `?site=`·`?redirect=` 는 남긴 채 기존 `afterAuth()`(SSO 쿠키 `.aidodo.kr` 발급 → 프로필·역할 동기화 → `redirect` 이동)로 이어진다. `nextTarget()` 이 `?redirect=` 도 같은 허용목록(`*.aidodo.kr`)으로 인정. 동의 취소(`#error=access_denied`)는 로그인 화면 + 안내.
- **5개국어** — 언어 선택에 `ja · vi · zh` 추가(계정 페이지는 그동안 ko·en 만 있었다). 간편 로그인 문구·안내는 5개국어 번역, 나중 키는 사전에 없으면 en → ko 순서로 넘어간다(`t()`·부속 사전 fallback 보완).
- **검증(라이브, Playwright)** — `verify_account_social_live.py` 41/41: 1440×900 · 390×844 버튼 3종·가로 넘침 0·콘솔 에러 0·페이지 에러 0, `data-ready` = `auth/v1/settings` 실측(google=false·kakao=false·naver=false·email=true), 미연결 3종 클릭 → 안내·이동 없음, 회원가입 탭 노출·재설정 탭 숨김, 5개국어 문구, (모의) 암시적 콜백 → `/v1/auth/session` → `?redirect=` 이동, 취소 콜백 안내.
- **스크린샷**: `downloads/account-social-1440.png` · `downloads/account-social-390.png` · `downloads/account-social-1440-note.png` · `downloads/account-social-390-note.png` · `downloads/account-social-390-ja.png` · `-vi.png` · `-zh.png`

---

## 2026-12-19 (6) — 계정: 사장님 권한 판별·역할 표기 통일 · KAMF MY 바로가기·권한 안내 · 상태/용어

- **역할 표기 통일** — `roleInfo()`가 API 라벨보다 `사장님`(owner) / `손님`(customer) 과 범위 문구를 쓴다(전체 MY·역할 카드·역할 신청·사이드 서랍·계정 위젯 라벨도 `손님`·`손님 모드`, en: Guest).
- **KAMF MY** — `#kmRolePill`을 실제 역할로 계산(사장님/손님/관리자 미리보기). 바로가기 `#kmQuick`: 🏪 내 매장 정보(`#edit`) · 📅 예약·문의(`#reserve`) · 🧾 사전 문진(`#intake`) · 🗂️ 자동 CRM(`#crm`), 사이드 서랍「내 매장 바로가기」 동일 4개.
- **권한 없음 P0 이어서 받기** — `#kmOwnerGate` 3단계(사장님 역할 추가 → 매장 등록·연결 → 동의·개통) + 「사장님 역할 추가하기」 버튼(`POST /v1/account/roles {role:'owner', site:'kamf'}` → `fetchMe` → 사장님 표시) + 매장 등록·동의·콘솔 링크.
- **상태·용어** — 탭 ② `손님·거래처 문의`, `예시 버튼 — 실제 문의·접수가 아니며, 누른 결과는 이 브라우저에만 저장됩니다` 문구 추가, AI 비서 명함 `준비 중 · 연결 전`, 사전조율·카탈로그·CS 로컬 저장 `이 브라우저에만 저장(기기 변경 시 초기화)`, GEO 요약 `실측 중… (10~30초 걸립니다)`, `Supabase Auth`·`CS 인박스`·`연동 전` 등 내부 용어 정리, 푸터 다시 쓰기.
- **모바일** — 프로필 수정 저장/취소 버튼 `white-space:nowrap`·저장 `width:auto`, `cleanDisplayName`(`[테스트]` 머리말 제거) 아바타·이름. 위젯 `initialsOf·shortName` 동일 처리.
- **위젯** — `verified` 플래그·`isVerified()` 추가, bfcache/탭 복귀 시 `loadSession` 재확인, `?v=20261219role1`.
- **검증(라이브·Playwright)** — QA 두 계정으로 KAMF MY pill `사장님`, 바로가기 4개·사이드 서랍 노출, 탭 문구 확인, 전체 MY 역할 카드 `사장님`, 아바타 `김`/이름 `김사장(검수용)`, 영어→한국어 전환 뒤 배너 영문 잡문 0.

---

## 2026-12-18 (5) — 🧭 GEO 보강 — hreflang · FAQ 절 · llms-full.txt 신규

- **요청**: 핸드오프 `🚀 aidodo.kr 1단계 GEO 보강 실행`(패밀리 하위 도메인 감점 해소).
- **hreflang**: `ko` · `ko-KR` · `en` · `en-US` · `x-default` 5개 링크 추가(사이트가 실제 제공하는 KO/EN만 — `?lang=en`이 이미 동작).
- **llms.txt**: 기존 FAQPage 4문항을 `## 자주 묻는 질문 (FAQ)` 절로 추가 + `최종 갱신: 2026-12-18`.
- **llms-full.txt 신규**: `llms.txt` 전문 + `index.html` 본문 발췌 + 생성 고지.
- **검증(라이브)**: `scripts/geo-monitor.mjs` **86 → 100/100 A** · 미통과 0 · 제안 0.
- **커밋**: `5543430 feat(geo): …` → main push · Pages built.

## 2026-12-18 (4) — 📊 일자별 데이터 채굴·보강 통계 API·화면 (API `c014d72` · `120e6c9` · 커밋 `36e178a`)

| 항목 | 내용 |
|---|---|
| 요청 | "Data채굴 현황을 일자별 통계를 만들어줘. 업데이트가 되는건지 모르겠다" — 8초 타임아웃(HTTP 500) 없이 바로 보이는 일자별 통계 |
| API | `GET /v1/admin/mining/daily-stats?days=14` (관리자 가드: X-Admin-Key · 관리자 SSO) · 응답 0.2~0.5초 · rows 최신순 |
| 데이터 | 날짜(KST)별 **신규 매장**(`kamf_place_scores`) · **신규 B2B 기업**(`mined_leads`, 이메일·SNS 보유 포함) · **캐리 이메일/SNS 보강**(시도 포함) · **누적**(매장 / B2B) |
| 소스 | ① DB 표 `mining_daily_stats`(`schema_mining_daily_stats.sql` 적용 시 `mode:'db'`) → ② Storage 스냅샷(`suite-state/mining-daily-stats/v1/snapshot.json`) → ③ 번들 시드(`data/mining-daily-stats-seed.json`) + **오늘 라이브 오버레이**(직전 시각 이후 델타 count · 90초 주기 · `live.json` 영속) |
| 화면 | `#view-mining` 상단 「📊 일자별 데이터 채굴·보강 현황」 — 요약 카드 6개(오늘 신규 매장·B2B 기업·이메일 보강·SNS 보강 · 누적 매장·B2B) · 14일 표(오늘 행 초록 강조·`오늘` 배지 · 새로고침 `?refresh=1` 후 3.5초 재조회) · 1440 6열 / 390 `stack-sm` 카드형 |
| 12-18 실측 | 오늘 신규 매장 **1,440,730** · 신규 B2B **406,124** · 이메일 보유 73,276 · SNS 보유 342,978 · 캐리 이메일 782 / SNS 761(시도 4,755) · 누적 매장 **5,158,111** · B2B **2,733,543** · 최근 7일 활동 5일 |
| 검증 | 로컬 QA(`qa_admin_daily_mining.py` 1440·390 · fixture) · 라이브(`verify_admin_daily_mining_live.py` 1440·390): daily-stats 200 응답 366~538ms · **가로 넘침 0px** · 콘솔/페이지 에러 0 · 실패 요청 0 · 새로고침 `?refresh=1` → 재조회 확인 · 12-18 실데이터 |
| 스크린샷 | `downloads/admin-daily-mining-1440.png` · `downloads/admin-daily-mining-390.png` (+ `-panel.png` 크롭) |
| 남은 일 | ① Supabase SQL Editor 에서 `work/b2b-aidodo-api/schema_mining_daily_stats.sql` 1회 실행 권장 — 부분 인덱스(email/sns/verified/carry_at) + `fetched_at` 인덱스 + `mining_daily_stats` 표 + `mining_daily_stats_refresh()` RPC → API 가 `mode:'db'` 로 전환해 완전 자동 DB 집계(이메일·SNS·캐리 포함). ② 적용 전까지는 `scheduled-actions/📊-일자별-데이터-채굴-보강-스냅샷-갱신` 30분 주기 등록 권장(캐리 결과·당일 이메일/SNS 보유를 스냅샷에 반영 — 등록은 main agent). |

## 2026-12-18 (3) — 🎯 영실이(영업 실행) → 📨 보내미 4단 파이프라인 · SNS 대기 큐 (커밋 `5ff8786` · API `fcdb18f` · `726397d`)

| 항목 | 내용 |
|---|---|
| 요청 | `🔗 캐리 → 영실이(영업실행) → 보내미(이메일·SNS) 연결 구축` — 캐미(수집) → 캐리(연락처·SNS 추출·분류) → 영실이(영업 실행) → 보내미(발송·반송·수신거부) |
| 4단 파이프라인 | `#outreach` 상단에 **4단 파이프라인 현황 카드** — ① 🌺 캐미(발굴 총수·오늘·이메일·SNS) ② 📬 캐리(영실이 인계 건수: carry_leads · kamf_carry) ③ 🎯 영실이(대기 초안·이메일/SNS·승인) ④ 📨 보내미(발송·오늘/상한·SNS 게시 준비·실패·제외). 1440 4열 · 1000px 이하 2열 · 560px 이하 1열 |
| 채널 필터 | 큐 헤더의 셀렉트 → **칩**(`전체 채널` / `✉️ 이메일` / `💬 SNS`). 클릭 시 `GET /v1/platform/outreach/queue?channel=sns` |
| SNS 대기 큐 | 새 패널 `💬 보내미 SNS 대기 큐` (`GET /v1/platform/outreach/sns-queue`) — 플랫폼 배지(LinkedIn·Instagram·Facebook·X·메신저)+색상 · SNS 링크 · 본문 미리보기(`<pre>`) · 글자 수/권장 길이(초과는 붉게) · 상태(대기→게시 준비→발송 완료) · **[게시 승인] · [원클릭 복사] · [미리보기] · [제외]** |
| 안전선 | SNS 는 승인 전 `queued`(대기) → 게시 승인 `ready`(게시 준비) → 복사해 직접 게시 후 [게시 완료]. **자동 발송·자동 게시 없음** — `auto_send:false`, 웹훅 미설정 표시. 이메일은 기존 승인·발송 경로 그대로 |
| API | `GET /v1/platform/outreach/sns-queue` · `POST /v1/platform/outreach/queue/:id/sns-webhook`(설정 시에만) · `/status` 에 `agent`(영실이) · `pipeline` · `carry_handoff` · `sns_queue` 추가 · `/generate` 캐리 소스 `carry_leads` · `kamf_carry` · 플랫폼별 SNS 초안(`buildSnsDraft(lead,{platform})`) |
| 라이브 E2E | `POST /v1/platform/outreach/generate {limit:4, sources:["carry_leads"], channels:["email","sns"], ai:false}` → **초안 4건**(이메일 2: Recht 24/7 · Holly Australia, SNS 2: LinkedIn Recht 24/7 · Instagram Erazero) 모두 `queued` 확인 → SNS 1건 게시 승인 → `ready`(발송 0) 확인 → **테스트 4행 삭제 · carry_leads 커서 0 복원**(큐 39 이메일 queued 로 원복). 외부 메일·SNS 발신 0건 |
| 라이브 설정 | `outreach_config` — `channels:["email","sns"]`, `sources:["kr_companies","global_sme","mined_leads","carry_leads","kamf_carry"]` 로 갱신(승인 후 발송 모드 유지) |
| 검증 | 로컬 목 QA · 라이브 QA(`qa_outreach_youngsil.py` 1440×900 · 390×844): **가로 넘침 0px** · 콘솔 에러 0 · 페이지 에러 0 · 칩 클릭 `queue?channel=sns` 요청 · SNS 미리보기 모달(복사 버튼) 열림 · SNS 카드 2건(Instagram 대기 · LinkedIn 게시 준비) 표시. 단위 테스트 `test/outreach.test.js` 67건 통과(신규 9건) · 캐리 소스 채널별 커서 `{email, sns}` 2차 라이브 실증(`carry_leads` 스캔 8 → 초안 2건 queued → 정리) |
| 스크린샷 | `downloads/outreach-youngsil-1440.png` · `-390.png` · `downloads/outreach-youngsil-sns-1440.png` · `-390.png` · `downloads/outreach-youngsil-sns-filter-1440.png` · `-390.png` |
| 남은 일 | Supabase SQL Editor 에서 `work/b2b-aidodo-api/schema_outreach_carry.sql` 1회 실행 권장 — 캐리 인계 jsonb 필터(mined_leads 270만 · kamf_place_scores 516만 행)가 8초 statement timeout 에 걸리지 않게 하는 부분 인덱스. 미적용 상태에서도 재시도로 동작(라이브 E2E 성공) |

## 2026-12-18 (1) — 👤 `/account/` "내 활동 한눈에" 5대 대시보드 (커밋 `bfe10b2` · `ed454ed`)

| 항목 | 내용 |
|---|---|
| 요청 | 의장 지시 — "각 회원들이 들어가서 볼께 있어야 로그인하지". 로그인 회원이 자기 활동·데이터를 한눈에 보도록 마이페이지를 업그레이드 |
| 구성 | 내 역할 위에 **내 활동 한눈에** 카드 — ① 요약 지표 5개(내 접수 · 진행 중 · 위임 키 · 쇼케이스 기록 · 정산 예정) ② 5탭(신청·진행 / GEO 진단 / 피클 위임 / 예약·상담·일기 / 정산·세금계산서). 기존 내 역할·내 공간(`?tab=` 딥링크)·바로가기·KO/EN 전환은 그대로 |
| ① 신청·진행 | `GET /v1/account/inquiries` — **진행 중(new·screening·quoted)만** 최대 5행(전체 목록은 아래 내 공간 접수 내역과 중복이라 뺐다) · 상태 pill · 고객사 포털/전체 내역 링크 |
| ② GEO 진단 | 회원별 GEO 진단·인용 이력 API 가 아직 없다(`geo_audits`에 회원 식별자 없음, `/v1/trace/geo` 404) → **수치를 지어내지 않고** geo.aidodo.kr 무료 진단·AI 인용 시험 바로가기 카드 + "계정에 자동 저장되지 않는다"는 안내. 서버에 회원별 이력이 생기면 이 자리에 붙인다 |
| ③ 피클 위임 | `GET /v1/delegation/tokens`(에이전트·범위 2개+`+N`·만료·사용) · `GET /v1/delegation/actions`(내 실행만) · 원클릭 폐기 `POST /v1/delegation/tokens/:jti/revoke` — 확인 모달 → 토스트 → 목록 갱신 |
| ④ 예약·상담·일기 | `GET /v1/showcase/sync` 로 **쇼케이스에 남긴 내 기록**(최근 4건) 실연동 + KAMF(사장님 관리)·PRO(내 상담)는 회원별 조회 API 가 없어 바로가기 카드 |
| ⑤ 정산·세금계산서 | `GET /v1/account/earnings`(수익·정산 예정·지급 완료) · `GET /v1/account/invoices`(최근 3건). 0건이면 빈 상태 안내, 받을 돈이 있을 때만 계좌·세무 준비 안내 |
| 로딩 | 섹션마다 자기 API 만 부르고 자기 자리만 다시 그린다 — 느린 API 하나가 화면 전체를 막지 않는다. 실패한 카드에만 [다시 시도] · 401 은 로그인 화면으로 |
| API(별 저장소) | `b2b-aidodo-api` 커밋 `286e21e` — `GET /v1/delegation/actions` 가 같은 경로 상태조회 별칭에 가려 늘 400 이었다. 별칭을 걷고 **회원=본인 실행만·관리자 키=전체·익명 401** 로 고쳤다(실행 로그에 접수 본문이 실려 있어 익명 공개를 닫음). Render 자동배포 완료(`api.aidodo.kr/v1/delegation/actions` 400→401 확인) |
| 검증(로컬) | `qa_account_activity.py` — 60검사 통과(1440·390): 5탭 전환 · 지표 실값 · 종료 건 제외 · 남의 실행 로그 제외 · 폐기 모달→POST→토스트 · 0원이면 준비 안내 없음 · **가로 넘침 0**(320·360·390·430·600·768·1024·1280·1440·1920) · **콘솔/페이지 에러 0** · EN 라벨 |
| 검증(라이브) | `verify_account_activity_live.py` — cloud.aidodo.kr/account/ 로그인 전/후 · 1440·390 에서 5탭 실제 클릭. 실데이터 지표 **접수 32 · 진행 중 30 · 위임 키 6 · 쇼케이스 기록 16 · 정산 예정 ₩0** · 위임 키 4행+전체 보기 · 실행 로그 빈 상태 · **넘침 0px · 콘솔/페이지 에러 0 · 실패 요청 0** |
| 스크린샷 | `downloads/account-mypage-1440.png` · `downloads/account-mypage-390.png` (라이브, 실데이터) · 탭별 `work/kr-ax-cloud/screenshots/account-activity/live-*` |
| 폐기 왕복(라이브) | `verify_account_revoke_live.py` — 검증용 위임 키를 하나 발급 → 화면에서 [폐기] 클릭 → 확인 모달 → POST 200 → 토스트 → 목록에서 사라짐 → 서버 status `revoked` 확인 → **검증용 키 행 삭제**(잔여 0) · 끝나면 세션 로그아웃 |
| 세션 | 저장된 비밀번호를 쓰지 않고 service_role 로 1회용 매직링크를 발급해 액세스 토큰만 받아 검증했고, 끝나면 그 세션만 로그아웃했다(SSO 쿠키·로그인 기기 목록에는 남기지 않음) |

## 2026-12-17 (7) — 🎨 `/admin/` 좌측 메뉴 ☰ 접힘형 서랍 (커밋 `abe0f8c`)

| 항목 | 내용 |
|---|---|
| 요청 | 의장 지시(2026-12-17) — 어드민 좌측 사이드메뉴를 데스크톱에서도 기본 접힘으로 두고, 좌측 상단 `☰` 클릭 때 서랍으로 열리게. 레퍼런스는 같은 저장소 `work/kr-ax-cloud/index.html`(메인)의 ☰ 서랍 패턴 |
| 접힘 기본 | `nav.side` 를 sticky 216px 컬럼에서 **fixed 드로어**로 바꿨다 — 기본 `transform:translateX(-102%)`·`visibility:hidden`·폭 `min(300px,86vw)`·`z-index:90`. `.shell` 의 2단 그리드(`216px + 1fr`)를 1단으로 바꿔 대시보드·카드가 전체 폭(1440에서 1320px)을 쓴다 |
| ☰ 열기 | 헤더 `.top-inner` 맨 왼쪽 `#navToggle`(38px, ≤640px 34px). 열면 `body.nav-open` → 서랍 `x=0` 슬라이드(0.22s)·베일(`#sideVeil`, `rgba(11,23,48,.48)`)·배경 스크롤 잠금. 접힌 동안 `aria-hidden="true"`·`aria-expanded="false"`, 열면 현재 뷰 버튼으로 포커스 |
| 닫기 | 4경로 — ① 베일 클릭 ② 서랍 안 `✕`(`#navClose`) ③ `ESC` ④ 메뉴 클릭(뷰 전환·`/bpo/` 링크). 닫을 때 `☰` 로 포커스 복귀 |
| 서랍 구성 | 5개 테마 그룹 그대로 — **관제 · 회의**(3) / **영업 · 고객 · BPO**(5) / **DB · 자동 실행**(3) / **회원 · 정산 · 마켓**(3) / **감사 · 생태계**(4). 위에 「관리자 메뉴」 머리(`.side-head`)를 붙이고 아래 `.side-foot`(관리자 키·API·KAMF 통계) 유지 |
| 보존 | `data-view` 17개·배지 `id` 13개(`navAwaiting`·`navBoardroom`·`navAgentMap`·`navInq`·`navTenants`·`navSales`·`navDb`·`navMining`·`navOutreach`·`navMembers`·`navStl`·`navPro`·`navCs`)·`/bpo/` 외부 링크(`target=_blank rel=noopener`)·위임 클릭 핸들러·`switchView`·카드별 독립 로딩(`loadAgentMap` 부분 렌더) **전부 그대로**. 여닫기 코드만 `bindSideDrawer()` 로 추가 |
| 정리 | 모바일(≤1100px) 가로 스트립 CSS(`nav.side` `flex-direction:row`·`.side-grp` 가로·`.side-foot` 숨김)와 `switchView` 의 가로 스크롤 보정은 서랍에서는 쓰지 않으므로 삭제/무해화. `/admin/` 외 파일(`index.html`·`assets/*`)은 손대지 않음 |
| 검증(로컬) | `qa_admin_drawer.py` — fixture 응답으로 1440×900·390×844. 기본 접힘(`navX -306`·`visibility hidden`·본문 1320/362px·헤더 = 뷰포트) · `☰` 열림(`x=0`·`w=300`·베일) · 닫기 3경로 · **17화면 전환 이상 0**(서랍은 매번 닫힘) · 그룹 5 · nav-btn 18 · 배지 id 누락 0 · **가로 넘침 0** · 콘솔/페이지 에러 0 |
| 검증(라이브) | `verify_admin_drawer_live.py` — `cloud.aidodo.kr/admin/` 관리자 키 로그인. 1440×900·390×844 모두 기본 접힘 → ☰ 열림(`x=0`·`w=300`) → 베일/✕/ESC 닫힘, 17화면 클릭 전환 이상 0, 배지 실값(문의 105·승인 대기 22·고객사 2) 표시, **가로 넘침 0px**(문서 폭 = 뷰포트 1440/390)·페이지 예외 0. 남는 콘솔 1건은 역할 전환 미리보기의 `GET /v1/account/session` **401**(SSO 쿠키 없는 관리자 키 세션이라 원래 401, 이전 배포 기록과 동일·이번 변경과 무관) |
| 스크린샷 | `downloads/cloud-admin-drawer-1440-default.png`(기본·본문 전체 폭) · `cloud-admin-drawer-1440-open.png`(☰ 열림) · `cloud-admin-drawer-1440-view.png`(메뉴 클릭 후 영업 화면) · `cloud-admin-drawer-390-default.png` · `cloud-admin-drawer-390-open.png` · `cloud-admin-drawer-390-view.png` |

## 2026-12-17 (6) — 🎨 메인 좌측 테마 메뉴(☰ 서랍) + 판크·피클 연동 시트·3줄 가이드 (커밋 `528ad04` · `b87db95`)

| 항목 | 내용 |
|---|---|
| 요청 | 의장 지시(2026-12-17) — `cloud.aidodo.kr` 메인에 **좌측 테마별 사이드메뉴**와 **판크·피클 연동 + 3줄 이용 가이드**를 넣고 라이브 배포·검증. 이어서 추가 지시 — 큰 화면에서도 레일을 항상 펼쳐 두지 말고 **기본 접힘(☰ 서랍)** 으로 |
| 메뉴 | `<aside class="ax-rail" id="axRail">` 5개 테마 그룹 — **클라우드 개요**(7: `#why`·`#arch`·`#data`·`#proof`·`#cases`·`#trust`·`#lineup`) / **AI 직원 · 도입**(10: `#use`·`#models`·`#ceo`·`#overseas`·`#packages`·`#calc`·`#enterprise`·`#guide`·`#faq`·`#inquiry`) / **피클 · 판크 연동**(3: 피클 시트·3줄 가이드·판크 명함) / **운영 · 콘솔**(4: `/lab/`·`/sales/`·`/portal/`·`/admin/`) / **AIDODO 플랫폼**(10개 사이트 칩, Cloud 는 `aria-current`). 헤더 메뉴 6개는 서랍으로 이동(앵커·링크 그대로) |
| 접힘 기본 | 데스크톱 고정 레일을 없애고 **모든 폭에서 드로어** — 기본 `left:-320px`·`visibility:hidden`·본문 `padding-left` 0·헤더 전체 폭. `☰` 클릭 시 왼쪽에서 슬라이드(데스크톱 264px · 모바일 `min(300px,86vw)`) + 베일, 바깥·`✕`·`ESC`·메뉴 클릭에서 닫힘(닫을 때 `☰` 로 포커스 복귀) |
| 헤더 | `☰` · 로고 · (오른쪽) 🥒 피클 연동 · KO/EN · 계정 · 도입 문의. 모바일(≤1119px)은 도입 문의 버튼을 서랍 안 CTA 로 넘기고 피클은 아이콘만(≤430px 로고 텍스트 숨김) |
| 판크·피클 섹션 | `#pickle` — ① 담당 판크(차수빈 · AX 경영진단·클라우드 본부장) AI 명함 상담 ② 내 AI 비서(피클) 연동(위임 토큰 `dt_` · 도도 MCP `https://api.aidodo.kr/mcp`) ③ **3줄 이용 가이드**(`#pickle-guide`, bpo와 같은 `.pn3` 문법) ④ 일반 웹 폼·이메일도 같은 접수 창구 안내 |
| 피클 시트 | `assets/cloud-pickle.js` — b2b·bpo 와 같은 문법. SSO 로그인 시 위임 토큰 자동 발급 → 「연결 한 줄」 복사, 접이식 고급에서 재발급·폐기·연동 테스트. 테스트 범위는 **`b2b:rfq`**(이 사이트 도입 문의 폼과 같은 `POST /api/rfq` 창구) |
| 다국어 | 새 문구 26개를 `assets/ax-en.js` 에 추가(KO/EN 전환 시 섹션·가이드·카드 모두 영문). 서랍 라벨은 b2b·bpo 처럼 한글+영문 병기라 언어 전환과 무관하게 읽힌다 |
| 보존 | `#admin/`·`admin/` 파일 손대지 않음 · 폼 전송(`/api/rfq`)·언어 선택·계정 위젯·CS 위젯·모든 앵커·푸터 링크 그대로 |
| 검증(로컬) | `qa_rail_drawer.py` — 1440·390 기본 접힘(railX -320 · padLeft 0 · 헤더 전체 폭) · `☰` 열림(264/300px · 베일) · 닫기 4경로(베일·✕·ESC·메뉴) · 메뉴 클릭 후 대상 80px(머리 아래)·자동 닫힘 · 피클 시트 560/350 · KO/EN · **가로 넘침 0** · 페이지 예외 0. `qa_width_sweep.py` — 320·360·390·430·600·768·1024·1119·1120·1280·1440·1920 **전부 넘침 0·헤더 잘림 0** |
| 검증(라이브) | `verify_rail_live.py` — 1440×900·390×844. 1440 기본 `railX -320 · visibility hidden · padding-left 0 · 헤더 1440px` → `☰` 클릭 시 드로어 `x=0 · w=264` + 베일, ✕/ESC 닫힘, `판크 × 피클 3줄 가이드` 클릭 → `#pickle` 상단 80px·자동 닫힘. 390 드로어 300px. 두 화면 모두 **가로 넘침 0px · 콘솔 에러 0 · 페이지 예외 0 · 실패 요청 0**, EN 전환 정상 |
| 스크린샷 | `downloads/cloud-main-1440-default.png`(기본·본문 전체 폭) · `cloud-main-1440-drawer.png`(☰ 열림) · `cloud-main-1440-pickle-section.png`(판크·피클 섹션) · `cloud-main-1440-pickle-sheet.png` · `cloud-main-390-default.png` · `cloud-main-390-drawer.png` · `cloud-main-390-pickle-sheet.png` · `cloud-main-{1440,390}-drawer-en.png` |

## 2026-12-17 (5) — 🎨 `/admin/` 좌측 사이드메뉴 테마 5그룹 + 에이전트 지도 카드별 독립 로딩 (커밋 `6885f44` · `56fdb96`)

| 항목 | 내용 |
|---|---|
| 요청 | 의장 지시(2026-12-17) — 어드민 좌측 사이드메뉴 18개가 그룹 없이 일렬로 있어 읽기 어렵다. `b2b.aidodo.kr`·`bpo.aidodo.kr` 좌측 테마 레일처럼 5개 테마 그룹 헤더로 정리하고, 초기 로딩 때 느린 API 때문에 화면이 통째로 멈추는 문제도 함께 개선 |
| 메뉴 그룹 | `nav.side` 를 `.side-grp` 5개로 묶고 `.side-h` 헤더를 붙였다 — **관제 · 회의**(3) / **영업 · 고객 · BPO**(5) / **DB · 자동 실행**(3) / **회원 · 정산 · 마켓**(3) / **감사 · 생태계**(4). 헤더에 영문 병기(`Control` · `Sales & BPO` · `Data & Automation` · `Members & Market` · `Audit & Ecosystem`) |
| 보존 | `data-view` 17개·`/bpo/` 외부 링크(`target=_blank rel=noopener`)·`id` 13개(`navAwaiting`·`navBoardroom`·`navAgentMap`·`navInq`·`navTenants`·`navSales`·`navDb`·`navMining`·`navOutreach`·`navMembers`·`navStl`·`navPro`·`navCs`)·`nav-btn`/`count`/`ext` 클래스·위임 클릭 핸들러 **전부 그대로**. 라이브에서 18개 순서·배지 값 일치 확인 |
| 반응형 | 데스크톱(>1100px)은 216px 세로 레일(그룹 사이 1px 구분선, 레일 안 스크롤 `max-height:calc(100vh - 104px)`, 6px 슬림 스크롤바) — 1440×900 에서 내용 1186px 이라 레일 내부 스크롤로 맨 아래 관리자 키·KAMF 통계까지 도달(스크롤 후 foot 하단 879 ≤ 레일 하단 879). 모바일(≤1100px)은 그룹 라벨이 앞에 붙은 **가로 스트립**(`.side-grp`·`.side-h` `flex:none`) |
| 모바일 현재 탭 | `switchView` 가 활성 버튼을 밀 때 `offsetLeft` 대신 화면 좌표 차이를 쓰고, **그룹 헤더가 같이 보이도록 그룹 앞으로** 민다(감사·생태계 클릭 시 헤더 좌 39px — 스트립 안) |
| 로딩 UX | `loadAgentMap` 이 12개 API 를 하나의 `Promise.all` 로 기다리지 않고 `AM_SOURCES` 로 각각 보내 **도착한 카드부터 렌더**(40ms 디바운스). 노드마다 출처(`src`)를 달아 아직 안 온 카드만 `.am-wait` 점선 카드 + 스피너로 그리드 자리를 지킨다. 상태 카드·워커 밴드·`#amUpdated`(불러오는 중 n/12)도 같은 기준 |
| 느린 API | `/v1/platform/mining/status` 서버 소요 **18.3초**(실측). 나머지 11개는 0.3~1.2초. 라이브 실측 — 클릭 후 **0.0~0.3초에 카드 24장+요약**, 발굴 카드만 스피너, `불러오는 중 11 / 12`, 이후 **14.4~18.4초에 전부 완료**(12/12). 예전에는 18초 동안 지도 전체가 `불러오는 중` 이었다 |
| 부수 수정 | `enterApp` 의 `loadInquiries`·`loadTrace` 를 `Promise.allSettled` 로(개요 실패가 나머지를 막지 않게), `loadMembersView` 세 패널도 `allSettled`. 카드별 렌더 중 `d.outreach` 가 null 인 중간 상태에서 나던 `ot.today` TypeError 가드(커밋 `56fdb96`) |
| 검증(로컬) | `qa_admin_nav_theme.py` — fixture 응답 + mining 6초 지연. 1440·390 모두 그룹 5·nav 18·17화면 클릭 전환 이상 0·가로 넘침 0·콘솔/페이지 에러 0 |
| 검증(라이브) | `verify_admin_nav_live.py` — `cloud.aidodo.kr/admin/` 관리자 키 로그인. **1440×900·390×844 그룹 5·nav 18·data-view 순서 일치·id 누락 0·클릭 17화면 이상 0·가로 넘침 0px**(문서 폭 = 뷰포트 1440/390, 768·1024 포함)·에이전트 지도 부분 렌더 확인. 콘솔/페이지 예외 0 — 남는 1건은 역할 전환 미리보기가 부르는 `GET /v1/account/session` 의 **401**(SSO 쿠키 없는 관리자 키 세션이라 원래 401, 이번 변경과 무관·화면은 「통합 로그인 세션이 없습니다」로 정상 처리) |
| 스크린샷 | `downloads/cloud-admin-nav-1440.png`(레일 전체) · `cloud-admin-page-1440.png`(페이지) · `cloud-admin-page-390.png`(모바일 스트립) · `cloud-admin-nav-390.png` · **`cloud-admin-agentmap-loading-1440.png`**(발굴 카드만 스피너인 부분 렌더 상태) · `cloud-admin-agentmap-1440.png` / `-390.png`(완료) |

## 2026-12-17 (4) — 🗺️ `/admin/#agentmap` 워커 밴드에 6번째 엔진 **가르미(GAREUMI)** + 본부 인원 50명·52석 최신화 (커밋 `9d55bbb`)

| 항목 | 내용 |
|---|---|
| 요청 | 의장 지시(2026-12-17) — 에이전트 지도의 「24시 자동화 워커 · 발굴 · 실행 엔진」 밴드에 가르미 카드를 넣고, 옛 `42명`·`44석` 표기를 오늘 확장된 `50명`·`52석`으로 맞춘다 |
| 가르미 카드 | 캐미·보내미·비추미·이어미·셈이 옆에 **가르미 `GAREUMI · 1` · 교육** 추가 — 표기 「판크 명함 7장 교육 · KO/EN 시험 · CS/실대화 자동 재학습」. 근거는 `work/gareumi/`(README·`curriculum_b2b.json` 7개 명함·`state/loop-*.json` 시험 결과). 상태는 **「수동 실행 · 상시 워커 아님」**(명령으로 도는 CLI 루프이고 아직 24시 상시 워커가 아니므로 '가동 중'으로 쓰지 않음) |
| 데이터 소스 | 카드는 API `GET /v1/admin/divisions/status` 의 `registry` 로 그린다. registry 에는 아직 5개(`kami`·`bonaemi`·`bichumi`·`ieomi`·`semi`)만 있어, 지도에서 한 장을 붙이고 **registry 에 `gareumi` 가 들어오면 그때는 붙이지 않게** 가드를 넣었다(두 장 중복 방지). 서버 쪽 등재는 `b2b-aidodo-api`(`src/boardroom/participants.js` `WORKERS`·`src/divisions/registry.js` `WORKER_NAMES`) 작업 — 이번 범위 밖 |
| 인원 문구 | `위 9대 본부 42명 … 좌석(44석)` → `위 9대 본부 + 두 전문 데스크(글로벌 규제·인증 · 해외 공공조달·입찰) 50명 … 좌석(52석)`, `이 다섯 무리 16기` → `이 여섯 무리 17기`, 실행 목록에 `교육` 추가 |
| 그리드 | `.wk-cards` 5열 → 6열(넓은 화면), 1180px 이하 3열 · 760px 이하 2열 유지 — 1440px 에서 카드 6장 한 줄(167.5px), 390px 에서 2열 |
| llms.txt | 조직 절을 `9대 본부 + 2 전문 데스크 50명 · 52석 + 워커 17기(발굴 12 + 실행 4 + 교육 1)` 로 갱신, 전문 데스크 2행·가르미 행 추가, 영문 문단도 같은 수치로 |
| 다국어 | `admin/index.html` 의 언어 선택(`#adminLang`)은 TRACE·GEO·CS 화면 전용이라 에이전트 지도 밴드에는 KO/EN 키가 없다(국문 단일). 대신 AI·검색이 읽는 `llms.txt` 영문 문단을 함께 고쳤다 |
| API presets 확인 | `work/kr-ax-cloud` 안에는 API `presets` 를 정의하는 파일이 없다(지도·실증관 모두 API 응답을 그대로 그림). 라이브 `GET /v1/lab/catalog` presets 4개에 옛 이름 `kr-ax-cloud`·`KR AX Cloud` **0건** — 고칠 잔재 없음. `b2bPreNegotiation.js`(b2b-aidodo-api)는 손대지 않았다 |
| 검증(라이브) | `cloud.aidodo.kr/admin/#agentmap` 1440×900·390×844 — 카드 **6장**(캐미·보내미·비추미·이어미·셈이·가르미) 렌더, 가르미 표기·상태 문구 일치, **가로 넘침 0px · 카드 겹침 0 · 콘솔/페이지 에러 0** |
| 스크린샷 | `downloads/aidodo-agentmap-gareumi-1440.png` · `-1440-band.png` · `-390.png` · `-390-band.png` |
| QA | `qa_agentmap_gareumi.py`(fixture 로컬 1440·390 — 카드 6장·겹침 0·넘침 0) · `verify_gareumi_live.py`(라이브 1440·390) |

## 2026-12-17 — 🎧 `/cs/` 케이알시스 CS 콘솔 P0·P1 일괄 수정 (의장 승인 수정 지시서 2026-12-17) (커밋 `3145b7a` · API `6d288da`)

| 항목 | 내용 |
|---|---|
| 요청 | 「케이알시스 고객센터 콘솔 수정 지시서 (2026-12-17 점검)」 P0 6건 + P1 전체 — 수정·배포·라이브 검증 |
| P0-1 흐름 | AI 대화가 접수로 이어진다 — `POST /api/v1/cs/chat` 에 `auto_ticket:true` 면 응대 후 접수번호를 발급하고 AI 1차 답변·`[담당 이관]` 기록을 남긴다. 장애 → 기술지원 담당, 민원·해지 → 민원 담당으로 이관하고 필요하면 PPR 승인 대기까지 올린다. 화면: 「AI 응대 체험」에 접수번호·담당·승인 유형 카드, 접수 목록에 **[새 접수]** 모달, 처리 중 건에 **[담당 이관]** 모달(`POST /cs/tickets/:id/handoff`) |
| P0-2 분류·정정 | 장애 신호(영수증 출력·인쇄·용지·수납 누락·오프라인 등)를 먼저 분류하고, '요금 말고' 같은 부정 표현을 걷어 판정. 지식(FAQ)은 제품 이름만으로 붙지 않게(가중치 1·최소점 4·카테고리 축·제품 불일치 차단) 하고, 정정 시 앞선 FAQ 를 재사용하지 않는다. 응대 대화에 앞선 문답(`history`)을 넘겨 '정정했습니다' 문장을 남긴다 |
| P0-3 자동 안내율 | 답변 본문(`answered`)이 있는 자동 안내만 분자로 센다 — `autoResolveRate`, `autoResolved`, `autoResolvedRaw`, `withoutAnswer`, `answeredTickets` 공개. 대시보드에 「자동 안내 표시 N건 중 답변 본문이 있는 M건 / 접수 K건 · 답변 없는 완료 X건 제외」 |
| P0-4 승인 | 계약·갱신을 `CONTRACT` 승인 대기로 올린다(승인 없이 완료되지 않음). 견적 안내에는 '확정 견적 아님'을 같은 문장·제목에 명시 |
| P0-5 중복·시드 | `is_test` 컬럼 — 테스트·시연 접수는 목록·승인함·통계·CSV에서 빠지고 `includeTest=1` 로만 보인다. 같은 내용·연락처 10분 내 중복 접수는 기존 건을 돌려준다 |
| P0-6 타제품 | 제품을 지정하지 않은 문의에는 그 제품 이름이 나올 때만 그 제품 지식을 쓴다(일반 계약 갱신에 EDC 지식·근거 카드가 붙던 문제). PANC 답변의 내부 용어(MCP 창구) 제거 |
| 권한 | 상담원(CS_AGENT)도 [새 접수]·[담당 이관]을 쓸 수 있게 했다(완료 처리·승인 대기 상신은 관리 권한). 승인함에 [테스트 포함] 토글을 두어 검수용 테스트 승인만 따로 확인 |
| P1 | 계정 메뉴 `undefined` 제거(세션 사용자에 역할 라벨), 승인 대기/승인 이력이 각각 다른 화면(`#/approvals?status=PENDING|DECIDED`), 검색 0건이면 상세를 비움, 완료 건 답변 입력 잠금, 원시 코드·영문 표기 한글화(상태·채널·담당·감사 액션·마스킹 지점·플랜), 기관명 마스킹 완화, 유입↔채널 일치, 첫 응답 평균·SLA 계산 기준·표본 수 표시, 담당 에이전트 응대/전체 수 표시 |
| 검증(라이브) | `api.aidodo.kr` build `6d288da` · `cloud.aidodo.kr/cs/?tenant=krsys` — 1440×900·390×844에서 대시보드·접수·AI 응대·승인함·보안·위젯 **가로 넘침 0px · 콘솔/페이지 에러 0**. 라이브 실측: 장애 문의 → `장애 접수`·접수번호·기술지원 이관·승인 대기(미해결), 정정 문장 → 요금 문장 반복 없음, 계약·갱신 → `CONTRACT` 승인 대기, 새 접수/이관/완료 답변 잠금 동작, 테스트 14건이 운영 10건·승인 0건에서 제외 |
| 스크린샷 | `downloads/krsys-cs-console-dashboard-1440.png` · `-390.png` · `krsys-cs-console-intake-1440.png` · `krsys-cs-console-handoff-1440.png` · `krsys-cs-console-chat-1440.png` · `krsys-cs-console-inbox-390.png` |
| QA | `work/_csp0/qa_local.py`·`qa_flow.py`(로컬 fixture 1440·390) · `qa_final_live.py`(라이브 1440·390) · `accept_live.py`(수용 테스트 API 실측) · 백엔드 `test/cs-suite-cleanup.test.js` 회귀 6건 추가, 전체 **1207 pass** |

## 2026-12-16 (3) — 📊 해외 매장 수집 DB(캐미-매장 1~5) 카드 — 통합 대시보드·#mining 실시간 (커밋 `820f082` · API `4cc7a0e`)

| 항목 | 내용 |
|---|---|
| 요청 | 의장 지시(2026-12-16 13:45) *"Aidodo.kr 상황판에 숫자를 실시간 적용해"* — `cloud.aidodo.kr/admin/#mining` 및 대시보드에 기존 `mined_leads` 외 해외 매장 캐미 현황 |
| 데이터 | `GET /v1/admin/kamf-collect/status` 의 `store`(확장: count·google_places·overture·other·email·sns) · `workers`(캐미-매장-1~5) — 서버 30초 캐시 |
| `#mining` | 발굴 통계 아래 `#kfPanel` 신설 — 수집 매장 총 적재 186,781 / Overture 181,424 / Google Places 4,461 / 이메일 175,808 / SNS 180,551 / 오늘 호출 0(한도 240) / 수집 도시·키워드 98·12(집중 27·전체 52) / 수집 상태, 아래 5기 워커 카드(권역·최근 실행·카탈로그 도시) + 새로고침 |
| 통합 대시보드 | 상단 통계 아래 `#ovKfPanel` — 총 적재·Overture·Google Places·이메일/SNS 카드 + 워커 5기 요약, 「발굴 화면 →」 링크 |
| 자동 갱신 | 대시보드 진입·`#mining` 진입 시 실시간 조회, 보고 있는 동안 30초마다 조용히 갱신(탭 숨김 시 멈춤) |
| 사이드바 | `해외 매장 DB 186,781 · 이메일 175,808` (`/v1/public/stats` 공개 통계) |
| 검증(라이브) | `cloud.aidodo.kr/admin/` 1440×900·390×844 — 대시보드·`#mining` 모두 `186,781 / 181,424 / 4,461 / 175,808 / 180,551`, 워커 5기, **가로 넘침 0px · 콘솔/페이지 에러 0** |
| 스크린샷 | `downloads/aidodo-admin-kf-overview-1440.png` · `-390.png` · `downloads/aidodo-admin-kf-mining-1440.png` · `-390.png` · JSON `work/_liveassets/live_admin_qa.json` |

## 2026-12-16 (2) — 👨‍💻 어드민 회의 단톡방에 d10 오태훈 기술·인프라(개발) 본부장 좌석 추가 (커밋 `02d4ef9` · API `6409fb4`)

| 항목 | 내용 |
|---|---|
| 요청 | 이영도 님 — “오태훈 개발본부장이 톡방에 없네” (12/16 13:03) |
| 원인 | 백엔드에는 `d10` DEV_DESK(오태훈)가 있었지만 회의방 참석자(`HEADS`)·프롬프트·화면 목록에는 빠져 있었다 → 회의방은 의장 포함 10인 |
| 화면 | `https://cloud.aidodo.kr/admin/#boardroom` — 참석자 칩에 **오태훈** 추가(의장 포함 **11인**·총괄 1 + 본부장 9), 배지는 API `meta.heads` 로 계산, 화면 문구 9대→10대, 오른쪽 목록 맨 끝 「오오태훈」 이니셜 아바타(판크 명함·사진 없음) |
| API | `api.aidodo.kr/v1/admin/boardroom/meta` — `heads 10`·`participants 11`·마지막 좌석 `ohth 오태훈 기술·인프라 (개발) 본부장` (`code d10`·`dev_desk true`·`panc null`·`domains []`). 멘션·키워드(개발·기술·백엔드·DB·배포·오태훈 등)에 오태훈이 답하도록 프롬프트·규칙 폴백 연결 |
| 검증(라이브 발언) | 회의방 `faf1581a-90d4-4089-8b27-45ece63063c1` — 의장 발언 “오태훈 본부장, 오늘 톡방에 새로 들어왔지? 인사하고 기술·인프라 본부 지금 상태 한번 보고해줘” → **오태훈이 첫 발언으로 참석 보고**(d1~d9 기술 검토 요청을 백엔드·DB/프론트·앱/GEO/QA·배포로 우선순위, 코드 수정·배포는 PM·의장 승인 뒤) → 차수빈·고도희가 이어 받음. 이어 의장님 본인이 “오태훈, 본부장이 지금 들어왔네요? … 인사해 봐요”를 넣자 3초 뒤 “늦어서 죄송합니다…”로 답(방 메시지 108건) |
| 검증(화면) | 라이브 1440×900·390×844 — 칩 11명(오태훈 포함)·배지 「의장 포함 11인 · 총괄 1 + 본부장 9」·부제 「본부장 10인」·**가로 넘침 0px·콘솔/페이지 에러 0** |
| 스크린샷 | `downloads/aidodo-admin-boardroom-ohth-1440.png` · `-390.png`(라이브) · 로컬 `work/_brqa/shots/ohth-1440.png` · 칩 `work/_brqa/shots/live-ohth-people-1440.png` |
| QA | `work/_brqa/qa_ohth.py`(로컬 fixture 1440·390: 칩 11·배지·오태훈 말풍선·넘침·콘솔) · `work/_brqa/qa_ohth_live.py`(라이브 1440·390) · API `test/boardroom.test.js` 10건(11인 meta·오태훈 좌석·「개발」키워드 폴백 응답·안건 소집 10발언) |

## 2026-12-16 — 🎙️ 어드민 회의 단톡방 입력창 마이크(음성 입력) (커밋 `595a719`)

| 항목 | 내용 |
|---|---|
| 요청 | 이영도 님 — “회의에 입력할 때 마이크 기능 추가해줘” (12/16 13:00 본부장 회의 전 반영) |
| 화면 | `https://cloud.aidodo.kr/admin/#boardroom` — 의장 발언 입력창 **오른쪽**에 마이크 버튼(데스크톱 58px·모바일 50px, 아이콘+「음성」) |
| 동작 | 누르면 **빨간 버튼 + 펄스**·「듣는 중」 표시, 아래 안내줄에 "듣는 중… 말이 끝나면 다시 눌러 멈추세요(자동 전송되지 않습니다)". Web Speech API(`SpeechRecognition`/`webkitSpeechRecognition`, `lang:ko-KR`, `interimResults:true`, `continuous:true`) |
| 받아쓰기 | 말한 내용이 **입력창에 실시간**으로 들어가고 **기존 글 뒤에 이어 붙음**. 중간(interim) 결과는 교체, 확정(final) 결과는 공백으로 이어 붙여 문장이 붙어 버리지 않음. **자동 전송 없음** — 다시 눌러 멈추거나 문장이 끝나면 내용 확인 후 [보내기] |
| 안내 | 권한 거부(`not-allowed`)·마이크 없음(`audio-capture`)·네트워크·무음(`no-speech`)·미지원 브라우저 각각 다른 문구(미지원은 버튼 눌렀을 때 Chrome·Edge·Safari 안내). 안내줄은 ✕로 닫힘 |
| 자동 중지 | 방 이동·전송·다른 화면 전환·탭 전환(`visibilitychange`) 시 인식 중지 |
| 검증(로컬 fixture+모의 엔진) | 1440×900·390×844 **가로 넘침 0px·버튼/입력창 겹침 없음·콘솔 에러 0**. 버튼 클릭 → `micOn`·`aria-pressed=true`·`background rgb(229,72,77)`·`animation brMicPulse`, `lang=ko-KR`/`interimResults=true`/`continuous=true` 확인. 기존 글 "기존 문장" + 받아쓰기 → `기존 문장 오늘 오후 회의 안건부터 정리합니다. 두 번째 문장입니다.` · 발언 수 10→10(자동 전송 없음) · 멈춤 안내·권한 거부 안내·미지원 안내 모두 표시 |
| 검증(라이브) | 위 커밋 배포 후 `cloud.aidodo.kr/admin/#boardroom` — 마이크 버튼 활성, 실제 클릭 시 「듣는 중」 전환, 1440·390 **넘침 0px·콘솔/페이지 에러 0**, 회의방 2개 로드 정상 |
| 스크린샷 | `downloads/admin-boardroom-mic.png`(1440 라이브) · `downloads/admin-boardroom-mic-390.png`(390 라이브) · `downloads/admin-boardroom-mic-listening.png`(듣는 중·받아쓰기 상태) · 로컬 `work/_brqa/shots/mic-*.png` |
| QA | `work/_brqa/qa_mic.py`(로컬 fixture·모의 SpeechRecognition: 상태·이어붙이기·멈춤·권한거부·미지원·넘침) · `work/_brqa/qa_live_mic.py`(라이브 1440·390) |

## 2026-12-15 (3) — 🧭 `cloud.aidodo.kr/sales/` AIDODO 영업 AI 콘솔 (커밋 `8619b41` → `d204d5f`)

| 항목 | 내용 |
|---|---|
| 화면 | `https://cloud.aidodo.kr/sales/` — 케이알시스 1호 실증(krsys) 데이터로 도는 **AIDODO 영업 AI 콘솔**. 상단 nav 「영업 AI 콘솔」·히어로 버튼·라인업 콜아웃·푸터 4곳에서 진입(EN 사전·llms.txt 반영) |
| 구성 | `work/kr-ai-sales/web/`(React 18·Vite·antd·ag-grid v6 UI)를 `base=/sales/`로 빌드해 정적 배포. API Base `https://api.aidodo.kr/v1/sales-suite`(meta `sales-api-base`·`window.__SALES_API_BASE__`·localStorage 로 교체 가능) |
| 화면 범위 | 영업 홈 · 에이전트 자동흐름(오케스트레이션+PPR 게이트) · **1축 거래처·유지보수(계약 60건·기관 43곳)** · **2축 견적·원가(원가표 STEP 1~6, 57행)** · 3축 영업지원 · 4축 영업기회·수주 · 5축 영업기획·KPI · 리드 · 영업기회 · 견적·제안 · 승인함 · KR-OFFICE 연동 · 감사로그 — 13개 화면 |
| 기업 테넌트 | 상단 **[기업 테넌트]** 셀렉트(`?tenant=<slug>` 쿼리로 호출, 커스텀 헤더 미사용 → CORS 프리플라이트 부담 없음) + **[＋ 신규 기업]** 모달(회사명·slug·업종·담당자 이메일 → `POST /api/v1/tenants` 템플릿 복제). 390px 에서는 상단 버튼을 숨기고 사이드바(☰) 안 「＋ 신규 기업 테넌트」로 |
| 세션 | `POST /api/v1/auth/demo-login {tenant}` 시연 세션 자동 발급(첫 진입 시). 역할별 계정(owner·manager·rep·auditor@`<slug>`.suite.aidodo.kr)과 세션 토큰 붙여넣기 지원. 토큰은 **테넌트별 키**(`aidodo.sales.token.<slug>`)로 분리해 테넌트 전환 시 403 없이 새 테넌트 시연 세션으로 재진입 |
| 안전장치 | 세션·테넌트가 어긋나면(401/403) 토큰을 버리고 한 번만 재발급. 테넌트 생성 API 가 429/409 를 주면 그 문구를 그대로 표시. 실패 시 가짜 데이터로 채우지 않고 로그인 화면 + 사유 표시 |
| 모바일 | 390px 가로 넘침 **0px**(전 13화면): Segmented 칩 내부 가로 스크롤, `.ant-space`·버튼 줄바꿈, 일반 HTML 표 `display:block` 내부 스크롤, 상단바 간격 축소 + 테넌트 셀렉트 120px(회사명만, 아이콘 제거) |
| 검증(라이브 2026-12-15) | `api.aidodo.kr/v1/sales-suite/health` **200**(`seed.real=true` · contracts 60 · orgs 43 · products 12 · costItems 57 · tenants 2). Playwright **1440×900·390×844**: 13화면 전부 **콘솔 에러 0 · 페이지 에러 0 · 가로 넘침 0px**, 1축 `60건·43개 기관`, 2축 `STEP 1~6` 확인. 테넌트 전환(krsys→aidodo-ops→krsys) 라이브 정상. 신규 기업 모달은 **중복 slug(krsys) 409**로만 확인 — 라이브 DB 에 테넌트를 만들지 않았다(생성 자체는 로컬 스텁으로 전 구간 검증) |
| 스크린샷 | `downloads/cloud-sales-1440.png`·`downloads/cloud-sales-390.png`(라이브) · 상세 `screenshots/sales-console/live-{1440,390}-*.png`(저장소 .gitignore) |
| QA | `work/_salqa/qa_live_sales.py`(라이브 1440·390·전환·409) · `work/_salqa/qa_console.py` + `run_qa.sh`(로컬 kr-ai-sales 신선 DB + 정적/프록시 8898, 전환·신규 생성 전 구간) · `work/_salqa/check_home.py`(홈 진입 4곳·국/영 전환·넘침) |
| 남은 것 | ① 테넌트 DB 가 Render 휘발성 `/tmp/aidodo-suite` 라 재배포 시 신규 테넌트·이력이 초기화된다(백엔드 과제). ② `POST /api/v1/tenants` 는 공개(IP 5회/분) — 아무나 테넌트를 만들 수 있으니 분양 링크 공개 범위는 별도 판단 필요. ③ 백엔드 E2E 가 만든 테넌트 `e2e-sales-…` 가 목록에 남아 있다(삭제 API 없음) |

## 2026-12-15 (2) — 단톡방 화면 대폭 확대 · 「크게 보기」 토글 + 24시 자동화 워커 이름표 (커밋 `eea6763`)

| 항목 | 내용 |
|---|---|
| 요청 | 이영도 님 — “대화창이 너무 작아”(노트북 1440px, `#boardroom` 중앙 말풍선 영역이 2~3줄만 보임) + 「9대 본부·워커 16기」 편제에 맞춰 관리자 화면 워커 이름표(캐미·보내미·비추미·이어미·셈이) 동기화 |
| 단톡방 레이아웃 | 3단 그리드 **242/1fr/292 → 220/1fr/280**(중앙 `1fr` 최대). 메시지 목록 높이 **`clamp(460px, calc(100vh-300px), 860px)`**(기존 520px 고정 챗 높이에서 전환) · 참석자 바 **3줄 74px → 1줄 33px**(`flex-wrap:nowrap` + 가로 스크롤, 아바타 20→18px) · 입력창 **2줄 52px**(`rows=2`, 최대 120px) · 머리·입력 여백 축소 |
| 크게 보기 | 단톡방 헤더 우측 **[⤢ 크게 보기]**(`#brWide`) — 좌우 패널(안건·합의/승인)을 접고 단톡방 전폭(`.br-wrap.wide`), 누르면 **[⤡ 기본 보기]**로 복귀. 선택은 `localStorage(aidodo.admin.brWide)`에 기억, `aria-pressed` 유지. 크게 보기에서 메시지 영역 `clamp(560px, calc(100vh-220px), 1000px)` |
| 모바일 | 390px 에서 **가로 넘침 396px → 0px** (grid `1fr` → `minmax(0,1fr)`, `.br-side/.br-right/.br-chat{min-width:0}`). 메시지 영역 473 → 523px |
| 워커 이름표 | `#agentmap` 하단에 **「24시 자동화 워커 · 발굴 · 실행 엔진」 밴드** 신설 — 카드 5장(캐미 `KAMI · 12` / 보내미 `BONAEMI · 1` / 비추미 `BICHUMI · 1` / 이어미 `IEOMI · 1` / 셈이 `SEMI · 1`), 실시간 값은 `GET /v1/admin/divisions/status`(`registry`·`workers`·`live_workers`). 판크 인격 42명(44석)과 층이 다름을 밴드 문구에 명시. 발굴 화면은 제목 칩 `캐미 · KAMI 12`·배지 `캐미 12기 동시 가동`·워커 카드 `캐미-권역 #01`, 영업 실행 화면은 `보내미 · BONAEMI 1` |
| llms.txt | **「조직 — 9대 본부 42명 · 44석 + 24시 자동화 워커 16기」** 절 추가(본부 9행 표 · 워커 5행 표 · 승인 경계 · 국·영문) |
| 검증(라이브, 관리자 키) | `https://cloud.aidodo.kr/admin/#boardroom` — **1440×760**: 메시지 영역 **215→460px(10→22줄)**, 크게 보기 **560px(27줄)** · **1440×900**: 299→600px(29줄)/680px(33줄) · **1440×1000 크게 보기**: 780px(38줄) · **390×844**: 523px, 가로 넘침 0px. 전 폭 **콘솔 에러 0 · 페이지 에러 0 · 가로 넘침 0px**, [크게 보기]↔[기본 보기] 왕복 정상 |
| 정정(같은 날, 커밋 `ccdd081`) | 발굴 API 실응답형(`config`·`worker`·`summary`)에 맞춰 밴드가 읽도록 수정 — 캐미가 `일시정지`로 보이던 것 → **`가동 중 · 12기 병렬 · 오늘 적재 37건 · 주기 10분`**, 비추미 요약 `[object Object]` → **`10곳 실측 · 평균 93.6점`**. 라이브 재검증 콘솔 0·넘침 0 |
| 검증(에이전트 지도·발굴·영업) | 워커 밴드 카드 5장(캐미·보내미·비추미·이어미·셈이) 라이브 표시, `보내미` 승인 대기 35건·`캐미` 발굴 상태 실시간 · 발굴 화면 `캐미 12기 동시 가동`·`캐미-권역 #01` · 영업 실행 칩 `보내미 · BONAEMI 1` · 콘솔 에러 0 · 넘침 0px |
| 스크린샷 | `downloads/aidodo-admin-boardroom-wide-1440.png`(크게 보기, 라이브) · `downloads/aidodo-admin-boardroom-390.png` · `downloads/aidodo-admin-agentmap-workers-band-1440.png` · 로컬 대조 `work/_brqa/shots/{before,after3,final}-*.png` |
| QA | `work/_brqa/qa_boardroom.py`(로컬 fixture 1440×760·1440×900·390, 크게 보기 왕복) · `work/_brqa/qa_agentmap_band.py`(밴드·발굴 이름표) · `work/_brqa/qa_live.py`(라이브 전 항목) · `work/_brqa/shot_wide.py`(납품 캡처) |
| 남은 것 | 1440×760 노트북에서 메시지 460px + 입력창을 동시에 보려면 페이지를 약 200px 스크롤해야 한다(크게 보기에서도 동일) — 상단 머리(제목·배지)를 더 줄이는 안은 다음 개선 후보 |

## 2026-12-15 — 💬 9대 본부장 회의 단톡방 `cloud.aidodo.kr/admin/#boardroom` 라이브 (커밋 `84ddbd0` · API `eae0c77`)

| 항목 | 내용 |
|---|---|
| 화면 | `https://cloud.aidodo.kr/admin/#boardroom` — 좌측 nav 「💬 본부장 회의 단톡방」(안건 수 배지). 왼쪽 안건 목록 + `+ 새 안건 회의 소집`, 가운데 단톡방, 오른쪽 합의안·의장 승인 카드 3단(모바일 1단) |
| 참석자 | **의장 이영도(대표) + 고도희 총괄 + 8본부장 = 10인**. 사진은 `aidodo.kr/assets/org/*.webp`, 직책은 짧은 배지(총괄·B2B·AXC·Cloud·KAMF·GEO·CS·Pay·PRO·Showcase) |
| 예약 회의 | 상단 배지 **「예약 회의 · 13:00 (Asia/Ho_Chi_Minh)」** + 다음 회차(현재 12/16(수) 13:00 — 오늘 13:00이 지난 시각이라 서버가 다음 회차로 계산) · 의장 포함 10인 · Gemini 연결 상태 · 의장 승인 대기 건수 |
| 동작 | 의장이 입력창에 쓰고 [보내기] → `POST /threads/:id/messages` → 본부장 3~4명이 **즉시 이어서 응답**(대기 중 타이핑 표시) · [고도희 총괄 결론 정리] → 합의 요약·확정 결정·본부별 액션·의장 승인 안건 생성 · 승인/보류는 기록만(외부 실행 없음) |
| 1번 회의방(시드) | 「판크(PPR) × 제미니 실행 AI 결합 아키텍처 및 본부별 실행안」 — 의장 안건 + 9대 본부장 발언 9 + 고도희 합의 1 = 11발언, 승인 대기 3건(B2B 외부 메일 최종 발송 / 결제·환불 집행 레일 / CS 환불·해지·계약 게이트), 전부 `engine=gemini`. thread `f7037310-3c1e-48f2-90db-b034e4476d71` |
| API | `api.aidodo.kr/v1/admin/boardroom` — `GET /health·/meta·/threads·/threads/:id`, `POST /threads·/threads/:id/messages·/conclude·/threads/:id/approvals/:aid/decision`. 관리자 키 또는 관리자 SSO 쿠키. 저장은 Supabase `boardroom_threads`·`boardroom_messages`·`boardroom_approvals`(service_role 전용, anon 401) |
| 검증(라이브) | Playwright 1440×900·390×844: 1번 방 11발언·승인 3건 표시, **콘솔 에러 0 · 페이지 에러 0 · 가로 넘침 0px**(두 폭). E2E — 새 안건 소집(9본부장 10발언) → 의장 발언 `POST 201 engine=gemini` 응답 3명(배은영·송채원·고도희) → 결론 정리 `200 gemini` 승인 2건 → [승인] 클릭 `200`, 카드 `대기 → 승인` 확인 후 임시 회의방 삭제 |
| 스크린샷 | `downloads/aidodo-admin-boardroom-1440.png`·`downloads/aidodo-admin-boardroom-390.png`(전체 화면) · `-1440-chat.png`·`-390-chat.png`(단톡방 확대) · E2E `-1440-e2e.png`·`-1440-conclude.png` |
| QA | `work/br-qa/qa.py`(라이브 1440·390 + E2E + 임시방 자동 삭제) · API `test/boardroom.test.js` 8건, 전체 887 pass |

## 2026-12-15 — 🧪 AIDODO AI 실증관 `cloud.aidodo.kr/lab/` 라이브 (커밋 `83bfc54` · API `16ea0d5`)

| 항목 | 내용 |
|---|---|
| 화면 | `https://cloud.aidodo.kr/lab/` — 3단계 실증관. 상단 nav 「AI 실증관」·홈 히어로 `[AI 실증관에서 직접 테스트 ↗]`·푸터, `/portal/` 사이드 nav 에 링크 |
| Step 1 | 프리셋 4종(케이알시스 공공·지자체 / 케이알시스 EDC 콜센터 = 자사 기준, 일반 B2B SaaS / 공공 납품 = 고객 실증) + 회사·업종·부서·통화·결재선·PPR·상품·단가표(12줄)·그룹웨어 모드(mock/external_webhook). `[테넌트 만들기]` → `LT-XXXXXXXX` + `tenant_key` 1회 표시(복사·만료 안내) |
| Step 2 | **영업 5축**: 적합도·공급가·할인·부가세·합계·이익률·결재선(한도/할인/약정/이익률 초과 시 최종 결재 잠금) + 탭 4개(실행 타임라인·견적서·사업계획서·내부결재서). **콜센터 병렬**: 상담원 배치·병렬 실행 바·스크립트 분기 8노드·카드사 취합 리포트(결과코드·상담원별·분기별·준수·다음 액션) |
| Step 3 | 어댑터 규격 6칸·이벤트 3종·샘플 페이로드 → **연결 테스트**(Ping/approval/report): 보안 체크리스트·고정 접속 IP·응답 코드·지연·본문 → **ZIP/JSON 패키지**(`tenant.config.json`·`ADAPTER_SPEC.md`·`schema.sql`·`BUILD_GUIDE.md`·의존성 0 `starter/`·샘플·`MANIFEST.json` SHA-256) |
| API | `api.aidodo.kr/v1/lab` — `GET /health·/catalog·/adapter-spec`, `POST /tenants·/run·/export·/webhook-test`, `GET /export`. 테넌트 키 `X-Lab-Tenant-Key`(SHA-256 해시만 저장) · 인메모리 24h TTL · CORS 허용 헤더 추가. VERSION `1.35.0` |
| SSRF 차단 | HTTPS 443만 · 사설/루프백/링크로컬·메타데이터(169.254/16)/IPv6 사설·NAT64·6to4 차단 · DNS 해석 결과 전수 검증 후 **접속 IP 고정**(리바인딩 방지) · 리다이렉트 매 홉 재검증 · 8초 타임아웃 · IP당 시간당 20회 |
| 검증(라이브) | `qa_lab.py --base https://cloud.aidodo.kr --api https://api.aidodo.kr` → 테넌트 생성 201 → 영업 실행(견적 81,600,000원·할인 5%·부가세 8,160,000원·합계 85,272,000원·최종 결재) → 콜센터 12건/4명(전환 50%·병렬 3.3×·위반 0) → 웹훅 차단 400(`ip_blocked`, 169.254.169.254) → 공개 엔드포인트 200(665ms) → ZIP 15,212B 다운로드·압축해제 14파일 확인. **1440·390 콘솔 에러 0 · 페이지 에러 0 · 가로 넘침 0px**(전 단계) · KO/EN 전환 정상 |
| 스크린샷 | `downloads/aidodo-lab-1440.png`·`downloads/aidodo-lab-390.png`(라이브), 상세 `screenshots/lab/live/`(저장소 .gitignore) |
| QA | `qa_lab.py` (`--base --api --out --downloads --hook`) — 생성→실행→계획 탭→3단계→차단/성공 웹훅→ZIP→390 모바일 |
| 서버 | `b2b-aidodo-api` `test/lab.test.js` 18건(격리 401/403/404·산식·결정론·병렬·마스킹·SSRF 13케이스·리다이렉트·ZIP·**app.js 마운트 순서 회귀**), 전체 879 pass. 문서 `docs/LAB.md` |
| 남은 것 | 테넌트는 인메모리(재시작·24h 후 소멸 — 화면·`/health` 에 표기). 실증 실행은 결정론 규칙 엔진(Gemini 미사용) · 웹훅 테스트는 서명 미포함(비밀값 미수신) · 정식 도입 시 SSO·RLS 테넌트로 이관 |

## 2026-12-15 — 운영 담당·문의 창구를 차수빈 본부장으로 (커밋 `42b10d5`)

- **담당**: 차수빈 · **AX 경영진단·클라우드 본부장 (24년 차)** · 판크 명함 https://panc.krsys.net/c/cmxof678i00azds6zze3tceve · godori@aidodo.kr
- **교체 범위**: 문의 메일 `ydlee@krsys.net` → `godori@aidodo.kr` 11개 파일(index·portal·account·account/delete·admin·terms·privacy·404·assets/ax.js·assets/ax-en.js·llms.txt — 계정 삭제 화면의 5개국어 오류 문구 포함), 판크 카드 3곳(사진 `assets/chasubin-panc.jpg`·이름 차수빈·직함 「AX 경영진단·클라우드 본부장 · 24년 차」), 「바로 연결」 판크 라벨, 푸터 「운영 책임 차수빈 … 판크 명함」, 개인정보 보호책임자(privacy·terms), llms.txt 제공 주체.
- **유지**: 신뢰 블록의 「창업자 · 의장 이영도 / 30년+ IT 솔루션 아키텍트」 표기, 법적 사업자 정보(주식회사 케이알시스 · 대표이사 이영도).
- **라이브 검증(2026-12-15)**: `/`·`/portal/`·`/account/`·`/account/delete/`·`/privacy.html`·`/terms.html` × 1440×900·390×844 = **12회 로드 전부 200 · 콘솔 에러 0 · 페이지 가로 넘침 0px**(390에서 수수료 표는 표 내부 가로 스크롤, 문서 넘침 0). 홈에서 차수빈 이름·판크 링크 정상, `ydlee@krsys.net` 잔존 0건.

## 2026-12-14 — 🎯 2단계 영업 실행 에이전트 + 전문가 마켓 [서류 보기] (커밋 09adec4)

| 항목 | 내용 |
|---|---|
| 화면 | `cloud.aidodo.kr/admin/#outreach` — 좌측 nav 「⛏️ 24시 데이터 발굴 에이전트」 바로 아래 **🎯 영업 실행 에이전트**(대기 건수 배지). `#outreach` 해시로 바로 열린다 |
| 요약 카드 | 대기 초안 · 승인 · 발송 완료(누적·SNS 게시 대기) · 실패(사유 기록) · 오늘 발송(상한, KST) · 제외 — 전부 `outreach_counts` 뷰·`countWhere` 실값 |
| 발송 정책 | **✅ 승인 후 발송**(기본) / **🚀 완전 자동 발송** 토글(전환 시 확인창) · 일일 상한(0~500, 기본 50) · 1회 발송(10) · 초안 생성 수(20) · `[정책 저장]` · 발신 주소·Resend 연결·AI 문구 상태·회신 주소 표시 |
| 실행 버튼 | `[✨ 신규 초안 일괄 생성]` → `POST /generate`, `[▶ 승인 건 발송 실행]` → `POST /run-once`(건수 확인창), `[내 메일로 테스트]` → `POST /test-send`(대표 메일함 1통, 제3자 주소 불가) |
| 큐 | 상태 칩(전체·대기·승인·발송·실패·제외) · 채널(이메일/SNS) · 검색 · 페이지. 행: 업체(도시·국가·업종) · 유형 · 채널·출처 · 수신 주소(실패 사유는 빨간 줄) · 초안 제목(4단계·AI 문구 표시) · 상태·시각 · `[승인·발송]` `[원문]` `[제외]`, SNS 는 `[게시 완료]`, 발송 건은 `[+ 영업기회]` |
| 초안 미리보기 | 제목·유형·수신·상태 → 4단계 카드(① GEO 검수 샘플 링크 포함) → 본문 전문 → `[본문 복사]`. 실패 건은 사유 표시 |
| 전문가 마켓 | `renderProExperts()` 각 행에 **`[서류 보기]`** — `GET /v1/platform/pro/experts/:id` 로 `certInfo`·신청 메모·첨부 이미지/PDF(원본 dataUrl)를 모달에 띄우고 바로 `[승인 · 마켓 게시]`. 목록의 활동 유형 아래에 `certSummary`(사업자번호 등) 한 줄 |
| 지도 | `#agentmap` 3계층(⛏️·🎯 5축과 나란히)에 **🎯 영업 실행 에이전트** 노드 — 승인 후 발송/자동 발송 상태, 대기·승인·발송·실패·오늘·상한 KPI, `영업 실행 에이전트 화면으로 이동` |
| 검증(라이브) | 관리자 키 로그인 — 1440×900·390×844 **콘솔·페이지 에러 0**, 가로 넘침 **0px**, 큐 렌더(검증 시점 8행 → 워커가 10분 주기로 채워 29건: 국내 16·해외 7·발굴 6, smb 5·sme 24, 11개국), 원문 모달 4단계, 초안 생성 "후보 12곳 확인 → 초안 1건 생성", **테스트 메일 실제 발송 성공**(발신 `b2b@aidodo.kr` → 대표 메일함), 지도 3계층 노드 표시. PRO [서류 보기]는 임시 신청 1건(이미지 첨부)으로 모달·승인 버튼 확인 후 그 행은 삭제(현재 1명: 작가 리노) |
| 스크린샷 | `screenshots/outreach/live/` — `outreach-1440-top.png`·`outreach-1440-preview.png`·`outreach-1440-test-send.png`·`outreach-390-*.png`·`agentmap-1440.png`·`agentmap-l3.png`·`pro-docs-1440.png`·`pro-docs-390.png`, 측정값 `report.json` (저장소 `.gitignore`) |
| QA 스크립트 | `verify_outreach_admin.py [--live] [--write] [--send] [--agentmap]` |

## 2026-12-14 — 어드민 「🗺️ 에이전트 지도」 메뉴 (커밋 0ead215)

| 항목 | 내용 |
|---|---|
| 화면 | `cloud.aidodo.kr/admin/#agentmap` — 좌측 nav `통합 대시보드` 바로 아래에 **🗺️ 에이전트 지도**. `#agentmap` 해시로 바로 열린다(로그인 직후·hashchange 모두) |
| 요약 바 | 가동 에이전트(노드 24 · 가동 9·대기 15) / 실시간 워커 12대(가동 중·주기 10분·지금 실행 0대) / 미처리·승인 대기(CS 승인 대기 + PRO 심사 대기) / 오늘 발굴 적재(총 적재·국가) + `🔄 전체 지도 새로고침`·마지막 갱신 시각·조회 성공 수 |
| ① 유입·대문 | 외부 AI 비서(피클·ChatGPT·Claude·Gemini·Meta Muse) → **도도(Dodo)** `api.aidodo.kr/mcp`(도구 17종·오늘 43회 호출), 사람 방문자·10개 사이트 → **고도리**(영업대표)·**도리**(cs.aidodo.kr, 승인 대기 0 · 접수 0) |
| ② 10대 플랫폼 전담 | `GET /v1/cs/catalog` 실시간 — 고도리 외 **13개 전담 에이전트**(회원관리·AXC·Cloud·BPO·B2B·PRO·Showcase·KAMF·Pay·GEO·불만민원·글로벌통역·품질관리)를 이름·역할·담당 도메인·30일 상담 배지로 배치 |
| ③ 24시 발굴·영업 | `GET /v1/platform/mining/status` — 가동 상태·총 662건·오늘 662·국가31·도시31·이메일256·SNS368·의료138, **워커 #01~#12 칩**(각 워커의 지금 타깃 국가·도시·업종, 가동/재시도/대기 점). `GET /v1/platform/sales/pipeline` — 영업기회 3(진행 3)·견적 초안·승인·수주·지원 대기 |
| ④ 심사·감사·정산 | PRO 입점 심사 `summary`(게시 1) · TRACE 감사 로그(최근 로그·고객사·고객사 승인 대기) · TRACE × PAY 원장(원장·승인 대기·에스크로·정산 완료) · GEO 진단 엔진(진단 264건·30일·평균 61.4점) |
| 인터랙션 | 노드를 누르면 **데스크톱은 우측 고정 패널 / 모바일은 지도 위 상세 카드** — 지금 맡은 일·입력/출력·실시간 수치·연결 경로·상태 + `[○○ 화면으로 이동 →]`(`data-amgo` → `switchView`). ✕ 로 닫기 |
| 폴백 | 10개 엔드포인트(카탈로그·발굴·영업현황·파이프라인·PRO·CS원장·TRACE×PAY·개요·TRACE·GEO + MCP tools/list)를 병렬로 읽고, 실패한 영역만 그 노드에 `확인 불가`로 표시 — 다른 노드는 그대로 산다. 화면을 보고 있는 동안 60초마다 조용히 다시 읽는다 |
| 검증(라이브) | 관리자 키로 실제 로그인 — 1440×900·390×844 **콘솔·페이지 에러 0**, 가로 넘침 **0px**(doc 390 = inner 390), `#agentmap` 직접 진입 → 지도 열림, 노드 클릭 → 상세 → `24시간 데이터 발굴 화면으로 이동` 동작. 로컬 모의(픽스처)에서도 동일 결과 — `qa_agentmap_local.py` |
| 스크린샷 | `screenshots/agentmap/` (저장소 `.gitignore`): `live-1440-top.png`·`live-1440-full.png`·`live-390-top.png`·`live-390-full.png`, 로컬 `local-1440-*`·`local-390-*` |
| fixture | `qa-fixtures/fetch_fixtures.py` — 라이브 응답을 `qa-fixtures/agentmap/*.json`으로 떠 로컬 QA에 쓴다(실데이터이므로 JSON 은 .gitignore, public 저장소에 올리지 않는다) |

## 2026-12-14 — TRACE 탭에 TRACE × PAY 정산 대조 · 정산 탭 원장 요약 (커밋 68b6231 → 해시 별칭 수정)

| 항목 | 내용 |
|---|---|
| 화면 | `cloud.aidodo.kr/admin/#trace` — 기존 TRACE 감사 로그 위에 **TRACE × PAY 정산 대조** 패널. `#settlements`(정산 · 배분)에는 **TRACE × PAY 원장** 요약 패널(최근 6건) + `대조 화면 →`. 다른 탭(#sales·#db·#geo·#cs 등)은 손대지 않았다 |
| 요약 카드 | 승인 대기 / 에스크로(결제·정산 대기) / 정산 완료 / 수수료 합계 — 카드마다 **그 상태의 금액만** 표시(에스크로 공급가·정산 완료 정산 예정액) |
| 건별 표 | 시각 · TRACE(추적 ID, 과금 원장 직접 기록은 "과금 원장") · 업무/범위/사이트(+`예상` 표기) · 공급가 · 수수료(율·청구방식) · 정산 예정 · 상태 배지 · PG. 행을 누르면 상세 |
| 상세 모달 | TRACE·요청 AI·위임자·승인자·예외 사유, 공급가/수수료(0.5%·별도 인보이스 등)/정산 예정액/상태/PG, 연결된 정산(과금 이벤트·명세서·실지급액), 위임 실행(접수번호·판정), 원장 해시(prev·hash). 버튼: 승인 → 에스크로 / 정산 완료 처리 / 취소(사유 prompt) |
| 필터·내보내기 | 상태 칩(전체·승인 대기·에스크로·정산 완료·취소) → API `?status=`, `CSV` → `/v1/platform/trace/pay/export.csv`(BOM·행 수 헤더) |
| 해시 | `#settlement`·`#trace-pay`·`#paytrace` 별칭 — 로그인 직후에도 해당 화면이 열린다(enterApp 해시 처리 + hashchange 공통 함수) |
| API | `api.aidodo.kr/v1/platform/trace/pay`(v1.27.0, trace-pay 1.0.0) — 관리자 키 또는 관리자 SSO 쿠키 |
| 검증(라이브) | 1440×900·390×844 콘솔·페이지 에러 **0**, 가로 넘침 **0px**. 라이브 원장은 아직 0건(`schema_trace_pay.sql` 미적용 → 메모리 폴백)이라 빈 상태 문구·PG 상태("PG 미연동 · 결제/정산 대기 큐")로 확인. 채워진 원장(5건: 승인 대기 2·에스크로 1·정산 완료 1·취소 1, 공급가 ₩3,216,300·수수료 ₩83,878)은 API 계약과 같은 픽스처 응답으로 렌더·필터·승인·CSV까지 확인 — 스크린샷 `screenshots/trace-pay-20261214/` |

## 2026-12-14 — 「영업 5단계 · AI 관제」에 위탁 협의 파이프라인 보드 (커밋 e315854 → 86707d4 → 폴리시)

| 항목 | 내용 |
|---|---|
| 화면 | `cloud.aidodo.kr/admin/#sales` — 발송 게이트 아래 **🤝 위탁 협의 파이프라인 · 영업기획 → 수주** 패널 + 건별 상세 패널. 다른 탭(#db·TRACE·GEO·CS·회원·정산)은 손대지 않았다 |
| 3열 보드 | ① 영업기획 · 자료 수합(범위·물량·필요 자료) ② 수주 협의 · 조건 조율(일정·보안·계약 → 승인 상신) ③ 대표 승인(승인=수주 / 반려=재협의). 카드에 자료 수합률 바·가견적·사업성·조건 3점을 표시하고, **자료 60% + 조건 3/3이면 자동으로 ③으로 이동** |
| 상세 | 자료 체크리스트(항목별 받음/요청 중/미착수, 업무군별 6~8종), 가견적·사업성 요약, 막힌 조건, 수주 조건 3종(눌러서 미착수 → 조율 중 → 확정), 승인 메모·반려 사유 입력, 결정 기록, `⑤ 상세 열기`(기존 수주건 상세) |
| 원장 연동 | 승인 = `PATCH /v1/platform/sales/opportunities/{id}` stage `수주` + notes에 `[대표 승인 시각] 자료 n/m · 일정 · 보안 · 계약 · 사유`, 반려 = stage `제안·협상` + notes `[대표 반려 …]`. 모두 TRACE에 남는다. 자료 체크·조건 상태는 `localStorage(aidodo.ax.handoff.v1)`에 함께 저장(원장 정본 + 화면 상태) |
| 실사례 데이터 | `OPP-2026-002` **EDC (카드결제) · 중복거래 보류 확인 — AI OB 파일럿** — 자료 4/8(스크립트·예외 사례·승인자·발신 정책 받음), 미확보 표본·미동의 번호 기준·녹취·KPI, 가견적 월 8,712,000원(7,920콜 × 1,100원), 사업성 72점 조건부, 일정 조율 중·보안 확인서 필요·계약 미착수, 착수 희망 2026-12-29 · `OPP-2026-003` **주식회사 케이알시스 (영업부) · 영업부 AI 5축 사내 구축** — 자료 6종 요청서 발송 전(0/6), 범위 확정 후 견적. 두 건 모두 expected_supply_price는 비워 두었다(확정 전 금액을 파이프라인 매출로 잡지 않음) |
| 접수 유입 | `bpo.aidodo.kr/consult/` 접수문(`자료 n/m`·`가견적 초안:`·`사업성:`·`수주 협의:`)을 그대로 읽는다. 문의 접수에서 `수주건으로 등록 →`을 누르면 이 보드에 올라온다 |
| 검증(라이브) | 1440×900·390×844: 콘솔·페이지 에러 **0**, 가로 넘침 **0px**. 보드 3건(2·1·0), 자료 토글 시 0/6 → 4/6(67%) + 조건 3/3에서 ③ 대표 승인으로 이동하고 버튼이 `대표 승인 · 수주`로 바뀐다. 승인·반려는 실제 원장을 바꾸므로 검증에서 누르지 않았다 |
| 부수 수정 | `data-hf` 값 라우팅 버그(`mat` → `hf-mat` 접두) 수정, 카드 가견적 축약, 수주 조건 줄 중복 표기 제거 |

## 2026-12-14 — 계정 삭제 안내·요청 페이지 `/account/delete/` (스토어 심사 요건)

| 항목 | 내용 |
|---|---|
| 페이지 | `account/delete/index.html` — 통합 계정 삭제 안내 + 온라인 요청서. `cloud.aidodo.kr/account/delete/` |
| 언어 | KO · EN · JA · VI · ZH 드롭다운(`#langSelect`, `?lang=`, localStorage `aidodo-legal-lang`) — 문구·표·오류 메시지·메일 본문까지 전환 |
| 내용 | 처리 절차 3단계(요청 → 본인 확인 → 삭제·회신, 최대 30일) · 삭제되는 정보/법령상 보관/통계·익명 3행 표 · 브라우저에만 남은 기록 안내 · 요청서(이름·연락 이메일·가입 이메일·사유 + 확인 2개) · 대체 경로(이메일 `ydlee@krsys.net` mailto·AI 고객센터·전화) · 사업자 정보 푸터 |
| 요청서 동작 | `POST https://api.aidodo.kr/v1/cs/consultations` — `site:cloud` · `category:해지 요청` · `agent_id:member`(회원관리 AI). 201 이면 접수번호 표시, 429·실패·오프라인이면 이메일 경로 안내. 대표 승인 큐(`needs_owner_approval`)로 들어간다 |
| 위젯 | `cs.aidodo.kr/widget.js` `data-site="cloud"` — 페이지 우 하단 AI 상담 버튼 |
| 연결 | `/account/` 「로그인 기기」 패널에 삭제 안내 줄 + 푸터 `계정 삭제` 링크 · `sitemap.xml` · `llms.txt` |
| 검증 | 1440×900 · 390×844 × 5개국어 모두 **가로 넘침 0px · 페이지 오류 0 · 콘솔 오류 0**(삭제 페이지 자체) · 응답 **200**. 요청서는 모의 201 로 접수번호 표시까지 확인했고, 실제 상담 원장에는 행을 만들지 않았다 |
| 스크린샷 | `screenshots/delete/` (저장소 `.gitignore` — 배포 대상 아님) |

## 2026-12-14 — 「📊 통합 DB 활용」 탭 (수집 4대 DB 검색·필터·CSV, API v1.23.0 `/v1/db`)

| 항목 | 내용 |
|---|---|
| 새 탭 | `admin/` 좌측 「📊 통합 DB 활용」(`#db`) — 요약 카드 5장(소상공인 3,184,227 · 전 세계 중소기업 60,051/이메일 8,637 · 국내 기업 108,295/검증 1,751 · KOTRA 바이어 32,379 · 인콰이어리 40,230), 검색·필터(DB·국가/지역·업종·키워드·이메일만), 결과 표(상호·국가/지역·업종·이메일·웹사이트·전화), 페이지 이동, CSV 다운로드 |
| API | `GET /v1/db/stats`(공개) · `GET /v1/db/facets?source=` · `GET /v1/db/search` · `GET /v1/db/export.csv` — 검색·내보내기는 관리자 키/SSO 쿠키. CSV는 `Content-Disposition` 파일명·`X-Db-Export-Rows` 행 수를 CORS expose 로 읽는다 |
| 소스 | `global_sme`(전 세계 중소기업) · `kr_companies`(국내 기업, 지역=시/도) · `kotra_buyers` · `kotra_inquiries` — 이메일이 없는 KOTRA 소스는 체크박스를 숨기고 안내 문구로 바꾼다 |
| 기존 화면 | 탭·인증·언어 드롭다운·CS 위젯·해시 라우팅(`#db`) 그대로. 필터는 입력칸 값을 진실로 삼아(`dbSyncFromForm`) 소스를 바꿔도 이전 키워드가 남지 않는다 |
| 검증 | 라이브(`cloud.aidodo.kr/admin/#db`, API v1.23.0 배포 후) — 1440×950·390×844 **콘솔 오류 0 · 페이지 오류 0 · 실패 요청 0 · 가로 넘침 0px**. `/v1/db/stats`·`facets`·`search`·`export.csv` 모두 200. 카드 5장 = 3,184,227 / 60,051(이메일 8,637) / 108,295(검증 1,751) / 32,379 / 40,230, "검색 가능 240,955건 · 이메일 보유 11,043". 국가=독일 전환 7,367건, 다음 페이지 26–50, 국내 기업+`화장품`+이메일 1,206건(1위 (주)가인화장품 · 검증 태그), KOTRA 바이어에서 이메일 체크박스 숨김, CSV 2,386행(290KB) 파일명 `aidodo-db-global_sme-20261214.csv` · 토스트 "CSV 2,386행 내려받음" |
| 고친 것 | ① CORS `Access-Control-Expose-Headers` — CSV 파일명·행 수가 브라우저 JS 에 안 보여 "0행"으로 표시되던 것 ② `dbSyncFromForm` — 입력칸과 상태가 어긋나 소스를 바꾼 뒤 이전 키워드가 남던 것 ③ 검색 요청 경합 — 소스 변경 중 검색하면 늦게 온 응답이 결과를 덮던 것(요청 번호로 마지막 응답만 반영) |
| 스크린샷 | `screenshots/db/live-1440-{1-default,2-country-de,3-kr-keyword,4-kotra}.png` · `live-390-…` (같은 이름, `-top` 은 뷰포트 캡처). `screenshots/` 는 .gitignore 로 저장소·배포에 올라가지 않는다 |

## 2026-12-13 — 고객센터 · 예외 승인 (CS) 뷰 + KAMF 사장님 진입점 + AI 챗봇 위젯 (관리자·계정·cloud 홈)

| 항목 | 내용 |
|---|---|
| CS 뷰 | `admin/` 좌측 「고객센터 · 예외 승인 (CS)」 — `GET /v1/admin/cs/summary` 로 10개 프로젝트 집계·분류·에이전트·최근 상담, 대표 최종 승인 큐(승인/처리 완료/진행/메모). KO/EN 드롭다운은 GEO 뷰와 공유 |
| 예외 게이트 | `POST /v1/admin/cs/:id/decision` — 승인 시 `approved`·`needs_owner_approval=false`, 완료 시 `done`. 라이브 실측: needs_owner_approval → approved → done, nav 배지 1→0 |
| KAMF 사장님 | 사이드바 하단 `KAMF 사장님 ↗`(`kamf.aidodo.kr/?mode=owner`) + 동의 매장·AI 응답 수(`/v1/kamf/stats`) / 계정 화면 관리자 바로가기에 `KAMF 사장님 관리 열기` 카드(내 매장 AI 연결·예약·동의) |
| 위젯 | `cloud.aidodo.kr` 홈에 `<script src="https://cs.aidodo.kr/widget.js" data-site="cloud" defer>` 1줄 — 우측 하단 AI 상담 버튼·팝업 채팅·상담 접수 |
| 검증 | 관리자 1440/390 KO·EN 콘솔 오류 0, 문서 가로 넘침 0, API 200. 위젯 cloud 라이브 챗 200·접수 201, 390 패널 374px·하단 8px |
| 스크린샷 | `work/cs-aidodo/.qa/30~33-admin-cs-*.png`, `c01~c06-cloud-*.png` |

# AX Cloud 공식 홈페이지 — 구축·배포 기록 (2026-12-11)

## TRACE · GEO 경영관리 뷰 + 생태계 10곳 표기 + 언어 선택 드롭다운 (2026-12-13, 커밋 9e4035f→0c14465)

- **새 뷰 `/admin/` 「TRACE · GEO 경영관리」**: `GET /v1/admin/trace/geo`(관리자 키/SSO) 연동. KPI 4개(GEO 실측 진단 누적·최근 30일·MCP 툴 호출·GEO 접수), GEO 진단 패널(업종·등급 막대 + 최근 12건: 시각·도메인/입력·업종·점수/등급·경로), MCP 툴 6종 표, GEO→접수 전환(플랜·상태·최근 10건·진단 대비 비율), 자사 10곳 표(점수·등급·llms.txt 제목/바이트·최신성·AI 크롤러·sitemap·HTTP), 2차 예정(미측정) 4개 영역. 원장이 없으면 "0건 · 수집 시작", 측정 실패는 실패로 표시.
- **KO/EN**: 헤더에 언어 드롭다운(`#adminLang`) — GEO 뷰에서만 표시되고, 선택은 localStorage(`krx.admin.geolang`)에 남는다. 뷰 문구·표 머리·시간 표기(en-US)까지 전환.
- **생태계 8개 → 10개**: aidodo·**axc**·cloud·**geo**·b2b·bpo·pay·kamf·pro·showcase. 홈(eco 카드 10장·푸터 링크)·관리자(eco 그리드 12장=10 플랫폼+포털+API, 푸터)·계정(히어로·빈 상태·지갑 안내)·약관/방침(플랫폼 표에 axc·geo 행 추가)·llms.txt.
- **언어 선택 UI 통일**: 가로 나열 `KO/EN` 버튼을 **버튼 하나를 누르면 열리는 셀렉트**로 — 홈 헤더(`#langSelect`, `lang-dd`/`lang-select`), 계정, 포털, 관리자 헤더, 약관·방침(`#legalLang`). 기존 `.lang-btn`/`.lang button`/`.langsw button` 리스너 제거, 선택값 동기화. 헤더 겹침 없음(1440에서 셀렉트 우측 1047px, 390에서 112px).
- **KAMF 매장 수**: llms.txt·관리자 eco 카드에 국내 256개 시·군·구 · 해외 95개 도시 · **3,184,227곳**(백엔드 기본값도 같은 값으로 갱신).
- **검증(라이브, Playwright `verify_trace_geo.py`)**: `/admin/` 1440×900·390×844 KO·EN — API 200 `GET /v1/admin/trace/geo`, 콘솔 에러 0, 가로 넘침 0, 표 21행, 등급 배지·2차 예정 4건 렌더 확인. 홈 1440/390 KO/EN — eco 카드 10장, 푸터 axc·geo 링크, 셀렉트 1개(`.lang-btn` 0), EN 전환 시 문구 10개 사이트. 계정 — 히어로 "10대 플랫폼", 셀렉트 1개. 모바일 표는 `stack-sm`+셀 라벨(사이트·점수·llms.txt·HTTP)로 세로 정리.
- **스크린샷**: `screenshots/trace-geo/` (admin-geo-1440-ko/en, admin-geo-390-ko, admin-geo-390-sites2, home-lang-1440/390, account-1440/390, report.json).


## 서비스명 표기 변경 — 국가 접두(KR) 제거 (2026-12-13)

- 화면·메타·i18n·llms.txt·약관/방침·OG 이미지의 서비스명을 **`AX Cloud`** 로 통일했다. 국가 접두는 이름에서 빼고, 권역 설명(국내·해외 중소기업)은 본문에 그대로 둔다.
- 바꾼 것: `index.html`(title·og·JSON-LD·브랜드·히어로·섹션 리드·패키지표·에코카드·푸터), `portal/`·`admin/`·`account/`·`404.html`·`terms.html`·`privacy.html`, `assets/ax-en.js`(영문 사전)·`assets/ax.js`(문의 payload `vertical`)·`assets/ax.css`(주석), `llms.txt`, `robots.txt`, `README.md`, `make_og.py` → `assets/og-ax.jpg` 재생성, `sitemap.xml` lastmod.
- 유지한 것: 도메인(`cloud.aidodo.kr`)·경로·앵커·CSS 클래스·localStorage 키·API 엔드포인트(`/api/rfq`, `/v1/platform`)·플랫폼 키(`cloud`)·브랜드 마크(`AX`). 문의 payload `vertical` 값만 `AX Cloud SaaS` 로 바뀌었고, 그 값을 키로 쓰는 백엔드 로직은 없다(표시용 라벨).
- 검증(라이브, Playwright): `/`·`/portal/`·`/account/` — 1440×900·390×844, KO/EN, 콘솔 에러 0, 문서 가로 넘침 0px, 본문·meta·shadow DOM 내 이전 표기 0건. 스크린샷 `screenshots/brand-kr-removed/`, 스크립트 `verify_brand_live.py`.
- 남은 것(별도 저장소): `b2b-aidodo-api` 의 MCP 카탈로그·계정 플랫폼 라벨(`src/mcp-server/data/*`, `src/account.js`, `src/salesCatalog.js`)은 아직 이전 표기를 쓴다. 다음 백엔드 배포 때 함께 정리.


## 미주 QA quick-win 일괄 반영 — T02·T03·T04·T06·T09·T10·T14·T27·T28·T29·T36 (2026-12-13)

- **T02 비교표**: 도입 패키지 섹션 위에 「Cloud와 BPO, 무엇이 다른가요?」 4행표(누가 운영하나 / 잘 맞는 경우 / 비용 형태 / 시작 방법 — Cloud 4주 파일럿 PoC vs BPO 2주 파일럿·Shadow Run) 추가. `bpo.aidodo.kr` 링크 병기.
- **T03 통합 로그인 직행**: 정적 HTML에 `/login.html` 링크는 없었다(전수 grep 0). 대신 캐시를 비운 첫 로딩에서도 눌리는 **정적 `/account/` 로그인 링크**(`data-aidodo-fallback`)를 헤더에 두고, 공통 위젯이 부팅하면 스스로 걷어내게 `account-widget.js` 수정. 위젯 미로그인 버튼은 `[아이콘] 로그인` → `/account/?next=…`.
- **T06·T10 헤더**: KO `기능 · 가격·패키지 · 도입 절차 · 자주 묻는 질문`, EN `Features · Pricing · Process · FAQ`, 로그인 버튼 글자 라벨 `로그인`/`Log in`(모바일 포함, 위젯 CSS에서 430px 이하 아이콘만 숨김), CTA `도입 문의하기`/`Talk to us`, 모바일 430px 이하 CTA는 `문의`/`Contact`로 축약. 중간 폭(≤900px)은 내비 숨김, 1440·1280·1100·1024·900·430·390·375·360 전 폭에서 헤더·문서 가로 넘침 0.
- **T09 파일럿 문구 고정(A안)**: “파일럿 PoC는 4주, 500만 원대(VAT 별도)입니다. 정식 도입으로 전환하시면 파일럿 비용을 세팅비에서 차감해 드립니다.” — 패키지·가이드·문의 콜아웃·FAQ a5에 동일 적용, `1~4주` 표기 제거.
- **T29 월 가동량**: Starter 월 1,500건(초과 건당 800원), Pro 월 4,000건(초과 건당 600원), VAT 별도. 처리 1건=문의·통화·문서 1건의 접수+1차 응대, 매월 계약 시작일 리셋·다음 달 청구 합산. 표로 분리.
- **T27·T36 신뢰 배지·실화면**: 첫 화면 히어로에 `고객사 전용 테넌트·데이터 격리`, `AI 학습 미사용·고객 데이터`, `감사 로그(TRACE)·승인·처리 기록` 배지. 신뢰 섹션에 실제 화면 2장 공개 — 고객사 포털 승인 대기(테스트 테넌트, 상단 관리자 이메일·테넌트명은 크롭으로 제외), AIDODO 통합 회원 로그인(8개 플랫폼). `assets/shots/`에 경량 PNG(1110×395·1120×328).
- **T28 문의 폼**: 개인정보 수집·이용 **필수 동의 체크박스**(/privacy.html 링크) + 수집 항목·목적·보유·거부 시 제한 안내, 영업일 기준 24시간 내 회신 문구. JS 검증·payload `consent` 추가. 문의 메일은 전부 `ydlee@krsys.net`(Gmail 제거).
- **T04·T14 사실·용어 통일**: 플랫폼 `8개 사이트`, 전화 `02-1544-7668`, 이메일 `ydlee@krsys.net`, `PANC(판크)`(PANCK 없음), `AX(AI 전환)`, `승인선(PPR)`, `감사 로그(TRACE)` 병기, 특허는 **출원 2건(등록 전)** 명시.
- **404**: 브랜드 `404.html` 신설 — 홈 · 통합 회원(/account/) · 가격·패키지 · 도입 문의 · 고객 포털(/portal/) · 관리자(/admin/) 복구 링크, `noindex`. 라이브에서 없는 경로가 404 상태 + 한국어 404 페이지로 응답.
- **검증(라이브, Playwright)**: 1440×900·390×844 KO/EN — 콘솔 에러 0, 문서 가로 넘침 0(`scrollWidth=innerWidth`), 헤더 CTA 우측 1272/378, 위젯 로그인 `로그인`·`Log in` → `/account/`, 비교표 4행·제목 일치, 동의 체크 없이 제출 시 `개인정보 수집·이용에 동의해 주세요.`, 실화면 이미지 2장 로드, 통합 회원·포털·관리자 페이지 200 유지. 스크린샷 `screenshots/final-qa/`.
- **배포**: `ea4375a` → `399a245`(내비 라벨) → `a86ad96`(위젯 모바일 라벨 cloud 한정). 검증 스크립트 `qa_fix_check.py`·`qa_final_live.py`·`qa_overflow.py`.
- **공통 위젯 주의**: `assets/account-widget.js`는 8개 사이트가 함께 쓴다. 430px 이하 '로그인' 글자 라벨은 `:host([data-aidodo-site='cloud'])`로 cloud에만 적용해 bpo 등 좁은 헤더(360px, 기존 4px 넘침)를 건드리지 않았다. 라이브 확인: cloud 390/360 로그인 라벨·넘침 0, b2b 360 넘침 0, bpo 360은 기존과 동일(364/360, 이번 변경 전부터 있던 값).
- **공개하지 않은 화면**: 관리자 콘솔 캡처(`admin-sso/02-admin-1440-overview.png`)는 E2E 테스트 관리자 이메일과 실제 매장명·구(4개 사업) 문구가 남아 있어 게재하지 않았다. 대신 포털 승인 대기(테스트 테넌트, 상단 크롭)와 통합 회원 로그인 2장을 공개했다.


## 관리자 SSO 진입 — 통합 로그인으로 /admin/ · /portal/ 바로 들어가기 (2026-12-12 22:15–23:40 ICT)

- **문제**: `/admin/`은 `PLATFORM_ADMIN_KEY` 입력만 받았고, `/portal/`은 고객사 토큰만 받았다. `bitcard1@gmail.com`(role=admin)으로 통합 로그인해도 두 화면에 들어가려면 키·토큰을 다시 찾아야 했다.
- **계정(`/account/`)**: 관리자(`isAdmin`)일 때 대시보드 제목 바로 아래에 **관리자 전용 밴드**(네이비, 2장 카드) — **[통합 관리자 콘솔 열기 →](/admin/)** · **[고객사 포털 열기 →](/portal/)**. 일반 회원에게는 DOM 자체가 없다(밴드 `hidden`·내용 0, 하단 바로가기에도 관리자 카드 0). 하단 바로가기의 `통합 관리자 콘솔`·`고객사 포털` 링크와 위젯 드롭다운의 `관리자 콘솔`·`고객사 포털` 링크 href 를 함께 확인.
- **관리자 콘솔(`/admin/`)**: 열면 통합 로그인 세션을 먼저 확인해 **관리자면 키 없이 바로 진입**(좌측 하단 `SSO 관리자 세션`, 상단에 계정 이메일). 키 입력은 예비 경로로 남기고, 세션이 없거나 관리자가 아니면 기존처럼 키 로그인 화면. 세션 만료 시 다시 로그인 화면 + SSO 재확인. 기본 API를 `api.aidodo.kr`(쿠키가 전달되는 주소)로 바꾸고, 무응답이면 `b2b-aidodo-api.onrender.com`으로 폴백(이때는 키 입력 경로만).
- **회원 · 매출 탭 신설**: 통합 회원 목록·검색(`/v1/platform/members`), 인보이스 전체 보기(`/v1/account/invoices?all=1`) 청구·수수료·지급 합계, KAMF·쇼케이스 연동 상태(`/v1/kamf/health`·`/v1/showcase/health`).
- **고객사 포털(`/portal/`)**: 공통 위젯(`#aidodoAccount`, `data-site="cloud"`)을 앱 상단에, 로그인 화면에도 별도 인스턴스(`#aidodoAccountLogin`, dark)를 붙였다(미로그인=로그인 버튼, 로그인=계정 메뉴). 관리자면 로그인 화면에 **관리자 미리보기 카드**(실제 DB 고객사 선택 → 토큰 없이 그 고객사 화면)가 먼저 뜨고, 앱 안에는 **관리자 미리보기 밴드**(고객사 변경·관리자 콘솔)가 남는다. 미리보기는 `/v1/portal/me` 응답 `preview:true`·`viewer`로 구분하고, 승인·반려는 TRACE 에 `admin:<이메일>` 로 기록된다. 새로고침해도 sessionStorage 의 고객사로 복원, `고객사 변경` 으로 선택 화면 복귀.
- **API(`b2b-aidodo-api` v1.10.0)**: `/v1/platform/*`·`/v1/platform/members`·`/v1/portal/*` 가 `X-Admin-Key` **또는** SSO 관리자 쿠키를 받는다(`app_metadata.role=admin`·`roles[]`·`SSO_ADMIN_EMAILS`, Supabase 조회 실패 시 거부). `GET /v1/platform/whoami`, 포털 `X-Portal-Tenant` 헤더(+CORS 허용), `?tenant=` 없으면 400·없는 slug 404. 일반 회원·비로그인은 그대로 401.
- **계정 링크 로그인 버그 수정**: 확인 메일·매직링크로 들어오면 대시보드만 열고 SSO 쿠키를 발급하지 않던 문제 — `afterAuth()` 로 바꿔 링크 로그인도 `.aidodo.kr` 쿠키를 걸게 했다(링크로 들어온 관리자가 곧바로 /admin/ 으로 이어짐).
- **검증(라이브, headless Chrome)**: 테스트 관리자(role=admin)·일반 회원 계정을 만들어
  1) 매직링크 로그인 → `.aidodo.kr` 쿠키 발급 → `/account/` 관리자 밴드(두 링크 href 정확) → 밴드의 관리자 콘솔 클릭 → **키 없이** `/admin/` 진입(상단 `e2e-admin-1212@aidodo.kr`, 고객사 1 · 문의 1 · 승인 대기 4, 실데이터 TRACE 10건) → 회원·매출(회원 5, 인보이스 빈 상태, KAMF·쇼케이스 정상) — 콘솔 에러 0
  2) `/portal/` → 관리자 미리보기 카드(고객사 `krsys-pilot`) → 미리보기 대시보드(승인 대기 4 · 전체 8 · 대기함 4건 · TRACE 20행) → 새로고침 자동 복원 → `고객사 변경` 복귀 — 콘솔 에러 0
  3) 일반 회원: `/account/` 밴드 없음·관리자 링크 0, `/admin/`·`/portal/` 로그인 화면 + API 401
  4) 비로그인: `/admin/` 키 로그인, `/portal/` 토큰 로그인, API 401
  5) 로그아웃 후 `/admin/` 다시 차단(API 401)
  6) 1440·390px: 문서 가로 넘침 0(`scrollWidth = innerWidth`), 콘솔 에러 0 — 스크린샷 `work/kr-ax-cloud/screenshots/admin-sso/`(01–15, `final_report.json`)
- **정리**: 테스트 계정 2개(관리자·회원)는 Supabase Auth·`member_profiles`·`member_sessions` 에서 삭제(현재 회원 2명: bitcard1@gmail.com·dd523@naver.com). 검증 스크립트 `verify_admin_sso.py`·`verify_admin_sso_final.py`.
- **배포**: kr-ax-cloud `addc4fd` → `b662765`(계정 링크 SSO) → `826d065`(포털 카드 다듬기) → `5d982e6`; b2b-aidodo-api `1cce9ec`(v1.10.0, Render 자동배포 완료).

## 통합 회원 「내 공간」 6탭 실 API 연동 (2026-12-12 21:xx ICT)

- `cloud.aidodo.kr/account/` 대시보드에 탭: **접수 내역**(`GET /v1/account/inquiries`·8개 플랫폼 배지) · **포인트 지갑**(`GET /v1/wallet` 잔액·정산 대기·원장) · **정산 계좌**(`GET/POST/DELETE /v1/account/settlement-accounts`, 마스킹·기본 계좌·삭제) · **세금계산서**(`GET/PUT /v1/account/tax-profile`) · **인보이스**(`GET /v1/account/invoices`, 관리자만 `?all=1` 토글) · **로그인 기기**(`GET /v1/account/sessions`). 데모·안내 문구는 제거하고 실데이터만 그린다.
- 딥링크 `?tab=inquiries|wallet|settlement|tax|invoices|sessions` (위젯 "내 공간"과 1:1). `apiFetch` 는 Bearer 또는 SSO 쿠키(`credentials:'include'`) 어느 쪽으로도 동작.
- 공통 위젯(`assets/account-widget.js?v=20261212w2`): "내 공간" 목적지를 `?tab=` 로, pay 는 인보이스·정산·지갑 바로가기, `data-aidodo-prefill="name|email|company"` 폼 자동 채움(회사명은 내 세금계산서 정보), `data-aidodo-member-only` 영역 표시.
- **검증(실서버)**: 정산 계좌 등록 201→ 마스킹 `********6789`·원번호 비노출 → 삭제 200 / 세금계산서 저장 200·새로고침 유지 / 지갑 0·원장 0 / 인보이스 빈 상태·관리자 토글 숨김 / 기기 2건(현재 기기 표시). 1440·390 콘솔 에러 0·가로 넘침 0.

---


## 8대 플랫폼 공통 상단 로그인 위젯 + `.aidodo.kr` SSO 연동 (2026-12-12 20:40–21:10 ICT · 1단계-2)

- **위젯**: `assets/account-widget.js?v=20261212` (https://cloud.aidodo.kr/assets/account-widget.js?v=20261212, 200 · 31KB). 각 사이트는 `<div id="aidodoAccount" data-aidodo-account data-site="b2b" data-theme="light"></div>` 한 줄 + 스크립트 한 줄만 넣는다.
  - `GET https://api.aidodo.kr/v1/account/session?probe=1` (`credentials:'include'`) → `sessionStorage` 캐시로 즉시 그리고 서버로 재확인.
  - **미로그인**: `[아이콘] 로그인` → 같은 탭 `https://cloud.aidodo.kr/account/?next=<현재 URL>`.
  - **로그인**: `[이니셜] 이름(≤10자) · 역할배지 ▾` → **내 공간**(사이트별) · **계정 설정** · (관리자) **관리자 콘솔** · (관리자) **역할 전환 테스트**(사장님·고객·전문가·의뢰인, kamf는 **사장님 관리 화면**·사장님/고객 모드 빠른 전환) · **로그아웃**(`POST /v1/auth/logout` 후 즉시 갱신).
  - 5개국어(ko·en·vi·ja·zh) — 사이트 언어를 따라가고 언어 버튼·`?lang=`·`aidodo:lang` 이벤트에 즉시 반응.
  - 모바일 390px: 회원은 이니셜+캐럿, 게스트는 아이콘만(문구는 aria-label 유지) → 8개 사이트 가로 넘침 0.
  - **Shadow DOM + 별도 fixed 드롭다운 레이어** — 사이트 CSS 충돌 없음, `backdrop-filter` 걸린 sticky 헤더에서도 메뉴가 잘리지 않음.
  - 한 페이지에 위젯이 둘(kamf 고객 헤더·사장님 헤더)이어도 각각 렌더.
  - `a[data-aidodo-drawer-link]` (kamf·showcase 드로어/지갑 카드, pro 사이드 드로어)는 로그인 상태에 맞춰 href 동기화.
- **계정 페이지**(`account/index.html`): API 기본값 `https://api.aidodo.kr`, 로그인·가입 성공 직후 `POST /v1/auth/session`(Bearer access_token + refresh_token, `credentials:'include'`)으로 `.aidodo.kr` HttpOnly 쿠키 발급 → `?next=` 가 있으면 즉시 복귀, 로그아웃 시 `POST /v1/auth/logout` 병행. `?next=` 는 `aidodo.kr`·`www.aidodo.kr`·`*.aidodo.kr` 만 허용(아이디·비밀번호 포함 URL 거부). KAMF 바로가기 카드에 **사장님 관리 화면**(`kamf.aidodo.kr/?mode=owner`) 버튼, 내 접수 내역에 `#inq` 앵커, SSO 쿠키만 있는 상태의 안내 문구.
- **문의 폼**: `https://api.aidodo.kr/api/rfq` + `credentials:'include'` + `site:'cloud'`(b2b·bpo·pay·kamf·pro 동일). `ax.js v20261212sso`.
- **검증**: 위젯 로컬 31/31(미로그인·회원·메뉴·역할전환·로그아웃·390·다크·5개국어) · API 계약 17/17 · 라이브 8개 사이트 1440·390 렌더(위젯 표시·가로 넘침 0) · 계정 페이지 로그인 → kamf `?mode=owner` 복귀.
- **남은 외부 조건**: `api.aidodo.kr` CNAME 은 살아 있고 Render 도메인 검증은 `Verified` 인데, Render 대시보드의 **Certificate Status 가 `Certificate Error`**(발급 실패, SSL alert 40)입니다. 도메인을 DNS 레코드보다 먼저 등록해 최초 발급이 실패한 것으로 보이며, 대시보드 **Retry Verification**(2회)으로 재요청했으나 다시 Error 로 돌아왔습니다. 인증서가 발급되면 `work/verify/widget/check_live.py` 한 번으로 통합 로그인 E2E(로그인→kamf ?mode=owner 복귀→8개 사이트 쿠키 전파→위젯 로그아웃)를 돌릴 수 있게 준비해 두었습니다.
- **폴백**: 그동안에도 계정 화면이 멈추지 않도록 `api.aidodo.kr` 무응답 시 `b2b-aidodo-api.onrender.com` 으로 자동 폴백(로그인·접수 내역 정상, SSO 쿠키 전파만 불가 → 화면에 안내).

## 관리자(role=admin) 배지 · 통합 관리자 콘솔 바로가기 — `/account/` (2026-12-12 14:20–14:40 ICT)

- **경로**: https://cloud.aidodo.kr/account/ — `account/index.html` 한 장. `/admin/`·`/portal/`·`/`는 손대지 않았습니다.
- **표시 조건**: 로그인 후 Supabase Auth 의 `app_metadata` 에서 `role === 'admin'` 또는 `roles` 배열에 `'admin'` 포함일 때만.
  - 1차: `/v1/account/me` 응답의 `user.app_metadata` (API가 내려 줄 때 — 현재 API `v1.0.0` 은 이 필드를 내려주지 않음)
  - 2차: `GET {supabase}/auth/v1/user` 의 `app_metadata` — 관리자 역할의 실제 원본(브라우저가 access_token 으로 직접 조회). 두 경로 모두 `role`/`roles` 를 같은 규칙으로 판정.
- **관리자 화면**: ① 프로필 카드 이름 옆 `관리자`(EN `Admin`) 네이비 배지 ② 바로가기 맨 앞 `통합 관리자 콘솔 · cloud.aidodo.kr/admin/` 카드(AD 아이콘) — 10장 → 11장.
- **일반 회원**: 배지·링크를 숨기는 방식이 아니라 **관리자일 때만 DOM 에 주입** — 배지 0개·`a[href*="/admin/"]` 0개·카드 10장 유지(본문 텍스트에도 노출 없음). 로그아웃/세션 만료 시 `isAdmin` 도 초기화.
- **기존 기능**: 로그인·회원가입·재설정, 프로필 수정, 내 접수 내역, 포인트 지갑·정산 센터, 사업자 정보 푸터, KO/EN 전환 그대로. 문구 키 `roleAdmin`·`adminConsole`·`adminConsoleSub` 만 추가.
- **검증(로컬·라이브 목)**: 6개 시나리오 — admin(데스크톱 KO/EN·390 모바일 2건, me 응답 `roles:["admin"]` 경로 포함) / 일반 회원(데스크톱·모바일) — 전부 PASS, 콘솔 에러 0, 가로 넘침 0. 스크린샷 `screenshots/admin-role/`.
- **배포**: `bitcard1-art/kr-ax-cloud` `95c8e64` → `84877a4`. `/account/` **200**, `/` · `/portal/` · `/admin/` 200 유지. 라이브 일반 로드(1440·390) 콘솔 에러 0·가로 넘침 0, 라이브 페이지에 목으로 다시 6시나리오 PASS.
- **참고**: `/admin/` 콘솔 자체는 종전대로 관리자 키(`PLATFORM_ADMIN_KEY`) 로그인으로 보호 — 배지는 화면 안내일 뿐 접근 권한을 주지 않습니다.

## 8대 플랫폼 통합 회원 + 포인트 지갑·정산 센터 (2026-12-12 12:40–13:05 ICT)

- **경로**: https://cloud.aidodo.kr/account/ — `account/index.html` 한 장(빌드 없음). `showcase.aidodo.kr`은 다른 작업이 반영 중이라 손대지 않았습니다.
- **8대 통일**: 상단 제목·안내·핵심 포인트·플랫폼 칩·빈 상태 문구·바로가기를 5개 → **8대 플랫폼**(aidodo.kr · cloud · bpo · b2b · pay · kamf · pro · showcase)으로 교체. 문의 배지에 KAMF·AIDODO Showcase 라벨과 배지 색 추가, 바로가기에 kamf·pro·showcase 카드(총 10장 = 고객사 포털 + 9개 사이트).
- **포인트 지갑 · 정산 센터** 섹션(로그인 전·후 모두 표시): ① 적립원 — showcase 일상 기록·기업 시장조사/체험 미션, kamf 실방문 인증(예약·QR) 뒤 매장 피드백 리워드 ② 정산 경로 1 — pay.aidodo.kr 계좌 현금(건별 5만 원 이하 기타소득 비과세 구간 우선, 초과 시 원천징수 8.8%, 정산 계좌 미등록 상태 표시) ③ 정산 경로 2 — pro 상담 크레딧·kamf 실방문 검증 매장 할인 크레딧 즉시 전환 ④ 상태 바(지갑 잔액 / 정산 계좌 / 서버 원장) — 로그인 전 '로그인 후 표시', 로그인 후 '0 P · 체험'.
- **정직한 안내**: 원장 연동 전까지 체험·안내 상태임을 섹션 배지·상태 바·문단 세 곳에 표기. 기존 로그인·프로필 수정·접수 내역 조회 API(`/v1/account/*`)는 변경 없음. 법적 기준은 전자금융거래법상 선불전자지급수단 발행·관리 의무가 붙지 않는 범위(현금 충전·계정 간 이전 없는 활동 보상)와 기타소득 원천징수 기준으로 짧게 명시.
- **llms.txt**: 페이지 목록에 통합 회원·마이페이지 추가, 「AIDODO 8대 플랫폼 통합 회원」 절(적립·정산 2경로·현재 체험 상태·법적 기준) 신설.
- **배포**: `bitcard1-art/kr-ax-cloud` `e79decf` → `ea48eee`. `/account/` **200**.
- **검증**: 라이브 1440·390px — 콘솔 에러 0, 가로 넘침 0, 카드 겹침 0, 칩 8개·지갑 카드 3장, KO/EN 전환 정상. 로그인 상태는 API 목(mock)으로 대시보드+지갑(잔액 '0 P · 체험', KAMF·Showcase 배지, 바로가기 10장) 렌더 확인. 스크린샷 `work/kr-ax-cloud/screenshots/live/` · `screenshots/login-state/`.

## 관리자 「영업 5단계 · AI 관제」 탭 (2026-12-11 23:25–23:32 ICT)

- **경로**: https://cloud.aidodo.kr/admin/ 4번째 메뉴(고객사·작업 다음, TRACE 앞). 파일은 `admin/index.html` 한 장 그대로.
- **화면**: ① 기획 → ② 컨택 → ③ 견적 → ④ 수주·결제 → ⑤ 지원 5단계 카운트 카드(클릭하면 그 단계로 목록 필터) · 상단 요약(진행/막힘/수주/거절 · 기준 시각) · **이슈·막힌 건**(나우코스 등, 다음 대처 방향) · **다음 대처 방향**(상위 12건, 담당 AI 배지) · **거래처 목록 61곳**(업무번호·업종·플랫폼·단계·상태·다음 대처·갱신·담당, 단계 칩 + 플랫폼/상태 필터 + 검색).
- **거래처 상세**: 클릭하면 AI 공용 타임라인(주체·경로·시각·요약·결과), 단계/상태 선택 + 다음 대처 방향 + 변경 메모 저장(`PATCH /v1/platform/sales/accounts/:id`), 타임라인에 기록 추가(`POST …/timeline`). 단계·상태가 실제로 바뀌면 타임라인에 자동 기록.
- **API**: `b2b-aidodo-api` v1.2.0 `/v1/platform/sales/*` (`PLATFORM_ADMIN_KEY`).
- **배포**: `bitcard1-art/kr-ax-cloud` `19656b2`(탭) → `33062b1`(업무번호·단계 열 줄바꿈 방지). `/admin/` 200.
- **브라우저 확인**: 로그인 → 5단계 30/31/0/0/0 · DB 61곳 · 이슈 1곳 표시 → 나우코스 상세에서 지역·타임라인 확인 → 저장(변경 없음) 토스트 → 기록 추가로 타임라인 2건 → 검증 기록은 DB에서 삭제(61건 유지). 스크린샷 `work/admin-screenshots/sales-5stage-pipeline.png` · `sales-5stage-timeline.png`.

## 통합 마이페이지 `/account/` (SSO · Supabase Auth) 구축·배포 (2026-12-11 22:47–23:10 ICT)

- **경로**: https://cloud.aidodo.kr/account/ — 정적 한 장(`account/index.html`, 빌드 없음, CDN 의존 0). 기존 `/`·`/portal/`·`/admin/`은 손대지 않았습니다.
- **계정**: Supabase Auth(vera-market). 프런트가 `POST /auth/v1/signup·token?grant_type=password·recover·resend` 를 직접 호출하고, 화면에 필요한 공개 값(supabaseUrl·publishable 키)은 `GET /v1/account/config` 에서 받아옵니다(실패 시 같은 공개 값이 코드 기본값으로 남아 있음). service_role 키는 브라우저로 가지 않습니다.
- **화면**
  1. **로그인 / 회원가입 / 비밀번호 재설정** 탭. 오류는 Supabase 코드를 한국어·영어 문구로 매핑(자격 증명 오류·미확인 이메일·이미 가입·짧은 비밀번호·잘못된 주소·메일 발송 한도 429). 가입 후 확인 메일 안내 + "확인 메일 다시 받기".
  2. **재설정 링크**: Supabase 메일의 `#access_token=…&type=recovery` 를 읽어 새 비밀번호 폼으로 전환(PKCE `?code=` 도 교환). 확인 메일 링크(`type=signup`)는 세션을 받아 바로 대시보드로.
  3. **내 페이지**: 프로필 카드 + 수정 폼(이름·회사·국가·연락처·선호 언어), **내 접수 내역**(플랫폼 배지 AIDODO / /pro/ / B2B / AX Cloud / AI BPO / Pay · 업종 · 접수일 · 상태 배지), 요약 칩(전체·플랫폼별), **고객사 포털 `/portal/`** + 5개 사이트 바로가기.
- **세션**: `localStorage`(`aidodo.sso.session`)에 access/refresh token, 만료 30초 전 자동 갱신, 401 이면 갱신 후 1회 재시도 → 실패 시 로그인 화면. 로그아웃은 Supabase `/auth/v1/logout` + 로컬 삭제.
- **KO/EN**: 상단 토글로 전체 문구 전환(`data-i18n`, 선택은 `localStorage`). 서버에서 내려주는 값(업종·회사명 등)은 원문 유지.
- **모바일**: 384px(500% 줌) 실측 — 문서 가로 넘침 0, 카드 1열·바로가기 2열·문의 행 wrap·헤더 이메일 숨김.
- **배포**: `bitcard1-art/kr-ax-cloud` `f04098c` → `23988b8` → `5581687` → `195beb5`. `/account/` **200**.
- **브라우저 E2E**: 가입 → 대시보드(프로필 자동 생성) → 테스트 문의 4건 노출·타인 1건 미노출 → 프로필 수정 저장·재조회 → 새로고침 세션 유지 → 로그아웃 → 재설정 링크로 새 비밀번호 → 옛 비밀번호 거부·새 비밀번호 로그인. 테스트 사용자·문의는 전부 삭제(DB 0건). 스크린샷 `work/account-screenshots/`.
- **Supabase 설정 변경 2건**: Site URL `https://cloud.aidodo.kr/account/`, Redirect URLs `https://cloud.aidodo.kr/account/**`·`https://cloud.aidodo.kr/**`. **Confirm email 은 켜짐 유지**(미확인 계정은 로그인 불가 → 이메일만 알면 남의 접수 내역을 보는 일이 없다).

## 4개 사업 통합 관리자 `/admin/` 구축·배포 (2026-12-11 21:51–22:15 ICT)
 `/admin/` 구축·배포 (2026-12-11 21:51–22:15 ICT)

- **경로**: https://cloud.aidodo.kr/admin/ — 정적 한 장(`admin/index.html`, 빌드 없음). 기존 `/`·`/portal/`은 손대지 않았습니다(둘 다 200 유지).
- **인증**: `PLATFORM_ADMIN_KEY` 입력 → `GET /v1/platform/overview` 로 실제 인증을 확인한 뒤 진입. 키는 `sessionStorage`(`krx.admin.key`)에만 두고 로그아웃·탭 종료 시 삭제, 401이면 즉시 로그인 화면으로 돌아갑니다. 입력란은 `type=password`.
- **화면 5개**:
  1. **통합 대시보드** — 전체 문의 총건수 + 업종/소스별 분포 카드, 전체 고객사 수·상태별 분포, 전 고객사 승인 대기/실행/차단 합계, 최근 문의, 최근 TRACE 30건.
  2. **문의 접수** — 상태 칩(new·screening·quoted·won·closed·spam) + 업종/소스 필터 + 건수(50/100/200), 행 클릭 상세(회사·담당·연락·시장·수량·원문·소스·메일 발송 여부), 상태·관리자 메모 저장(`PATCH /v1/platform/inquiries/:id`).
  3. **고객사 · 포털 토큰 · 작업 제어** — 신규 고객사 생성(slug/이름/플랜/지역/통화/상태, PPR 5개 시드), 포털 토큰 발급·재발급(1회 표시 + 복사 + `/portal/` 열기)·회수, 작업 승인/승인 후 실행/반려(사유 필수), PPR 승인선 조회, 고객사 삭제(slug 재입력 확인, cascade).
  4. **TRACE** — 전 고객사 최근 30건 또는 고객사별 30/100/200건, 행 클릭 시 판정 근거 + before/after JSON.
  5. **플랫폼 생태계** — aidodo.kr · b2b.aidodo.kr · cloud.aidodo.kr · bpo.aidodo.kr + `/portal/` + API 상태 바로가기.
- **API 연동**: `overview`, `GET/PATCH inquiries`, `POST/DELETE tenants`, `POST/GET/DELETE tenants/:slug/portal-token`, `GET tenants/:slug/work|ppr|trace`, `POST work/:id/approve|reject`.
- **API 쪽 변경 1건**: 브라우저에서 고객사 삭제(DELETE)를 호출할 수 있도록 CORS `Access-Control-Allow-Methods`에 `DELETE`를 추가했습니다(`b2b-aidodo-api` `f741c51`, preflight 테스트 1건 추가). 배포 후 preflight `204` + `allow-methods: GET, POST, PUT, PATCH, DELETE, OPTIONS` 확인.
- **배포**: `bitcard1-art/kr-ax-cloud` `9e50f74` → … → `f9b0f65`. `/admin/` 200. 390px 확인용 임시 하네스(`admin/_m.html`)는 검증 후 삭제(404 확인).
- **검증(실제 브라우저 E2E)**: 정상 키 로그인 / 오답 키 차단 → 대시보드 → 임시 고객사 `admin-e2e-1156` 생성 → 작업 2건 생성 후 승인(즉시 실행)·반려(사유 없으면 차단) → 포털 토큰 발급(1회 표시) → PPR 조회 → TRACE 8건·상세 확인 → 고객사 삭제(작업 4건·TRACE 8건 cascade) → 최종 DB `inquiries 0 · tenants 0 · trace 0`. 모바일 390px: 대시보드·고객사·TRACE 확인, 문서 가로 넘침 0(390/375).
- **스크린샷**: `work/admin-screenshots/` 01–15.
- **남긴 한계**: `b2b_rfq_inquiries`에 실제 문의가 0건이라 문의 목록·상세는 빈 상태로만 확인했습니다. 상태·메모 저장 경로는 API 계약(`400 no_updatable_fields`, `400 validation_failed`, `404 inquiry_not_found`)으로 확인했고, 실제 행이 들어오면 같은 화면에서 그대로 동작합니다.

## 고객사 포털 `/portal/` 추가 (2026-12-11 21:20–21:45 ICT)

- **경로**: https://cloud.aidodo.kr/portal/ — 정적 한 장(`portal/index.html`), 빌드 없음, 별도 DNS 불필요.
- **로그인**: 운영자가 발급한 테넌트 포털 토큰(`pp_…`). 데모용 가짜 데이터 없음 — 로그인 화면에 "운영자 발급 토큰으로 접속" 안내. 고급 항목에서 API 주소 변경 가능(기본 `https://b2b-aidodo-api.onrender.com`).
- **화면 4개**: ① 대시보드(승인 대기·오늘 처리·Shadow Run·전체 + 승인 대기 최근 건) ② 승인 대기함(상태 칩·업무 필터·검색, 요청/AI 초안/PPR 보류 사유, 원클릭 승인·사유 입력 반려·승인 후 즉시 실행) ③ PPR 승인선(업무 5종, 자동 승인 한도·Shadow Run 토글·금지 행동 편집·사람 승인 필수 표시) ④ TRACE 감사 로그(액션·주체·작업 ID 필터, before/after JSON).
- **KO/EN**: 상단 토글로 전환(문구 전체 번역, 데이터 본문은 원문 유지). 모바일 ≤640px 1열, 390px 가로 넘침 0.
- **팅커**: 토큰은 `sessionStorage`(탭을 닫으면 로그아웃). 401이면 즉시 로그인 화면으로.
- **푸터 링크**: 사이트 푸터에 `고객 포털 ↗`(`navPortal`, 영문 "Customer portal") 추가, `ax-en.js?v=20261211h`.
- **배포**: `bitcard1-art/kr-ax-cloud` `fc3fda7` → `25fdc55` → `380cdf7` → `1a959a6` → `7bcd4d1` → `906832f` → `8f3d666` → `ac64e43` → `c7a6d6c` → `7f49dd1`. 라이브 200 확인.
- **검증**: https://b2b-aidodo-api.onrender.com 의 `/v1/portal` 과 실제 브라우저 E2E — 임시 고객사 `pilot-portal-e2e-142717`으로 로그인 → 승인 → 반려(사유 없음 차단 확인) → PPR 한도 150,000·Shadow Run 켬 저장 → TRACE 10건 확인 → 고객사 삭제(테이블 count 0).
- **스크린샷**: `work/portal-screenshots/` (01 로그인 · 02 대시보드 · 03 승인 상세 · 04 반려 모달 · 05 PPR · 06 TRACE · 07 영문 · 08–09 모바일 390px).

## b2b.aidodo.kr 글로벌 크로스보더 데스크 확장에 맞춘 문구 정합 (2026-12-11 21:10–21:40 ICT)

- b2b.aidodo.kr이 "전 세계 중소기업 대상 글로벌 크로스보더 B2B AI 소싱 데스크(한국 1차 가동)"로 확장된 데 맞춰 `#overseas` 원스톱 밴드와 `llms.txt`를 고쳤다.
- **`#overseas`(index.html)**: osH "…<b>b2b.aidodo.kr</b> 글로벌 크로스보더 B2B AI 소싱 데스크가 협업해 원스톱으로 연결합니다", osLead에 "전 세계 중소기업이 서로 사고파는 국가 간 소싱… 한국 파트너망 1차 가동, 어느 나라 문의든 24시간 영·국문 접수·매칭" 추가, os4 "제휴 포워더 3~5곳(한국 로스터 우선)", os5 "인증·규제 — GCC ECAS 추가", osCta "글로벌 B2B 소싱 데스크 열기", osNote "전 세계 중소기업 대상 · 7대 업종…".
- **`assets/ax-en.js`**: 같은 키의 영문 문구 동시 수정(이중 언어 유지).
- **`llms.txt`**: 핵심 사실의 1호 실증·해외 영업 원스톱 줄과 `## 해외 영업 원스톱 협업 (b2b.aidodo.kr)` 섹션을 글로벌 데스크·커버리지 상태·한국 로스터 우선으로 갱신.
- **배포**: `bitcard1-art/kr-ax-cloud` `f6ee99b`. 라이브 200, `ax-en.js`에 영문 문구, `llms.txt` 200(4,685 bytes) 확인. 390px 임시 iframe 하네스에서 `#overseas` 가로 넘침 0(`scrollWidth` 375) 확인 후 제거.
- 스크린샷: `screenshots/global-open-overseas-ko.png`(데스크톱), `browser/cloud-mobile390-overseas-*.png`(390px).

## 해외 영업 원스톱 협업 연결 — b2b.aidodo.kr (2026-12-11 19:10–19:40 ICT)

- 사용자 지시: "해외 영업은 b2b.aidodo 가 협업하여 원스톱으로 연결". 사내 AX 구축 상품(cloud.aidodo.kr)과 1호 실증 B2B 소싱 데스크(b2b.aidodo.kr)를 양방향으로 연결.
- **`#use`**: 4개 업무 카드 아래에 다크 네이비 **원스톱 밴드**(`.os-band`, 신규 CSS) 추가 — "사내 AX에 더해, 해외 영업은 b2b.aidodo.kr B2B 소싱 데스크가 협업해 원스톱으로 연결합니다" + 5개 범위(바이어 발굴·판별 / 영문 대응 / 수출입 서류 / 포워딩 / 인증) + CTA(`https://b2b.aidodo.kr`) + 7대 업종 안내.
- **`#proof`**: 가동 증빙 아래에 `prOs` callout — "해외 영업은 원스톱으로 연결됩니다 … 같은 3계층, 같은 승인선, 같은 TRACE 기록 위에서".
- **`#packages`**: 각주 아래에 `pkOs` callout — "해외 영업 원스톱 연결은 네 패키지 모두에 함께 붙습니다".
- **푸터**: 링크 목록에 `b2b.aidodo.kr ↗` 추가.
- **KO/EN**: 신규 `data-i18n` 11키(`osKicker`·`osH`·`osLead`·`os1`–`os5`·`osCta`·`osNote`·`prOs`·`pkOs`)를 HTML(한국어) + `assets/ax-en.js`(영문)에 동시 반영. 전 키 대응 확인(HTML 275키 / EN 누락 0).
- **`llms.txt`**: 핵심 사실에 "해외 영업 원스톱" 한 줄, 본문에 `## 해외 영업 원스톱 협업 (b2b.aidodo.kr)` 섹션(범위·업종·원칙) 추가.
- 자산 토큰: `ax.css?v=20261211h`, `ax-en.js?v=20261211e` (브라우저 캐시 회피).
- 딥링크: 원스톱 밴드에 `id="overseas"` → `https://cloud.aidodo.kr/#overseas`로 바로 열립니다.
- 모바일: ≤820px 구간에서 밴드가 1열로 떨어지고 CTA 라벨은 줄바꿈 허용(`white-space:normal`). 390px 확인은 CSS 규칙 검토 + b2b 쪽 동일 패턴 실측.
- 배포: `bitcard1-art/kr-ax-cloud` `e2d3a77` → `ae110de`. 라이브 200, KO/EN 밴드·`#proof`·`#packages` 안내·푸터 `b2b.aidodo.kr ↗`·`llms.txt` 반영 확인.

## 결과

- **라이브**: https://cloud.aidodo.kr/ — HTTP 200, HTTPS 유효 인증서, Enforce HTTPS 켜짐(`http://` → 301 → `https://`)
- **저장소**: `bitcard1-art/kr-ax-cloud` (Public) · GitHub Pages `main` / 루트
- **도메인**: `cloud.aidodo.kr` CNAME → `bitcard1-art.github.io` (사용자가 uhost에 등록) · GitHub Pages Custom domain `cloud.aidodo.kr`
- `bitcard1-art.github.io/kr-ax-cloud/` → 301 → `https://cloud.aidodo.kr/`

## 검증

| 항목 | 결과 |
|---|---|
| `https://cloud.aidodo.kr/` | 200 (KO, `ax.css?v=20261211f`) |
| `http://cloud.aidodo.kr/` | 301 → https |
| `robots.txt` / `sitemap.xml` / `llms.txt` | 200, 도메인 `cloud.aidodo.kr` 기준 |
| `assets/*` (css·js·en·og·사진) | 모두 200 |
| 375px 가로 오버플로 | 없음 (`scrollWidth` 375 = `clientWidth`) |
| KO/EN | 모든 `data-i18n` 키 253개 + placeholder 5개 영어 사전 존재, 전환 시 제목·메타 설명도 영어로 교체 |
| 문의 폼 (실제 제출) | 201, 접수번호 `14708104-49d6-4c4f-a07e-09cfc4867fdf`, Supabase 행 `vertical:"AX Cloud SaaS"`, `category:"파일럿 PoC (4주)"`, `mail.admin:true` → **테스트 행 삭제 완료(테이블 비어 있음)** |

### CORS (API 쪽 변경)

`cloud.aidodo.kr`는 `aidodo.kr`와 다른 오리진이라 기존 허용 목록(2개)으로는 폼 전송이 차단됩니다.
Render 서비스 `srv-dcdn3au7bikc73etuc8g`(`b2b-aidodo-api`)의 `ALLOWED_ORIGINS`를
`https://b2b.aidodo.kr,https://aidodo.kr,https://cloud.aidodo.kr`로 갱신하고 재배포했습니다.
배포 후 `/health` 응답: `corsOrigins: ["https://b2b.aidodo.kr","https://aidodo.kr","https://cloud.aidodo.kr"]`.

## 스크린샷 (`screenshots/`)

1. `01-desktop-1440-ko-hero.png` — KO 히어로
2. `02-desktop-1440-en-hero.png` — EN 히어로
3. `03-desktop-1440-ko-use-by-department.png` — 업무별 적용 4종
4. `04-desktop-1440-ko-first-proof.png` — 1호 자사 실증 표
5. `05-desktop-1440-ko-packages.png` — 도입 패키지 4종 + 각주
6. `06-desktop-1440-ko-guide-faq.png` — 도입 가이드 5단계 + FAQ
7. `07-mobile-390-ko-hero.png` — 모바일 히어로 (390×844)
8. `08-mobile-390-ko-inquiry.png` — 모바일 도입 문의 폼
9. `09-desktop-ko-trust-panc-card.png` — 기반 섹션 + 판크 명함 카드(대표 사진)

## 남긴 것

- `ax.krsys.net` 등 다른 도메인을 쓰려면: DNS CNAME + 저장소 `CNAME` 파일 + Pages Custom domain + API `ALLOWED_ORIGINS` 네 곳을 함께 바꿔야 합니다.
- Google Search Console 등록·사이트맵 제출은 이 작업에서 하지 않았습니다(원하면 `cloud.aidodo.kr` 속성 추가 후 `sitemap.xml` 제출).
- 가격은 rev.3 제안가 그대로 게재했고, 각주에 "도입 범위 확정 전 제안 금액"임을 명시했습니다.

## 참고 (GitHub Pages 화면 상태)

Pages 설정의 커스텀 도메인 배지는 `DNS check is in progress`로 남아 있지만, 실제로는
`https://cloud.aidodo.kr/` 200 + `http://` → 301 → `https://` 로 동작하고 Enforce HTTPS도 켜진 상태입니다
(인증서 발급 완료). 배지 표시는 GitHub 쪽 지연이며, 시간이 지나면 "DNS check successful"로 바뀝니다.

## 2026-12-13 — /admin/ 「전문가 마켓」 관제

- `GET /v1/platform/pro/experts` — 입점 심사 목록(승인 대기·게시 중·일시정지), 카드 요금·활동유형·수취인·신청 경로.
- **[승인 · 마켓 게시] / [일시정지] / [다시 게시]** — pro.aidodo.kr 마켓에 즉시 반영.
- `GET /v1/platform/pro/consultations` — AI 분신 상담 최근 50건, 경과·단위·공급가액·정산 상태(recorded/skipped/failed).
- **[+ 전문가 시드 등록]** — 실제 검증된 전문가를 관리자 키로 바로 게시(수취인 UUID 비우면 정산 생략 경고).

## 2026-12-13 — 영업 5축: AIDODO 8대 카탈로그 32종 · AI 사업성/견적 초안 · 현지 업무시간 발송 게이트 · 승인선 2단계

- **명칭**: ⑤ `영업기회 · 사업성` → **`⑤ 영업기획 · 수주관리`**, `+ 영업기회` → **`+ 신규 수주건`**, 문의 원장의 `영업기회로 등록 →` → `수주건으로 등록 →`. 브랜드·소개·문의 문구의 `4개 사업` → `AIDODO 8대 프로젝트`.
- **표준 상품 카탈로그 패널**: `SALES_CATALOG` 32종(판매 26 · 안정화 후 유료화 6)을 화면에 그대로 — 플랫폼 칩 8개(`aidodo.kr 4 · b2b 8 · bpo 7 · cloud 3 · kamf 4 · pro 3 · showcase 2 · pay 1`)·상품 검색·상태 배지·원가율 가정 표시. 각 행에서 **[AI 초안]**(그 상품으로 자동 초안) / **[이 건에 넣기]**(견적 폼에 단가·과금·원가 가정 채움).
- **영업 구분 선택**: `<optgroup>` 두 개 — `AIDODO 8대 프로젝트` / `KRSYS 엔터프라이즈 · 별도 운영`. 기존 6종은 값·API 그대로 남고 화면에서만 별도 그룹.
- **24시간 AI 백오피스 · 현지 업무시간 발송 게이트**: 영업 탭 상단에 14개국 현지 시각·상태 칩(지금 발송 / 다음 09:00). 수주건 상세에 `대상 국가` 선택과 게이트 배지·현지 시각·다음 창. 접수·점수·초안은 24시간, 외부 발송만 현지 평일 09:00–18:00.
- **AI 사업성·견적 초안 모달**: 상품 체크 → [AI 사업성·견적 초안 생성] → 점수(0~100)·Go/No-Go·5개 근거·위험·다음 행동·품목·경고·승인선을 즉시 표시, [초안 저장]으로 사업성 반영 + 견적 초안 생성. Gemini 402 상태에서도 동작(규칙 기반).
- **승인선 2단계**: 견적 행과 승인 모달에 `판크 명함 AI 1차 승인` / `진짜 이영도 최종 승인 필수` 배지, 매핑된 판크 명함 링크, 사유 태그. 법적·금전 건은 **대표 최종 승인 체크 없이는 발행 버튼이 막힌다**(토스트: 「법적·금전 사유가 있는 건입니다 — 대표 최종 승인 체크가 필요합니다.」).
- **검증(라이브, Playwright)**: `verify_sales8_e2e.py` — 카탈로그 32행·그룹 2개·게이트 칩 14개, UI로 수주건 등록(VN)·초안 저장(76점 Go·300만 원)·판크 승인(approved, owner_by null), 독점·NDA 건 409 잠금 → 대표 승인(owner_required, admin:bitcard1@gmail.com). 1440·390 콘솔 에러 0 · 가로 넘침 0px. 검증 데이터 전부 삭제(수주건 0행). 스크린샷 `screenshots/sales8/`.
- **배포**: kr-ax-cloud `769fa2f` · b2b-aidodo-api v1.16.0.

## 2026-12-13 — 요금·인건비 계산기 · CEO 관제 미리보기 · 엔터프라이즈 10대 업무 영역 · 파일럿 차액 명시

- **#packages 계산기(#calc)**: 월 처리량 500~10,000건(25건 단위) · 비교할 담당자 1~30명 · 1인당 연간 총비용(기본 3,500만 원)을 조절하면 Starter(월 150만 + 1,500건 초과 800원)와 Pro(월 300만 + 4,000건 초과 600원)의 월 비용, **월 3,375건 기준 추천 플랜**, 담당자 인건비 대비 **연간 효율 여력**이 실시간으로 바뀝니다. 확정 전 제안 금액 기준의 잠재 효율 비교이며 실제 견적·현금 절감액과 다르다는 안내와 VAT 별도·세팅비 별도 문구를 함께 표기합니다. KO/EN 동시 대응.
- **#ceo 대표이사(CEO) 데일리 관제 미리보기**: 가동 AI 6 · 오늘 접수 38 · AI 단독 완료 29(76%) · 승인 대기 5 · 지연 업무 2 · 대표 판단 요청 3 — **화면 설계용 예시 수치**임을 배지와 각주로 명시. 경영자 질문 버튼 4개를 누르면 예시 AI 요약이 바뀝니다(aria-pressed 전환).
- **#enterprise 엔터프라이즈 10대 업무 영역**: **현재 파일럿·Starter 즉시 도입 가능** 4개(영업 · 재무/Finance · EDC · 고객센터)와 **Enterprise 확장 범위** 6개(KR OFFICE · HR · TAX · 개발 · 마케팅 · TRACE)로 구분. EDC는 파일럿 설계 모델(가동 실적 아님) 표기 유지.
- **히어로 경영자 배너**: "30명이 일하는 회사가 300명의 경쟁력을 갖추려면 — 업무 하나부터 4주 동안 검증해 보십시오." Lite(29만 원)/Basic(69만 원) 초저가 요금은 게재하지 않았습니다(보류 결정 유지).
- **파일럿 500만 ↔ Starter 세팅비 300만 차액 처리**: Starter 전환 시 **세팅비 전액 면제 + 차액 200만 원 상당을 첫 달~2개월 월 구독료에서 차감**, Pro 전환 시 **세팅비(500만 원대) 전액 차감** — #packages 가격표·파일럿 콜아웃·#guide·FAQ 5·JSON-LD FAQ·문의 콜아웃·llms.txt에 일관 반영(VAT 별도, 도입 범위 확정 전 제안 기준).
- **검증(라이브 Playwright, 1440×900 · 390×844, KO/EN)**: 콘솔 에러 0건, 가로 넘침 0px, `KR AX` 0건, EN 키 누락 0건. 계산기 1,500건→Starter(150만 vs 300만 · 연 여력 1,700만), 4,500건→Pro(390만 vs 330만 · 연 −460만), 3,375건→두 플랜 300만 동일·Pro 추천, 담당자 3명→인건비 10,500만·여력 8,700만. CEO 질문 버튼 클릭 시 답변·aria-pressed 갱신 확인. 스크린샷 `screenshots/enhance-2026-12-13/` + `report.json`.
- **배포**: 커밋 `8d02190`(본 보강) → `80fa7f0`(EN 추천 배지 `Top pick` — 10px 배지에서 `Recommended` 자간이 끊겨 보이는 문제) · GitHub Pages `built` 확인. 자산 캐시 `ax.css`·`ax.js` `?v=20261213c`, `ax-en.js` `?v=20261213d`.

## 2026-12-14 — ⛏️ 24시 데이터 발굴 에이전트 뷰 (`/admin/`)

- 좌측 메뉴 「⛏️ 24시 데이터 발굴 에이전트」(📊 통합 DB 활용 아래). 상태 배지(가동 중 · 12개 워커) · 일시정지/가동 · 「지금 1회 발굴」.
- 요약 카드 8: 총 발굴 / 소상공인 / 중소기업 / 공공기관 / 오늘 / 이메일 / SNS / 의료·헬스케어.
- 병렬 워커 12칸(#01~#12) — 역할(소상공인·중소기업·공공기관), 현재 국가·도시·업종, 적재 수, 최근 저장, 다음 실행. 워커 수 입력·적용(1~24).
- 권역·국가 커버리지 — 12권역 칩 + 국가별 소상공인/중소기업/공공/이메일/SNS/최근 표.
- 발굴 타깃 큐 — 구분·국가·검색 필터, 페이지(892개), 미방문 우선 표시, 타겟 추가·편집(도시·업종)·삭제.
- 발굴 리드 — 구분 칩 · 이메일/SNS 필터 · 검색 · 행마다 CS 샘플 보기 · 영업 5축 등록 · 민원/부서 안내 링크 · SNS 아이콘.
- 최근 실행 로그 20건(워커·트랙·타깃·시도/적재/중복/실패·소요·결과).
- 검증(Playwright, 2026-12-14 12:40 UTC): 1440·390 — API 200, 콘솔 에러 0, 가로 넘침 0, 「지금 1회 발굴」 클릭 → "워커 12개 병렬 실행 — 시도 21 · 적재 17 · 중복 0 · 실패 4", 타겟 편집 모달 열림. 스크린샷 `screenshots/mining/`.

## 2026-12-16 — 🧪 /lab/ 4대 패키지 테스트 공간 + /cs/ · /bpo/ 납품 콘솔 라이브

- **`/lab/` 첫 화면 「🧪 제품별 실증 · 테스트 공간 (4대 패키지)」** (커밋 `a37f04b`): 히어로 바로 아래 4장 카드 — ① 영업 AI `PRD-SALES-01` → `/sales/` ② 콜센터 EDC `PRD-EDC-01` → `bpo.aidodo.kr/edc/` ③ 고객센터 CS `PRD-CS-01` → `/cs/`(신규 배지) ④ AI BPO 관제 `PRD-BPO-01` → `/bpo/`(신규 배지). 카드는 `target="_blank"`(새 창, 허브 유지) · 데스크톱 4열 / 980px 이하 2열 / 420px 이하 2열(172px 폭, 전부 첫 화면 안). 상단 메뉴에 「테스트 공간」(`#testspace`) 추가, KO/EN 토글에 20개 키 추가(누락 0).
- **폰 순서**: `max-width:760px` 에서 `main` 을 flex 로 바꿔 테스트 공간을 `order:-1` — 390×844 에서 **4장 전부 첫 화면**에 들어온다(카드 하단 592px). 데스크톱은 히어로 스토리 다음.
- **`/cs/` 고객센터 CS 콘솔**: `work/kr-ai-cs/web` 를 소스 무수정으로 `vite build --base=/cs/` → `cs/` 배치. API는 `cs/boot.js` 가 `/api/...` 만 `https://api.aidodo.kr/v1/cs-suite` 로 넘긴다(`window.__CS_API_BASE__` → `localStorage[aidodo.cs.apiBase]` → `meta[cs-api-base]` → 기본값, `/sales/` 와 같은 순서). 테넌트는 `?tenant=<slug>` → `localStorage[kr-ai-cs.tenant]`, 없으면 `krsys-demo`. 스위트 `/health` 가 응답하지 않을 때만 상단에 한 줄 안내(응답하면 자동 제거).
- **`/bpo/` AI BPO 관제 콘솔**: `work/kr-ai-bpo/web` → `vite build --base=/bpo/` → `bpo/`, 같은 방식의 `bpo/boot.js`(`https://api.aidodo.kr/v1/bpo-suite`, 테넌트 기본 `krsys-demo`). 빌드 산출물에서 기본 테넌트 문자열 `krsys-bpo` → `krsys-demo` 5곳 치환(로그인 폼 기본값·이메일·placeholder) — 실증 계약 `?tenant=` 기본값과 맞춤.
- **390px 보정(`cs/fixes.css`)**: 시연 로그인 컨테이너가 `display:grid; place-items:center` 라 단일 트랙이 카드 max-content(420px)로 커져 **가로 넘침 46px**. 트랙을 `minmax(0,1fr)` 로 고정해 카드 358px·넘침 0px(셀렉트 값은 antd 말줄임). 원본 소스는 그대로.
- **`/widget.js`**: CS 위젯 탭 「실제 위젯 열기」용 임베드 사본(기본 API `https://api.aidodo.kr`, 전체 페이지 링크 `/cs/`).
- **검증(로컬, API 목)**: `qa_consoles.py` — `/lab/`·`/cs/`·`/bpo/` 1440·390 콘솔 에러 0 · pageerror 0 · 가로 넘침 0px, 카드 4장 href/target 일치, 요청이 `…/v1/cs-suite/api/v1/cs/meta`, `…/v1/bpo-suite/api/v1/bpo/auth/me?tenant=krsys-demo` 로 나가는지 확인.
- **검증(라이브 E2E, 백엔드 배포 후)**: `qa_live_e2e.py` — `cs-suite` v1.0.0(`/v1/cs-suite`, 테넌트 `krsys`·`demo-clinic`·별칭 `krsys-demo`)·`bpo-suite` v1.0.0(`/v1/bpo-suite`, 기본 `krsys-bpo`·별칭 `krsys-demo`). CS: 시연 로그인 → 셸, 6개 화면(대시보드·인박스·PPR 승인·위젯·테넌트·보안) 실데이터(접수 11 · 자동 안내율 45.5% · 첫 응답 9.6분 · 승인 대기 3), 1440·390 넘침 0 · 에러 0. BPO: 9개 화면(관제·프로젝트·배정·정산·PPR·KAMF 매장·KAMF 고객·감사·테넌트) 실데이터(프로젝트 6 · AI 배정 67% · 이번 달 정산 12,240원 · 매장 5 · 감사 12행), 넘침 0 · 에러 0. 두 콘솔 모두 백엔드 상태 안내는 자동으로 사라짐.
- **참고**: `bpo-suite` 는 `principalFallback: true` 라 세션 없이도 관제 화면이 바로 열린다(로그인 화면 생략). 꺼지면 `/bpo/` 시연 로그인이 그대로 쓰인다(테넌트 기본 `krsys-demo` → 별칭 `krsys-bpo`).
- **스크린샷**: `screenshots/consoles/live/`(정적), `screenshots/consoles/e2e/`(실연동 1440·390 전 화면), `screenshots/consoles/mock/`(라우팅 하네스). 전달본 `downloads/lab-hub-390.png` · `downloads/cloud-cs-390.png` · `downloads/cloud-bpo-390.png`.

## 2026-12-16 — 📱 /apps/ AIDODO 앱 다운로드 센터 (지인에게 링크 하나로 APK 설치)

- **`/apps/`** (커밋 `9aa736d`, 390px 보정 `88b26b2`): 지인에게 주소 하나만 보내면 바로 설치되는 다운로드 센터. 앱 3종 — **KAMF v1.0.7**(12,734,521B) · **PRO v1.0.7**(22,890,435B) · **Showcase v1.0.6**(8,175,875B). APK는 `apps/` 폴더에 원본 그대로 두고 GitHub Pages가 `application/vnd.android.package-archive` 로 서빙.
- **앱마다 두 버튼**: [⬇ 안드로이드 APK 다운로드] = `href="/apps/aidodo-*.apk"` + `download` 속성(직접 링크) / [🌐 웹(PWA)으로 바로 열기] = `kamf.aidodo.kr` · `pro.aidodo.kr` · `showcase.aidodo.kr`. 카드에 버전·용량·업데이트 날짜, 안드로이드 “출처를 알 수 없는 앱 허용” 안내 1줄(🛡️).
- **지인에게 보내기**: 페이지 링크·앱별 설치 링크를 복사. 모바일은 `navigator.share`(카톡·문자 공유 시트) → 실패/미지원이면 클립보드 복사 → 토스트(“링크를 복사했습니다 — 카톡·문자에 붙여 넣으세요”). 설치 막힐 때 안내 3종(안드로이드·아이폰 홈 화면 추가·PC에서 링크 전달).
- **`/lab/` 연결**: 상단 메뉴 「앱 다운로드」(`/apps/`) + 테스트 공간 카드 아래 「📱 지인에게 보낼 앱 설치 링크 — AIDODO 앱 다운로드 센터」 버튼(KO/EN).
- **검증(라이브)**: `qa_apps.py` — `/apps/` 1440·390 넘침 0 · 콘솔 에러 0 · 카드 3장의 APK href/`download`/웹 URL 일치 · 공유 토스트 정상. APK **HEAD 200** + `content-length`가 로컬 파일과 바이트 단위 일치(KAMF 12,734,521 / PRO 22,890,435 / Showcase 8,175,875). `qa_apps_link.py` — `/lab/` 메뉴·버튼 클릭 → `/apps/` 이동, 첫 APK 클릭 → 실제 다운로드(파일명 `aidodo-kamf-v1.0.7.apk`, 12,734,521B).
- **390 보정**: 테스트 공간 아래 앱 버튼이 390px에서 59px 넘치던 문제 → `max-width:100%`·줄바꿈 허용·420px 이하 전폭 버튼. `/lab/` 1440·390 넘침 0 재확인.
- **스크린샷**: `downloads/cloud-apps-390.png`(전달본) · `screenshots/consoles/apps/`·`apps-live/`.

## 2026-12-16 — 🧾 견적 상세 발송 문서 · 금액 병기 통일 · 좌측 메뉴 정리 (영업·CS)

- **영업 콘솔 `/sales/`** (커밋 `f2cd960` · 백엔드 `b2b-aidodo-api` `76f8bde`·`2fcaffa`)
  - **견적·제안 상세 「발송 문서」**: 영업기회 상세에만 있던 「발송 문서」 블록을 견적 상세에도 붙였다. 근거는 `salesSuite` 견적 상세 응답의 `csLink`(접수번호·`runId`) — `sales_cs_links`를 견적 → 영업기회 순으로 찾는다. 목록은 `/api/v1/sales/orchestrate/runs/{runId}/documents`, 내려받기는 인증 헤더로 `.hwpx` 를 받아 저장(영업기회 상세와 같은 방식). 보관 시각·`ORCH-…`·`CS-…` 를 함께 표시.
  - **금액 표기 통일(VAT 10%)**: 견적 표·상세·승인함은 `26,975,000원 (VAT 포함 29,672,500원)`, 영업 홈·파이프라인·영업기회는 `29,672,500원 (공급가 26,975,000원)`. 칸 이름도 「최종 금액 (공급가 · VAT 포함)」·「예상 금액 (VAT 포함)」로 바꿔 같은 숫자를 다르게 읽지 않게 했다(`formatKrwWithVat` · `formatKrwFromTotal`).
  - **좌측 메뉴 그룹화**: 현황(영업 홈·에이전트 자동흐름) / 영업 관리(거래처·유지보수·견적·원가·영업지원·영업기회·수주·영업기획·KPI) / 파이프라인 · 결재(리드·영업기회·견적·제안·승인함 (PPR)·KR-OFFICE 연동·감사로그). `1축·2축…` 접두어는 서버 라벨과 화면 제목에서 모두 제거(화면에서도 한 번 더 정규화 — 구 응답이 와도 숫자가 붙지 않는다).
  - **PPR 결재선 실제 담당자**: 주정오 팀장 → 하성일 부장 → 이동수 본부장(전략영업본부) 3단계. 승인함(표·상세 진행)·견적 상세·KR-OFFICE 연동에 같은 모양(`components/ppr.tsx`)으로 붙고, 단계(role·tier) 표기도 `이동수 본부장(전략영업본부)`·`최종 승인(의장 전결)` 처럼 이름으로 읽힌다. 금액·할인 한도는 콘솔 정책값(`meta.approvalThresholds` — 본부장 5,000만원·5%, 의장 2억원·15%)만 쓰고 사람별 한도는 만들지 않았다.
- **CS 콘솔 `/cs/`** (같은 커밋 · 백엔드 `csSuite` `CS_MENUS`)
  - 메뉴: 고객센터 대시보드 / **상담 업무**(접수 · 상담 처리 · AI 응대 체험) / 예외 승인(PPR)(승인 대기·승인 이력) / **연동 · 설정**(홈페이지 위젯 · 설치 · 기업(테넌트) 관리) / **보안 · 기록**(개인정보 마스킹 · 감사 로그).
  - 항목마다 `route` 를 두어 한 그룹의 두 항목이 서로 다른 화면을 연다 — 접수 목록 오른쪽에 겹쳐 있던 「AI 상담 테스트」 패널은 별도 화면 `#/chat`(「AI 응대 체험」)으로 옮겨 접수 상세를 한 폭으로 넓혔다(`.inbox-single`).
- **검증(라이브, Playwright)**: `/krsys/sales` — 메뉴 그룹 3개·항목 13개(`1축` 없음), `Q-20261216-0001` 상세에서 「발송 문서」 + 견적서 `KR26-1216-01`·사업추진계획서 `PL-26-1216-01` 버튼, 실제 내려받기 10,727B `.hwpx`, `26,975,000원 (VAT 포함 29,672,500원)`, PPR 3단계. 승인함(전체) 3행 — 금액 병기·`본부장(이동수) 승인`·상세 진행 `1. 이동수 본부장(전략영업본부)`. 1440·390 페이지 에러 0, 10개 화면 가로 넘침 0px. `/krsys/cs` — 메뉴 그룹 4개·항목 9개, 접수 화면에 AI 상담 패널 없음, `#/chat` 정상, 390 넘침 0.
- **스크린샷**: `downloads/sales-quote-detail-docs.png` · `downloads/cs-menu-clean.png`

## 2026-12-16 — 📱 KAMF v1.0.9 — 라이브 URL 방식 전환(웹 실시간 연동 · 오프라인 폴백)

- **다운로드 센터 `/apps/`** (커밋 `e68be93`): KAMF 카드 **v1.0.9** · 11.4MB · 「실시간 웹 연동」 배지. 업데이트 내역에 **「웹과 실시간 연동되는 라이브 URL 방식으로 전환 — 앞으로 앱 재빌드 없이 최신 기능 즉시 반영」** · 오프라인 안내 화면 · 현위치/외부링크 유지 명시. APK 링크 `/apps/aidodo-kamf-v1.0.9.apk` · 공유 버튼 갱신. 설치 안내에 KAMF 는 v1.0.9부터 재설치 없이 최신 웹 반영(PRO·Showcase 는 번들 방식 유지)을 추가.
- **APK**: `apps/aidodo-kamf-v1.0.9.apk` **11,926,158B** · SHA-256 `9ce77f157deb632cc24f429b20da82af76d3795b024ad0190b7b9c158bed4d46` (Actions run `49727425697` · `versionCode=9` · `versionName=1.0.9` · `webCommit 9867ef1`). APK 내 `assets/capacitor.config.json` = `server.url https://kamf.aidodo.kr` · `errorPath offline.html` · `assets/public/offline.html`. v1.0.8·v1.0.7 APK 파일은 롤백용으로 유지(링크 내림).
- **구조**: 앱 첫 문서를 `https://kamf.aidodo.kr` 에서 실시간 로드(Capacitor live URL). 첫 로드 실패 시 앱에 내장된 `offline.html`(다시 시도·자동 재연결). 라이브 사이트에 `assets/native-bridge.js`(9867ef1)를 둬네이티브 셸 동작(상태바·키보드·뒤로가기·외부링크 Custom Tab·푸시) 유지.
- **검증(라이브)**: `/apps/` 200 · 1440·390 넘침 0 · 콘솔 에러 0 · 카드 v1.0.9 · APK href/download · 공유 data-share-app 일치. APK HEAD 200 + 내려받아 SHA-256 일치. 라이브 사이트 네이티브 시뮬레이션(Playwright)에서 bridge 동작·GPS 호출 1회·외부링크 Custom Tab 호출·에러 0, `offline.html` 오프라인 메시지→연결 복구 자동 이동 확인.
- **스크린샷**: `downloads/cloud-apps-v109.png`(1440) · `downloads/cloud-apps-v109-390.png`(390) · `screenshots/consoles/apps-v109/`.
