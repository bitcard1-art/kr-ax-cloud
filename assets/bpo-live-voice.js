/* BPO 공용 실시간 음성 엔진 위젯 — AIDODO Voice 1·2 (bpo.aidodo.kr · cloud.aidodo.kr)
 *
 * 서버: wss://api.aidodo.kr/v1/bpo/live/ws?direction=inbound|outbound&workflow=<id>&lang=ko&tenant=krsys&voice=voice_1|voice_2
 *   - direction=inbound  : 고객(사용자)이 먼저 말을 걸면 AI가 응대
 *   - direction=outbound : 연결 직후 AI가 먼저 인사·안건 발화(서버 선제 발화 트리거)
 *   - workflow: dermatology(BPO 1호) | inbound | outbound | edc(BPO 2호) | commerce(BPO 4호) | as_intake(BPO 3호) | (서버에 등록된 다른 업무 시나리오)
 *   - voice: voice_1(AIDODO Voice 1 · 경쾌한 여성 · 빠른 응대) | voice_2(AIDODO Voice 2 · 부드러운 여성 · 병원·뷰티/CS) | voice_3(AIDODO Voice 3 · 또렷한 여성 · 커머스·기업/안내)
 * 안전장치: 1회 최대 120초(서버 강제 종료 + 화면 카운트다운) · IP당 시간당 5회(서버) · API 키는 서버에만.
 * 실제 전화망(PSTN) 발신 아님 — 웹 음성 시연. 실제 발신·과금 없음.
 * 내부 엔진/보이스 코드명은 화면에 절대 노출하지 않는다 — 자체 브랜드 AIDODO Voice 라벨만 쓴다.
 *
 * 쓰는 법 (자동 마운트):
 *   <div data-bpo-live data-direction="outbound" data-workflow="edc" data-title="EDC 아웃바운드 체험 통화"></div>
 *   <script src="/assets/bpo-live-voice.js"></script>
 *   → 내부에 시작 버튼 + 패널이 자동으로 붙는다.
 * 선택형(업무 시나리오·언어 고르기): data-workflows="dermatology|BPO 1호 피부과·성형외과;inbound|케이알시스 지식팩" data-langs="ko,en,ja,vi,zh"
 *   → 항목이 2개 이상일 때만 선택 상자가 붙는다(기존 단일 설정은 그대로).
 * 쓰는 법 (직접 제어, cloud in_call 등):
 *   var eng = window.BpoLiveVoice.createEngine({ direction:'inbound', workflow:'inbound', onEvent:function(e){...} });
 *   eng.start();
 */
