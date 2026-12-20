/* cloud.aidodo.kr/out_call — AI 아웃바운드 콜센터 운영 콘솔
 * 오픈소스 아웃바운드 표준 패턴 반영:
 *   - bolna-ai/bolna : call lifecycle(queued → initiated → ringing → in-progress → call-disconnected → completed),
 *                      retry_config(no-answer/busy → 30·60·120분 widening, max 3), calling hours guardrail, post-call extraction
 *   - pipecat-ai/pipecat · livekit/agents : 음성 에이전트 파이프라인·도구 호출·구조화 추출
 *   - vocodedev/vocode-core : 음성 LLM 에이전트
 * 1호 실전 사례: EDC 결제 단말기 가맹점 재확인 아웃바운드(정보 불일치·결제 반려·중복거래) — api.aidodo.kr/v1/edc 라이브 연동.
 * 시연 데이터(가상). 실제 발신 없음.
 */
(function () {
  'use strict';

  /* ───────────────────────── 유틸 ───────────────────────── */
  var $ = function (id) { return document.getElementById(id); };
  function esc(s) {
    return String(s == null ? '' : s).replace(/[&<>"']/g, function (c) {
      return { '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' }[c];
    });
  }
  function pad2(n) { return String(n).padStart(2, '0'); }
  function nowTime() {
    var d = new Date();
    return pad2(d.getHours()) + ':' + pad2(d.getMinutes()) + ':' + pad2(d.getSeconds());
  }
  function num(v) { return Number(v || 0).toLocaleString('ko-KR'); }

  /* ───────────────────────── 테넌트 ───────────────────────── */
  var TENANT_KEY = 'aidodo.out_call.tenant';
  var TENANTS = {
    krsys: '주식회사 케이알시스',
    'krsys-demo': '주식회사 케이알시스 (시연)',
    'demo-clinic': '데모 클리닉',
  };
  var urlParams = new URLSearchParams(location.search);
  var tenant = (urlParams.get('tenant') || '').trim();
  if (!tenant) { try { tenant = localStorage.getItem(TENANT_KEY) || ''; } catch (e) { tenant = ''; } }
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
    $('kpiBasis').textContent = '오늘 2026-12-16 기준 · 테넌트 ' + tenant + ' · EDC 라이브 큐 + 시연 캠페인';
  }
  $('tenantSelect').addEventListener('change', function (e) {
    tenant = e.target.value;
    try { localStorage.setItem(TENANT_KEY, tenant); } catch (err) {}
    var u = new URL(location.href);
    u.searchParams.set('tenant', tenant);
    history.replaceState(null, '', u.toString());
    renderTenant();
  });

  /* ───────────────────────── 캠페인 정의 ───────────────────────── */
  var CAMP_ORDER = ['cs_callback', 'edc', 'renewal', 'inspection', 'happycall', 'sales'];
  var CAMPAIGNS = {
    cs_callback: {
      id: 'cs_callback', tag: 'd6 · 통합 AI 고객센터', name: 'CS 민원·판크 회신',
      desc: 'cs.aidodo.kr · 판크 명함으로 접수된 민원·개선 요청에 AI가 전화로 회신 — 명함 주인 인계 오프닝 + 최신 처리 결과 안내 후 도도 광장 TRACE 기록',
      retry: '30·60·120분 최대 3회', window: '09:00–18:00 KST', guard: '민원·대표 승인 건은 안내만 · 원본 번호 비노출(마스킹)', live: true,
    },
    edc: {
      id: 'edc', tag: '핵심 1호 · 실시간 EDC API', name: 'EDC 가맹점 결제 재확인',
      desc: '결제 단말기 가맹점 재확인 — 정보 불일치 · 결제 반려 · 중복거래 가맹점 확인 콜',
      retry: '3영업일 내 최대 6회 (10:30 · 15:30)', window: '업종별 09:00–20:00', guard: '1,200건 배치 등 대규모 일괄 발신 PPR 승인', live: true,
    },
    renewal: {
      id: 'renewal', tag: '공공기관', name: '유지보수 만료 D-30 갱신 안내',
      desc: '만료 D-30 기관에 갱신 안내·합의 콜 — 갱신 견적 발송 예약',
      retry: '30·60·120분 최대 3회', window: '09:00–18:00 KST', guard: '약정 안내 문구 PPR 승인', live: false,
    },
    inspection: {
      id: 'inspection', tag: '정기점검', name: '정기점검 · 기성검사 일정 확인',
      desc: 'KAMF 매장 정기점검 · 지자체 무인수납기 기성검사 일정 확인 콜',
      retry: '30·60·120분 최대 3회', window: '09:00–18:00 KST', guard: '—', live: false,
    },
    happycall: {
      id: 'happycall', tag: '품질', name: '해피콜 · 품질 검수',
      desc: '납품·설치 직후 만족도 확인과 개선 접수 해피콜',
      retry: '30·60·120분 최대 3회', window: '09:00–18:00 KST', guard: '—', live: false,
    },
    sales: {
      id: 'sales', tag: '영업', name: 'KAMF · B2B 영업 안내',
      desc: '신규 입점·확장 도입·B2B 제휴 안내와 자료 발송 콜',
      retry: '30·60·120분 최대 3회', window: '09:00–18:00 KST', guard: '영업 안내 문구 PPR 승인', live: false,
    },
  };

  var STATUS_META = {
    scheduled: { label: '예정', cls: 'muted' },
    connected: { label: '연결 성공', cls: 'info' },
    agreed: { label: '합의', cls: 'ok' },
    reserved: { label: '예약', cls: 'ok' },
    happycall: { label: '해피콜 완료', cls: 'ok' },
    no_answer: { label: '부재중 · 재발신 대기', cls: 'warn' },
    refused: { label: '거부 · DNC', cls: 'red' },
    ppr: { label: 'PPR 승인 대기', cls: 'gold' },
    exhausted: { label: '재시도 소진', cls: 'muted' },
  };
  var GOAL_STATUS = { agreed: 1, reserved: 1, happycall: 1 };
  var CONNECTED_STATUS = { connected: 1, agreed: 1, reserved: 1, happycall: 1 };

  var INDUSTRY_LABEL = { FOOD: '음식점·카페', ENTERTAINMENT: '주점·노래방', RETAIL: '일반·소매', SERVICE: '서비스·기타', OTHER: '미분류' };

  /* ───────────────────────── EDC 스냅샷 (api.aidodo.kr/v1/edc 실측 · 32건 대기) ───────────────────────── */
  // [가맹점번호, 연락처 끝4, 승인금액, 승인건수, 승인일(MM-DD), 승인시각, 업종, 중복거래, 카드예외, 발신가능시작, 발신가능종료]
  var EDC_SNAPSHOT = [["001", "0001", 12000, 2, "12-15", "19:42", "FOOD", 0, 0, "09:00", "20:00"], ["002", "0002", 12000, 2, "12-15", "20:05", "FOOD", 0, 0, "09:00", "20:00"], ["003", "0003", 18000, 2, "12-15", "12:31", "ENTERTAINMENT", 0, 0, "09:00", "20:00"], ["004", "0004", 35000, 2, "12-15", "18:10", "RETAIL", 0, 0, "09:00", "20:00"], ["145", "1027", 12500, 2, "12-15", "18:10", "FOOD", 0, 0, "09:00", "20:00"], ["144", "1026", 21000, 2, "12-15", "12:31", "RETAIL", 0, 1, "09:00", "20:00"], ["143", "1025", 23000, 2, "12-15", "20:05", "SERVICE", 0, 0, "09:00", "20:00"], ["142", "1024", 26000, 2, "12-15", "19:42", "RETAIL", 0, 1, "09:00", "20:00"], ["141", "1023", 31000, 2, "12-15", "18:10", "FOOD", 0, 1, "09:00", "20:00"], ["135", "1022", 24000, 2, "12-15", "12:31", "RETAIL", 0, 0, "09:00", "20:00"], ["134", "1021", 16000, 2, "12-15", "20:05", "FOOD", 0, 0, "09:00", "20:00"], ["133", "1020", 29000, 2, "12-15", "19:42", "SERVICE", 0, 0, "09:00", "20:00"], ["132", "1019", 13000, 2, "12-15", "18:10", "RETAIL", 0, 0, "09:00", "20:00"], ["131", "1018", 19000, 2, "12-15", "12:31", "FOOD", 0, 0, "09:00", "20:00"], ["124", "1017", 27000, 2, "12-15", "20:05", "SERVICE", 0, 0, "09:00", "20:00"], ["123", "1016", 12000, 2, "12-15", "19:42", "FOOD", 1, 0, "09:00", "20:00"], ["122", "1015", 22000, 2, "12-15", "18:10", "RETAIL", 0, 0, "09:00", "20:00"], ["121", "1014", 35000, 2, "12-15", "12:31", "SERVICE", 1, 0, "09:00", "20:00"], ["116", "1013", 11000, 2, "12-15", "20:05", "FOOD", 0, 0, "09:00", "20:00"], ["115", "1012", 26000, 2, "12-15", "19:42", "ENTERTAINMENT", 0, 0, "09:00", "20:00"], ["114", "1011", 48000, 2, "12-15", "18:10", "RETAIL", 0, 0, "09:00", "20:00"], ["113", "1010", 21000, 2, "12-15", "12:31", "SERVICE", 0, 0, "09:00", "20:00"], ["112", "1009", 15000, 2, "12-15", "20:05", "FOOD", 0, 0, "09:00", "20:00"], ["111", "1008", 32000, 2, "12-15", "19:42", "RETAIL", 0, 0, "09:00", "20:00"], ["108", "1007", 15000, 2, "12-15", "18:10", "ENTERTAINMENT", 0, 0, "09:00", "20:00"], ["107", "1006", 12000, 2, "12-15", "12:31", "FOOD", 0, 0, "09:00", "20:00"], ["106", "1005", 25000, 2, "12-15", "20:05", "RETAIL", 0, 0, "09:00", "20:00"], ["105", "1004", 12000, 2, "12-15", "19:42", "SERVICE", 1, 0, "09:00", "20:00"], ["104", "1003", 9000, 2, "12-15", "18:10", "FOOD", 0, 0, "09:00", "20:00"], ["103", "1002", 18000, 2, "12-15", "12:31", "RETAIL", 0, 0, "09:00", "20:00"], ["102", "1001", 12000, 2, "12-15", "20:05", "FOOD", 0, 0, "09:00", "20:00"], ["101", "1000", 12000, 2, "12-15", "19:42", "FOOD", 1, 0, "09:00", "20:00"]];

  function edcRowToItem(r) {
    var numStr = r[0], tail = r[1], amt = r[2], cnt = r[3], date = r[4], time = r[5], ind = r[6], dup = !!r[7], cex = !!r[8], from = r[9], to = r[10];
    var type = dup ? '중복거래 확인' : cex ? '결제 반려 확인' : '정보 불일치 확인';
    var bucket = Math.floor(amt / 10000) + '만원대';
    return {
      id: 'EDC-' + numStr, campaign: 'edc', target: '가맹점-' + numStr, contact: '010-****-' + tail,
      subtype: type, detail: '승인금액 ' + bucket + ' · 승인 ' + cnt + '건 (' + date + ' ' + time + ') · ' + (INDUSTRY_LABEL[ind] || ind),
      amountKrw: amt, industry: ind, dup: dup, cex: cex, approvalCount: cnt, approvalAt: date + ' ' + time,
      status: 'scheduled', attempts: 0, maxAttempts: 6, nextRetry: '오늘 ' + from + '~' + to + ' 창 대기',
      window: from + '~' + to, summary: '', nextAction: '', live: true, source: 'EDC 라이브 API',
    };
  }

  function edcApiCallToItem(c) {
    var ref = String(c.customerRef || '').replace(/[^0-9]/g, '') || '000';
    var amt = Number(c.amountKrw || 0), cnt = Number(c.approvalCount || 0);
    var dup = !!c.duplicateFlag, cex = !!c.cardException;
    var type = dup ? '중복거래 확인' : cex ? '결제 반려 확인' : '정보 불일치 확인';
    var bucket = Math.floor(amt / 10000) + '만원대';
    var date = String(c.approvalDate || '').slice(5);
    var time = c.approvalTime || '';
    return {
      id: 'EDC-' + ref, campaign: 'edc', target: '가맹점-' + ref, contact: c.contactMasked || '010-****-****',
      subtype: type, detail: '승인금액 ' + bucket + ' · 승인 ' + cnt + '건 (' + date + ' ' + time + ') · ' + (INDUSTRY_LABEL[c.industryCode] || c.industryCode || ''),
      amountKrw: amt, industry: c.industryCode, dup: dup, cex: cex, approvalCount: cnt, approvalAt: date + ' ' + time,
      status: 'scheduled', attempts: Number(c.attemptCount || 0), maxAttempts: 6,
      nextRetry: '오늘 ' + (c.callableFrom || '09:00') + '~' + (c.callableTo || '20:00') + ' 창 대기',
      window: (c.callableFrom || '09:00') + '~' + (c.callableTo || '20:00'), summary: '', nextAction: '', live: true, source: 'EDC 라이브 API',
    };
  }

  /* ───────────────────────── 시연 캠페인 대상 (합성) ───────────────────────── */
  var SYNTH_ITEMS = [
    // 공공기관 유지보수 만료 D-30 갱신 안내·합의
    { id: 'R-01', campaign: 'renewal', target: '수원시청 세정과', contact: '031-***-1124', subtype: '지방세 무인수납기 4대 유지보수', detail: '만료 2027-01-15 (D-30) · 갱신 견적 안내', status: 'agreed', attempts: 1, maxAttempts: 3, nextRetry: '–', summary: '갱신 의사 확인 — 갱신 견적서 발송', nextAction: '견적 발송' },
    { id: 'R-02', campaign: 'renewal', target: '용인시청 세정과', contact: '031-***-2210', subtype: '지방세 무인수납기 4대 유지보수', detail: '만료 2027-01-15 (D-30) · 갱신 견적 안내', status: 'reserved', attempts: 1, maxAttempts: 3, nextRetry: '12-17 10:00 재통화', summary: '재통화 예약 — 담당자 부재로 12-17 10:00 재통화', nextAction: '재통화' },
    { id: 'R-03', campaign: 'renewal', target: '오산시청 세정과', contact: '031-***-3345', subtype: '지방세 무인수납기 1대 유지보수', detail: '만료 2027-01-13 (D-28) · 갱신 견적 안내', status: 'no_answer', attempts: 1, maxAttempts: 3, nextRetry: '12-16 17:36 (+30분)', summary: '부재중 — 30분 후 재발신 예약 (1/3)', nextAction: '재발신' },
    { id: 'R-04', campaign: 'renewal', target: '천안시청 수도과', contact: '041-***-5502', subtype: '상하수도 모바일(ARS) 화면납부시스템', detail: '만료 2027-01-15 (D-30) · 갱신 견적 안내', status: 'agreed', attempts: 1, maxAttempts: 3, nextRetry: '–', summary: '갱신 합의 — 2027년 견적 발송', nextAction: '견적 발송' },
    { id: 'R-05', campaign: 'renewal', target: '세종특별자치시청 세무과', contact: '044-***-7712', subtype: '무인수납기 1대 유지보수', detail: '만료 2027-01-24 (D-39) · 갱신 안내 예정', status: 'scheduled', attempts: 0, maxAttempts: 3, nextRetry: '오늘 13:00', summary: '', nextAction: '' },
    { id: 'R-06', campaign: 'renewal', target: '수원시청 상하수도과', contact: '031-***-4821', subtype: '화면납부시스템 유지보수', detail: '만료 2027-01-09 (D-24) · 갱신 안내 예정', status: 'scheduled', attempts: 0, maxAttempts: 3, nextRetry: '오늘 13:20', summary: '', nextAction: '' },
    { id: 'R-07', campaign: 'renewal', target: '김포시청 세무과', contact: '031-***-9930', subtype: '세외수입 무인수납기 유지보수', detail: '만료 2027-01-15 (D-30) · 갱신 안내 예정', status: 'scheduled', attempts: 0, maxAttempts: 3, nextRetry: '오늘 14:00', summary: '', nextAction: '' },
    { id: 'R-08', campaign: 'renewal', target: '시흥시청 징수과', contact: '031-***-1188', subtype: '무인수납기 2대 유지보수', detail: '만료 2027-01-15 (D-30)', status: 'refused', attempts: 1, maxAttempts: 3, nextRetry: 'DNC 차단', summary: '수신거부 요청 — DNC 등록', nextAction: 'DNC' },

    // 정기점검·기성검사 일정 확인
    { id: 'I-01', campaign: 'inspection', target: '케이알시스 강남본점', contact: '010-****-1849', subtype: 'KAMF 정기점검 (스파)', detail: '4분기 정기점검 · 12-18 14:00 방문', status: 'reserved', attempts: 1, maxAttempts: 3, nextRetry: '12-18 14:00 방문 확정', summary: '12-18 14:00 방문 일정 확정', nextAction: '방문 일정 등록' },
    { id: 'I-02', campaign: 'inspection', target: '케이알시스 판교점', contact: '010-****-1849', subtype: 'KAMF 정기점검 (뷰티)', detail: '4분기 정기점검 일정 확인', status: 'agreed', attempts: 1, maxAttempts: 3, nextRetry: '–', summary: '정기점검 일정 확인 — 12-19 11:00', nextAction: '방문 일정 등록' },
    { id: 'I-03', campaign: 'inspection', target: '케이알시스 수원점', contact: '010-****-1849', subtype: 'KAMF 정기점검 (푸드)', detail: '4분기 정기점검 일정 확인', status: 'scheduled', attempts: 0, maxAttempts: 3, nextRetry: '오늘 15:00', summary: '', nextAction: '' },
    { id: 'I-04', campaign: 'inspection', target: '케이알시스 부산서면점', contact: '010-****-1849', subtype: 'KAMF 기성검사 (스파)', detail: '시공 후 기성검사 일정 확인', status: 'scheduled', attempts: 0, maxAttempts: 3, nextRetry: '오늘 15:30', summary: '', nextAction: '' },
    { id: 'I-05', campaign: 'inspection', target: '용인시청 세정과', contact: '031-***-2210', subtype: '무인수납기 기성검사', detail: '설치 후 기성검사 일정 확인', status: 'scheduled', attempts: 0, maxAttempts: 3, nextRetry: '오늘 16:00', summary: '', nextAction: '' },
    { id: 'I-06', campaign: 'inspection', target: '오산시청 세정과', contact: '031-***-3345', subtype: '기성 검수 일정 확인', detail: '설치 후 기성검사 일정 확인', status: 'no_answer', attempts: 1, maxAttempts: 3, nextRetry: '12-16 17:40 (+30분)', summary: '부재중 — 30분 후 재발신 예약 (1/3)', nextAction: '재발신' },
    { id: 'I-07', campaign: 'inspection', target: '수원시청 세정과', contact: '031-***-1124', subtype: '정기점검 일정 확인', detail: '무인수납기 정기점검 일정 확인', status: 'reserved', attempts: 1, maxAttempts: 3, nextRetry: '12-19 10:00 방문 확정', summary: '12-19 10:00 방문 일정 확정', nextAction: '방문 일정 등록' },

    // 해피콜·품질 검수
    { id: 'H-01', campaign: 'happycall', target: '수원시청 세정과', contact: '031-***-1124', subtype: '무인수납기 납품 해피콜', detail: '납품·설치 후 만족도 확인', status: 'happycall', attempts: 1, maxAttempts: 3, nextRetry: '–', summary: '만족도 5/5 — 추가 요청 없음', nextAction: '품질 검수 완료' },
    { id: 'H-02', campaign: 'happycall', target: '오산시청 세정과', contact: '031-***-3345', subtype: '무인수납기 납품 해피콜', detail: '납품·설치 후 만족도 확인', status: 'happycall', attempts: 1, maxAttempts: 3, nextRetry: '–', summary: '만족도 4/5 — 조작 안내 재요청(매뉴얼 재발송)', nextAction: '매뉴얼 재발송' },
    { id: 'H-03', campaign: 'happycall', target: '천안시청 수도과', contact: '041-***-5502', subtype: '화면납부시스템 해피콜', detail: '납품·설치 후 만족도 확인', status: 'scheduled', attempts: 0, maxAttempts: 3, nextRetry: '오늘 16:20', summary: '', nextAction: '' },
    { id: 'H-04', campaign: 'happycall', target: '케이알시스 강남본점', contact: '010-****-1849', subtype: 'KAMF 매장 해피콜', detail: '온보딩 후 만족도 확인', status: 'happycall', attempts: 1, maxAttempts: 3, nextRetry: '–', summary: '만족도 5/5', nextAction: '품질 검수 완료' },
    { id: 'H-05', campaign: 'happycall', target: '세종특별자치시청 세무과', contact: '044-***-7712', subtype: '무인수납기 해피콜', detail: '시범 설치 후 만족도 확인', status: 'no_answer', attempts: 1, maxAttempts: 3, nextRetry: '12-16 17:50 (+30분)', summary: '부재중 — 30분 후 재발신 예약 (1/3)', nextAction: '재발신' },
    { id: 'H-06', campaign: 'happycall', target: '용인시청 세정과', contact: '031-***-2210', subtype: '무인수납기 해피콜', detail: '납품·설치 후 만족도 확인', status: 'scheduled', attempts: 0, maxAttempts: 3, nextRetry: '오늘 16:40', summary: '', nextAction: '' },

    // KAMF·B2B 영업 안내
    { id: 'S-01', campaign: 'sales', target: '㈜한빛물류', contact: '02-***-7710', subtype: 'KR-OFFICE·KAMF 제휴 안내', detail: 'B2B 제휴 안내 콜', status: 'scheduled', attempts: 0, maxAttempts: 3, nextRetry: '오늘 15:10', summary: '', nextAction: '' },
    { id: 'S-02', campaign: 'sales', target: '케이알시스 광명점', contact: '010-****-1849', subtype: 'KAMF 신규 기능 안내', detail: '온보딩 후 신규 기능 안내', status: 'connected', attempts: 1, maxAttempts: 3, nextRetry: '–', summary: '자료 요청 — 온보딩 자료 메일 발송', nextAction: '자료 발송' },
    { id: 'S-03', campaign: 'sales', target: '세종특별자치시청 세무과', contact: '044-***-7712', subtype: '무인수납기 확장 도입 안내', detail: '추가 도입 제안 콜', status: 'scheduled', attempts: 0, maxAttempts: 3, nextRetry: '오늘 16:50', summary: '', nextAction: '' },
    { id: 'S-04', campaign: 'sales', target: '대성물산', contact: '02-***-4412', subtype: 'B2B 제휴 안내', detail: '제휴 제안 콜', status: 'refused', attempts: 1, maxAttempts: 3, nextRetry: 'DNC 차단', summary: '수신거부 — DNC 등록', nextAction: 'DNC' },
    { id: 'S-05', campaign: 'sales', target: '수원시청 세정과', contact: '031-***-1124', subtype: '무인수납기 추가 2대 도입 안내', detail: '확장 도입 제안 콜', status: 'scheduled', attempts: 0, maxAttempts: 3, nextRetry: '내일 10:00', summary: '', nextAction: '' },
    { id: 'S-06', campaign: 'sales', target: '이음상사', contact: '031-***-6620', subtype: 'KAMF 입점 안내', detail: '입점 제안 콜', status: 'no_answer', attempts: 1, maxAttempts: 3, nextRetry: '12-16 17:30 (+30분)', summary: '부재중 — 30분 후 재발신 예약 (1/3)', nextAction: '재발신' },
  ];

  /* ───────────────────────── 발신 스크립트 ───────────────────────── */
  var SCRIPTS = {
    cs_callback: {
      title: 'CS 민원·판크 회신 — 자동 생성 대본(명함 주인 인계 + 최신 처리 결과)',
      notice: '안녕하세요. {명함 주인} 본부장님 명함 건을 넘겨받은 AIDODO 통합 고객센터(d6) AI 상담원입니다. — 건별 대본은 cs-queue 응답으로 자동 생성됩니다.',
      meta: 'd6 통합 AI 고객센터 · cs-queue 자동 대본',
      steps: [
        { t: '오프닝 — 명함 건 인계', d: '“{명함 주인} 본부장님 명함 건을 넘겨받은 AIDODO 통합 고객센터(d6) AI 상담원입니다” + 접수번호 안내', req: true },
        { t: 'AI 고지', d: '“이 통화는 AI 상담원이 안내하는 전화이며, 통화 내용은 상담 기록으로 남습니다”', req: true },
        { t: '문의 내용 확인', d: '접수된 민원·개선 요청 요약을 그대로 읽어 확인', req: true },
        { t: '최신 처리 현황 안내', d: '티켓 처리 메모·최신 답변·진행 상태(대표 승인 대기 등)를 근거로만 안내', req: true },
        { t: '마무리 · TRACE 기록', d: '추가 의견 청취 후 통화 결과를 CS 접수 대화와 도도 광장 TRACE(d6)에 기록', req: false },
      ],
      branches: ['안내 완료 — 최신 처리 결과 전달', '재통화 예약 — 다음 통화 시각 기록', '부재중 — 재발신 대기(30·60·120분)', '수신 거부 — 추가 발신 중단', '대표 승인 대기 — 확정 후 재안내'],
    },
    edc: {
      title: 'EDC 중복거래·결제 반려 재확인 — 6단계',
      notice: '안녕하십니까? 케이알시스 EDC입니다. 이 통화는 AI가 확인하는 전화이며, 확인 내용은 녹취됩니다.',
      meta: '출처: KREP 고객센터 중복거래 스크립트(2026.12) · 6단계 + 16분기',
      steps: [
        { t: '고지·가맹점 확인', d: 'AI 고지 문구 + “○○ 가맹점 맞으십니까?” — 고객 답변 필수', req: true },
        { t: '통화 가능 확인', d: '“지금 통화 가능하십니까?” — 답을 듣지 못하면 다음 단계로 넘어가지 않음', req: true },
        { t: '거래 고지', d: '승인일시·승인시각·건수·금액 구간(예: 1만원대) 고지 — 원금액은 고지하지 않음', req: true },
        { t: '응답 청취', d: '중복거래·결제 반려 여부에 대한 가맹점 응답 청취', req: true },
        { t: '무효 안내 / 분기', d: '정상 응답 → 보류해제·처리완료 / 무효 주장 → 사람 승인 후 D+1 무효전문 (AI는 판정까지만)', req: true },
        { t: '통화자 확인·끝인사', d: '통화자 성함·직위 확인 후 마무리', req: true },
      ],
      branches: ['GREETING_NEW — 신규 가맹점·보이스피싱 의심', 'CALL_REFUSED — 통화 거부 → 재통화 약속', 'CALLBACK — 재통화 약속 시각 엄수', 'COMPLAINT_OPT_OUT — 수신거부·민원', 'RISK_MERCHANT — 리스크 가맹점', 'NO_HISTORY — 거래내역 없음·확인 거부', 'VOID_HOLD_CANCELED — 무효 ① 보류건 취소 주장', 'VOID_AUTO_CANCELED — 무효 ② 자동매입건 취소 주장', 'VOID_UNKNOWN_NUMBER — 무효 ③ 승인번호 확인 불가', 'VOID_HOLD_GUIDE — 무효 ④ 보류건 무효 유도', 'VOID_CANCEL_ALL — 무효 ⑤ 두 건 모두 취소 요청', 'VOID_ALL_CLAIMED — 무효 ⑥ 두 건 모두 취소했다 주장', 'CARD_CENTER_REQUEST — 승인취소를 센터에 요구', 'NO_ANSWER_CLOSED — 부재중 6회 소진·수행기간경과', 'INVALID_NUMBER — 결번·전화번호오류', 'CARD_LIMIT — 카드사별 무효 효력'],
    },
    renewal: {
      title: '공공기관 유지보수 만료 D-30 갱신 안내·합의',
      notice: '안녕하세요, 케이알시스 유지보수 담당 AI입니다. 이 통화는 안내를 위해 AI가 걸었으며, 녹취됩니다.',
      meta: 'D-30 갱신 사이클 · 5단계',
      steps: [
        { t: '기관·담당자 확인', d: '기관명·담당자 성함 확인 (고객 답변 필수)', req: true },
        { t: '만료 안내', d: '계약 만료일(D-30)과 대상 장비·수량 안내', req: true },
        { t: '갱신 의사 확인', d: '갱신 의사 확인 — 합의 시 견적서 발송 예약', req: true },
        { t: '회신처 확인', d: '담당자 이메일·통화 가능 시간 확인', req: true },
        { t: '약정 안내 고지', d: '약정 조건·금액 안내는 PPR 승인 문구로만 발신', req: true },
      ],
      branches: ['RENEW_AGREED — 갱신 합의 → 견적 발송', 'RENEW_CALLBACK — 재통화 예약', 'RENEW_REFUSED — 갱신 거절 → 사유 기록', 'RENEW_NA — 부재중 → 30분 후 재발신', 'RENEW_TRANSFER — 조건 협의 → 담당자 이관 · PPR'],
    },
    inspection: {
      title: '정기점검·기성검사 일정 확인',
      notice: '안녕하세요, 케이알시스 정기점검 안내 AI입니다. 일정 확인차 연락드렸습니다.',
      meta: '일정 확인 · 4단계',
      steps: [
        { t: '대상 확인', d: '매장·기관명과 담당자 확인', req: true },
        { t: '점검 구분 고지', d: '정기점검 / 기성검사 구분과 대상 장비 안내', req: true },
        { t: '일정 조율', d: '방문 가능 일정 확인 — 예약 확정', req: true },
        { t: '안내 사항 전달', d: '방문 전 준비 사항·현장 담당자 안내', req: false },
      ],
      branches: ['SCHED_CONFIRMED — 일정 확정', 'SCHED_CALLBACK — 재통화 예약', 'SCHED_CHANGE — 일정 변경 요청 → 담당자 이관', 'SCHED_NA — 부재중 → 30분 후 재발신'],
    },
    happycall: {
      title: '해피콜·품질 검수',
      notice: '안녕하세요, 케이알시스 품질검수 해피콜입니다. 납품·설치 후 이용에 불편한 점은 없으셨나요?',
      meta: '만족도·품질 검수 · 4단계',
      steps: [
        { t: '본인·기관 확인', d: '담당자 확인 및 해피콜 목적 고지', req: true },
        { t: '만족도 확인', d: '납품·설치 품질과 응대 만족도 확인 (1~5점)', req: true },
        { t: '불편 접수', d: '불편·개선 요청 접수 — 필요 시 AS 접수', req: false },
        { t: '마무리 안내', d: '추가 문의 경로와 감사 인사', req: false },
      ],
      branches: ['HAPPY_SATISFIED — 만족 → 완료', 'HAPPY_ISSUE — 불편 접수 → AS 연결', 'HAPPY_CALLBACK — 재통화 예약', 'HAPPY_NA — 부재중 → 30분 후 재발신'],
    },
    sales: {
      title: 'KAMF·B2B 영업 안내',
      notice: '안녕하세요, 케이알시스 AIDODO 영업팀 AI입니다. 안내드릴 내용이 있어 연락드렸습니다.',
      meta: '영업 안내 · 4단계',
      steps: [
        { t: '담당자 확인', d: '기관·매장 담당자 확인 및 통화 가능 여부', req: true },
        { t: '안내 목적 고지', d: 'KAMF 입점·확장 도입·B2B 제휴 안내', req: true },
        { t: '관심 확인', d: '관심 여부 확인 — 자료 발송 동의', req: true },
        { t: '다음 단계 약속', d: '자료 발송·미팅 일정 예약', req: false },
      ],
      branches: ['SALES_INTERESTED — 관심 → 자료 발송', 'SALES_MEETING — 미팅 예약', 'SALES_REFUSED — 거절 → DNC', 'SALES_NA — 부재중 → 30분 후 재발신'],
    },
  };

  /* ───────────────────────── 상태 ───────────────────────── */
  var state = {
    items: [],
    edcMode: 'snapshot',
    edcMeta: null,
    edcQueued: 32,
    filterCampaign: '',
    filterStatus: '',
    query: '',
    simLog: [],
    simTimer: [],
    simRunning: false,
    openId: null,
    seq: 0,
    ppr: [
      { id: 'PPR-2601', title: 'EDC 12월 16일 배치 발신 — 1,200건', reason: '대규모 일괄 발신 (기준 100건 초과 · bulkChunkSize=100)', at: '16:10', status: 'pending' },
      { id: 'PPR-2602', title: '천안시청 상하수도 갱신 약정 안내 문구 변경', reason: '약정 안내 — 담당자 승인 필요', at: '16:35', status: 'pending' },
    ],
    pprSeq: 2,
    // CS 민원·판크 회신 대기열 (api.aidodo.kr/v1/out-call/cs-queue)
    csMode: 'idle',
    csChannel: null,
    csItems: [],
    csMessage: '',
    csMessageCls: '',
  };

  function buildInitialItems() {
    var edc = EDC_SNAPSHOT.map(edcRowToItem);
    var syn = SYNTH_ITEMS.map(function (it) { return Object.assign({ attempts: 0 }, it); });
    return edc.concat(syn);
  }

  /* ───────────────────────── 집계 ───────────────────────── */
  function counts() {
    var c = { total: state.items.length, scheduled: 0, connected: 0, retry: 0, goal: 0, byStatus: {}, edcQueued: 0, edcTotal: 0 };
    state.items.forEach(function (it) {
      c.byStatus[it.status] = (c.byStatus[it.status] || 0) + 1;
      if (it.status === 'scheduled') c.scheduled++;
      if (CONNECTED_STATUS[it.status]) c.connected++;
      if (it.status === 'no_answer') c.retry++;
      if (GOAL_STATUS[it.status]) c.goal++;
      if (it.campaign === 'edc' && it.status === 'scheduled') c.edcQueued++;
      if (it.campaign === 'edc') c.edcTotal++;
    });
    return c;
  }

  function renderKpis() {
    var c = counts();
    $('kpiScheduled').textContent = num(c.scheduled) + '건';
    $('kpiScheduledSub').textContent = '발신 대기 큐 · EDC 라이브 ' + c.edcQueued + '건 포함';
    $('kpiConnected').textContent = num(c.connected) + '건';
    $('kpiConnectedSub').textContent = '통화가 연결된 건 (합의·예약·해피콜·연결 포함)';
    $('kpiRetry').textContent = num(c.retry) + '건';
    $('kpiRetrySub').textContent = '재시도 정책 30·60·120분 · 최대 3회';
    $('kpiGoal').textContent = num(c.goal) + '건';
    $('kpiGoalSub').textContent = '합의 ' + (c.byStatus.agreed || 0) + ' · 예약 ' + (c.byStatus.reserved || 0) + ' · 해피콜 ' + (c.byStatus.happycall || 0);

    var chips = [
      ['예정', c.scheduled],
      ['연결 성공', c.connected],
      ['합의', c.byStatus.agreed || 0],
      ['예약', c.byStatus.reserved || 0],
      ['해피콜 완료', c.byStatus.happycall || 0],
      ['부재중·재발신 대기', c.retry],
      ['거부·DNC', c.byStatus.refused || 0],
      ['PPR 승인 대기', c.byStatus.ppr || 0],
    ];
    $('miniStats').innerHTML = chips.map(function (x) {
      return '<span class="mini-chip">' + esc(x[0]) + ' <b>' + num(x[1]) + '</b>건</span>';
    }).join('');
  }

  function renderCampCards() {
    var el = $('campCards');
    el.innerHTML = CAMP_ORDER.map(function (cid) {
      var camp = CAMPAIGNS[cid];
      var items = state.items.filter(function (it) { return it.campaign === cid; });
      var sched = items.filter(function (it) { return it.status === 'scheduled'; }).length;
      var goal = items.filter(function (it) { return GOAL_STATUS[it.status]; }).length;
      var retry = items.filter(function (it) { return it.status === 'no_answer'; }).length;
      var connected = items.filter(function (it) { return CONNECTED_STATUS[it.status]; }).length;
      return '<button type="button" class="camp-card' + (cid === 'edc' ? ' edc' : '') + '" data-camp="' + cid + '">' +
        '<span class="camp-tag">' + (camp.live ? '<span class="live"></span>' : '') + esc(camp.tag) + '</span>' +
        '<span class="camp-name">' + esc(camp.name) + '</span>' +
        '<span class="camp-desc">' + esc(camp.desc) + '</span>' +
        '<span class="camp-nums">' +
          '<span class="camp-num"><span>예정</span><b>' + sched + '</b></span>' +
          '<span class="camp-num"><span>목표 달성</span><b>' + goal + '</b></span>' +
          '<span class="camp-num"><span>연결</span><b>' + connected + '</b></span>' +
          '<span class="camp-num"><span>재발신</span><b>' + retry + '</b></span>' +
        '</span>' +
        '<span class="camp-meta">재시도 ' + esc(camp.retry) + '</span>' +
        '<span class="camp-meta">발신 창 ' + esc(camp.window) + ' · 총 ' + items.length + '건</span>' +
        '</button>';
    }).join('');
  }

  $('campCards').addEventListener('click', function (e) {
    var btn = e.target.closest('[data-camp]');
    if (!btn) return;
    state.filterCampaign = btn.getAttribute('data-camp');
    $('fCampaign').value = state.filterCampaign;
    renderTable();
    var t = $('campaigns');
    if (t && t.scrollIntoView) t.scrollIntoView({ behavior: 'smooth', block: 'start' });
  });

  /* ───────────────────────── 필터 · 테이블 ───────────────────────── */
  function initFilters() {
    $('fCampaign').innerHTML = '<option value="">전체 캠페인</option>' + CAMP_ORDER.map(function (cid) {
      return '<option value="' + cid + '">' + esc(CAMPAIGNS[cid].name) + '</option>';
    }).join('');
    $('fStatus').innerHTML = '<option value="">전체 상태</option>' + Object.keys(STATUS_META).map(function (k) {
      return '<option value="' + k + '">' + esc(STATUS_META[k].label) + '</option>';
    }).join('');
    $('fCampaign').addEventListener('change', function (e) { state.filterCampaign = e.target.value; renderTable(); });
    $('fStatus').addEventListener('change', function (e) { state.filterStatus = e.target.value; renderTable(); });
    $('fQuery').addEventListener('input', function (e) { state.query = e.target.value.trim().toLowerCase(); renderTable(); });
    $('btnFilterClear').addEventListener('click', function () {
      state.filterCampaign = ''; state.filterStatus = ''; state.query = '';
      $('fCampaign').value = ''; $('fStatus').value = ''; $('fQuery').value = '';
      renderTable();
    });
  }

  function filteredItems() {
    return state.items.filter(function (it) {
      if (state.filterCampaign && it.campaign !== state.filterCampaign) return false;
      if (state.filterStatus && it.status !== state.filterStatus) return false;
      if (state.query) {
        var hay = [it.id, it.target, it.contact, it.subtype, it.detail, it.summary, it.nextAction].join(' ').toLowerCase();
        if (hay.indexOf(state.query) < 0) return false;
      }
      return true;
    });
  }

  function renderTable() {
    var rows = filteredItems();
    $('itemCount').textContent = rows.length + '건 / 전체 ' + state.items.length + '건';
    if (!rows.length) {
      $('itemTbody').innerHTML = '';
      $('itemEmpty').hidden = false;
      return;
    }
    $('itemEmpty').hidden = true;
    $('itemTbody').innerHTML = rows.map(function (it) {
      var sm = STATUS_META[it.status] || { label: it.status, cls: 'muted' };
      var camp = CAMPAIGNS[it.campaign] || { name: it.campaign };
      var att = (it.attempts || 0) + '/' + (it.maxAttempts || 3);
      return '<tr data-id="' + esc(it.id) + '" tabindex="0">' +
        '<td class="td-target">' + esc(it.target) + (it.live ? ' <span class="badge blue" style="font-size:10px">' + (it.campaign === 'cs_callback' ? 'CS' : 'EDC') + '</span>' : '') + '</td>' +
        '<td class="td-num hide-sm">' + esc(it.contact) + '</td>' +
        '<td class="td-src">' + esc(camp.name) + '</td>' +
        '<td class="td-src"><b>' + esc(it.subtype) + '</b><br><span class="td-sub">' + esc(it.detail || '') + '</span></td>' +
        '<td><span class="badge ' + sm.cls + '">' + esc(sm.label) + '</span></td>' +
        '<td class="td-num">' + esc(att) + '</td>' +
        '<td class="td-src hide-sm">' + esc(it.nextRetry || '–') + '</td>' +
        '<td class="td-sum"><span class="sum-line">' + esc(it.summary || '—') + '</span></td>' +
        '<td class="ta-r"><button class="row-btn" type="button" data-open="' + esc(it.id) + '">보기</button></td>' +
        '</tr>';
    }).join('');
  }

  $('itemTbody').addEventListener('click', function (e) {
    var btn = e.target.closest('[data-open]');
    var tr = e.target.closest('tr[data-id]');
    if (btn) { openDrawer(btn.getAttribute('data-open')); return; }
    if (tr) openDrawer(tr.getAttribute('data-id'));
  });
  $('itemTbody').addEventListener('keydown', function (e) {
    if (e.key === 'Enter' || e.key === ' ') {
      var tr = e.target.closest('tr[data-id]');
      if (tr) { e.preventDefault(); openDrawer(tr.getAttribute('data-id')); }
    }
  });

  function findItem(id) { return state.items.filter(function (it) { return it.id === id; })[0]; }

  /* ───────────────────────── 드로어 ───────────────────────── */
  var STATE_FLOW = [
    ['scheduled', '예약'], ['initiated', '발신'], ['ringing', '연결 중'], ['in-progress', '통화 중'],
    ['call-disconnected', '통화 종료'], ['post-call', '후처리·추출'], ['completed', '완료'],
  ];

  function flowProgress(status) {
    // 상태에 따른 상태머신 완료 단계 인덱스
    if (status === 'scheduled') return 0;
    if (status === 'no_answer' && 0) return 3;
    if (status === 'no_answer') return 4;
    return 7; // 연결 후 결과까지 완료
  }

  function openDrawer(id) {
    var it = findItem(id);
    if (!it) return;
    state.openId = id;
    var sm = STATUS_META[it.status] || { label: it.status, cls: 'muted' };
    var camp = CAMPAIGNS[it.campaign] || { name: it.campaign, retry: '–', window: '–' };
    var script = SCRIPTS[it.campaign];
    $('dKicker').textContent = '발신 대상 상세 · ' + it.id;
    $('dTitle').textContent = it.target + ' — ' + it.subtype;

    var html = '';
    html += '<div class="d-block"><h4>대상 정보</h4><div class="d-kv">' +
      '<div><span>캠페인</span><b>' + esc(camp.name) + '</b></div>' +
      '<div><span>상태</span><b><span class="badge ' + sm.cls + '">' + esc(sm.label) + '</span></b></div>' +
      '<div><span>연락처</span><b>' + esc(it.contact) + '</b></div>' +
      '<div><span>유형 / 사유</span><b>' + esc(it.subtype) + '</b></div>' +
      '<div><span>상세</span><b>' + esc(it.detail || '–') + '</b></div>' +
      '<div><span>시도</span><b>' + (it.attempts || 0) + ' / ' + (it.maxAttempts || 3) + '</b></div>' +
      '<div><span>다음 재발신</span><b>' + esc(it.nextRetry || '–') + '</b></div>' +
      '<div><span>출처</span><b>' + esc(it.source || (it.live ? 'EDC 라이브 API' : '시연 캠페인')) + '</b></div>' +
      '</div></div>';

    if (it.summary || it.nextAction) {
      html += '<div class="d-block"><h4>통화 결과 · 구조화 추출</h4>' +
        '<p class="d-summary"><b>요약</b> · ' + esc(it.summary || '—') + '</p>' +
        '<p class="d-summary" style="margin-top:4px"><b>다음 액션</b> · ' + esc(it.nextAction || '—') + '</p></div>';
    }

    if (it.csScript) {
      var cst = it.cs && it.cs.callState;
      html += '<div class="d-block"><h4>CS 회신 큐 연동 (d6 통합 AI 고객센터)</h4><div class="d-kv">' +
        '<div><span>접수번호</span><b>' + esc(it.cs.receiptNo) + '</b></div>' +
        '<div><span>연결 상태</span><b>' + esc(csChannelLabel(state.csChannel)) + '</b></div>' +
        '<div><span>원본 번호 보관</span><b>' + (it.cs.phoneAvailable ? '암호문 보관(마스킹만 표시)' : '없음(마스킹 번호만)') + '</b></div>' +
        '<div><span>발신 이력</span><b>' + (cst ? (cst.attemptCount + '회 · ' + (cst.lastStatus || '–')) : '없음') + '</b></div>' +
        '<div><span>TRACE 기록</span><b>' + (cst && cst.recorded ? 'd6 결과 기록됨' : '미기록') + '</b></div>' +
        '</div></div>';
      html += '<div class="d-block"><h4>자동 생성 통화 대본 — ' + esc(it.csScript.holder ? (it.csScript.holder.name + (it.csScript.holder.title ? ' ' + it.csScript.holder.title : '') + ' 명함 건') : (it.csScript.receiptNo || '')) + '</h4>' +
        (it.csScript.lines || []).map(function (l) {
          return '<div class="d-script-step"><b>' + esc(l.label || l.role) + '</b>' + esc(l.text) + '</div>';
        }).join('') + '</div>';
    }

    html += '<div class="d-block"><h4>발신 상태머신</h4><ul class="timeline">' + STATE_FLOW.map(function (st, i) {
      var prog = flowProgress(it.status);
      var cls = i < prog ? 'done' : (i === prog ? 'now' : '');
      return '<li class="' + cls + '"><span class="tdot"></span><span class="tn">' + esc(st[0]) + '</span><span>' + esc(st[1]) + '</span></li>';
    }).join('') + '</ul></div>';

    if (script) {
      html += '<div class="d-block"><h4>발신 스크립트 — ' + esc(script.title) + '</h4>' +
        script.steps.map(function (s, i) {
          return '<div class="d-script-step"><b>' + (i + 1) + '. ' + esc(s.t) + (s.req ? ' <span style="color:var(--gold)">*필수 응답</span>' : '') + '</b>' + esc(s.d) + '</div>';
        }).join('') + '</div>';
    }

    var extraction = it.extraction || synthExtraction(it);
    html += '<div class="d-block"><h4>구조화 추출 (Post-call Extraction JSON)</h4><pre class="json-card">' + esc(JSON.stringify(extraction, null, 2)) + '</pre></div>';

    $('drawerBody').innerHTML = html;
    $('drawerBackdrop').hidden = false;
    $('itemDrawer').classList.add('open');
    $('itemDrawer').setAttribute('aria-hidden', 'false');
    document.body.style.overflow = 'hidden';
  }

  function closeDrawer() {
    state.openId = null;
    $('drawerBackdrop').hidden = true;
    $('itemDrawer').classList.remove('open');
    $('itemDrawer').setAttribute('aria-hidden', 'true');
    document.body.style.overflow = '';
  }
  $('drawerClose').addEventListener('click', closeDrawer);
  $('drawerBackdrop').addEventListener('click', closeDrawer);
  document.addEventListener('keydown', function (e) { if (e.key === 'Escape') closeDrawer(); });

  function synthExtraction(it) {
    return {
      call_id: it.id,
      campaign: it.campaign,
      target: it.target,
      contact: it.contact,
      call_result: (STATUS_META[it.status] || { label: it.status }).label,
      summary: it.summary || '',
      next_action: it.nextAction || '',
      attempts: it.attempts || 0,
      max_attempts: it.maxAttempts || 3,
      connected: !!CONNECTED_STATUS[it.status],
      ppr: it.status === 'ppr',
    };
  }

  /* ───────────────────────── EDC 라이브 API ───────────────────────── */
  var EDC_API = 'https://api.aidodo.kr/v1/edc';

  function setEdcPill(mode, detail) {
    var el = $('pillEdc');
    if (mode === 'live') {
      el.className = 'pill ok';
      el.innerHTML = '<b>EDC API</b> 연결됨 · 대기 ' + esc(detail || '32') + '건';
    } else if (mode === 'loading') {
      el.className = 'pill';
      el.innerHTML = '<b>EDC API</b> 연결 중…';
    } else {
      el.className = 'pill warn';
      el.innerHTML = '<b>EDC</b> 스냅샷(32건) · ' + esc(detail || '오프라인');
    }
  }

  function loadEdcLive() {
    setEdcPill('loading');
    var allow = location.hostname === 'cloud.aidodo.kr' || urlParams.get('edcLive') === '1';
    if (!allow) {
      state.edcMode = 'snapshot';
      setEdcPill('snapshot', '시연 모드');
      return Promise.resolve(false);
    }
    var headersJson = { 'Content-Type': 'application/json' };
    return fetch(EDC_API + '/api/v1/auth/demo-login', {
      method: 'POST', headers: headersJson, credentials: 'omit', body: JSON.stringify({ tenant: 'krsys-edc' }),
    })
      .then(function (r) { return r.json(); })
      .then(function (j) {
        var token = j && j.success && j.data && j.data.token;
        if (!token) throw new Error('demo-login 실패');
        var auth = { Authorization: 'Bearer ' + token };
        return Promise.all([
          fetch(EDC_API + '/api/v1/edc/calls?size=50&tenant=krsys-edc', { headers: auth, credentials: 'omit' }).then(function (r) { return r.json(); }),
          fetch(EDC_API + '/api/v1/edc/dashboard/summary?tenant=krsys-edc', { headers: auth, credentials: 'omit' }).then(function (r) { return r.json(); }),
          fetch(EDC_API + '/api/v1/edc/meta?tenant=krsys-edc', { headers: auth, credentials: 'omit' }).then(function (r) { return r.json(); }),
        ]);
      })
      .then(function (res) {
        var callsRes = res[0], sumRes = res[1], metaRes = res[2];
        if (!callsRes || callsRes.success === false || !callsRes.data || !Array.isArray(callsRes.data.items)) throw new Error('calls 응답 오류');
        var liveItems = callsRes.data.items.map(edcApiCallToItem);
        // 기존 EDC 아이템 교체(시뮬레이션으로 바뀐 상태 유지)
        var prevById = {};
        state.items.forEach(function (it) { if (it.campaign === 'edc') prevById[it.id] = it; });
        liveItems = liveItems.map(function (it) {
          var p = prevById[it.id];
          if (p && p.simulated) return p;
          return it;
        });
        var others = state.items.filter(function (it) { return it.campaign !== 'edc'; });
        state.items = liveItems.concat(others);
        if (sumRes && sumRes.success && sumRes.data && sumRes.data.calls) {
          state.edcQueued = Number(sumRes.data.calls.queued || liveItems.length);
        } else {
          state.edcQueued = liveItems.filter(function (i) { return i.status === 'scheduled'; }).length;
        }
        if (metaRes && metaRes.success && metaRes.data) {
          state.edcMeta = metaRes.data;
          if (metaRes.data.aiNotice) SCRIPTS.edc.notice = metaRes.data.aiNotice;
          if (Array.isArray(metaRes.data.scriptBranches) && metaRes.data.scriptBranches.length) {
            SCRIPTS.edc.branches = metaRes.data.scriptBranches.map(function (b) { return b.code + ' — ' + b.label; });
          }
          if (metaRes.data.scriptGuide && metaRes.data.scriptGuide.length) {
            SCRIPTS.edc.meta = '출처: ' + ((metaRes.data.scriptGuide && metaRes.data.scriptGuide.source) || 'KREP 고객센터 중복거래 스크립트(2026.12)') + ' · 6단계 + ' + (metaRes.data.scriptBranches || []).length + '분기';
          }
        }
        state.edcMode = 'live';
        setEdcPill('live', state.edcQueued);
        refreshUi();
        return true;
      })
      .catch(function () {
        state.edcMode = 'snapshot';
        setEdcPill('snapshot', '연결 안 됨');
        return false;
      });
  }

  $('btnRefreshEdc').addEventListener('click', function () {
    if (state.edcMode === 'live' || location.hostname === 'cloud.aidodo.kr') {
      loadEdcLive();
    } else {
      refreshUi();
    }
  });

  /* ───────────────────────── CS 민원·판크 회신 큐 (api.aidodo.kr/v1/out-call/cs-queue) ───────────────────────── */
  var OUT_CALL_API = 'https://api.aidodo.kr/v1/out-call';
  var CS_API = 'https://api.aidodo.kr/v1/cs-suite';

  function csChannelLabel(ch) {
    if (!ch) return '연결 상태 확인 중';
    return ch.live ? 'Twilio 실발신 준비' : '시뮬레이션 모드';
  }

  function setCsPill(mode, detail) {
    var el = $('pillCs');
    if (!el) return;
    if (mode === 'live') {
      el.className = 'pill ok';
      el.innerHTML = '<b>CS 회신 큐</b> Twilio 실발신 준비 · 대기 ' + esc(detail || '0') + '건';
    } else if (mode === 'mock') {
      el.className = 'pill warn';
      el.innerHTML = '<b>CS 회신 큐</b> 시뮬레이션 모드 · 대기 ' + esc(detail || '0') + '건';
    } else if (mode === 'loading') {
      el.className = 'pill';
      el.innerHTML = '<b>CS 회신 큐</b> 확인 중…';
    } else {
      el.className = 'pill bad';
      el.innerHTML = '<b>CS 회신 큐</b> 연결 안 됨';
    }
  }

  function csQueueToItem(c) {
    var holder = c.holder && c.holder.name ? c.holder.name + (c.holder.title ? ' ' + c.holder.title : '') : null;
    var cname = c.customerName && !/^\d{1,3}-?\*{2,}/.test(String(c.customerName)) ? c.customerName : c.receiptNo;
    var target = (holder ? holder + ' · ' : '') + cname;
    var st = c.callState || null;
    var status = 'scheduled';
    if (st && st.completed) status = (st.lastOutcome === 'no_answer') ? 'no_answer' : (st.lastOutcome === 'refused' ? 'refused' : 'connected');
    else if (c.status === 'needs_owner_approval') status = 'ppr';
    return {
      id: c.receiptNo, campaign: 'cs_callback', target: target,
      contact: c.contact || '—',
      subtype: (c.category || '문의') + ' · ' + (c.sourceLabel || c.source || 'CS'),
      detail: (c.summary || '').slice(0, 180),
      status: status, attempts: (st && st.attemptCount) || 0, maxAttempts: 3,
      nextRetry: st && st.lastStatus ? ('마지막 발신 ' + st.lastStatus) : (c.status === 'needs_owner_approval' ? '대표 승인 대기 · 회신 대기' : '회신 대기'),
      summary: (st && st.summary) || (c.statusLabel ? ('민원 상태: ' + c.statusLabel) : ''),
      nextAction: st && st.lastOutcome ? st.lastOutcome : '',
      live: true, source: 'CS 회신 큐 (cs-queue)', cs: c, csScript: c.script || null,
    };
  }

  function csScriptPreview(script) {
    if (!script || !Array.isArray(script.lines)) return '';
    var lines = script.lines.slice(0, 4);
    return lines.map(function (l) {
      return '<span class="cs-q-line"><b>' + esc(l.label || l.role) + '</b> ' + esc(l.text) + '</span>';
    }).join('');
  }

  function renderCsQueue() {
    var list = $('csQueueList');
    if (!list) return;
    var ch = state.csChannel;
    $('csQueueMode').textContent = ch ? csChannelLabel(ch) + (ch.live ? '' : ' — TWILIO_* 키 미설정') : (state.csMode === 'error' ? '연결 안 됨' : (state.csMode === 'snapshot' ? '시연 모드' : '확인 중…'));
    $('csQueueCount').textContent = state.csMode === 'snapshot' ? '시연 모드' : (state.csItems.length + '건 대기 · d6 통합 AI 고객센터');
    var msg = $('csQueueMsg');
    if (msg) {
      msg.className = 'cs-queue-msg' + (state.csMessageCls ? ' ' + state.csMessageCls : '');
      msg.textContent = state.csMessage || '';
    }
    if (!state.csItems.length) {
      list.innerHTML = '';
      $('csQueueEmpty').hidden = !(state.csMode === 'live' || state.csMode === 'mock');
      return;
    }
    $('csQueueEmpty').hidden = true;
    list.innerHTML = state.csItems.map(function (c) {
      var item = findItem(c.receiptNo);
      var sm = item ? (STATUS_META[item.status] || { label: item.status, cls: 'muted' }) : { label: c.statusLabel || c.status, cls: 'muted' };
      var modeBadge = state.csMode === 'live'
        ? '<span class="badge ok">Twilio 실발신 준비</span>'
        : '<span class="badge warn">시뮬레이션 모드</span>';
      var st = c.callState || null;
      var stLine = st
        ? '<span>시도 <b>' + esc(st.attemptCount || 0) + '회</b></span><span>마지막 <b>' + esc(st.lastStatus || '–') + '</b></span>' + (st.recorded ? '<span>TRACE <b>기록됨</b></span>' : '')
        : '<span>시도 <b>0회</b></span><span>회신 대기</span>';
      return '<article class="cs-q-item" data-cs-item="' + esc(c.receiptNo) + '">' +
        '<div class="cs-q-head"><span class="cs-q-receipt">' + esc(c.receiptNo) + '</span>' +
          '<span class="badge ' + sm.cls + '">' + esc(sm.label) + '</span>' + modeBadge + '</div>' +
        '<div class="cs-q-meta">' +
          '<span>연락처 <b>' + esc(c.contact || '—') + '</b></span>' +
          '<span>유입 <b>' + esc(c.sourceLabel || c.source || '–') + '</b></span>' +
          '<span>대상 <b>' + esc(c.holder ? (c.holder.name + (c.holder.title ? ' ' + c.holder.title : '') + ' 명함') : (item ? item.target : (c.customerName || '–'))) + '</b></span>' +
          stLine + '</div>' +
        '<div class="cs-q-script" aria-label="자동 생성 대본 미리보기">' + csScriptPreview(c.script) + '</div>' +
        '<div class="cs-q-actions">' +
          '<button class="btn btn-primary btn-sm" type="button" data-cs-call="' + esc(c.receiptNo) + '">☎ 발신 요청</button>' +
          '<button class="btn btn-outline btn-sm" type="button" data-cs-open="' + esc(c.receiptNo) + '">상세 · 전체 대본</button>' +
          '<button class="btn btn-outline btn-sm" type="button" data-cs-sim="' + esc(c.receiptNo) + '">시뮬레이터로 보기</button>' +
        '</div></article>';
    }).join('');
  }

  function loadCsQueue() {
    setCsPill('loading');
    var allow = location.hostname === 'cloud.aidodo.kr' || urlParams.get('csLive') === '1';
    if (!allow) {
      state.csMode = 'snapshot';
      renderCsQueue();
      return Promise.resolve(false);
    }
    return fetch(OUT_CALL_API + '/cs-queue?tenant=krsys', { credentials: 'omit' })
      .then(function (r) { return r.json(); })
      .then(function (j) {
        if (!j || !j.ok) throw new Error((j && j.message) || 'cs-queue 응답 오류');
        state.csChannel = j.channel || null;
        state.csItems = Array.isArray(j.items) ? j.items : [];
        state.csMode = state.csChannel && state.csChannel.live ? 'live' : 'mock';
        var mapped = state.csItems.map(csQueueToItem);
        var others = state.items.filter(function (it) { return it.campaign !== 'cs_callback'; });
        state.items = mapped.concat(others);
        setCsPill(state.csMode, state.csItems.length);
        renderCsQueue();
        refreshUi();
        return true;
      })
      .catch(function (err) {
        state.csMode = 'error';
        state.csMessage = 'CS 회신 큐 연결 실패 — ' + String(err && err.message || err).slice(0, 120);
        state.csMessageCls = 'bad';
        setCsPill('error');
        renderCsQueue();
        return false;
      });
  }

  function postCsCall(receiptNo) {
    state.csMessage = '발신 요청 중 — ' + receiptNo + ' …';
    state.csMessageCls = '';
    renderCsQueue();
    return fetch(CS_API + '/api/v1/auth/demo-login?tenant=krsys', {
      method: 'POST', headers: { 'Content-Type': 'application/json' }, credentials: 'omit', body: JSON.stringify({}),
    })
      .then(function (r) { return r.json(); })
      .then(function (j) {
        var token = j && j.data && j.data.token;
        if (!token) throw new Error('CS 콘솔 토큰 없음');
        return fetch(OUT_CALL_API + '/cs-queue/call', {
          method: 'POST', credentials: 'omit',
          headers: { 'Content-Type': 'application/json', Authorization: 'Bearer ' + token },
          body: JSON.stringify({ receiptNo: receiptNo, tenant: 'krsys' }),
        });
      })
      .then(function (r) { return r.json().then(function (j) { return { status: r.status, json: j || {} }; }); })
      .then(function (out) {
        var j = out.json;
        if (j.ok && j.simulated) {
          state.csMessage = (j.message || 'TWILIO_* 키 미설정(시뮬레이션 모드)') + ' — ' + receiptNo + ' 대본 준비 완료(실발신 없음)';
          state.csMessageCls = 'warn';
        } else if (j.ok && j.dialed) {
          state.csMessage = 'Twilio 실제 발신 요청 완료 — ' + receiptNo + ' · CallSid ' + (j.callSid || '–') + ' · 상태 ' + (j.status || '–');
          state.csMessageCls = 'ok';
        } else {
          state.csMessage = (j.message || j.error || '발신 요청 실패') + (out.status ? ' (HTTP ' + out.status + ')' : '');
          state.csMessageCls = 'bad';
        }
      })
      .catch(function (err) {
        state.csMessage = '발신 요청 실패 — ' + String(err && err.message || err).slice(0, 140);
        state.csMessageCls = 'bad';
      })
      .then(function () { return loadCsQueue(); });
  }

  $('csQueueList').addEventListener('click', function (e) {
    var callBtn = e.target.closest('[data-cs-call]');
    if (callBtn) { postCsCall(callBtn.getAttribute('data-cs-call')); return; }
    var openBtn = e.target.closest('[data-cs-open]');
    if (openBtn) { openDrawer(openBtn.getAttribute('data-cs-open')); return; }
    var simBtn = e.target.closest('[data-cs-sim]');
    if (simBtn) {
      var rid = simBtn.getAttribute('data-cs-sim');
      $('simCampaign').value = 'cs_callback';
      fillTargets();
      $('simTarget').value = rid;
      renderScriptPanel();
      updateGuardMini();
      var t = $('sim');
      if (t && t.scrollIntoView) t.scrollIntoView({ behavior: 'smooth', block: 'start' });
    }
  });
  $('btnRefreshCs').addEventListener('click', function () { loadCsQueue(); });

  /* ───────────────────────── 스크립트 패널 ───────────────────────── */
  function renderScriptPanel() {
    var cid = $('simCampaign').value || 'edc';
    var sc = SCRIPTS[cid];
    $('scriptTitle').textContent = sc.title;
    $('scriptMeta').textContent = sc.meta;
    $('scriptNotice').textContent = sc.notice;
    $('scriptSteps').innerHTML = sc.steps.map(function (s, i) {
      return '<li class="script-step"><span class="no">' + (i + 1) + '</span><div><b>' + esc(s.t) +
        (s.req ? '<span class="req">필수 응답</span>' : '') + '</b><p>' + esc(s.d) + '</p></div></li>';
    }).join('');
    $('scriptBranches').innerHTML = sc.branches.map(function (b) {
      var parts = String(b).split(' — ');
      return '<span class="br">' + (parts.length > 1 ? '<b>' + esc(parts[0]) + '</b>' + esc(parts.slice(1).join(' — ')) : esc(b)) + '</span>';
    }).join('');
  }

  /* ───────────────────────── 시뮬레이터 ───────────────────────── */
  function initSimForm() {
    $('simCampaign').innerHTML = CAMP_ORDER.map(function (cid) {
      return '<option value="' + cid + '">' + esc(CAMPAIGNS[cid].name) + '</option>';
    }).join('');
    $('simCampaign').value = 'edc';
    fillTargets();
    $('simCampaign').addEventListener('change', function () { fillTargets(); renderScriptPanel(); updateGuardMini(); });
    $('simTarget').addEventListener('change', updateGuardMini);
    $('simOutcome').addEventListener('change', function () {});
    $('simRun').addEventListener('click', runSimulation);
    $('simClear').addEventListener('click', clearSim);
    renderScriptPanel();
    updateGuardMini();
    renderStates([]);
  }

  function fillTargets() {
    var cid = $('simCampaign').value;
    var items = state.items.filter(function (it) { return it.campaign === cid; });
    $('simTarget').innerHTML = items.map(function (it) {
      return '<option value="' + esc(it.id) + '">' + esc(it.target + ' · ' + it.subtype + (it.status === 'scheduled' ? '' : ' (' + (STATUS_META[it.status] || { label: it.status }).label + ')')) + '</option>';
    }).join('');
    if (!items.length) {
      $('simTarget').innerHTML = '<option value="">대상 없음</option>';
    }
  }

  function updateGuardMini() {
    var it = findItem($('simTarget').value);
    var cid = $('simCampaign').value;
    var camp = CAMPAIGNS[cid] || {};
    var chips = [];
    if (it && it.status === 'refused') {
      chips.push('<span class="gm warn">DNC 등록 — 발신 차단</span>');
    } else {
      chips.push('<span class="gm">발신 허용 시간 ' + esc(camp.window || '09:00–18:00 KST') + '</span>');
      chips.push('<span class="gm">DNC 조회 통과</span>');
      chips.push('<span class="gm">야간(21:00–08:00) 차단 아님</span>');
      chips.push('<span class="gm">AI 고지 문구 포함</span>');
    }
    $('simGuardMini').innerHTML = chips.join('');
  }

  var SIM_STATES = [
    ['queued', '예약'], ['initiated', '발신'], ['ringing', '연결 중'], ['in-progress', '통화 중'],
    ['call-disconnected', '통화 종료'], ['post-call', '후처리·추출'], ['completed', '완료'],
  ];

  function renderStates(progressIdx) {
    // progressIdx: -1 = idle, 0..6 = 현재 단계(앞은 done), 7 = all done
    var el = $('simStates');
    el.innerHTML = SIM_STATES.map(function (s, i) {
      var cls = '';
      if (progressIdx >= 0) {
        if (i < progressIdx || progressIdx >= SIM_STATES.length) cls = 'done';
        else if (i === progressIdx) cls = 'now';
      }
      return '<span class="state-chip ' + cls + '">' + esc(s[1]) + '</span>';
    }).join('');
  }

  function appendTurn(turn) {
    var li = document.createElement('li');
    li.className = 'turn ' + turn.who;
    var html = '<span class="who">' + esc(turn.who === 'ai' ? 'AI' : turn.who === 'caller' ? '고객' : turn.who === 'agent' ? '담당자' : '시스템') + '</span><span class="txt">';
    html += esc(turn.text).replace(/PPR/g, '<b>PPR</b>').replace(/DNC/g, '<b>DNC</b>').replace(/Warm Handoff/g, '<b>Warm Handoff</b>').replace(/복구|수신거부/g, function (m) { return '<b>' + m + '</b>'; });
    html += '</span>';
    li.innerHTML = html;
    $('simTurns').appendChild(li);
  }

  function clearSim() {
    state.simTimer.forEach(function (t) { clearTimeout(t); });
    state.simTimer = [];
    state.simRunning = false;
    $('simTurns').innerHTML = '';
    $('simVerdict').hidden = true;
    $('simStage').setAttribute('data-state', 'idle');
    $('simStatusTitle').textContent = '대기 중 — 발신 대상과 결과 가정을 고르세요';
    $('simStatusSub').textContent = 'queued → initiated → ringing → in-progress → call-disconnected → post-call → completed';
    renderStates([]);
    $('simRun').disabled = false;
  }

  function resolveOutcome(cid, it, chosen) {
    if (chosen && chosen !== 'auto') return chosen;
    if (cid === 'cs_callback') return 'completed';
    if (cid === 'edc') return 'agreed';
    if (cid === 'renewal') return 'agreed';
    if (cid === 'inspection') return 'reserved';
    if (cid === 'happycall') return 'happycall';
    if (cid === 'sales') return 'agreed';
    return 'agreed';
  }

  function bucketOf(amt) { return Math.floor(Number(amt || 0) / 10000) + '만원대'; }

  /* 통화 시나리오 + 구조화 추출 생성 */
  function simulateScript(cid, it, outcome) {
    var camp = CAMPAIGNS[cid];
    var name = it.target, detail = it.detail || it.subtype || '';
    var attempt = (it.attempts || 0) + 1;
    var maxAttempts = it.maxAttempts || 3;
    var turns = [];
    var nextAction = '', summary = '', resultLabel = '', jsonResult = '', ppr = false, retry = null, connected = true;

    var stateIntro = { who: 'system', text: '상태 전이: queued → initiated → ringing → in-progress (실제 통신 발신 없음 · 시뮬레이션)' };

    if (outcome === 'no_answer') {
      connected = false;
      var exhausted = attempt >= maxAttempts;
      var interval = [30, 60, 120][Math.min(attempt - 1, 2)];
      turns.push({ who: 'system', text: '상태 전이: queued → initiated → ringing → 40초 무응답 → no-answer' });
      if (exhausted) {
        retry = { attempt: attempt, max_attempts: maxAttempts, next_retry_minutes: null, exhausted: true };
        resultLabel = '부재중 · 재시도 소진';
        jsonResult = '부재중(NO_ANSWER)';
        summary = '부재중 ' + attempt + '회 — 재시도 상한 ' + maxAttempts + '회 소진 → 종결';
        nextAction = '재시도 소진 · 종결(더 이상 발신 안 함)';
        turns.push({ who: 'system', text: '재시도 정책: 최대 시도 ' + maxAttempts + '회 소진 → 재발신 종결 · 완료' });
      } else {
        retry = { attempt: attempt, max_attempts: maxAttempts, next_retry_minutes: interval, exhausted: false };
        resultLabel = '부재중 · 재발신 대기';
        jsonResult = '부재중(NO_ANSWER)';
        summary = '부재중 — ' + interval + '분 후 재발신 예약 (' + attempt + '/' + maxAttempts + ')';
        nextAction = '+ ' + interval + '분 후 재발신 (' + attempt + '/' + maxAttempts + ')';
        turns.push({ who: 'system', text: '재시도 정책(retry_config): no-answer → ' + interval + '분 간격 widening backoff · 시도 ' + attempt + '/' + maxAttempts + ' → ' + interval + '분 후 재발신 예약' });
      }
    } else if (outcome === 'refused') {
      resultLabel = '거부 · DNC';
      jsonResult = '거부(CALL_REFUSED · COMPLAINT_OPT_OUT)';
      summary = '수신거부 요청 — DNC 등록 · 재발신 차단';
      nextAction = 'DNC 등록 · 재발신 차단';
      turns.push(stateIntro);
      turns.push({ who: 'ai', text: (cid === 'edc' ? SCRIPTS.edc.notice + ' ' + name + ' 맞으십니까?' : SCRIPTS[cid].notice + ' ' + name + ' 담당자님 맞으신가요?') });
      turns.push({ who: 'caller', text: '그런 전화 그만해 주세요. 수신거부 할게요.' });
      turns.push({ who: 'system', text: '수신거부·민원 발화 감지 → 즉시 COMPLAINT_OPT_OUT 경로 · DNC 등록 · 재발신 차단' });
      turns.push({ who: 'ai', text: '불편을 드려 죄송합니다. 수신거부로 등록해 드리겠습니다. 다시 연락드리지 않겠습니다.' });
    } else if (outcome === 'transfer') {
      ppr = true; resultLabel = 'PPR 승인 대기'; jsonResult = '담당자 이관(TRANSFER · PPR)';
      summary = '담당자 확인·승인 필요 — PPR 승인 대기로 상신';
      nextAction = 'PPR 승인 대기 · 담당자 확인';
      turns.push(stateIntro);
      turns.push({ who: 'ai', text: SCRIPTS[cid].notice + ' ' + name + ' 담당자님 맞으신가요?' });
      turns.push({ who: 'caller', text: '네, 그런데 그 건은 제가 결정할 수 없어서 담당자 확인이 필요해요.' });
      turns.push({ who: 'system', text: 'PPR 가드레일: 약정·조건 확인 필요 → 담당자 이관 · 승인 대기 큐 상신' });
      turns.push({ who: 'ai', text: '네, 담당자님께 통화 요약과 함께 전달드리겠습니다. 감사합니다.' });
    } else {
      // connected outcomes: agreed / reserved / happycall
      turns.push(stateIntro);
      if (cid === 'edc') {
        var amtBucket = bucketOf(it.amountKrw);
        var approvalAt = it.approvalAt || detail;
        var reason = it.dup ? '중복거래' : (it.cex ? '결제 반려(카드 예외)' : '정보 불일치');
        turns.push({ who: 'ai', text: SCRIPTS.edc.notice + ' ' + name + ' 맞으십니까?' });
        turns.push({ who: 'caller', text: '네, 맞습니다.' });
        turns.push({ who: 'ai', text: '감사합니다. 지금 통화 가능하십니까?' });
        turns.push({ who: 'caller', text: '네, 괜찮습니다.' });
        turns.push({ who: 'ai', text: approvalAt + '에 승인 ' + (it.approvalCount || 2) + '건, ' + amtBucket + ' 거래가 ' + reason + '으로 확인이 필요합니다. 이 거래, 기억나십니까?' });
        if (outcome === 'agreed') {
          turns.push({ who: 'caller', text: it.dup ? '아, 한 건은 취소한 걸로 알고 있는데요.' : it.cex ? '카드사에서 반려됐다고 연락받았어요.' : '잠깐만요, 제가 확인해 볼게요.' });
          turns.push({ who: 'system', text: '판정: 정상 확인(NORMAL) → 보류해제 > 처리완료 > 통화성공' });
          turns.push({ who: 'ai', text: '확인 감사합니다. 보류건은 정상 거래로 처리하고, 최종 취소 여부는 카드사 확인 후 반영됩니다. 통화해 주셔서 감사합니다.' });
          resultLabel = '합의'; jsonResult = '정상 확인(CONFIRMED)'; summary = '정상 확인 — 보류해제·처리완료'; nextAction = '보류해제 자동 반영 · D+1 매입전송';
        } else if (outcome === 'reserved') {
          turns.push({ who: 'caller', text: '지금은 손님이 많아서 통화가 어려워요. 오후 3시 30분 이후에 다시 전화 주세요.' });
          turns.push({ who: 'system', text: '재통화 약속(CALLBACK) — 15:30 재통화 예약' });
          turns.push({ who: 'ai', text: '알겠습니다. 오후 3시 30분에 다시 연락드리겠습니다. 감사합니다.' });
          resultLabel = '예약'; jsonResult = '재통화 예약(CALLBACK)'; summary = '재통화 예약 — 오늘 15:30'; nextAction = '15:30 재통화';
        } else {
          // happycall on EDC → treated as connected satisfied
          turns.push({ who: 'caller', text: '네, 잘 쓰고 있습니다. 크게 불편한 건 없어요.' });
          turns.push({ who: 'system', text: '판정: 정상 확인(NORMAL) → 보류해제 > 처리완료 > 통화성공' });
          turns.push({ who: 'ai', text: '확인 감사합니다. 통화해 주셔서 감사합니다.' });
          resultLabel = '합의'; jsonResult = '정상 확인(CONFIRMED)'; summary = '정상 확인 — 보류해제·처리완료'; nextAction = '보류해제 자동 반영 · D+1 매입전송';
        }
      } else if (cid === 'renewal') {
        turns.push({ who: 'ai', text: '안녕하세요, 케이알시스 유지보수 담당 AI입니다. ' + name + ' 담당자님 맞으신가요? 2027년 유지보수 계약 만료 안내드리려고 연락드렸습니다.' });
        turns.push({ who: 'caller', text: '네, 맞습니다.' });
        turns.push({ who: 'ai', text: detail + '으로 확인됩니다. 만료 전에 갱신 견적서를 보내드려도 될까요?' });
        if (outcome === 'reserved') {
          turns.push({ who: 'caller', text: '지금은 통화가 어려워요. 12월 17일 오전 10시에 다시 전화 주세요.' });
          turns.push({ who: 'system', text: '재통화 약속(CALLBACK) — 12-17 10:00 재통화 예약' });
          turns.push({ who: 'ai', text: '네, 12월 17일 오전 10시에 다시 연락드리겠습니다. 감사합니다.' });
          resultLabel = '예약'; jsonResult = '재통화 예약(CALLBACK)'; summary = '재통화 예약 — 12-17 10:00'; nextAction = '12-17 10:00 재통화';
        } else {
          turns.push({ who: 'caller', text: '네, 갱신 견적서 보내주세요. 갱신하겠습니다.' });
          turns.push({ who: 'system', text: '목표 달성: 합의 — 다음 액션: 갱신 견적 발송' });
          turns.push({ who: 'ai', text: '감사합니다. 갱신 견적서를 이메일로 보내드리겠습니다.' });
          resultLabel = '합의'; jsonResult = '합의(AGREED · 갱신)'; summary = '갱신 의사 확인 — 갱신 견적서 발송'; nextAction = '갱신 견적 발송';
        }
      } else if (cid === 'inspection') {
        turns.push({ who: 'ai', text: '안녕하세요, 케이알시스 정기점검 안내 AI입니다. ' + name + ' 담당자님 맞으신가요? ' + it.subtype + ' 일정 확인차 연락드렸습니다.' });
        turns.push({ who: 'caller', text: '네, 맞습니다.' });
        turns.push({ who: 'ai', text: detail + ' 관련해서 이번 주 방문 가능한 일정을 조율하고 싶습니다.' });
        if (outcome === 'reserved' || outcome === 'agreed') {
          turns.push({ who: 'caller', text: '12월 18일 오후 2시에 가능합니다.' });
          turns.push({ who: 'system', text: '목표 달성: 예약 — 12-18 14:00 방문 확정' });
          turns.push({ who: 'ai', text: '12월 18일 오후 2시로 확정해 드렸습니다. 방문 전에 다시 안내드리겠습니다.' });
          resultLabel = '예약'; jsonResult = '일정 확정(RESERVED)'; summary = '방문 일정 확정 — 12-18 14:00'; nextAction = '방문 일정 등록';
        } else {
          turns.push({ who: 'caller', text: '네, 잘 쓰고 있습니다. 만족해요.' });
          turns.push({ who: 'system', text: '목표 달성: 해피콜 완료 — 만족도 5/5' });
          turns.push({ who: 'ai', text: '감사합니다. 좋은 하루 되세요.' });
          resultLabel = '해피콜 완료'; jsonResult = '해피콜 완료(HAPPYCALL)'; summary = '해피콜 완료 — 만족도 5/5'; nextAction = '품질 검수 완료';
        }
      } else if (cid === 'happycall') {
        turns.push({ who: 'ai', text: '안녕하세요, 케이알시스 품질검수 해피콜입니다. ' + name + ' 담당자님 맞으신가요? 납품·설치 후 이용에 불편한 점은 없으셨나요?' });
        turns.push({ who: 'caller', text: '네, 잘 쓰고 있습니다. 만족합니다.' });
        turns.push({ who: 'system', text: '목표 달성: 해피콜 완료 — 만족도 5/5' });
        turns.push({ who: 'ai', text: '감사합니다. 추가 문의는 대표번호로 연락 주세요. 좋은 하루 되세요.' });
        resultLabel = '해피콜 완료'; jsonResult = '해피콜 완료(HAPPYCALL)'; summary = '해피콜 완료 — 만족도 5/5'; nextAction = '품질 검수 완료';
      } else if (cid === 'cs_callback') {
        var csScript = it.csScript || {};
        var csLines = (csScript.spokenLines && csScript.spokenLines.length) ? csScript.spokenLines : [{ text: SCRIPTS.cs_callback.notice }];
        turns.push({ who: 'system', text: 'cs-queue 자동 대본 — ' + ((csScript.holder && csScript.holder.name) ? (csScript.holder.name + ' 명함 건') : it.id) });
        turns.push({ who: 'ai', text: csLines[0].text });
        turns.push({ who: 'caller', text: '네, 듣고 있습니다.' });
        if (csLines.length > 1) turns.push({ who: 'ai', text: csLines.slice(1).map(function (l) { return l.text; }).join(' ') });
        if (outcome === 'reserved' || outcome === 'callback_requested') {
          turns.push({ who: 'caller', text: '지금은 통화가 어려워요. 내일 오전 10시에 다시 전화 주세요.' });
          turns.push({ who: 'system', text: '재통화 약속(CALLBACK) — 내일 10:00 재통화 예약' });
          turns.push({ who: 'ai', text: '알겠습니다. 내일 오전 10시에 다시 연락드리겠습니다. 감사합니다.' });
          resultLabel = '통화 완료 · 재통화 예약'; jsonResult = '재통화 예약(CALLBACK)'; summary = '재통화 예약 — 내일 10:00'; nextAction = '내일 10:00 재통화';
        } else {
          turns.push({ who: 'caller', text: '네, 확인했습니다. 고맙습니다.' });
          turns.push({ who: 'system', text: '통화 결과 → CS 접수 대화 + 도도 광장 TRACE(d6) 기록' });
          turns.push({ who: 'ai', text: '감사합니다. 통화 내용은 AIDODO 통합 고객센터와 도도 광장 기록에 남기겠습니다.' });
          resultLabel = '통화 완료 · 안내 전달'; jsonResult = '통화 완료(COMPLETED)'; summary = '통화 완료 — 최신 처리 현황 안내'; nextAction = 'CS 접수 대화·TRACE(d6) 기록';
        }
      } else {
        // sales
        turns.push({ who: 'ai', text: '안녕하세요, 케이알시스 AIDODO 영업팀 AI입니다. ' + name + ' 담당자님께 ' + it.subtype + ' 안내드리려고 연락드렸습니다.' });
        turns.push({ who: 'caller', text: '네, 말씀하세요.' });
        if (outcome === 'reserved') {
          turns.push({ who: 'caller', text: '관심 있습니다. 다음 주 화요일 오전에 미팅 잡아주세요.' });
          turns.push({ who: 'system', text: '목표 달성: 미팅 예약 — 다음 주 화요일 10:00' });
          turns.push({ who: 'ai', text: '미팅 일정 잡아드리겠습니다. 자료와 함께 안내드리겠습니다.' });
          resultLabel = '예약'; jsonResult = '미팅 예약(RESERVED)'; summary = '미팅 예약 — 다음 주 화요일 10:00'; nextAction = '미팅 일정 등록';
        } else {
          turns.push({ who: 'caller', text: '네, 자료 보내주세요.' });
          turns.push({ who: 'system', text: '연결 성공 — 자료 발송 요청' });
          turns.push({ who: 'ai', text: '감사합니다. 요청하신 자료를 이메일로 보내드리겠습니다.' });
          resultLabel = '합의'; jsonResult = '관심 확인(AGREED)'; summary = '관심 확인 — 자료 발송 요청'; nextAction = '자료 발송';
        }
      }
    }

    // extraction JSON
    var extraction = {
      call_id: 'SIM-' + pad2(++state.seq),
      campaign: cid,
      target: it.target,
      contact: it.contact,
      connected: connected,
      call_result: jsonResult,
      summary: summary,
      next_action: nextAction,
      retry: retry,
      ppr: ppr,
      extracted_at: nowTime(),
    };
    return { turns: turns, extraction: extraction, resultLabel: resultLabel, summary: summary, nextAction: nextAction, retry: retry, ppr: ppr, outcome: outcome };
  }

  function statusFromOutcome(outcome, it, plan) {
    if (it.campaign === 'cs_callback' && (outcome === 'completed' || outcome === 'agreed')) return 'connected';
    if (outcome === 'no_answer') return plan.retry && plan.retry.exhausted ? 'exhausted' : 'no_answer';
    if (outcome === 'refused') return 'refused';
    if (outcome === 'transfer') return 'ppr';
    if (outcome === 'reserved') return 'reserved';
    if (outcome === 'happycall') return 'happycall';
    return 'agreed';
  }

  function runSimulation() {
    if (state.simRunning) return;
    var cid = $('simCampaign').value;
    var it = findItem($('simTarget').value);
    if (!it) return;
    if (it.status === 'refused') {
      $('simStatusTitle').textContent = '발신 차단 — DNC 등록 대상입니다';
      $('simStatusSub').textContent = '수신거부(DNC) 목록에 있어 발신하지 않습니다.';
      return;
    }
    state.simTimer.forEach(function (t) { clearTimeout(t); });
    state.simTimer = [];
    state.simRunning = true;
    $('simRun').disabled = true;

    var outcome = resolveOutcome(cid, it, $('simOutcome').value);
    var plan = simulateScript(cid, it, outcome);
    var item = it;
    var newAttempt = (item.attempts || 0) + 1;

    $('simTurns').innerHTML = '';
    $('simVerdict').hidden = true;
    $('simStage').setAttribute('data-state', 'running');
    $('simStatusTitle').textContent = '☎ 발신 준비 — ' + item.target;
    $('simStatusSub').textContent = '상태머신 queued → initiated → ringing → in-progress';
    renderStates(0);

    var t0 = 160;
    var timers = [];
    function later(fn, ms) { var id = setTimeout(fn, ms); state.simTimer.push(id); return id; }

    later(function () { renderStates(0); $('simStatusTitle').textContent = '예약 확인 — 발신 허용 시간·DNC 점검 통과'; }, t0);
    later(function () { renderStates(1); $('simStatusTitle').textContent = '☎ 발신 중 — ' + item.contact; }, t0 + 320);
    later(function () { renderStates(2); $('simStatusTitle').textContent = '연결 중 — ringing…'; }, t0 + 640);
    later(function () { renderStates(3); $('simStatusTitle').textContent = '통화 중 — AI 응대 (in-progress)'; }, t0 + 960);

    var base = t0 + 960;
    plan.turns.forEach(function (turn, idx) {
      later(function () { appendTurn(turn); }, base + 240 * (idx + 1));
    });
    var afterTurns = base + 240 * plan.turns.length + 200;

    later(function () { renderStates(4); $('simStatusTitle').textContent = '통화 종료 — call-disconnected'; }, afterTurns);
    later(function () { renderStates(5); $('simStatusTitle').textContent = '후처리 — 구조화 추출(Post-call Extraction) 중'; }, afterTurns + 260);
    later(function () {
      renderStates(6);
      $('simStage').setAttribute('data-state', 'done');
      $('simRun').disabled = false;
      finishSimulation(item, cid, plan);
    }, afterTurns + 520);
  }

  function finishSimulation(item, cid, plan) {
    state.simRunning = false;
    state.simTimer = [];
    var sm = STATUS_META[statusFromOutcome(plan.outcome, item, plan)] || { label: plan.resultLabel, cls: 'muted' };

    item.attempts = (item.attempts || 0) + 1;
    item.status = statusFromOutcome(plan.outcome, item, plan);
    item.summary = plan.summary;
    item.nextAction = plan.nextAction;
    item.simulated = true;
    item.extraction = plan.extraction;
    if (plan.outcome === 'no_answer') {
      if (plan.retry && plan.retry.exhausted) {
        item.nextRetry = '재시도 소진 — 종결';
      } else {
        var mins = plan.retry ? plan.retry.next_retry_minutes : 30;
        var d = new Date(Date.now() + mins * 60000);
        item.nextRetry = pad2(d.getHours()) + ':' + pad2(d.getMinutes()) + ' (+' + mins + '분)';
      }
    } else if (plan.outcome === 'refused') {
      item.nextRetry = 'DNC 차단';
    } else {
      item.nextRetry = '–';
    }

    $('simStatusTitle').textContent = '통화 종료 — ' + sm.label + ' · 구조화 추출 완료';
    $('simStatusSub').textContent = '상태: ' + statusFromOutcome(plan.outcome, item, plan) + ' · 발신 기록에 저장됨';

    var badge = $('simVerdictBadge');
    badge.className = 'badge ' + sm.cls;
    badge.textContent = sm.label;
    $('simVerdictRoute').textContent = '캠페인: ' + (CAMPAIGNS[cid] ? CAMPAIGNS[cid].name : cid) + ' · 대상: ' + item.target + ' · 시도 ' + item.attempts + '/' + (item.maxAttempts || 3);
    $('simResult').textContent = plan.extraction.call_result;
    $('simSummary').textContent = plan.summary;
    $('simNext').textContent = plan.nextAction;
    $('simRetry').textContent = plan.retry ? (plan.retry.exhausted ? '소진 · 종결' : '+' + plan.retry.next_retry_minutes + '분 후 (' + plan.retry.attempt + '/' + plan.retry.max_attempts + ')') : '–';
    $('simJson').textContent = JSON.stringify(plan.extraction, null, 2);
    $('simVerdict').hidden = false;

    // 발신 기록
    state.simLog.unshift({
      time: nowTime(), campaign: CAMPAIGNS[cid] ? CAMPAIGNS[cid].name : cid, target: item.target,
      result: sm.label, badgeCls: sm.cls, summary: plan.summary, nextAction: plan.nextAction,
    });
    renderSimLog();
    refreshUi();
  }

  function renderSimLog() {
    $('simLogCount').textContent = state.simLog.length + '건';
    if (!state.simLog.length) {
      $('simLogBody').innerHTML = '';
      $('simLogEmpty').hidden = false;
      return;
    }
    $('simLogEmpty').hidden = true;
    $('simLogBody').innerHTML = state.simLog.map(function (l) {
      return '<tr style="cursor: default">' +
        '<td class="td-num">' + esc(l.time) + '</td>' +
        '<td class="td-src">' + esc(l.campaign) + '</td>' +
        '<td class="td-target">' + esc(l.target) + '</td>' +
        '<td><span class="badge ' + l.badgeCls + '">' + esc(l.result) + '</span></td>' +
        '<td class="td-sum"><span class="sum-line">' + esc(l.summary) + '</span></td>' +
        '<td class="td-src hide-sm">' + esc(l.nextAction) + '</td>' +
        '</tr>';
    }).join('');
  }

  /* ───────────────────────── PPR 가드레일 ───────────────────────── */
  function renderGuardGrid() {
    var pending = state.ppr.filter(function (p) { return p.status === 'pending'; }).length;
    var rules = [
      { t: '대규모 일괄 발신 게이트', d: '100건(chunk) 초과 — 1,200건 배치 등 대규모 일괄 발신은 담당자 승인(PPR) 후 발신. 승인 전 발신 0건.', state: 'warn', st: '승인 필요 (' + pending + ' 대기)' },
      { t: '약정·환불·보상 안내', d: '약정 조건·갱신 안내 문구, 환불·보상 안내는 PPR 승인 문구로만 발신합니다.', state: 'warn', st: '승인 필요' },
      { t: '발신 허용 시간대', d: '공공기관 09:00–18:00 KST · EDC 업종별 창(음식점 09–11/15–20 등) · 야간 21:00–08:00 자동 차단.', state: 'ok', st: '가동' },
      { t: 'DNC 수신거부 체크', d: '발신 전 DNC 목록 대조 — 등록 번호는 차단하고 상태를 «거부 · DNC»로 기록.', state: 'ok', st: '가동' },
      { t: '재시도 상한', d: 'no-answer/busy → 30·60·120분 간격 최대 3회. EDC는 3영업일 내 최대 6회(10:30·15:30).', state: 'ok', st: '가동' },
      { t: 'AI 고지·녹취 필수', d: '“이 통화는 AI가 확인하는 전화이며, 확인 내용은 녹취됩니다” 고지 문구 누락 시 발신 차단.', state: 'ok', st: '가동' },
    ];
    $('guardGrid').innerHTML = rules.map(function (r) {
      return '<article class="guard-card' + (r.state === 'warn' ? ' on' : '') + '">' +
        '<h3>' + esc(r.t) + ' <span class="gstate ' + (r.state === 'warn' ? 'warn' : '') + '">' + esc(r.st) + '</span></h3>' +
        '<p>' + esc(r.d) + '</p></article>';
    }).join('');
  }

  function renderPprList() {
    var pending = state.ppr.filter(function (p) { return p.status === 'pending'; }).length;
    $('pprCount').textContent = '승인 대기 ' + pending + '건 · 전체 ' + state.ppr.length + '건';
    $('pprList').innerHTML = state.ppr.map(function (p) {
      var st = p.status;
      var badge = st === 'pending' ? '<span class="badge warn">담당자 승인 대기</span>' : st === 'approved' ? '<span class="badge ok">승인됨</span>' : '<span class="badge red">반려됨</span>';
      var acts = st === 'pending'
        ? '<div class="ppr-acts"><button type="button" class="ok" data-ppr="' + esc(p.id) + '" data-act="approved">승인(시연)</button><button type="button" class="no" data-ppr="' + esc(p.id) + '" data-act="rejected">반려</button></div>'
        : '';
      return '<li class="ppr-item ' + st + '"><div class="ppr-top">' + badge + '<b>' + esc(p.title) + '</b></div>' +
        '<div class="ppr-reason">' + esc(p.reason) + ' · ' + esc(p.at) + ' 접수</div>' + acts + '</li>';
    }).join('');
  }

  $('pprList').addEventListener('click', function (e) {
    var btn = e.target.closest('[data-ppr]');
    if (!btn) return;
    var id = btn.getAttribute('data-ppr');
    var act = btn.getAttribute('data-act');
    state.ppr.forEach(function (p) { if (p.id === id) p.status = act; });
    renderPprList();
    renderGuardGrid();
  });

  $('bulkRequest').addEventListener('click', function () {
    var cnt = parseInt($('bulkCount').value, 10);
    if (!isFinite(cnt) || cnt < 1) cnt = 1;
    var agr = $('bulkAgreement').checked;
    var msg = $('bulkMsg');
    if (cnt > 100 || agr) {
      state.pprSeq += 1;
      var reasons = [];
      if (cnt > 100) reasons.push('대규모 일괄 발신 (기준 100건 초과 · bulkChunkSize=100)');
      if (agr) reasons.push('약정 안내 문구 포함 — 담당자 승인 필요');
      state.ppr.unshift({
        id: 'PPR-' + (2600 + state.pprSeq), title: '일괄 발신 요청 — ' + num(cnt) + '건', reason: reasons.join(' · '), at: nowTime(), status: 'pending',
      });
      msg.className = 'bulk-msg warn';
      msg.textContent = 'PPR 담당자 승인 대기로 접수했습니다 — 승인 전 발신 0건. (' + reasons.join(' · ') + ')';
      renderPprList();
      renderGuardGrid();
    } else {
      msg.className = 'bulk-msg ok';
      msg.textContent = '기준 이내(' + num(cnt) + '건 · 100건 이하, 약정 안내 없음) — 발신 대기열에 등록했습니다. 담당자 승인 불필요.';
    }
  });

  /* ───────────────────────── 사이드바 활성 표시 ───────────────────────── */
  function initScrollSpy() {
    var links = Array.prototype.slice.call(document.querySelectorAll('#sideNav a[data-nav]'));
    var sections = links.map(function (a) { return document.getElementById(a.getAttribute('data-nav')); });
    function setActive(id) { links.forEach(function (a) { a.classList.toggle('active', a.getAttribute('data-nav') === id); }); }
    links.forEach(function (a) { a.addEventListener('click', function () { setActive(a.getAttribute('data-nav')); }); });
    if ('IntersectionObserver' in window) {
      var io = new IntersectionObserver(function (entries) {
        entries.forEach(function (en) { if (en.isIntersecting) setActive(en.target.id); });
      }, { rootMargin: '-30% 0px -60% 0px', threshold: 0 });
      sections.forEach(function (s) { if (s) io.observe(s); });
    }
  }

  /* ───────────────────────── 갱신 ───────────────────────── */
  function refreshUi() {
    renderKpis();
    renderCampCards();
    renderTable();
    // 선택된 캠페인의 대상 목록 갱신 (기존 선택 유지)
    var cur = $('simTarget').value;
    fillTargets();
    if (cur && findItem(cur) && findItem(cur).campaign === $('simCampaign').value) $('simTarget').value = cur;
    updateGuardMini();
    renderGuardGrid();
    renderPprList();
    renderSimLog();
    renderCsQueue();
  }

  /* ───────────────────────── 부트 ───────────────────────── */
  renderTenant();
  state.items = buildInitialItems();
  initFilters();
  initSimForm();
  initScrollSpy();
  refreshUi();
  loadEdcLive();
  loadCsQueue();
})();
