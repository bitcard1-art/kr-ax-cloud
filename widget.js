/* KRSYS AI 고객센터 — 사이트 공통 임베드 위젯 (kr-ai-cs/widget.js)
 *
 * 사용: 어느 사이트 HTML 에든 아래 한 줄.
 *   <script src="https://cs.krsys.net/widget.js" data-tenant="krsys" data-product="kroffice" defer></script>
 *
 * - data-tenant  : 테넌트 slug(필수, 없으면 krsys). 서버는 X-Tenant-Slug 헤더로 읽는다.
 * - data-product : 제품 코드(kroffice·panc·ppr·kamf·kiosk·edc·trace·common). 그 제품 담당으로 시작.
 * - data-lang    : ko|en|vi. 없으면 <html lang>.
 * - data-pos     : left 를 주면 좌측 하단(지도·전화 버튼과 겹치는 사이트용).
 * - data-api     : (선택) API 주소. 없으면 이 스크립트가 로드된 오리진을 쓴다.
 *
 * 동작: 우측 하단 버튼 → 채팅(서버 /api/v1/cs/chat) → 상담 접수(접수번호) → 접수 조회.
 * 원칙: 가격은 서버가 공개 표기로만 붙인다. 보장·수익·노출은 약속하지 않는다.
 * 스타일은 Shadow DOM 으로 격리해 호스트 사이트 CSS 와 섞이지 않는다. 390px 폭에서 가로 넘침이 없다.
 */
