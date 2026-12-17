// FACTORY owner dashboard: tiny progressive enhancement. Pages work without it.
(function () {
  "use strict";
  // Confirm destructive or irreversible actions (STOP, resume, reject, rotate token).
  document.addEventListener("submit", function (e) {
    var btn = e.submitter || document.activeElement;
    var msg = (btn && btn.getAttribute && btn.getAttribute("data-confirm")) || e.target.getAttribute("data-confirm");
    if (msg && !window.confirm(msg)) { e.preventDefault(); return; }
    // a revision request needs a note: catch it before the round trip
    if (btn && btn.value === "revise") {
      var note = e.target.querySelector("textarea[name=note]");
      if (note && !note.value.trim()) { e.preventDefault(); note.focus(); note.placeholder = "Write what to change first"; }
    }
  });
  // Copy buttons: navigator.clipboard where allowed (HTTPS / localhost), else select the text so the
  // iOS "Copy" callout appears.
  function selectText(el) {
    var r = document.createRange(); r.selectNodeContents(el);
    var s = window.getSelection(); s.removeAllRanges(); s.addRange(r);
  }
  document.addEventListener("click", function (e) {
    var b = e.target.closest ? e.target.closest("button.copy") : null;
    if (!b) return;
    var el = document.getElementById(b.getAttribute("data-copy"));
    if (!el) return;
    var text = el.innerText;
    function ok() { b.classList.add("done"); b.textContent = "Copied"; setTimeout(function () { b.classList.remove("done"); b.textContent = "Copy"; }, 1600); }
    function fallback() { selectText(el); b.textContent = "Selected"; setTimeout(function () { b.textContent = "Copy"; }, 2500); }
    if (navigator.clipboard && window.isSecureContext) { navigator.clipboard.writeText(text).then(ok, fallback); }
    else { fallback(); }
  });
  // Status page refreshes itself every 60 s while visible (data is cheap: local status() calls only).
  var r = document.body.getAttribute("data-refresh");
  if (r) {
    setInterval(function () { if (document.visibilityState === "visible") location.reload(); }, parseInt(r, 10) * 1000);
  }
  if ("serviceWorker" in navigator && window.isSecureContext) {
    navigator.serviceWorker.register("/sw.js", { scope: "/" }).catch(function () {});
  }
})();
