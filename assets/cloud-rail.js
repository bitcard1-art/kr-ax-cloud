/* AX Cloud — 좌측 테마 레일(모바일 ☰ 서랍) 토글. 2026-12-17.
   b2b.aidodo.kr · bpo.aidodo.kr 과 같은 문법. 데스크톱(1120px+)에서는 레일이 고정이므로
   이 스크립트가 하는 일은 없다. */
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
    if (first && window.innerWidth < 1120) { try { first.focus({ preventScroll: true }); } catch (e) {} }
  }
  function close() {
    body.classList.remove("rail-open");
    sync();
  }
  function toggle() { isOpen() ? close() : open(); }

  toggles.forEach(function (b) { b.addEventListener("click", toggle); });
  closers.forEach(function (b) { b.addEventListener("click", close); });
  document.addEventListener("keydown", function (e) {
    if (e.key === "Escape" && isOpen()) close();
  });
  /* 서랍에서 메뉴를 누르면 닫는다 — 같은 페이지 안 앵커(#packages)도 포함. */
  rail.addEventListener("click", function (e) {
    var a = e.target && e.target.closest ? e.target.closest("a") : null;
    if (a && window.innerWidth < 1120) close();
  });
  /* 화면이 넓어지면 서랍 상태를 지운다. */
  var mq = window.matchMedia("(min-width:1120px)");
  var onChange = function () { if (mq.matches) close(); };
  if (mq.addEventListener) mq.addEventListener("change", onChange);
  else if (mq.addListener) mq.addListener(onChange);
  sync();
})();
