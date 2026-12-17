/* AX Cloud — 좌측 테마 메뉴 ☰ 서랍 토글. 2026-12-17.
   b2b.aidodo.kr · bpo.aidodo.kr 과 같은 문법이되, 이 사이트는 **모든 화면 폭에서 접힘이 기본**이다
   (의장 지시 2026-12-17). ☰ 를 누르면 왼쪽에서 서랍이 열리고, 바깥(베일)·✕·ESC·메뉴 클릭에서 닫힌다. */
(function () {
  "use strict";

  var body = document.body;
  var rail = document.getElementById("axRail");
  if (!rail) return;
  if (body.className.indexOf("has-rail") < 0) body.className = (body.className + " has-rail").trim();

  var toggles = Array.prototype.slice.call(document.querySelectorAll("[data-rail-open]"));
  var closers = Array.prototype.slice.call(document.querySelectorAll("[data-rail-close]"));
  var veil = document.querySelector(".rail-veil");

  function isOpen() { return body.classList.contains("rail-open"); }
  function sync() {
    toggles.forEach(function (b) { b.setAttribute("aria-expanded", isOpen() ? "true" : "false"); });
    if (veil) veil.hidden = !isOpen();
  }
  function open() {
    body.classList.add("rail-open");
    sync();
    var first = rail.querySelector(".rail-a[aria-current='page']") || rail.querySelector(".rail-a");
    if (first) { try { first.focus({ preventScroll: true }); } catch (e) {} }
  }
  function close() {
    body.classList.remove("rail-open");
    sync();
    var last = document.activeElement;
    if (last && rail.contains(last)) {
      var t = toggles[0];
      if (t) { try { t.focus({ preventScroll: true }); } catch (e) {} }
    }
  }
  function toggle() { isOpen() ? close() : open(); }

  toggles.forEach(function (b) { b.addEventListener("click", toggle); });
  closers.forEach(function (b) { b.addEventListener("click", close); });
  document.addEventListener("keydown", function (e) {
    if (e.key === "Escape" && isOpen()) close();
  });
  /* 서랍 안에서 메뉴를 누르면 닫는다 — 같은 페이지 안 앵커(#packages)도 포함. */
  rail.addEventListener("click", function (e) {
    var a = e.target && e.target.closest ? e.target.closest("a") : null;
    if (a) close();
  });
  sync();
})();