(function () {
  'use strict';
  if (window.__KRSYS_CS_WIDGET__) return;
  window.__KRSYS_CS_WIDGET__ = true;

  var script =
    document.currentScript ||
    (function () {
      var all = document.getElementsByTagName('script');
      for (var i = all.length - 1; i >= 0; i -= 1) if (/widget\.js/.test(all[i].src || '')) return all[i];
      return null;
    })();

  function attr(name, fallback) {
    var value = script && script.getAttribute('data-' + name);
    return value ? String(value).trim() : fallback;
  }

  var TENANT = (attr('tenant', 'krsys') || 'krsys').toLowerCase();
  var PRODUCT = (attr('product', '') || '').toLowerCase();
  var HTML_LANG = (document.documentElement.getAttribute('lang') || 'ko').slice(0, 2).toLowerCase();
  var LANG = (attr('lang', HTML_LANG) || 'ko').toLowerCase();
  if (['ko', 'en', 'vi'].indexOf(LANG) < 0) LANG = 'ko';
  var POSITION = (attr('pos', '') || '').toLowerCase() === 'left' ? 'bottom-left' : 'bottom-right';
  /* cloud.aidodo.kr 배포본: 위젯은 정적 호스팅에 있고 백엔드는 api.aidodo.kr 이다.
     data-api 가 없으면 api.aidodo.kr 을 쓴다(원본 kr-ai-cs/public/widget.js 는 스크립트 오리진). */
  var API = (attr('api', '') || 'https://api.aidodo.kr').replace(/\/+$/, '');
  var FULL_PAGE = 'https://cloud.aidodo.kr/cs/';

  var T = {
    ko: {
      open: 'AI 상담',
      title: 'AI 고객센터',
      sub: '{tenant} · {agent}',
      placeholder: '궁금한 점을 적어 주세요',
      send: '보내기',
      intake: '상담 접수',
      lookup: '접수 조회',
      close: '닫기',
      back: '돌아가기',
      quick1: '요금이 궁금해요',
      quick2: '오류가 생겼어요',
      quick3: '상담원과 이야기하고 싶어요',
      name: '이름 / 회사명',
      contact: '연락처 (전화 또는 이메일)',
      body: '상담 내용',
      consent: '개인정보 수집·이용에 동의합니다 (이름·연락처·문의 내용, 마스킹 저장)',
      submit: '접수하기',
      receipt: '접수번호 {no}',
      receiptHint: '접수번호와 연락처로 진행 상태를 확인할 수 있습니다.',
      lookupNo: '접수번호 (CS-YYYYMMDD-0000)',
      lookupContact: '접수할 때 남긴 연락처',
      lookupRun: '조회하기',
      required: '이름·연락처·내용·동의를 모두 확인해 주세요.',
      error: '잠시 후 다시 시도해 주세요. 계속되면 전화 02-1544-7668 로 연락 주세요.',
      need: '이름·연락처·내용을 모두 입력해 주세요.',
      source: '근거',
      price: '요금 조건',
      next: '다음 확인',
      waiting: '답변을 준비하고 있습니다…',
      statusAuto: '자동 안내 완료',
      statusApproval: '대표 승인 대기',
      statusProgress: '처리 중',
    },
    en: {
      open: 'AI Support',
      title: 'AI Support',
      sub: '{tenant} · {agent}',
      placeholder: 'Type your question',
      send: 'Send',
      intake: 'Request support',
      lookup: 'Check request',
      close: 'Close',
      back: 'Back',
      quick1: 'Pricing question',
      quick2: 'Something is broken',
      quick3: 'Talk to a person',
      name: 'Name / company',
      contact: 'Contact (phone or email)',
      body: 'Your message',
      consent: 'I agree to the collection of my name, contact and message (stored masked).',
      submit: 'Submit',
      receipt: 'Receipt {no}',
      receiptHint: 'You can check the status with the receipt number and contact.',
      lookupNo: 'Receipt number (CS-YYYYMMDD-0000)',
      lookupContact: 'Contact used in the request',
      lookupRun: 'Check',
      required: 'Please complete name, contact, message and consent.',
      error: 'Please try again shortly. If it persists call +82-2-1544-7668.',
      need: 'Name, contact and message are required.',
      source: 'Source',
      price: 'Terms',
      next: 'Next',
      waiting: 'Preparing an answer…',
      statusAuto: 'Answered automatically',
      statusApproval: 'Awaiting owner approval',
      statusProgress: 'In progress',
    },
    vi: {
      open: 'Hỗ trợ AI',
      title: 'Hỗ trợ AI',
      sub: '{tenant} · {agent}',
      placeholder: 'Nhập câu hỏi của bạn',
      send: 'Gửi',
      intake: 'Gửi yêu cầu',
      lookup: 'Tra cứu yêu cầu',
      close: 'Đóng',
      back: 'Quay lại',
      quick1: 'Hỏi về giá',
      quick2: 'Có lỗi xảy ra',
      quick3: 'Muốn gặp nhân viên',
      name: 'Tên / công ty',
      contact: 'Liên hệ (điện thoại hoặc email)',
      body: 'Nội dung',
      consent: 'Tôi đồng ý thu thập tên, liên hệ và nội dung (lưu ở dạng che).',
      submit: 'Gửi',
      receipt: 'Mã tiếp nhận {no}',
      receiptHint: 'Bạn có thể kiểm tra trạng thái bằng mã và liên hệ.',
      lookupNo: 'Mã tiếp nhận (CS-YYYYMMDD-0000)',
      lookupContact: 'Liên hệ đã dùng khi gửi',
      lookupRun: 'Tra cứu',
      required: 'Vui lòng nhập tên, liên hệ, nội dung và đồng ý.',
      error: 'Vui lòng thử lại sau. Nếu vẫn lỗi, gọi +82-2-1544-7668.',
      need: 'Cần tên, liên hệ và nội dung.',
      source: 'Nguồn',
      price: 'Điều kiện giá',
      next: 'Bước tiếp theo',
      waiting: 'Đang chuẩn bị câu trả lời…',
      statusAuto: 'Đã trả lời tự động',
      statusApproval: 'Chờ phê duyệt',
      statusProgress: 'Đang xử lý',
    },
  };
  var t = T[LANG] || T.ko;

  var host = document.createElement('div');
  host.setAttribute('data-krsys-cs-widget', TENANT);
  if (POSITION === 'bottom-left') host.setAttribute('data-pos', 'left');
  document.body.appendChild(host);
  var root = host.attachShadow ? host.attachShadow({ mode: 'open' }) : host;

  var css = [
    ':host{all:initial}',
    '*,*::before,*::after{box-sizing:border-box}',
    '.wrap{position:fixed;z-index:2147480000;right:20px;bottom:20px;font-family:"Pretendard",-apple-system,"Segoe UI","Malgun Gothic",sans-serif;font-size:14px;line-height:1.5;color:#334155}',
    '.wrap.left{right:auto;left:20px}',
    '.btn{display:flex;align-items:center;gap:8px;border:0;border-radius:999px;padding:12px 18px;background:#2563eb;color:#fff;font-size:14px;font-weight:600;cursor:pointer;box-shadow:0 8px 24px -6px rgba(15,23,42,.35)}',
    '.btn:hover{background:#1d4ed8}',
    '.panel{position:absolute;right:0;bottom:64px;width:360px;max-width:calc(100vw - 24px);height:540px;max-height:calc(100vh - 120px);background:#fff;border:1px solid #e2e8f0;border-radius:12px;box-shadow:0 24px 48px -12px rgba(15,23,42,.28);display:flex;flex-direction:column;overflow:hidden}',
    '.wrap.left .panel{right:auto;left:0}',
    '.head{display:flex;align-items:center;justify-content:space-between;gap:8px;padding:12px 14px;border-bottom:1px solid #e2e8f0;background:#f8fafc}',
    '.head h1{margin:0;font-size:15px;font-weight:600;color:#0f172a}',
    '.head p{margin:2px 0 0;font-size:11px;color:#64748b}',
    '.head button{border:0;background:transparent;color:#64748b;font-size:12px;cursor:pointer;padding:4px}',
    '.body{flex:1 1 auto;overflow-y:auto;padding:12px 14px;display:flex;flex-direction:column;gap:8px;background:#fff}',
    '.msg{max-width:92%;padding:9px 11px;border-radius:10px;font-size:13px;white-space:pre-wrap;word-break:break-word}',
    '.msg.user{align-self:flex-end;background:#2563eb;color:#fff}',
    '.msg.ai{align-self:flex-start;background:#f1f5f9;color:#0f172a}',
    '.msg.note{align-self:flex-start;background:#fef3c7;color:#78350f;border:1px solid #fde68a;font-size:12px}',
    '.msg.meta{align-self:flex-start;color:#64748b;font-size:11px;padding:0 2px}',
    '.price{align-self:flex-start;width:100%;border:1px solid #dbeafe;background:#eff6ff;border-radius:10px;padding:9px 11px;font-size:12px;color:#1e3a8a}',
    '.price b{display:block;font-size:12px;margin-bottom:4px}',
    '.price span{display:block;color:#475569;margin-top:4px;font-size:11px}',
    '.quick{display:flex;flex-wrap:wrap;gap:6px}',
    '.quick button{border:1px solid #cbd5e1;background:#fff;color:#334155;border-radius:999px;padding:6px 10px;font-size:12px;cursor:pointer}',
    '.quick button:hover{border-color:#2563eb;color:#1d4ed8}',
    '.foot{border-top:1px solid #e2e8f0;padding:10px 12px;background:#f8fafc;display:flex;flex-direction:column;gap:8px}',
    '.row{display:flex;gap:8px;flex-wrap:wrap}',
    '.row button{flex:1 1 auto;border:1px solid #cbd5e1;background:#fff;border-radius:8px;padding:7px 10px;font-size:12px;color:#334155;cursor:pointer}',
    '.row button.primary{background:#2563eb;border-color:#2563eb;color:#fff;font-weight:600}',
    '.inputrow{display:flex;gap:6px;align-items:flex-end}',
    'textarea,input{width:100%;border:1px solid #cbd5e1;border-radius:8px;padding:9px 10px;font-size:13px;font-family:inherit;color:#0f172a;background:#fff}',
    'textarea{resize:none;min-height:44px;max-height:120px}',
    'input:focus,textarea:focus{outline:2px solid #93c5fd;outline-offset:1px;border-color:#2563eb}',
    '.send{border:0;background:#2563eb;color:#fff;border-radius:8px;padding:9px 12px;font-size:13px;font-weight:600;cursor:pointer;white-space:nowrap}',
    '.form{display:flex;flex-direction:column;gap:7px}',
    '.form label{font-size:11px;color:#475569;font-weight:600}',
    '.check{display:flex;gap:6px;align-items:flex-start;font-size:11px;color:#475569;line-height:1.4}',
    '.check input{width:14px;height:14px;margin-top:2px;flex:0 0 auto}',
    '.note{font-size:11px;color:#b45309}',
    '.err{font-size:11px;color:#b91c1c}',
    '@media (max-width:420px){.wrap{right:12px;bottom:12px;left:auto}.wrap.left{left:12px;right:auto}.panel{width:calc(100vw - 24px);height:min(560px,calc(100vh - 96px));bottom:60px}.btn{padding:11px 15px}}',
  ].join('\n');

  var style = document.createElement('style');
  style.textContent = css;
  root.appendChild(style);

  var wrap = document.createElement('div');
  wrap.className = 'wrap' + (POSITION === 'bottom-left' ? ' left' : '');
  root.appendChild(wrap);

  var panel = document.createElement('div');
  panel.className = 'panel';
  panel.style.display = 'none';
  wrap.appendChild(panel);

  var button = document.createElement('button');
  button.className = 'btn';
  button.type = 'button';
  button.textContent = t.open;
  wrap.appendChild(button);

  var state = { open: false, mode: 'chat', agentName: '', busy: false };

  function el(tag, className, text) {
    var node = document.createElement(tag);
    if (className) node.className = className;
    if (text !== undefined) node.textContent = text;
    return node;
  }

  function api(path, body) {
    return fetch(API + path, {
      method: 'POST',
      headers: { 'content-type': 'application/json', 'x-tenant-slug': TENANT },
      body: JSON.stringify(body || {}),
    }).then(function (response) {
      return response.json().then(function (json) {
        return { status: response.status, json: json };
      });
    });
  }

  function render() {
    panel.textContent = '';
    var head = el('div', 'head');
    var titleBox = el('div');
    titleBox.appendChild(el('h1', null, t.title));
    titleBox.appendChild(el('p', null, t.sub.replace('{tenant}', TENANT).replace('{agent}', state.agentName || (PRODUCT || 'CS'))));
    head.appendChild(titleBox);
    var closeButton = el('button', null, t.close);
    closeButton.type = 'button';
    closeButton.addEventListener('click', toggle);
    head.appendChild(closeButton);
    panel.appendChild(head);

    var body = el('div', 'body');
    body.setAttribute('data-role', 'body');
    panel.appendChild(body);

    var foot = el('div', 'foot');
    panel.appendChild(foot);

    if (state.mode === 'chat') {
      var quick = el('div', 'quick');
      [t.quick1, t.quick2, t.quick3].forEach(function (label) {
        var chip = el('button', null, label);
        chip.type = 'button';
        chip.addEventListener('click', function () {
          send(label);
        });
        quick.appendChild(chip);
      });
      body.appendChild(el('div', 'msg ai', (LANG === 'en' ? 'Hello — ' : LANG === 'vi' ? 'Xin chào — ' : '안녕하세요, ') + TENANT + (LANG === 'en' ? ' support. How can I help?' : LANG === 'vi' ? ' hỗ trợ. Tôi có thể giúp gì?' : ' 상담입니다. 무엇을 도와드릴까요?')));
      body.appendChild(quick);

      var inputRow = el('div', 'inputrow');
      var textarea = el('textarea');
      textarea.placeholder = t.placeholder;
      textarea.setAttribute('aria-label', t.placeholder);
      var sendButton = el('button', 'send', t.send);
      sendButton.type = 'button';
      sendButton.addEventListener('click', function () {
        send(textarea.value);
      });
      textarea.addEventListener('keydown', function (event) {
        if (event.key === 'Enter' && !event.shiftKey) {
          event.preventDefault();
          send(textarea.value);
        }
      });
      inputRow.appendChild(textarea);
      inputRow.appendChild(sendButton);
      foot.appendChild(inputRow);

      var row = el('div', 'row');
      var intakeButton = el('button', null, t.intake);
      intakeButton.type = 'button';
      intakeButton.addEventListener('click', function () {
        state.mode = 'intake';
        state.lastSummary = textarea.value || '';
        render();
      });
      var lookupButton = el('button', null, t.lookup);
      lookupButton.type = 'button';
      lookupButton.addEventListener('click', function () {
        state.mode = 'lookup';
        render();
      });
      row.appendChild(intakeButton);
      row.appendChild(lookupButton);
      foot.appendChild(row);
    }

    if (state.mode === 'intake') {
      var form = el('form', 'form');
      var nameLabel = el('label', null, t.name);
      nameLabel.setAttribute('for', 'krsys-cs-name');
      var nameInput = el('input');
      nameInput.id = 'krsys-cs-name';
      nameInput.autocomplete = 'name';
      var contactLabel = el('label', null, t.contact);
      contactLabel.setAttribute('for', 'krsys-cs-contact');
      var contactInput = el('input');
      contactInput.id = 'krsys-cs-contact';
      var bodyLabel = el('label', null, t.body);
      bodyLabel.setAttribute('for', 'krsys-cs-body');
      var bodyInput = el('textarea');
      bodyInput.id = 'krsys-cs-body';
      bodyInput.value = state.lastSummary || '';
      var check = el('label', 'check');
      var consent = el('input');
      consent.type = 'checkbox';
      check.appendChild(consent);
      check.appendChild(el('span', null, t.consent));
      var note = el('div', 'note', t.receiptHint);
      var err = el('div', 'err');
      var submitRow = el('div', 'row');
      var submit = el('button', 'primary', t.submit);
      submit.type = 'submit';
      var back = el('button', null, t.back);
      back.type = 'button';
      back.addEventListener('click', function () {
        state.mode = 'chat';
        render();
      });
      submitRow.appendChild(submit);
      submitRow.appendChild(back);
      form.appendChild(nameLabel);
      form.appendChild(nameInput);
      form.appendChild(contactLabel);
      form.appendChild(contactInput);
      form.appendChild(bodyLabel);
      form.appendChild(bodyInput);
      form.appendChild(check);
      form.appendChild(err);
      form.appendChild(submitRow);
      form.appendChild(note);
      body.appendChild(form);
      foot.style.display = 'none';

      form.addEventListener('submit', function (event) {
        event.preventDefault();
        if (!nameInput.value.trim() || !contactInput.value.trim() || !bodyInput.value.trim() || !consent.checked) {
          err.textContent = t.required;
          return;
        }
        err.textContent = '';
        submit.disabled = true;
        submit.textContent = t.waiting;
        api('/api/v1/cs/consultations', {
          summary: bodyInput.value,
          customer_name: nameInput.value,
          contact: contactInput.value,
          consent: true,
          product: PRODUCT || undefined,
          agent_code: state.agentCode || undefined,
          lang: LANG,
          channel: 'WIDGET',
        })
          .then(function (result) {
            submit.disabled = false;
            submit.textContent = t.submit;
            if (result.status === 201 && result.json && result.json.success) {
              var data = result.json.data;
              body.textContent = '';
              body.appendChild(el('div', 'msg ai', t.receipt.replace('{no}', data.receipt_no)));
              if (data.needs_owner_approval) body.appendChild(el('div', 'msg note', t.statusApproval));
              body.appendChild(el('div', 'msg meta', t.receiptHint));
              var again = el('button', 'primary', t.back);
              again.type = 'button';
              again.addEventListener('click', function () {
                state.mode = 'chat';
                render();
              });
              body.appendChild(again);
            } else {
              var fields = result.json && result.json.error && result.json.error.details;
              err.textContent = fields && fields.fields ? t.need : t.error;
            }
          })
          .catch(function () {
            submit.disabled = false;
            submit.textContent = t.submit;
            err.textContent = t.error;
          });
      });
    }

    if (state.mode === 'lookup') {
      var lform = el('form', 'form');
      var noLabel = el('label', null, t.lookupNo);
      var noInput = el('input');
      noInput.placeholder = 'CS-20261215-0001';
      var cLabel = el('label', null, t.lookupContact);
      var cInput = el('input');
      var lerr = el('div', 'err');
      var lrow = el('div', 'row');
      var run = el('button', 'primary', t.lookupRun);
      run.type = 'submit';
      var lback = el('button', null, t.back);
      lback.type = 'button';
      lback.addEventListener('click', function () {
        state.mode = 'chat';
        render();
      });
      lrow.appendChild(run);
      lrow.appendChild(lback);
      lform.appendChild(noLabel);
      lform.appendChild(noInput);
      lform.appendChild(cLabel);
      lform.appendChild(cInput);
      lform.appendChild(lerr);
      lform.appendChild(lrow);
      body.appendChild(lform);
      foot.style.display = 'none';
      lform.addEventListener('submit', function (event) {
        event.preventDefault();
        lerr.textContent = '';
        api('/api/v1/cs/lookup', { receipt_no: noInput.value, contact: cInput.value })
          .then(function (result) {
            if (result.status === 200 && result.json && result.json.success) {
              var data = result.json.data;
              body.appendChild(el('div', 'msg ai', data.receiptNo + ' · ' + statusLabel(data.status)));
              (data.latestReplies || []).forEach(function (reply) {
                body.appendChild(el('div', 'msg ai', reply.text));
              });
            } else {
              lerr.textContent = t.error;
            }
          })
          .catch(function () {
            lerr.textContent = t.error;
          });
      });
    }
  }

  function statusLabel(status) {
    if (status === 'auto_resolved') return t.statusAuto;
    if (status === 'needs_owner_approval') return t.statusApproval;
    return t.statusProgress;
  }

  function appendMessage(role, text, className) {
    var body = panel.querySelector('[data-role="body"]');
    if (!body) return null;
    var node = el('div', className || 'msg ' + role, text);
    body.appendChild(node);
    body.scrollTop = body.scrollHeight;
    return node;
  }

  function send(raw) {
    var text = String(raw || '').trim();
    if (!text || state.busy) return;
    var body = panel.querySelector('[data-role="body"]');
    if (!body) return;
    var textarea = panel.querySelector('textarea');
    if (textarea) textarea.value = '';
    appendMessage('user', text);
    var waiting = appendMessage('ai', t.waiting);
    state.busy = true;
    api('/api/v1/cs/chat', { message: text, product: PRODUCT || undefined, lang: LANG, channel: 'WIDGET' })
      .then(function (result) {
        state.busy = false;
        if (waiting && waiting.parentNode) waiting.parentNode.removeChild(waiting);
        if (result.status !== 200 || !result.json || !result.json.success) {
          appendMessage('note', t.error);
          return;
        }
        var data = result.json.data;
        state.agentName = data.agent.name;
        state.agentCode = data.agent.code;
        (data.reply.paragraphs || []).forEach(function (line) {
          if (line.type === 'tag') appendMessage('note', line.text);
          else if (line.type === 'source') appendMessage('meta', line.text);
          else appendMessage('ai', line.text);
        });
        if (data.reply.price) {
          var box = el('div', 'price');
          box.appendChild(el('b', null, data.reply.price.title));
          box.appendChild(document.createTextNode(data.reply.price.text));
          if (data.reply.price.note) box.appendChild(el('span', null, data.reply.price.note));
          body.appendChild(box);
          body.scrollTop = body.scrollHeight;
        }
        if (data.reply.next_question) appendMessage('meta', t.next + ': ' + data.reply.next_question);
        if (data.intent && data.intent.needs_owner_approval) appendMessage('note', t.statusApproval);
      })
      .catch(function () {
        state.busy = false;
        if (waiting && waiting.parentNode) waiting.parentNode.removeChild(waiting);
        appendMessage('note', t.error);
      });
  }

  function toggle() {
    state.open = !state.open;
    panel.style.display = state.open ? 'flex' : 'none';
    button.textContent = state.open ? t.close : t.open;
    if (state.open && !panel.childNodes.length) render();
    if (state.open && state.mode === 'chat') {
      var textarea = panel.querySelector('textarea');
      if (textarea) setTimeout(function () { textarea.focus(); }, 30);
    }
  }

  button.addEventListener('click', toggle);
  render();
  panel.style.display = 'none';

  // 전체 화면(모바일 키보드 대응) — 새 탭으로 콘솔의 공개 상담 페이지를 연다.
  window.KRSYS_CS = {
    open: function () {
      if (!state.open) toggle();
    },
    close: function () {
      if (state.open) toggle();
    },
    tenant: TENANT,
    product: PRODUCT,
    fullPage: FULL_PAGE,
  };
})();
