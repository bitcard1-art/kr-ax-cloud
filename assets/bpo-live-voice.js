/* BPO 공용 실시간 음성 엔진 위젯 — Gemini Live 1 + Aoede (bpo.aidodo.kr · cloud.aidodo.kr)
 *
 * 서버: wss://api.aidodo.kr/v1/bpo/live/ws?direction=inbound|outbound&workflow=<id>&lang=ko&tenant=krsys
 *   - direction=inbound  : 고객(사용자)이 먼저 말을 걸면 AI가 응대
 *   - direction=outbound : 연결 직후 AI가 먼저 인사·안건 발화(서버 선제 발화 트리거)
 *   - workflow: inbound | outbound | edc | (서버에 등록된 다른 업무 시나리오)
 * 안전장치: 1회 최대 120초(서버 강제 종료 + 화면 카운트다운) · IP당 시간당 5회(서버) · API 키는 서버에만.
 * 실제 전화망(PSTN) 발신 아님 — 웹 음성 시연. 실제 발신·과금 없음.
 *
 * 쓰는 법 (자동 마운트):
 *   <div data-bpo-live data-direction="outbound" data-workflow="edc" data-title="EDC 아웃바운드 체험 통화"></div>
 *   <script src="/assets/bpo-live-voice.js"></script>
 *   → 내부에 시작 버튼 + 패널이 자동으로 붙는다.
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
    maxSeconds: 120
  };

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
      voice: o.voice || "Aoede", maxSec: o.maxSeconds, remain: o.maxSeconds, deadline: 0,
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
    var lang = el.getAttribute("data-lang") || "ko";
    var api = el.getAttribute("data-api") || "https://api.aidodo.kr";
    var idp = "blv" + Math.random().toString(36).slice(2, 7);

    el.innerHTML =
      '<div class="blv" id="' + idp + '">' +
      '  <div class="blv-head">' +
      '    <div class="blv-ht"><b>' + esc(title) + '</b>' +
      '      <span class="blv-badge">Gemini Live 1 · Aoede</span>' +
      '      <span class="blv-badge soft">웹 시연 · 실제 전화망 미연결</span>' +
      '    </div>' +
      '    <p class="blv-sub">' + esc(sub) + ' · 최대 2분 · IP당 시간당 5회</p>' +
      '  </div>' +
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
    var eng = null, curLine = null, uiTick = null;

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

    function ensureEngine() {
      if (eng) return eng;
      eng = window.BpoLiveVoice.createEngine({
        api: api, direction: direction, workflow: workflow, lang: lang, tenant: tenant,
        onEvent: function (ev) {
          if (ev.type === "connecting") { setState("연결 중…"); showError(""); panel.hidden = false; tx.innerHTML = ""; curLine = null; startBtn.disabled = true; endBtn.hidden = false; }
          else if (ev.type === "ready") {
            setTimer(ev.max_seconds || 120);
            meta.textContent = "model: " + (ev.model || "–") + " · 방향 " + (ev.direction || "–") + " · 워크플로 " + (ev.workflow || "–") +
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
            if (meta) meta.textContent += " · 모델 전환 " + ev.from + " → " + ev.to;
          } else if (ev.type === "notice") {
            setState(ev.message || "");
          } else if (ev.type === "error") {
            showError((ev.code ? "[" + ev.code + "] " : "") + (ev.message || "오류"));
            setState("연결 오류");
          } else if (ev.type === "ended") {
            startBtn.disabled = false;
            if (ev.reason === "max_duration") { setTimer(0); setState("2분 제한 시간이 끝나 자동 종료했습니다"); }
            else if (ev.reason === "client_stop" || ev.reason === "client_closed") setState("음성 시연을 종료했습니다");
            else if (!(ev.reason === "connect_error")) setState("연결이 종료되었습니다");
            endBtn.hidden = true;
          }
        }
      });
      return eng;
    }

    startBtn.addEventListener("click", function () {
      showError("");
      ensureEngine().start();
    });
    endBtn.addEventListener("click", function () { if (eng) eng.stop(); });
    closeBtn.addEventListener("click", function () { if (eng) eng.stop(); panel.hidden = true; showError(""); setState("대기 — 시작을 누르면 연결합니다"); setTimer(120); });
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

  window.BpoLiveVoice = { createEngine: createEngine, mount: mount, mountAll: mountAll, version: "1.0.0" };
  if (document.readyState === "loading") document.addEventListener("DOMContentLoaded", mountAll);
  else mountAll();
})();
