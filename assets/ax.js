/* KR AX Cloud — language toggle, reveal animation and the inquiry form.
   Korean is the source text in the HTML; window.AX_EN holds the English text. */
(function () {
  "use strict";

  var EN = window.AX_EN || {};
  var KO = {};
  var ATTR_KO = {};

  var nodes = Array.prototype.slice.call(document.querySelectorAll("[data-i18n]"));
  nodes.forEach(function (el) { KO[el.getAttribute("data-i18n")] = el.innerHTML; });

  var attrNodes = Array.prototype.slice.call(document.querySelectorAll("[data-i18n-ph]"));
  attrNodes.forEach(function (el) {
    ATTR_KO[el.getAttribute("data-i18n-ph")] = el.getAttribute("placeholder") || "";
  });

  var altNodes = Array.prototype.slice.call(document.querySelectorAll("[data-i18n-alt]"));
  var ALT_KO = {};
  altNodes.forEach(function (el) { ALT_KO[el.getAttribute("data-i18n-alt")] = el.getAttribute("alt") || ""; });

  var ariaNodes = Array.prototype.slice.call(document.querySelectorAll("[data-i18n-aria]"));
  var ARIA_KO = {};
  ariaNodes.forEach(function (el) { ARIA_KO[el.getAttribute("data-i18n-aria")] = el.getAttribute("aria-label") || ""; });

  var koTitle = document.title;
  var descEl = document.querySelector('meta[name="description"]');
  var koDesc = descEl ? descEl.getAttribute("content") : "";
  var current = "ko";

  function tr(key, ko2) {
    if (current === "en" && typeof EN[key] === "string") return EN[key];
    return ko2;
  }

  function apply(lang) {
    current = lang === "en" ? "en" : "ko";
    var dict = current === "en" ? EN : KO;
    nodes.forEach(function (el) {
      var k = el.getAttribute("data-i18n");
      var v = Object.prototype.hasOwnProperty.call(dict, k) ? dict[k] : KO[k];
      if (typeof v === "string") el.innerHTML = v;
    });
    attrNodes.forEach(function (el) {
      var k = el.getAttribute("data-i18n-ph");
      var v = current === "en" && typeof EN[k] === "string" ? EN[k] : ATTR_KO[k];
      if (typeof v === "string") el.setAttribute("placeholder", v);
    });
    altNodes.forEach(function (el) {
      var k = el.getAttribute("data-i18n-alt");
      var v = current === "en" && typeof EN[k] === "string" ? EN[k] : ALT_KO[k];
      if (typeof v === "string") el.setAttribute("alt", v);
    });
    ariaNodes.forEach(function (el) {
      var k = el.getAttribute("data-i18n-aria");
      var v = current === "en" && typeof EN[k] === "string" ? EN[k] : ARIA_KO[k];
      if (typeof v === "string") el.setAttribute("aria-label", v);
    });
    document.documentElement.setAttribute("lang", current);
    document.title = current === "en" && EN.metaTitle ? EN.metaTitle : koTitle;
    if (descEl) descEl.setAttribute("content", current === "en" && EN.metaDesc ? EN.metaDesc : koDesc);
    Array.prototype.forEach.call(document.querySelectorAll(".lang-btn"), function (b) {
      b.setAttribute("aria-pressed", b.getAttribute("data-lang") === current ? "true" : "false");
    });
    try { localStorage.setItem("kr-ax-lang", current); } catch (e) {}
    if (submitBtn && submitting) submitBtn.textContent = tr("sending", "접수 중…");
  }

  Array.prototype.forEach.call(document.querySelectorAll(".lang-btn"), function (b) {
    b.addEventListener("click", function () { apply(b.getAttribute("data-lang")); });
  });

  var stored = null;
  try { stored = localStorage.getItem("kr-ax-lang"); } catch (e) {}
  var q = null;
  try { q = new URLSearchParams(location.search).get("lang"); } catch (e) {}
  if (q === "en" || q === "ko") apply(q);
  else if (stored === "en") apply("en");

  /* ---------- reveal on scroll ---------- */
  var reveals = Array.prototype.slice.call(document.querySelectorAll(".reveal"));
  if ("IntersectionObserver" in window) {
    var io = new IntersectionObserver(function (entries) {
      entries.forEach(function (en) {
        if (en.isIntersecting) { en.target.classList.add("in"); io.unobserve(en.target); }
      });
    }, { rootMargin: "0px 0px -8% 0px", threshold: 0.08 });
    reveals.forEach(function (el) { io.observe(el); });
  } else {
    reveals.forEach(function (el) { el.classList.add("in"); });
  }

  /* ---------- inquiry form ---------- */
  var ENDPOINT = window.KRAX_ENDPOINT || "https://api.aidodo.kr/api/rfq";
  var form = document.getElementById("rfqForm");
  var errEl = document.getElementById("formErr");
  var resultEl = document.getElementById("result");
  var refEl = document.getElementById("refNo");
  var submitBtn = document.getElementById("submitBtn");
  var againBtn = document.getElementById("againBtn");
  var consentEl = document.getElementById("f_consent");
  var submitting = false;
  var lastId = null;

  function pad(n) { return n < 10 ? "0" + n : "" + n; }
  function stamp() {
    var d = new Date();
    var off = -d.getTimezoneOffset() / 60;
    var zone = "UTC" + (off >= 0 ? "+" : "") + off;
    return d.getFullYear() + "-" + pad(d.getMonth() + 1) + "-" + pad(d.getDate()) + " " +
           pad(d.getHours()) + ":" + pad(d.getMinutes()) + " (" + zone + ")";
  }

  function showErr(msg) {
    if (!errEl) return;
    errEl.textContent = msg;
    errEl.classList.add("show");
  }
  function clearErr() { if (errEl) errEl.classList.remove("show"); }

  function showResult(id) {
    lastId = id || null;
    if (refEl) refEl.textContent = id || "—";
    if (form) form.style.display = "none";
    if (resultEl) { resultEl.classList.add("show"); resultEl.scrollIntoView({ block: "center" }); }
  }

  function collect() {
    var cat = document.getElementById("f_category");
    return {
      company: document.getElementById("f_company").value.trim(),
      name: document.getElementById("f_name").value.trim(),
      email: document.getElementById("f_email").value.trim(),
      market: document.getElementById("f_market").value.trim(),
      category: cat && cat.selectedIndex > 0 ? cat.options[cat.selectedIndex].text : "",
      quantity: document.getElementById("f_qty").value.trim(),
      message: document.getElementById("f_message").value.trim(),
      trap: document.getElementById("f_hp").value.trim(),
      vertical: "KR AX Cloud SaaS",
      role: "SMB",
      source: location.href,
      lang: current,
      consent: consentEl ? (consentEl.checked ? "agreed" : "") : "",
      at: stamp()
    };
  }

  if (submitBtn) submitBtn.dataset.ko = submitBtn.innerHTML;

  if (form) {
    form.addEventListener("submit", function (ev) {
      ev.preventDefault();
      clearErr();
      var d = collect();
      if (!d.company || !d.email) { showErr(tr("errRequired", "회사명과 이메일을 입력해 주세요.")); return; }
      if (!/^[^\s@]+@[^\s@]+\.[^\s@]{2,}$/.test(d.email)) { showErr(tr("errEmail", "이메일 주소를 확인해 주세요.")); return; }
      if (!d.consent) {
        showErr(tr("errConsent", "개인정보 수집·이용에 동의해 주세요."));
        if (consentEl) consentEl.focus();
        return;
      }

      var payload = {
        company: d.company,
        name: d.name,
        email: d.email,
        market: d.market,
        category: d.category,
        quantity: d.quantity,
        message: d.message,
        vertical: d.vertical,
        role: d.role,
        source: d.source,
        lang: d.lang,
        at: d.at,
        company_url: d.trap,
        consent: d.consent
      };

      submitting = true;
      if (submitBtn) { submitBtn.disabled = true; submitBtn.textContent = tr("sending", "접수 중…"); }

      fetch(ENDPOINT, {
        method: "POST",
        mode: "cors",
        credentials: "include", /* .aidodo.kr SSO 쿠키 → 로그인 회원 member_id 귀속 */
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify(Object.assign({ site: "cloud" }, payload))
      }).then(function (res) {
        return res.json().catch(function () { return {}; }).then(function (body) {
          return { status: res.status, body: body };
        });
      }).then(function (r) {
        if (r.status === 201 || r.status === 200) {
          /* 200 은 허니팟(dropped) 이거나 저장 실패 경고일 수 있으므로 id 유무로만 표기한다 */
          showResult(r.body && r.body.id ? r.body.id : null);
        } else if (r.status === 429) {
          showErr(tr("errRate", "접수가 많아 잠시 제한되었습니다. 잠시 후 다시 시도하시거나 ydlee@krsys.net 으로 보내 주세요."));
        } else if (r.status === 400) {
          var fields = (r.body && r.body.fields) || {};
          if (fields.email) showErr(tr("errEmail", "이메일 주소를 확인해 주세요."));
          else if (fields.company) showErr(tr("errRequired", "회사명과 이메일을 입력해 주세요."));
          else showErr(tr("formErr", "접수에 실패했습니다. 잠시 후 다시 시도하시거나 ydlee@krsys.net 으로 보내 주세요."));
        } else {
          showErr(tr("formErr", "접수에 실패했습니다. 잠시 후 다시 시도하시거나 ydlee@krsys.net 으로 보내 주세요."));
        }
      }).catch(function () {
        showErr(tr("errNetwork", "네트워크 응답이 없습니다. 다시 시도하시거나 ydlee@krsys.net 으로 보내 주세요."));
      }).then(function () {
        submitting = false;
        if (submitBtn) {
          submitBtn.disabled = false;
          submitBtn.innerHTML = tr("btnSubmit", submitBtn.dataset.ko || "문의 접수하기");
        }
      });
    });
  }

  if (againBtn) {
    againBtn.addEventListener("click", function () {
      if (resultEl) resultEl.classList.remove("show");
      if (form) { form.style.display = ""; form.reset(); }
      clearErr();
      var c = document.getElementById("f_company");
      if (c) c.focus();
    });
  }
})();
