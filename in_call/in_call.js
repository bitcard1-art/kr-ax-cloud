/* cloud.aidodo.kr/in_call — AI 인바운드 콜센터 운영 콘솔
 * 수신 전담: 시민·고객·지자체 민원, 장애·AS 접수, 상하수도 ARS 인바운드.
 * 참고 오픈소스 인바운드 패턴:
 *   - livekit/agents : TriageAgent + 공유 CallState 라우팅, WarmTransferTask(warm transfer), RAG(on_user_turn_completed)
 *   - pipecat-ai/pipecat : InterruptionFrame(barge-in) — 고객이 끼어들면 AI 발화 즉시 중단·재생된 문장까지만 커밋
 * 시연 데이터(가상). 실제 발신·과금 없음.
 */
(function () {
  'use strict';

  /* ───────────────────────── 공통 유틸 ───────────────────────── */
  var $ = function (id) { return document.getElementById(id); };
  function esc(s) {
    return String(s == null ? '' : s).replace(/[&<>"']/g, function (c) {
      return { '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' }[c];
    });
  }
  function pad2(n) { return String(n).padStart(2, '0'); }
  function fmtDur(sec) {
    sec = Math.max(0, Math.round(Number(sec) || 0));
    var m = Math.floor(sec / 60), s = sec % 60;
    return m + ':' + pad2(s);
  }
  function nowTime() {
    var d = new Date();
    return pad2(d.getHours()) + ':' + pad2(d.getMinutes()) + ':' + pad2(d.getSeconds());
  }

  /* ───────────────────────── 테넌트 ───────────────────────── */
  var TENANT_KEY = 'aidodo.in_call.tenant';
  var TENANTS = {
    krsys: '주식회사 케이알시스',
    'krsys-demo': '주식회사 케이알시스 (시연)',
    'demo-clinic': '데모 클리닉',
  };
  var urlParams = new URLSearchParams(location.search);
  var tenant = (urlParams.get('tenant') || '').trim();
  if (!tenant) {
    try { tenant = localStorage.getItem(TENANT_KEY) || ''; } catch (e) { tenant = ''; }
  }
  if (!tenant) tenant = 'krsys';
  try { localStorage.setItem(TENANT_KEY, tenant); } catch (e) {}

  function tenantLabel(slug) { return TENANTS[slug] || slug; }
  function renderTenant() {
    var sel = $('tenantSelect');
    var opts = Object.keys(TENANTS);
    if (opts.indexOf(tenant) < 0) opts.push(tenant);
    sel.innerHTML = opts.map(function (slug) {
      return '<option value="' + esc(slug) + '"' + (slug === tenant ? ' selected' : '') + '>' +
        esc(slug) + (TENANTS[slug] ? ' · ' + esc(TENANTS[slug]) : '') + '</option>';
    }).join('');
    $('tenantCrumb').textContent = '테넌트 ' + tenant + ' · ' + tenantLabel(tenant);
    $('kpiBasis').textContent = '오늘 2026-12-16 수신 기준 · 테넌트 ' + tenant + ' · 시연 데이터(가상 시민·기관)';
  }
  $('tenantSelect').addEventListener('change', function (e) {
    tenant = e.target.value;
    try { localStorage.setItem(TENANT_KEY, tenant); } catch (err) {}
    var u = new URL(location.href);
    u.searchParams.set('tenant', tenant);
    history.replaceState(null, '', u.toString());
    renderTenant();
  });

  /* ───────────────────────── 상담 결과 메타 ───────────────────────── */
  var RESULT_META = {
    FCR: { label: 'AI 자동 해결', cls: 'ok' },
    TRANSFER: { label: '담당자 이관', cls: 'blue' },
    PPR: { label: 'PPR 예외 이관', cls: 'warn' },
    TICKET: { label: 'CS·영업 티켓 연계', cls: 'gold' },
    CALLBACK: { label: '콜백 예약', cls: 'info' },
    NOANSWER: { label: '부재중', cls: 'muted' },
  };
  function resultBadge(result) {
    var m = RESULT_META[result] || { label: result, cls: 'muted' };
    return '<span class="badge ' + m.cls + '">' + esc(m.label) + '</span>';
  }

  var SOURCES = [
    '웹 AI 음성 통화',
    '지자체 상하수도 ARS',
    '지자체 민원 콜센터',
    '대표번호 1544-7668',
    '홈페이지 콜백',
    'KAMF 매장 대표번호',
  ];

  /* ───────────────────────── 지식베이스 ───────────────────────── */
  var RAG_PACKS = [
    {
      name: '상하수도 요금·감면 안내',
      meta: '지자체 ARS 지식팩 · 42문서 · 갱신 12-15',
      q: '상하수도 요금 카드 자동이체는 어떻게 신청하나요?',
      a: '시청 홈페이지 > 상하수도 > 요금납부 > 자동이체 신청 (카드·계좌 모두 가능). 링크 문자 발송으로 해결.',
      tags: ['요금 조회', '자동이체', '감면', '분할납부'],
    },
    {
      name: '무인수납기 장애 대응 매뉴얼',
      meta: '장애접수 AI 지식팩 · 36문서 · 갱신 12-16',
      q: '무인수납기 화면에 E-401 오류가 떠요.',
      a: 'E-401 카드리더 통신 오류 — 전원 재부팅 → 리더기 케이블 재장착 → 지속 시 기술지원 2선 이관·기사 방문.',
      tags: ['E-401', '카드리더', '영수증', '원격 조치'],
    },
    {
      name: 'KR-OFFICE 장애·계정 FAQ',
      meta: '고객센터 지식팩 · 58문서 · 갱신 12-14',
      q: '메일이 안 와요. 비밀번호를 잊었어요.',
      a: 'IMAP·POP 설정 안내, 비밀번호 재설정 링크 문자 발송. 계정 잠김은 본인 확인 후 해제.',
      tags: ['로그인', '메일', '비밀번호', '2차 인증'],
    },
    {
      name: 'KAMF 매장·예약 안내',
      meta: '매장 AI 지식팩 · 24문서 · 갱신 12-13',
      q: '오늘 저녁 7시 강남본점 예약 가능한가요?',
      a: '강남본점 영업 10:00~22:00 · 전화·카카오톡 예약 · 당일 예약 가능 여부 실시간 확인.',
      tags: ['예약', '영업시간', '주차', '매장 위치'],
    },
    {
      name: '도입·견적 패키지 가격표',
      meta: 'CS·영업 연계 지식팩 · 19문서 · 갱신 12-15',
      q: '지방세 무인수납기 4대 견적을 받고 싶어요.',
      a: '무인수납기 4대 패키지(설치·유지보수 포함) — 기관 환경 확인 후 CS·영업 5축 티켓으로 견적 초안 생성.',
      tags: ['4대 패키지', '설치', '유지보수', '원가표'],
    },
    {
      name: '계약·해지·환불 정책',
      meta: '고객센터 지식팩 · 15문서 · 갱신 12-12',
      q: '결제 20일 뒤인데 구독 환불이 되나요?',
      a: '결제 후 14일 이내 미사용 전액 환불, 이후 사용 기간 비례 환불 — 금액 조건은 담당자 승인(PPR) 필요.',
      tags: ['환불', '해지', '약정', 'PPR 승인'],
    },
  ];

  function renderRag() {
    $('ragGrid').innerHTML = RAG_PACKS.map(function (p) {
      return '<article class="rag-card">' +
        '<h3>' + esc(p.name) + '</h3>' +
        '<p class="rag-meta">' + esc(p.meta) + '</p>' +
        '<div class="rag-qa"><b>자주 묻는 말</b>' + esc(p.q) + '</div>' +
        '<div class="rag-qa"><b>지식팩 근거 답변</b>' + esc(p.a) + '</div>' +
        '<div class="rag-tags">' + p.tags.map(function (t) { return '<span>' + esc(t) + '</span>'; }).join('') + '</div>' +
        '</article>';
    }).join('');
  }

  /* ───────────────────────── 의도 분류기 (IVR 라우터) ───────────────────────── */
  var INTENT_RULES = [
    { intent: '환불·클레임', re: /환불|해지|클레임|불만|보상|중복\s*청구|취소\s*(요청|해)/, route: 'PPR 예외 이관 · 담당자 승인 대기', rule: '금액·약관 조건 검토 필요 → PPR 승인 대기' },
    { intent: '도입·견적 문의', re: /견적|도입|구매|납품|가격표|패키지|상담\s*요청|미팅|계약\s*문의/, route: 'CS·영업 5축 티켓 자동 연계', rule: 'CS 접수 + 영업 콘솔(/sales/) 견적 초안 생성' },
    { intent: '담당자 직통', re: /담당자|직통|세금계산서|연결해|사람\s*연결|내선/, route: '부서 직통 라우팅 (경리·총무·기술지원)', rule: '사람 연결 요청 → 부서 직통 + 요약 브리핑' },
    { intent: '상하수도 요금 문의', re: /요금|상수도|하수도|수돗물|고지서|납부|감면|자동이체|가상계좌|단수/, route: '지자체 ARS AI 에이전트', rule: '지식베이스 «상하수도 요금·감면 안내»로 자동 해결' },
    { intent: '지자체 민원 접수', re: /누수|민원|신고|불편|소음|도로|침수|공사|불법|주정차|물이\s*새|새는|계량기/, route: '지자체 민원 AI · 긴급 시 PPR 예외 이관', rule: '긴급도 판정 → 긴급·감면은 PPR 승인 대기' },
    { intent: 'KAMF 매장 문의', re: /매장|예약|영업시간|주차|메뉴|주소|위치/, route: 'KAMF 매장 AI 에이전트', rule: '매장 지식팩으로 예약·이용 안내' },
    { intent: '장애·AS 접수', re: /장애|고장|오류|에러|안\s*됨|안되|멈춤|영수증|리더기|무인수납기|키오스크|단말|로그인|메일|비밀번호/, route: '장애접수 AI 에이전트 → 실패 시 상담원 연결', rule: '원격 1차 조치 → 실패 시 기술지원 2선 이관 + AS 티켓' },
  ];

  function classifyIntent(text) {
    var t = String(text || '').trim();
    if (!t) {
      return { intent: '장애·AS 접수', confidence: 0.5, route: '장애접수 AI 에이전트 → 실패 시 상담원 연결', why: '입력 없음 — 기본 장애·AS 접수 경로' };
    }
    for (var i = 0; i < INTENT_RULES.length; i++) {
      var r = INTENT_RULES[i];
      if (r.re.test(t)) {
        var conf = 0.87 + Math.min(t.length, 24) / 24 * 0.1;
        return { intent: r.intent, confidence: Math.min(0.99, Math.round(conf * 100) / 100), route: r.route, why: r.rule };
      }
    }
    return { intent: '지자체 민원 접수', confidence: 0.62, route: '지자체 민원 AI · 담당자 확인', why: '대표 키워드 미일치 — 민원 AI에서 추가 확인' };
  }

  function renderIntentRoutes() {
    var rows = [
      { intent: '장애·AS 접수', ex: '“무인수납기에서 카드결제가 계속 오류가 나요 (E-401)”', route: '장애접수 AI 에이전트', rule: '지식베이스 매뉴얼로 원격 1차 조치 → 실패 시 상담원 연결(기술지원 2선) + AS 티켓' },
      { intent: '상하수도 요금 문의', ex: '“상하수도 요금 자동이체 신청은 어떻게 하나요?”', route: '지자체 ARS AI 에이전트', rule: '요금 조회·납부·감면 안내 → 감면·누수는 PPR 예외 이관' },
      { intent: '지자체 민원 접수', ex: '“계량기 옆에서 물이 새는 것 같아요”', route: '지자체 민원 AI · 수도과', rule: '긴급도 판정 → 긴급 출동·요금 감면은 PPR 승인 대기' },
      { intent: '도입·견적 문의', ex: '“지방세 무인수납기 4대 견적을 받고 싶습니다”', route: 'CS·영업 5축 티켓 자동 연계', rule: 'CS 접수 생성 + 영업 콘솔(/sales/) 견적 초안 → 담당자 콜백 예약' },
      { intent: '환불·클레임', ex: '“KR-OFFICE 연간 구독을 환불받고 싶어요”', route: 'PPR 예외 이관 (담당자 승인 대기)', rule: '약관·금액 조건 검토 필요 → PPR 승인 전 처리 없음' },
      { intent: 'KAMF 매장 문의', ex: '“오늘 저녁 7시 강남본점 예약 가능한가요?”', route: 'KAMF 매장 AI 에이전트', rule: '매장 지식팩으로 예약·영업시간·주차 안내' },
      { intent: '담당자 직통', ex: '“세금계산서 담당자 연결해 주세요”', route: '부서 직통 라우팅 (경리·총무·기술지원)', rule: '요약 브리핑과 함께 사람 상담원에게 연결' },
    ];
    $('intentRouteBody').innerHTML = rows.map(function (r) {
      return '<tr>' +
        '<td class="td-intent">' + esc(r.intent) + '</td>' +
        '<td class="td-src">' + esc(r.ex) + '</td>' +
        '<td class="td-src"><b>' + esc(r.route) + '</b></td>' +
        '<td class="td-src">' + esc(r.rule) + '</td>' +
        '</tr>';
    }).join('');
  }

  $('intentBtn').addEventListener('click', runIntentTest);
  $('intentInput').addEventListener('keydown', function (e) { if (e.key === 'Enter') runIntentTest(); });
  function runIntentTest() {
    var text = $('intentInput').value;
    if (!text.trim()) {
      $('intentOut').innerHTML = '<p class="muted">문장을 입력해 주세요. 예: “상수도 요금 자동이체를 신청하고 싶어요”</p>';
      return;
    }
    var c = classifyIntent(text);
    $('intentOut').innerHTML =
      '<div class="ir-head"><span class="ir-intent">' + esc(c.intent) + '</span>' +
      '<span class="badge blue">신뢰도 ' + Math.round(c.confidence * 100) + '%</span>' +
      '<span class="badge ' + (c.intent === '환불·클레임' || c.intent === '지자체 민원 접수' ? 'warn' : 'ok') + '">' +
      (c.intent === '환불·클레임' ? 'PPR 예외 이관' : c.intent === '도입·견적 문의' ? 'CS·영업 티켓' : c.intent === '담당자 직통' ? '사람 이관' : 'AI 응대') + '</span></div>' +
      '<p class="ir-route">→ 라우팅: <b>' + esc(c.route) + '</b></p>' +
      '<p class="ir-why">' + esc(c.why) + '</p>';
  }

  /* ───────────────────────── 수신 통화 시드 데이터 ───────────────────────── */
  var SEED_CALLS = [
    {
      id: 'IN-20261216-0001', time: '09:02:14', source: '지자체 상하수도 ARS', number: '031-***-4821', caller: '수원시청 세정과',
      intent: '상하수도 요금 문의', route: '지자체 ARS AI 에이전트', result: 'FCR', sentiment: '중립', urgency: '낮음', duration: 78,
      callerLine: '상하수도 요금을 카드로 자동납부 신청하려면 어떻게 하나요?',
      summary: '상하수도 요금 카드 자동이체 신청 방법 문의 → 시청 홈페이지 신청 경로와 문자 링크 안내로 해결.',
      followup: '자동이체 신청 링크 문자 발송 완료 · 48시간 내 미신청 시 재안내', ticket: '',
      rag: [{ doc: '상하수도 요금·감면 안내', section: '§3.2 자동이체·카드납부', snippet: '시청 홈페이지 > 상하수도 > 요금납부 > 자동이체 신청 — 카드·계좌 모두 신청 가능' }],
    },
    {
      id: 'IN-20261216-0002', time: '09:15:40', source: '대표번호 1544-7668', number: '02-***-7710', caller: '㈜한빛물류',
      intent: '도입·견적 문의', route: 'CS·영업 5축 티켓 자동 연계', result: 'TICKET', sentiment: '중립', urgency: '보통', duration: 214,
      callerLine: 'KR-OFFICE 그룹웨어 도입 견적을 요청드리려고요.',
      summary: 'KR-OFFICE 그룹웨어 도입 견적 요청 → 담당자 통화 가능 시간 확인 후 CS·영업 5축 티켓 자동 생성(CS-20261216-0019).',
      followup: 'CS·영업 5축 티켓 CS-20261216-0019 · 영업 콘솔 견적 초안 대기', ticket: 'CS-20261216-0019',
      rag: [{ doc: '도입·견적 패키지 가격표', section: '§1 그룹웨어 패키지', snippet: 'KR-OFFICE 그룹웨어 — 사용자 수 기준 견적, 4대 패키지와 함께 산출' }],
    },
    {
      id: 'IN-20261216-0003', time: '09:28:05', source: '지자체 민원 콜센터', number: '031-***-2210', caller: '오산시청 민원실',
      intent: '장애·AS 접수', route: '장애접수 AI → 상담원 연결(기술지원 2선)', result: 'TRANSFER', sentiment: '불편', urgency: '높음', duration: 302,
      callerLine: '지방세 무인수납기에서 카드결제가 계속 오류가 나요. 화면에 E-401이 떠요.',
      summary: '지방세 무인수납기 카드결제 오류(E-401) 접수 → 원격 1차 조치 실패 → 기술지원 2선 상담원 연결 + AS 티켓 생성.',
      followup: '기술지원 2선 연결 완료 · 기사 방문 예약 12-17 10:00', ticket: 'AS-20261216-004',
      rag: [{ doc: '무인수납기 장애 대응 매뉴얼', section: '§4-2 E-401 카드리더 오류', snippet: '전원 재부팅 → 카드리더 케이블 재장착 → 지속 시 기술지원 2선 이관·기사 방문' }],
      transcript: [
        { who: 'system', text: '수신 — 유입 경로 지자체 민원 콜센터 · 발신번호 031-***-2210' },
        { who: 'ai', text: '안녕하세요, AIDODO 장애접수 AI 상담입니다. 어떤 문제로 연락 주셨나요?' },
        { who: 'caller', text: '민원실에 있는 지방세 무인수납기에서 카드결제가 계속 오류가 나요. 화면에 E-401이 떠 있어요.' },
        { who: 'system', text: '의도 분류: 장애·AS 접수 (신뢰도 0.94) → 라우팅: 장애접수 AI 에이전트' },
        { who: 'system', text: '지식베이스 검색: 지식팩 「무인수납기 장애 대응 매뉴얼」 §4-2 — 근거 1건' },
        { who: 'ai', text: 'E-401은 카드리더 통신 오류입니다. 먼저 단말기 전원을 껐다가 10초 후 다시 켜 주시고, 카드리더 케이블이 단단히 꽂혀 있는지 확인해 주시겠어요?' },
        { who: 'caller', text: '재부팅해 봤는데 계속 E-401이에요.' },
        { who: 'system', text: '원격 1차 조치 실패 — 상담원 연결: 기술지원 2선에 통화 요약 브리핑 후 연결(대기 0:12) · AS 티켓 AS-20261216-004 생성' },
        { who: 'agent', text: '안녕하세요 기술지원 2선입니다. E-401 카드리더 오류로 접수 확인했습니다. 내일 오전 10시에 기사가 방문할 수 있도록 예약 잡아드리겠습니다.' },
        { who: 'caller', text: '네, 10시 좋습니다. 감사합니다.' },
      ],
    },
    {
      id: 'IN-20261216-0004', time: '09:41:23', source: '지자체 상하수도 ARS', number: '031-***-9902', caller: '수원시 영통구 거주(가상)',
      intent: '상하수도 요금 문의', route: '지자체 ARS AI 에이전트', result: 'FCR', sentiment: '중립', urgency: '낮음', duration: 65,
      callerLine: '이번 달 상하수도 요금 고지서를 다시 받고 싶어요.',
      summary: '요금 고지서 재발급 및 납부 확인 문의 → 당월 납부 완료 안내와 전자고지 재발송 안내로 해결.',
      followup: '전자고지 재발송 완료', ticket: '', rag: [{ doc: '상하수도 요금·감면 안내', section: '§2.4 고지서 재발급', snippet: '전자고지 재발송 및 납부 확인 — ARS·홈페이지에서 즉시 처리' }],
    },
    {
      id: 'IN-20261216-0005', time: '09:55:11', source: '대표번호 1544-7668', number: '010-****-3390', caller: '개인 구독자(가상)',
      intent: '환불·클레임', route: 'PPR 예외 이관 (담당자 승인 대기)', result: 'PPR', sentiment: '불편', urgency: '높음', duration: 421,
      callerLine: 'KR-OFFICE 연간 구독을 해지하고 환불을 받고 싶습니다. 결제한 지 20일 됐어요.',
      summary: 'KR-OFFICE 연간 구독 환불 요청 — 약관상 환불 기준·사용 기간 확인이 필요해 PPR 예외 이관(담당자 승인 대기).',
      followup: 'PPR 예외 이관 — 환불·해지 승인 대기 (PPR-20261216-011) · 1영업일 내 회신', ticket: 'PPR-20261216-011',
      rag: [{ doc: '계약·해지·환불 정책', section: '§2.3 구독 환불 기준', snippet: '결제 후 14일 이내 미사용 전액 환불, 이후 사용 기간 비례 환불 — 담당자 확인 필요' }],
      transcript: [
        { who: 'system', text: '수신 — 유입 경로 대표번호 1544-7668 · 발신번호 010-****-3390' },
        { who: 'ai', text: '안녕하세요, 케이알시스 고객센터 AI 상담입니다. 무엇을 도와드릴까요?' },
        { who: 'caller', text: 'KR-OFFICE 연간 구독을 해지하고 환불을 받고 싶습니다. 결제한 지 20일 정도 됐어요.' },
        { who: 'system', text: '의도 분류: 환불·클레임 (신뢰도 0.95) → 라우팅: PPR 예외 이관' },
        { who: 'system', text: '지식베이스 검색: 지식팩 「계약·해지·환불 정책」 §2.3 — 근거 1건' },
        { who: 'ai', text: '구독 환불은 결제 시점과 사용 기간에 따라 기준이 달라 담당자 확인이 필요합니다. 환불 사유와 결제 일자를 확인해서 담당자에게 넘겨드리겠어요.' },
        { who: 'caller', text: '지난달에 결제했고 거의 안 썼어요. 전액 환불이 안 되나요?' },
        { who: 'system', text: '금액·약관 조건 검토 필요 — PPR 예외 이관: 담당자 승인 대기 · 접수번호 PPR-20261216-011' },
        { who: 'ai', text: '환불 기준을 담당자가 검토한 뒤 1영업일 안에 문자로 안내드립니다. 불편을 드려 죄송합니다.' },
      ],
    },
    {
      id: 'IN-20261216-0006', time: '10:12:47', source: '지자체 상하수도 ARS', number: '010-****-7745', caller: '용인시 수지구 거주(가상)',
      intent: '지자체 민원 접수', route: '지자체 민원 AI → PPR 예외 이관(수도과)', result: 'PPR', sentiment: '긴급', urgency: '높음', duration: 263,
      callerLine: '집 수도 계량기 옆에서 물이 새는 것 같아요. 이번 달 요금도 많이 나왔어요.',
      summary: '계량기 이후 누수 의심 신고 — 긴급 출동과 요금 감면 검토가 필요해 PPR 예외 이관(담당자 승인 대기).',
      followup: 'PPR 예외 이관 — 용인시청 수도과 승인 대기 · 긴급 출동 접수 PPR-20261216-012', ticket: 'PPR-20261216-012',
      rag: [{ doc: '상하수도 요금·감면 안내', section: '§5.1 누수 요금 감면', snippet: '계량기 이후 누수는 신고·확인 후 최근 1~2회분 감면 검토 — 담당 부서 승인 필요' }],
      transcript: [
        { who: 'system', text: '수신 — 유입 경로 지자체 상하수도 ARS · 발신번호 010-****-7745' },
        { who: 'ai', text: '안녕하세요, 용인시 상하수도 AI 상담입니다. 불편하신 점을 말씀해 주세요.' },
        { who: 'caller', text: '집 수도 계량기 옆에서 물이 새는 것 같아요. 이번 달 요금도 많이 나왔어요.' },
        { who: 'system', text: '의도 분류: 지자체 민원 접수 (신뢰도 0.91) · 긴급도 높음 → 라우팅: 지자체 민원 AI' },
        { who: 'system', text: '지식베이스 검색: 지식팩 「상하수도 요금·감면 안내」 §5.1 — 근거 1건' },
        { who: 'ai', text: '누수가 의심되시면 먼저 계량기 옆 밸브를 잠가 주세요. 누수로 인한 요금 감면은 신고 확인 후 담당 부서 승인이 필요합니다. 지금 바로 출동 요청을 도와드릴까요?' },
        { who: 'caller', text: '네, 오늘 꼭 좀 와주셨으면 좋겠어요.' },
        { who: 'system', text: '긴급 출동 + 요금 감면 검토 필요 — PPR 예외 이관: 담당자(용인시청 수도과) 승인 대기 · 접수번호 PPR-20261216-012' },
        { who: 'ai', text: '접수했습니다. 담당자가 승인하면 문자로 기사 방문 시간을 안내드립니다. 샐 때까지 밸브는 잠가 두시고, 물이 전기 기구에 닿지 않게 조심해 주세요.' },
      ],
    },
    {
      id: 'IN-20261216-0007', time: '10:26:31', source: 'KAMF 매장 대표번호', number: '010-****-1849', caller: '케이알시스 강남본점 문의 고객',
      intent: 'KAMF 매장 문의', route: 'KAMF 매장 AI 에이전트', result: 'FCR', sentiment: '만족', urgency: '낮음', duration: 88,
      callerLine: '오늘 저녁 7시에 두 명 예약 가능한가요?',
      summary: '케이알시스 강남본점 당일 19시 스파 2인 예약 가능 여부 문의 → 예약 확정 및 확인 문자 발송.',
      followup: '예약 확정 — 강남본점 12-16 19:00 2인 · 안내 문자 발송', ticket: '',
      rag: [{ doc: 'KAMF 매장·예약 안내', section: '§1 강남본점 예약', snippet: '영업 10:00~22:00 · 전화·카카오톡 예약 · 당일 예약 가능 여부 실시간 확인' }],
    },
    {
      id: 'IN-20261216-0008', time: '10:44:09', source: '홈페이지 콜백', number: '010-****-6105', caller: '개인 문의(가상)',
      intent: '도입·견적 문의', route: 'CS·영업 5축 티켓 자동 연계', result: 'CALLBACK', sentiment: '중립', urgency: '보통', duration: 42,
      callerLine: '지금 통화가 어려워서요. 이따 2시 반에 다시 연락 주실 수 있나요?',
      summary: '무인수납기 4대 견적 문의 — 고객이 통화 곤란을 알려와 14:30 콜백 예약으로 기록.',
      followup: '콜백 예약 12-16 14:30 · 담당자(영업) 통화', ticket: '', rag: [],
    },
    {
      id: 'IN-20261216-0009', time: '11:03:52', source: '지자체 민원 콜센터', number: '031-***-4417', caller: '수원시청 세정과',
      intent: '장애·AS 접수', route: '장애접수 AI 에이전트', result: 'FCR', sentiment: '중립', urgency: '보통', duration: 154,
      callerLine: '무인수납기에서 영수증이 안 나와요.',
      summary: '무인수납기 영수증 미출력 → 용지 재장착·재출력 안내로 자가 해결.',
      followup: '용지 재장착 안내 완료 · 재발생 시 AS 접수 안내', ticket: '',
      rag: [{ doc: '무인수납기 장애 대응 매뉴얼', section: '§3-1 영수증 미출력', snippet: '용지함 열림 확인 → 용지 방향 재장착 → 재출력 버튼 · 지속 시 AS 접수' }],
    },
    {
      id: 'IN-20261216-0010', time: '11:19:36', source: '지자체 상하수도 ARS', number: '041-***-5502', caller: '천안시청 수도과',
      intent: '도입·견적 문의', route: 'CS·영업 5축 티켓 자동 연계', result: 'TICKET', sentiment: '중립', urgency: '보통', duration: 187,
      callerLine: '2027년 상하수도 모바일 ARS 화면납부시스템 유지보수 갱신 견적을 요청하려고요.',
      summary: '2027년 상하수도 모바일(ARS) 화면납부시스템 유지보수 갱신 견적 요청 → CS·영업 5축 티켓 자동 연계(CS-20261216-0016).',
      followup: 'CS·영업 5축 티켓 CS-20261216-0016 · 갱신 견적 담당자 배정', ticket: 'CS-20261216-0016',
      rag: [{ doc: '도입·견적 패키지 가격표', section: '§4 화면납부시스템 유지보수', snippet: '상하수도 모바일(ARS) 화면납부시스템 유지보수 — 연간 갱신 견적' }],
    },
    {
      id: 'IN-20261216-0011', time: '13:05:18', source: '대표번호 1544-7668', number: '010-****-8876', caller: '거래처 담당자(가상)',
      intent: '담당자 직통', route: '부서 직통 라우팅 → 경리팀 (내선 210)', result: 'TRANSFER', sentiment: '중립', urgency: '보통', duration: 51,
      callerLine: '세금계산서 발행 담당자 연결해 주세요.',
      summary: '세금계산서 발행 담당자 연결 요청 → 경리팀 직통 라우팅(내선 210)으로 연결, 요약 브리핑 전달.',
      followup: '경리팀 연결 완료 — 통화 요약(세금계산서) 브리핑 전달', ticket: '', rag: [],
    },
    {
      id: 'IN-20261216-0012', time: '13:22:44', source: '지자체 상하수도 ARS', number: '031-***-6612', caller: '용인시청 상하수도과',
      intent: '지자체 민원 접수', route: '지자체 민원 AI', result: 'FCR', sentiment: '중립', urgency: '낮음', duration: 96,
      callerLine: '이번 주 단수 일정과 구역을 알려주세요.',
      summary: '상수도 단수 공지 문의 → 공지 일정·단수 구역 안내로 해결.',
      followup: '단수 안내 문자 링크 발송', ticket: '',
      rag: [{ doc: '상하수도 요금·감면 안내', section: '§6.1 단수 공지', snippet: '단수 일정·구역 — 시청 공지와 문자 링크로 안내' }],
    },
    {
      id: 'IN-20261216-0013', time: '13:48:27', source: 'KAMF 매장 대표번호', number: '010-****-2841', caller: '케이알시스 수원점 문의 고객',
      intent: 'KAMF 매장 문의', route: 'KAMF 매장 AI 에이전트', result: 'FCR', sentiment: '만족', urgency: '낮음', duration: 73,
      callerLine: '수원점 주차는 어떻게 하나요?',
      summary: '매장 주차·영업시간 문의 → 건물 주차 2시간 지원 안내.',
      followup: '매장 안내 문자 발송', ticket: '',
      rag: [{ doc: 'KAMF 매장·예약 안내', section: '§3 수원점 주차', snippet: '건물 지하주차장 이용 — 매장 인증 시 2시간 무료' }],
    },
    {
      id: 'IN-20261216-0014', time: '14:11:05', source: '지자체 민원 콜센터', number: '031-***-3002', caller: '용인시청 민원여권과',
      intent: '지자체 민원 접수', route: '지자체 민원 AI', result: 'FCR', sentiment: '중립', urgency: '보통', duration: 139,
      callerLine: '지난주에 접수한 민원 처리 상태가 궁금합니다.',
      summary: '민원 접수 후 처리 상태 문의 → 접수번호 기준 진행 상태 안내.',
      followup: '처리 상태 안내 · 완료 시 문자 통지', ticket: '',
      rag: [{ doc: '민원 접수·처리 안내', section: '§1 처리 상태 조회', snippet: '접수번호로 처리 단계 조회 — 접수·배정·처리중·완료' }],
    },
    {
      id: 'IN-20261216-0015', time: '14:27:47', source: '대표번호 1544-7668', number: '010-****-1002', caller: '개인 고객(가상)',
      intent: '환불·클레임', route: 'PPR 예외 이관 (담당자 승인 대기)', result: 'PPR', sentiment: '불편', urgency: '높음', duration: 356,
      callerLine: '무인수납기를 설치했는데 오류가 잦아서 환불을 요청하고 싶어요.',
      summary: '무인수납기 설치 후 잦은 오류로 환불 요청 — 계약 해지·환불 기준 확인이 필요해 PPR 예외 이관.',
      followup: 'PPR 예외 이관 — 계약·환불 승인 대기 (PPR-20261216-013)', ticket: 'PPR-20261216-013',
      rag: [{ doc: '계약·해지·환불 정책', section: '§3.2 설치 후 하자 환불', snippet: '설치 후 반복 하자 — 기술 점검 이력 확인 후 담당자 승인으로 환불 검토' }],
    },
    {
      id: 'IN-20261216-0016', time: '14:52:19', source: '지자체 상하수도 ARS', number: '031-***-8820', caller: '오산시청 수도과',
      intent: '상하수도 요금 문의', route: '지자체 ARS AI 에이전트', result: 'FCR', sentiment: '중립', urgency: '낮음', duration: 70,
      callerLine: '가상계좌로 낸 요금이 납부 처리됐는지 확인하고 싶어요.',
      summary: '가상계좌 납부 확인 문의 → 당일 입금·납부 처리 완료 안내.',
      followup: '납부 확인 안내 완료', ticket: '',
      rag: [{ doc: '상하수도 요금·감면 안내', section: '§2.1 납부 확인', snippet: '가상계좌 입금 후 당일 납부 반영 — ARS에서 즉시 확인' }],
    },
    {
      id: 'IN-20261216-0017', time: '15:09:52', source: '홈페이지 콜백', number: '010-****-7712', caller: '개인 문의(가상)',
      intent: '도입·견적 문의', route: 'CS·영업 5축 티켓 자동 연계', result: 'TICKET', sentiment: '중립', urgency: '보통', duration: 168,
      callerLine: 'KAMF 매장 입점을 문의드리려고요.',
      summary: 'KAMF 매장 입점 문의 → CS·영업 5축 티켓 생성, 입점 안내 자료 발송 예약.',
      followup: 'CS·영업 5축 티켓 생성 · 입점 안내 자료 발송', ticket: 'CS-20261216-0021',
      rag: [{ doc: '도입·견적 패키지 가격표', section: '§5 KAMF 입점', snippet: 'KAMF 입점 — 매장 유형별 월 이용료, 온보딩 2주' }],
    },
    {
      id: 'IN-20261216-0018', time: '15:31:40', source: '지자체 상하수도 ARS', number: '010-****-9920', caller: '수원시 팔달구 거주(가상)',
      intent: '상하수도 요금 문의', route: '지자체 ARS AI 에이전트', result: 'NOANSWER', sentiment: '중립', urgency: '낮음', duration: 0,
      callerLine: '',
      summary: 'ARS 연결 후 3회 무응답 — 자동 부재중 처리, 안내 문자 발송.',
      followup: '부재중 — 안내 문자 발송 · 재전화 시 동일 콜백', ticket: '', rag: [],
    },
    {
      id: 'IN-20261216-0019', time: '15:44:08', source: '대표번호 1544-7668', number: '010-****-4410', caller: '개인 고객(가상)',
      intent: '장애·AS 접수', route: '장애접수 AI 에이전트', result: 'FCR', sentiment: '중립', urgency: '보통', duration: 201,
      callerLine: 'KR-OFFICE 메일이 갑자기 수신되지 않아요.',
      summary: 'KR-OFFICE 메일 수신 오류 → IMAP·POP 설정 확인 안내로 해결.',
      followup: '설정 변경 안내 완료 · 미해결 시 기술지원 이관', ticket: '',
      rag: [{ doc: 'KR-OFFICE 장애·계정 FAQ', section: '§2.1 메일 수신 오류', snippet: 'IMAP·POP 설정 확인 → 계정 재로그인 → 메일함 용량 확인' }],
    },
    {
      id: 'IN-20261216-0020', time: '15:58:22', source: '지자체 민원 콜센터', number: '031-***-5512', caller: '세종특별자치시청 세무과',
      intent: '장애·AS 접수', route: '장애접수 AI → 상담원 연결(기술지원 2선)', result: 'TRANSFER', sentiment: '불편', urgency: '높음', duration: 244,
      callerLine: '무인수납기 화면이 멈춰서 아무것도 안 돼요.',
      summary: '무인수납기 화면 멈춤 — 원격 재부팅 실패 → 기술지원 2선 이관.',
      followup: '기술지원 2선 이관 · 원격 점검 진행', ticket: 'AS-20261216-005',
      rag: [{ doc: '무인수납기 장애 대응 매뉴얼', section: '§5 화면 멈춤', snippet: '원격 재부팅 → 실패 시 기술지원 2선 이관 · 현장 점검 예약' }],
    },
    {
      id: 'IN-20261216-0021', time: '16:12:03', source: 'KAMF 매장 대표번호', number: '010-****-1849', caller: '케이알시스 판교점 문의 고객',
      intent: 'KAMF 매장 문의', route: 'KAMF 매장 AI 에이전트', result: 'FCR', sentiment: '중립', urgency: '낮음', duration: 82,
      callerLine: '예약 손님 응대는 어떻게 해야 하나요?',
      summary: '예약 고객 응대 문의 → 매장 앱 예약 확인·도착 안내 절차 안내.',
      followup: '매장 안내 매뉴얼 링크 발송', ticket: '',
      rag: [{ doc: 'KAMF 매장·예약 안내', section: '§2 예약 응대', snippet: '예약 앱에서 확인 → 도착 10분 전 알림 → 노쇼 정책 안내' }],
    },
    {
      id: 'IN-20261216-0022', time: '16:24:37', source: '지자체 상하수도 ARS', number: '031-***-3305', caller: '수원시청 상하수도과',
      intent: '상하수도 요금 문의', route: '지자체 ARS AI 에이전트', result: 'CALLBACK', sentiment: '중립', urgency: '보통', duration: 39,
      callerLine: '요금 감면 대상인지 확인하고 싶은데요. 증빙을 보내드려야 해서요.',
      summary: '요금 감면 대상 여부 문의 — 증빙 확인이 필요해 16:50 콜백 예약.',
      followup: '콜백 예약 16:50 · 증빙(복지 감면 대상) 확인', ticket: '',
      rag: [{ doc: '상하수도 요금·감면 안내', section: '§4.1 감면 대상', snippet: '기초생활수급·차상위·장애인 감면 — 증빙 확인 후 적용' }],
    },
    {
      id: 'IN-20261216-0023', time: '16:38:50', source: '대표번호 1544-7668', number: '010-****-6120', caller: '개인 고객(가상)',
      intent: '환불·클레임', route: '지자체 ARS AI 에이전트', result: 'FCR', sentiment: '중립', urgency: '보통', duration: 127,
      callerLine: '결제가 두 번 된 것 같아요.',
      summary: '결제 중복 청구 문의 → 청구 내역 확인·중복분 자동 취소 안내로 해결.',
      followup: '중복분 자동 취소 처리 · 확인 문자 발송', ticket: '',
      rag: [{ doc: '계약·해지·환불 정책', section: '§1.4 중복 청구', snippet: '중복 청구 확인 시 자동 취소 — 3영업일 내 환급' }],
    },
    {
      id: 'IN-20261216-0024', time: '16:47:15', source: '지자체 민원 콜센터', number: '031-***-2210', caller: '오산시청 세정과',
      intent: '장애·AS 접수', route: '장애접수 AI 에이전트', result: 'FCR', sentiment: '중립', urgency: '보통', duration: 144,
      callerLine: '무인수납기 리더기가 카드를 인식하지 못해요.',
      summary: '무인수납기 리더기 인식 오류 → 리더기 청소·재시도 안내로 해결.',
      followup: '리더기 청소 안내 완료 · 재발생 시 AS 접수', ticket: '',
      rag: [{ doc: '무인수납기 장애 대응 매뉴얼', section: '§4-1 카드 인식 오류', snippet: '리더기 표면 청소 → 카드 재시도 → 지속 시 AS 접수' }],
    },
    {
      id: 'IN-20261216-0025', time: '16:52:10', source: '지자체 상하수도 ARS', number: '031-***-4488', caller: '수원시 영통구 거주(가상)',
      intent: '상하수도 요금 문의', route: '지자체 ARS AI 에이전트', result: 'FCR', sentiment: '중립', urgency: '낮음', duration: 62,
      callerLine: '납부 방법과 가상계좌 번호를 알려주세요.',
      summary: '납부 방법·가상계좌 번호 문의 → 가상계좌 안내 및 문자 발송으로 해결.',
      followup: '가상계좌 정보 문자 발송', ticket: '',
      rag: [{ doc: '상하수도 요금·감면 안내', section: '§2.1 납부 방법', snippet: '가상계좌·카드·모바일 납부 — ARS에서 가상계좌 안내' }],
    },
    {
      id: 'IN-20261216-0026', time: '16:55:42', source: 'KAMF 매장 대표번호', number: '010-****-7781', caller: '케이알시스 광명점 문의 고객',
      intent: 'KAMF 매장 문의', route: 'KAMF 매장 AI 에이전트', result: 'FCR', sentiment: '만족', urgency: '낮음', duration: 55,
      callerLine: '광명점 주차 안내 부탁드려요.',
      summary: '케이알시스 광명점 주차 안내 문의 → 주차장 위치·지원 시간 안내.',
      followup: '매장 안내 문자 발송', ticket: '',
      rag: [{ doc: 'KAMF 매장·예약 안내', section: '§3 광명점 주차', snippet: '광명점 전용 주차 1시간 지원' }],
    },
    {
      id: 'IN-20261216-0027', time: '16:58:04', source: '대표번호 1544-7668', number: '010-****-2299', caller: '개인 고객(가상)',
      intent: '장애·AS 접수', route: '장애접수 AI 에이전트', result: 'FCR', sentiment: '중립', urgency: '보통', duration: 132,
      callerLine: 'KR-OFFICE 비밀번호를 잊어버렸어요.',
      summary: 'KR-OFFICE 비밀번호 재설정 요청 → 본인 확인 후 재설정 링크 발송으로 해결.',
      followup: '비밀번호 재설정 링크 발송 · 24시간 내 미사용 시 재발송', ticket: '',
      rag: [{ doc: 'KR-OFFICE 장애·계정 FAQ', section: '§3.2 비밀번호 재설정', snippet: '본인 확인 후 재설정 링크 문자 발송 — 링크 24시간 유효' }],
    },
    {
      id: 'IN-20261216-0028', time: '17:01:33', source: '지자체 상하수도 ARS', number: '031-***-9033', caller: '수원시청 상하수도과',
      intent: '상하수도 요금 문의', route: '지자체 ARS AI 에이전트', result: 'FCR', sentiment: '중립', urgency: '낮음', duration: 71,
      callerLine: '요금 조정 안내가 나왔다고 해서 문의드려요.',
      summary: '요금 조정 안내 문의 → 인상 시점·적용 구간 안내로 해결.',
      followup: '요금 조정 안내 링크 발송', ticket: '',
      rag: [{ doc: '상하수도 요금·감면 안내', section: '§7 요금 조정', snippet: '요금 조정 — 고시일 이후 사용분부터 적용' }],
    },
  ];

  /* 기본 녹취 스크립트 생성 (개별 transcript가 없는 통화) */
  function buildDefaultTranscript(c) {
    if (c.transcript && c.transcript.length) return c.transcript;
    var t = [];
    t.push({ who: 'system', text: '수신 — 유입 경로 ' + c.source + ' · 발신번호 ' + c.number });
    if (c.result === 'NOANSWER') {
      t.push({ who: 'system', text: 'AI 응대 연결 시도 3회 무응답 — 자동 부재중 처리 · 안내 문자 발송' });
      return t;
    }
    if (c.result === 'CALLBACK') {
      t.push({ who: 'ai', text: '안녕하세요, AIDODO AI 상담입니다. 무엇을 도와드릴까요?' });
      t.push({ who: 'caller', text: c.callerLine });
      t.push({ who: 'system', text: '의도 분류: ' + c.intent + ' → 콜백 예약 ' + (c.followup || '') });
      t.push({ who: 'ai', text: '네, 담당자가 예약하신 시간에 다시 연락드리겠습니다. 감사합니다.' });
      return t;
    }
    t.push({ who: 'ai', text: '안녕하세요, AIDODO AI 상담입니다. 무엇을 도와드릴까요?' });
    t.push({ who: 'caller', text: c.callerLine });
    t.push({ who: 'system', text: '의도 분류: ' + c.intent + ' → 라우팅: ' + c.route });
    if (c.rag && c.rag.length) {
      t.push({ who: 'system', text: '지식베이스 검색: 지식팩 「' + c.rag[0].doc + '」 ' + c.rag[0].section + ' — 근거 ' + c.rag.length + '건' });
    }
    t.push({ who: 'ai', text: c.summary });
    if (c.result === 'TRANSFER') {
      t.push({ who: 'system', text: '상담원 연결 — 요약 브리핑 후 담당자 연결' + (c.ticket ? ' · 티켓 ' + c.ticket : '') });
      t.push({ who: 'agent', text: '안녕하세요, 담당자입니다. 내용 이어받았습니다. 말씀해 주세요.' });
    } else if (c.result === 'PPR') {
      t.push({ who: 'system', text: 'PPR 예외 이관 — 담당자 승인 대기' + (c.ticket ? ' · ' + c.ticket : '') });
      t.push({ who: 'ai', text: '담당자 확인 후 문자로 안내드리겠습니다. 감사합니다.' });
    } else if (c.result === 'TICKET') {
      t.push({ who: 'system', text: 'CS·영업 5축 티켓 자동 생성' + (c.ticket ? ' · ' + c.ticket : '') + ' → 영업 콘솔(/sales/) 견적 초안 대기' });
      t.push({ who: 'ai', text: '담당자가 확인 후 연락드리겠습니다. 감사합니다.' });
    } else {
      t.push({ who: 'caller', text: '네, 알겠습니다. 감사합니다.' });
      t.push({ who: 'ai', text: '추가로 궁금한 점이 있으면 다시 전화 주세요. 좋은 하루 되세요.' });
    }
    return t;
  }

  /* ───────────────────────── 상태 & 렌더 ───────────────────────── */
  var state = {
    calls: SEED_CALLS.map(function (c) { return Object.assign({}, c); }),
    seq: 28,
    filterSource: '',
    filterResult: '',
    query: '',
    simTimer: [],
    simRunning: false,
    openId: null,
  };

  function kpiNumbers() {
    var total = state.calls.length;
    var fcr = state.calls.filter(function (c) { return c.result === 'FCR'; }).length;
    var ppr = state.calls.filter(function (c) { return c.result === 'PPR'; }).length;
    var dur = state.calls.filter(function (c) { return c.duration > 0; });
    var sum = dur.reduce(function (a, c) { return a + c.duration; }, 0);
    var avg = dur.length ? sum / dur.length : 0;
    var counts = {};
    state.calls.forEach(function (c) { counts[c.result] = (counts[c.result] || 0) + 1; });
    return { total: total, fcr: fcr, fcrRate: total ? Math.round((fcr / total) * 1000) / 10 : 0, ppr: ppr, avg: avg, counts: counts };
  }

  function renderKpis() {
    var k = kpiNumbers();
    $('kpiTotal').textContent = k.total.toLocaleString('ko-KR');
    $('kpiFcr').textContent = k.fcrRate.toFixed(1) + '%';
    $('kpiFcrSub').textContent = 'AI 자동 해결 ' + k.fcr + '건 / 전체 ' + k.total + '건';
    $('kpiAht').textContent = fmtDur(k.avg);
    $('kpiAhtSub').textContent = '통화 종료까지 평균 · 통화 ' + state.calls.filter(function (c) { return c.duration > 0; }).length + '건';
    $('kpiPpr').textContent = k.ppr + '건';
    $('kpiPprSub').textContent = '담당자 승인 대기 · PPR 예외 이관';

    var chips = [
      ['AI 자동 해결', k.counts.FCR || 0],
      ['담당자 이관', k.counts.TRANSFER || 0],
      ['CS·영업 티켓', k.counts.TICKET || 0],
      ['PPR 예외 이관', k.counts.PPR || 0],
      ['콜백 예약', k.counts.CALLBACK || 0],
      ['부재중', k.counts.NOANSWER || 0],
    ];
    $('miniStats').innerHTML = chips.map(function (c) {
      return '<span class="mini-chip">' + esc(c[0]) + ' <b>' + c[1] + '</b>건</span>';
    }).join('');
  }

  function renderBars(el, map, total) {
    var entries = Object.keys(map).map(function (k) { return [k, map[k]]; }).sort(function (a, b) { return b[1] - a[1]; });
    var max = entries.reduce(function (m, e) { return Math.max(m, e[1]); }, 1);
    el.innerHTML = entries.map(function (e) {
      var w = Math.max(3, Math.round((e[1] / max) * 100));
      return '<div class="bar-row"><span class="bar-label" title="' + esc(e[0]) + '">' + esc(e[0]) + '</span>' +
        '<span class="bar-track"><span class="bar-fill" style="width:' + w + '%"></span></span>' +
        '<span class="bar-val">' + e[1] + '건</span></div>';
    }).join('');
  }

  function renderDists() {
    var byIntent = {}, bySource = {};
    state.calls.forEach(function (c) { byIntent[c.intent] = (byIntent[c.intent] || 0) + 1; bySource[c.source] = (bySource[c.source] || 0) + 1; });
    renderBars($('intentBars'), byIntent);
    renderBars($('sourceBars'), bySource);
  }

  function initFilters() {
    $('fSource').innerHTML = '<option value="">전체 유입 경로</option>' + SOURCES.map(function (s) {
      return '<option value="' + esc(s) + '">' + esc(s) + '</option>';
    }).join('');
    $('fResult').innerHTML = '<option value="">전체 상담 결과</option>' + Object.keys(RESULT_META).map(function (r) {
      return '<option value="' + esc(r) + '">' + esc(RESULT_META[r].label) + '</option>';
    }).join('');
    $('fSource').addEventListener('change', function (e) { state.filterSource = e.target.value; renderTable(); });
    $('fResult').addEventListener('change', function (e) { state.filterResult = e.target.value; renderTable(); });
    $('fQuery').addEventListener('input', function (e) { state.query = e.target.value.trim().toLowerCase(); renderTable(); });
    $('btnFilterClear').addEventListener('click', function () {
      state.filterSource = ''; state.filterResult = ''; state.query = '';
      $('fSource').value = ''; $('fResult').value = ''; $('fQuery').value = '';
      renderTable();
    });
  }

  function filteredCalls() {
    return state.calls.filter(function (c) {
      if (state.filterSource && c.source !== state.filterSource) return false;
      if (state.filterResult && c.result !== state.filterResult) return false;
      if (state.query) {
        var hay = [c.id, c.number, c.caller, c.intent, c.summary, c.source, c.ticket].join(' ').toLowerCase();
        if (hay.indexOf(state.query) < 0) return false;
      }
      return true;
    });
  }

  function renderTable() {
    var rows = filteredCalls();
    $('callCount').textContent = rows.length + '건 / 전체 ' + state.calls.length + '건';
    if (!rows.length) {
      $('callTbody').innerHTML = '';
      $('callEmpty').hidden = false;
      return;
    }
    $('callEmpty').hidden = true;
    $('callTbody').innerHTML = rows.map(function (c) {
      var m = RESULT_META[c.result] || { label: c.result, cls: 'muted' };
      return '<tr data-id="' + esc(c.id) + '" tabindex="0">' +
        '<td class="td-time">' + esc(c.time) + '</td>' +
        '<td class="td-src hide-sm">' + esc(c.source) + '</td>' +
        '<td class="td-num hide-sm">' + esc(c.number) + '</td>' +
        '<td class="td-intent">' + esc(c.intent) + '</td>' +
        '<td><span class="badge ' + m.cls + '">' + esc(m.label) + '</span></td>' +
        '<td class="td-mood hide-sm">' + esc(c.sentiment) + ' · ' + esc(c.urgency) + '</td>' +
        '<td class="td-sum"><span class="sum-line">' + esc(c.summary) + '</span></td>' +
        '<td class="ta-r"><button class="row-btn" type="button" data-open="' + esc(c.id) + '">요약·녹취</button></td>' +
        '</tr>';
    }).join('');
  }

  $('callTbody').addEventListener('click', function (e) {
    var btn = e.target.closest('[data-open]');
    var tr = e.target.closest('tr[data-id]');
    if (btn) { openDrawer(btn.getAttribute('data-open')); return; }
    if (tr) openDrawer(tr.getAttribute('data-id'));
  });
  $('callTbody').addEventListener('keydown', function (e) {
    if (e.key === 'Enter' || e.key === ' ') {
      var tr = e.target.closest('tr[data-id]');
      if (tr) { e.preventDefault(); openDrawer(tr.getAttribute('data-id')); }
    }
  });

  /* ───────────────────────── 통화 상세 드로어 ───────────────────────── */
  function findCall(id) { return state.calls.filter(function (c) { return c.id === id; })[0]; }

  function openDrawer(id) {
    var c = findCall(id);
    if (!c) return;
    state.openId = id;
    var m = RESULT_META[c.result] || { label: c.result, cls: 'muted' };
    var turns = buildDefaultTranscript(c);
    var structured = {
      call_id: c.id,
      received_at: c.time,
      source: c.source,
      intent: c.intent,
      route: c.route,
      fcr: c.result === 'FCR',
      result: m.label,
      sentiment: c.sentiment,
      urgency: c.urgency,
      summary: c.summary,
      next_action: c.followup || '',
      ticket: c.ticket || null,
      handling_sec: c.duration || 0,
      rag_citations: (c.rag || []).map(function (r) { return r.doc + ' ' + r.section; }),
    };
    $('dKicker').textContent = '수신 통화 상세 · ' + c.id;
    $('dTitle').textContent = c.intent + ' — ' + c.caller;

    var html = '';
    html += '<div class="d-block"><h4>통화 정보</h4><div class="d-kv">' +
      '<div><span>시각</span><b>' + esc(c.time) + '</b></div>' +
      '<div><span>유입 경로</span><b>' + esc(c.source) + '</b></div>' +
      '<div><span>발신번호</span><b>' + esc(c.number) + '</b></div>' +
      '<div><span>고객</span><b>' + esc(c.caller) + '</b></div>' +
      '<div><span>의도</span><b>' + esc(c.intent) + '</b></div>' +
      '<div><span>라우팅</span><b>' + esc(c.route) + '</b></div>' +
      '<div><span>상담 결과</span><b>' + resultBadge(c.result) + '</b></div>' +
      '<div><span>감정 · 긴급도</span><b>' + esc(c.sentiment) + ' · ' + esc(c.urgency) + '</b></div>' +
      '<div><span>소요 시간</span><b>' + (c.duration ? fmtDur(c.duration) : '–') + '</b></div>' +
      '<div><span>연계 티켓</span><b>' + esc(c.ticket || '–') + '</b></div>' +
      '</div></div>';

    html += '<div class="d-block"><h4>AI 요약</h4><p class="d-summary">' + esc(c.summary) + '</p>' +
      (c.followup ? '<p class="d-summary" style="margin-top:6px;color:var(--muted)"><b>후속 조치</b> · ' + esc(c.followup) + '</p>' : '') + '</div>';

    html += '<div class="d-block"><h4>녹취 스크립트 (대화 기록)</h4><ul class="d-turns">' + turns.map(function (t) {
      var who = t.who === 'ai' ? 'AI' : t.who === 'caller' ? '고객' : t.who === 'agent' ? '상담원' : '시스템';
      return '<li class="d-turn ' + esc(t.who) + '"><span class="who">' + esc(who) + '</span><span class="txt">' + esc(t.text) + '</span></li>';
    }).join('') + '</ul></div>';

    if (c.rag && c.rag.length) {
      html += '<div class="d-block"><h4>지식베이스 근거 (지식팩 인용)</h4><ul class="d-rag">' + c.rag.map(function (r) {
        return '<li><b>' + esc(r.doc) + ' · ' + esc(r.section) + '</b>' + esc(r.snippet) + '</li>';
      }).join('') + '</ul></div>';
    } else {
      html += '<div class="d-block"><h4>지식베이스 근거</h4><p class="d-summary" style="color:var(--muted)">지식팩 조회 없이 라우팅된 통화입니다.</p></div>';
    }

    html += '<div class="d-block"><h4>구조화 요약 (Post-call Summary JSON)</h4><pre class="json-card">' + esc(JSON.stringify(structured, null, 2)) + '</pre></div>';

    $('drawerBody').innerHTML = html;
    $('drawerBackdrop').hidden = false;
    $('callDrawer').classList.add('open');
    $('callDrawer').setAttribute('aria-hidden', 'false');
    document.body.style.overflow = 'hidden';
  }

  function closeDrawer() {
    state.openId = null;
    $('drawerBackdrop').hidden = true;
    $('callDrawer').classList.remove('open');
    $('callDrawer').setAttribute('aria-hidden', 'true');
    document.body.style.overflow = '';
  }
  $('drawerClose').addEventListener('click', closeDrawer);
  $('drawerBackdrop').addEventListener('click', closeDrawer);
  document.addEventListener('keydown', function (e) { if (e.key === 'Escape') closeDrawer(); });

  /* ───────────────────────── 시뮬레이터 시나리오 ───────────────────────── */
  var SIM_SCENARIOS = [
    {
      key: 'water', label: '① 상하수도 ARS — 요금 자동이체 문의 (수원시청 세정과)',
      source: '지자체 상하수도 ARS', number: '031-***-4821', caller: '수원시청 세정과',
      intent: '상하수도 요금 문의', route: '지자체 ARS AI 에이전트', confidence: 0.96,
      result: 'FCR', sentiment: '중립', urgency: '낮음', duration: 76,
      summary: '상하수도 요금 카드 자동이체 신청 방법 문의 → 시청 홈페이지 신청 경로와 문자 링크로 해결.',
      followup: '자동이체 신청 링크 문자 발송 완료 · 48시간 내 미신청 시 재안내', ticket: '',
      rag: [{ doc: '상하수도 요금·감면 안내', section: '§3.2 자동이체·카드납부', snippet: '시청 홈페이지 > 상하수도 > 요금납부 > 자동이체 신청 — 카드·계좌 모두 신청 가능' }],
      turns: [
        { who: 'system', text: '수신 — 유입 경로 지자체 상하수도 ARS · 발신번호 031-***-4821' },
        { who: 'ai', text: '안녕하세요, 수원시 상하수도 AI 상담입니다. 무엇을 도와드릴까요?' },
        { who: 'caller', text: '상하수도 요금을 카드로 자동납부 신청하려면 어떻게 하나요?' },
        { who: 'system', text: '의도 분류: 상하수도 요금 문의 (신뢰도 0.96) → 라우팅: 지자체 ARS AI 에이전트' },
        { who: 'system', text: '지식베이스 검색: 지식팩 「상하수도 요금·감면 안내」 §3.2 — 근거 1건' },
        { who: 'ai', text: '수원시 상하수도 요금은 시청 홈페이지의 상하수도 > 요금납부 > 자동이체 신청에서 카드와 계좌 모두 신청하실 수 있습니다. 신청 링크를 문자로 보내드릴까요?' },
        { who: 'caller', text: '네, 문자로 보내주세요.' },
        { who: 'ai', text: '방금 등록하신 번호로 링크를 보내드렸습니다. 추가로 도움이 필요하시면 다시 전화 주세요.' },
      ],
      bargeTurns: [
        { who: 'caller', text: '잠깐만요, 카드만 되는 건가요?' },
        { who: 'system', text: '끼어들기: 고객 발화 감지 → AI 발화 즉시 중단 · 재생된 문장까지만 문맥에 커밋' },
        { who: 'ai', text: '카드와 계좌 모두 가능합니다. 방금 보내드린 링크에서 원하시는 방법을 선택하시면 됩니다.' },
      ],
    },
    {
      key: 'device', label: '② 장애·AS 접수 — 무인수납기 카드결제 오류 (오산시청 민원실)',
      source: '지자체 민원 콜센터', number: '031-***-2210', caller: '오산시청 민원실',
      intent: '장애·AS 접수', route: '장애접수 AI → 상담원 연결(기술지원 2선)', confidence: 0.94,
      result: 'TRANSFER', sentiment: '불편', urgency: '높음', duration: 302,
      summary: '지방세 무인수납기 카드결제 오류(E-401) 접수 → 원격 1차 조치 실패 → 기술지원 2선 상담원 연결 + AS 티켓 생성.',
      followup: '기술지원 2선 연결 완료 · 기사 방문 예약 12-17 10:00', ticket: 'AS-20261216-004',
      rag: [{ doc: '무인수납기 장애 대응 매뉴얼', section: '§4-2 E-401 카드리더 오류', snippet: '전원 재부팅 → 카드리더 케이블 재장착 → 지속 시 기술지원 2선 이관·기사 방문' }],
      turns: [
        { who: 'system', text: '수신 — 유입 경로 지자체 민원 콜센터 · 발신번호 031-***-2210' },
        { who: 'ai', text: '안녕하세요, AIDODO 장애접수 AI 상담입니다. 어떤 문제로 연락 주셨나요?' },
        { who: 'caller', text: '민원실에 있는 지방세 무인수납기에서 카드결제가 계속 오류가 나요. 화면에 E-401이 떠 있어요.' },
        { who: 'system', text: '의도 분류: 장애·AS 접수 (신뢰도 0.94) → 라우팅: 장애접수 AI 에이전트' },
        { who: 'system', text: '지식베이스 검색: 지식팩 「무인수납기 장애 대응 매뉴얼」 §4-2 — 근거 1건' },
        { who: 'ai', text: 'E-401은 카드리더 통신 오류입니다. 먼저 단말기 전원을 껐다가 10초 후 다시 켜 주시고, 카드리더 케이블이 단단히 꽂혀 있는지 확인해 주시겠어요?' },
        { who: 'caller', text: '재부팅해 봤는데 계속 E-401이에요.' },
        { who: 'system', text: '원격 1차 조치 실패 — 상담원 연결: 기술지원 2선에 통화 요약 브리핑 후 연결(대기 0:12) · AS 티켓 AS-20261216-004 생성' },
        { who: 'agent', text: '안녕하세요 기술지원 2선입니다. E-401 카드리더 오류로 접수 확인했습니다. 내일 오전 10시에 기사가 방문할 수 있도록 예약 잡아드리겠습니다.' },
        { who: 'caller', text: '네, 10시 좋습니다. 감사합니다.' },
      ],
    },
    {
      key: 'leak', label: '③ 지자체 민원 — 계량기 이후 누수 의심 (용인시 수지구)',
      source: '지자체 상하수도 ARS', number: '010-****-7745', caller: '용인시 수지구 거주(가상)',
      intent: '지자체 민원 접수', route: '지자체 민원 AI → PPR 예외 이관(수도과)', confidence: 0.91,
      result: 'PPR', sentiment: '긴급', urgency: '높음', duration: 263,
      summary: '계량기 이후 누수 의심 신고 — 긴급 출동과 요금 감면 검토가 필요해 PPR 예외 이관(담당자 승인 대기).',
      followup: 'PPR 예외 이관 — 용인시청 수도과 승인 대기 · 긴급 출동 접수 PPR-20261216-012', ticket: 'PPR-20261216-012',
      rag: [{ doc: '상하수도 요금·감면 안내', section: '§5.1 누수 요금 감면', snippet: '계량기 이후 누수는 신고·확인 후 최근 1~2회분 감면 검토 — 담당 부서 승인 필요' }],
      turns: [
        { who: 'system', text: '수신 — 유입 경로 지자체 상하수도 ARS · 발신번호 010-****-7745' },
        { who: 'ai', text: '안녕하세요, 용인시 상하수도 AI 상담입니다. 불편하신 점을 말씀해 주세요.' },
        { who: 'caller', text: '집 수도 계량기 옆에서 물이 새는 것 같아요. 이번 달 요금도 많이 나왔어요.' },
        { who: 'system', text: '의도 분류: 지자체 민원 접수 (신뢰도 0.91) · 긴급도 높음 → 라우팅: 지자체 민원 AI' },
        { who: 'system', text: '지식베이스 검색: 지식팩 「상하수도 요금·감면 안내」 §5.1 — 근거 1건' },
        { who: 'ai', text: '누수가 의심되시면 먼저 계량기 옆 밸브를 잠가 주세요. 누수로 인한 요금 감면은 신고 확인 후 담당 부서 승인이 필요합니다. 지금 바로 출동 요청을 도와드릴까요?' },
        { who: 'caller', text: '네, 오늘 꼭 좀 와주셨으면 좋겠어요.' },
        { who: 'system', text: '긴급 출동 + 요금 감면 검토 필요 — PPR 예외 이관: 담당자(용인시청 수도과) 승인 대기 · 접수번호 PPR-20261216-012' },
        { who: 'ai', text: '접수했습니다. 담당자가 승인하면 문자로 기사 방문 시간을 안내드립니다. 샐 때까지 밸브는 잠가 두시고, 물이 전기 기구에 닿지 않게 조심해 주세요.' },
      ],
    },
    {
      key: 'quote', label: '④ 도입·견적 문의 — 무인수납기 4대 견적 (수원시청 세정과)',
      source: '홈페이지 콜백', number: '031-***-1124', caller: '수원시청 세정과',
      intent: '도입·견적 문의', route: 'CS·영업 5축 티켓 자동 연계', confidence: 0.97,
      result: 'TICKET', sentiment: '중립', urgency: '보통', duration: 214,
      summary: '지방세 무인수납기 4대 도입 견적 요청 → 기관·연락처 확인 후 CS·영업 5축 티켓 자동 생성(CS-20261216-0020), 영업 콘솔 견적 초안 대기.',
      followup: 'CS·영업 5축 티켓 CS-20261216-0020 생성 · 영업 콘솔(/sales/) 견적 초안 → 담당자 통화 12-17 10:00', ticket: 'CS-20261216-0020',
      rag: [{ doc: '도입·견적 패키지 가격표', section: '§1 무인수납기 4대 패키지', snippet: '지방세 무인수납기 · 설치·유지보수 포함 4대 패키지 — 기관별 견적 산출' }],
      turns: [
        { who: 'system', text: '수신 — 유입 경로 홈페이지 콜백 · 발신번호 031-***-1124' },
        { who: 'ai', text: '안녕하세요, AIDODO 도입 상담 AI입니다. 어느 기관에서 연락 주셨나요?' },
        { who: 'caller', text: '수원시청 세정과인데요, 지방세 무인수납기 4대 견적을 받고 싶습니다.' },
        { who: 'system', text: '의도 분류: 도입·견적 문의 (신뢰도 0.97) → 라우팅: CS·영업 5축 티켓 자동 연계' },
        { who: 'system', text: '지식베이스 검색: 지식팩 「도입·견적 패키지 가격표」 §1 — 근거 1건' },
        { who: 'ai', text: '무인수납기 4대 패키지는 설치와 유지보수가 포함되어 기관 환경에 맞춰 견적을 산출합니다. 회신받으실 담당자 이메일과 통화 가능한 시간을 알려주시겠어요?' },
        { who: 'caller', text: '2시 이후면 통화 가능합니다. 이메일은 담당자 메일로 보내주세요.' },
        { who: 'system', text: 'CS·영업 5축 티켓 자동 생성: CS-20261216-0020 → 영업 콘솔(/sales/) 견적 초안 대기 · 담당자 통화 12-17 10:00 예약' },
        { who: 'ai', text: '접수했습니다. 담당자가 견적서와 함께 내일 10시에 연락드릴 예정입니다. 감사합니다.' },
      ],
    },
    {
      key: 'refund', label: '⑤ 환불·클레임 — KR-OFFICE 연 구독 환불 요청 (대표번호)',
      source: '대표번호 1544-7668', number: '010-****-3390', caller: '개인 구독자(가상)',
      intent: '환불·클레임', route: 'PPR 예외 이관 (담당자 승인 대기)', confidence: 0.95,
      result: 'PPR', sentiment: '불편', urgency: '높음', duration: 421,
      summary: 'KR-OFFICE 연간 구독 환불 요청 — 약관상 환불 기준·사용 기간 확인이 필요해 PPR 예외 이관(담당자 승인 대기).',
      followup: 'PPR 예외 이관 — 환불·해지 승인 대기 (PPR-20261216-013) · 1영업일 내 회신', ticket: 'PPR-20261216-013',
      rag: [{ doc: '계약·해지·환불 정책', section: '§2.3 구독 환불 기준', snippet: '결제 후 14일 이내 미사용 전액 환불, 이후 사용 기간 비례 환불 — 담당자 확인 필요' }],
      turns: [
        { who: 'system', text: '수신 — 유입 경로 대표번호 1544-7668 · 발신번호 010-****-3390' },
        { who: 'ai', text: '안녕하세요, 케이알시스 고객센터 AI 상담입니다. 무엇을 도와드릴까요?' },
        { who: 'caller', text: 'KR-OFFICE 연간 구독을 해지하고 환불을 받고 싶습니다. 결제한 지 20일 정도 됐어요.' },
        { who: 'system', text: '의도 분류: 환불·클레임 (신뢰도 0.95) → 라우팅: PPR 예외 이관' },
        { who: 'system', text: '지식베이스 검색: 지식팩 「계약·해지·환불 정책」 §2.3 — 근거 1건' },
        { who: 'ai', text: '구독 환불은 결제 시점과 사용 기간에 따라 기준이 달라 담당자 확인이 필요합니다. 환불 사유와 결제 일자를 확인해서 담당자에게 넘겨드리겠어요.' },
        { who: 'caller', text: '지난달에 결제했고 거의 안 썼어요. 전액 환불이 안 되나요?' },
        { who: 'system', text: '금액·약관 조건 검토 필요 — PPR 예외 이관: 담당자 승인 대기 · 접수번호 PPR-20261216-013' },
        { who: 'ai', text: '환불 기준을 담당자가 검토한 뒤 1영업일 안에 문자로 안내드립니다. 불편을 드려 죄송합니다.' },
      ],
    },
    {
      key: 'kamf', label: '⑥ KAMF 매장 — 예약 가능 여부 문의 (강남본점)',
      source: 'KAMF 매장 대표번호', number: '010-****-1849', caller: '케이알시스 강남본점 문의 고객',
      intent: 'KAMF 매장 문의', route: 'KAMF 매장 AI 에이전트', confidence: 0.93,
      result: 'FCR', sentiment: '만족', urgency: '낮음', duration: 82,
      summary: '케이알시스 강남본점 당일 19시 스파 2인 예약 가능 여부 문의 → 예약 확정 및 확인 문자 발송.',
      followup: '예약 확정 — 강남본점 12-16 19:00 2인 · 안내 문자 발송', ticket: '',
      rag: [{ doc: 'KAMF 매장·예약 안내', section: '§1 강남본점 예약', snippet: '영업 10:00~22:00 · 전화·카카오톡 예약 · 당일 예약 가능 여부 실시간 확인' }],
      turns: [
        { who: 'system', text: '수신 — 유입 경로 KAMF 매장 대표번호 · 발신번호 010-****-1849' },
        { who: 'ai', text: '안녕하세요, 케이알시스 강남본점 AI 안내입니다. 예약이나 매장 이용 문의를 도와드릴게요.' },
        { who: 'caller', text: '오늘 저녁 7시에 두 명 예약 가능한가요?' },
        { who: 'system', text: '의도 분류: KAMF 매장 문의 (신뢰도 0.93) → 라우팅: KAMF 매장 AI 에이전트' },
        { who: 'system', text: '지식베이스 검색: 지식팩 「KAMF 매장·예약 안내」 §1 — 근거 1건' },
        { who: 'ai', text: '네, 오늘 19시 스파 2인 예약 가능합니다. 예약자 성함과 연락처를 알려주시겠어요?' },
        { who: 'caller', text: '김은서, 010-****-1849입니다.' },
        { who: 'ai', text: '예약 확정해 드렸습니다. 오늘 19시에 뵙겠습니다. 예약 확인 문자를 보내드렸습니다.' },
      ],
    },
    {
      key: 'direct', label: '⑦ 담당자 직통 — 세금계산서 담당자 연결 (대표번호)',
      source: '대표번호 1544-7668', number: '010-****-8876', caller: '거래처 담당자(가상)',
      intent: '담당자 직통', route: '부서 직통 라우팅 → 경리팀 (내선 210)', confidence: 0.98,
      result: 'TRANSFER', sentiment: '중립', urgency: '보통', duration: 51,
      summary: '세금계산서 발행 담당자 연결 요청 → 경리팀 직통 라우팅(내선 210)으로 연결, 요약 브리핑 전달.',
      followup: '경리팀 연결 완료 — 통화 요약(세금계산서) 브리핑 전달', ticket: '',
      rag: [],
      turns: [
        { who: 'system', text: '수신 — 유입 경로 대표번호 1544-7668 · 발신번호 010-****-8876' },
        { who: 'ai', text: '안녕하세요, 케이알시스 AI 상담입니다. 무엇을 도와드릴까요?' },
        { who: 'caller', text: '세금계산서 발행 담당자 연결해 주세요.' },
        { who: 'system', text: '의도 분류: 담당자 직통 (신뢰도 0.98) → 라우팅: 경리팀 직통 (내선 210) · 요약 브리핑 전달' },
        { who: 'agent', text: '안녕하세요, 경리팀입니다. 세금계산서 관련 문의로 연결받았습니다. 말씀해 주세요.' },
        { who: 'caller', text: '이번 달 세금계산서 발행 일정이 궁금해서요.' },
        { who: 'agent', text: '네, 이번 달 발행 일정 안내드리겠습니다.' },
      ],
    },
  ];

  function initSimForm() {
    $('simScenario').innerHTML = SIM_SCENARIOS.map(function (s) {
      return '<option value="' + esc(s.key) + '">' + esc(s.label) + '</option>';
    }).join('');
    $('simSource').innerHTML = SOURCES.map(function (s) {
      return '<option value="' + esc(s) + '">' + esc(s) + '</option>';
    }).join('');
    fillScenarioFields();
    $('simScenario').addEventListener('change', fillScenarioFields);
    $('simRun').addEventListener('click', runSimulation);
    $('simClear').addEventListener('click', function () {
      state.simTimer.forEach(function (t) { clearTimeout(t); });
      state.simTimer = [];
      state.simRunning = false;
      $('simTurns').innerHTML = '';
      $('simVerdict').hidden = true;
      $('simStage').setAttribute('data-state', 'idle');
      $('simStatusTitle').textContent = '대기 중 — 전화를 받을 시나리오를 고르세요';
      $('simStatusSub').textContent = '수신 → 의도 분류 → 라우팅 → AI 응대 → 판정 → 구조화 요약';
    });
  }

  function scenarioByKey(key) {
    for (var i = 0; i < SIM_SCENARIOS.length; i++) if (SIM_SCENARIOS[i].key === key) return SIM_SCENARIOS[i];
    return SIM_SCENARIOS[0];
  }

  function fillScenarioFields() {
    var s = scenarioByKey($('simScenario').value);
    $('simSource').value = s.source;
    $('simNumber').value = s.number;
  }

  function resolveSimScenario() {
    var key = $('simScenario').value;
    var base = scenarioByKey(key);
    var custom = ($('simCustom').value || '').trim();
    var sc = Object.assign({}, base, {
      turns: base.turns.map(function (t) { return Object.assign({}, t); }),
      bargeTurns: base.bargeTurns ? base.bargeTurns.map(function (t) { return Object.assign({}, t); }) : null,
      rag: base.rag ? base.rag.slice() : [],
    });
    if (custom) {
      var c = classifyIntent(custom);
      var matched = SIM_SCENARIOS.filter(function (s) { return s.intent === c.intent; })[0] || base;
      if (matched.key !== sc.key) {
        sc = Object.assign({}, matched, {
          turns: matched.turns.map(function (t) { return Object.assign({}, t); }),
          bargeTurns: matched.bargeTurns ? matched.bargeTurns.map(function (t) { return Object.assign({}, t); }) : null,
          rag: matched.rag ? matched.rag.slice() : [],
        });
      }
      sc.intent = c.intent;
      sc.confidence = c.confidence;
      sc.route = c.route;
      // 첫 고객 발화를 입력 문장으로 교체
      var replaced = false;
      for (var i = 0; i < sc.turns.length; i++) {
        if (sc.turns[i].who === 'caller') { sc.turns[i].text = custom; replaced = true; break; }
      }
      if (!replaced) sc.turns.splice(1, 0, { who: 'caller', text: custom });
    }
    return sc;
  }

  var GENERIC_BARGE = [
    { who: 'caller', text: '잠깐만요, 하나만 더 확인할게요.' },
    { who: 'system', text: '끼어들기: 고객 발화 감지 → AI 발화 즉시 중단 · 재생된 문장까지만 문맥에 커밋' },
    { who: 'ai', text: '네, 말씀하세요. 방금 안내드린 내용에서 어느 부분이 더 궁금하신가요?' },
    { who: 'caller', text: '아, 그 부분은 나중에 다시 확인할게요.' },
  ];

  function whoLabel(who) { return who === 'ai' ? 'AI' : who === 'caller' ? '고객' : who === 'agent' ? '상담원' : '시스템'; }

  function appendTurn(turn) {
    var li = document.createElement('li');
    li.className = 'turn ' + turn.who;
    var html = '<span class="who">' + esc(whoLabel(turn.who)) + '</span><span class="txt">';
    if (turn.who === 'system' && /끼어들기|상담원 연결|PPR|CS·영업/.test(turn.text)) {
      html += esc(turn.text).replace('끼어들기', '<b>끼어들기</b>').replace('상담원 연결', '<b>상담원 연결</b>').replace('PPR 예외 이관', '<b>PPR 예외 이관</b>').replace('CS·영업 5축 티켓 자동 생성', '<b>CS·영업 5축 티켓 자동 생성</b>');
    } else {
      html += esc(turn.text);
    }
    html += '</span>';
    li.innerHTML = html;
    $('simTurns').appendChild(li);
  }

  function runSimulation() {
    if (state.simRunning) return;
    state.simTimer.forEach(function (t) { clearTimeout(t); });
    state.simTimer = [];
    state.simRunning = true;

    var sc = resolveSimScenario();
    var source = $('simSource').value || sc.source;
    var number = ($('simNumber').value || '').trim() || sc.number;
    var bargeOn = $('simBarge').checked;
    var turns = sc.turns.slice();
    // 끼어들기: 마지막 AI 마무리 발화 앞에 삽입
    if (bargeOn) {
      var bt = sc.bargeTurns || GENERIC_BARGE;
      var lastAi = -1;
      for (var i = turns.length - 1; i >= 0; i--) { if (turns[i].who === 'ai') { lastAi = i; break; } }
      var at = lastAi > 0 ? lastAi : turns.length;
      Array.prototype.splice.apply(turns, [at, 0].concat(bt));
    }

    $('simTurns').innerHTML = '';
    $('simVerdict').hidden = true;
    $('simStage').setAttribute('data-state', 'running');
    $('simStatusTitle').textContent = '☎ 수신 중… ' + number;
    $('simStatusSub').textContent = '유입 경로 ' + source + ' — 의도 분류 → 라우팅 → AI 응대';

    var STEP = 260;
    turns.forEach(function (t, idx) {
      var tm = setTimeout(function () {
        appendTurn(t);
        if (idx === turns.length - 1) finishSimulation(sc, source, number, turns);
      }, STEP * (idx + 1));
      state.simTimer.push(tm);
    });
  }

  function finishSimulation(sc, source, number, turns) {
    state.simRunning = false;
    state.simTimer = [];
    $('simStage').setAttribute('data-state', 'done');
    $('simStatusTitle').textContent = '통화 종료 — 판정: ' + (RESULT_META[sc.result] || { label: sc.result }).label;
    $('simStatusSub').textContent = '구조화 요약이 수신 통화 내역에 자동 기록되었습니다.';

    var meta = RESULT_META[sc.result] || { label: sc.result, cls: 'muted' };
    var badge = $('simVerdictBadge');
    badge.className = 'badge ' + meta.cls;
    badge.textContent = meta.label;
    $('simVerdictRoute').textContent = '라우팅: ' + sc.route + ' · 신뢰도 ' + Math.round(sc.confidence * 100) + '%';
    $('simVerdictIntent').textContent = sc.intent;
    $('simVerdictSentiment').textContent = sc.sentiment;
    $('simVerdictUrgency').textContent = sc.urgency;
    $('simVerdictFollow').textContent = sc.followup;

    state.seq += 1;
    var newId = 'IN-20261216-' + String(state.seq).padStart(4, '0');
    var time = nowTime();
    var record = {
      id: newId, time: time, source: source, number: number, caller: sc.caller,
      intent: sc.intent, route: sc.route, result: sc.result, sentiment: sc.sentiment, urgency: sc.urgency,
      duration: sc.duration, summary: sc.summary, followup: sc.followup, ticket: sc.ticket,
      rag: sc.rag, callerLine: (turns.filter(function (t) { return t.who === 'caller'; })[0] || {}).text || '',
      transcript: turns.map(function (t) { return { who: t.who, text: t.text }; }),
      simulated: true,
    };
    state.calls.unshift(record);

    var structured = {
      call_id: newId,
      received_at: time,
      source: source,
      intent: sc.intent,
      route: sc.route,
      fcr: sc.result === 'FCR',
      result: meta.label,
      sentiment: sc.sentiment,
      urgency: sc.urgency,
      summary: sc.summary,
      next_action: sc.followup,
      ticket: sc.ticket || null,
      handling_sec: sc.duration,
      deal_with: sc.result === 'FCR' ? 'AI 자동 해결' : sc.result === 'TRANSFER' ? '사람 상담원 연결' : sc.result === 'PPR' ? 'PPR 담당자 승인 대기' : sc.result === 'TICKET' ? 'CS·영업 5축 티켓' : sc.result === 'CALLBACK' ? '콜백 예약' : '부재중 처리',
      rag_citations: sc.rag.map(function (r) { return r.doc + ' ' + r.section; }),
    };
    $('simJson').textContent = JSON.stringify(structured, null, 2);
    $('simVerdict').hidden = false;

    renderKpis();
    renderDists();
    renderTable();
  }

  $('btnResetSim').addEventListener('click', function () {
    state.calls = SEED_CALLS.map(function (c) { return Object.assign({}, c); });
    state.seq = 28;
    renderKpis(); renderDists(); renderTable();
  });

  /* ───────────────────────── 사이드바 활성 표시 ───────────────────────── */
  function initScrollSpy() {
    var links = Array.prototype.slice.call(document.querySelectorAll('#sideNav a[data-nav]'));
    var sections = links.map(function (a) { return document.getElementById(a.getAttribute('data-nav')); });
    function setActive(id) {
      links.forEach(function (a) { a.classList.toggle('active', a.getAttribute('data-nav') === id); });
    }
    links.forEach(function (a) {
      a.addEventListener('click', function () { setActive(a.getAttribute('data-nav')); });
    });
    if ('IntersectionObserver' in window) {
      var io = new IntersectionObserver(function (entries) {
        entries.forEach(function (en) {
          if (en.isIntersecting) setActive(en.target.id);
        });
      }, { rootMargin: '-30% 0px -60% 0px', threshold: 0 });
      sections.forEach(function (s) { if (s) io.observe(s); });
    }
  }

  /* ───────────────────────── API 상태 배지 ───────────────────────── */
  function initApiPill() {
    var el = $('pillApi');
    if (location.hostname !== 'cloud.aidodo.kr') {
      el.innerHTML = '<b>데이터</b> 내장 시연';
      return;
    }
    fetch('https://api.aidodo.kr/v1/cs-suite/health', { credentials: 'omit' })
      .then(function (r) { return r.json(); })
      .then(function (j) {
        if (j && j.ok) {
          el.className = 'pill ok';
          el.innerHTML = '<b>CS API</b> 연결됨 v' + esc(j.version || '1.0.0');
        } else {
          el.className = 'pill warn';
          el.innerHTML = '<b>데이터</b> 시연 모드';
        }
      })
      .catch(function () {
        el.className = 'pill warn';
        el.innerHTML = '<b>데이터</b> 시연 모드';
      });
  }

  /* ═══════════════════════ 웹 AI 음성 통화 (Web AI Call) ═══════════════════════
   * 마이크로 말하면 AI가 목소리로 답하는 실시간 통화.
   *   ① OpenAI Realtime(WebRTC) — ephemeral 세션이 오면 브라우저가 직접 양방향 음성 연결
   *   ② 폴백 — 브라우저 Web Speech(ko-KR) 인식 + /v1/in-call/voice-turn(지식베이스) + 음성합성
   *   ③ 마이크가 없어도 입력창으로 같은 통화를 한다(같은 API·같은 목소리)
   * 통화를 끝내면 /v1/in-call/complete 로 구조화 요약을 받아 통화 내역·KPI 에 즉시 반영하고,
   * 필요하면 CS 콘솔 접수(CS-번호)까지 보낸다. 실제 발신·과금 없음(시연).
   */
  var WC_API = (function () {
    var stored = '';
    try { stored = localStorage.getItem('aidodo.in_call.api') || ''; } catch (e) { stored = ''; }
    var fromQuery = (urlParams.get('api') || '').trim();
    if (fromQuery) {
      stored = fromQuery.replace(/\/+$/, '');
      try { localStorage.setItem('aidodo.in_call.api', stored); } catch (e) {}
    }
    return (stored || 'https://api.aidodo.kr').replace(/\/+$/, '');
  })();

  var WC = {
    running: false,
    state: 'idle',
    mode: null,
    session: null,
    history: [],
    queue: [],
    callId: null,
    startMs: 0,
    timerId: null,
    rec: null,
    listening: false,
    speaking: false,
    spokenText: '',
    speakTimer: null,
    pc: null,
    dc: null,
    micStream: null,
    audioEl: null,
    busy: false,
    ttsOn: true,
    autoListen: true,
    summary: null,
    recordId: null,
    ticket: null,
    liveEngine: null,
    liveRemain: 0,
  };

  var WC_STATE_TEXT = {
    idle: ['대기 — 「📞 AI 통화 시작」을 누르면 연결됩니다', '마이크 → AI 음성 답변 → 통화 후 요약 · CS 접수'],
  };

  function wcEls() {
    return {
      stage: $('panelWebcall'),
      title: $('wcStatusTitle'),
      sub: $('wcStatusSub'),
      chip: $('wcStateChip'),
      badge: $('wcModeBadge'),
      timer: $('wcTimer'),
      turns: $('wcTurns'),
      interim: $('wcInterim'),
      input: $('wcInput'),
      send: $('wcSend'),
      start: $('wcStart'),
      end: $('wcEnd'),
      stop: $('wcStop'),
      live: $('wcLive'),
      summary: $('wcSummary'),
    };
  }

  function wcSet(state, title, sub) {
    var e = wcEls();
    WC.state = state;
    if (e.stage) e.stage.setAttribute('data-wc-state', state);
    if (e.title && title) e.title.textContent = title;
    if (e.sub && sub) e.sub.textContent = sub;
    if (e.chip) {
      e.chip.textContent = state === 'idle' ? '통화 전'
        : state === 'connecting' ? '연결 중'
        : state === 'listening' ? '듣는 중'
        : state === 'thinking' ? 'AI 응답 생성'
        : state === 'speaking' ? 'AI 말하는 중'
        : state === 'ended' ? '통화 종료'
        : state === 'error' ? '오류' : '통화 전';
    }
  }

  function wcTurn(who, text) {
    var e = wcEls();
    if (!e.turns) return;
    var li = document.createElement('li');
    li.className = 'turn ' + (who || 'system');
    var label = who === 'ai' ? 'AI' : who === 'caller' ? '고객' : who === 'agent' ? '상담원' : '시스템';
    li.innerHTML = '<span class="who">' + esc(label) + '</span><span class="txt">' + esc(text) + '</span>';
    e.turns.appendChild(li);
    e.turns.scrollTop = e.turns.scrollHeight;
  }

  function wcWave() {
    var box = $('wcWave');
    if (!box || box.childNodes.length) return;
    var html = '';
    for (var i = 0; i < 34; i++) html += '<i></i>';
    box.innerHTML = html;
  }

  /* ── 음성합성(브라우저 TTS) — 마이크 없이도 "목소리로 답하는 AI"를 만드는 부분 ── */
  function wcPickVoice() {
    if (!('speechSynthesis' in window)) return null;
    var voices = [];
    try { voices = window.speechSynthesis.getVoices() || []; } catch (e) { voices = []; }
    if (!voices.length) return null;
    var ko = voices.filter(function (v) { return /ko([-_]?KR)?$/i.test(v.lang) || /Korean/i.test(v.name); });
    var pick = ko.filter(function (v) { return /female|여성|Yuna|SunHi|Google/i.test(v.name); })[0] || ko[0];
    return pick || null;
  }

  function wcStopSpeaking(mark) {
    WC.spokenText = '';
    if (WC.speakTimer) { clearTimeout(WC.speakTimer); WC.speakTimer = null; }
    try { window.speechSynthesis.cancel(); } catch (e) {}
    if (WC.speaking) {
      WC.speaking = false;
      if (mark && WC.running) wcTurn('system', '끼어들기 — 고객 발화 감지 → AI 발화 즉시 중단(재생된 문장까지만 문맥에 커밋)');
    }
  }

  function wcSpeak(text) {
    WC.spokenText = String(text || '');
    if (!WC.ttsOn || !text || !('speechSynthesis' in window)) return false;
    try {
      window.speechSynthesis.cancel();
      var u = new SpeechSynthesisUtterance(String(text));
      u.lang = 'ko-KR';
      u.rate = 1.02;
      u.pitch = 1;
      var v = wcPickVoice();
      if (v) u.voice = v;
      u.onstart = function () {
        WC.speaking = true;
        if (WC.running) wcSet('speaking', '🤖 AI가 말하는 중', '끼어들어 말하거나 입력하면 즉시 멈춥니다(끼어들기)');
      };
      u.onend = u.onerror = function () {
        if (WC.speakTimer) { clearTimeout(WC.speakTimer); WC.speakTimer = null; }
        WC.speaking = false;
        if (WC.running) wcSet('listening', '🎙️ 듣는 중', '말씀하세요 — AI가 듣고 있습니다');
      };
      window.speechSynthesis.speak(u);
      WC.speaking = true;
      wcSet('speaking', '🤖 AI가 말하는 중', '끼어들어 말하거나 입력하면 즉시 멈춥니다(끼어들기)');
      // 음성 목록이 없거나 onend 가 오지 않는 환경(헤드리스 등)에서 상태가 멈추지 않게 안전장치.
      WC.speakTimer = setTimeout(function () {
        WC.speaking = false;
        if (WC.running && WC.state === 'speaking') wcSet('listening', '🎙️ 듣는 중', '말씀하세요 — AI가 듣고 있습니다');
      }, Math.min(30000, 1400 + String(text).length * 95));
      return true;
    } catch (e) {
      WC.speaking = false;
      return false;
    }
  }

  /* ── 마이크 인식(Web Speech) ── */
  function wcStartSpeech() {
    WC.mode = 'webspeech';
    var SR = window.SpeechRecognition || window.webkitSpeechRecognition;
    var e = wcEls();
    if (e.badge) { e.badge.className = 'badge blue'; e.badge.textContent = 'Web Speech + voice-turn'; }
    if (!SR) {
      wcTurn('system', '이 브라우저는 실시간 음성인식을 지원하지 않습니다 — 입력창으로 통화합니다(AI 답변은 목소리로 들립니다).');
      wcSet('listening', '🎙️ 직접 입력 모드', '마이크 인식 미지원 — 아래 입력창에 말하듯 입력하세요');
      wcGreet();
      return;
    }
    var rec = new SR();
    rec.lang = 'ko-KR';
    rec.continuous = true;
    rec.interimResults = true;
    rec.onstart = function () {
      WC.listening = true;
      if (WC.running && !WC.busy) wcSet('listening', '🎙️ 듣는 중', '말씀하세요 — AI가 듣고 있습니다');
    };
    rec.onresult = function (ev) {
      var finalText = '';
      var interim = '';
      for (var i = ev.resultIndex; i < ev.results.length; i++) {
        var r = ev.results[i];
        if (r.isFinal) finalText += r[0].transcript;
        else interim += r[0].transcript;
      }
      if (e.interim) {
        e.interim.hidden = !interim;
        e.interim.textContent = interim ? '“' + interim + '”' : '';
      }
      if (finalText.trim()) {
        if (e.interim) { e.interim.hidden = true; e.interim.textContent = ''; }
        wcSendTurn(finalText.trim(), 'voice');
      }
    };
    rec.onerror = function (ev) {
      WC.listening = false;
      if (ev.error === 'not-allowed' || ev.error === 'service-not-allowed') {
        wcTurn('system', '마이크 권한이 거부되었습니다 — 입력창으로 통화를 이어갈 수 있어요.');
        wcSet('listening', '🎙️ 직접 입력 모드', '마이크 권한 없음 — 아래 입력창으로 대화하세요');
      } else if (ev.error !== 'no-speech' && ev.error !== 'aborted') {
        wcTurn('system', '음성인식 오류(' + ev.error + ') — 입력창으로 계속할 수 있습니다.');
      }
    };
    rec.onend = function () {
      WC.listening = false;
      if (WC.running && WC.autoListen && !WC.speaking && !WC.busy) {
        try { rec.start(); } catch (err) {}
      }
    };
    WC.rec = rec;
    try { rec.start(); } catch (err) {}
    wcSet('listening', '🎙️ 듣는 중', '말씀하세요 — AI가 듣고 있습니다');
    wcGreet();
  }

  function wcGreet() {
    var s = WC.session || {};
    var greeting = s.greeting || '안녕하세요, 케이알시스 AIDODO 상담 AI입니다. 어떤 문제로 연락 주셨나요?';
    wcTurn('ai', greeting);
    WC.history.push({ role: 'ai', text: greeting });
    wcSpeak(greeting);
  }

  /* ── OpenAI Realtime(WebRTC) — 세션이 오면 브라우저가 직접 양방향 음성 연결 ── */
  function wcStartRealtime(session) {
    return new Promise(function (resolve, reject) {
      if (!session || !session.client_secret || !session.webrtc) { reject(new Error('no_secret')); return; }
      if (!navigator.mediaDevices || !navigator.mediaDevices.getUserMedia) { reject(new Error('no_mic_api')); return; }
      var e = wcEls();
      navigator.mediaDevices.getUserMedia({ audio: { echoCancellation: true, noiseSuppression: true } })
        .then(function (stream) {
          WC.micStream = stream;
          var pc = new RTCPeerConnection();
          WC.pc = pc;
          var audioEl = new Audio();
          audioEl.autoplay = true;
          audioEl.setAttribute('playsinline', '');
          WC.audioEl = audioEl;
          pc.ontrack = function (ev) {
            audioEl.srcObject = ev.streams[0];
            audioEl.play && audioEl.play().catch(function () {});
          };
          stream.getTracks().forEach(function (t) { pc.addTrack(t, stream); });
          var dc = pc.createDataChannel(session.webrtc.events_channel || 'oai-events');
          WC.dc = dc;
          dc.onmessage = function (ev) {
            var msg = null;
            try { msg = JSON.parse(ev.data); } catch (err) { return; }
            if (!msg || !msg.type) return;
            if (msg.type === 'response.audio_transcript.delta' && msg.delta) {
              WC.spokenText += msg.delta;
            } else if (msg.type === 'response.audio_transcript.done' && msg.transcript) {
              wcTurn('ai', msg.transcript);
              WC.history.push({ role: 'ai', text: msg.transcript });
            } else if (msg.type === 'conversation.item.input_audio_transcription.completed' && msg.transcript) {
              wcTurn('caller', msg.transcript);
              WC.history.push({ role: 'caller', text: msg.transcript });
            } else if (msg.type === 'input_audio_buffer.speech_started') {
              WC.spokenText = '';
              wcTurn('system', '끼어들기 — 고객 발화 감지 → AI 응답 즉시 중단');
            } else if (msg.type === 'response.created') {
              if (e.badge) { e.badge.className = 'badge ok'; e.badge.textContent = 'Realtime WebRTC'; }
              wcSet('speaking', '🤖 AI가 말하는 중', '끼어들면 즉시 멈춥니다(끼어들기)');
            } else if (msg.type === 'response.done') {
              wcSet('listening', '🎙️ 듣는 중', '말씀하세요 — AI가 듣고 있습니다');
            } else if (msg.type === 'error') {
              wcTurn('system', 'Realtime 오류: ' + ((msg.error && msg.error.message) || 'unknown'));
            }
          };
          pc.onconnectionstatechange = function () {
            if (pc.connectionState === 'failed' || pc.connectionState === 'disconnected') {
              if (WC.running && WC.mode === 'realtime') {
                wcTurn('system', 'Realtime 연결이 끊겨 브라우저 음성인식 + voice-turn 으로 자동 전환합니다.');
                try { pc.close(); } catch (err) {}
                wcStartSpeech();
              }
            }
          };
          return pc.createOffer()
            .then(function (offer) {
              return pc.setLocalDescription(offer).then(function () { return offer; });
            })
            .then(function (offer) {
              return fetch(session.webrtc.sdp_endpoint, {
                method: 'POST',
                headers: { Authorization: 'Bearer ' + session.client_secret, 'Content-Type': 'application/sdp' },
                body: offer.sdp,
              }).then(function (res) {
                if (!res.ok) throw new Error('sdp_' + res.status);
                return res.text();
              });
            })
            .then(function (answer) {
              return pc.setRemoteDescription({ type: 'answer', sdp: answer });
            })
            .then(function () {
              WC.mode = 'realtime';
              if (e.badge) { e.badge.className = 'badge ok'; e.badge.textContent = 'Realtime WebRTC'; }
              wcTurn('system', 'OpenAI Realtime 세션 연결 — 마이크 음성이 양방향으로 오갑니다(서버 VAD · 끼어들기).');
              wcSet('listening', '🎙️ 듣는 중', '말씀하세요 — AI가 실시간으로 듣고 있습니다');
              resolve();
            });
        })
        .catch(function (err) { reject(err); });
    });
  }

  /* ── 턴 전송 — 음성·입력 공통. 폴백 모드의 심장 ── */
  function wcSendTurn(text, via) {
    text = String(text || '').trim();
    if (!text || !WC.running) return;
    // 🎙️ AIDODO Voice 세션 중이면 같은 소켓에 텍스트 턴으로 보낸다(마이크 없이도 같은 통화).
    if (WC.mode === 'gemini-live' && WC.liveEngine) {
      wcLiveTranscriptClose();
      wcTurn('caller', text);
      WC.history.push({ role: 'caller', text: text });
      if (!WC.liveEngine.sendText(text)) wcTurn('system', 'AIDODO Voice 세션이 아직 준비되지 않았습니다 — 잠시 후 다시 시도해 주세요.');
      return;
    }
    if (WC.busy) {
      WC.queue.push(text);
      wcTurn('system', '말씀 대기 — 앞 답변이 끝나면 바로 이어서 답합니다');
      return;
    }
    // AI가 말하는 중에 끼어들면 즉시 멈춘다(끼어들기). 방금 AI가 한 말을 마이크가 되받은 경우는 버린다.
    if (WC.speaking) {
      if (WC.spokenText && wcSimilar(text, WC.spokenText) > 0.6) return;
      wcStopSpeaking(true);
    }
    wcTurn('caller', text);
    WC.history.push({ role: 'caller', text: text });
    WC.busy = true;
    wcSet('thinking', '… AI가 답을 만드는 중', '지식팩에서 근거를 찾고 통화할 말로 정리합니다');

    var body = {
      tenant: tenant,
      call_id: WC.callId,
      history: WC.history.slice(0, -1).slice(-14),
      user_text: text,
    };
    fetch(WC_API + '/v1/in-call/voice-turn', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify(body),
    })
      .then(function (res) {
        return res.json().then(function (j) { return { status: res.status, body: j }; }).catch(function () { return { status: res.status, body: null }; });
      })
      .then(function (out) {
        WC.busy = false;
        if (!out.body || out.body.ok === false) throw new Error((out.body && out.body.error) || ('HTTP ' + out.status));
        var b = out.body;
        WC.history.push({ role: 'ai', text: b.reply });
        wcTurn('ai', b.reply);
        wcMeta(b);
        if (via === 'voice') wcSpeak(b.reply);
        else if (!wcSpeak(b.reply)) wcSet('listening', '🎙️ 듣는 중', '말씀하세요 — AI가 듣고 있습니다');
        if (WC.queue.length) wcSendTurn(WC.queue.shift(), 'queue');
      })
      .catch(function (err) {
        WC.busy = false;
        wcTurn('system', 'AI 응답 실패(' + (err && err.message ? err.message : 'network') + ') — 다시 말씀해 주시거나 입력창으로 보내 주세요.');
        wcSet('listening', '🎙️ 듣는 중', '말씀하세요 — AI가 듣고 있습니다');
        if (WC.queue.length) wcSendTurn(WC.queue.shift(), 'queue');
      });
  }

  function wcMeta(b) {
    var e = wcEls();
    if (e.live) e.live.hidden = false;
    if ($('wcIntent')) $('wcIntent').textContent = b.intent + (b.confidence ? ' ' + Math.round(b.confidence * 100) + '%' : '');
    if ($('wcRag')) $('wcRag').textContent = (b.rag && b.rag.length) ? b.rag[0].doc + ' ' + b.rag[0].section : '근거 없음(되묻기)';
    if ($('wcSource')) $('wcSource').textContent = (b.source === 'gemini' ? 'AI 응답' : '규칙 폴백') + (b.elapsed_ms ? ' ' + b.elapsed_ms + 'ms' : '');
  }

  function wcSimilar(a, b) {
    var x = String(a || '').replace(/\s+/g, '');
    var y = String(b || '').replace(/\s+/g, '');
    if (!x || !y) return 0;
    var grams = {};
    for (var i = 0; i < x.length - 1; i++) {
      var g = x.slice(i, i + 2);
      grams[g] = (grams[g] || 0) + 1;
    }
    var hit = 0;
    for (var j = 0; j < y.length - 1; j++) {
      var h = y.slice(j, j + 2);
      if (grams[h]) { hit++; grams[h]--; }
    }
    return (2 * hit) / Math.max(1, x.length + y.length - 2);
  }

  function wcTimerStart() {
    WC.startMs = Date.now();
    if (WC.timerId) clearInterval(WC.timerId);
    WC.timerId = setInterval(function () {
      var sec = Math.round((Date.now() - WC.startMs) / 1000);
      if ($('wcTimer')) $('wcTimer').textContent = fmtDur(sec);
      var chip = $('wcStateChip');
      if (chip && WC.running) chip.textContent = '통화 중 ' + fmtDur(sec);
    }, 500);
  }
  function wcTimerStop() {
    if (WC.timerId) clearInterval(WC.timerId);
    WC.timerId = null;
  }

  function wcResetStage() {
    var e = wcEls();
    if (e.turns) e.turns.innerHTML = '';
    if (e.interim) { e.interim.hidden = true; e.interim.textContent = ''; }
    if (e.summary) e.summary.hidden = true;
    if (e.live) e.live.hidden = true;
    if (e.timer) e.timer.textContent = '00:00';
    var out = $('wcTicketOut');
    if (out) { out.hidden = true; out.textContent = ''; out.className = 'wc-ticket-out'; }
    var btn = $('wcTicketBtn');
    if (btn) { btn.disabled = false; btn.hidden = false; }
  }

  /* ── AIDODO Voice 자막(증분) — 같은 화자가 이어 말하는 조각은 한 줄로 붙인다 ── */
  function wcLiveTranscript(who, text) {
    if (!text) return;
    var e = wcEls();
    var last = e.turns ? e.turns.lastElementChild : null;
    if (last && last.getAttribute('data-live') === 'open' && last.classList.contains(who)) {
      var tx = last.querySelector('.txt');
      if (tx) tx.textContent += text;
      if (e.turns) e.turns.scrollTop = e.turns.scrollHeight;
    } else {
      wcTurn(who, text);
      last = e.turns ? e.turns.lastElementChild : null;
      if (last) last.setAttribute('data-live', 'open');
    }
  }
  function wcLiveTranscriptClose() {
    var e = wcEls();
    var last = e.turns ? e.turns.lastElementChild : null;
    if (last && last.getAttribute('data-live') === 'open') last.setAttribute('data-live', 'done');
  }

  /* ── 통화 시작 — ① BPO 공용 AIDODO Voice(우선) ② 기존 OpenAI Realtime/voice-turn 폴백 ── */
  function wcStart() {
    if (WC.running) return;
    wcResetStage();
    wcWave();
    WC.running = true;
    WC.busy = false;
    WC.queue = [];
    WC.history = [];
    WC.summary = null;
    WC.recordId = null;
    WC.ticket = null;
    WC.liveEngine = null;
    WC.ttsOn = $('wcTts') ? $('wcTts').checked : true;
    WC.autoListen = $('wcAuto') ? $('wcAuto').checked : true;
    WC.callId = 'WC-' + Date.now().toString(36).toUpperCase();
    WC.mode = null;
    var number = ($('wcNumber').value || '').trim();
    wcTimerStart();
    $('wcStart').disabled = true;
    $('wcEnd').disabled = false;
    $('wcStop').disabled = false;
    $('wcInput').disabled = false;
    $('wcSend').disabled = false;
    try { $('wcInput').focus(); } catch (err) {}
    wcSet('connecting', '☎ 연결 중…', 'AIDODO Voice 세션을 여는 중입니다(안 되면 기존 웹 AI 음성 통화로 자동 폴백)');
    wcTurn('system', '수신 — 웹 AI 음성 통화 · 발신번호 ' + (number || '미입력') + ' · 통화 ID ' + WC.callId);
    wcStartGeminiLive().then(function (r) {
      if (r && r.ok) return;
      if (!WC.running) return;
      wcTurn('system', 'AIDODO Voice 연결 불가(' + ((r && r.reason) || 'unavailable') + ') → 기존 웹 AI 음성 통화 경로(OpenAI Realtime → 지식베이스)로 자동 전환합니다.');
      wcStartLegacy();
    });
  }

  /* ── BPO 공용 AIDODO Voice (/v1/bpo/live/ws · direction=inbound · workflow=inbound) ── */
  function wcStartGeminiLive() {
    return new Promise(function (resolve) {
      if (!window.BpoLiveVoice || !window.BpoLiveVoice.createEngine) { resolve({ ok: false, reason: 'live_widget_missing' }); return; }
      var settled = false;
      function settle(v) { if (settled) return; settled = true; resolve(v); }
      var eng = window.BpoLiveVoice.createEngine({
        api: WC_API, direction: 'inbound', workflow: 'inbound', lang: 'ko', tenant: tenant,
        onEvent: function (ev) {
          var e = wcEls();
          if (ev.type === 'ready') {
            WC.mode = 'gemini-live';
            WC.voiceLabel = ev.voice_label || 'AIDODO Voice';
            WC.liveEngine = eng;
            if (e.badge) { e.badge.className = 'badge ok'; e.badge.textContent = (ev.voice_label || 'AIDODO Voice'); e.badge.title = 'workflow=' + (ev.workflow || 'inbound') + ' · 실제 전화망 미연결 웹 시연'; }
            if (e.interim) { e.interim.hidden = true; e.interim.textContent = ''; }
            wcSet('listening', '🎙️ 듣는 중 — 말씀하세요', 'AIDODO Voice (웹 시연 · 실제 전화망 미연결 · 최대 2분)');
            wcTurn('system', 'AIDODO Voice 세션 연결 — 마이크 음성이 양방향으로 오갑니다(끼어들기 · 최대 2분). 실제 전화망 미연결 웹 시연입니다.' + (ev.rate_remaining !== undefined ? ' 남은 횟수 ' + ev.rate_remaining + '/' + ev.rate_limit_per_hour : ''));
            settle({ ok: true });
          } else if (ev.type === 'mic_denied') {
            wcTurn('system', '마이크를 쓸 수 없어 입력창으로 이어갑니다(' + (ev.code || 'mic') + '). 주소창의 마이크 권한을 허용하면 음성으로 말할 수 있습니다.');
          } else if (ev.type === 'transcript') {
            wcLiveTranscript(ev.role === 'user' ? 'caller' : 'ai', ev.text);
            WC.history.push({ role: ev.role === 'user' ? 'caller' : 'ai', text: ev.text });
            if (WC.running) wcSet(ev.role === 'assistant' ? 'speaking' : 'listening',
              ev.role === 'assistant' ? '🤖 AI가 말하는 중' : '🎙️ 듣는 중',
              ev.role === 'assistant' ? 'AI가 말하고 있습니다 — ' + (WC.voiceLabel || 'AIDODO Voice') : '말씀하세요 — AI가 듣고 있습니다');
          } else if (ev.type === 'turn_complete' || ev.type === 'interrupted') {
            wcLiveTranscriptClose();
            if (WC.running && WC.mode === 'gemini-live') wcSet('listening', '🎙️ 듣는 중', '말씀하세요 — AI가 듣고 있습니다');
          } else if (ev.type === 'tick-ui' || ev.type === 'tick') {
            if (ev.elapsed_seconds !== undefined && $('wcTimer')) $('wcTimer').textContent = fmtDur(ev.elapsed_seconds);
          } else if (ev.type === 'model_fallback') {
            wcTurn('system', '음성 엔진 자동 전환(백업) — 통화는 그대로 이어집니다.');
          } else if (ev.type === 'notice') {
            wcTurn('system', ev.message || '');
          } else if (ev.type === 'error') {
            if (!settled) { settle({ ok: false, reason: (ev.code || 'error') + ' ' + (ev.message || '') }); try { eng.stop(); } catch (err) {} }
            else wcTurn('system', 'AIDODO Voice 오류: ' + (ev.message || ev.code || 'unknown'));
          } else if (ev.type === 'ended') {
            if (!settled) { settle({ ok: false, reason: ev.reason || 'ended' }); return; }
            if (WC.running && WC.mode === 'gemini-live') {
              WC.liveEngine = null;
              wcTurn('system', ev.reason === 'max_duration' ? '2분 제한 시간이 되어 AIDODO Voice 세션을 자동 종료했습니다.' : 'AIDODO Voice 세션이 종료되었습니다(' + (ev.reason || 'ended') + ').');
              wcEnd();
            }
          }
        }
      });
      eng.start();
      setTimeout(function () { if (!settled) { settle({ ok: false, reason: 'timeout' }); try { eng.stop(); } catch (err) {} } }, 15000);
    });
  }

  /* ── 기존 경로(폴백): OpenAI Realtime → Web Speech + voice-turn ── */
  function wcStartLegacy() {
    wcSet('connecting', '☎ 연결 중…', 'AI 상담 세션을 여는 중입니다(OpenAI Realtime 우선, 안 되면 자동 폴백)');

    fetch(WC_API + '/v1/in-call/realtime-session', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ tenant: tenant, locale: 'ko-KR' }),
    })
      .then(function (res) { return res.json(); })
      .then(function (s) {
        WC.session = s || {};
        if (s && s.mode === 'realtime') {
          return wcStartRealtime(s).catch(function (err) {
            wcTurn('system', 'Realtime 연결 실패(' + (err && err.message) + ') → 브라우저 음성인식 + voice-turn 으로 자동 전환(끼어들기 유지)');
            wcStartSpeech();
          });
        }
        wcTurn('system', 'Realtime 세션 없음(' + ((s && s.reason) || 'fallback') + ') → 브라우저 한국어 음성인식 + 지식베이스(voice-turn) + 음성합성으로 통화합니다.');
        wcStartSpeech();
      })
      .catch(function (err) {
        wcTurn('system', 'API 응답 없음(' + (err && err.message ? err.message : 'network') + ') — ' + WC_API + ' 연결을 확인해 주세요.');
        wcSet('error', '연결 실패 — API 응답 없음', '네트워크·API 상태를 확인한 뒤 「다시 통화」로 시도해 주세요');
        $('wcStart').disabled = false;
        $('wcEnd').disabled = true;
        $('wcStop').disabled = true;
        $('wcInput').disabled = true;
        $('wcSend').disabled = true;
        WC.running = false;
        wcTimerStop();
      });
  }

  /* ── 통화 종료 → 요약 → 통화 내역 반영 ── */
  function wcEnd() {
    if (!WC.running) return;
    WC.running = false;
    if (WC.liveEngine) { var _le = WC.liveEngine; WC.liveEngine = null; try { _le.stop(); } catch (e) {} }
    var dur = Math.max(1, Math.round((Date.now() - WC.startMs) / 1000));
    wcTimerStop();
    wcStopSpeaking(false);
    if (WC.rec) { try { WC.rec.onend = null; WC.rec.stop(); } catch (e) {} }
    if (WC.dc) { try { WC.dc.close(); } catch (e) {} }
    if (WC.pc) { try { WC.pc.close(); } catch (e) {} }
    if (WC.micStream) { try { WC.micStream.getTracks().forEach(function (t) { t.stop(); }); } catch (e) {} }
    if (WC.audioEl) { try { WC.audioEl.srcObject = null; } catch (e) {} }
    WC.busy = false;
    WC.queue = [];
    $('wcStart').disabled = true;
    $('wcEnd').disabled = true;
    $('wcStop').disabled = true;
    $('wcInput').disabled = true;
    $('wcSend').disabled = true;
    wcSet('ended', '통화 종료 — 요약을 만드는 중', '의도·근거·후속조치를 정리해 통화 내역에 기록합니다');
    $('wcTimer').textContent = fmtDur(dur);

    var startedAt = new Date(WC.startMs).toISOString();
    var number = ($('wcNumber').value || '').trim();
    var contact = ($('wcContact').value || '').trim();

    fetch(WC_API + '/v1/in-call/complete', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({
        tenant: tenant,
        call_id: WC.callId,
        started_at: startedAt,
        ended_at: new Date().toISOString(),
        duration_sec: dur,
        number: number,
        contact: contact,
        source: '웹 AI 음성 통화',
        history: WC.history,
      }),
    })
      .then(function (res) { return res.json(); })
      .then(function (payload) {
        if (!payload || !payload.summary) throw new Error('no_summary');
        wcApplySummary(payload.summary, payload, dur);
      })
      .catch(function (err) {
        var local = wcLocalSummary(dur);
        wcTurn('system', '요약 API 실패(' + (err && err.message ? err.message : 'network') + ') — 브라우저에서 만든 요약으로 통화 내역에 기록합니다.');
        wcApplySummary(local, { summary: local, intake: { recommended: false }, cs: { state: 'unavailable' } }, dur);
      });
  }

  function wcLocalSummary(dur) {
    var callerText = WC.history.filter(function (h) { return h.role === 'caller'; }).map(function (h) { return h.text; }).join(' ');
    var aiText = WC.history.filter(function (h) { return h.role === 'ai'; }).map(function (h) { return h.text; });
    var cls = classifyIntent(callerText || aiText.join(' '));
    return {
      call_id: WC.callId,
      received_at: new Date(WC.startMs).toISOString(),
      duration_sec: dur,
      source: '웹 AI 음성 통화',
      intent: cls.intent,
      category: '기타 문의',
      sentiment: '중립',
      urgency: '보통',
      summary: (callerText ? '고객: ' + callerText.slice(0, 160) : '고객 발화 없음') + (aiText.length ? ' → AI 안내: ' + aiText[aiText.length - 1].slice(0, 120) : ''),
      next_action: '담당자 확인 후 회신',
      needs_ticket: false,
      ppr: false,
      rag: [],
      turns: WC.history.length,
      demo: true,
      demo_note: 'API 응답 없이 브라우저에서 만든 요약(시연)',
    };
  }

  function wcResultOf(summary) {
    if (summary.ppr) return 'PPR';
    if (summary.needs_ticket) return 'TICKET';
    return 'FCR';
  }

  function wcApplySummary(summary, payload, dur) {
    WC.summary = summary;
    var result = wcResultOf(summary);
    var meta = RESULT_META[result] || { label: result, cls: 'muted' };
    var badge = $('wcSumBadge');
    if (badge) { badge.className = 'badge ' + meta.cls; badge.textContent = meta.label; }
    var route = summary.needs_ticket
      ? (summary.ppr ? '라우팅: PPR 예외 이관 · 담당자 승인 대기' : '라우팅: CS 접수 → 담당자 처리(영업 견적 초안 연계)')
      : '라우팅: AI 자동 해결(FCR)';
    if ($('wcSumRoute')) $('wcSumRoute').textContent = route;
    if ($('wcSumIntent')) $('wcSumIntent').textContent = summary.intent || '–';
    if ($('wcSumSentiment')) $('wcSumSentiment').textContent = summary.sentiment || '–';
    if ($('wcSumUrgency')) $('wcSumUrgency').textContent = summary.urgency || '–';
    if ($('wcSumFollow')) $('wcSumFollow').textContent = summary.next_action || summary.followup || '–';
    if ($('wcJson')) $('wcJson').textContent = JSON.stringify(summary, null, 2);
    if ($('wcSummary')) $('wcSummary').hidden = false;

    var cs = (payload && payload.cs) || {};
    var intake = (payload && payload.intake) || {};
    var btn = $('wcTicketBtn');
    var out = $('wcTicketOut');
    if (btn) {
      if (!intake.recommended) {
        btn.disabled = false;
        btn.textContent = 'CS 콘솔로 접수 보내기(강제)';
      } else {
        btn.disabled = false;
        btn.textContent = 'CS 콘솔로 접수 보내기';
      }
    }
    if (out && cs.detail) {
      out.hidden = false;
      out.className = 'wc-ticket-out warn';
      out.textContent = intake.recommended
        ? '접수가 필요한 통화입니다 — 연락처를 넣고 「CS 콘솔로 접수 보내기」를 누르면 접수번호(CS-…)가 발급됩니다.'
        : 'AI 자동 해결로 판정된 통화입니다 — 필요하면 「강제 접수」로 CS 콘솔에 남길 수 있습니다.';
    }

    wcSet('ended', '통화 종료 — ' + meta.label, '요약이 통화 내역·KPI에 반영되었습니다. 필요하면 CS 콘솔로 접수하세요.');
    wcAddRecord(summary, dur, result, route);
  }

  function wcAddRecord(summary, dur, result, route) {
    var now = new Date();
    var dateKey = '' + now.getFullYear() + pad2(now.getMonth() + 1) + pad2(now.getDate());
    state.seq += 1;
    var id = 'IN-' + dateKey + '-' + String(state.seq).padStart(4, '0');
    var number = ($('wcNumber').value || '').trim() || '웹 통화';
    var callerFirst = (WC.history.filter(function (h) { return h.role === 'caller'; })[0] || {}).text || '';
    var record = {
      id: id,
      time: nowTime(),
      source: '웹 AI 음성 통화',
      number: number,
      caller: ($('wcContact').value || '').trim() || '웹 통화 고객(시연)',
      intent: summary.intent || '일반 문의',
      route: route.replace(/^라우팅:\s*/, ''),
      result: result,
      sentiment: summary.sentiment || '중립',
      urgency: summary.urgency || '보통',
      duration: dur,
      callerLine: callerFirst,
      summary: summary.summary || '',
      followup: summary.next_action || summary.followup || '',
      ticket: summary.ticket || '',
      rag: summary.rag || [],
      transcript: WC.history.map(function (h) { return { who: h.role, text: h.text }; }),
      webcall: true,
      summaryJson: summary,
    };
    state.calls.unshift(record);
    WC.recordId = id;
    renderKpis();
    renderDists();
    renderTable();
  }

  /* ── CS 콘솔 접수 ── */
  function wcSendTicket(force) {
    if (!WC.summary) return;
    var btn = $('wcTicketBtn');
    var out = $('wcTicketOut');
    var contact = ($('wcContact').value || '').trim();
    if (!contact) {
      if (out) {
        out.hidden = false;
        out.className = 'wc-ticket-out warn';
        out.textContent = '연락처(전화 또는 이메일)를 입력하면 CS 접수번호(CS-…)가 발급됩니다 — 왼쪽 「연락처 (CS 접수용)」 칸에 적어 주세요.';
      }
      try { $('wcContact').focus(); } catch (e) {}
      return;
    }
    if (btn) { btn.disabled = true; btn.textContent = '접수 중…'; }
    fetch(WC_API + '/v1/in-call/complete', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({
        tenant: tenant,
        call_id: WC.callId,
        duration_sec: (WC.summary && WC.summary.duration_sec) || 0,
        number: ($('wcNumber').value || '').trim(),
        contact: contact,
        customer_name: contact,
        source: '웹 AI 음성 통화',
        history: WC.history,
        create_ticket: true,
        force_ticket: force === true,
      }),
    })
      .then(function (res) { return res.json(); })
      .then(function (payload) {
        var ticket = payload && payload.ticket;
        var cs = (payload && payload.cs) || {};
        if (ticket && ticket.receipt_no) {
          WC.ticket = ticket;
          if (btn) { btn.disabled = true; btn.textContent = '접수 완료'; }
          if (out) {
            out.hidden = false;
            out.className = 'wc-ticket-out';
            out.innerHTML = '✅ CS 콘솔에 접수되었습니다 — 접수번호 <b>' + esc(ticket.receipt_no) + '</b>' +
              (ticket.needs_owner_approval ? ' · <b>PPR 담당자 승인 대기</b>' : '') +
              ' · <a href="' + esc(ticket.console || ('/cs/?tenant=' + encodeURIComponent(tenant))) + '" target="_blank" rel="noopener">CS 콘솔에서 보기 ↗</a>';
          }
          var rec = state.calls.filter(function (c) { return c.id === WC.recordId; })[0];
          if (rec) { rec.ticket = ticket.receipt_no; }
          if (WC.summary) {
            WC.summary.ticket = ticket.receipt_no;
            if ($('wcJson')) $('wcJson').textContent = JSON.stringify(WC.summary, null, 2);
          }
          renderTable();
        } else {
          if (btn) { btn.disabled = false; btn.textContent = 'CS 콘솔로 접수 보내기'; }
          if (out) {
            out.hidden = false;
            out.className = 'wc-ticket-out warn';
            var reason = cs.detail || (cs.state === 'no_contact' ? '연락처가 필요합니다.' : cs.state === 'not_configured' ? 'CS 콘솔이 연결되지 않았습니다.' : '접수가 만들어지지 않았습니다.');
            out.textContent = '접수되지 않음(' + (cs.state || 'unknown') + ') — ' + reason;
          }
        }
      })
      .catch(function (err) {
        if (btn) { btn.disabled = false; btn.textContent = 'CS 콘솔로 접수 보내기'; }
        if (out) {
          out.hidden = false;
          out.className = 'wc-ticket-out warn';
          out.textContent = '접수 요청 실패(' + (err && err.message ? err.message : 'network') + ') — 잠시 후 다시 시도해 주세요.';
        }
      });
  }

  /* ── 모드 탭 · 부트 ── */
  function wcSetMode(mode) {
    var isCall = mode === 'webcall';
    var tabs = document.querySelectorAll('.sim-mode');
    for (var i = 0; i < tabs.length; i++) {
      var on = tabs[i].getAttribute('data-mode') === mode;
      tabs[i].classList.toggle('active', on);
      tabs[i].setAttribute('aria-selected', on ? 'true' : 'false');
    }
    if ($('panelWebcall')) $('panelWebcall').hidden = !isCall;
    if ($('panelScenario')) $('panelScenario').hidden = isCall;
  }

  function initWebCall() {
    wcWave();
    var tabs = document.querySelectorAll('.sim-mode');
    for (var i = 0; i < tabs.length; i++) {
      tabs[i].addEventListener('click', function () { wcSetMode(this.getAttribute('data-mode')); });
    }
    $('wcStart').addEventListener('click', wcStart);
    $('wcEnd').addEventListener('click', wcEnd);
    $('wcStop').addEventListener('click', function () {
      wcStopSpeaking(true);
      if (WC.running) wcSet('listening', '🎙️ 듣는 중', '말씀하세요 — AI가 듣고 있습니다');
    });
    $('wcSend').addEventListener('click', function () {
      var v = $('wcInput').value;
      $('wcInput').value = '';
      wcSendTurn(v, 'text');
    });
    $('wcInput').addEventListener('keydown', function (ev) {
      if (ev.key === 'Enter') {
        ev.preventDefault();
        var v = $('wcInput').value;
        $('wcInput').value = '';
        wcSendTurn(v, 'text');
      }
    });
    $('wcAgain').addEventListener('click', function () {
      wcResetStage();
      $('wcStart').disabled = false;
      $('wcEnd').disabled = true;
      $('wcStop').disabled = true;
      $('wcInput').disabled = true;
      $('wcSend').disabled = true;
      $('wcTimer').textContent = '00:00';
      wcSet('idle', '대기 — 「📞 AI 통화 시작」을 누르면 연결됩니다', '마이크 → AI 음성 답변 → 통화 후 요약 · CS 접수');
      if ($('wcModeBadge')) { $('wcModeBadge').className = 'badge blue'; $('wcModeBadge').textContent = '연결 전'; }
      wcWave();
    });
    $('wcTicketBtn').addEventListener('click', function () { wcSendTicket($('wcTicketBtn').textContent.indexOf('강제') >= 0); });
    $('wcTts').addEventListener('change', function () {
      WC.ttsOn = this.checked;
      if (!this.checked) wcStopSpeaking(false);
    });
    $('wcAuto').addEventListener('change', function () { WC.autoListen = this.checked; });
    $('wcTenant').textContent = tenant;
    $('tenantSelect').addEventListener('change', function () { $('wcTenant').textContent = tenant; });
    // 음성 목록은 비동기로 채워진다 — 미리 한 번 불러 둔다.
    try { if ('speechSynthesis' in window) window.speechSynthesis.getVoices(); } catch (e) {}
  }

  /* ───────────────────────── 부트 ───────────────────────── */
  renderTenant();
  initFilters();
  renderRag();
  renderIntentRoutes();
  initSimForm();
  initWebCall();
  initScrollSpy();
  initApiPill();
  renderKpis();
  renderDists();
  renderTable();
})();
