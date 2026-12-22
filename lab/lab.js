/* AIDODO AI Lab — 3단계 실증관 (cloud.aidodo.kr/lab/)
   - 로그인 없이 테넌트 생성 → 실증 실행 → 웹훅 연결 테스트 → 납품 패키지.
   - 모든 외부 텍스트는 escape 해서 넣는다(생성 문서·테넌트 값 포함).
   - API 가 없어도 페이지는 뜨고, 실패한 지점만 정직하게 표시한다. */
(function () {
  "use strict";

  var API = (function () {
    try {
      var q = new URLSearchParams(location.search).get("api");
      if (q) return q.replace(/\/+$/, "");
    } catch (e) {}
    return "https://api.aidodo.kr";
  })();
  var STORE_KEY = "aidodo-lab-state-v1";
  var LANG_KEY = "kr-ax-lang";

  /* ───────────────────────── i18n ───────────────────────── */
  var EN = {
    navTest: "Test spaces",
    navApps: "Apps",
    navCatalog: "Solutions",
    navFlow: "3 steps",
    navSecurity: "Security",
    navInquiry: "Contact",
    langLabel: "Language",
    navLogin: "Sign in",
    navCta: "Start test",
    navCtaShort: "Lab",
    heroEyebrow: "AIDODO AI Lab · developer demo screen — 3 steps, no sign-in",
    heroH: "Prove it on your own data,<br><em>then take it with you</em>",
    heroLead:
      "AIDODO's AI runs on each company's own products, prices and approval lines. Here you enter your setup, generate a <strong>quote, business plan and internal approval document</strong> (5-axis sales) or a <strong>parallel call-center report</strong>, test your groupware connection, and download a <strong>build-up package with your configuration</strong>. AI executes; a person approves.",
    heroCta: "Start the 3 steps",
    heroCta2: "See the solutions",
    statusTitle: "Lab status",
    statusApi: "api.aidodo.kr",
    statusSolutions: "Solutions",
    statusDocs: "Generated documents",
    statusDocsValue: "Quote · plan · approval · report",
    statusGuard: "Webhook guard",
    statusGuardValue: "SSRF blocked · HTTPS 443",
    statusKeep: "Tenant retention",
    statusKeepValue: "Auto-deleted after 24h",
    catKicker: "Solution catalog",
    catH: "Two things you can prove here — sales and call center",
    catLead:
      "Same engine (PANC · PPR · TRACE), different inputs and outputs. Pick the side your company needs now. Neither solution sends anything or charges anything.",
    tsKicker: "Package test spaces",
    tsH: "🧪 Package test spaces (4 delivery packages)",
    tsLead:
      "The real consoles of the four delivery packages. A card opens it in a new window, and the screen talks to the suites on <b>api.aidodo.kr</b>. No install, no sign-in setup — demo accounts are inside each console.",
    ts1H: "Sales AI",
    ts1P: "5-axis sales · cost sheet · quote/contract · PPR approval gate",
    ts2H: "Call center EDC",
    ts2P: "Parallel survey and call collection · verified report · nothing is sent",
    ts3H: "Customer service (CS)",
    ts3P: "Ticket inbox · PPR exception approval · chat widget install",
    ts4H: "AI BPO control",
    ts4P: "Outsourced operations · AI+human dispatch · settlement · KAMF stores",
    tsGo: "Open console →",
    tsNew: "New",
    tsApps: "📱 App install link to send — AIDODO app download center",
    tsAppsNote: "KAMF v1.0.7 · PRO v1.0.7 · Showcase v1.0.6 — APK install or open in the browser (PWA)",
    tsNote:
      "Sign-in for the CS and BPO consoles opens in the same screen as soon as their backends (<code>api.aidodo.kr/v1/cs-suite</code> · <code>/v1/bpo-suite</code>) are deployed. While a backend does not answer, the console only shows that state at the top.",
    flowKicker: "Testbed · 3 steps",
    flowH: "Three steps — configure, run, take it away",
    flowLead:
      "The tenant you create in step 1 opens only with its tenant key. It is never mixed with another company's setup and is deleted after 24 hours. Prices are trade secrets, so they are never written to our database.",
    step1Title: "Company setup & preset",
    step1Sub: "Company · approvals · price list",
    step2Title: "Live AI run",
    step2Sub: "Quote/plan/approval or call batch",
    step3Title: "Integration & package",
    step3Sub: "Webhook test · ZIP",
    p1H: "Step 1 · Company setup and preset",
    p1Hint: "Start from a preset and change it to your values. The price list is used only for this test and is included only in the package you download.",
    p1Preset: "Preset",
    p1PresetBadge: "2 reference · 2 demo",
    p1PresetNote: "Choosing a preset fills the fields below. You can run it as-is, or change just the company name and prices.",
    p1Company: "Company",
    fCompany: "Company name",
    fIndustry: "Industry",
    fDept: "Department",
    fEmail: "Contact email",
    optional: "optional",
    fCurrency: "Currency",
    p1Approval: "Approval line · PPR rules",
    fFirst: "First approver",
    fFinal: "Final approver",
    fThreshold: "Approval threshold (at or above → final approval)",
    fDiscountLimit: "Discount limit (%)",
    fPprBasis: "PPR basis (one line)",
    fPprRules: "Final-approval triggers (comma separated)",
    p1Products: "Products & prices",
    thCode: "Code",
    thName: "Product",
    thUnit: "Unit",
    thQty: "Qty",
    thPrice: "Unit price",
    thAmount: "Amount",
    thDelete: "Delete",
    addRow: "+ Add row",
    productNote: "Up to 12 rows · amount = qty × unit price.",
    p1Adapter: "Groupware adapter",
    modeMock: "Pilot mode — checked inside the lab only",
    modeExternal: "External webhook — test a real endpoint",
    fGroupware: "Groupware name",
    fEndpoint: "Webhook endpoint (HTTPS)",
    endpointHelp: "Step 3 sends a ping and sample payload to verify the real connection. Internal network and metadata address ranges are blocked.",
    btnCreate: "Create tenant",
    createNote: "An anonymous tenant is created; the key is shown once.",
    btnCopyKey: "Copy key",
    tenantNote:
      "<strong>The key is shown only now.</strong> Your browser keeps it, so a refresh continues the same tenant — but if you lose it, you must create a new tenant. It is deleted after 24 hours.",
    btnNext2: "Step 2 · run the test",
    p2H: "Step 2 · Live AI run",
    p2Hint: "Runs with your tenant configuration. Outputs are drafts — nothing is sent or charged.",
    p2Solution: "Solution to run",
    p2SalesInput: "5-axis sales input",
    fDeal: "Deal name",
    fBuyer: "Customer",
    fDiscount: "Discount (%)",
    fTerm: "Term (months)",
    fMarket: "Market",
    p2CcInput: "Call campaign input",
    fCampaign: "Campaign name",
    fPurpose: "Purpose",
    fTargets: "Targets (1–60)",
    fAgents: "Agents (1–12)",
    fTone: "Tone",
    btnRun: "Run the test",
    btnBack1: "Back to step 1",
    btnNext3: "Step 3 · integration & package",
    p3H: "Step 3 · Groupware integration and delivery package",
    p3Hint: "First confirm that a request actually reaches your groupware; once that passes, download the package with your configuration.",
    p3Adapter: "Adapter contract",
    p3AdapterBadge: "AIDODO → customer",
    p3AdapterNote:
      "Three events (approval.request · quote.published · callcampaign.report) are POSTed. The signature is <code>X-AIDODO-Signature: sha256=HMAC(timestamp.body, secret)</code>; the secret is never stored by the lab.",
    p3Hook: "Connection test",
    p3HookBadge: "Ping · sample payload · response log",
    fHookUrl: "HTTPS endpoint to test",
    hookHelp: "Public HTTPS (443) only. Internal network, loopback and cloud metadata address ranges are blocked by the server.",
    fSample: "Sample to send",
    btnHook: "Run connection test",
    btnHookSave: "Save this URL to the tenant",
    hookGuard: "Security checks",
    hookGuardBadge: "What the server actually verified",
    p3Pkg: "Delivery package",
    p3PkgBadge: "Config included · SHA-256",
    btnZip: "Download ZIP",
    btnJson: "View JSON bundle",
    pkgNote:
      "<strong>It runs as soon as you unzip.</strong> <code>starter/server.js</code> has zero dependencies (Node 20+) and <code>schema.sql</code> includes per-customer data separation (row-level access control). Build-up order is in <code>BUILD_GUIDE.md</code>.",
    p3Krsys: "How this connects to the KRSYS complete package",
    krsysNote:
      "This package is a build-up kit with your configuration. It uses the same engine as the KRSYS production stack (customer portal · PANC · PPR · TRACE), so a formal rollout continues from here.",
    btnBack2: "Back to step 2",
    btnReset: "Start over with a new tenant",
    btnHome: "AX Cloud home",
    secKicker: "Isolation & guard",
    secH: "The lines this lab holds",
    secLead: '"May I put our data in?" comes first. Below is what the server code actually does — not marketing copy.',
    sec1H: "Tenant isolation",
    sec1P: "Each customer gets its own key, stored only as a hash, never in plain text. Any other key is refused for read, run and package download. Price lists live in server memory only and are deleted automatically after 24 hours.",
    sec2H: "SSRF blocked",
    sec2P: "The webhook test calls public HTTPS (443) addresses only. Internal network, loopback and cloud metadata address ranges are blocked; the connection is pinned to the address verified by DNS so it cannot be redirected to an internal one, and every redirect is re-validated.",
    sec3H: "Minimum personal data",
    sec3P: "The call-center test never receives a real list. Names and phones are masked fictional values (Kim M.○ / 010-****-1234) from the start, and the report keeps no originals.",
    sec4H: "No sending, no billing",
    sec4P: "The lab only drafts quotes, plans, approval documents and reports. It sends no mail, SMS or calls and takes no payment; real work runs inside your approval line after a formal rollout.",
    inqKicker: "Next step",
    inqH: "Bring the result and talk about a formal rollout",
    inqLead:
      "Send us the downloaded package and the run (tenant ID, run number) and we continue with the same configuration: on-prem build, groupware integration and operations handover. The consultation is free; scope is fixed after review.",
    footOps:
      'Operations lead <b>Cha Subin</b> — Head of AX Diagnostics & Cloud · <a href="https://panc.krsys.net/c/cmxof678i00azds6zze3tceve" target="_blank" rel="noopener">PANC card ↗</a>',
    footNote:
      "AIDODO AI Lab runs on the same infrastructure as KRSYS Inc.'s enterprise AI cloud (KR OFFICE · PANC · KAMF · TRACE · AI DODO). Test data is deleted after 24 hours; nothing is sent or charged.",
    linkHome: "AX Cloud home",
    linkPortal: "Customer portal",
    linkAccount: "Unified account",
    linkTerms: "Terms",
    linkPrivacy: "Privacy",
    bizName: "KRSYS Inc. · CEO Youngdo Lee",
    bizReg: "Business registration 214-87-82859 · Mail-order sales 2014-Gyeonggi-Gwangmyeong-0064",
    bizAddr: "47-70, Hanbora 2-ro, Giheung-gu, Yongin-si, Gyeonggi-do 17082, Republic of Korea",
  };

  var i18nNodes = Array.prototype.slice.call(document.querySelectorAll("[data-i18n]"));
  var KO = {};
  i18nNodes.forEach(function (el) {
    KO[el.getAttribute("data-i18n")] = el.innerHTML;
  });
  var lang = "ko";

  var L = {
    apiFailHelp: { ko: "API에 연결하지 못했습니다. 잠시 후 다시 시도해 주세요.", en: "Could not reach the API. Please try again shortly." },
    needCompany: { ko: "회사명을 입력해 주세요.", en: "Enter a company name." },
    needProducts: { ko: "상품을 한 줄 이상 입력해 주세요.", en: "Add at least one product." },
    needEndpoint: { ko: "HTTPS 엔드포인트 주소를 입력해 주세요.", en: "Enter an HTTPS endpoint URL." },
    creating: { ko: "테넌트 만드는 중…", en: "Creating tenant…" },
    created: { ko: "테넌트가 만들어졌습니다. 키를 복사해 두세요.", en: "Tenant created. Copy the key now." },
    running: { ko: "실증 실행 중…", en: "Running…" },
    runDone: { ko: "실행 완료", en: "Run complete" },
    hookRunning: { ko: "연결 테스트 중…", en: "Testing connection…" },
    hookSaved: { ko: "테넌트에 저장했습니다. 아래에서 다시 테스트해 보세요.", en: "Saved to the tenant. Test again below." },
    pkgLoading: { ko: "패키지 만드는 중…", en: "Building package…" },
    pkgFail: { ko: "패키지를 만들지 못했습니다.", en: "Could not build the package." },
    pkgDone: { ko: "다운로드를 시작했습니다.", en: "Download started." },
    resetDone: { ko: "초기화했습니다. 새 테넌트로 시작하세요.", en: "Reset. Start with a new tenant." },
    copied: { ko: "키를 복사했습니다.", en: "Key copied." },
    copyFail: { ko: "복사하지 못했습니다. 키를 직접 선택해 복사해 주세요.", en: "Copy failed — select the key and copy it manually." },
    demoTag: { ko: "고객 실증", en: "Customer demo" },
    refTag: { ko: "자사 기준", en: "KRSYS reference" },
    pick: { ko: "이 솔루션으로 실증", en: "Test this solution" },
    inputs: { ko: "입력", en: "Inputs" },
    outputs: { ko: "산출물", en: "Outputs" },
    noKey: { ko: "테넌트 키가 없습니다. 1단계에서 다시 만들어 주세요.", en: "No tenant key. Please create a tenant in step 1." },
    choosePreset: { ko: "프리셋을 불러왔습니다. 회사명·단가를 확인하세요.", en: "Preset loaded. Check the company name and prices." },
    expired: { ko: "테넌트가 만료되었습니다(24시간). 새로 만들어 주세요.", en: "The tenant expired (24h). Please create a new one." },
    locked: { ko: "먼저 1단계에서 테넌트를 만들어 주세요.", en: "Create a tenant in step 1 first." },
    docsKorean: { ko: "생성 문서는 한국어로 작성됩니다.", en: "Generated documents are in Korean." },
    expiredAt: { ko: "만료", en: "expires" },
    rowCount: { ko: "줄", en: " rows" },
    events: { ko: "이벤트", en: "events" },
    approvalLine: { ko: "결재선", en: "Approval line" },
    mode: { ko: "모드", en: "Mode" },
    groupware: { ko: "그룹웨어", en: "Groupware" },
    endpoint: { ko: "엔드포인트", en: "Endpoint" },
    notSet: { ko: "미설정 — 아래 연결 테스트에서 입력", en: "Not set — enter it below" },
    pkgHint: { ko: "패키지 파일 목록", en: "Package files" },
    hookPassed: { ko: "통과", en: "passed" },
    hookBlocked: { ko: "차단", en: "blocked" },
    statusOk: { ko: "연결됨", en: "Connected" },
    statusFail: { ko: "연결 실패", en: "Unreachable" },
    statusChecking: { ko: "확인 중…", en: "Checking…" },
    webhookNote: { ko: "실증관은 테스트 요청에 서명을 넣지 않습니다(비밀값을 받지 않음). 운영 연동 시 서버 환경변수로 HMAC 서명을 붙입니다.", en: "The lab does not sign test requests (it never receives the secret). In production the server signs with an HMAC secret." },
    output: { ko: "출력", en: "Output" },
    lockFinal: { ko: "최종 결재", en: "Final approval" },
    firstOnly: { ko: "1차 승인", en: "First approval" },
    agentsN: { ko: "상담원", en: "agents" },
    callsN: { ko: "콜", en: "calls" },
  };

  function t(key) {
    var row = L[key];
    if (!row) return key;
    return row[lang] || row.ko;
  }
  var LB = {
    fit: ["적합도", "Fit"],
    supply: ["공급가액", "Supply"],
    discount: ["할인", "Discount"],
    total: ["합계", "Total"],
    margin: ["이익률", "Margin"],
    route: ["결재선", "Route"],
    conv: ["전환율", "Conversion"],
    confirmed: ["신청", "Confirmed"],
    retry: ["재통화", "Retry"],
    declined: ["거절", "Declined"],
    efficiency: ["병렬 효율", "Parallel gain"],
    wall: ["실제 소요", "Wall time"],
    violations: ["준수 위반", "Violations"],
    targets: ["대상", "Targets"],
    talk: ["합산 통화", "Talk total"],
    masked: ["마스킹", "Masked"],
  };
  function lb(key) {
    var row = LB[key] || [key, key];
    return lang === "en" ? row[1] : row[0];
  }

  /* ───────────────────────── helpers ───────────────────────── */
  function $(id) {
    return document.getElementById(id);
  }
  function esc(value) {
    return String(value === undefined || value === null ? "" : value)
      .replace(/&/g, "&amp;")
      .replace(/</g, "&lt;")
      .replace(/>/g, "&gt;")
      .replace(/"/g, "&quot;")
      .replace(/'/g, "&#39;");
  }
  function nf(n) {
    var v = Number(n);
    if (!isFinite(v)) return "0";
    return v.toLocaleString(lang === "en" ? "en-US" : "ko-KR");
  }
  function money(n, cur) {
    if (cur === "USD") return "USD " + nf(Math.round(Number(n) || 0));
    return nf(Math.round(Number(n) || 0)) + (lang === "en" ? " KRW" : "원");
  }
  function showMsg(el, text, kind) {
    if (!el) return;
    el.textContent = text || "";
    el.className = "lab-msg" + (text ? " show " + (kind || "info") : "");
  }
  function setBusy(btn, busy, busyText) {
    if (!btn) return;
    if (busy) {
      btn.dataset.label = btn.innerHTML;
      btn.disabled = true;
      btn.innerHTML = '<span class="lab-spin"></span> ' + esc(busyText || "");
    } else {
      btn.disabled = false;
      if (btn.dataset.label) btn.innerHTML = btn.dataset.label;
    }
  }
  function toNum(v) {
    var n = Number(String(v === undefined || v === null ? "" : v).replace(/,/g, ""));
    return isFinite(n) ? n : 0;
  }
  function seconds(n) {
    var s = Math.round(Number(n) || 0);
    var m = Math.floor(s / 60);
    return m > 0 ? m + (lang === "en" ? "m " : "분 ") + (s % 60) + (lang === "en" ? "s" : "초") : s + (lang === "en" ? "s" : "초");
  }

  /* ───────────────────────── state ───────────────────────── */
  var state = {
    step: 1,
    presetId: null,
    presetCostRatio: null,
    solution: "sales-orchestration",
    tenant: null,
    tenantKey: null,
    run: null,
    catalog: null,
    activeTab: null,
    hookLog: null,
    pkgFiles: null,
    adapterSpec: null,
    pkgLoaded: false,
  };
  var products = [];

  function save() {
    try {
      sessionStorage.setItem(
        STORE_KEY,
        JSON.stringify({
          step: state.step,
          presetId: state.presetId,
          presetCostRatio: state.presetCostRatio,
          solution: state.solution,
          tenant: state.tenant,
          tenantKey: state.tenantKey,
          run: state.run,
        })
      );
    } catch (e) {}
  }
  function restore() {
    try {
      var raw = sessionStorage.getItem(STORE_KEY);
      if (!raw) return;
      var saved = JSON.parse(raw);
      if (!saved || typeof saved !== "object") return;
      state.step = saved.step === 2 || saved.step === 3 ? saved.step : 1;
      state.presetId = saved.presetId || null;
      state.presetCostRatio = saved.presetCostRatio || null;
      state.solution = saved.solution || state.solution;
      state.tenant = saved.tenant || null;
      state.tenantKey = saved.tenantKey || null;
      state.run = saved.run || null;
    } catch (e) {}
  }

  /* ───────────────────────── API ───────────────────────── */
  function apiFetch(path, opts) {
    opts = opts || {};
    var headers = { Accept: "application/json" };
    if (opts.body) headers["Content-Type"] = "application/json";
    if (state.tenantKey && opts.key !== false) headers["X-Lab-Tenant-Key"] = state.tenantKey;
    return fetch(API + path, {
      method: opts.method || "GET",
      headers: headers,
      body: opts.body ? JSON.stringify(opts.body) : undefined,
      mode: "cors",
      credentials: "omit",
    }).then(function (res) {
      var type = res.headers.get("content-type") || "";
      if (type.indexOf("json") >= 0) {
        return res.json().then(function (data) {
          return { status: res.status, ok: res.ok, data: data, headers: res.headers };
        });
      }
      return { status: res.status, ok: res.ok, data: null, headers: res.headers, raw: res };
    });
  }
  function apiError(res, fallback) {
    if (res && res.data && res.data.message) return res.data.message;
    if (res && res.data && res.data.error) return res.data.error;
    return fallback || t("apiFailHelp");
  }
  function fieldErrors(errors) {
    if (!errors) return "";
    return Object.keys(errors)
      .map(function (k) {
        return k + ": " + errors[k];
      })
      .join(" / ");
  }

  /* ───────────────────────── markdown ───────────────────────── */
  function inline(text) {
    return text.replace(/\*\*([^*]+)\*\*/g, "<strong>$1</strong>").replace(/`([^`]+)`/g, "<code>$1</code>");
  }
  function mdToHtml(md) {
    var lines = esc(md).split(/\r?\n/);
    var out = [];
    var para = [];
    var i = 0;
    function flushPara() {
      if (para.length) {
        out.push("<p>" + inline(para.join(" ")) + "</p>");
        para = [];
      }
    }
    while (i < lines.length) {
      var line = lines[i];
      var trimmed = line.trim();

      if (/^```/.test(trimmed)) {
        flushPara();
        var code = [];
        i += 1;
        while (i < lines.length && !/^```/.test(lines[i].trim())) {
          code.push(lines[i]);
          i += 1;
        }
        i += 1;
        out.push("<pre>" + code.join("\n") + "</pre>");
        continue;
      }
      if (!trimmed) {
        flushPara();
        i += 1;
        continue;
      }
      var h = trimmed.match(/^(#{1,3})\s+(.*)$/);
      if (h) {
        flushPara();
        var lvl = h[1].length;
        out.push("<h" + lvl + ">" + inline(h[2]) + "</h" + lvl + ">");
        i += 1;
        continue;
      }
      if (/^>\s?/.test(trimmed)) {
        flushPara();
        out.push("<blockquote>" + inline(trimmed.replace(/^>\s?/, "")) + "</blockquote>");
        i += 1;
        continue;
      }
      if (trimmed.indexOf("|") === 0 && lines[i + 1] && /^\|[\s:|-]+\|$/.test(lines[i + 1].trim())) {
        flushPara();
        var head = trimmed.split("|").slice(1, -1).map(function (c) { return c.trim(); });
        i += 2;
        var rows = [];
        while (i < lines.length && lines[i].trim().indexOf("|") === 0) {
          rows.push(lines[i].trim().split("|").slice(1, -1).map(function (c) { return c.trim(); }));
          i += 1;
        }
        var html = "<table><thead><tr>" + head.map(function (c) { return "<th>" + inline(c) + "</th>"; }).join("") + "</tr></thead><tbody>";
        rows.forEach(function (r) {
          html += "<tr>" + r.map(function (c) { return "<td>" + inline(c) + "</td>"; }).join("") + "</tr>";
        });
        html += "</tbody></table>";
        out.push(html);
        continue;
      }
      if (/^[-*]\s+/.test(trimmed)) {
        flushPara();
        var items = [];
        while (i < lines.length && /^[-*]\s+/.test(lines[i].trim())) {
          items.push(lines[i].trim().replace(/^[-*]\s+/, ""));
          i += 1;
        }
        out.push("<ul>" + items.map(function (it) { return "<li>" + inline(it) + "</li>"; }).join("") + "</ul>");
        continue;
      }
      if (/^\d+\.\s+/.test(trimmed)) {
        flushPara();
        var nums = [];
        while (i < lines.length && /^\d+\.\s+/.test(lines[i].trim())) {
          nums.push(lines[i].trim().replace(/^\d+\.\s+/, ""));
          i += 1;
        }
        out.push("<ol>" + nums.map(function (it) { return "<li>" + inline(it) + "</li>"; }).join("") + "</ol>");
        continue;
      }
      para.push(trimmed);
      i += 1;
    }
    flushPara();
    return out.join("");
  }
  function docView(artifact) {
    if (!artifact) return "";
    if (artifact.markdown) return '<div class="doc-view">' + mdToHtml(artifact.markdown) + "</div>";
    return '<div class="doc-view"><p>' + esc(artifact.title || "") + "</p></div>";
  }

  /* ───────────────────────── catalog ───────────────────────── */
  var FALLBACK_SOLUTIONS = [
    {
      id: "sales-orchestration",
      name: "AI 영업·견적 자동화 (5단계)",
      short: "영업 5축",
      tagline: "기획 → 견적 → PPR 승인 → 접점 → 수주·지원",
      desc: "회사 상품·단가표와 결재선을 넣으면 견적서·사업계획서·내부결재서를 실제로 만듭니다.",
      inputs: ["회사·업종·부서", "상품·단가표", "결재선·PPR", "고객사·규모·할인"],
      outputs: ["견적서", "사업계획서", "내부결재서", "실행 타임라인"],
      artifact_keys: ["timeline", "quote", "business_plan", "approval_doc"],
    },
    {
      id: "callcenter-parallel",
      name: "AI 콜센터 병렬·스크립트 에이전트",
      short: "콜센터 병렬",
      tagline: "상담원 N명 병렬 + 스크립트 분기 + 취합 리포트",
      desc: "상담원 에이전트를 병렬로 돌려 결과코드·준수 점검을 묶은 취합 리포트를 만듭니다.",
      inputs: ["캠페인·목적", "대상 건수", "상담원 수", "발신 시간대"],
      outputs: ["상담원 배치", "병렬 실행 로그", "스크립트 분기", "취합 리포트"],
      artifact_keys: ["roster", "parallel", "script_tree", "aggregation"],
    },
  ];
  function solutions() {
    var list = (state.catalog && state.catalog.solutions) || FALLBACK_SOLUTIONS;
    // 고객 화면 표기 정리: 카탈로그 API의 해요체 용어(오케스트레이션)를 쉬운 말로 바꿔 보여 준다.
    return (list || []).map(function (s) {
      if (!s || typeof s !== "object") return s;
      var o = Object.assign({}, s);
      ["name", "short", "tagline", "desc"].forEach(function (k) {
        if (typeof o[k] === "string") o[k] = o[k].replace(/오케스트레이션/g, "자동화");
      });
      return o;
    });
  }
  function solutionOf(id) {
    var list = solutions();
    for (var i = 0; i < list.length; i += 1) if (list[i].id === id) return list[i];
    return list[0];
  }

  function solutionCardHtml(s, selected) {
    var inputs = (s.inputs || []).map(function (x) { return "<li>" + esc(x) + "</li>"; }).join("");
    var outputs = (s.outputs || []).map(function (x) { return "<li>" + esc(x) + "</li>"; }).join("");
    return (
      '<article class="lab-solution">' +
      '<span class="tag">' + esc(s.short || "") + "</span>" +
      "<h3>" + esc(s.name) + "</h3>" +
      "<p>" + esc(s.desc || s.tagline || "") + "</p>" +
      "<dl><dt>" + t("inputs") + "</dt><dd><ul>" + inputs + "</ul></dd><dt>" + t("outputs") + "</dt><dd><ul>" + outputs + "</ul></dd></dl>" +
      '<div class="pick"><button class="btn ' + (selected ? "btn-primary" : "btn-ghost-dark") + ' btn-sm" type="button" data-pick="' + esc(s.id) + '">' +
      esc(selected ? (lang === "en" ? "Selected" : "선택됨") : t("pick")) +
      "</button></div>" +
      "</article>"
    );
  }

  function renderSolutionCards() {
    var host = $("solutionCards");
    if (!host) return;
    host.innerHTML = solutions()
      .map(function (s) {
        return solutionCardHtml(s, state.solution === s.id);
      })
      .join("");
  }

  function renderSolutionPicker() {
    var host = $("solutionPicker");
    if (!host) return;
    host.innerHTML = solutions()
      .map(function (s) {
        return solutionCardHtml(s, state.solution === s.id);
      })
      .join("");
  }

  function renderPresets() {
    var host = $("presetChips");
    if (!host) return;
    var list = (state.catalog && state.catalog.presets) || [];
    if (!list.length) {
      host.innerHTML = '<span class="lab-note">' + esc(t("apiFailHelp")) + "</span>";
      return;
    }
    host.innerHTML = list
      .map(function (p) {
        return (
          '<button class="lab-chip" type="button" data-preset="' +
          esc(p.id) +
          '" aria-pressed="' +
          (state.presetId === p.id ? "true" : "false") +
          '" title="' +
          esc(p.note || "") +
          '">' +
          esc(p.label) +
          (p.kind === "reference" ? " · KRSYS" : "") +
          "</button>"
        );
      })
      .join("");
  }

  function presetById(id) {
    var list = (state.catalog && state.catalog.presets) || [];
    for (var i = 0; i < list.length; i += 1) if (list[i].id === id) return list[i];
    return null;
  }

  function applyPreset(preset) {
    if (!preset || !preset.config) return;
    var c = preset.config;
    state.presetId = preset.id;
    state.presetCostRatio = typeof c.cost_ratio === "number" ? c.cost_ratio : null;
    var set = function (id, v) {
      var el = $(id);
      if (el && v !== undefined && v !== null) el.value = v;
    };
    set("f_company", c.company_name);
    set("f_industry", c.industry);
    set("f_department", c.department);
    set("f_email", c.contact_email || "");
    set("f_currency", c.currency || "KRW");
    if (c.approval) {
      set("f_first", c.approval.first_approver);
      set("f_final", c.approval.final_approver);
      set("f_threshold", c.approval.threshold_amount);
      set("f_discount_limit", c.approval.discount_limit_pct);
      set("f_ppr_basis", c.approval.ppr_basis);
      set("f_ppr_rules", (c.approval.ppr_rules || []).join(", "));
    }
    if (c.adapter) {
      set("f_groupware", c.adapter.groupware);
      set("f_endpoint", c.adapter.endpoint || "");
      var radios = document.getElementsByName("adapterMode");
      for (var i = 0; i < radios.length; i += 1) radios[i].checked = radios[i].value === (c.adapter.mode || "mock");
      syncAdapterMode();
    }
    products = (c.products || []).map(function (p) {
      return { code: p.code || "", name: p.name || "", unit: p.unit || "식", qty: p.qty || 1, unit_price: p.unit_price || 0 };
    });
    if (!products.length) products = [{ code: "", name: "", unit: "식", qty: 1, unit_price: 0 }];
    renderProducts();
    if (preset.solution) setSolution(preset.solution, true);
    renderPresets();
    showMsg($("createMsg"), t("choosePreset"), "info");
    save();
  }

  /* ───────────────────────── products ───────────────────────── */
  function renderProducts() {
    var tbody = $("productRows");
    if (!tbody) return;
    var cur = ($("f_currency") && $("f_currency").value) || "KRW";
    tbody.innerHTML = products
      .map(function (p, idx) {
        var amount = toNum(p.qty) * toNum(p.unit_price);
        return (
          "<tr data-idx=\"" + idx + "\">" +
          '<td><input type="text" data-k="code" maxlength="24" value="' + esc(p.code) + '" aria-label="' + esc(lang === "en" ? "Code" : "코드") + '"></td>' +
          '<td><input type="text" data-k="name" maxlength="80" value="' + esc(p.name) + '" aria-label="' + esc(lang === "en" ? "Product" : "상품명") + '"></td>' +
          '<td><input type="text" data-k="unit" maxlength="12" value="' + esc(p.unit) + '" aria-label="' + esc(lang === "en" ? "Unit" : "단위") + '"></td>' +
          '<td><input type="number" data-k="qty" min="0" step="1" value="' + esc(p.qty) + '" aria-label="' + esc(lang === "en" ? "Qty" : "수량") + '"></td>' +
          '<td><input type="number" data-k="unit_price" min="0" step="100" value="' + esc(p.unit_price) + '" aria-label="' + esc(lang === "en" ? "Unit price" : "단가") + '"></td>' +
          '<td class="num">' + esc(money(amount, cur)) + "</td>" +
          '<td><button class="lab-rowdel" type="button" data-del="' + idx + '" aria-label="' + esc(lang === "en" ? "Delete" : "삭제") + '">✕</button></td>' +
          "</tr>"
        );
      })
      .join("");
    var count = $("productCount");
    if (count) count.textContent = products.length + t("rowCount");
  }

  function updateProductAmount(idx) {
    var row = document.querySelector('#productRows tr[data-idx="' + idx + '"]');
    if (!row) return;
    var p = products[idx] || {};
    var cell = row.querySelector("td.num");
    if (cell) cell.textContent = money(toNum(p.qty) * toNum(p.unit_price), ($("f_currency") && $("f_currency").value) || "KRW");
  }

  function readProducts() {
    return products
      .map(function (p) {
        return {
          code: String(p.code || "").trim(),
          name: String(p.name || "").trim(),
          unit: String(p.unit || "식").trim() || "식",
          qty: toNum(p.qty),
          unit_price: toNum(p.unit_price),
        };
      })
      .filter(function (p) {
        return p.name;
      });
  }

  /* ───────────────────────── tenant ───────────────────────── */
  function adapterMode() {
    var radios = document.getElementsByName("adapterMode");
    for (var i = 0; i < radios.length; i += 1) if (radios[i].checked) return radios[i].value;
    return "mock";
  }
  function syncAdapterMode() {
    var field = $("endpointField");
    if (!field) return;
    field.hidden = adapterMode() !== "external_webhook";
  }

  function tenantPayload() {
    var cur = ($("f_currency") && $("f_currency").value) || "KRW";
    var payload = {
      company_name: ($("f_company") && $("f_company").value) || "",
      industry: ($("f_industry") && $("f_industry").value) || "",
      department: ($("f_department") && $("f_department").value) || "",
      contact_email: ($("f_email") && $("f_email").value) || "",
      currency: cur,
      approval: {
        first_approver: ($("f_first") && $("f_first").value) || "",
        final_approver: ($("f_final") && $("f_final").value) || "",
        threshold_amount: toNum($("f_threshold") && $("f_threshold").value),
        discount_limit_pct: toNum($("f_discount_limit") && $("f_discount_limit").value),
        ppr_basis: ($("f_ppr_basis") && $("f_ppr_basis").value) || "",
        ppr_rules: (($("f_ppr_rules") && $("f_ppr_rules").value) || "")
          .split(",")
          .map(function (x) { return x.trim(); })
          .filter(Boolean),
      },
      products: readProducts(),
      adapter: {
        mode: adapterMode(),
        groupware: ($("f_groupware") && $("f_groupware").value) || "",
        endpoint: ($("f_endpoint") && $("f_endpoint").value) || null,
      },
    };
    if (state.presetId) payload.preset_id = state.presetId;
    if (state.presetCostRatio !== null) payload.cost_ratio = state.presetCostRatio;
    return payload;
  }

  function updateTenantCard() {
    var card = $("tenantCard");
    if (!card || !state.tenant) return;
    card.classList.remove("hidden");
    var idEl = $("tenantId");
    if (idEl) idEl.textContent = state.tenant.id;
    var kindEl = $("tenantKind");
    if (kindEl) {
      kindEl.textContent = state.tenant.kind === "reference" ? t("refTag") : t("demoTag");
      kindEl.className = "lab-pill " + (state.tenant.kind === "reference" ? "ref" : "demo");
    }
    var exp = $("tenantExpiry");
    if (exp && state.tenant.expires_at) {
      var d = new Date(state.tenant.expires_at);
      exp.textContent = t("expiredAt") + ": " + (isFinite(d.getTime()) ? d.toLocaleString(lang === "en" ? "en-US" : "ko-KR") : state.tenant.expires_at);
    }
    var keyEl = $("tenantKey");
    if (keyEl) keyEl.textContent = state.tenantKey || "—";
  }

  function createTenant() {
    var btn = $("createTenant");
    var msg = $("createMsg");
    var payload = tenantPayload();
    if (!payload.company_name.replace(/○/g, "").trim()) {
      showMsg(msg, t("needCompany"), "err");
      var c = $("f_company");
      if (c) c.focus();
      return;
    }
    if (!payload.products.length) {
      showMsg(msg, t("needProducts"), "err");
      return;
    }
    setBusy(btn, true, t("creating"));
    showMsg(msg, t("creating"), "info");
    apiFetch("/v1/lab/tenants", { method: "POST", body: payload, key: false })
      .then(function (res) {
        setBusy(btn, false);
        if (!res.ok) {
          var detail = res.data && res.data.fields ? fieldErrors(res.data.fields) : apiError(res);
          showMsg(msg, "✕ " + detail, "err");
          return;
        }
        state.tenant = res.data.tenant;
        state.tenantKey = res.data.tenant_key;
        state.run = null;
        state.activeTab = null;
        if (res.data.tenant && res.data.tenant.config && res.data.tenant.config.solution_default) {
          setSolution(res.data.tenant.config.solution_default, true);
        }
        updateTenantCard();
        showMsg(msg, "✓ " + t("created"), "ok");
        save();
        var card = $("tenantCard");
        if (card && card.scrollIntoView) card.scrollIntoView({ behavior: "smooth", block: "center" });
      })
      .catch(function () {
        setBusy(btn, false);
        showMsg(msg, "✕ " + t("apiFailHelp"), "err");
      });
  }

  function copyKey() {
    var msg = $("createMsg");
    var value = state.tenantKey || "";
    if (!value) return;
    var done = function () {
      showMsg(msg, "✓ " + t("copied"), "ok");
    };
    var fail = function () {
      var el = $("tenantKey");
      if (el && window.getSelection && document.createRange) {
        var range = document.createRange();
        range.selectNodeContents(el);
        var sel = window.getSelection();
        sel.removeAllRanges();
        sel.addRange(range);
      }
      showMsg(msg, t("copyFail"), "err");
    };
    if (navigator.clipboard && navigator.clipboard.writeText) {
      navigator.clipboard.writeText(value).then(done).catch(fail);
    } else {
      fail();
    }
  }

  /* ───────────────────────── solution & run ───────────────────────── */
  function setSolution(id, silent) {
    if (!id) return;
    state.solution = id;
    renderSolutionCards();
    renderSolutionPicker();
    var sales = $("salesOptions");
    var cc = $("ccOptions");
    if (sales) sales.classList.toggle("hidden", id !== "sales-orchestration");
    if (cc) cc.classList.toggle("hidden", id !== "callcenter-parallel");
    if (!silent) save();
  }

  function runOptions() {
    if (state.solution === "callcenter-parallel") {
      return {
        campaign: ($("f_campaign") && $("f_campaign").value) || "",
        purpose: ($("f_purpose") && $("f_purpose").value) || "retention",
        targets: toNum($("f_targets") && $("f_targets").value),
        agents: toNum($("f_agents") && $("f_agents").value),
        tone: ($("f_tone") && $("f_tone").value) || "polite",
      };
    }
    return {
      deal_name: ($("f_deal") && $("f_deal").value) || "",
      buyer: ($("f_buyer") && $("f_buyer").value) || "",
      discount_pct: toNum($("f_discount") && $("f_discount").value),
      term_months: toNum($("f_term") && $("f_term").value),
      market: ($("f_market") && $("f_market").value) || "KR",
    };
  }

  function runTest() {
    var btn = $("runBtn");
    var msg = $("runMsg");
    if (!state.tenant || !state.tenantKey) {
      showMsg(msg, t("locked"), "err");
      return;
    }
    setBusy(btn, true, t("running"));
    showMsg(msg, t("running"), "info");
    apiFetch("/v1/lab/run", {
      method: "POST",
      body: { tenant_id: state.tenant.id, solution_id: state.solution, options: runOptions() },
    })
      .then(function (res) {
        setBusy(btn, false);
        if (!res.ok) {
          if (res.status === 401 || res.status === 404) {
            showMsg(msg, "✕ " + t("expired"), "err");
            return;
          }
          var detail = res.data && res.data.fields ? fieldErrors(res.data.fields) : apiError(res);
          showMsg(msg, "✕ " + detail, "err");
          return;
        }
        state.run = res.data.run;
        var keys = state.run.artifacts || {};
        var preferred = state.solution === "callcenter-parallel" ? "aggregation" : "quote";
        state.activeTab = keys[preferred] ? preferred : Object.keys(keys)[0] || null;
        renderRun();
        showMsg(msg, "✓ " + t("runDone") + " · " + state.run.run_id, "ok");
        save();
        var next = $("step2NextRow");
        if (next) next.classList.remove("hidden");
        if (msg && msg.scrollIntoView) msg.scrollIntoView({ behavior: "smooth", block: "center" });
      })
      .catch(function () {
        setBusy(btn, false);
        showMsg(msg, "✕ " + t("apiFailHelp"), "err");
      });
  }

  function metricHtml(label, value, warn) {
    return '<div class="lab-metric' + (warn ? " warn" : "") + '">' + esc(label) + "<b>" + esc(value) + "</b></div>";
  }

  function renderMetrics() {
    var host = $("runMetrics");
    if (!host || !state.run) return;
    var r = state.run;
    var m = r.metrics || {};
    var html = "";
    if (r.solution === "sales-orchestration") {
      var cur = (r.artifacts && r.artifacts.quote && r.artifacts.quote.data && r.artifacts.quote.data.currency) || "KRW";
      var owner = m.approval_tier === "owner_required";
      html += metricHtml(lb("fit"), nf(m.fit_score) + "/100");
      html += metricHtml(lb("supply"), money(m.supply, cur));
      html += metricHtml(lb("discount"), money(m.discount, cur) + " (" + nf(m.discount_pct) + "%)");
      html += metricHtml(lb("total"), money(m.total, cur));
      html += metricHtml(lb("margin"), Math.round((m.margin_rate || 0) * 100) + "%");
      html += metricHtml(lb("route"), owner ? t("lockFinal") + " → " + (r.approval ? r.approval.final_approver : "") : t("firstOnly"), owner);
    } else {
      html += metricHtml(lb("conv"), nf(m.conversion_rate) + "%");
      html += metricHtml(lb("confirmed"), nf(m.confirmed) + " / " + nf(m.targets));
      html += metricHtml(lb("retry"), nf(m.retry));
      html += metricHtml(lb("declined"), nf(m.declined));
      html += metricHtml(lb("efficiency"), nf(m.parallel_efficiency) + "×");
      html += metricHtml(lb("wall"), seconds(m.wall_sec));
      html += metricHtml(lb("violations"), nf(m.compliance_violations), m.compliance_violations > 0);
    }
    host.innerHTML = html;
  }

  function renderTimeline(entries) {
    if (!entries || !entries.length) return "";
    return (
      '<div class="timeline">' +
      entries
        .map(function (e) {
          return (
            '<div class="tl-row" data-status="' + esc(e.status || "done") + '">' +
            '<span class="tl-axis">' + esc(e.axis || e.phase || "") + "</span>" +
            '<span class="tl-out">' + esc(e.output || "") + "</span>" +
            '<span class="tl-ms">' + esc(e.agent || "") + " · " + nf(e.ms) + "ms</span>" +
            "</div>"
          );
        })
        .join("") +
      "</div>"
    );
  }

  function renderRoster(run) {
    var agents = (run.artifacts.roster && run.artifacts.roster.data && run.artifacts.roster.data.agents) || run.agents || [];
    if (!agents.length) return "";
    var rows = agents
      .map(function (a) {
        return (
          "<tr><td>" + esc(a.name) + '</td><td>' + esc(a.role) + "</td><td>" + esc((a.skills || []).join(" · ")) + '</td><td class="num">' +
          nf(a.calls) + "</td><td>" + esc(a.status || "") + "</td></tr>"
        );
      })
      .join("");
    return (
      '<div class="lab-table-wrap"><table class="lab-table"><thead><tr><th>' +
      esc(lang === "en" ? "Agent" : "상담원") + "</th><th>" + esc(lang === "en" ? "Role" : "역할") + "</th><th>" +
      esc(lang === "en" ? "Skills" : "역량") + "</th><th>" + esc(t("callsN")) + "</th><th>" +
      esc(lang === "en" ? "Status" : "상태") + "</th></tr></thead><tbody>" + rows + "</tbody></table></div>"
    );
  }

  function renderParallel(run) {
    var agents = run.agents || [];
    var max = agents.reduce(function (m, a) { return Math.max(m, a.busy_sec || 0); }, 1);
    var bars = agents
      .map(function (a, i) {
        var pct = Math.max(2, Math.round(((a.busy_sec || 0) / max) * 100));
        return (
          '<div class="agent-bar"><span>' + esc(a.name) + '</span><span class="track"><span class="fill' + (i % 2 ? " alt" : "") + '" style="width:' + pct + '%"></span></span><span class="val">' +
          seconds(a.busy_sec) + "</span></div>"
        );
      })
      .join("");
    var calls = (run.calls || []).slice(0, 30);
    var rows = calls
      .map(function (c) {
        return (
          "<tr><td>" + esc(c.call_id) + "</td><td>" + esc(c.agent_name) + "</td><td>" + esc(c.segment) + "</td><td>" +
          esc(c.customer) + " · " + esc(c.phone) + '</td><td class="num">' + nf(c.duration_sec) + "</td><td>" + esc(c.result_label) +
          "</td></tr>"
        );
      })
      .join("");
    var more =
      (run.calls || []).length > calls.length
        ? '<p class="lab-note">' + esc(lang === "en" ? "Showing the first " + calls.length + " of " + run.calls.length + " calls — the full log is in the package." : "전체 " + run.calls.length + "건 중 " + calls.length + "건만 표시합니다. 전체 로그는 패키지에 들어 있습니다.") + "</p>"
        : "";
    return (
      '<div class="agent-bars">' + bars + "</div>" +
      '<div class="lab-metrics">' + metricHtml(lb("talk"), seconds((run.aggregation || {}).total_talk_sec)) +
      metricHtml(lb("wall"), seconds((run.aggregation || {}).wall_sec)) +
      metricHtml(lb("efficiency"), nf((run.aggregation || {}).parallel_efficiency) + "×") + "</div>" +
      '<div class="lab-table-wrap"><table class="lab-table"><thead><tr><th>Call</th><th>' +
      esc(lang === "en" ? "Agent" : "상담원") + "</th><th>" + esc(lang === "en" ? "Segment" : "세그먼트") + "</th><th>" +
      esc(lang === "en" ? "Customer (masked)" : "고객(마스킹)") + "</th><th>" + esc(lang === "en" ? "Talk (s)" : "통화(초)") + "</th><th>" +
      esc(lang === "en" ? "Result" : "결과") + "</th></tr></thead><tbody>" + rows + "</tbody></table></div>" + more
    );
  }

  function renderTree(tree) {
    if (!tree || !tree.nodes) return "";
    return (
      '<div class="tree-grid">' +
      tree.nodes
        .map(function (n) {
          var branches = (n.branches || [])
            .map(function (b) {
              return "<li>" + esc(b.when) + " → <b>" + esc(b.go_to) + "</b></li>";
            })
            .join("");
          return (
            '<div class="tree-node"><b>' + esc(n.label) + "</b>" +
            '<div class="line">' + esc(n.line) + "</div>" +
            (branches ? "<ul>" + branches + "</ul>" : "") +
            '<div class="comp">⚑ ' + esc(n.compliance || "") + "</div></div>"
          );
        })
        .join("") +
      "</div>"
    );
  }

  function tabKeys() {
    var run = state.run;
    if (!run) return [];
    var sol = solutionOf(run.solution);
    var keys = (sol.artifact_keys || []).filter(function (k) {
      return run.artifacts && run.artifacts[k];
    });
    if (!keys.length) keys = Object.keys(run.artifacts || {});
    return keys;
  }

  function renderTabs() {
    var host = $("runTabs");
    if (!host) return;
    var keys = tabKeys();
    if (!state.activeTab || keys.indexOf(state.activeTab) < 0) state.activeTab = keys[0] || null;
    host.innerHTML = keys
      .map(function (k) {
        var title = (state.run.artifacts[k] && state.run.artifacts[k].title) || k;
        return (
          '<button class="lab-tab" type="button" role="tab" data-tab="' + esc(k) + '" aria-selected="' +
          (state.activeTab === k ? "true" : "false") + '">' + esc(title) + "</button>"
        );
      })
      .join("");
  }

  function renderTabBody() {
    var host = $("runBody");
    if (!host || !state.run) return;
    var run = state.run;
    var key = state.activeTab;
    if (key === "timeline") {
      host.innerHTML = renderTimeline(run.timeline);
      return;
    }
    if (key === "roster") {
      host.innerHTML = renderRoster(run);
      return;
    }
    if (key === "parallel") {
      host.innerHTML = renderParallel(run);
      return;
    }
    if (key === "script_tree") {
      host.innerHTML = renderTree(run.artifacts.script_tree && run.artifacts.script_tree.data);
      return;
    }
    host.innerHTML = docView(run.artifacts[key]) + (lang === "en" ? '<p class="lab-note">' + esc(t("docsKorean")) + "</p>" : "");
  }

  function renderRun() {
    if (!state.run) return;
    renderMetrics();
    renderTabs();
    renderTabBody();
    var next = $("step2NextRow");
    if (next) next.classList.remove("hidden");
  }

  /* ───────────────────────── step 3 ───────────────────────── */
  function renderAdapterSummary() {
    var host = $("adapterSummary");
    if (!host) return;
    var cfg = (state.tenant && state.tenant.config) || {};
    var adapter = cfg.adapter || {};
    var approval = cfg.approval || {};
    var mode = adapter.mode || "mock";
    var modeText = mode === "external_webhook" ? "external_webhook" : "mock";
    host.innerHTML =
      '<div class="cell">' + esc(t("mode")) + "<b>" + esc(modeText) + "</b></div>" +
      '<div class="cell">' + esc(t("groupware")) + "<b>" + esc(adapter.groupware || "—") + "</b></div>" +
      '<div class="cell">' + esc(t("endpoint")) + "<b>" + esc(adapter.endpoint || t("notSet")) + "</b></div>" +
      '<div class="cell">' + esc(t("approvalLine")) + "<b>" + esc((approval.first_approver || "—") + " → " + (approval.final_approver || "—")) + "</b></div>" +
      '<div class="cell">' + esc(t("events")) + "<b>" + esc((adapter.events || []).length || 3) + " · approval.request / quote.published / callcampaign.report</b></div>" +
      '<div class="cell">' + esc(lang === "en" ? "Signature" : "서명") + "<b>HMAC-SHA256 · X-AIDODO-Signature</b></div>";
    var hook = $("f_hook_url");
    if (hook && !hook.value && adapter.endpoint) hook.value = adapter.endpoint;
  }

  function loadAdapterSpec() {
    if (!state.tenant) return;
    apiFetch("/v1/lab/adapter-spec?tenant_id=" + encodeURIComponent(state.tenant.id))
      .then(function (res) {
        if (!res.ok || !res.data) return;
        state.adapterSpec = res.data;
        var pre = $("samplePayload");
        if (pre && res.data.samples && res.data.samples.ping) {
          pre.textContent = JSON.stringify(res.data.samples.ping, null, 2);
        }
      })
      .catch(function () {});
  }

  function renderHookLog(result) {
    var log = $("hookLog");
    var checksHost = $("hookChecks");
    var resultHost = $("hookResult");
    if (!log || !checksHost || !resultHost || !result) return;
    state.hookLog = result;
    log.classList.add("show");

    var checks = (result.guard && result.guard.checks) || (result.redirect_guard && result.redirect_guard.checks) || [];
    checksHost.innerHTML = checks
      .map(function (c) {
        return (
          '<div class="hook-check ' + (c.passed ? "ok" : "bad") + '"><span class="mark">' + (c.passed ? "✓" : "✕") + "</span><span>" +
          esc(c.name) + (c.detail ? " — " + esc(c.detail) : "") + "</span></div>"
        );
      })
      .join("");
    if (!checks.length) {
      checksHost.innerHTML = '<div class="hook-check bad"><span class="mark">✕</span><span>' + esc(result.message || "") + "</span></div>";
    }

    var ok = !!result.ok;
    var status = (result.response && result.response.status) || (result.attempts && result.attempts[0] && result.attempts[0].status) || null;
    var rows = [];
    if (status !== null) rows.push([lang === "en" ? "Status" : "응답 코드", String(status)]);
    if (result.response && result.response.elapsed_ms !== undefined) rows.push([lang === "en" ? "Latency" : "응답 시간", result.response.elapsed_ms + "ms"]);
    if (result.guard && result.guard.address) rows.push([lang === "en" ? "Pinned IP" : "고정 접속 IP", result.guard.address]);
    if (result.attempts && result.attempts.length > 1) rows.push([lang === "en" ? "Redirects" : "리다이렉트", String(result.attempts.length - 1)]);
    if (result.response && result.response.headers && result.response.headers["content-type"]) {
      rows.push(["Content-Type", result.response.headers["content-type"]]);
    }
    var body = result.response && result.response.body_preview ? result.response.body_preview : "";
    var attempts = (result.attempts || [])
      .map(function (a) {
        return (a.url || "") + " → " + (a.status === null ? a.error || "-" : a.status) + (a.elapsed_ms !== null && a.elapsed_ms !== undefined ? " (" + a.elapsed_ms + "ms)" : "");
      })
      .join("\n");

    resultHost.innerHTML =
      '<div class="hook-result ' + (ok ? "ok" : "bad") + '">' +
      '<div class="big">' + (ok ? "✓ " : "✕ ") + esc(result.message || "") + "</div>" +
      '<div class="rows">' + rows.map(function (r) { return "<div><span>" + esc(r[0]) + "</span><span>" + esc(r[1]) + "</span></div>"; }).join("") + "</div>" +
      (attempts ? "<pre>" + esc(attempts) + "</pre>" : "") +
      (body ? '<pre aria-label="response body">' + esc(body) + "</pre>" : "") +
      "</div>" +
      '<p class="lab-note">' + esc(t("webhookNote")) + "</p>";
  }

  function runHookTest() {
    var btn = $("hookBtn");
    var msg = $("hookMsg");
    var url = (($("f_hook_url") && $("f_hook_url").value) || "").trim();
    if (!url) {
      showMsg(msg, t("needEndpoint"), "err");
      return;
    }
    var sample = ($("f_sample_type") && $("f_sample_type").value) || "ping";
    setBusy(btn, true, t("hookRunning"));
    showMsg(msg, t("hookRunning"), "info");
    var body = { url: url, sample_type: sample };
    if (state.tenant) body.tenant_id = state.tenant.id;
    apiFetch("/v1/lab/webhook-test", { method: "POST", body: body, key: !!state.tenant })
      .then(function (res) {
        setBusy(btn, false);
        if (!res.data) {
          showMsg(msg, "✕ " + t("apiFailHelp"), "err");
          return;
        }
        renderHookLog(res.data);
        showMsg(msg, (res.data.ok ? "✓ " : "✕ ") + (res.data.message || ""), res.data.ok ? "ok" : "err");
      })
      .catch(function () {
        setBusy(btn, false);
        showMsg(msg, "✕ " + t("apiFailHelp"), "err");
      });
  }

  function saveHookUrl() {
    var msg = $("hookMsg");
    var url = (($("f_hook_url") && $("f_hook_url").value) || "").trim();
    if (!state.tenant || !state.tenantKey) {
      showMsg(msg, t("locked"), "err");
      return;
    }
    if (!url) {
      showMsg(msg, t("needEndpoint"), "err");
      return;
    }
    apiFetch("/v1/lab/tenants/" + encodeURIComponent(state.tenant.id), {
      method: "PATCH",
      body: { adapter: { mode: "external_webhook", endpoint: url } },
    })
      .then(function (res) {
        if (!res.ok) {
          var detail = res.data && res.data.fields ? fieldErrors(res.data.fields) : apiError(res);
          showMsg(msg, "✕ " + detail, "err");
          return;
        }
        if (res.data.tenant) state.tenant = res.data.tenant;
        renderAdapterSummary();
        showMsg(msg, "✓ " + t("hookSaved"), "ok");
        save();
      })
      .catch(function () {
        showMsg(msg, "✕ " + t("apiFailHelp"), "err");
      });
  }

  function pkgNote() {
    var run = state.run;
    return run
      ? (lang === "en" ? "Includes the latest run: " : "최근 실행 포함: ") + run.run_id
      : (lang === "en" ? "Includes your tenant configuration." : "테넌트 설정이 포함됩니다.");
  }

  function renderPkgFiles() {
    var host = $("pkgFiles");
    if (!host) return;
    if (!state.pkgFiles) {
      host.innerHTML = "";
      return;
    }
    host.innerHTML =
      '<p class="lab-note"><b>' + esc(t("pkgHint")) + "</b> · " + state.pkgFiles.length + " · " + esc(pkgNote()) + "</p>" +
      state.pkgFiles
        .map(function (f) {
          return '<div><code>' + esc(f.path) + "</code> · " + nf(f.bytes) + " B</div>";
        })
        .join("");
  }

  function loadPackageList() {
    if (!state.tenant || !state.tenantKey) return;
    var msg = $("pkgMsg");
    showMsg(msg, t("pkgLoading"), "info");
    apiFetch("/v1/lab/export?tenant_id=" + encodeURIComponent(state.tenant.id) + "&format=json")
      .then(function (res) {
        if (!res.ok || !res.data) {
          showMsg(msg, "✕ " + apiError(res, t("pkgFail")), "err");
          return;
        }
        state.pkgFiles = (res.data.manifest && res.data.manifest.files) || [];
        state.pkgLoaded = true;
        renderPkgFiles();
        showMsg(msg, "", "info");
      })
      .catch(function () {
        showMsg(msg, "✕ " + t("pkgFail"), "err");
      });
  }

  function downloadZip() {
    if (!state.tenant || !state.tenantKey) {
      showMsg($("pkgMsg"), t("locked"), "err");
      return;
    }
    var btn = $("pkgZip");
    var msg = $("pkgMsg");
    setBusy(btn, true, t("pkgLoading"));
    fetch(API + "/v1/lab/export?tenant_id=" + encodeURIComponent(state.tenant.id) + "&format=zip", {
      headers: { "X-Lab-Tenant-Key": state.tenantKey },
      mode: "cors",
      credentials: "omit",
    })
      .then(function (res) {
        if (!res.ok) throw new Error("export_failed");
        var cd = res.headers.get("Content-Disposition") || "";
        var m = cd.match(/filename="([^"]+)"/);
        return res.blob().then(function (blob) {
          var a = document.createElement("a");
          var url = URL.createObjectURL(blob);
          a.href = url;
          a.download = (m && m[1]) || "aidodo-lab-package.zip";
          document.body.appendChild(a);
          a.click();
          setTimeout(function () {
            URL.revokeObjectURL(url);
            a.remove();
          }, 1200);
        });
      })
      .then(function () {
        setBusy(btn, false);
        showMsg(msg, "✓ " + t("pkgDone"), "ok");
      })
      .catch(function () {
        setBusy(btn, false);
        showMsg(msg, "✕ " + t("pkgFail"), "err");
      });
  }

  /* ───────────────────────── steps & language ───────────────────────── */
  function showStep(n) {
    if (n > 1 && (!state.tenant || !state.tenantKey)) {
      showMsg($("createMsg"), t("locked"), "err");
      n = 1;
    }
    if (n === 2 && state.run) renderRun();
    if (n === 3) {
      renderAdapterSummary();
      loadAdapterSpec();
      if (!state.pkgLoaded) loadPackageList();
      else renderPkgFiles();
    }
    state.step = n;
    [1, 2, 3].forEach(function (i) {
      var panel = $("panel" + i);
      var btn = $("stepBtn" + i);
      if (panel) panel.classList.toggle("hidden", i !== n);
      if (btn) {
        if (i === n) btn.setAttribute("aria-current", "step");
        else btn.removeAttribute("aria-current");
        btn.dataset.done = i < n ? "true" : "false";
      }
    });
    save();
    var lab = $("lab");
    if (lab && lab.scrollIntoView) lab.scrollIntoView({ behavior: "smooth", block: "start" });
  }

  function applyLang(next) {
    lang = next === "en" ? "en" : "ko";
    i18nNodes.forEach(function (el) {
      var key = el.getAttribute("data-i18n");
      var value = lang === "en" && typeof EN[key] === "string" ? EN[key] : KO[key];
      if (typeof value === "string") el.innerHTML = value;
    });
    document.documentElement.setAttribute("lang", lang);
    var sel = $("langSelect");
    if (sel) sel.value = lang;
    try {
      localStorage.setItem(LANG_KEY, lang);
    } catch (e) {}
    renderSolutionCards();
    renderSolutionPicker();
    renderPresets();
    renderProducts();
    updateTenantCard();
    if (state.run) renderRun();
    renderAdapterSummary();
    renderPkgFiles();
    if (state.hookLog) renderHookLog(state.hookLog);
    var apiState = $("apiState");
    if (apiState && state.catalog) apiState.textContent = t("statusOk");
  }

  /* ───────────────────────── init ───────────────────────── */
  function setApiState(ok) {
    var dot = $("apiDot");
    var text = $("apiState");
    if (dot) dot.className = "lab-dot " + (ok ? "ok" : "err");
    if (text) text.textContent = ok ? t("statusOk") : t("statusFail");
  }

  function loadCatalog() {
    return apiFetch("/v1/lab/catalog", { key: false })
      .then(function (res) {
        if (!res.ok || !res.data) {
          setApiState(false);
          return null;
        }
        state.catalog = res.data;
        setApiState(true);
        var count = $("statusSolutions");
        if (count) count.textContent = (res.data.solutions || []).length + (lang === "en" ? "" : "종");
        renderSolutionCards();
        renderSolutionPicker();
        renderPresets();
        return res.data;
      })
      .catch(function () {
        setApiState(false);
        renderPresets();
        return null;
      });
  }

  function bind() {
    var sel = $("langSelect");
    if (sel) sel.addEventListener("change", function () { applyLang(sel.value); });

    [1, 2, 3].forEach(function (i) {
      var btn = $("stepBtn" + i);
      if (btn) btn.addEventListener("click", function () { showStep(i); });
    });
    var add = $("addProduct");
    if (add) {
      add.addEventListener("click", function () {
        if (products.length >= 12) return;
        products.push({ code: "", name: "", unit: "식", qty: 1, unit_price: 0 });
        renderProducts();
      });
    }
    var rows = $("productRows");
    if (rows) {
      rows.addEventListener("input", function (ev) {
        var input = ev.target;
        if (!input || !input.getAttribute) return;
        var tr = input.closest("tr");
        if (!tr) return;
        var idx = Number(tr.getAttribute("data-idx"));
        var key = input.getAttribute("data-k");
        if (!isFinite(idx) || !products[idx] || !key) return;
        products[idx][key] = input.value;
        updateProductAmount(idx);
      });
      rows.addEventListener("click", function (ev) {
        var btn = ev.target && ev.target.closest ? ev.target.closest("[data-del]") : null;
        if (!btn) return;
        var idx = Number(btn.getAttribute("data-del"));
        if (!isFinite(idx)) return;
        products.splice(idx, 1);
        if (!products.length) products.push({ code: "", name: "", unit: "식", qty: 1, unit_price: 0 });
        renderProducts();
      });
    }
    var create = $("createTenant");
    if (create) create.addEventListener("click", createTenant);
    var copy = $("copyKey");
    if (copy) copy.addEventListener("click", copyKey);
    var go2 = $("goStep2");
    if (go2) go2.addEventListener("click", function () { showStep(2); });
    var go3 = $("goStep3");
    if (go3) go3.addEventListener("click", function () { showStep(3); });
    var back1 = $("backStep1");
    if (back1) back1.addEventListener("click", function () { showStep(1); });
    var back2 = $("backStep2");
    if (back2) back2.addEventListener("click", function () { showStep(2); });
    var reset = $("resetLab");
    if (reset) {
      reset.addEventListener("click", function () {
        try { sessionStorage.removeItem(STORE_KEY); } catch (e) {}
        state.tenant = null;
        state.tenantKey = null;
        state.run = null;
        state.activeTab = null;
        state.pkgFiles = null;
        state.pkgLoaded = false;
        state.hookLog = null;
        var card = $("tenantCard");
        if (card) card.classList.add("hidden");
        showMsg($("createMsg"), t("resetDone"), "info");
        if ($("runBody")) $("runBody").innerHTML = "";
        if ($("runMetrics")) $("runMetrics").innerHTML = "";
        if ($("runTabs")) $("runTabs").innerHTML = "";
        var next = $("step2NextRow");
        if (next) next.classList.add("hidden");
        showStep(1);
      });
    }
    var run = $("runBtn");
    if (run) run.addEventListener("click", runTest);
    var tabs = $("runTabs");
    if (tabs) {
      tabs.addEventListener("click", function (ev) {
        var btn = ev.target && ev.target.closest ? ev.target.closest("[data-tab]") : null;
        if (!btn) return;
        state.activeTab = btn.getAttribute("data-tab");
        renderTabs();
        renderTabBody();
      });
    }
    document.addEventListener("click", function (ev) {
      var pick = ev.target && ev.target.closest ? ev.target.closest("[data-pick]") : null;
      if (pick) {
        setSolution(pick.getAttribute("data-pick"));
        return;
      }
      var preset = ev.target && ev.target.closest ? ev.target.closest("[data-preset]") : null;
      if (preset) {
        var p = presetById(preset.getAttribute("data-preset"));
        if (p) applyPreset(p);
      }
    });
    var modes = document.getElementsByName("adapterMode");
    for (var i = 0; i < modes.length; i += 1) modes[i].addEventListener("change", syncAdapterMode);
    var cur = $("f_currency");
    if (cur) cur.addEventListener("change", renderProducts);
    var hook = $("hookBtn");
    if (hook) hook.addEventListener("click", runHookTest);
    var hookSave = $("hookSave");
    if (hookSave) hookSave.addEventListener("click", saveHookUrl);
    var zip = $("pkgZip");
    if (zip) zip.addEventListener("click", downloadZip);
    var json = $("pkgJson");
    if (json) {
      json.addEventListener("click", function () {
        if (state.pkgFiles) {
          renderPkgFiles();
          var note = $("pkgMsg");
          showMsg(note, t("pkgHint") + " — " + state.pkgFiles.length, "info");
        } else {
          loadPackageList();
        }
      });
    }
  }

  function bootstrap() {
    restore();
    var initial = "ko";
    try {
      var q = new URLSearchParams(location.search).get("lang");
      var stored = localStorage.getItem(LANG_KEY);
      if (q === "en" || q === "ko") initial = q;
      else if (stored === "en") initial = stored;
    } catch (e) {}
    applyLang(initial);
    bind();

    products = [{ code: "", name: "", unit: "식", qty: 1, unit_price: 0 }];
    renderProducts();
    setSolution(state.solution, true);

    loadCatalog().then(function () {
      if (state.tenant) {
        updateTenantCard();
        if (state.tenant.config && state.tenant.config.solution_default) setSolution(state.tenant.config.solution_default, true);
        if (state.run) renderRun();
        showStep(state.step === 1 ? 1 : state.step);
      } else if (state.catalog) {
        var preferred = presetById("generic-b2b-saas") || (state.catalog.presets && state.catalog.presets[0]);
        if (preferred) applyPreset(preferred);
      }
    });
  }

  if (document.readyState === "loading") {
    document.addEventListener("DOMContentLoaded", bootstrap);
  } else {
    bootstrap();
  }
})();
