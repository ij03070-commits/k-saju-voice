/* Instant feedback on a checkout press — no popup, no embedded page.
 *
 * The buy links stay plain one-step Gumroad links (?wanted=true, talisman
 * option / kwish, ksession, kcouple...) that open in their own tab. This script
 * only makes the press visible at once: the button says "Opening secure
 * checkout…" and a small status line names the ways to pay, so a slow Gumroad
 * page never looks like a dead button. It never cancels or delays the link —
 * the href, target and every parameter go out exactly as the server built them.
 *
 * Clicks are counted by track.js, which loads before this script.
 */
(function () {
  "use strict";

  var METHODS = "Apple Pay · Google Pay · Card · PayPal";
  var NOTE = "Opening secure checkout (" + METHODS + ")…";
  var BUTTON_TEXT = "Opening secure checkout…";
  var RESTORE_MS = 8000;

  var activeLink = null, activeHtml = null, timer = null;
  var toast = null;

  function isGumroadCheckout(href) {
    try {
      var url = new URL(href, window.location.href);
      if (url.protocol !== "https:") return false;
      var host = url.hostname.toLowerCase();
      var gumroadHost = host === "gumroad.com" || host.slice(-12) === ".gumroad.com"
        || host === "pay.ksajuvoice.com";
      if (!gumroadHost) return false;
      return url.pathname.indexOf("/l/") === 0;
    } catch (e) {
      return false;
    }
  }

  function ensureToast() {
    if (toast) return toast;
    toast = document.createElement("div");
    toast.className = "pay-open-toast";
    toast.id = "payOpenToast";
    toast.setAttribute("role", "status");
    toast.setAttribute("aria-live", "polite");
    toast.hidden = true;
    document.body.appendChild(toast);
    return toast;
  }

  function restore() {
    clearTimeout(timer);
    timer = null;
    if (activeLink) {
      if (activeHtml !== null) activeLink.innerHTML = activeHtml;
      activeLink.classList.remove("is-opening");
      activeLink.removeAttribute("aria-busy");
    }
    activeLink = null;
    activeHtml = null;
    if (toast) toast.hidden = true;
  }

  function show(link) {
    restore();
    activeLink = link;
    activeHtml = link.innerHTML;
    link.classList.add("is-opening");
    link.setAttribute("aria-busy", "true");
    link.textContent = BUTTON_TEXT;
    var note = ensureToast();
    note.textContent = NOTE;
    note.hidden = false;
    timer = setTimeout(restore, RESTORE_MS);
  }

  document.addEventListener("click", function (event) {
    if (event.button !== 0 || event.metaKey || event.ctrlKey || event.shiftKey || event.altKey) return;
    var node = event.target;
    if (!node || !node.closest) return;
    var link = node.closest("a[href]");
    if (!link) return;
    if (link.getAttribute("data-checkout-feedback") === "off") return;
    if (!isGumroadCheckout(link.getAttribute("href") || "")) return;
    // Nothing is prevented or delayed: the link opens exactly as it always did.
    show(link);
  }, true);

  // Back/forward cache restores the page with the old DOM: never leave a button
  // frozen on "Opening…".
  window.addEventListener("pageshow", function (event) {
    if (event.persisted) restore();
  });
})();
