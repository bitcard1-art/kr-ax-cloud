/* AX Cloud — language toggle, reveal animation and the inquiry form.
   Korean is the source text in the HTML; window.AX_EN holds the English text. */
(function () {
  "use strict";

  var EN = window.AX_EN || {};
  var CEO_ANSWERS = {
    q1: {
      ko: "납기 3일이 남은 견적 2건과 외상 조건 변경 1건입니다. 견적 2건은 승인선 안에서 처리 가능하고, 외상 조건 1건만 대표 판단이 필요합니다.",
      en: "Two quotes with three days left on delivery, and one credit-terms change. The two quotes can clear inside the approval line; only the credit-terms change needs the owner's decision."
    },
    q2: {
      ko: "오늘 접수 38건 중 29건(76%)을 AI가 단독 완료했습니다. 5건은 승인 대기, 4건은 사람이 예외 처리 중입니다.",
      en: "Of 38 inquiries today, AI completed 29 on its own (76%). Five are awaiting approval and four are in exception handling by a person."
    },
    q3: {
      ko: "지연 2건 모두 고객사 자료 회신 대기입니다. AI가 독촉 회신을 보냈고, 3일을 넘기면 사람에게 에스컬레이션됩니다.",
      en: "Both delayed items are waiting on documents from the customer. AI has sent follow-ups; anything past three days escalates to a person."
    },
    q4: {
      ko: "1) 신규 바이어 외상 조건, 2) 승인선을 넘는 4% 할인 요청, 3) 생산 확인이 필요한 납기 약속입니다. 앞의 두 건은 대표 판단 1회씩, 세 번째는 생산 회신이 필요합니다.",
      en: "1) credit terms for a new buyer, 2) a 4% discount request beyond the approval line, 3) a delivery-date commitment that needs a production check. The first two need one decision each; the third needs a production answer."
    }
  };
  var KO = {};
  var ATTR_KO = {};
  /* apply() 가 초기화 시점(?lang=en|ko)에 바로 renderCeo() 를 부르므로, 버튼·출력 노드는 함수 선언보다 먼저 잡아 둔다(호이스팅 undefined 참조 방지). */
  var ceoBtns = Array.prototype.slice.call(document.querySelectorAll(".ceo-qbtn"));
  var ceoAnswerText = document.getElementById("ceoAnswerText");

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
    var langSelect = document.getElementById("langSelect");
    if (langSelect) langSelect.value = current;
    try { localStorage.setItem("kr-ax-lang", current); } catch (e) {}
    if (submitBtn && submitting) submitBtn.textContent = tr("sending", "접수 중…");
    renderCalc();
    renderCeo();
  }

  var langSelectEl = document.getElementById("langSelect");
  if (langSelectEl) {
    langSelectEl.addEventListener("change", function () { apply(langSelectEl.value); });
  }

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
      vertical: "AX Cloud SaaS",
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
          showErr(tr("errRate", "접수가 많아 잠시 제한되었습니다. 잠시 후 다시 시도하시거나 godori@aidodo.kr 으로 보내 주세요."));
        } else if (r.status === 400) {
          var fields = (r.body && r.body.fields) || {};
          if (fields.email) showErr(tr("errEmail", "이메일 주소를 확인해 주세요."));
          else if (fields.company) showErr(tr("errRequired", "회사명과 이메일을 입력해 주세요."));
          else showErr(tr("formErr", "접수에 실패했습니다. 잠시 후 다시 시도하시거나 godori@aidodo.kr 으로 보내 주세요."));
        } else {
          showErr(tr("formErr", "접수에 실패했습니다. 잠시 후 다시 시도하시거나 godori@aidodo.kr 으로 보내 주세요."));
        }
      }).catch(function () {
        showErr(tr("errNetwork", "네트워크 응답이 없습니다. 다시 시도하시거나 godori@aidodo.kr 으로 보내 주세요."));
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

  /* ---------- pricing + payroll comparison calculator ---------- */
  function nf(n) {
    return Math.round(n).toLocaleString(current === "en" ? "en-US" : "ko-KR");
  }
  function wonText(n) {
    return current === "en" ? "KRW " + nf(n) : nf(n) + "원";
  }
  function manText(n) {
    if (current === "en") return "KRW " + (n / 1e6).toFixed(1) + "M";
    return nf(n / 10000) + "만 원";
  }
  function itemsText(n) {
    return current === "en" ? nf(n) + " items" : nf(n) + "건";
  }
  function setText(el, v) { if (el) el.textContent = v; }

  function renderCalc() {
    var volEl = document.getElementById("calcVol");
    var staffEl = document.getElementById("calcStaff");
    var costEl = document.getElementById("calcCost");
    if (!volEl || !staffEl || !costEl) return;

    var vol = Math.max(500, Math.min(10000, parseInt(volEl.value, 10) || 1500));
    var staff = Math.max(1, Math.min(30, parseInt(staffEl.value, 10) || 1));
    var unit = Math.max(1, parseInt(costEl.value, 10) || 3500);

    var sMonth = 1500000 + Math.max(0, vol - 1500) * 800;
    var pMonth = 3000000 + Math.max(0, vol - 4000) * 600;
    var reco = vol >= 3375 ? "Pro" : "Starter";
    var axMonth = reco === "Pro" ? pMonth : sMonth;
    var laborYear = staff * unit * 10000;
    var axYear = axMonth * 12;
    var save = laborYear - axYear;

    setText(document.getElementById("calcVolOut"), itemsText(vol));
    setText(document.getElementById("calcStaffOut"),
      current === "en" ? staff + (staff === 1 ? " person" : " people") : staff + "명");

    setText(document.getElementById("calcStarterMonth"), wonText(sMonth));
    setText(document.getElementById("calcProMonth"), wonText(pMonth));
    var sOver = Math.max(0, vol - 1500);
    var pOver = Math.max(0, vol - 4000);
    setText(document.getElementById("calcStarterLine"),
      current === "en"
        ? "1,500 items included · " + nf(sOver) + " extra × KRW 800"
        : "기본 1,500건 포함 · 초과 " + nf(sOver) + "건 × 800원");
    setText(document.getElementById("calcProLine"),
      current === "en"
        ? "4,000 items included · " + nf(pOver) + " extra × KRW 600"
        : "기본 4,000건 포함 · 초과 " + nf(pOver) + "건 × 600원");
    setText(document.getElementById("calcStarterYear"), manText(sMonth * 12));
    setText(document.getElementById("calcProYear"), manText(pMonth * 12));

    var sCard = document.getElementById("calcStarter");
    var pCard = document.getElementById("calcPro");
    if (sCard) sCard.classList.toggle("is-reco", reco === "Starter");
    if (pCard) pCard.classList.toggle("is-reco", reco === "Pro");

    var diff = Math.abs(sMonth - pMonth);
    var why;
    if (vol === 3375) {
      why = current === "en"
        ? "At 3,375 items the two plans cost the same a month. From here Pro is the cheaper base."
        : "월 3,375건은 두 플랜의 월 비용이 같아지는 지점입니다. 이 지점부터 Pro가 유리합니다.";
    } else if (reco === "Starter") {
      why = current === "en"
        ? "At " + nf(vol) + " items, Starter is " + wonText(sMonth) + " and Pro " + wonText(pMonth) + " a month — Starter is " + wonText(diff) + " lower."
        : "월 " + nf(vol) + "건 기준 Starter " + wonText(sMonth) + " · Pro " + wonText(pMonth) + "으로 Starter가 월 " + wonText(diff) + " 저렴합니다.";
    } else {
      why = current === "en"
        ? "At " + nf(vol) + " items, Pro is " + wonText(pMonth) + " and Starter " + wonText(sMonth) + " a month — Pro is " + wonText(diff) + " lower."
        : "월 " + nf(vol) + "건 기준 Pro " + wonText(pMonth) + " · Starter " + wonText(sMonth) + "으로 Pro가 월 " + wonText(diff) + " 저렴합니다.";
    }
    setText(document.getElementById("calcRecoName"), reco);
    setText(document.getElementById("calcRecoWhy"), why);

    setText(document.getElementById("calcLabor"), manText(laborYear));
    setText(document.getElementById("calcAx"),
      manText(axYear) + (current === "en" ? " (" + reco + ")" : " (" + reco + ")"));
    var saveEl = document.getElementById("calcSave");
    if (saveEl) {
      saveEl.textContent = save >= 0 ? manText(save) : "−" + manText(-save);
      var hl = saveEl.parentNode;
      if (hl && hl.classList) hl.classList.toggle("is-neg", save < 0);
    }
  }

  ["calcVol", "calcStaff", "calcCost"].forEach(function (id) {
    var el = document.getElementById(id);
    if (el) el.addEventListener("input", renderCalc);
    if (el) el.addEventListener("change", renderCalc);
  });

  /* ---------- CEO daily control preview ---------- */
  function renderCeo() {
    if (!ceoBtns || !ceoBtns.length || !ceoAnswerText) return;
    var active = ceoBtns[0];
    ceoBtns.forEach(function (b) {
      if (b.getAttribute("aria-pressed") === "true") active = b;
    });
    var key = active.getAttribute("data-ceo");
    var item = CEO_ANSWERS[key];
    if (item) ceoAnswerText.textContent = item[current] || item.ko;
  }

  ceoBtns.forEach(function (b) {
    b.addEventListener("click", function () {
      ceoBtns.forEach(function (o) { o.setAttribute("aria-pressed", "false"); });
      b.setAttribute("aria-pressed", "true");
      renderCeo();
    });
  });

  renderCalc();
  renderCeo();

  /* ---------- 접힘(details) 안 앵커로 이동하면 먼저 펼치고 스크롤 (2026-12-24) ----------
     #why·#arch·#data·#use·#proof·#trust·#lineup·#models·#ceo·#overseas·#enterprise 등은
     하단 「AI·개발자용 안내 보기」 안으로 옮겨졌다. 레일·푸터·딥링크로 들어와도 열리게 한다. */
  function openDetailsFor(el) {
    if (!el) return false;
    var opened = false;
    var p = el.parentElement;
    while (p) {
      if (p.tagName === "DETAILS" && !p.open) { p.open = true; opened = true; }
      p = p.parentElement;
    }
    return opened;
  }
  function openHashTarget(hash, scroll) {
    var id = String(hash || location.hash || "").replace(/^#/, "");
    if (!id) return;
    var el = document.getElementById(id);
    if (!el) return;
    var opened = openDetailsFor(el);
    if (scroll && opened) {
      var go = function () { try { el.scrollIntoView(); } catch (e) {} };
      setTimeout(go, 30);
      setTimeout(go, 650);
    }
  }
  document.addEventListener("click", function (e) {
    var t = e.target;
    var a = t && t.closest ? t.closest('a[href^="#"]') : null;
    if (!a) return;
    var href = a.getAttribute("href") || "";
    if (href.length < 2) return;
    var el = document.getElementById(href.slice(1));
    if (!el) return;
    if (openDetailsFor(el)) {
      setTimeout(function () { try { el.scrollIntoView(); } catch (err) {} }, 30);
      setTimeout(function () { try { el.scrollIntoView(); } catch (err) {} }, 650);
    }
  });
  window.addEventListener("hashchange", function () { openHashTarget(location.hash, true); });
  if (location.hash) setTimeout(function () { openHashTarget(location.hash, true); }, 80);
})();
