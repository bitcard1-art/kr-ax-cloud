# KR AX Cloud — 공식 홈페이지 (cloud.aidodo.kr)

케이알시스(KRSYS Inc.)의 중소기업용 클라우드 AX SaaS **KR AX Cloud** 공식 홈페이지입니다.
정적 사이트(GitHub Pages)로, 빌드 과정 없이 이 폴더의 파일이 그대로 배포됩니다.

## 구성

| 경로 | 내용 |
|---|---|
| `index.html` | 홈 (한국어가 원문, `assets/ax-en.js`의 사전으로 KO/EN 토글) |
| `assets/ax.css` | 스타일 (다크 네이비 · 골드 · 화이트) |
| `assets/ax.js` | 언어 토글, 스크롤 리빌, 도입 문의 폼 전송 |
| `assets/ax-en.js` | 영어 문구 사전 (`window.AX_EN`) |
| `assets/og-ax.jpg` | OG/Twitter 카드 (1200×630) |
| `robots.txt` · `sitemap.xml` · `llms.txt` | 검색·AI 크롤러용 |
| `CNAME` | `cloud.aidodo.kr` (GitHub Pages 커스텀 도메인) |
| `make_og.py` | OG 이미지 생성 스크립트 (배포 대상 아님) |

## 문의 폼

`index.html`의 폼은 `assets/ax.js`에서 다음 엔드포인트로 JSON을 전송합니다.

- `POST https://b2b-aidodo-api.onrender.com/api/rfq`
- `vertical: "KR AX Cloud SaaS"` (고정값) · `source: location.href` · `role: "SMB"` · `lang: ko|en`
- 필수: `company`, `email` / 허니팟: `company_url` (채워지면 서버가 조용히 버림)
- 응답 201이면 접수번호(`id`)를 화면에 표시하고, 4xx/네트워크 오류는 `bitcard1@gmail.com` 안내로 대체

**CORS**: 이 API는 `ALLOWED_ORIGINS`에 들어 있는 오리진만 허용합니다.
`https://cloud.aidodo.kr`가 Render 환경변수에 등록되어 있어야 브라우저 폼 전송이 동작합니다.
`assets/ax.js`의 `window.KRAX_ENDPOINT`를 페이지에서 먼저 선언하면 다른 엔드포인트로 바꿀 수 있습니다.

## 배포

```bash
git add -A && git commit -m "..." && git push origin main
```

GitHub Pages 설정: `main` 브랜치 `/` 루트 → 커스텀 도메인 `cloud.aidodo.kr` → Enforce HTTPS.
DNS(uhost)에는 `cloud` → `bitcard1-art.github.io` CNAME 레코드가 필요합니다.

## 실증 표기 원칙

가동 중인 자사 시스템(`b2b.aidodo.kr`, IT·영업 AX, 재무·경리 AX)과 설계 단계 모델(EDC 콜센터 정형 OB AX)을
화면에서 구분해 표기합니다. 확인되지 않은 고객사 실적·수치는 게재하지 않습니다.
