/* ============================================================================
   AIDODO 공통 계정 위젯 — 8대 플랫폼(aidodo·b2b·cloud·bpo·pay·kamf·pro·showcase)
   공통 상단 로그인 상태 위젯 + .aidodo.kr SSO 쿠키 연동
   ----------------------------------------------------------------------------
   사용법 (각 사이트 헤더):
     <div id="aidodoAccount" data-aidodo-account data-site="b2b" data-theme="light"></div>
     <script src="https://cloud.aidodo.kr/assets/account-widget.js?v=20261213b" defer></script>

   data-site  : aidodo | b2b | cloud | bpo | pay | kamf | pro | showcase
   data-theme : light(기본) | dark
   data-name-max : 이름 표시 최대 글자수(기본 10)

   폼 자동 채움 (로그인 상태일 때)
     · <input data-aidodo-prefill="name|email|company"> 에 값을 채운다(비어 있을 때만, 한 번만)
     · 이름·이메일은 세션에서, 회사명은 내 세금계산서 정보(/v1/account/tax-profile)에서 읽는다
     · 채운 뒤 input/change 이벤트를 보내 사이트 스크립트가 알아채게 한다

   동작
     · GET  {API}/v1/account/session?probe=1 (credentials:'include') — HttpOnly 쿠키(aidodo_sid)로 로그인 확인
     · sessionStorage 캐시를 먼저 그려 콜드스타트 지연에도 위젯이 늦게 나타나지 않게 함
     · 미로그인 : [아이콘] 로그인 → cloud.aidodo.kr/account/?next=<현재 URL> (같은 탭)
     · 로그인됨 : [이니셜] 이름 · 역할배지 ▾ → 드롭다운
         내 공간(사이트별) · 계정 설정 · (관리자) 관리자 콘솔 ·
         (관리자) 역할 전환 테스트(4역할, kamf는 사장님/고객 모드 빠른 전환) · 로그아웃
     · 로그아웃 : POST {API}/v1/auth/logout (credentials:'include') → 위젯 즉시 갱신
     · 언어 : ko·en·vi·ja·zh (사이트 언어를 따라가고, 바뀌면 다시 그린다)
     · 드로어/지갑 카드의 <a data-aidodo-drawer-link> 는 로그인 상태에 맞춰 href 를 바꾼다
   ========================================================================== */