(function () {
  "use strict";

  var DEFAULTS = {
    api: "https://api.aidodo.kr",
    direction: "inbound",
    workflow: "",
    lang: "ko",
    tenant: "krsys",
    voice: "",
    maxSeconds: 120
  };
  var LANG_LABELS = { ko: "한국어", en: "English", ja: "日本語", vi: "Tiếng Việt", zh: "中文" };
  // 자체 브랜드 음성만 노출한다. 화면에 내부 엔진·보이스 코드명을 쓰지 않는다.
  var VOICE_OPTIONS = [
    { id: "voice_1", label: "AIDODO Voice 1", detail: "경쾌한 여성 · 빠른 응대" },
    { id: "voice_2", label: "AIDODO Voice 2", detail: "부드러운 여성 · 병원·뷰티/CS" },
    { id: "voice_3", label: "AIDODO Voice 3", detail: "또렷한 여성 · 커머스·기업/안내" }
  ];
  var WORKFLOW_DEFAULT_VOICE = {
    dermatology: "voice_2",
    commerce: "voice_3",
    as_intake: "voice_3",
    edc: "voice_3",
    inbound: "voice_1",
    outbound: "voice_1"
  };
  function isKnownVoice(id) { return id === "voice_1" || id === "voice_2" || id === "voice_3"; }
  function defaultVoiceFor(wf) { return WORKFLOW_DEFAULT_VOICE[String(wf || "").toLowerCase()] || "voice_1"; }
  function voiceLabel(id) {
    for (var i = 0; i < VOICE_OPTIONS.length; i++) if (VOICE_OPTIONS[i].id === id) return VOICE_OPTIONS[i].label;
    return "AIDODO Voice 1";
  }

  function b64(buf) {
    var bytes = new Uint8Array(buf), bin = "", chunk = 0x8000;
    for (var i = 0; i < bytes.length; i += chunk) {
      bin += String.fromCharCode.apply(null, bytes.subarray(i, i + chunk));
    }
    return btoa(bin);
  }
  function decodePcm(b64s) {
    var bin = atob(b64s), len = bin.length, bytes = new Uint8Array(len);
    for (var i = 0; i < len; i++) bytes[i] = bin.charCodeAt(i);
    var i16 = new Int16Array(bytes.buffer, 0, Math.floor(len / 2));
    var f = new Float32Array(i16.length);
    for (var j = 0; j < i16.length; j++) f[j] = i16[j] / 32768;
    return f;
  }
  function fmt(sec) {
    sec = Math.max(0, Math.round(sec));
    var m = Math.floor(sec / 60), s = sec % 60;
    return (m < 10 ? "0" : "") + m + ":" + (s < 10 ? "0" : "") + s;
  }
  function wsBase(api) {
    return String(api || DEFAULTS.api).replace(/\/+$/, "").replace(/^http/i, "ws");
  }

  /* ── 엔진: WebSocket + 마이크 캡처(16k PCM16) + 24k PCM 재생 ───────────── */
  function createEngine(opts) {
    opts = opts || {};
    var o = Object.assign({}, DEFAULTS, opts);
    var onEvent = typeof o.onEvent === "function" ? o.onEvent : function () {};
    var E = {
      active: false, ready: false, finalized: false, model: "", direction: o.direction, workflow: o.workflow,
      voice: o.voice || defaultVoiceFor(o.workflow), voiceLabel: "", maxSec: o.maxSeconds, remain: o.maxSeconds, deadline: 0,
      ws: null, stream: null, captureCtx: null, captureSrc: null, captureProc: null,
      playCtx: null, playAt: 0, sources: [], uiTimer: null, speaking: false, rateRemaining: null, rateLimit: null,
      error: null
    };

    function emit(type, data) {
      try { onEvent(Object.assign({ type: type }, data || {})); } catch (e) { /* noop */ }
    }

    function ensurePlayCtx() {
      if (!E.playCtx) {
        var AC = window.AudioContext || window.webkitAudioContext;
        if (!AC) return null;
        E.playCtx = new AC();
      }
      if (E.playCtx.state === "suspended") { try { E.playCtx.resume(); } catch (e) {} }
      return E.playCtx;
    }
    function playPcm(data, mime) {
      if (!data) return;
      var ctx = ensurePlayCtx(); if (!ctx) return;
      var f; try { f = decodePcm(data); } catch (e) { return; }
      if (!f.length) return;
      var rate = 24000, mm = /rate=(\d+)/.exec(mime || ""); if (mm) rate = Number(mm[1]) || 24000;
      var buf;
      try { buf = ctx.createBuffer(1, f.length, rate); } catch (e) { return; }
      buf.getChannelData(0).set(f);
      var src = ctx.createBufferSource(); src.buffer = buf; src.connect(ctx.destination);
      var now = ctx.currentTime;
      if (E.playAt < now + 0.02) E.playAt = now + 0.05;
      try { src.start(E.playAt); } catch (e) { return; }
      E.playAt += buf.duration;
      E.sources.push(src);
      src.onended = function () { var i = E.sources.indexOf(src); if (i >= 0) E.sources.splice(i, 1); };
    }
    function stopPlayback() {
      for (var i = 0; i < E.sources.length; i++) { try { E.sources[i].stop(); } catch (e) {} }
      E.sources = []; E.playAt = 0;
    }
    function startCapture(stream) {
      var AC = window.AudioContext || window.webkitAudioContext; if (!AC) return false;
      try {
        E.captureCtx = new AC();
        try { E.captureCtx.resume(); } catch (e) {}
        var src = E.captureCtx.createMediaStreamSource(stream);
        var proc = E.captureCtx.createScriptProcessor(4096, 1, 1);
        E.captureSrc = src; E.captureProc = proc;
        var inRate = E.captureCtx.sampleRate || 48000, ratio = inRate / 16000;
        proc.onaudioprocess = function (ev) {
          if (!E.ready || !E.ws || E.ws.readyState !== 1) return;
          var input = ev.inputBuffer.getChannelData(0);
          var outLen = Math.floor(input.length / ratio); if (outLen <= 0) return;
          var out = new Int16Array(outLen);
          for (var i = 0; i < outLen; i++) {
            var s = Math.floor(i * ratio), e = Math.floor((i + 1) * ratio), sum = 0, n = 0;
            for (var j = s; j < e && j < input.length; j++) { sum += input[j]; n++; }
            var v = n ? sum / n : 0; if (v > 1) v = 1; else if (v < -1) v = -1;
            out[i] = v < 0 ? v * 0x8000 : v * 0x7fff;
          }
          try { E.ws.send(JSON.stringify({ type: "audio", data: b64(out.buffer) })); } catch (e) {}
        };
        var mute = E.captureCtx.createGain(); mute.gain.value = 0;
        src.connect(proc); proc.connect(mute); mute.connect(E.captureCtx.destination);
        return true;
      } catch (e) { return false; }
    }
    function stopCapture() {
      try { if (E.captureProc) E.captureProc.disconnect(); } catch (e) {}
      try { if (E.captureSrc) E.captureSrc.disconnect(); } catch (e) {}
      try { if (E.captureCtx) E.captureCtx.close(); } catch (e) {}
      E.captureProc = null; E.captureSrc = null; E.captureCtx = null;
      try { if (E.stream) E.stream.getTracks().forEach(function (t) { try { t.stop(); } catch (e) {} }); } catch (e) {}
      E.stream = null;
    }
    function startUiTimer() {
      clearInterval(E.uiTimer);
      E.uiTimer = setInterval(function () {
        if (!E.active) return;
        var sec = Math.max(0, Math.ceil((E.deadline - Date.now()) / 1000));
        E.remain = sec;
        emit("tick-ui", { remaining_seconds: sec });
      }, 250);
    }
    function finalize(reason, extra) {
      if (E.finalized) return;
      E.finalized = true;
      var oldWs = E.ws;
      E.active = false; E.ready = false; E.speaking = false;
      stopCapture(); stopPlayback();
      clearInterval(E.uiTimer); E.uiTimer = null;
      E.ws = null;
      if (oldWs) {
        oldWs.onmessage = null; oldWs.onerror = null; oldWs.onclose = null;
        setTimeout(function () { try { if (oldWs.readyState === 1) oldWs.close(1000, "ended"); } catch (e) {} }, 150);
      }
      emit("ended", Object.assign({ reason: reason }, extra || {}));
    }
    function onMessage(ev) {
      var m; try { m = JSON.parse(ev.data); } catch (e) { return; }
      if (!m || !m.type) return;
      if (m.type === "ready") {
        E.ready = true; E.model = m.model || "";
        E.direction = m.direction || E.direction;
        E.workflow = m.workflow || E.workflow;
        E.voice = m.voice || E.voice;
        E.voiceLabel = m.voice_label || voiceLabel(E.voice);
        E.maxSec = Number(m.max_seconds) || o.maxSeconds; E.remain = E.maxSec;
        E.deadline = Date.now() + E.maxSec * 1000;
        E.rateRemaining = m.rate_remaining; E.rateLimit = m.rate_limit_per_hour;
        emit("ready", m);
        if (E.stream) startCapture(E.stream);
        startUiTimer();
      } else if (m.type === "model_fallback") {
        emit("model_fallback", m);
      } else if (m.type === "opening") {
        emit("opening", m);
      } else if (m.type === "tick") {
        E.remain = Number(m.remaining_seconds) || 0;
        E.deadline = Date.now() + E.remain * 1000;
        emit("tick", m);
      } else if (m.type === "audio") {
        playPcm(m.data, m.mime);
        if (!E.speaking) { E.speaking = true; emit("speaking", { on: true }); }
        emit("audio", { bytes: Math.floor(((m.data || "").length * 3) / 4) });
      } else if (m.type === "transcript") {
        emit("transcript", { role: m.role === "user" ? "user" : "assistant", text: m.text || "" });
      } else if (m.type === "assistant_text") {
        emit("assistant_text", { text: m.text || "" });
      } else if (m.type === "interrupted") {
        stopPlayback(); E.speaking = false; emit("interrupted", {});
      } else if (m.type === "turn_complete") {
        E.speaking = false; emit("turn_complete", {});
      } else if (m.type === "notice") {
        emit("notice", m);
      } else if (m.type === "go_away") {
        emit("go_away", m);
      } else if (m.type === "ended") {
        finalize(m.reason || "ended", m);
      } else if (m.type === "error") {
        E.error = m;
        emit("error", m);
        if (m.stage === "connect") {
          // 서버가 연결 단계에서 거절하고 닫는다 — ended 가 안 올 수 있으니 정리한다.
          setTimeout(function () { finalize("connect_error", { error: m }); }, 50);
        }
      }
    }

    function start() {
      if (E.active) return Promise.resolve(false);
      E.finalized = false; E.active = true; E.ready = false; E.speaking = false;
      E.model = ""; E.error = null; E.maxSec = o.maxSeconds; E.remain = E.maxSec; E.deadline = 0;
      emit("connecting", {});
      if (!window.WebSocket) {
        E.error = { code: "ws_unsupported", message: "이 브라우저는 실시간 연결(WebSocket)을 지원하지 않습니다." };
        emit("error", E.error); finalize("ws_unsupported"); return Promise.resolve(false);
      }
      var micPromise;
      if (navigator.mediaDevices && navigator.mediaDevices.getUserMedia) {
        micPromise = navigator.mediaDevices.getUserMedia({ audio: { channelCount: 1, echoCancellation: true, noiseSuppression: true, autoGainControl: true } })
          .then(function (stream) { E.stream = stream; return true; })
          .catch(function (err) {
            // 마이크가 없거나 거부돼도 텍스트 입력으로 같은 시연을 계속할 수 있다(정직하게 알린다).
            var code = (err && err.name) ? err.name : "mic_unavailable";
            emit("mic_denied", { code: code, message: (err && err.message) || String(err) });
            return false;
          });
      } else {
        emit("mic_denied", { code: "mic_unsupported", message: "이 브라우저는 마이크 입력을 지원하지 않습니다." });
        micPromise = Promise.resolve(false);
      }
      return micPromise.then(function () {
        if (E.finalized) { stopCapture(); return false; }
        var q = [];
        q.push("lang=" + encodeURIComponent(o.lang || "ko"));
        if (o.direction) q.push("direction=" + encodeURIComponent(o.direction));
        if (o.workflow) q.push("workflow=" + encodeURIComponent(o.workflow));
        if (o.tenant) q.push("tenant=" + encodeURIComponent(o.tenant));
        if (o.voice) q.push("voice=" + encodeURIComponent(o.voice));
        var url = wsBase(o.api) + "/v1/bpo/live/ws?" + q.join("&");
        var ws;
        try { ws = new WebSocket(url); } catch (e) {
          E.error = { code: "ws_failed", message: "서버에 연결하지 못했습니다." };
          emit("error", E.error); finalize("ws_failed"); return false;
        }
        E.ws = ws;
        ws.onmessage = onMessage;
        ws.onerror = function () {
          if (E.finalized) return;
          emit("ws_error", { message: "서버 연결 오류" });
        };
        ws.onclose = function (ev) {
          if (E.finalized) return;
          if (!E.ready && ev && ev.code && ev.code !== 1000) {
            emit("error", { stage: "connect", code: "ws_closed_" + ev.code, message: "연결이 닫혔습니다 (WS " + ev.code + ")" });
          }
          finalize(E.ready ? "upstream_closed" : "connect_failed");
        };
        return true;
      });
    }

    function stop() {
      if (!E.active) return;
      try { if (E.ws && E.ws.readyState === 1) E.ws.send(JSON.stringify({ type: "stop" })); } catch (e) {}
      finalize("client_stop");
    }
    function sendText(text) {
      text = String(text || "").trim();
      if (!text || !E.ready || !E.ws || E.ws.readyState !== 1) return false;
      emit("user_text", { text: text });
      try { E.ws.send(JSON.stringify({ type: "text", text: text })); } catch (e) { return false; }
      return true;
    }
    function sendAudioEnd() {
      try { if (E.ws && E.ws.readyState === 1) E.ws.send(JSON.stringify({ type: "audio_end" })); } catch (e) {}
    }

    return { state: E, start: start, stop: stop, sendText: sendText, sendAudioEnd: sendAudioEnd };
  }

  /* ── 자동 마운트 위젯 ─────────────────────────────────────────────────── */
  function esc(s) {
    return String(s == null ? "" : s).replace(/[&<>"']/g, function (c) {
      return { "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c];
    });
  }
  function mount(el) {
    if (!el || el.getAttribute("data-bpo-live-ready") === "1") return;
    el.setAttribute("data-bpo-live-ready", "1");
    var direction = (el.getAttribute("data-direction") || "inbound").toLowerCase();
    var workflow = el.getAttribute("data-workflow") || direction;
    var title = el.getAttribute("data-title") || (direction === "outbound" ? "아웃바운드 체험 통화" : "인바운드 체험 통화");
    var sub = el.getAttribute("data-sub") || (direction === "outbound"
      ? "AI가 먼저 인사하고 안건을 말합니다 · 고객 답변을 들으면 이어서 응대합니다"
      : "고객(당신)이 먼저 말을 걸면 AI가 받아서 응대합니다");
    var tenant = el.getAttribute("data-tenant") || "krsys";
    var lang = (el.getAttribute("data-lang") || "ko").toLowerCase();
    var api = el.getAttribute("data-api") || "https://api.aidodo.kr";
    var idp = "blv" + Math.random().toString(36).slice(2, 7);

    // 선택형 — data-workflows="id|표시명;id|표시명" 이 2개 이상이면 업무 시나리오 선택,
    // data-langs="ko,en,ja,vi,zh" 가 2개 이상이면 언어 선택을 보여준다. 없으면 기존 단일 설정 그대로.
    var wfOpts = [];
    var wfAttr = el.getAttribute("data-workflows") || "";
    if (wfAttr) {
      var wparts = wfAttr.split(";");
      for (var wi = 0; wi < wparts.length; wi++) {
        var wp = wparts[wi].trim(); if (!wp) continue;
        var wix = wp.indexOf("|");
        var wid = (wix >= 0 ? wp.slice(0, wix) : wp).trim();
        var wlb = (wix >= 0 ? wp.slice(wix + 1) : wid).trim();
        if (wid) wfOpts.push({ id: wid, label: wlb || wid });
      }
    }
    if (!wfOpts.length) wfOpts.push({ id: workflow, label: title });
    if (!wfOpts.some(function (o) { return o.id === workflow; })) wfOpts.unshift({ id: workflow, label: title });
    var langList = (el.getAttribute("data-langs") || "").split(",").map(function (s) { return s.trim().toLowerCase(); }).filter(Boolean);
    if (langList.indexOf(lang) < 0) langList.unshift(lang);
    var multiWf = wfOpts.length > 1, multiLang = langList.length > 1;
    // 음성 선택 — AIDODO Voice 1·2·3 자체 브랜드만 보여준다(data-voices 로 일부만 제한 가능).
    var voiceAttr = (el.getAttribute("data-voice") || "").trim();
    var voiceOptions = VOICE_OPTIONS.slice();
    var voiceListAttr = el.getAttribute("data-voices") || "";
    if (voiceListAttr) {
      var vIds = voiceListAttr.split(",").map(function (s) { return s.trim().toLowerCase(); }).filter(isKnownVoice);
      if (vIds.length) voiceOptions = VOICE_OPTIONS.filter(function (o) { return vIds.indexOf(o.id) >= 0; });
    }
    var defaultVoice = isKnownVoice(voiceAttr) ? voiceAttr : defaultVoiceFor(workflow);
    if (!voiceOptions.some(function (o) { return o.id === defaultVoice; })) defaultVoice = voiceOptions.length ? voiceOptions[0].id : "voice_1";
    var multiVoice = voiceOptions.length > 1;
    var curWfLabel = title;
    for (var wj = 0; wj < wfOpts.length; wj++) { if (wfOpts[wj].id === workflow) { curWfLabel = multiWf ? wfOpts[wj].label : title; break; } }
    var pickHtml = "";
    if (multiWf || multiLang || multiVoice) {
      pickHtml = '<div class="blv-pick">' +
        (multiWf ? '<label class="blv-f"><span>업무 시나리오</span><select class="blv-sel" data-b="wf">' +
          wfOpts.map(function (o) { return '<option value="' + esc(o.id) + '"' + (o.id === workflow ? ' selected' : '') + '>' + esc(o.label) + '</option>'; }).join("") +
          '</select></label>' : "") +
        (multiLang ? '<label class="blv-f"><span>언어</span><select class="blv-sel" data-b="lang">' +
          langList.map(function (l) { return '<option value="' + esc(l) + '"' + (l === lang ? ' selected' : '') + '>' + esc(LANG_LABELS[l] || l.toUpperCase()) + '</option>'; }).join("") +
          '</select></label>' : "") +
        (multiVoice ? '<label class="blv-f"><span>음성 (AIDODO Voice)</span><select class="blv-sel" data-b="voice">' +
          voiceOptions.map(function (o) { return '<option value="' + esc(o.id) + '"' + (o.id === defaultVoice ? ' selected' : '') + '>' + esc(o.label + ' · ' + o.detail) + '</option>'; }).join("") +
          '</select></label>' : "") +
        '</div>';
    }

    el.innerHTML =
      '<div class="blv" id="' + idp + '">' +
      '  <div class="blv-head">' +
      '    <div class="blv-ht"><b data-b="title">' + esc(curWfLabel) + '</b>' +
      '      <span class="blv-badge" data-b="vbadge">' + esc(voiceLabel(defaultVoice)) + '</span>' +
      '      <span class="blv-badge soft">웹 시연 · 실제 전화망 미연결</span>' +
      '    </div>' +
      '    <p class="blv-sub">' + esc(sub) + ' · 최대 2분 · IP당 시간당 5회</p>' +
      '  </div>' +
      pickHtml +
      '  <div class="blv-ctl">' +
      '    <button type="button" class="blv-btn blv-start" data-b="start">🎙️ 실시간 음성 시연 시작</button>' +
      '    <span class="blv-timer" data-b="timer">02:00</span>' +
      '    <span class="blv-state" data-b="state">대기 — 시작을 누르면 연결합니다</span>' +
      '  </div>' +
      '  <div class="blv-panel" data-b="panel" hidden>' +
      '    <div class="blv-err" data-b="err" hidden></div>' +
      '    <div class="blv-tx" data-b="tx" aria-live="polite"></div>' +
      '    <div class="blv-row">' +
      '      <input type="text" class="blv-in" data-b="text" placeholder="마이크가 없는 기기에서도 여기에 말하듯 입력해 보세요" autocomplete="off">' +
      '      <button type="button" class="blv-btn sm" data-b="send">보내기</button>' +
      '      <button type="button" class="blv-btn sm ghost" data-b="end">종료</button>' +
      '      <button type="button" class="blv-btn sm ghost" data-b="close">닫기</button>' +
      '    </div>' +
      '    <p class="blv-meta" data-b="meta"></p>' +
      '  </div>' +
      '</div>';

    var q = function (k) { return el.querySelector('[data-b="' + k + '"]'); };
    var panel = q("panel"), tx = q("tx"), st = q("state"), timer = q("timer"), err = q("err"), meta = q("meta");
    var startBtn = q("start"), sendBtn = q("send"), textIn = q("text"), endBtn = q("end"), closeBtn = q("close");
    var wfSel = q("wf"), langSel = q("lang"), voiceSel = q("voice"), titleEl = q("title"), vbadge = q("vbadge");
    var eng = null, curLine = null, uiTick = null;

    function curWorkflow() { return wfSel ? wfSel.value : workflow; }
    function curLang() { return langSel ? langSel.value : lang; }
    function curVoice() { return voiceSel ? voiceSel.value : defaultVoice; }
    function syncVoiceBadge() { if (vbadge) vbadge.textContent = voiceLabel(curVoice()); }
    function setPickers(disabled) { if (wfSel) wfSel.disabled = !!disabled; if (langSel) langSel.disabled = !!disabled; if (voiceSel) voiceSel.disabled = !!disabled; }
    if (wfSel) wfSel.addEventListener("change", function () {
      if (titleEl) titleEl.textContent = wfSel.options[wfSel.selectedIndex] ? wfSel.options[wfSel.selectedIndex].textContent : title;
      var dflt = defaultVoiceFor(wfSel.value);
      if (voiceSel && isKnownVoice(dflt) && voiceOptions.some(function (o) { return o.id === dflt; })) voiceSel.value = dflt;
      syncVoiceBadge();
      setState("대기 — 시작을 누르면 연결합니다"); showError("");
    });
    if (langSel) langSel.addEventListener("change", function () { setState("대기 — 시작을 누르면 연결합니다"); showError(""); });
    if (voiceSel) voiceSel.addEventListener("change", function () { syncVoiceBadge(); setState("대기 — 시작을 누르면 연결합니다"); showError(""); });

    function setState(text) { if (st) st.textContent = text || ""; }
    function showError(msg) { if (!err) return; err.hidden = !msg; err.textContent = msg ? ("⚠️ " + msg) : ""; }
    function addLine(role, text) {
      if (!tx || !text) return;
      panel.hidden = false;
      if (!curLine || curLine.role !== role) {
        var d = document.createElement("div");
        d.className = "blv-line " + role;
        var b = document.createElement("b"); b.textContent = role === "user" ? "고객" : "AI";
        var s = document.createElement("span"); s.textContent = "";
        d.appendChild(b); d.appendChild(s); tx.appendChild(d);
        curLine = { role: role, el: s };
      }
      curLine.el.textContent += text;
      tx.scrollTop = tx.scrollHeight;
    }
    function setTimer(sec) { if (timer) { timer.textContent = fmt(sec); timer.className = "blv-timer" + (sec <= 15 ? " soon" : ""); } }

    function buildEngine(wf, lng, vce) {
      return window.BpoLiveVoice.createEngine({
        api: api, direction: direction, workflow: wf, lang: lng, tenant: tenant, voice: vce,
        onEvent: function (ev) {
          if (ev.type === "connecting") { setState("연결 중…"); showError(""); panel.hidden = false; tx.innerHTML = ""; curLine = null; startBtn.disabled = true; setPickers(true); endBtn.hidden = false; }
          else if (ev.type === "ready") {
            setTimer(ev.max_seconds || 120);
            if (vbadge && ev.voice_label) vbadge.textContent = ev.voice_label;
            meta.textContent = "음성: " + (ev.voice_label || voiceLabel(ev.voice)) + " · 방향 " + (ev.direction || "–") + " · 워크플로 " + (ev.workflow || "–") + " · 언어 " + (ev.lang || lng || "–") +
              (ev.rate_remaining !== undefined ? " · 남은 횟수 " + ev.rate_remaining + "/" + ev.rate_limit_per_hour : "");
            setState(ev.first_speaker === "ai" ? "AI가 먼저 인사합니다 — 잠시만요" : "듣고 있어요 — 말씀해 주세요");
          } else if (ev.type === "opening") {
            setState("AI가 먼저 말하고 있어요…");
          } else if (ev.type === "speaking") {
            setState("AI가 말하고 있어요…");
          } else if (ev.type === "transcript") {
            addLine(ev.role, ev.text);
            if (ev.role === "assistant") setState("AI가 말하고 있어요…");
            else setState("듣고 있어요 — 말씀해 주세요");
          } else if (ev.type === "turn_complete" || ev.type === "interrupted") {
            curLine = null;
            setState("듣고 있어요 — 말씀해 주세요");
          } else if (ev.type === "tick-ui" || ev.type === "tick") {
            setTimer(ev.remaining_seconds);
          } else if (ev.type === "mic_denied") {
            showError("마이크를 쓸 수 없어 입력창으로 이어갑니다 (" + (ev.code || "mic") + "). 주소창의 마이크 권한에서 허용하면 음성으로 대화할 수 있습니다.");
          } else if (ev.type === "model_fallback") {
            if (meta) meta.textContent += " · 음성 엔진 자동 전환(백업)";
          } else if (ev.type === "notice") {
            setState(ev.message || "");
          } else if (ev.type === "error") {
            showError((ev.code ? "[" + ev.code + "] " : "") + (ev.message || "오류"));
            setState("연결 오류");
          } else if (ev.type === "ended") {
            startBtn.disabled = false; setPickers(false);
            if (ev.reason === "max_duration") { setTimer(0); setState("2분 제한 시간이 끝나 자동 종료했습니다"); }
            else if (ev.reason === "client_stop" || ev.reason === "client_closed") setState("음성 시연을 종료했습니다");
            else if (!(ev.reason === "connect_error")) setState("연결이 종료되었습니다");
            endBtn.hidden = true;
          }
        }
      });
    }

    startBtn.addEventListener("click", function () {
      showError("");
      if (eng) { try { eng.stop(); } catch (e) {} eng = null; }
      eng = buildEngine(curWorkflow(), curLang(), curVoice());
      eng.start();
    });
    endBtn.addEventListener("click", function () { if (eng) eng.stop(); });
    closeBtn.addEventListener("click", function () { if (eng) eng.stop(); panel.hidden = true; showError(""); setState("대기 — 시작을 누르면 연결합니다"); setTimer(120); setPickers(false); });
    sendBtn.addEventListener("click", function () {
      var v = textIn.value; textIn.value = "";
      if (eng && eng.sendText(v)) addLine("user", String(v).trim());
    });
    textIn.addEventListener("keydown", function (e) { if (e.key === "Enter") { e.preventDefault(); sendBtn.click(); } });
  }

  function mountAll() {
    var els = document.querySelectorAll("[data-bpo-live]");
    for (var i = 0; i < els.length; i++) mount(els[i]);
  }

  window.BpoLiveVoice = { createEngine: createEngine, mount: mount, mountAll: mountAll, voiceOptions: VOICE_OPTIONS, version: "1.2.0" };
  if (document.readyState === "loading") document.addEventListener("DOMContentLoaded", mountAll);
  else mountAll();
})();
