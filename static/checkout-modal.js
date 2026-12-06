/* Checkout that stays on this page.
 *
 * Gumroad's own checkout is the only place a card is typed: this script puts
 * Gumroad's hosted checkout page (?wanted=true&overlay=true) in an iframe on
 * top of K-Fortune, so the reader never leaves the reading.
 *
 * Why not gumroad.js: its current overlay bundle (assets.gumroad.com/js/
 * gumroad-bundle.js) refuses to overlay any link that carries ?wanted=true — it
 * rewrites the href and lets the browser navigate away instead — and with
 * wanted removed it opens the product page (the "I want this!" screen) first.
 * The requirement here is one tap to the card form, so the modal embeds the
 * checkout URL directly. The anchor's href is untouched: with JavaScript off,
 * blocked, or a middle-click, the link still goes straight to Gumroad.
 *
 * Payment completes on Gumroad, which redirects the iframe to /thanks; that
 * redirect is caught and the whole page follows it, so the existing
 * link-issued-on-/thanks flow keeps working.
 */
(function () {
  "use strict";

  var LINK_SELECTOR = "a[data-track='checkout']";
  var modal = null;
  var sheet = null;
  var frame = null;
  var status = null;
  var fallback = null;
  var closeBtn = null;
  var lastFocus = null;
  var slowTimer = null;

  function gumroadHref(href) {
    try {
      var url = new URL(href, window.location.href);
      return /(^|\.)gumroad\.com$/i.test(url.hostname) && url.pathname.indexOf("/l/") === 0
        ? url
        : null;
    } catch (e) {
      return null;
    }
  }

  function checkoutEmbedUrl(url) {
    // Gumroad's checkout, not its product page: wanted=true skips the product
    // description and overlay=true keeps it in the modal frame.
    url.searchParams.set("wanted", "true");
    url.searchParams.set("overlay", "true");
    url.searchParams.set("referrer", window.location.href);
    return url.toString();
  }

  function el(tag, className, text) {
    var node = document.createElement(tag);
    if (className) node.className = className;
    if (text) node.textContent = text;
    return node;
  }

  function build() {
    if (modal) return;

    modal = el("div", "kf-co");
    modal.id = "kfCheckoutModal";
    modal.setAttribute("hidden", "");
    modal.setAttribute("role", "presentation");

    var backdrop = el("div", "kf-co-backdrop");
    backdrop.setAttribute("data-kf-co-close", "");
    backdrop.setAttribute("aria-hidden", "true");

    sheet = el("section", "kf-co-sheet");
    sheet.setAttribute("role", "dialog");
    sheet.setAttribute("aria-modal", "true");
    sheet.setAttribute("aria-labelledby", "kfCoTitle");

    var head = el("header", "kf-co-head");
    var titles = el("div", "kf-co-titles");
    var brand = el("span", "kf-co-brand", "Secure checkout · Gumroad");
    var title = el("h2", "kf-co-title", "Complete your payment");
    title.id = "kfCoTitle";
    titles.appendChild(brand);
    titles.appendChild(title);

    closeBtn = el("button", "kf-co-close");
    closeBtn.type = "button";
    closeBtn.setAttribute("aria-label", "Close checkout");
    closeBtn.setAttribute("data-kf-co-close", "");
    closeBtn.innerHTML = "<span aria-hidden=\"true\">&#215;</span>";

    head.appendChild(titles);
    head.appendChild(closeBtn);

    var body = el("div", "kf-co-body");
    status = el("div", "kf-co-status");
    status.setAttribute("role", "status");
    var spinner = el("span", "kf-co-spinner");
    spinner.setAttribute("aria-hidden", "true");
    status.appendChild(spinner);
    status.appendChild(el("span", "", "Opening the secure payment form…"));

    frame = el("iframe", "kf-co-frame");
    frame.setAttribute("title", "Gumroad checkout — enter your email and card");
    frame.setAttribute("allow", "payment *; clipboard-write *");
    frame.setAttribute("referrerpolicy", "no-referrer-when-downgrade");
    frame.setAttribute("loading", "eager");

    body.appendChild(status);
    body.appendChild(frame);

    var foot = el("footer", "kf-co-foot");
    foot.appendChild(el("span", "kf-co-foot-note", "Final sale · your card never touches K-Fortune."));
    fallback = el("a", "kf-co-newtab", "Open in a new tab");
    fallback.target = "_blank";
    fallback.rel = "noopener";
    foot.appendChild(fallback);

    sheet.appendChild(head);
    sheet.appendChild(body);
    sheet.appendChild(foot);
    modal.appendChild(backdrop);
    modal.appendChild(sheet);
    document.body.appendChild(modal);

    frame.addEventListener("load", onFrameLoad);
    modal.addEventListener("click", function (event) {
      var target = event.target;
      if (target && target.closest && target.closest("[data-kf-co-close]")) close();
    });
    document.addEventListener("keydown", function (event) {
      if (event.key === "Escape" && !modal.hidden) {
        event.preventDefault();
        close();
      }
    });
  }

  function onFrameLoad() {
    if (!frame || !frame.src || frame.src === "about:blank") return;
    // A Gumroad page stays cross-origin and throws here; our own /thanks after
    // payment is same-origin and is handed to the page itself.
    try {
      var loc = frame.contentWindow.location;
      if (loc.origin === window.location.origin && loc.pathname === "/thanks") {
        var target = loc.href;
        close();
        window.location.href = target;
        return;
      }
    } catch (e) { /* still on Gumroad — that is the normal case */ }
    if (status) status.hidden = true;
    clearTimeout(slowTimer);
  }

  function open(href) {
    build();
    var url = gumroadHref(href);
    if (!url) return false;

    lastFocus = document.activeElement;
    fallback.href = url.toString();
    status.hidden = false;
    frame.src = "about:blank";
    frame.src = checkoutEmbedUrl(url);
    modal.hidden = false;
    document.documentElement.classList.add("kf-co-lock");
    document.body.classList.add("kf-co-lock");

    clearTimeout(slowTimer);
    slowTimer = setTimeout(function () {
      if (status && !status.hidden) {
        status.textContent = "Still loading. If the form does not appear, open it in a new tab.";
      }
    }, 15000);

    // Move focus into the dialog without stealing it from a screen reader.
    setTimeout(function () {
      if (closeBtn) closeBtn.focus({ preventScroll: true });
    }, 0);
    return true;
  }

  function close() {
    if (!modal || modal.hidden) return;
    modal.hidden = true;
    clearTimeout(slowTimer);
    document.documentElement.classList.remove("kf-co-lock");
    document.body.classList.remove("kf-co-lock");
    if (frame) frame.src = "about:blank";
    if (lastFocus && lastFocus.focus) lastFocus.focus({ preventScroll: true });
    lastFocus = null;
  }

  document.addEventListener("click", function (event) {
    var node = event.target;
    if (!node || !node.closest) return;
    var link = node.closest(LINK_SELECTOR);
    if (!link) return;
    if (link.getAttribute("data-checkout-modal") === "off") return;
    if (event.defaultPrevented || event.button !== 0) return;
    if (event.metaKey || event.ctrlKey || event.shiftKey || event.altKey) return;
    var href = link.getAttribute("href") || "";
    if (!gumroadHref(href)) return;              // "#pricing" and other fallbacks
    if (open(href)) event.preventDefault();
  });
})();
