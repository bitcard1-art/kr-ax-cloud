/* cloud.aidodo.kr/bpo/ — 정적 호스팅 부트스트랩 (AI BPO 관제 콘솔 · PRD-BPO-01)
 *
 * 산출물(kr-ai-bpo/web 빌드)은 백엔드와 같은 오리진에서 쓰도록 /api/v1/bpo/... 상대경로를 부른다.
 * GitHub Pages 에는 백엔드가 없으므로, 여기서 API 호출만 https://api.aidodo.kr/v1/bpo-suite 로 넘긴다.
 *   · API 주소: window.__BPO_API_BASE__ → localStorage(aidodo.bpo.apiBase) → meta[bpo-api-base] → 기본값
 *   · 테넌트: ?tenant=<slug> 가 있으면 그 값, 없으면 기본 krsys-demo (krbpo.tenant 에 저장)
 *   · 백엔드가 아직 안 떴으면 화면 위에 한 줄로 정직하게 알린다(화면·라우팅은 그대로 동작).
 * 소스(kr-ai-bpo)는 건드리지 않는다 — 재빌드 방법은 DEPLOY_STATUS.md 참고.
 */
(function () {
  "use strict";

  var DEFAULT_BASE = "https://api.aidodo.kr/v1/bpo-suite";
  var DEFAULT_TENANT = "krsys-demo";
  var BASE_KEY = "aidodo.bpo.apiBase";
  var TENANT_KEY = "krbpo.tenant";

  function trimBase(value) {
    return String(value || "").trim().replace(/\/+$/, "");
  }

  function resolveBase() {
    try {
      if (typeof window.__BPO_API_BASE__ === "string" && window.__BPO_API_BASE__.trim()) {
        return trimBase(window.__BPO_API_BASE__);
      }
    } catch (e) {}
    try {
      var stored = localStorage.getItem(BASE_KEY);
      if (stored && stored.trim()) return trimBase(stored);
    } catch (e) {}
    var meta = document.querySelector('meta[name="bpo-api-base"]');
    var content = meta && meta.getAttribute("content");
    return content ? trimBase(content) : DEFAULT_BASE;
  }

  var BASE = resolveBase();
  try {
    window.__BPO_API_BASE__ = BASE;
  } catch (e) {}

  function queryTenant() {
    try {
      return (new URLSearchParams(window.location.search).get("tenant") || "").trim();
    } catch (e) {
      return "";
    }
  }

  (function seedTenant() {
    var slug = queryTenant();
    try {
      if (slug) localStorage.setItem(TENANT_KEY, slug);
      else if (!localStorage.getItem(TENANT_KEY)) localStorage.setItem(TENANT_KEY, DEFAULT_TENANT);
    } catch (e) {}
  })();

  /* ── /api/... 만 스위트 주소로 넘긴다(다른 상대경로·절대 URL 은 그대로) ── */
  function mapPath(url) {
    if (typeof url !== "string") return null;
    if (url.indexOf("/api/") !== 0) return null;
    return BASE + url;
  }

  var nativeFetch = window.fetch ? window.fetch.bind(window) : null;
  if (nativeFetch) {
    window.fetch = function (input, init) {
      try {
        if (typeof input === "string") {
          var mapped = mapPath(input);
          return nativeFetch(mapped || input, init);
        }
        if (window.Request && input instanceof window.Request) {
          var parsed = new URL(input.url, window.location.href);
          if (parsed.origin === window.location.origin) {
            var mappedRequest = mapPath(parsed.pathname + parsed.search);
            if (mappedRequest) return nativeFetch(new window.Request(mappedRequest, input));
          }
        }
      } catch (e) {}
      return nativeFetch(input, init);
    };
  }

  /* ── 백엔드 상태 한 줄 안내(응답이 정상이면 아예 그리지 않는다) ── */
  var notice = null;

  function hideNotice() {
    if (notice && notice.parentNode) notice.parentNode.removeChild(notice);
    notice = null;
  }

  function showNotice() {
    if (notice || !document.body) return;
    notice = document.createElement("div");
    notice.id = "bpoApiNotice";
    notice.setAttribute("role", "status");
    notice.style.cssText = [
      "display:flex",
      "flex-wrap:wrap",
      "align-items:center",
      "justify-content:center",
      "gap:8px",
      "padding:7px 12px",
      "background:#FEF3C7",
      "border-bottom:1px solid #E7C97F",
      "color:#6B4E12",
      "font:600 12.5px/1.5 -apple-system,BlinkMacSystemFont,'Apple SD Gothic Neo','Malgun Gothic',sans-serif",
      "text-align:center",
      "z-index:60",
      "position:relative",
    ].join(";");

    var text = document.createElement("span");
    text.textContent =
      "백엔드 준비 중 — " + BASE.replace(/^https?:\/\//, "") + " 이 아직 응답하지 않습니다. 화면·라우팅은 정상이고, 백엔드가 뜨면 시연 로그인이 열립니다.";

    var retry = document.createElement("button");
    retry.type = "button";
    retry.textContent = "다시 확인";
    retry.style.cssText =
      "appearance:none;border:1px solid #C9A64B;background:#fff;color:#6B4E12;font:700 12px/1 inherit;padding:6px 10px;border-radius:8px;cursor:pointer;min-height:28px;";
    retry.addEventListener("click", function () {
      retry.disabled = true;
      retry.textContent = "확인 중…";
      checkHealth();
    });

    notice.appendChild(text);
    notice.appendChild(retry);
    document.body.insertBefore(notice, document.body.firstChild);
  }

  function checkHealth() {
    if (!nativeFetch) return;
    nativeFetch(BASE + "/health", { headers: { accept: "application/json" } })
      .then(function (response) {
        return response
          .json()
          .catch(function () {
            return null;
          })
          .then(function (payload) {
            var ok = response.ok && (!payload || payload.ok !== false);
            return { ok: ok, payload: payload };
          });
      })
      .then(function (result) {
        if (result.ok) {
          hideNotice();
          return;
        }
        showNotice();
        var button = notice && notice.querySelector("button");
        if (button) {
          button.disabled = false;
          button.textContent = "다시 확인";
        }
      })
      .catch(function () {
        showNotice();
        var button = notice && notice.querySelector("button");
        if (button) {
          button.disabled = false;
          button.textContent = "다시 확인";
        }
      });
  }

  function start() {
    try {
      window.__BPO_API_BASE__ = BASE;
    } catch (e) {}
    checkHealth();
  }

  if (document.readyState === "loading") document.addEventListener("DOMContentLoaded", start);
  else start();
})();