(function () {
  "use strict";

  if (window.__aidodoAccountWidgetLoaded) return;
  window.__aidodoAccountWidgetLoaded = true;

  var API = String(window.AIDODO_API_BASE || "https://api.aidodo.kr").replace(/\/+$/, "");
  var ACCOUNT_URL = "https://cloud.aidodo.kr/account/";
  var ADMIN_URL = "https://cloud.aidodo.kr/admin/";
  var PORTAL_URL = "https://cloud.aidodo.kr/portal/";
  var CACHE_KEY = "aidodo.sso.widget.v1";
  var ROLE_KEY = "aidodo.test.role";
  var CACHE_TTL = 6 * 60 * 60 * 1000; // 6시간 — 그 뒤에는 서버 확인 전까지 쓰지 않는다
  var SESSION_TIMEOUT = 7000;

  /* ---------- 사이트 정의 ---------- */
  // "내 공간" 목적지 — cloud.aidodo.kr/account/ 의 ?tab= 딥링크와 1:1로 맞춘다.
  //   tab = inquiries | wallet | settlement | tax | invoices | sessions
  var ACCOUNT_TAB = function (tab) { return ACCOUNT_URL + "?tab=" + tab; };
  var SITES = {
    aidodo: { space: { href: ACCOUNT_TAB("inquiries"), key: "spaceInq" } },
    b2b: { space: { href: "https://cloud.aidodo.kr/account/?site=b2b&stay=1", key: "spaceB2b" } },
    cloud: { space: { href: ACCOUNT_TAB("inquiries"), key: "spaceInq" } },
    bpo: { space: { href: "https://cloud.aidodo.kr/account/?site=bpo&stay=1", key: "spaceBpo" } },
    pay: { space: { href: ACCOUNT_TAB("invoices"), key: "spaceInvoice" } },
    kamf: { space: { href: "https://cloud.aidodo.kr/account/?site=kamf&stay=1", key: "spaceKamf" } },
    pro: { space: { href: ACCOUNT_TAB("inquiries"), key: "spaceInq" } },
    showcase: { space: { href: "https://showcase.aidodo.kr/#memo", key: "spaceDiary" } }
  };
  // 사이트별 추가 바로가기(역할에 맞는 화면) — pay 는 인보이스·정산 계좌를 바로 연다.
  var SITE_EXTRAS = {
    b2b: [
      { href: "https://b2b.aidodo.kr/my/", key: "b2bDesk" }
    ],
    cloud: [
      { href: "https://cloud.aidodo.kr/account/?site=kamf&stay=1", key: "spaceKamf" }
    ],
    pay: [
      { href: ACCOUNT_TAB("settlement"), key: "spaceSettle" },
      { href: ACCOUNT_TAB("wallet"), key: "spaceWallet" }
    ]
  };

  // 6역할 + 관리자 — roles.js(src/roles.js)와 같은 정의. 관리자는 전부 테스트한다.
  var ROLES = ["supplier", "buyer", "owner", "customer", "expert", "client"];
  var ROLE_HOME = {
    supplier: "https://b2b.aidodo.kr/my/?section=supply",
    buyer: "https://b2b.aidodo.kr/my/?section=buy",
    client: "https://cloud.aidodo.kr/portal/",
    owner: "https://kamf.aidodo.kr/?mode=owner",
    expert: "https://pro.aidodo.kr/",
    customer: "https://cloud.aidodo.kr/account/",
    admin: "https://cloud.aidodo.kr/admin/"
  };

  // ── 통합회원 메뉴 단일 정본 (2026-12-21, 이영도 님 확정) ─────────────────
  //  위젯 드롭다운(이 파일)과 /account/ 페이지(☰ 서랍 · 상단 메뉴 밴드)가
  //  이 목록 하나만 보고 그린다 — 항목·라벨·순서·노출 조건이 여기가 유일한 정본이다.
  //    1) 기본          : 내 문의 · 계정 설정
  //    2) 서비스 MY(5)  : B2B 통합 MY (공급+바이어) · BPO MY · Trade MY ·
  //                       KAMF 내 기업·매장 센터 · 고객사 포털  (중복 없이 1번씩)
  //    3) 관리자 전용   : 통합 관리자 콘솔 · KAMF 사장님 관리 · 역할 전환 테스트
  //                       → bitcard1@gmail.com (서버 isAdmin)일 때만 DOM 에 렌더링한다.
  //  /account/ 페이지는 이 파일을 <script src="/assets/account-widget.js"> 로 불러
  //  window.AIDODO_ACCOUNT_MENU 만 읽는다(호스트 [data-aidodo-account] 가 없으면 위젯은 그리지 않는다).
  var ADMIN_ACCOUNT_EMAIL = "bitcard1@gmail.com";
  var ACCOUNT_MENU = {
    version: "20261221",
    adminEmail: ADMIN_ACCOUNT_EMAIL,
    groups: [
      { id: "basic", labelKey: "grpBasic", items: [
        { id: "inquiries", href: ACCOUNT_URL + "?tab=inquiries&stay=1", key: "spaceInq" },
        { id: "settings", href: ACCOUNT_URL + "?stay=1", key: "settings" }
      ] },
      { id: "serviceMy", labelKey: "serviceMy", items: [
        { id: "b2b", href: "https://cloud.aidodo.kr/account/?site=b2b&stay=1", key: "spaceB2b" },
        { id: "bpo", href: "https://cloud.aidodo.kr/account/?site=bpo&stay=1", key: "spaceBpo" },
        { id: "trade", href: "https://cloud.aidodo.kr/account/?site=trade&stay=1", key: "spaceTrade" },
        { id: "kamf", href: "https://cloud.aidodo.kr/account/?site=kamf&stay=1", key: "spaceKamf" },
        { id: "portal", href: "https://cloud.aidodo.kr/portal/", key: "portal" }
      ] },
      { id: "admin", labelKey: "adminSection", adminOnly: true, items: [
        { id: "adminConsole", href: ADMIN_URL, key: "adminConsole", tag: "ADMIN" },
        { id: "kamfOwner", href: "https://kamf.aidodo.kr/kamf-owner/", key: "kamfOwnerOpen" },
        { id: "roleTest", action: "roleTest", key: "roleTest" }
      ] },
      { id: "session", labelKey: "", items: [
        { id: "logout", action: "logout", key: "logout" }
      ] }
    ],
    labels: {
      ko: {
        grpBasic: "기본", spaceInq: "내 문의", settings: "계정 설정", serviceMy: "서비스 MY",
        spaceB2b: "B2B 통합 MY (공급+바이어)", spaceBpo: "BPO MY", spaceTrade: "Trade MY",
        spaceKamf: "KAMF 내 기업·매장 센터", portal: "고객사 포털",
        adminSection: "관리자 전용", adminConsole: "통합 관리자 콘솔", kamfOwnerOpen: "KAMF 사장님 관리",
        roleTest: "역할 전환 테스트", logout: "로그아웃"
      },
      en: {
        grpBasic: "Basics", spaceInq: "My inquiries", settings: "Account settings", serviceMy: "Service MY",
        spaceB2b: "B2B combined MY (supply + buy)", spaceBpo: "BPO MY", spaceTrade: "Trade MY",
        spaceKamf: "KAMF company & store centre", portal: "Customer portal",
        adminSection: "Admin only", adminConsole: "Admin console", kamfOwnerOpen: "KAMF owner console",
        roleTest: "Role test", logout: "Sign out"
      },
      vi: {
        grpBasic: "Cơ bản", spaceInq: "Yêu cầu của tôi", settings: "Cài đặt tài khoản", serviceMy: "MY dịch vụ",
        spaceB2b: "MY B2B hợp nhất (cung + mua)", spaceBpo: "MY BPO", spaceTrade: "MY Trade",
        spaceKamf: "Trung tâm doanh nghiệp · cửa hàng KAMF", portal: "Cổng khách hàng",
        adminSection: "Chỉ quản trị viên", adminConsole: "Bảng quản trị hợp nhất", kamfOwnerOpen: "Quản lý chủ quán KAMF",
        roleTest: "Kiểm thử vai trò", logout: "Đăng xuất"
      },
      ja: {
        grpBasic: "基本", spaceInq: "私の相談", settings: "アカウント設定", serviceMy: "サービス MY",
        spaceB2b: "B2B 統合 MY（供給＋購入）", spaceBpo: "BPO MY", spaceTrade: "Trade MY",
        spaceKamf: "KAMF 企業・店舗センター", portal: "顧客ポータル",
        adminSection: "管理者専用", adminConsole: "統合管理コンソール", kamfOwnerOpen: "KAMF オーナー管理",
        roleTest: "ロール切替テスト", logout: "ログアウト"
      },
      zh: {
        grpBasic: "基本", spaceInq: "我的詢問", settings: "帳戶設定", serviceMy: "服務 MY",
        spaceB2b: "B2B 統合 MY（供應＋採購）", spaceBpo: "BPO MY", spaceTrade: "Trade MY",
        spaceKamf: "KAMF 企業・門市中心", portal: "客戶入口網站",
        adminSection: "管理員專用", adminConsole: "整合管理主控台", kamfOwnerOpen: "KAMF 老闆管理",
        roleTest: "角色切換測試", logout: "登出"
      }
    },
    label: function (key, lang) {
      var l = normLang(lang) || "ko";
      return (this.labels[l] && this.labels[l][key]) || this.labels.en[key] || this.labels.ko[key] || key;
    },
    // 관리자 전용 메뉴는 대표 계정(bitcard1@gmail.com)이면서 서버가 isAdmin 으로 확인한 세션에만 허용한다.
    isAdmin: function (session) {
      var u = (session && session.user) || {};
      var email = String(u.email || "").trim().toLowerCase();
      if (email !== ADMIN_ACCOUNT_EMAIL) return false;
      if (u.isAdmin === true) return true;
      return String(u.role || "").toLowerCase() === "admin" &&
        Array.isArray(session && session.roles) && session.roles.indexOf("admin") >= 0;
    }
  };
  try { window.AIDODO_ACCOUNT_MENU = ACCOUNT_MENU; } catch (e) { /* ignore */ }

  // 로그인 후 위젯 버튼·메뉴에 쓰는 "<플랫폼> MY" 표기 — 로그인 전 "로그인" → 로그인 후 "<플랫폼> MY" 흐름.
  var SITE_MY_LABEL = {
    aidodo: "AIDODO MY", cloud: "AX Cloud MY", b2b: "B2B MY", bpo: "BPO MY", trade: "Trade MY",
    kamf: "KAMF MY", pay: "Pay MY", pro: "PRO MY", showcase: "Showcase MY"
  };
  function siteMyLabel() { return SITE_MY_LABEL[siteKey] || ""; }

  /* ---------- 문구 (5개국어) ---------- */
  var L = {
    ko: {
      login: "로그인", loginAria: "로그인 · AIDODO 통합 회원",
      menuAria: "계정 메뉴", mySpace: "내 공간", spaceInq: "내 문의",
      spaceOwner: "사장님 관리 화면", spaceKamf: "KAMF 내 기업·매장 센터", spaceDiary: "내 일기",
      spaceInvoice: "내 인보이스", spaceSettle: "정산 계좌", spaceWallet: "포인트 지갑",
      settings: "계정 설정", admin: "관리자 콘솔", portal: "고객사 포털", roleTest: "역할 전환 테스트",
      modeOwner: "사장님 모드", modeGuest: "손님 모드", logout: "로그아웃",
      owner: "사장님", customer: "손님", expert: "전문가", client: "의뢰인", adminRole: "관리자",
      supplier: "B2B 공급(판매)", buyer: "B2B 바이어(구매)", myRoles: "내 역할", roleOpen: "전용 화면 열기",
      serviceMy: "서비스 MY", spaceB2b: "B2B 통합 MY (공급+바이어)", spaceBpo: "BPO MY", spaceTrade: "Trade MY",
      roleOpenSupply: "B2B 통합 MY · 공급 ↗", roleOpenBuy: "B2B 통합 MY · 바이어 ↗", b2bDesk: "b2b 데스크 · 공급+바이어 ↗",
      loading: "확인 중",
      allServices: "전체 서비스 보기 →"
    },
    en: {
      login: "Log in", loginAria: "Log in · AIDODO account",
      menuAria: "Account menu", mySpace: "My space", spaceInq: "My inquiries",
      spaceOwner: "Owner console", spaceKamf: "KAMF company & store centre", spaceDiary: "My diary",
      spaceInvoice: "My invoices", spaceSettle: "Settlement account", spaceWallet: "Points wallet",
      settings: "Account settings", admin: "Admin console", portal: "Customer portal", roleTest: "Role test",
      modeOwner: "Owner mode", modeGuest: "Guest mode", logout: "Sign out",
      owner: "Owner", customer: "Guest", expert: "Expert", client: "Client", adminRole: "Admin",
      supplier: "B2B supplier (sell)", buyer: "B2B buyer (buy)", myRoles: "My roles", roleOpen: "Open role screen",
      serviceMy: "Service MY", spaceB2b: "B2B combined MY (supply + buy)", spaceBpo: "BPO MY", spaceTrade: "Trade MY",
      roleOpenSupply: "B2B combined MY · supply ↗", roleOpenBuy: "B2B combined MY · buyer ↗", b2bDesk: "b2b desk · supply + buy ↗",
      loading: "Checking",
      allServices: "All services →"
    },
    vi: {
      login: "Đăng nhập", loginAria: "Đăng nhập · Tài khoản AIDODO",
      menuAria: "Menu tài khoản", mySpace: "Không gian của tôi", spaceInq: "Yêu cầu của tôi",
      spaceOwner: "Màn hình quản lý", spaceKamf: "Trung tâm doanh nghiệp · cửa hàng KAMF", spaceDiary: "Nhật ký của tôi",
      spaceInvoice: "Hóa đơn của tôi", spaceSettle: "Tài khoản quyết toán", spaceWallet: "Ví điểm",
      settings: "Cài đặt tài khoản", admin: "Bảng quản trị", portal: "Cổng khách hàng", roleTest: "Kiểm thử vai trò",
      modeOwner: "Chế độ chủ quán", modeGuest: "Chế độ khách", logout: "Đăng xuất",
      owner: "Chủ quán", customer: "Khách", expert: "Chuyên gia", client: "Khách thuê", adminRole: "Quản trị",
      supplier: "Nhà cung cấp B2B (bán)", buyer: "Người mua B2B (mua)", myRoles: "Vai trò của tôi", roleOpen: "Mở màn hình vai trò",
      serviceMy: "MY dịch vụ", spaceB2b: "MY B2B hợp nhất (cung + mua)", spaceBpo: "MY BPO", spaceTrade: "MY Trade",
      roleOpenSupply: "MY B2B hợp nhất · cung ↗", roleOpenBuy: "MY B2B hợp nhất · mua ↗", b2bDesk: "bàn B2B · cung + mua ↗",
      loading: "Đang kiểm tra",
      allServices: "Tất cả dịch vụ →"
    },
    ja: {
      login: "ログイン", loginAria: "ログイン · AIDODO アカウント",
      menuAria: "アカウントメニュー", mySpace: "マイスペース", spaceInq: "私の相談",
      spaceOwner: "オーナー管理画面", spaceKamf: "KAMF 企業・店舗センター", spaceDiary: "私の日記",
      spaceInvoice: "私の請求書", spaceSettle: "精算口座", spaceWallet: "ポイント財布",
      settings: "アカウント設定", admin: "管理コンソール", portal: "顧客ポータル", roleTest: "ロール切替テスト",
      modeOwner: "オーナーモード", modeGuest: "お客様モード", logout: "ログアウト",
      owner: "オーナー", customer: "お客様", expert: "専門家", client: "依頼者", adminRole: "管理者",
      supplier: "B2B サプライヤー（販売）", buyer: "B2B バイヤー（購入）", myRoles: "マイロール", roleOpen: "専用画面を開く",
      serviceMy: "サービス MY", spaceB2b: "B2B 統合 MY（供給＋購入）", spaceBpo: "BPO MY", spaceTrade: "Trade MY",
      roleOpenSupply: "B2B 統合 MY · 供給 ↗", roleOpenBuy: "B2B 統合 MY · バイヤー ↗", b2bDesk: "b2b デスク · 供給＋購入 ↗",
      loading: "確認中",
      allServices: "すべてのサービス →"
    },
    zh: {
      login: "登入", loginAria: "登入 · AIDODO 帳戶",
      menuAria: "帳戶選單", mySpace: "我的空間", spaceInq: "我的詢問",
      spaceOwner: "老闆管理畫面", spaceKamf: "KAMF 企業・門市中心", spaceDiary: "我的日記",
      spaceInvoice: "我的發票", spaceSettle: "結算帳戶", spaceWallet: "點數錢包",
      settings: "帳戶設定", admin: "管理主控台", portal: "客戶入口網站", roleTest: "角色切換測試",
      modeOwner: "老闆模式", modeGuest: "顧客模式", logout: "登出",
      owner: "老闆", customer: "顧客", expert: "專家", client: "委託人", adminRole: "管理員",
      supplier: "B2B 供應商（銷售）", buyer: "B2B 買家（採購）", myRoles: "我的角色", roleOpen: "開啟專屬畫面",
      serviceMy: "服務 MY", spaceB2b: "B2B 統合 MY（供應＋採購）", spaceBpo: "BPO MY", spaceTrade: "Trade MY",
      roleOpenSupply: "B2B 統合 MY · 供應 ↗", roleOpenBuy: "B2B 統合 MY · 買家 ↗", b2bDesk: "b2b 洽談台 · 供應＋採購 ↗",
      loading: "確認中",
      allServices: "所有服務 →"
    }
  };

  function normLang(value) {
    var v = String(value || "").toLowerCase();
    if (!v) return "";
    if (v === "kr") v = "ko";
    if (v.indexOf("zh") === 0 || v === "cn" || v === "tw") return "zh";
    if (v.indexOf("ko") === 0) return "ko";
    if (v.indexOf("en") === 0) return "en";
    if (v.indexOf("vi") === 0) return "vi";
    if (v.indexOf("ja") === 0) return "ja";
    return "";
  }

  function pickLang() {
    try {
      var q = normLang(new URLSearchParams(location.search).get("lang"));
      if (q) return q;
    } catch (e) { /* ignore */ }
    var doc = document.documentElement;
    var hl = normLang(doc.getAttribute("lang")) || normLang(doc.getAttribute("data-lang"));
    /* KAMF 페이지는 페이지 언어(한국어 기본)를 먼저 따른다 — 다른 사이트에 저장된 언어값이
       한국어 기본 화면을 영어로 바꾸지 않게 (2026-12-19). */
    var kamfHost = null;
    try { kamfHost = document.querySelector('[data-aidodo-account][data-site="kamf"]'); } catch (e) { /* ignore */ }
    if (kamfHost && hl) return hl;
    var keys = ["aidodo.lang", "aidodo-lang", "showcase.lang", "aidodo-kamf-lang", "aidodo-b2b-lang", "aidodo-pay-lang", "aidodo-oss-lang"];
    for (var i = 0; i < keys.length; i++) {
      try {
        var v = normLang(localStorage.getItem(keys[i]));
        if (v) return v;
      } catch (e) { /* ignore */ }
    }
    if (hl) return hl;
    return normLang(navigator.language || navigator.userLanguage) || "ko";
  }

  var lang = pickLang();
  function t(key) {
    return (L[lang] && L[lang][key]) || L.en[key] || L.ko[key] || key;
  }
  function roleLabel(role, isAdmin) {
    if (role === "admin" || (isAdmin && role === "admin")) return t("adminRole");
    return t(role) || role;
  }

  /* ---------- 유틸 ---------- */
  function el(tag, cls, text) {
    var n = document.createElement(tag);
    if (cls) n.className = cls;
    if (text !== undefined && text !== null) n.textContent = text;
    return n;
  }
  function esc(v) {
    return String(v == null ? "" : v).replace(/[&<>"']/g, function (c) {
      return { "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c];
    });
  }
  function withNext(url) {
    try {
      var here = location.href;
      if (!/^https?:/i.test(here)) return url;
      return url + "?next=" + encodeURIComponent(here);
    } catch (e) {
      return url;
    }
  }
  /* 이름 앞의 [테스트] 같은 대괄호 머리말은 빼고 보여 준다 — 아바타 첫 글자가 '['로 뜨지 않게. */
  function cleanName(name) {
    var s = String(name || "").trim();
    var prev;
    do { prev = s; s = s.replace(/^\s*\[[^\]]{1,24}\]\s*/, ""); } while (s !== prev);
    s = s.replace(/\s+/g, " ").trim();
    return s || String(name || "").trim();
  }
  function shortName(name, max) {
    var n = cleanName(name);
    if (!n) return "";
    return n.length > max ? n.slice(0, max) : n;
  }
  function initialsOf(name, email) {
    var base = cleanName(name);
    if (base) {
      var words = base.split(/\s+/).filter(Boolean);
      if (words.length >= 2) return (words[0].charAt(0) + words[1].charAt(0)).toUpperCase();
      return base.slice(0, 2).toUpperCase();
    }
    var local = String(email || "").split("@")[0];
    return local.slice(0, 2).toUpperCase();
  }
  function readCache() {
    try {
      var raw = sessionStorage.getItem(CACHE_KEY);
      if (!raw) return null;
      var parsed = JSON.parse(raw);
      if (!parsed || !parsed.at || Date.now() - parsed.at > CACHE_TTL) return null;
      if (!parsed.session || !parsed.session.authenticated) return null;
      if (parsed.api && parsed.api !== API) return null;
      return parsed.session;
    } catch (e) {
      return null;
    }
  }
  function writeCache(session) {
    try {
      if (session && session.authenticated) {
        sessionStorage.setItem(CACHE_KEY, JSON.stringify({ at: Date.now(), api: API, session: session }));
      } else {
        sessionStorage.removeItem(CACHE_KEY);
      }
    } catch (e) { /* private mode */ }
  }
  // 회원이 스스로 고른 역할(계정 화면의 "내 역할" 전환) — 내 역할 목록에 있을 때만 쓴다.
  var ACTIVE_ROLE_KEY = "aidodo.active.role";
  function memberActiveRole(roles) {
    try {
      var v = localStorage.getItem(ACTIVE_ROLE_KEY) || "";
      if (!v) return "";
      return (Array.isArray(roles) ? roles : []).indexOf(v) >= 0 ? v : "";
    } catch (e) { return ""; }
  }

  function testRole() {
    try { return sessionStorage.getItem(ROLE_KEY) || ""; } catch (e) { return ""; }
  }
  function setTestRole(role) {
    try {
      if (role) sessionStorage.setItem(ROLE_KEY, role);
      else sessionStorage.removeItem(ROLE_KEY);
    } catch (e) { /* ignore */ }
    document.documentElement.setAttribute("data-aidodo-role", role || "");
    try {
      document.dispatchEvent(new CustomEvent("aidodo:role", { detail: { role: role || null, site: siteKey } }));
    } catch (e) { /* ignore */ }
  }

  /* ---------- 상태 ---------- */
  var state = {
    session: null,
    status: "loading", // loading | guest | member
    open: false,
    busy: false,
    verified: false   // 서버에서 실제 세션을 한 번 확인했는지 — 캐시(sessionStorage)만으로는 권한을 판단하지 않게
  };

  /* ---------- 스타일 ---------- */
  var CSS = [
    ":host{all:initial;display:inline-flex;align-items:center;vertical-align:middle;min-width:0;max-width:100%;",
    "font-family:system-ui,-apple-system,'Segoe UI',Roboto,'Noto Sans KR',sans-serif;",
    "font-size:13px;line-height:1;color:#0F1C2E;--aw-bg:#FFFFFF;--aw-bd:#D7DFE9;--aw-fg:#0F1C2E;",
    "--aw-mut:#5A6B80;--aw-soft:#F3F6FA;--aw-acc:#8A6412;--aw-acc-bg:rgba(184,134,11,.13);",
    "--aw-av1:#16324F;--aw-av2:#B8860B;--aw-sh:0 18px 44px rgba(15,28,46,.18);--aw-z:2147483000;}",
    ":host([data-theme='dark']){--aw-bg:#12202F;--aw-bd:rgba(255,255,255,.22);--aw-fg:#F2F6FB;",
    "--aw-mut:#A8B8C9;--aw-soft:rgba(255,255,255,.08);--aw-acc:#F2C75C;--aw-acc-bg:rgba(242,199,92,.16);",
    "--aw-av1:#F2C75C;--aw-av2:#B8860B;--aw-sh:0 18px 44px rgba(0,0,0,.45);}",
    "*,*::before,*::after{box-sizing:border-box;}",
    ".aw-root{display:inline-flex;align-items:center;gap:0;position:relative;min-width:0;max-width:100%;}",
    ".aw-btn{appearance:none;display:inline-flex;align-items:center;gap:7px;height:34px;padding:0 11px;min-width:0;max-width:100%;overflow:hidden;",
    "border:1px solid var(--aw-bd);border-radius:999px;background:var(--aw-bg);color:var(--aw-fg);",
    "font:inherit;font-weight:700;letter-spacing:.01em;cursor:pointer;text-decoration:none;",
    "box-shadow:0 1px 2px rgba(15,28,46,.06);transition:border-color .15s,background .15s,color .15s;white-space:nowrap;}",
    ".aw-btn:hover{border-color:var(--aw-fg);background:var(--aw-soft);}",
    ".aw-btn:focus-visible{outline:2px solid var(--aw-acc);outline-offset:2px;}",
    ".aw-ico{width:15px;height:15px;flex:0 0 auto;opacity:.85;}",
    ".aw-ph{display:inline-block;width:96px;height:34px;border-radius:999px;border:1px dashed var(--aw-bd);opacity:.5;}",
    ".aw-av{width:22px;height:22px;flex:0 0 auto;border-radius:50%;display:inline-flex;align-items:center;",
    "justify-content:center;font-size:10.5px;font-weight:800;letter-spacing:.02em;color:#fff;",
    "background:linear-gradient(140deg,var(--aw-av1),var(--aw-av2));}",
    ".aw-nm{max-width:96px;overflow:hidden;text-overflow:ellipsis;white-space:nowrap;}",
    ".aw-rb{font-size:10px;font-weight:800;letter-spacing:.03em;padding:2px 6px;border-radius:999px;",
    "background:var(--aw-acc-bg);color:var(--aw-acc);border:1px solid transparent;white-space:nowrap;}",
    ".aw-my{font-size:10px;font-weight:800;letter-spacing:.03em;padding:2px 6px;border-radius:999px;",
    "background:var(--aw-soft);color:var(--aw-fg);border:1px solid var(--aw-bd);white-space:nowrap;min-width:0;overflow:hidden;text-overflow:ellipsis;}",
    ".aw-cv{width:11px;height:11px;flex:0 0 auto;opacity:.7;transition:transform .18s;}",
    ".aw-btn[aria-expanded='true'] .aw-cv{transform:rotate(180deg);}",
    // 760px 이하 — 폭이 좁아도 헤더 오른쪽 끝이 뷰포트 밖으로 잘리지 않게(이름·역할 배지 숨김 + 버튼·칩 축소/말줄임)
    "@media (max-width:760px){.aw-nm{display:none;}.aw-rb{display:none;}",
    ".aw-btn{padding:0 8px;gap:5px;}",
    ".aw-av{width:20px;height:20px;font-size:9.5px;}",
    ".aw-my{font-size:9.5px;padding:2px 5px;max-width:96px;}}",
    // 390px 좁은 헤더에서 가로 넘침이 생기지 않게 — 게스트는 아이콘만(문구는 aria-label 로 남긴다), 회원은 이니셜+캐럿만
    "@media (max-width:430px){.aw-btn{height:32px;padding:0 8px;gap:4px;}.aw-av{width:20px;height:20px;font-size:10px;}.aw-lbl{display:none;}}",
    // cloud 헤더는 '로그인' 글자 라벨을 390px에서도 유지한다(다른 사이트는 기존 아이콘 유지 — 좁은 헤더 넘침 방지)
    "@media (max-width:430px){:host([data-aidodo-site='cloud']) .aw-btn{padding:0 8px;gap:4px;}:host([data-aidodo-site='cloud']) .aw-lbl{display:inline;font-size:12px;letter-spacing:0;}:host([data-aidodo-site='cloud']) .aw-ico{display:none;}}"
  ].join("");

  var MENU_CSS = [
    ":host{all:initial;}",
    "*{box-sizing:border-box;}",
    ".aw-menu{position:fixed;z-index:2147483000;min-width:232px;max-width:min(300px,calc(100vw - 16px));",
    "padding:8px;border:1px solid #D7DFE9;border-radius:14px;background:#fff;color:#0F1C2E;",
    "box-shadow:0 18px 44px rgba(15,28,46,.18);font-family:system-ui,-apple-system,'Segoe UI',Roboto,'Noto Sans KR',sans-serif;",
    "font-size:13px;line-height:1.35;text-align:left;overflow-y:auto;overflow-x:hidden;overscroll-behavior:contain;-webkit-overflow-scrolling:touch;",
    "max-height:calc(100vh - 76px);max-height:calc(100dvh - 76px);",
    "--aw-bd:#D7DFE9;--aw-soft:#F3F6FA;--aw-acc:#8A6412;--aw-acc-bg:rgba(184,134,11,.13);--aw-mut:#5A6B80;}",
    ".aw-menu[data-theme='dark']{background:#12202F;color:#F2F6FB;border-color:rgba(255,255,255,.22);",
    "--aw-bd:rgba(255,255,255,.18);--aw-soft:rgba(255,255,255,.08);--aw-acc:#F2C75C;--aw-acc-bg:rgba(242,199,92,.16);--aw-mut:#A8B8C9;}",
    ".aw-id{display:flex;flex-direction:column;gap:3px;padding:8px 10px 10px;border-bottom:1px solid var(--aw-bd);margin-bottom:6px;}",
    ".aw-id b{font-size:13.5px;font-weight:800;overflow:hidden;text-overflow:ellipsis;white-space:nowrap;}",
    ".aw-id span{font-size:11px;color:var(--aw-mut);}",
    ".aw-item{appearance:none;display:flex;align-items:center;gap:9px;width:100%;padding:9px 10px;border:0;",
    "border-radius:9px;background:transparent;color:inherit;font:inherit;font-weight:650;text-align:left;",
    "text-decoration:none;cursor:pointer;}",
    ".aw-item:hover,.aw-item:focus-visible{background:var(--aw-soft);outline:none;}",
    ".aw-item .aw-dot{width:5px;height:5px;border-radius:50%;background:var(--aw-acc);flex:0 0 auto;}",
    ".aw-item .aw-sp{flex:1 1 auto;}",
    ".aw-item .aw-tag{font-size:9.5px;font-weight:800;letter-spacing:.05em;padding:2px 6px;border-radius:999px;",
    "background:var(--aw-acc-bg);color:var(--aw-acc);}",
    ".aw-sec{padding:10px 10px 4px;font-size:10px;font-weight:800;letter-spacing:.09em;text-transform:uppercase;color:var(--aw-mut);}",
    ".aw-sep{height:1px;background:var(--aw-bd);margin:6px 4px;}",
    ".aw-sub{display:grid;grid-template-columns:1fr 1fr;gap:4px;padding:2px 4px 4px;}",
    ".aw-role{appearance:none;display:flex;align-items:center;justify-content:center;gap:5px;padding:7px 8px;",
    "border:1px solid var(--aw-bd);border-radius:9px;background:transparent;color:inherit;font:inherit;",
    "font-size:11.5px;font-weight:750;cursor:pointer;}",
    ".aw-role[aria-checked='true']{background:var(--aw-acc-bg);border-color:var(--aw-acc);color:var(--aw-acc);}",
    ".aw-role:hover{background:var(--aw-soft);}",
    ".aw-quick{display:flex;gap:6px;padding:6px 4px 2px;}",
    ".aw-quick a{flex:1 1 0;display:inline-flex;align-items:center;justify-content:center;padding:7px 6px;",
    "border:1px solid var(--aw-bd);border-radius:9px;text-decoration:none;color:inherit;font-size:11.5px;font-weight:750;}",
    ".aw-quick a:hover{background:var(--aw-soft);}",
    ".aw-out{color:#B42318;}",
    ".aw-menu[data-theme='dark'] .aw-out{color:#FF9B8A;}",
    ".aw-roletest[hidden]{display:none !important;}",
    ".aw-roletest{padding:2px 0 4px;}",
    ".aw-roletest-toggle .aw-sp::after{content:'▾';margin-left:auto;font-size:11px;opacity:.65;}",
    ".aw-roletest-toggle[aria-expanded='true'] .aw-sp::after{content:'▴';}"
  ].join("");

  /* ---------- 위젯 렌더 ---------- */
  var hosts = [];
  var instances = [];   // [{ host, root }] — 한 페이지에 헤더가 둘(kamf 고객/사장님)일 수 있다
  var siteKey = "aidodo";
  var nameMax = 10;
  var theme = "light";
  var activeRoot = null; // 드롭다운을 연 위젯의 shadow root
  var portal = null;    // 드롭다운(별도 fixed 레이어) — backdrop-filter 헤더에 잘리지 않게
  var portalRoot = null;
  var menuEl = null;

  var USER_ICON = '<svg class="aw-ico" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" aria-hidden="true"><circle cx="12" cy="8.2" r="3.6"/><path d="M4.9 20a7.1 7.1 0 0 1 14.2 0"/></svg>';
  var CARET = '<svg class="aw-cv" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.4" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M6 9l6 6 6-6"/></svg>';

  function site() {
    return SITES[siteKey] || SITES.aidodo;
  }

  function ensurePortal() {
    if (portal) return;
    portal = document.createElement("div");
    portal.setAttribute("data-aidodo-account-portal", "");
    portal.style.cssText = "position:fixed;top:0;left:0;width:0;height:0;z-index:2147483000;";
    portalRoot = portal.attachShadow({ mode: "open" });
    var style = document.createElement("style");
    style.textContent = MENU_CSS;
    portalRoot.appendChild(style);
    (document.body || document.documentElement).appendChild(portal);
  }

  function closeMenu(returnFocus) {
    if (!state.open) return;
    state.open = false;
    if (menuEl) menuEl.hidden = true;
    instanceButtons().forEach(function (b) { b.setAttribute("aria-expanded", "false"); });
    var btn = activeRoot && activeRoot.querySelector(".aw-btn");
    document.removeEventListener("click", onDocClick, true);
    document.removeEventListener("keydown", onDocKey, true);
    window.removeEventListener("scroll", placeMenu, true);
    window.removeEventListener("resize", placeMenu, true);
    if (returnFocus && btn) {
      try { btn.focus(); } catch (e) { /* ignore */ }
    }
  }

  function onDocClick(ev) {
    if (!state.open) return;
    var path = ev.composedPath ? ev.composedPath() : [];
    if (path.indexOf(portal) >= 0) return;
    for (var i = 0; i < instances.length; i++) {
      if (path.indexOf(instances[i].host) >= 0) return;
    }
    if (menuEl && menuEl.contains(ev.target)) return;
    closeMenu(false);
  }

  function onDocKey(ev) {
    if (!state.open) return;
    if (ev.key === "Escape") {
      ev.preventDefault();
      closeMenu(true);
      return;
    }
    if (ev.key !== "Tab") return;
    closeMenu(false);
  }

  function placeMenu(ev) {
    if (!state.open || !menuEl) return;
    // 메뉴 안부 스크롤은 재배치 대상이 아니다(스크롤 중 깜박임 방지)
    if (ev && ev.target && (ev.target === menuEl || ev.target === portalRoot)) return;
    var btn = activeRoot && activeRoot.querySelector(".aw-btn");
    if (!btn) return;
    var r = btn.getBoundingClientRect();
    var vw = window.innerWidth || 390;
    var vh = window.innerHeight || 800;
    menuEl.style.visibility = "hidden";
    menuEl.style.maxHeight = "none";
    menuEl.style.minWidth = "";
    menuEl.style.width = "auto";
    menuEl.style.left = "0px";
    menuEl.style.top = "0px";
    menuEl.style.maxWidth = Math.max(200, Math.min(300, vw - 16)) + "px";
    menuEl.hidden = false;
    // 자연 너비를 재고 고정폭(width)으로 잠근다 — left 와 shrink-to-fit 이 서로 물려 너비가 흘러가던 문제 방지
    var mw = Math.min(menuEl.offsetWidth || 232, vw - 16);
    if (mw < 232 && vw - 16 >= 232) mw = 232;
    var left = Math.round(r.right - mw);
    if (left + mw > vw - 8) left = Math.round(vw - 8 - mw);
    if (left < 8) left = 8;
    var wanted = Math.min(menuEl.scrollHeight || 240, Math.max(200, vh - 76));
    var top = Math.round(r.bottom + 8);
    if (top + wanted > vh - 8) {
      var above = Math.round(r.top - 8 - wanted);
      top = above >= 8 ? above : Math.max(8, Math.round(vh - 8 - wanted));
    }
    menuEl.style.width = Math.round(mw) + "px";
    menuEl.style.left = left + "px";
    menuEl.style.top = top + "px";
    // 뷰포트 아래로 나가지 않게 실제 가용 높이로 제한 — 넘치면 메뉴 안부 스크롤로 맨 아래 항목까지 보인다.
    menuEl.style.maxHeight = Math.max(160, Math.round(vh - 8 - top)) + "px";
    menuEl.style.visibility = "visible";
  }

  function menuButton(cls, label, onClick, role) {
    var b = document.createElement("button");
    b.type = "button";
    b.className = cls || "aw-item";
    b.setAttribute("role", role || "menuitem");
    b.textContent = label;
    b.addEventListener("click", function (ev) {
      ev.preventDefault();
      onClick(ev);
    });
    return b;
  }

  function menuLink(href, label, cls, extra) {
    var a = document.createElement("a");
    a.className = cls || "aw-item";
    a.setAttribute("role", "menuitem");
    a.href = href;
    if (extra) extra(a);
    a.appendChild(el("span", "aw-dot"));
    a.appendChild(el("span", "aw-sp", label));
    return a;
  }

  function buildRoleTestBlock() {
    // 관리자 전용 — '역할 전환 테스트' 를 누르면 펼쳐지는 그리드(기본은 접힘).
    var s = state.session || {};
    var user = s.user || {};
    var box = el("div", "aw-roletest");
    box.hidden = true;
    var grid = el("div", "aw-sub");
    var current = testRole() || user.role || "";
    ROLES.forEach(function (role) {
      var b = menuButton("aw-role", roleLabel(role, true), function () {
        var next = testRole() === role ? "" : role;
        setTestRole(next);
        renderMenuItems();
        applyBadge();
        placeMenu();
      }, "menuitemradio");
      b.setAttribute("aria-checked", role === current ? "true" : "false");
      b.dataset.role = role;
      grid.appendChild(b);
    });
    box.appendChild(grid);

    // 각 역할 전용 화면으로 바로 가는 줄 — B2B 공급사·바이어는 같은 통합 MY(섹션만 선택)로 연다.
    var openRow = el("div", "aw-sub");
    ROLES.forEach(function (role) {
      var lbl = role === "supplier" ? t("roleOpenSupply") : role === "buyer" ? t("roleOpenBuy") : roleLabel(role, true) + " ↗";
      openRow.appendChild(menuLink(ROLE_HOME[role], lbl, "aw-item"));
    });
    box.appendChild(openRow);

    if (siteKey === "kamf") {
      var quick = el("div", "aw-quick");
      var mo = document.createElement("a");
      mo.href = "https://kamf.aidodo.kr/?mode=owner";
      mo.textContent = t("modeOwner");
      var mg = document.createElement("a");
      mg.href = "https://kamf.aidodo.kr/?mode=guest";
      mg.textContent = t("modeGuest");
      quick.appendChild(mo);
      quick.appendChild(mg);
      box.appendChild(quick);
    }
    return box;
  }

  function buildMenu() {
    var s = state.session || {};
    var user = s.user || {};
    var admin = ACCOUNT_MENU.isAdmin(s);   // bitcard1@gmail.com + 서버 isAdmin 만 true
    var frag = document.createDocumentFragment();

    var id = el("div", "aw-id");
    id.appendChild(el("b", null, shortName(user.name || user.email || "", nameMax) || "AIDODO"));
    var roleNow = (admin ? testRole() : "") || memberActiveRole(s.roles) || user.role || (s.roles || [])[0];
    if (!admin) {
      // 관리자가 아닌 계정에는 '관리자' 역할 배지를 절대 보여 주지 않는다.
      if (roleNow === "admin") roleNow = (s.roles || []).filter(function (r) { return r !== "admin"; })[0] || "customer";
    }
    id.appendChild(el("span", null, roleLabel(roleNow, admin)));
    frag.appendChild(id);

    // 통합회원 메뉴 단일 정본 — /account/ 페이지의 ☰ 서랍·상단 메뉴 밴드와 같은 ACCOUNT_MENU 를 그대로 그린다.
    var first = true;
    ACCOUNT_MENU.groups.forEach(function (g) {
      if (g.adminOnly && !admin) return;   // 관리자 전용 그룹은 관리자 계정이 아니면 DOM 에 아예 만들지 않는다
      if (!first) frag.appendChild(el("div", "aw-sep"));
      first = false;
      if (g.labelKey) frag.appendChild(el("div", "aw-sec", ACCOUNT_MENU.label(g.labelKey, lang)));
      g.items.forEach(function (item) {
        if (item.action === "logout") {
          var lo = menuButton("aw-item aw-out", ACCOUNT_MENU.label(item.key, lang), function () { doLogout(); });
          lo.setAttribute("data-menu-id", item.id);
          frag.appendChild(lo);
          return;
        }
        if (item.action === "roleTest") {
          // 관리자 전용 — 누르면 아래 역할 테스트 그리드가 펄쳐진다.
          var rtBtn = menuButton("aw-item aw-sp aw-roletest-toggle", ACCOUNT_MENU.label(item.key, lang), function () {
            var box = menuEl && menuEl.querySelector(".aw-roletest");
            if (!box) return;
            box.hidden = !box.hidden;
            rtBtn.setAttribute("aria-expanded", box.hidden ? "false" : "true");
            placeMenu();
          });
          rtBtn.setAttribute("aria-expanded", "false");
          rtBtn.setAttribute("data-menu-id", item.id);
          frag.appendChild(rtBtn);
          return;
        }
        var a = menuLink(item.href, ACCOUNT_MENU.label(item.key, lang));
        a.setAttribute("data-menu-id", item.id);
        if (item.tag) a.appendChild(el("span", "aw-tag", item.tag));
        frag.appendChild(a);
      });
      if (g.id === "admin" && admin) frag.appendChild(buildRoleTestBlock());
    });
    return frag;
  }

  function renderMenuItems() {
    if (!menuEl) return;
    while (menuEl.firstChild) menuEl.removeChild(menuEl.firstChild);
    menuEl.setAttribute("data-theme", theme);
    menuEl.appendChild(buildMenu());
  }

  function openMenu() {
    if (state.open) return;
    ensurePortal();
    if (!menuEl) {
      menuEl = el("div", "aw-menu");
      menuEl.setAttribute("role", "menu");
      menuEl.hidden = true;
      portalRoot.appendChild(menuEl);
    }
    renderMenuItems();
    state.open = true;
    instanceButtons().forEach(function (b) { b.setAttribute("aria-expanded", "true"); });
    placeMenu();
    document.addEventListener("click", onDocClick, true);
    document.addEventListener("keydown", onDocKey, true);
    window.addEventListener("scroll", placeMenu, true);
    window.addEventListener("resize", placeMenu, true);
    var first = menuEl.querySelector(".aw-item, .aw-role");
    if (first && window.matchMedia && window.matchMedia("(min-width:761px)").matches) {
      try { first.focus({ preventScroll: true }); } catch (e) { /* ignore */ }
    }
  }

  function applyBadge() {
    if (state.status !== "member") return;
    var s = state.session || {};
    var user = s.user || {};
    var admin = ACCOUNT_MENU.isAdmin(s);
    var role = (admin ? testRole() : "") || memberActiveRole(s.roles) || user.role || (s.roles || [])[0] || "customer";
    if (!admin && role === "admin") role = (s.roles || []).filter(function (r) { return r !== "admin"; })[0] || "customer";
    instances.forEach(function (inst) {
      var badge = inst.root.querySelector(".aw-rb");
      if (badge) {
        badge.textContent = roleLabel(role, admin);
        badge.hidden = false;
      }
    });
  }

  function instanceButtons() {
    var out = [];
    instances.forEach(function (inst) {
      var b = inst.root.querySelector(".aw-btn");
      if (b) out.push(b);
    });
    return out;
  }

  /* ---------- 폼 자동 채움 ----------
     로그인한 회원의 이름·이메일을 [data-aidodo-prefill] 칸에 넣는다.
     회사명은 내 세금계산서 정보(/v1/account/tax-profile)에서 읽어 한 번만 채운다(엔드포인트가 없으면 생략). */
  var companyCache = null;
  function fillField(node, value) {
    if (!node || !value) return false;
    if (String(node.value || "").trim()) return false;
    node.value = String(value);
    node.setAttribute("data-aidodo-prefilled", "1");
    try {
      node.dispatchEvent(new Event("input", { bubbles: true }));
      node.dispatchEvent(new Event("change", { bubbles: true }));
    } catch (e) { /* ignore */ }
    return true;
  }
  function storedCompany() {
    if (companyCache !== null) return companyCache;
    try { companyCache = sessionStorage.getItem("aidodo.sso.company") || ""; } catch (e) { companyCache = ""; }
    return companyCache;
  }
  function loadCompany() {
    if (storedCompany()) return Promise.resolve(storedCompany());
    return sessionFetch(API + "/v1/account/tax-profile", { method: "GET" }).then(function (r) {
      var name = (r.data && r.data.profile && r.data.profile.companyName) || "";
      if (name) {
        companyCache = name;
        try { sessionStorage.setItem("aidodo.sso.company", name); } catch (e) { /* ignore */ }
      }
      return name;
    }).catch(function () { return ""; });
  }
  function prefillFields(session) {
    if (!session || !session.authenticated) return;
    var user = session.user || {};
    var nodes = document.querySelectorAll("[data-aidodo-prefill]");
    if (!nodes.length) return;
    var companyNodes = [];
    for (var i = 0; i < nodes.length; i++) {
      var node = nodes[i];
      if (node.getAttribute("data-aidodo-prefilled") === "1") continue;
      var kind = String(node.getAttribute("data-aidodo-prefill") || "").toLowerCase();
      if (kind === "name") fillField(node, user.name || "");
      else if (kind === "email") fillField(node, user.email || "");
      else if (kind === "company") companyNodes.push(node);
    }
    if (companyNodes.length) {
      var apply = function (name) { companyNodes.forEach(function (n) { fillField(n, name); }); };
      var known = storedCompany();
      if (known) apply(known);
      else loadCompany().then(apply);
    }
  }

  function updateDrawerLinks() {
    var member = state.status === "member";
    var links = document.querySelectorAll("a[data-aidodo-drawer-link]");
    for (var i = 0; i < links.length; i++) {
      var a = links[i];
      a.setAttribute("href", member ? ACCOUNT_URL : withNext(ACCOUNT_URL));
      a.setAttribute("data-aidodo-state", member ? "member" : "guest");
    }
    /* 로그인한 회원에게만 보이면 되는 영역 — 사이트가 data-aidodo-member-only 로 표시한다 */
    var only = document.querySelectorAll("[data-aidodo-member-only]");
    for (var j = 0; j < only.length; j++) {
      only[j].hidden = !member;
      only[j].setAttribute("data-aidodo-state", member ? "member" : "guest");
    }
  }

  function paint() {
    if (!instances.length) return;
    instances.forEach(function (inst) { paintInstance(inst); });
  }

  function paintInstance(inst) {
    var root = inst.root;
    var box = root.querySelector(".aw-root");
    while (box.firstChild) box.removeChild(box.firstChild);

    if (state.status === "loading") {
      var ph = el("span", "aw-ph");
      ph.setAttribute("aria-hidden", "true");
      ph.setAttribute("title", t("loading"));
      box.appendChild(ph);
      return;
    }

    if (state.status === "guest") {
      var a = document.createElement("a");
      a.className = "aw-btn";
      a.href = withNext(ACCOUNT_URL);
      a.setAttribute("aria-label", t("loginAria"));
      a.innerHTML = USER_ICON + '<span class="aw-lbl">' + esc(t("login")) + "</span>";
      box.appendChild(a);
      return;
    }

    var s = state.session || {};
    var user = s.user || {};
    var btn = document.createElement("button");
    btn.type = "button";
    btn.className = "aw-btn";
    btn.setAttribute("aria-haspopup", "menu");
    btn.setAttribute("aria-expanded", state.open ? "true" : "false");
    btn.setAttribute("aria-label", t("menuAria") + " · " + (user.name || user.email || ""));
    btn.innerHTML =
      '<span class="aw-av" aria-hidden="true">' + esc(initialsOf(user.name, user.email) || user.initials || "") + "</span>" +
      '<span class="aw-nm">' + esc(shortName(user.name || user.email || "", nameMax)) + "</span>" +
      (siteMyLabel() ? '<span class="aw-my">' + esc(siteMyLabel()) + "</span>" : "") +
      '<span class="aw-rb"></span>' + CARET;
    btn.addEventListener("click", function (ev) {
      ev.preventDefault();
      ev.stopPropagation();
      if (state.open) closeMenu(false);
      else { activeRoot = root; openMenu(); }
    });
    btn.addEventListener("keydown", function (ev) {
      if (ev.key === "ArrowDown" && !state.open) {
        ev.preventDefault();
        activeRoot = root;
        openMenu();
      }
    });
    box.appendChild(btn);
    applyBadge();
  }

  /* ---------- 세션 ---------- */
  function sessionFetch(url, options, ms) {
    var opts = options || {};
    opts.credentials = "include";
    opts.cache = "no-store";
    opts.headers = Object.assign({ Accept: "application/json" }, opts.headers || {});
    var controller = null;
    var timer = null;
    if (typeof AbortController !== "undefined") {
      controller = new AbortController();
      opts.signal = controller.signal;
      timer = setTimeout(function () { try { controller.abort(); } catch (e) { /* ignore */ } }, ms || SESSION_TIMEOUT);
    }
    return fetch(url, opts).then(function (res) {
      if (timer) clearTimeout(timer);
      return res.text().then(function (text) {
        var data = null;
        try { data = text ? JSON.parse(text) : null; } catch (e) { data = null; }
        return { status: res.status, ok: res.ok, data: data };
      });
    }, function (err) {
      if (timer) clearTimeout(timer);
      throw err;
    });
  }

  function applySession(session) {
    if (session && session.authenticated) {
      state.session = session;
      state.status = "member";
      writeCache(session);
    } else {
      state.session = null;
      state.status = "guest";
      writeCache(null);
    }
    state.verified = true;
    paint();
    updateDrawerLinks();
    prefillFields(state.session);
    try {
      document.dispatchEvent(new CustomEvent("aidodo:account", { detail: { status: state.status, session: state.session, verified: true } }));
    } catch (e) { /* ignore */ }
  }

  function loadSession() {
    return sessionFetch(API + "/v1/account/session?probe=1", { method: "GET" }).then(function (r) {
      if (r.status === 200 && r.data && r.data.authenticated) {
        applySession(r.data);
      } else if (r.status === 200 && r.data && r.data.authenticated === false) {
        // ?probe=1 은 미로그인도 200 이다 — 캐시가 남아 있어도 즉시 미로그인으로 내린다.
        applySession(null);
      } else if (r.status === 401 || r.status === 403) {
        applySession(null);
      } else {
        // 서버 장애(503 등) — 캐시가 있으면 회원 상태를 유지하고, 없으면 로그인 버튼을 보여 준다.
        if (state.status !== "member") applySession(null);
      }
      return state.session;
    }).catch(function () {
      if (state.status !== "member") applySession(null);
      return state.session;
    });
  }

  function doLogout() {
    if (state.busy) return;
    state.busy = true;
    closeMenu(false);
    try { sessionStorage.removeItem(ROLE_KEY); } catch (e) { /* ignore */ }
    sessionFetch(API + "/v1/auth/logout", { method: "POST" }).then(function () {
      state.busy = false;
      try { localStorage.removeItem("aidodo.sso.session"); } catch (e) { /* 다른 도메인·무시 */ }
      applySession(null);
    }).catch(function () {
      state.busy = false;
      applySession(null);
    });
  }

  /* ---------- 초기화 ---------- */
  function boot() {
    /* 정적 로그인 폴백 — 스크립트가 뜨기 전 첫 로딩에서도 /account/ 로 바로 갈 수 있게 HTML 에 둔 링크.
       위젯이 실제로 부팅하면 중복을 막기 위해 걷어낸다(스크립트가 막히면 링크는 그대로 남는다). */
    try {
      var fbs = document.querySelectorAll("[data-aidodo-fallback]");
      for (var fi = 0; fi < fbs.length; fi++) {
        if (fbs[fi].parentNode) fbs[fi].parentNode.removeChild(fbs[fi]);
      }
    } catch (e) { /* ignore */ }

    hosts = Array.prototype.slice.call(document.querySelectorAll("[data-aidodo-account]"));
    if (!hosts.length) return;
    var host = hosts[0];

    var attrSite = String(host.getAttribute("data-site") || "").trim().toLowerCase();
    if (SITES[attrSite]) siteKey = attrSite;
    else {
      var h = location.hostname.toLowerCase();
      if (/^b2b\./.test(h)) siteKey = "b2b";
      else if (/^cloud\./.test(h)) siteKey = "cloud";
      else if (/^bpo\./.test(h)) siteKey = "bpo";
      else if (/^pay\./.test(h)) siteKey = "pay";
      else if (/^kamf\./.test(h)) siteKey = "kamf";
      else if (/^pro\./.test(h)) siteKey = "pro";
      else if (/^showcase\./.test(h)) siteKey = "showcase";
      else siteKey = "aidodo";
    }
    theme = String(host.getAttribute("data-theme") || "light").toLowerCase() === "dark" ? "dark" : "light";
    nameMax = Math.max(4, Math.min(24, parseInt(host.getAttribute("data-name-max"), 10) || 10));

    instances = hosts.map(function (node) {
      var site = String(node.getAttribute("data-site") || "").trim().toLowerCase();
      node.setAttribute("data-aidodo-site", SITES[site] ? site : siteKey);
      var nodeTheme = String(node.getAttribute("data-theme") || theme).toLowerCase() === "dark" ? "dark" : "light";
      node.setAttribute("data-theme", nodeTheme);
      var shadow = node.shadowRoot || node.attachShadow({ mode: "open" });
      if (!shadow.querySelector(".aw-root")) {
        var style = document.createElement("style");
        style.textContent = CSS;
        var wrap = el("div", "aw-root");
        shadow.appendChild(style);
        shadow.appendChild(wrap);
      }
      return { host: node, root: shadow };
    });

    var cached = readCache();
    if (cached) {
      state.session = cached;
      state.status = "member";
    }
    paint();
    updateDrawerLinks();
    if (cached) prefillFields(cached);

    loadSession();

    // 사이트 언어 변경을 따라간다 — html lang/data-lang 변화, 언어 버튼 클릭, 'aidodo:lang' 이벤트
    var updateLang = function () {
      var next = pickLang();
      if (next === lang) return;
      lang = next;
      instances.forEach(function (inst) {
        var lbl = inst.root.querySelector(".aw-lbl");
        if (lbl) lbl.textContent = t("login");
        var a = inst.root.querySelector("a.aw-btn");
        if (a) a.setAttribute("aria-label", t("loginAria"));
        var btn = inst.root.querySelector("button.aw-btn");
        if (btn) btn.setAttribute("aria-label", t("menuAria"));
      });
      if (state.open) renderMenuItems();
      else if (state.status === "member") applyBadge();
    };
    try {
      var mo = new MutationObserver(updateLang);
      mo.observe(document.documentElement, { attributes: true, attributeFilter: ["lang", "data-lang"] });
    } catch (e) { /* ignore */ }
    document.addEventListener("aidodo:lang", function () { setTimeout(updateLang, 0); });
    document.addEventListener("click", function (ev) {
      var tgt = ev.target && ev.target.closest ? ev.target.closest("[data-lang], .lang-btn") : null;
      if (tgt) setTimeout(updateLang, 60);
    }, true);
    window.addEventListener("storage", function (ev) {
      if (ev && ev.key) updateLang();
    });

    // 관리자 역할 테스트 값은 새로 열 때 그대로 이어진다.
    if (testRole()) document.documentElement.setAttribute("data-aidodo-role", testRole());

    /* bfcache 로 돌아온 페이지(뒤로가기 등)는 세션이 옛 것일 수 있다 — 서버 확인을 다시 한다. */
    window.addEventListener("pageshow", function (ev) {
      if (ev && ev.persisted) loadSession();
    });
    document.addEventListener("visibilitychange", function () {
      if (document.visibilityState === "visible" && state.status !== "loading") loadSession();
    });
  }

  function api() {
    return {
      refresh: function () { return loadSession(); },
      getSession: function () { return state.session; },
      status: function () { return state.status; },
      isVerified: function () { return state.verified === true; },
      logout: doLogout,
      setLang: function (value) {
        var v = normLang(value);
        if (v) { lang = v; if (state.open) renderMenuItems(); }
        return lang;
      },
      prefill: function () { prefillFields(state.session); },
      apiBase: API
    };
  }

  window.aidodoAccount = api();

  if (document.readyState === "loading") {
    document.addEventListener("DOMContentLoaded", boot);
  } else {
    boot();
  }
})();
