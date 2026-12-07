/* "Has the payment landed?" — for the page that stays open while the buyer pays.
 *
 * The end screen and the report hand the buyer to Gumroad in a second tab and
 * stay open behind it. This is the script that notices the money: after the buy
 * button is pressed it asks the cheap watch endpoint every three seconds — only
 * while the page is visible — and leaves for the room the moment a paid block
 * appears, so the five more minutes open by themselves instead of waiting for
 * the buyer to find the right tab and press another button.
 *
 * Config, set by the page in window.KS_EXTEND_WATCH:
 *   token     — the reading's token
 *   room      — where to go when the payment lands (/extend?token=…)
 *   param     — the query name the endpoint expects: "token" or "report"
 *   buttonId  — the buy button that starts the watch (default continueBuy)
 *   statusId  — where the one-line status is written (default payWatch)
 */
(function () {
  "use strict";

  var cfg = window.KS_EXTEND_WATCH || {};
  if (!cfg.token || !cfg.room) return;

  var POLL_MS = 3000;                 /* fast enough to feel automatic, cheap enough to leave on */
  var DEADLINE_MS = 20 * 60 * 1000;   /* past this, a person settles it from the receipt */
  var button = document.getElementById(cfg.buttonId || "continueBuy");
  var status = document.getElementById(cfg.statusId || "payWatch");
  var param = cfg.param || "token";
  var startedAt = 0;
  var timer = null;
  var leaving = false;

  function say(text) {
    if (!status) return;
    status.textContent = text;
    status.hidden = !text;
  }

  function stop() {
    if (timer) clearTimeout(timer);
    timer = null;
  }

  function openRoom() {
    if (leaving) return;              /* one navigation, never two */
    leaving = true;
    stop();
    say("Payment confirmed — opening your reading…");
    window.location.href = cfg.room;
  }

  function ask() {
    return "/api/consult/extend/watch?" + param + "=" + encodeURIComponent(cfg.token);
  }

  async function tick() {
    timer = null;
    if (leaving) return;
    if (Date.now() - startedAt > DEADLINE_MS) {
      say("Still no confirmation. If Gumroad charged you, reply to the receipt and a person will add the time.");
      return;
    }
    /* A hidden tab costs nothing: the buyer is on Gumroad, and the first check
     * after they come back is the one that matters. */
    if (document.visibilityState !== "hidden") {
      try {
        var response = await fetch(ask(), { cache: "no-store" });
        if (response.ok) {
          var data = await response.json();
          if ((data.pending || 0) > 0) { openRoom(); return; }
        } else if (response.status === 403 || response.status === 404 || response.status === 410) {
          /* Nothing left to wait for: a demo, a spent link, or a link that expired. */
          say("This page can no longer check for the payment — use the link in your receipt.");
          return;
        }
      } catch (error) { /* a dropped poll is not a failure */ }
    }
    if (!leaving) timer = setTimeout(tick, POLL_MS);
  }

  function start() {
    if (startedAt || leaving) return;
    startedAt = Date.now();
    say("Waiting for the payment to confirm — this page opens your reading by itself.");
    tick();
  }

  /* The press is the permission: nothing is asked of the server until the buyer
   * has opened the card form, and the page is left alone entirely if they don't. */
  if (button) button.addEventListener("click", function () { window.setTimeout(start, 0); });

  document.addEventListener("visibilitychange", function () {
    if (!startedAt || leaving) return;
    if (document.visibilityState === "visible" && !timer) tick();
  });

  /* Coming back from Gumroad through the back button restores the page from the
   * back-forward cache with its timers frozen; the check is re-armed by hand. */
  window.addEventListener("pageshow", function (event) {
    if (event.persisted && startedAt && !leaving) { stop(); tick(); }
  });
})();
