# KR AX Cloud 공식 홈페이지 — 구축·배포 기록 (2026-12-11)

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
| 문의 폼 (실제 제출) | 201, 접수번호 `14708104-49d6-4c4f-a07e-09cfc4867fdf`, Supabase 행 `vertical:"KR AX Cloud SaaS"`, `category:"파일럿 PoC (4주)"`, `mail.admin:true` → **테스트 행 삭제 완료(테이블 비어 있음)** |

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
