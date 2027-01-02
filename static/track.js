/* One anonymous counter for the buttons that leave for the payment page.
 *
 * The Gumroad link is the buyer's own path — this script never touches where it
 * points, never blocks it and never waits for a reply. It only tells the server
 * that the button was pressed, so "no visitors" can be told apart from "visitors
 * who never reach the checkout". The page itself never asks anything of the
 * server for the checkout: the link is already Gumroad's own address, and the
 * browser opens it in a new tab.
 *
 * What is sent: the word "checkout_click", "extend_checkout_click" or
 * "talisman_checkout_click", and — for a buy press — one of a handful of page
 * names ("home", "calculator", …) so the click can be told apart by page. No
 * address, no id, no click coordinates, no referrer, nothing typed anywhere.
 *
 * Each one is counted once per session. Two buttons that both lead to Gumroad,
 * a double tap, a page that re-renders the link under the finger — all of those
 * are one person deciding once, and the number is meant to be people, not taps.
 */
(function () {
  "use strict";

  var ENDPOINT = "/api/track";
  // Which button was pressed — the first reading, five more minutes, or a charm.
  var EVENTS = {
    "checkout": "checkout_click",
    "extend-checkout": "extend_checkout_click",
    "talisman-checkout": "talisman_checkout_click",
    "demo-chat": "demo_chat_click",
    "top-cta": "top_cta_click"
  };

  // 2027-01-02 UX funnel (P1–P3): the steps before a chart exists. Each is one
  // anonymous count per session, the same word the server whitelists, and the
  // page's own short token (never the address) rides along like a buy press.
  var FUNNEL = { "hook_dob_focus": 1, "dob_sheet_open": 1, "sample_chart_open": 1, "top_cta_click": 1 };
  window.ksTrackOnce = function (name) {
    if (!FUNNEL[name]) return;
    if (!firstOfItsKind(name)) return;
    send(name);
  };

  // The session's own record of what was already counted, kept in the tab's
  // sessionStorage and thrown away with it. Nothing here identifies the visitor:
  // it is a local list of three possible words.
  var SEEN_PREFIX = "kf-sent:";

  function firstOfItsKind(name) {
    try {
      if (window.sessionStorage.getItem(SEEN_PREFIX + name)) return false;
      window.sessionStorage.setItem(SEEN_PREFIX + name, "1");
      return true;
    } catch (e) {
      // A blocked or full storage must never cost a real count: send it.
      return true;
    }
  }

  // The page's own short name. The pathname is folded here, so no address or
  // query string ever leaves the page; an unknown page is just "other".
  function pageToken() {
    var path = (location.pathname || "/").replace(/\/+$/, "") || "/";
    if (path === "/") return "home";
    if (path === "/start") return "room";
    if (path === "/bazi-calculator") return "calculator";
    if (path === "/bazi-compatibility") return "compatibility";
    if (path === "/2027-fire-goat-bazi") return "fire-goat";
    if (path === "/day-master" || path.indexOf("/day-master/") === 0) return "day-master";
    return "other";
  }

  function send(name) {
    try {
      var body = JSON.stringify({ event: name, page: pageToken() });
      if (navigator.sendBeacon) {
        navigator.sendBeacon(ENDPOINT, new Blob([body], { type: "application/json" }));
        return;
      }
    } catch (e) { /* fall through to fetch */ }
    try {
      fetch(ENDPOINT, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ event: name, page: pageToken() }),
        keepalive: true
      }).catch(function () { /* a lost count is fine */ });
    } catch (e) { /* nothing here may affect the click */ }
  }

  // Capture phase, so the count is sent before the browser leaves the page.
  document.addEventListener("click", function (event) {
    var node = event.target;
    if (!node || !node.closest) return;
    var link = node.closest("[data-track]");
    if (!link) return;
    var name = EVENTS[link.getAttribute("data-track")];
    if (!name) return;
    if (!firstOfItsKind(name)) return;
    send(name);
    // A button can carry a second count beside its main one (the reading card's
    // top $4.99 door: checkout_click + top_cta_click).
    var extra = EVENTS[link.getAttribute("data-track-extra")];
    if (extra && firstOfItsKind(extra)) send(extra);
  }, true);
})();
