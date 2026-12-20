# ♻️ 검수미 v2.0 — RSI 자기 치유 처방 큐

- 생성: 2026-12-21 05:23:12 +0700 · 실행 2026-12-21 05:20 +0700 · 검사 엔진 v2.0.0
- 총 9건 · **A등급 자가 치유 6건** · B등급 의장 승인 대기 3건 (FAIL 0 / WARN 9)

- 정책: A = 순수 UI·CSS·정적·i18n(즉시 자동 수정 → 재실행 PASS 확인 → 재발 방지 스펙 편입) · B = 결제·과금·법률·권한/인증·관리자·DB·삭제·외부발송(절대 임의 수정 금지)

## A등급 — 자가 치유 대상 (Low-Risk)

- **[axc · guest · 1440]** `lang:en` (i18n-번역누락, WARN) — en 언어 전환·한글 잔존 — 한글 잔존 3자(경미): 페이지×1
  - 원인 추정: `work/axc-aidodo` index.html · 재검증: `python3 work/kr-ax-cloud/scripts/qa-auth-watcher.py --sites axc --states guest --viewports 1440`
- **[kamf · guest · 1440]** `lang:zh` (i18n-번역누락, WARN) — zh 언어 전환·한글 잔존 — 한글 잔존 6자(경미): 오피스×1, 퍼블릭×1
  - 원인 추정: `work/kamf-aidodo` index.html, index.html · 재검증: `python3 work/kr-ax-cloud/scripts/qa-auth-watcher.py --sites kamf --states guest --viewports 1440`
- **[showcase · guest · 1440]** `lang:en` (i18n-번역누락, WARN) — en 언어 전환·한글 잔존 — 한글 잔존 14자(경미): 하루×1, 한×1, 줄×1, 메모로×1, 남기는×1
  - 원인 추정: `work/showcase-aidodo` index.html · 재검증: `python3 work/kr-ax-cloud/scripts/qa-auth-watcher.py --sites showcase --states guest --viewports 1440`
- **[showcase · guest · 1440]** `lang:ja` (i18n-번역누락, WARN) — ja 언어 전환·한글 잔존 — 한글 잔존 14자(경미): 하루×1, 한×1, 줄×1, 메모로×1, 남기는×1
  - 원인 추정: `work/showcase-aidodo` index.html · 재검증: `python3 work/kr-ax-cloud/scripts/qa-auth-watcher.py --sites showcase --states guest --viewports 1440`
- **[showcase · guest · 1440]** `lang:vi` (i18n-번역누락, WARN) — vi 언어 전환·한글 잔존 — 한글 잔존 14자(경미): 하루×1, 한×1, 줄×1, 메모로×1, 남기는×1
  - 원인 추정: `work/showcase-aidodo` index.html · 재검증: `python3 work/kr-ax-cloud/scripts/qa-auth-watcher.py --sites showcase --states guest --viewports 1440`
- **[showcase · guest · 1440]** `lang:zh` (i18n-번역누락, WARN) — zh 언어 전환·한글 잔존 — 한글 잔존 14자(경미): 하루×1, 한×1, 줄×1, 메모로×1, 남기는×1
  - 원인 추정: `work/showcase-aidodo` index.html · 재검증: `python3 work/kr-ax-cloud/scripts/qa-auth-watcher.py --sites showcase --states guest --viewports 1440`

## B등급 — 의장 승인 대기 (High-Risk)

- **[cs · owner · 1440]** `cs:spec#widget_gap` (기능·연동·권한, WARN) — CS 도리 고객센터 통합회원 위젯(#aidodoAccount) 미탑재 — 정적 링크·API 세션만(주의) — 누락/비노출: #aidodoAccount(dom=0)
  - 원인 추정: `work/cs-aidodo` index.html · selector `#aidodoAccount` · 재검증: `python3 work/kr-ax-cloud/scripts/qa-auth-watcher.py --sites cs --states owner --viewports 1440`
- **[trade · guest · 1440]** `trade:spec#cs_widget` (기능·연동·권한, WARN) — Trade 글로벌 AI 무역장터 CS 상담 AI 위젯(cs.aidodo.kr/widget.js) 탑재 — cs 위젯 host=False script=False
  - 원인 추정: `work/trade-aidodo` index.html · 재검증: `python3 work/kr-ax-cloud/scripts/qa-auth-watcher.py --sites trade --states guest --viewports 1440`
- **[trade · owner · 1440]** `trade:spec#widget_gap` (기능·연동·권한, WARN) — Trade 글로벌 AI 무역장터 통합회원 위젯(#aidodoAccount) 미탑재 — 정적 링크·API 세션만(주의) — 누락/비노출: #aidodoAccount(dom=0)
  - 원인 추정: `work/trade-aidodo` index.html · selector `#aidodoAccount` · 재검증: `python3 work/kr-ax-cloud/scripts/qa-auth-watcher.py --sites trade --states owner --viewports 1440`
