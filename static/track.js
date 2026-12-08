/* One anonymous counter for the buttons that leave for the payment page.
 *
 * The Gumroad link is the buyer's own path — this script never touches where it
 * points, never blocks it and never waits for a reply. It only tells the server
 * that the button was pressed, so "no visitors" can be told apart from "visitors
 * who never reach the checkout". The page itself never asks anything of the
 * server for the checkout: the link is already Gumroad's own address, and the
 * browser opens it in a new tab.
 *
 * What is sent: the word "checkout_click" or "extend_checkout_click". No address,
 * no id, no click coordinates, no referrer, nothing typed anywhere.
 */
(function () {
  "use strict";

  var ENDPOINT = "/api/track";
  // Which button was pressed — the first reading, or five more minutes.
  var EVENTS = {
    "checkout": "checkout_click",
    "extend-checkout": "extend_checkout_click"
  };

  function send(name) {
    try {
      var body = JSON.stringify({ event: name });
      if (navigator.sendBeacon) {
        navigator.sendBeacon(ENDPOINT, new Blob([body], { type: "application/json" }));
        return;
      }
    } catch (e) { /* fall through to fetch */ }
    try {
      fetch(ENDPOINT, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ event: name }),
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
    if (name) send(name);
  }, true);
})();
