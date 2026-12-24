/* ES · FR · PT — the one-line checkout note, in the buyer's own language.
 *
 * A buyer in Argentina stopped at Gumroad's "año" box. The English leaf under
 * every buy button now carries a small ES · FR · PT switch with one plain line
 * per language (what Gumroad asks for, and that the birth date is entered back
 * on ksajuvoice.com). An English browser sees only the little switch; a browser
 * whose language is Spanish, French or Portuguese opens on its own line already
 * chosen. Without this script the English leaf is untouched.
 */
(function () {
  var LANGS = ["es", "fr", "pt"];

  function browserLang() {
    var list = navigator.languages && navigator.languages.length ? navigator.languages : [navigator.language];
    var raw = String(list[0] || "").toLowerCase();
    return raw.split(/[-_]/)[0];
  }

  function setup(block) {
    var tabs = [].slice.call(block.querySelectorAll("[data-cg-lang]"));
    var lines = [].slice.call(block.querySelectorAll("[data-cg-line]"));

    function choose(lang) {
      block.classList.toggle("is-on", !!lang);
      tabs.forEach(function (tab) {
        tab.setAttribute("aria-pressed", String(tab.getAttribute("data-cg-lang") === lang));
      });
      lines.forEach(function (line) {
        line.hidden = line.getAttribute("data-cg-line") !== lang;
      });
    }

    tabs.forEach(function (tab) {
      tab.addEventListener("click", function () {
        var lang = tab.getAttribute("data-cg-lang");
        choose(tab.getAttribute("aria-pressed") === "true" ? "" : lang);
      });
    });

    var lang = browserLang();
    if (LANGS.indexOf(lang) !== -1) choose(lang);
  }

  function boot() {
    [].forEach.call(document.querySelectorAll("[data-cg-langs]"), setup);
  }

  if (document.readyState === "loading") {
    document.addEventListener("DOMContentLoaded", boot);
  } else {
    boot();
  }
})();
