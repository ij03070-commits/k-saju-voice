/* One anonymous counter for the buttons that leave for the payment page.
 *
 * The Gumroad link is the buyer's own path — this script never touches where it
 * points, never blocks it and never waits for a reply. It only tells the server
 * that the button was pressed, so "no visitors" can be told apart from "visitors
 * who never reach the checkout".
 *
 * What is sent: the word "checkout". No address, no id, no click coordinates,
 * no referrer, nothing typed anywhere.
 */
(function () {
  "use strict";

  var ENDPOINT = "/api/track";
  var EVENT = "checkout_click";

  function send() {
    try {
      var body = JSON.stringify({ event: EVENT });
      if (navigator.sendBeacon) {
        navigator.sendBeacon(ENDPOINT, new Blob([body], { type: "application/json" }));
        return;
      }
    } catch (e) { /* fall through to fetch */ }
    try {
      fetch(ENDPOINT, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ event: EVENT }),
        keepalive: true
      }).catch(function () { /* a lost count is fine */ });
    } catch (e) { /* nothing here may affect the click */ }
  }

  // Capture phase, so the count is sent before the browser leaves the page.
  document.addEventListener("click", function (event) {
    var node = event.target;
    if (!node || !node.closest) return;
    var link = node.closest("[data-track='checkout']");
    if (!link) return;
    send();
  }, true);
})();
