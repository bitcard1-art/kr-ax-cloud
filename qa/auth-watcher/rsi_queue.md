# ♻️ 검수미 v2.0 — RSI 자기 치유 처방 큐

- 생성: 2026-12-21 19:31:38 +0700 · 실행 2026-12-21 19:28 +0700 · 검사 엔진 v2.0.0
- 총 9건 · **A등급 자가 치유 9건** · B등급 의장 승인 대기 0건 (FAIL 0 / WARN 9)

- 정책: A = 순수 UI·CSS·정적·i18n(즉시 자동 수정 → 재실행 PASS 확인 → 재발 방지 스펙 편입) · B = 결제·과금·법률·권한/인증·관리자·DB·삭제·외부발송(절대 임의 수정 금지)

## A등급 — 자가 치유 대상 (Low-Risk)

- **[aidodo · guest · 1440]** `lang:en` (i18n-번역누락, WARN) — en 언어 전환·한글 잔존 — 한글 잔존 4자(경미): 에이아이×1
  - 원인 추정: `work/aidodo-deploy` index.html · 재검증: `python3 work/kr-ax-cloud/scripts/qa-auth-watcher.py --sites aidodo --states guest --viewports 1440`
- **[aidodo · guest · 1440]** `lang:ja` (i18n-번역누락, WARN) — ja 언어 전환·한글 잔존 — 한글 잔존 4자(경미): 에이아이×1
  - 원인 추정: `work/aidodo-deploy` index.html · 재검증: `python3 work/kr-ax-cloud/scripts/qa-auth-watcher.py --sites aidodo --states guest --viewports 1440`
- **[aidodo · guest · 1440]** `lang:vi` (i18n-번역누락, WARN) — vi 언어 전환·한글 잔존 — 한글 잔존 4자(경미): 에이아이×1
  - 원인 추정: `work/aidodo-deploy` index.html · 재검증: `python3 work/kr-ax-cloud/scripts/qa-auth-watcher.py --sites aidodo --states guest --viewports 1440`
- **[aidodo · guest · 1440]** `lang:zh` (i18n-번역누락, WARN) — zh 언어 전환·한글 잔존 — 한글 잔존 4자(경미): 에이아이×1
  - 원인 추정: `work/aidodo-deploy` index.html · 재검증: `python3 work/kr-ax-cloud/scripts/qa-auth-watcher.py --sites aidodo --states guest --viewports 1440`
- **[axc · guest · 1440]** `lang:en` (i18n-번역누락, WARN) — en 언어 전환·한글 잔존 — 한글 잔존 3자(경미): 페이지×1
  - 원인 추정: `work/axc-aidodo` index.html · 재검증: `python3 work/kr-ax-cloud/scripts/qa-auth-watcher.py --sites axc --states guest --viewports 1440`
- **[showcase · guest · 1440]** `lang:en` (i18n-번역누락, WARN) — en 언어 전환·한글 잔존 — 한글 잔존 14자(경미): 하루×1, 한×1, 줄×1, 메모로×1, 남기는×1
  - 원인 추정: `work/showcase-aidodo` index.html · 재검증: `python3 work/kr-ax-cloud/scripts/qa-auth-watcher.py --sites showcase --states guest --viewports 1440`
- **[showcase · guest · 1440]** `lang:ja` (i18n-번역누락, WARN) — ja 언어 전환·한글 잔존 — 한글 잔존 14자(경미): 하루×1, 한×1, 줄×1, 메모로×1, 남기는×1
  - 원인 추정: `work/showcase-aidodo` index.html · 재검증: `python3 work/kr-ax-cloud/scripts/qa-auth-watcher.py --sites showcase --states guest --viewports 1440`
- **[showcase · guest · 1440]** `lang:vi` (i18n-번역누락, WARN) — vi 언어 전환·한글 잔존 — 한글 잔존 14자(경미): 하루×1, 한×1, 줄×1, 메모로×1, 남기는×1
  - 원인 추정: `work/showcase-aidodo` index.html · 재검증: `python3 work/kr-ax-cloud/scripts/qa-auth-watcher.py --sites showcase --states guest --viewports 1440`
- **[showcase · guest · 1440]** `lang:zh` (i18n-번역누락, WARN) — zh 언어 전환·한글 잔존 — 한글 잔존 14자(경미): 하루×1, 한×1, 줄×1, 메모로×1, 남기는×1
  - 원인 추정: `work/showcase-aidodo` index.html · 재검증: `python3 work/kr-ax-cloud/scripts/qa-auth-watcher.py --sites showcase --states guest --viewports 1440`

## B등급 — 의장 승인 대기 (High-Risk)

- 없음
