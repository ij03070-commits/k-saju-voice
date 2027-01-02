/* Guide pages: the free chart in place (/bazi-calculator, /bazi-compatibility).
 *
 * A visitor who lands here from a search or a Quora answer types a birth date
 * and gets the very same /api/chart-preview reply the home page draws — the
 * Hanji #chartReading leaf (archetype, Day Master seal, five-element band,
 * three quick hits, screenshot line, Copy / Save Card / Share, 2027 moves),
 * the four pillars, the day master and the element bars — without being sent
 * back to the home page. The card's bridge opens the 60-second typed chat with
 * every birth detail just given (the partner's too, on the couple page), and
 * the checkout door already sits in the card. No /demo address is written in
 * the HTML: the room link is built here at the press, like landing.js does.
 */
(function () {
  "use strict";

  const $ = (sel) => document.querySelector(sel);

  /* ---------- birth dates: typed digits or a calendar ---------- */

  function isoFromDateText(raw) {
    const text = String(raw || "").trim();
    if (!text) return "";
    // A date written month-first (05/18/1992) or day-first where the month cannot
    // be 18 (18/05/1992): the visitor's own way of writing it, read before the
    // eight digits are assumed to be a year-first string.
    const named = /^(\d{1,2})[-./ ](\d{1,2})[-./ ](\d{4})$/.exec(text);
    if (named) {
      let month = Number(named[1]);
      let day = Number(named[2]);
      if (month > 12 && day <= 12) {
        const swap = month;
        month = day;
        day = swap;
      }
      // Both numbers can be a month (06/07/2003): the visitor's own date order
      // decides, the same way it does for eight digits. A month above 12 was
      // already swapped above (21/10/1993); a day that makes no real calendar
      // date (31/02/1993) is not returned here.
      if (month >= 1 && month <= 12 && day >= 1 && day <= 12 && month !== day
          && prefersDayFirst()) {
        const dmy = `${named[3]}-${String(day).padStart(2, "0")}-${String(month).padStart(2, "0")}`;
        if (dateParts(dmy)) return dmy;
      }
      if (month >= 1 && month <= 12 && day >= 1 && day <= 31) {
        const iso = `${named[3]}-${String(month).padStart(2, "0")}-${String(day).padStart(2, "0")}`;
        if (dateParts(iso)) return iso;
      }
    }
    const digits = text.replace(/\D/g, "");
    if (digits.length === 8) {
      return isoFromDigits(digits);
    }
    // Six or seven digits: the zero was left off the month or the day
    // (5181992 is 5/18/1992 on a number pad, 591992 is 5/9/1992).
    const short = (digits.length === 6 || digits.length === 7) ? isoFromShortDigits(digits) : "";
    if (short) {
      return short;
    }
    const parts = /^(\d{4})[-./ ](\d{1,2})[-./ ](\d{1,2})$/.exec(text);
    if (parts) {
      return `${parts[1]}-${parts[2].padStart(2, "0")}-${parts[3].padStart(2, "0")}`;
    }
    return "";
  }

  /* A date typed on a phone keypad: the number pad has no hyphen, so eight
   * digits is the usual shape. Read year-first (19900515) when that is a real
   * birth year, then month-first (05181992, how a US visitor types it) and
   * day-first (18051992). Only a real calendar date counts: dateParts rejects
   * a month above 12 (a 21st month) and a day the month does not have (30
   * February). When both the month-first and the day-first reading are real
   * dates (06072003), the browser language decides — most of the world writes
   * day before month, en-US writes month first. Anything outside 1900-2050
   * falls back to the year-first string, so the form's own year message still
   * explains it. */
  function isoFromDigits(digits) {
    const candidates = [
      `${digits.slice(0, 4)}-${digits.slice(4, 6)}-${digits.slice(6, 8)}`,
      `${digits.slice(4, 8)}-${digits.slice(0, 2)}-${digits.slice(2, 4)}`,
      `${digits.slice(4, 8)}-${digits.slice(2, 4)}-${digits.slice(0, 2)}`
    ];
    const real = candidates.map((iso) => {
      const parts = dateParts(iso);
      return !!(parts && parts.year >= 1900 && parts.year <= 2050);
    });
    if (real[0]) return candidates[0];
    if (real[1] && real[2]) return prefersDayFirst() ? candidates[2] : candidates[1];
    if (real[1]) return candidates[1];
    if (real[2]) return candidates[2];
    return candidates[0];
  }

  /* Day-first or month-first, from the browser's own language list: the US
     writes 05/18/1992, most other places write 18/05/1992. Korean, Japanese
     and Chinese read year-first and never put the month first, so they are
     not given a day-first preference here. Used only when both readings are
     real dates — a number above 12 (18051992, 05181992) settles itself. */
  const MONTH_FIRST_LANGS = ["zh", "ja", "ko"];
  const MONTH_FIRST_EN = ["us", "ca", "ph"];
  function prefersDayFirst() {
    try {
      const list = (navigator.languages && navigator.languages.length)
        ? navigator.languages : [navigator.language || ""];
      const tag = String(list[0] || "").toLowerCase().replace(/_/g, "-");
      const bits = tag.split("-");
      const lang = bits[0];
      if (MONTH_FIRST_LANGS.indexOf(lang) >= 0) return false;
      if (lang === "en") return bits.length > 1 && MONTH_FIRST_EN.indexOf(bits[1]) < 0;
      return true;
    } catch (e) { /* old browser */ }
    return false;
  }

  /* Six or seven digits: a number pad has no slash, and a visitor who writes
   * 5/18/1992 or 12/5/1992 leaves out the zero (5181992, 1251992), while
   * 5/9/1992 gives 591992. The year is the last four digits. Month and day
   * are read month-first, the way a slashed date is read: two-digit month
   * before one-digit month (12/5 before 5/18), day-first only when no
   * month-first reading is a date (18/5/1992 gives 1851992). A string that
   * opens like a year-first eight-digit date still being typed (1992-05-1…)
   * is left to the eight-digit parser. */
  /* Six digits can still be the start of an eight-digit keypad date: 111919
   * is 11/19 and the first two digits of 1992 (11191992). So a six-digit
   * string is read as "month day year" only when the year is one a person
   * can have been born in (1930 or later) and its first four digits do not
   * already read as a month and a day. Otherwise it is left as typed: the
   * date sheet then asks for the whole date instead of snapping 111919 to
   * 1919-01-01. */
  function opensLikeEightDigitDate(digits) {
    const a = Number(digits.slice(0, 2));
    const b = Number(digits.slice(2, 4));
    const mmdd = `2000-${String(a).padStart(2, "0")}-${String(b).padStart(2, "0")}`;
    const ddmm = `2000-${String(b).padStart(2, "0")}-${String(a).padStart(2, "0")}`;
    return !!(dateParts(mmdd) || dateParts(ddmm));
  }

  function isoFromShortDigits(digits) {
    const lead = Number(digits.slice(0, 4));
    const month = Number(digits.slice(4, 6));
    if (lead >= 1900 && lead <= 2050 && month >= 1 && month <= 12) {
      if (digits.length === 6) return "";
      if ("0123".indexOf(digits.charAt(6)) >= 0) return "";
    }
    if (digits.length === 6) {
      const shortYear = Number(digits.slice(2, 6));
      if (shortYear < 1930 || opensLikeEightDigitDate(digits)) return "";
    }
    let candidates;
    if (digits.length === 7) {
      const year = digits.slice(3, 7);
      candidates = [
        `${year}-${digits.slice(0, 2)}-0${digits.slice(2, 3)}`,
        `${year}-0${digits.slice(0, 1)}-${digits.slice(1, 3)}`,
        `${year}-0${digits.slice(2, 3)}-${digits.slice(0, 2)}`,
        `${year}-${digits.slice(1, 3)}-0${digits.slice(0, 1)}`
      ];
    } else {
      const year = digits.slice(2, 6);
      candidates = [
        `${year}-0${digits.slice(0, 1)}-0${digits.slice(1, 2)}`,
        `${year}-0${digits.slice(1, 2)}-0${digits.slice(0, 1)}`
      ];
    }
    for (let i = 0; i < candidates.length; i += 1) {
      const parts = dateParts(candidates[i]);
      if (parts && parts.year >= 1900 && parts.year <= 2050) return candidates[i];
    }
    return "";
  }

  /* A date typed on the keypad: write it out the moment it is whole, so the
   * visitor watches 05181992 become 1992-05-18 before the tap — and a seven
   * digit date with the zero left off (5181992, 1251992) the same. Six digits
   * wait for the blur: 111919 can still be the start of an eight-digit date.
   * A date that already carries separators is normalised the same way once
   * it is whole. */
  function snapTypedDate(field) {
    if (!field) return;
    const raw = field.value || "";
    const digits = raw.replace(/\D/g, "");
    if (digits.length !== 8 && digits.length !== 7) return;
    const iso = digits.length === 8 ? isoFromDigits(digits) : isoFromShortDigits(digits);
    if (!iso) return;
    if (iso !== raw && dateParts(iso)) field.value = iso;
  }

  function dateParts(iso) {
    const match = /^(\d{4})-(\d{2})-(\d{2})$/.exec(String(iso || ""));
    if (!match) return null;
    const year = Number(match[1]);
    const month = Number(match[2]);
    const day = Number(match[3]);
    if (month < 1 || month > 12 || day < 1 || day > 31) return null;
    const probe = new Date(Date.UTC(year, month - 1, day));
    if (probe.getUTCFullYear() !== year || probe.getUTCMonth() !== month - 1
        || probe.getUTCDate() !== day) return null;
    return { year, month, day };
  }

  /* ---------- the one-tap birth-date sheet (12-29) ---------------------------
   * A start button pressed with no birth date used to answer with an error line
   * and a focused text field — on a phone a numeric keypad and a format to get
   * right. Now that press opens this sheet instead: three selects (year, month,
   * day), one tap each, and the same gold button continues the door the visitor
   * actually pressed — draw the free chart, or open the 60-second chat. Built
   * here once; the markup never ships a /demo link. */
  const dateSheet = (() => {
    let root = null, yearEl = null, monthEl = null, dayEl = null, msgEl = null, goEl = null;
    let pending = null;
    const pad2 = (n) => String(n).padStart(2, "0");

    function build() {
      if (root) return root;
      root = document.createElement("div");
      root.className = "ks-sheet";
      root.id = "ksDateSheet";
      root.hidden = true;
      root.innerHTML =
        '<div class="ks-sheet-card" role="dialog" aria-modal="true" aria-labelledby="ksSheetTitle">' +
        '<button type="button" class="ks-sheet-x" id="ksSheetClose" aria-label="Close">\u00d7</button>' +
        '<p class="ks-sheet-kicker">ONE TAP \u00b7 YOUR DATE OF BIRTH</p>' +
        '<h3 class="ks-sheet-title" id="ksSheetTitle">Pick your birth date \u2014 3 taps, no typing</h3>' +
        '<p class="ks-sheet-sub" id="ksSheetSub">Year, month, day \u2014 that\u2019s all the chart needs.</p>' +
        '<div class="ks-sheet-fields">' +
        '<label class="ks-sheet-field">Year<select id="ksSheetYear" aria-label="Birth year"></select></label>' +
        '<label class="ks-sheet-field">Month<select id="ksSheetMonth" aria-label="Birth month"></select></label>' +
        '<label class="ks-sheet-field">Day<select id="ksSheetDay" aria-label="Birth day"></select></label>' +
        '</div>' +
        '<p class="ks-sheet-msg" id="ksSheetMsg" role="status"></p>' +
        '<button type="button" class="btn btn-gold ks-sheet-go" id="ksSheetGo">See my free 2027 chart \u2192</button>' +
        '<div class="ks-sheet-alt">' +
        '<button type="button" class="ks-sheet-link" id="ksSheetType">Type instead</button>' +
        '<button type="button" class="ks-sheet-link" id="ksSheetSample">Try a sample chart \u2192</button>' +
        '</div>' +
        '</div>';
      document.body.appendChild(root);
      yearEl = root.querySelector("#ksSheetYear");
      monthEl = root.querySelector("#ksSheetMonth");
      dayEl = root.querySelector("#ksSheetDay");
      msgEl = root.querySelector("#ksSheetMsg");
      goEl = root.querySelector("#ksSheetGo");
      let years = '<option value="">Year</option>';
      for (let y = 2014; y >= 1926; y -= 1) years += '<option value="' + y + '">' + y + '</option>';
      yearEl.innerHTML = years;
      let months = '<option value="">Month</option>';
      for (let m = 1; m <= 12; m += 1) months += '<option value="' + m + '">' + m + '</option>';
      monthEl.innerHTML = months;
      syncDays();
      const close = () => { root.hidden = true; pending = null; };
      root.querySelector("#ksSheetClose").addEventListener("click", close);
      root.addEventListener("click", (event) => { if (event.target === root) close(); });
      document.addEventListener("keydown", (event) => {
        if (event.key === "Escape" && root && !root.hidden) close();
      });
      yearEl.addEventListener("change", syncDays);
      monthEl.addEventListener("change", syncDays);
      [yearEl, monthEl, dayEl].forEach((sel) => sel.addEventListener("change", syncGo));
      goEl.addEventListener("click", confirmSheet);
      // 2027-01-02 UX funnel P2: "Type instead" hands the field back to the
      // keyboard; "Try a sample chart" draws the 1992-05-18 sample at once.
      root.querySelector("#ksSheetType").addEventListener("click", () => {
        const target = (pending && pending.field) || $("#birthDate") || $("#seoQuickDob");
        close();
        if (target) { try { target.focus(); } catch (e) { /* a nicety */ } }
      });
      root.querySelector("#ksSheetSample").addEventListener("click", () => {
        close();
        try { if (typeof openGuideSample === "function") openGuideSample(); } catch (e) { /* a nicety */ }
      });
      return root;
    }

    function daysInMonth(y, m) {
      if (!m) return 31;
      return new Date(y || 2000, m, 0).getDate();
    }

    function syncDays() {
      const keep = dayEl.value;
      const count = daysInMonth(Number(yearEl.value) || 0, Number(monthEl.value) || 0);
      let html = '<option value="">Day</option>';
      for (let d = 1; d <= count; d += 1) html += '<option value="' + d + '">' + d + '</option>';
      dayEl.innerHTML = html;
      if (keep && Number(keep) <= count) dayEl.value = keep;
      syncGo();
    }

    function chosen() {
      const y = Number(yearEl.value), m = Number(monthEl.value), d = Number(dayEl.value);
      if (!y || !m || !d) return "";
      if (y < 1900 || y > 2050) return "";
      return y + "-" + pad2(m) + "-" + pad2(d);
    }

    function syncGo() {
      if (goEl) goEl.disabled = !chosen();
      if (msgEl && !(pending && pending.message)) msgEl.textContent = "";
    }

    function confirmSheet() {
      const iso = chosen();
      if (!iso || !pending) return;
      const act = pending.after;
      root.hidden = true;
      pending = null;
      try { act(iso); } catch (e) { /* the door takes it from here */ }
    }

    function open(opts) {
      build();
      pending = opts || {};
      yearEl.value = ""; monthEl.value = ""; dayEl.value = "";
      syncDays();
      if (goEl) goEl.textContent = pending.goText || (pending.mode === "chat"
        ? "Start my free 60-second chat \u2192" : "See my free 2027 chart \u2192");
      const title = root.querySelector("#ksSheetTitle");
      if (title) title.textContent = pending.title || (pending.mode === "chat"
        ? "Pick your birth date \u2014 then your free 60-second chat opens"
        : "Pick your birth date \u2014 3 taps, no typing");
      const sub = root.querySelector("#ksSheetSub");
      if (sub) sub.textContent = pending.mode === "chat"
        ? "Year, month, day \u2014 that\u2019s all the chat needs."
        : "Year, month, day \u2014 that\u2019s all the chart needs.";
      if (msgEl) msgEl.textContent = pending.message || "";
      root.hidden = false;
      try { if (window.ksTrackOnce) window.ksTrackOnce("dob_sheet_open"); } catch (e) { /* a lost count is fine */ }
      try { yearEl.focus({ preventScroll: true }); } catch (e) { /* a nicety */ }
    }

    function close() { if (root) { root.hidden = true; pending = null; } }
    return { open, close };
  })();

  function wireDatePair(textId, nativeId) {
    const text = $(textId);
    const native = $(nativeId);
    if (!text) return;
    const syncNative = () => {
      const iso = isoFromDateText(text.value);
      if (native && iso && dateParts(iso)) native.value = iso;
    };
    text.addEventListener("input", () => {
      const cleaned = text.value.replace(/[^\d./ -]/g, "").slice(0, 10);
      if (cleaned !== text.value) text.value = cleaned;
      text.removeAttribute("aria-invalid");
      snapTypedDate(text);
      syncNative();
    });
    text.addEventListener("blur", () => {
      const iso = isoFromDateText(text.value);
      if (iso && dateParts(iso)) {
        text.value = iso;
        if (native) native.value = iso;
      }
    });
    if (native) {
      native.addEventListener("change", () => {
        if (native.value) text.value = native.value;
      });
    }
  }

  function wireChoice(chips, clearable) {
    chips.forEach((chip) => {
      chip.addEventListener("click", () => {
        const wasOn = chip.getAttribute("aria-pressed") === "true";
        chips.forEach((c) =>
          c.setAttribute("aria-pressed", String(c === chip && !(clearable && wasOn))));
      });
    });
  }

  function selectedGender() {
    const active = document.querySelector("[data-gender][aria-pressed='true']");
    return active ? active.dataset.gender : "unspecified";
  }

  function selectedConcern() {
    const active = document.querySelector(".chip[data-concern][aria-pressed='true']");
    return active ? active.dataset.concern : "new_year";
  }

  /* The question shelf links here with ?concern=love, ?concern=new_year or
   * ?concern=wealth. The focus chip inside the optional fold is selected before
   * the first date is typed, and the card that carried the visitor is marked
   * so the choice is visible even while that fold is closed. */
  const QUERY_CONCERNS = ["new_year", "general", "love", "career", "wealth", "health"];

  function syncConcernShelf(concern) {
    document.querySelectorAll(".concern-card[data-concern-card]").forEach((card) => {
      const on = !!concern && card.dataset.concernCard === concern;
      card.classList.toggle("is-active", on);
      if (on) card.setAttribute("aria-current", "true");
      else card.removeAttribute("aria-current");
    });
  }

  /* The optional fold's one-line summary names the focus chip. On a 375x667
     phone the long line was cut by the ellipsis mid-word ("…birt…"), so the
     summary now carries two spans — the full line and a short compact one the
     compact CSS swaps in (2026-12-30 18:00). Both are written together. */
  function setSummaryFocus(label) {
    const summary = document.querySelector(".guide-more > summary");
    if (!summary) return;
    const full = summary.querySelector(".opt-full");
    const compact = summary.querySelector(".opt-compact");
    if (full && compact) {
      full.textContent = "Optional — birth time, calendar, gender, birth city · focus: " + label;
      compact.textContent = "Optional — time, city · focus: " + label;
    } else {
      summary.textContent = "Optional — birth time, calendar, gender, birth city · focus: "
        + label;
    }
  }

  function applyQueryConcern() {
    let concern = "";
    try { concern = new URLSearchParams(window.location.search).get("concern") || ""; } catch (e) { /* old browser */ }
    if (QUERY_CONCERNS.indexOf(concern) < 0) return;
    document.querySelectorAll(".chip[data-concern]").forEach((chip) =>
      chip.setAttribute("aria-pressed", String(chip.dataset.concern === concern)));
    syncConcernShelf(concern);
    const active = document.querySelector(".chip[data-concern][aria-pressed='true']");
    if (active) setSummaryFocus(active.textContent.trim());
  }

  /* On the calculator page the two solo concern cards link back to this same
     page (?concern=new_year|wealth#guideTool). A tap now sets that focus in
     place instead of reloading the page: the chip is pressed, the card
     outlined, the optional summary updated and the date field focused. The
     two couple cards still open the compatibility page. */
  function wireShelfInPlace() {
    const tool = guideTool();
    if (!tool || tool.dataset.tool !== "calculator") return;
    document.querySelectorAll(".concern-card[data-concern-card]").forEach((card) => {
      const concern = card.dataset.concernCard;
      if (concern !== "new_year" && concern !== "wealth") return;
      card.addEventListener("click", (event) => {
        event.preventDefault();
        document.querySelectorAll(".chip[data-concern]").forEach((chip) =>
          chip.setAttribute("aria-pressed", String(chip.dataset.concern === concern)));
        syncConcernShelf(concern);
        const active = document.querySelector(".chip[data-concern][aria-pressed='true']");
        if (active) setSummaryFocus(active.textContent.trim());
        const field = $("#birthDate");
        if (field) { try { field.focus(); } catch (e) { /* a nicety */ } }
      });
    });
  }

  /* The two compatibility cards share ?concern=love, so the question itself
   * rides along: ?card=ex (Love & Ex Timing) or ?card=marriage (Marriage &
   * Compatibility). Only the tapped card stays marked, and the couple page's
   * heading, hookline, partner label and button speak that question. The ex
   * question can be read from one date alone (the partner field is optional),
   * so the label says so instead of making a second date look required.
   * Every love answer on Quora links here as ?concern=love with no card at all:
   * that is the "will they come back" question too, so a bare concern=love
   * arrives with the Love & Ex Timing copy and one open date field. */
  const QUERY_CARDS = ["ex", "marriage"];
  /* The arrival card this URL asked for ("ex" or "marriage"), once
     applyQueryCard has read the query. The sample button follows it: the Love
     & Ex Timing arrival promises one date, so its sample is the solo love
     chart, not a couple. */
  let arrivalCard = "";
  const CARD_ARRIVAL = {
    ex: {
      h1: "Love & Ex Timing: will they come back in 2027?",
      /* 375x667 cut the old 137-character lead mid-sentence ("…the one 2027
         month y…"): this one ends whole inside the two-line phone clamp at
         375 and 360 and the three-line clamp at 390 (measured 12-30 18:00). */
      lead: "Your date of birth is enough; add theirs if you have it. Your day masters, the one 2027 month you share.",
      hookline: "Enter your birth date — and theirs if you have it — to see your 2027 love window. Free, no signup.",
      partner: "Their date of birth (optional)",
      button: "See my free 2027 love chart →"
    },
    marriage: {
      h1: "Marriage & Compatibility: two charts, side by side",
      lead: "Two birth dates: your day masters, the spouse palaces, and the one 2027 month you share.",
      hookline: "Enter both birth dates — how your two charts meet for marriage, and the one 2027 month you share.",
      partner: "Your partner's date of birth",
      button: "See our free marriage chart →"
    }
  };

  function applyQueryCard() {
    let card = "";
    let concern = "";
    try { card = new URLSearchParams(window.location.search).get("card") || ""; } catch (e) { /* old browser */ }
    try { concern = new URLSearchParams(window.location.search).get("concern") || ""; } catch (e) { /* old browser */ }
    if (QUERY_CARDS.indexOf(card) < 0) {
      /* Every love answer links to ?concern=love with no card: that is the
         love & ex question, and the couple page answers it from one date. */
      if (isCompatPage() && concern === "love") card = "ex";
      else return;
    }
    document.querySelectorAll(".concern-card[data-card]").forEach((el) => {
      const on = el.dataset.card === card;
      el.classList.toggle("is-active", on);
      if (on) el.setAttribute("aria-current", "true");
      else el.removeAttribute("aria-current");
    });
    /* Both cards are the love question — if the URL came without a concern,
       the focus chip is still set to it. */
    if (QUERY_CONCERNS.indexOf(concern) < 0) {
      document.querySelectorAll(".chip[data-concern]").forEach((chip) =>
        chip.setAttribute("aria-pressed", String(chip.dataset.concern === "love")));
    }
    if (!isCompatPage()) return;
    arrivalCard = card;
    const copy = CARD_ARRIVAL[card];
    if (!copy) return;
    const h1 = document.querySelector(".seo-doc h1");
    if (h1) h1.textContent = copy.h1;
    const lead = document.querySelector(".seo-lead");
    if (lead && copy.lead) lead.textContent = copy.lead;
    const hook = document.querySelector(".seo-hookline");
    if (hook) hook.textContent = copy.hookline;
    const plabel = document.querySelector('label[for="partnerDate"]');
    if (plabel) plabel.textContent = copy.partner;
    const btn = $("#chartBtn");
    if (btn) btn.textContent = copy.button;
    /* Love & Ex Timing is read from one date: drop the second date ("Optional —
       birth time..." fold keeps it) out of the first screen until tapped. */
    if (card !== "marriage") {
      const sampleBtn = $("#guideSampleOpen");
      if (sampleBtn) sampleBtn.textContent = "Try a sample love chart →";
      const pfield = $("#partnerField");
      const toggle = $("#partnerToggle");
      if (pfield && toggle) {
        pfield.hidden = true;
        toggle.hidden = false;
        toggle.addEventListener("click", () => {
          pfield.hidden = false;
          toggle.hidden = true;
          toggle.setAttribute("aria-expanded", "true");
          const input = $("#partnerDate");
          if (input) { try { input.focus(); } catch (e) { /* a nicety */ } }
        });
      }
    }
  }

  function setupChips() {
    const cals = Array.from(document.querySelectorAll(".chip[data-gcal]"));
    if (cals.length) {
      wireChoice(cals, false);
      const hidden = $("#calendar");
      const leapHint = $("#leapHint");
      const sync = () => {
        const active = document.querySelector(".chip[data-gcal][aria-pressed='true']");
        const value = active && active.dataset.gcal === "lunar" ? "lunar" : "solar";
        if (hidden) hidden.value = value;
        if (leapHint) leapHint.hidden = value !== "lunar";
      };
      cals.forEach((chip) => chip.addEventListener("click", sync));
      sync();
    }
    const genders = Array.from(document.querySelectorAll(".chip[data-gender]"));
    if (genders.length) wireChoice(genders, true);
    const concerns = Array.from(document.querySelectorAll(".chip[data-concern]"));
    if (concerns.length) {
      wireChoice(concerns, false);
      concerns.forEach((chip) => chip.addEventListener("click", () =>
        syncConcernShelf(chip.getAttribute("aria-pressed") === "true" ? chip.dataset.concern : "")));
    }
  }

  function guideTool() {
    return $("#guideTool");
  }

  function isCompatPage() {
    const tool = guideTool();
    return !!(tool && tool.dataset.tool === "compatibility");
  }

  function readBirth() {
    const field = $("#birthDate");
    const parts = dateParts(isoFromDateText(field ? field.value : ""));
    if (!parts) return null;
    const { year, month, day } = parts;
    const timeField = $("#birthTime");
    const timeValue = timeField ? timeField.value : "";
    const timeKnown = timeValue !== "";
    const [hour, minute] = timeKnown ? timeValue.split(":").map(Number) : [null, 0];
    const calendar = ($("#calendar") && $("#calendar").value) || "solar";
    return {
      calendar,
      year, month, day,
      leap: !!($("#leap") && $("#leap").checked && calendar === "lunar"),
      time_known: timeKnown,
      hour: timeKnown ? hour : null,
      minute: timeKnown ? minute : 0,
      gender: selectedGender(),
      tz_offset: -(new Date().getTimezoneOffset() / 60),
      concern: selectedConcern(),
      birth_place: (($("#birthPlace") || {}).value || "").trim()
    };
  }

  function readPartner() {
    const field = $("#partnerDate");
    if (!field) return null;
    const iso = isoFromDateText(field.value);
    if (!iso) return null;
    if (!dateParts(iso)) return null;
    const timeField = $("#partnerTime");
    return {
      dob: iso,
      calendar: "solar",
      leap: false,
      birth_time: (timeField && timeField.value) || "",
      gender: "unspecified",
      name: "",
      birth_place: ""
    };
  }

  function remember(birth) {
    const date = `${birth.year}-${String(birth.month).padStart(2, "0")}-${String(birth.day).padStart(2, "0")}`;
    const time = birth.time_known
      ? `${String(birth.hour).padStart(2, "0")}:${String(birth.minute).padStart(2, "0")}` : null;
    const payload = {
      date, time, calendar: birth.calendar, leap: birth.leap, tz: birth.tz_offset,
      timeKnown: birth.time_known, gender: birth.gender, concern: birth.concern,
      place: birth.birth_place || "", name: ""
    };
    try { localStorage.setItem("ksaju.birth", JSON.stringify(payload)); } catch (e) { /* private mode */ }
  }

  function restore() {
    let saved;
    try { saved = JSON.parse(localStorage.getItem("ksaju.birth") || "null"); } catch (e) { saved = null; }
    if (!saved || !saved.date || !dateParts(saved.date)) return;
    const field = $("#birthDate");
    if (!field || field.value) return;
    field.value = saved.date;
    const native = $("#birthDateNative");
    if (native) native.value = saved.date;
    if (saved.time && $("#birthTime")) $("#birthTime").value = saved.time;
    if (saved.place && $("#birthPlace")) $("#birthPlace").value = saved.place;
    if (saved.calendar === "lunar") {
      document.querySelectorAll(".chip[data-gcal]").forEach((c) =>
        c.setAttribute("aria-pressed", String(c.dataset.gcal === "lunar")));
      const hidden = $("#calendar");
      if (hidden) hidden.value = "lunar";
      const leapHint = $("#leapHint");
      if (leapHint) leapHint.hidden = false;
    }
    if (saved.leap && $("#leap")) $("#leap").checked = true;
    if (saved.gender) {
      document.querySelectorAll(".chip[data-gender]").forEach((c) =>
        c.setAttribute("aria-pressed", String(c.dataset.gender === saved.gender)));
    }
    if (saved.concern) {
      document.querySelectorAll(".chip[data-concern]").forEach((c) =>
        c.setAttribute("aria-pressed", String(c.dataset.concern === saved.concern)));
    }
  }

  /* ---------- the short reading card — a printed leaf ------------------------
   * reading_card.build_reading on the server sends the archetype, the verdict on
   * their Day Master, three quick hits, one line worth a screenshot, the year in
   * a sentence, the two calculated 2027 moves — and the chart's own finish: the
   * Day Master's element (the ink accent and the seal), its one-character stem,
   * and the five-element counts. The same leaf, same DOM ids and same canvas
   * card as the home page's landing.js. */
  let lastReading = null;
  let lastBirth = null;
  let lastPartner = null;
  let cardFormat = "post";
  let copyTimer = null;
  let toolHint = "";
  const SHARE_URL = "https://ksajuvoice.com";
  const ELEMENT_META = {
    Wood: { hanja: "木", color: "#2b6653", rgb: "43,102,83" },
    Fire: { hanja: "火", color: "#9c2f20", rgb: "156,47,32" },
    Earth: { hanja: "土", color: "#7f5c22", rgb: "127,92,34" },
    Metal: { hanja: "金", color: "#555c64", rgb: "85,92,100" },
    Water: { hanja: "水", color: "#2c4a6b", rgb: "44,74,107" }
  };
  const HIT_ICONS = [
    '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M9 18h6"/><path d="M10 21h4"/><path d="M12 3a6 6 0 0 0-3.6 10.8c.4.3.6.8.6 1.3V16h6v-.9c0-.5.2-1 .6-1.3A6 6 0 0 0 12 3z"/></svg>',
    '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M12 20.3s-7.4-4.5-7.4-10.1A4.2 4.2 0 0 1 12 7.3a4.2 4.2 0 0 1 7.4 2.9c0 5.6-7.4 10.1-7.4 10.1z"/></svg>',
    '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M3.5 3.5l17 17"/><path d="M10.6 5.2A10 10 0 0 1 12 5c5 0 9 4.3 10 7-.4 1-1.4 2.6-3 4"/><path d="M6.3 6.9C4.2 8.4 3 10.4 2 12c1 2.5 5 7 10 7 1.4 0 2.7-.4 3.9-.9"/><path d="M9.9 9.9a3 3 0 0 0 4.2 4.2"/></svg>'
  ];

  function setToolStatus(text) {
    const node = $("#crToolStatus");
    if (node) node.textContent = text || "";
  }

  function drawElementBalance(reading) {
    const host = $("#crElbar");
    if (!host) return;
    const rows = Array.isArray(reading.elements) ? reading.elements : [];
    if (!rows.length) { host.hidden = true; return; }
    const dmElement = reading.element || "";
    const total = Number(reading.characters) ||
      rows.reduce((sum, row) => sum + (Number(row.count) || 0), 0);
    host.textContent = "";
    const head = document.createElement("div");
    head.className = "cr-elbar-head";
    const title = document.createElement("span");
    title.className = "cr-elbar-title";
    title.textContent = "Five elements · " + total + " characters";
    const dm = document.createElement("span");
    dm.className = "cr-elbar-dm";
    dm.textContent = "Day Master " + (reading.seal || "") + " " + dmElement;
    head.appendChild(title);
    head.appendChild(dm);
    host.appendChild(head);
    const segs = document.createElement("div");
    segs.className = "cr-elbar-segs";
    segs.setAttribute("aria-hidden", "true");
    rows.forEach((row) => {
      const pct = Number(row.percent) || 0;
      if (pct <= 0) return;
      const seg = document.createElement("i");
      seg.className = "cr-el-seg";
      seg.dataset.el = String(row.name || "").toLowerCase();
      seg.style.flex = "0 0 " + pct + "%";
      seg.title = (row.name || "") + " " + pct + "%";
      segs.appendChild(seg);
    });
    host.appendChild(segs);
    const list = document.createElement("div");
    list.className = "cr-elbar-list";
    rows.forEach((row) => {
      const el = document.createElement("span");
      el.className = "cr-el";
      if (row.name === dmElement) el.classList.add("is-dm");
      if (!Number(row.count)) el.classList.add("is-empty");
      el.dataset.el = String(row.name || "").toLowerCase();
      const hz = document.createElement("b");
      hz.textContent = row.hanja || (ELEMENT_META[row.name] || {}).hanja || "";
      const nm = document.createElement("span");
      nm.textContent = row.name || "";
      const ct = document.createElement("em");
      ct.textContent = String(row.count == null ? 0 : row.count);
      el.appendChild(hz);
      el.appendChild(nm);
      el.appendChild(ct);
      list.appendChild(el);
    });
    host.appendChild(list);
    host.hidden = false;
  }

  function revealReading(box) {
    const blocks = box.querySelectorAll(
      ".cr-head, .cr-archetype, .cr-tag, .cr-badge, .cr-verdict, .cr-elline, .cr-elbar, " +
      ".cr-month, .cr-closing, .guide-topcta-wrap, .cr-locked, .cr-bridge, .cr-marks");
    box.classList.remove("cr-in");
    blocks.forEach((el, index) => {
      if (el.hidden) { el.classList.remove("cr-stagger"); el.style.removeProperty("--cr-i"); return; }
      el.classList.add("cr-stagger");
      el.style.setProperty("--cr-i", String(Math.min(index, 10)));
    });
    void box.offsetWidth;
    box.classList.add("cr-in");
  }

  /* The free reveal (12-29): the core line (Day Master + strongest / missing
   * element) and the one decisive 2027 month. The three hits, the screenshot
   * line, the year sentence and the two moves are no longer sent for a
   * visitor's own chart; what the $4.99 opens is the four locked preview rows
   * already in the template (blurred, no chart data in the markup). */
  /* 2027-01-02 UX funnel P3: the Four Pillars as a four-cell mini table on the
   * free reveal card — the calculation on the first screen before any scroll. */
  function drawMiniPillars(chart) {
    const host = $("#crPillars");
    if (!host || !chart) return;
    const pillars = chart.pillars || {};
    const order = [["year", "Year"], ["month", "Month"], ["day", "Day"], ["hour", "Hour"]];
    let html = "";
    order.forEach(([key, label]) => {
      const p = pillars[key];
      if (p) {
        html += '<span class="cr-pillar' + (key === "day" ? " is-dm" : "") + '">' +
          "<em>" + label + "</em><b>" + (p.hanja || "") + "</b><i>" + (p.roman || "") + "</i></span>";
      } else if (key === "hour") {
        html += '<span class="cr-pillar is-none"><em>Hour</em><b>?</b><i>no hour</i></span>';
      }
    });
    host.innerHTML = html;
    host.hidden = !html;
  }


  /* Your chart in the old Korean words (2027-01-02 18:00): one or two real
   * terms from the chart just drawn — a star (桃花 · 驛馬 · 華蓋) or the Day
   * Master 日主, and 用神 (yongsin) — each from data.reading.marks with its
   * one-line meaning. The list is built with textContent only; no chart data
   * lives in the template. */
  function drawMarks(marks) {
    const box = $("#crMarks");
    const list = $("#crMarksList");
    if (!box || !list) return;
    list.innerHTML = "";
    (marks || []).forEach((m) => {
      if (!m || !m.hanja) return;
      const li = document.createElement("li");
      li.className = "cr-mark";
      const hanja = document.createElement("span");
      hanja.className = "cr-mark-hanja";
      hanja.textContent = m.hanja;
      const body = document.createElement("span");
      body.className = "cr-mark-body";
      const name = document.createElement("b");
      name.textContent = m.name || "";
      const line = document.createElement("em");
      line.className = "cr-mark-line";
      line.textContent = m.line || "";
      /* The phone line (2027-01-02 22:30): the same mark in half the words, so
         the whole old-Korean-words note sits inside the 390x844 first screen.
         Text only, like the rest; hidden on wider screens by the sheet. */
      const phone = document.createElement("em");
      phone.className = "cr-mark-phone";
      phone.textContent = m.phone || m.line || "";
      body.appendChild(name);
      body.appendChild(line);
      body.appendChild(phone);
      li.appendChild(hanja);
      li.appendChild(body);
      list.appendChild(li);
    });
    box.hidden = list.children.length === 0;
  }

  function drawReading(reading) {
    const box = $("#chartReading");
    if (!box || !reading) return;
    lastReading = reading;
    box.dataset.element = String(reading.element || "").toLowerCase();
    const set = (id, text) => { const n = $(id); if (n) n.textContent = text || ""; };
    set("#crEyebrow", reading.eyebrow || "Your free 2027 reveal");
    set("#crSeal", reading.seal || "");
    set("#crBadge", reading.badge || "");
    set("#crArchetype", reading.archetype || "");
    set("#crTag", reading.archetype_tag || "");
    set("#crVerdict", reading.core_line || reading.verdict || "");
    set("#crElLine", reading.element_line || "");
    drawElementBalance(reading);
    /* 2027-01-02 UX funnel P3: the one $4.99 door speaks this chart's name. */
    const topCtaMain = $("#guideTopCtaMain");
    if (topCtaMain && reading.archetype) {
      const price = (box && box.dataset.price) || "";
      topCtaMain.textContent = price
        ? "Unlock the rest of " + reading.archetype + "'s 2027 — " + price + " →"
        : "Unlock the rest of " + reading.archetype + "'s 2027 →";
    }
    const monthBox = $("#crMonth");
    const month = reading.month || null;
    if (monthBox) {
      if (month && month.label) {
        set("#crMonthLabel", month.label);
        set("#crMonthLine", month.line || "");
        /* The one calendar fact on the free card: the day this month opens. */
        const opens = $("#crMonthOpen");
        if (opens) {
          if (month.opens) {
            opens.textContent = "Your " + (month.animal || "") + " month opens " + month.opens;
            opens.hidden = false;
          } else {
            opens.textContent = "";
            opens.hidden = true;
          }
        }
        monthBox.hidden = false;
      } else {
        monthBox.hidden = true;
      }
    }
    /* The 1:1 closing (2027-01-02): three lines from the same calculated chart
     * — the Day Master and how strong it stands (saju.strength), the one
     * decisive 2027 month (saju.decisive_month), and what the $4.99 opens.
     * Sent as reading.closing.lines; a line with no text stays hidden. */
    const closingBox = $("#crClosing");
    if (closingBox) {
      const lines = (reading.closing && reading.closing.lines) || [];
      let filled = 0;
      [1, 2, 3].forEach((n) => {
        const node = $("#crClosing" + n);
        if (!node) return;
        const text = lines[n - 1] || "";
        node.textContent = text;
        node.hidden = !text;
        if (text) filled += 1;
      });
      closingBox.hidden = filled === 0;
    }
    box.querySelectorAll(".cr-mchip").forEach((chip) => {
      chip.classList.toggle("is-free", !!(month && month.animal && chip.dataset.animal === month.animal));
    });
    drawMarks(reading.marks);
    box.hidden = false;
    revealReading(box);
  }

  /* The couple's free reveal (12-29 evening): the same cut for two charts —
   * the core line (the two Day Masters and how they meet) and the ONE decisive
   * 2027 month the two charts share. The one-line insight, the spouse-palace
   * knot and the harmony figure are no longer sent; what the $4.99 opens is the
   * four locked preview rows already in the template (blurred, no chart data). */
  function drawPairReading(pair) {
    const box = $("#chartCompat");
    if (!box || !pair) return;
    box.dataset.element = String(pair.element || "").toLowerCase();
    const set = (id, text) => { const n = $(id); if (n) n.textContent = text || ""; };
    set("#compatEyebrow", pair.eyebrow || "The two of you \u00b7 free 2027 reveal");
    set("#compatSeal", pair.seal || "");
    set("#compatBadge", pair.badge || "");
    set("#compatArchetype", pair.archetype || "");
    set("#compatTag", pair.archetype_tag || "");
    set("#compatDay", pair.core_line || "");
    const monthBox = $("#compatMonth");
    const month = pair.month || null;
    if (monthBox) {
      if (month && month.label) {
        set("#compatMonthLabel", month.label);
        set("#compatMonthLine", month.line || "");
        monthBox.hidden = false;
      } else {
        monthBox.hidden = true;
      }
    }
    /* The couple's 1:1 closing (2027-01-02): three lines from the same two
     * calculated charts — the two Day Masters and how they meet (stems,
     * saju.strength, Day branches), the one 2027 month both charts share, and
     * what the reading for two opens. Sent as pair.closing.lines; a line with
     * no text stays hidden. */
    const closingBox = $("#compatClosing");
    if (closingBox) {
      const lines = (pair.closing && pair.closing.lines) || [];
      let filled = 0;
      [1, 2, 3].forEach((n) => {
        const node = $("#compatClosing" + n);
        if (!node) return;
        const text = lines[n - 1] || "";
        node.textContent = text;
        node.hidden = !text;
        if (text) filled += 1;
      });
      closingBox.hidden = filled === 0;
    }
    box.querySelectorAll(".cr-mchip").forEach((chip) => {
      chip.classList.toggle("is-free", !!(month && month.animal && chip.dataset.animal === month.animal));
    });
    box.hidden = false;
    revealReading(box);
  }

  /* ---------- Copy · Share · Save Card -------------------------------------- */

  function readingShareText(withUrl) {
    if (!lastReading) return "";
    const lines = [];
    if (lastReading.one_liner) lines.push("\u201C" + lastReading.one_liner + "\u201D");
    const who = [lastReading.archetype, lastReading.badge].filter(Boolean).join(" · ");
    if (who) lines.push("— " + who + " · K-Saju");
    if (withUrl) lines.push("See your free 2027 chart: " + SHARE_URL);
    return lines.join("\n");
  }

  function copyToClipboard(text) {
    if (navigator.clipboard && window.isSecureContext) {
      return navigator.clipboard.writeText(text);
    }
    return new Promise((resolve, reject) => {
      try {
        const area = document.createElement("textarea");
        area.value = text;
        area.setAttribute("readonly", "");
        area.style.position = "fixed";
        area.style.top = "-1000px";
        area.style.opacity = "0";
        document.body.appendChild(area);
        area.focus();
        area.select();
        area.setSelectionRange(0, text.length);
        const ok = document.execCommand("copy");
        document.body.removeChild(area);
        if (ok) resolve(); else reject(new Error("copy failed"));
      } catch (error) { reject(error); }
    });
  }

  function copyReadingLine() {
    const text = readingShareText(true);
    if (!text) return;
    copyToClipboard(text).then(() => {
      const btn = $("#crCopy");
      const label = $("#crCopyTxt");
      if (label) label.textContent = "Copied!";
      if (btn) btn.classList.add("is-done");
      setToolStatus("Copied — the line and ksajuvoice.com are on your clipboard.");
      window.clearTimeout(copyTimer);
      copyTimer = window.setTimeout(() => {
        if (label) label.textContent = "Copy";
        if (btn) btn.classList.remove("is-done");
        setToolStatus(toolHint);
      }, 2400);
    }).catch(() => {
      setToolStatus("Couldn't copy automatically — press and hold the line above to copy it.");
    });
  }

  function shareReading() {
    if (!lastReading) return;
    const payload = {
      title: (lastReading.archetype || "My K-Saju reading") + " · K-Saju",
      text: readingShareText(false),
      url: SHARE_URL
    };
    if (navigator.share) {
      navigator.share(payload).catch((error) => {
        if (error && error.name === "AbortError") return;   // they closed the sheet
        copyReadingLine();
      });
    } else {
      copyReadingLine();
    }
  }

  function rrPath(ctx, x, y, w, h, r) {
    const rad = Math.max(0, Math.min(r, w / 2, h / 2));
    ctx.beginPath();
    ctx.moveTo(x + rad, y);
    ctx.arcTo(x + w, y, x + w, y + h, rad);
    ctx.arcTo(x + w, y + h, x, y + h, rad);
    ctx.arcTo(x, y + h, x, y, rad);
    ctx.arcTo(x, y, x + w, y, rad);
    ctx.closePath();
  }

  function wrapCanvasText(ctx, text, maxWidth) {
    const words = String(text || "").replace(/\s+/g, " ").trim().split(" ");
    const lines = [];
    let line = "";
    words.forEach((word) => {
      const test = line ? line + " " + word : word;
      if (ctx.measureText(test).width > maxWidth && line) {
        lines.push(line);
        line = word;
      } else {
        line = test;
      }
    });
    if (line) lines.push(line);
    return lines;
  }

  /* One paint of the share card — hanji, double frame, seal, archetype, the
   * verdict, the five-element band and the screenshot line, with ksajuvoice.com
   * under it. Returns true when the text would run past the footer, so the
   * caller can shrink the type a notch and paint again. */
  function paintReadingCard(ctx, reading, spec, s) {
    const W = spec.w, H = spec.h;
    const pad = spec.pad;
    const cw = W - pad * 2;
    const element = reading.element || "";
    const meta = ELEMENT_META[element] || { hanja: "", color: "#8a5f24", rgb: "138,95,36" };
    const accent = meta.color;
    const tint = (alpha) => "rgba(" + meta.rgb + "," + alpha + ")";
    const DISP = '"Cormorant Garamond", Georgia, "Times New Roman", "Noto Serif CJK KR", serif';
    const EDIT = '"Lora", Georgia, "Times New Roman", "Noto Serif CJK KR", serif';
    const HANJA = '"Noto Serif CJK KR", "Nanum Myeongjo", "Songti SC", serif';
    const INK = "#17140f", MUTED = "#544e45", MUTED2 = "#6a6255";
    const font = (weight, size, family, italic) =>
      (italic ? "italic " : "") + weight + " " + Math.max(8, Math.round(size * s)) + "px " + family;
    const track = (v) => { if ("letterSpacing" in ctx) ctx.letterSpacing = v + "px"; };
    const px = (n) => Math.round(n * s);

    ctx.save();
    ctx.clearRect(0, 0, W, H);

    /* the paper */
    const paper = ctx.createLinearGradient(0, 0, 0, H);
    paper.addColorStop(0, "#fdfaf2");
    paper.addColorStop(0.55, "#f9f3e7");
    paper.addColorStop(1, "#f3ebdb");
    ctx.fillStyle = paper;
    ctx.fillRect(0, 0, W, H);
    let glow = ctx.createRadialGradient(W - 70, 40, 0, W - 70, 40, 760);
    glow.addColorStop(0, tint(0.16));
    glow.addColorStop(1, tint(0));
    ctx.fillStyle = glow;
    ctx.fillRect(0, 0, W, H);
    glow = ctx.createRadialGradient(60, H - 40, 0, 60, H - 40, 700);
    glow.addColorStop(0, "rgba(184,146,88,0.10)");
    glow.addColorStop(1, "rgba(184,146,88,0)");
    ctx.fillStyle = glow;
    ctx.fillRect(0, 0, W, H);
    ctx.lineWidth = 1;
    ctx.strokeStyle = "rgba(94,72,38,0.045)";
    for (let ly = 0.5; ly < H; ly += 14) { ctx.beginPath(); ctx.moveTo(0, ly); ctx.lineTo(W, ly); ctx.stroke(); }
    ctx.strokeStyle = "rgba(94,72,38,0.022)";
    for (let lx = 0.5; lx < W; lx += 22) { ctx.beginPath(); ctx.moveTo(lx, 0); ctx.lineTo(lx, H); ctx.stroke(); }

    /* the frame */
    const m1 = Math.round(pad * 0.44);
    ctx.strokeStyle = "rgba(138,95,36,0.55)";
    ctx.lineWidth = 2;
    ctx.strokeRect(m1, m1, W - m1 * 2, H - m1 * 2);
    const m2 = m1 + 13;
    ctx.strokeStyle = "rgba(138,95,36,0.24)";
    ctx.lineWidth = 1.5;
    ctx.strokeRect(m2, m2, W - m2 * 2, H - m2 * 2);
    ctx.strokeStyle = accent;
    ctx.lineWidth = 3;
    const cornerLen = Math.round(28 * s);
    [[1, 1], [-1, 1], [1, -1], [-1, -1]].forEach(([dx, dy]) => {
      const ix = dx > 0 ? m2 + 11 : W - m2 - 11;
      const iy = dy > 0 ? m2 + 11 : H - m2 - 11;
      ctx.beginPath();
      ctx.moveTo(ix + dx * cornerLen, iy);
      ctx.lineTo(ix, iy);
      ctx.lineTo(ix, iy + dy * cornerLen);
      ctx.stroke();
    });

    /* the seal — the day master's stem, in its element's ink */
    const sealS = px(112);
    const sealX = W - pad - sealS;
    const sealY = spec.top - px(12);
    ctx.save();
    ctx.translate(sealX + sealS / 2, sealY + sealS / 2);
    ctx.rotate(-0.03);
    ctx.fillStyle = accent;
    rrPath(ctx, -sealS / 2, -sealS / 2, sealS, sealS, sealS * 0.05);
    ctx.fill();
    ctx.strokeStyle = "rgba(253,247,233,0.62)";
    ctx.lineWidth = 2.5;
    rrPath(ctx, -sealS / 2 + sealS * 0.09, -sealS / 2 + sealS * 0.09, sealS * 0.82, sealS * 0.82, 2);
    ctx.stroke();
    ctx.fillStyle = "#fdf7e9";
    ctx.textAlign = "center";
    ctx.textBaseline = "middle";
    ctx.font = "400 " + Math.round(sealS * 0.56) + "px " + HANJA;
    ctx.fillText(reading.seal || "", 0, sealS * 0.02);
    ctx.restore();
    track(0);

    /* measure what wraps before anything is placed, so the spare height is
     * shared between the blocks (a 4:5 post is snug, a 9:16 story is airy) */
    ctx.textAlign = "left";
    ctx.textBaseline = "alphabetic";
    const vFont = font(500, 45, DISP);
    const vLH = px(57);
    ctx.font = vFont;
    const vLines = wrapCanvasText(ctx, reading.verdict || "", cw);
    const qFont = font(500, 49, DISP, true);
    const qLH = px(62);
    const qx = pad + px(30);
    ctx.font = qFont;
    const qLines = wrapCanvasText(ctx, reading.one_liner || "", cw - px(30));

    const topBase = spec.top + px(16);
    const footerRule = H - px(126);
    const bodyH = px(511) + Math.max(0, vLines.length - 1) * vLH + Math.max(0, qLines.length - 1) * qLH;
    const spare = footerRule - px(18) - (topBase + bodyH);
    if (spare < 0) { ctx.restore(); return true; }
    const gapX = Math.min(px(150), Math.floor(spare / 3));

    let y = topBase;
    /* eyebrow */
    ctx.font = font(600, 21, EDIT);
    track(4.5 * s);
    ctx.fillStyle = accent;
    ctx.fillText(String(reading.eyebrow || "Your reading · the short version").toUpperCase(), pad + px(24), y);
    track(0);
    ctx.save();
    ctx.translate(pad + px(7), y - px(6));
    ctx.rotate(Math.PI / 4);
    ctx.fillStyle = accent;
    ctx.fillRect(-px(3.5), -px(3.5), px(7), px(7));
    ctx.restore();

    /* archetype — large, but never under the seal in the corner */
    y += px(102);
    let archSize = 92;
    const archMax = cw - sealS - px(20);
    ctx.font = font(600, archSize, DISP);
    track(4.5 * s);
    while (ctx.measureText(reading.archetype || "").width > archMax && archSize > 40) {
      archSize -= 2;
      ctx.font = font(600, archSize, DISP);
    }
    ctx.fillStyle = INK;
    ctx.fillText(reading.archetype || "", pad, y);
    track(0);

    /* tagline */
    y += px(48);
    ctx.font = font(500, 33, EDIT, true);
    ctx.fillStyle = MUTED;
    ctx.fillText(reading.archetype_tag || "", pad, y);

    /* badge chip */
    y += px(36);
    ctx.font = font(600, 21, EDIT);
    track(2.4 * s);
    const badge = String(reading.badge || "");
    const chipW = ctx.measureText(badge).width + px(28);
    const chipH = px(36);
    const chipY = y - px(25);
    ctx.fillStyle = tint(0.08);
    rrPath(ctx, pad, chipY, chipW, chipH, 2);
    ctx.fill();
    ctx.strokeStyle = tint(0.45);
    ctx.lineWidth = 1.5;
    ctx.stroke();
    ctx.fillStyle = accent;
    ctx.fillText(badge, pad + px(14), chipY + chipH * 0.69);
    track(0);

    /* divider */
    y += px(30);
    ctx.strokeStyle = tint(0.36);
    ctx.lineWidth = 1.5;
    ctx.beginPath();
    ctx.moveTo(pad, y);
    ctx.lineTo(W / 2 - px(14), y);
    ctx.moveTo(W / 2 + px(14), y);
    ctx.lineTo(pad + cw, y);
    ctx.stroke();
    ctx.save();
    ctx.translate(W / 2, y);
    ctx.rotate(Math.PI / 4);
    ctx.fillStyle = accent;
    ctx.fillRect(-px(4.5), -px(4.5), px(9), px(9));
    ctx.restore();

    /* verdict */
    y += px(50) + gapX;
    ctx.font = vFont;
    ctx.fillStyle = INK;
    vLines.forEach((line, i) => ctx.fillText(line, pad, y + i * vLH));
    y += Math.max(0, vLines.length - 1) * vLH;

    /* five-element band */
    y += px(58) + gapX;
    ctx.font = font(600, 19, EDIT);
    track(3.5 * s);
    ctx.fillStyle = MUTED2;
    const totalChars = Number(reading.characters) ||
      (reading.elements || []).reduce((n, row) => n + (Number(row.count) || 0), 0);
    ctx.fillText("THE FIVE ELEMENTS · " + totalChars + " CHARACTERS", pad, y);
    ctx.fillStyle = accent;
    ctx.textAlign = "right";
    ctx.fillText("DAY MASTER " + (reading.seal || "") + " " + String(element).toUpperCase(), pad + cw, y);
    ctx.textAlign = "left";
    track(0);
    const barY = y + px(16);
    const barH = px(15);
    ctx.fillStyle = tint(0.05);
    rrPath(ctx, pad, barY, cw, barH, barH / 2);
    ctx.fill();
    ctx.strokeStyle = tint(0.28);
    ctx.lineWidth = 1.5;
    ctx.stroke();
    let cx = pad;
    (reading.elements || []).forEach((row) => {
      const pct = Math.max(0, Math.min(100, Number(row.percent) || 0));
      if (pct <= 0) return;
      const w = (pct / 100) * cw;
      ctx.fillStyle = (ELEMENT_META[row.name] || {}).color || accent;
      rrPath(ctx, cx + 1.5, barY + 1.5, Math.max(3, w - 3), barH - 3, (barH - 3) / 2);
      ctx.fill();
      cx += w;
    });
    const colW = cw / 5;
    const colBase = barY + barH + px(34);
    (reading.elements || []).forEach((row, i) => {
      const x = pad + i * colW;
      const color = (ELEMENT_META[row.name] || {}).color || accent;
      const empty = !Number(row.count);
      ctx.fillStyle = empty ? "rgba(106,98,85,0.42)" : color;
      ctx.font = "600 " + px(27) + "px " + HANJA;
      ctx.fillText(row.hanja || (ELEMENT_META[row.name] || {}).hanja || "", x, colBase);
      ctx.font = font(600, 17, EDIT);
      track(1.4 * s);
      ctx.fillStyle = empty ? "rgba(106,98,85,0.55)" : MUTED;
      ctx.fillText(String(row.name || "").toUpperCase() + " · " + (Number(row.count) || 0), x + px(34), colBase);
      track(0);
      if (row.name === element) {
        ctx.fillStyle = accent;
        ctx.fillRect(x, colBase + px(9), px(24), Math.max(2, px(3)));
      }
    });

    /* the line worth screenshotting */
    y = colBase + px(54) + gapX;
    ctx.font = font(600, 19, EDIT);
    track(3.5 * s);
    ctx.fillStyle = accent;
    ctx.fillText("THE LINE WORTH SCREENSHOTTING", pad, y);
    track(0);
    y += px(54);
    ctx.font = qFont;
    ctx.fillStyle = INK;
    qLines.forEach((line, i) => ctx.fillText(line, qx, y + i * qLH));
    const qTop = y - px(42);
    const qBottom = y + Math.max(0, qLines.length - 1) * qLH + px(14);
    ctx.fillStyle = accent;
    ctx.fillRect(pad, qTop, Math.max(4, px(5)), qBottom - qTop);

    /* footer — the address that makes the card lead somewhere */
    ctx.strokeStyle = "rgba(138,95,36,0.32)";
    ctx.lineWidth = 1.5;
    ctx.beginPath();
    ctx.moveTo(pad, footerRule);
    ctx.lineTo(pad + cw, footerRule);
    ctx.stroke();
    ctx.save();
    ctx.translate(W / 2, footerRule);
    ctx.rotate(Math.PI / 4);
    ctx.fillStyle = accent;
    ctx.fillRect(-px(3.5), -px(3.5), px(7), px(7));
    ctx.restore();
    ctx.textAlign = "left";
    ctx.fillStyle = INK;
    ctx.font = font(600, 43, DISP);
    track(1.5 * s);
    ctx.fillText("ksajuvoice.com", pad, H - px(80));
    track(0);
    ctx.textAlign = "right";
    ctx.fillStyle = MUTED2;
    ctx.font = font(600, 18, EDIT);
    track(2 * s);
    ctx.fillText("FREE K-SAJU · 2027 CHART", pad + cw, H - px(82));
    track(0);
    ctx.restore();
    return false;
  }

  function buildReadingCard(reading, format) {
    const SPECS = {
      post: { w: 1080, h: 1350, s: 1.00, top: 118, pad: 104 },
      story: { w: 1080, h: 1920, s: 1.00, top: 300, pad: 104 },
      square: { w: 1080, h: 1080, s: 0.80, top: 78, pad: 68 }
    };
    const spec = SPECS[format] || SPECS.post;
    const canvas = document.createElement("canvas");
    canvas.width = spec.w;
    canvas.height = spec.h;
    const ctx = canvas.getContext("2d");
    let s = spec.s;
    for (let attempt = 0; attempt < 6; attempt += 1) {
      if (!paintReadingCard(ctx, reading, spec, s)) break;
      s *= 0.93;
    }
    return canvas;
  }

  async function drawReadingCard(reading, format) {
    try {
      if (document.fonts && document.fonts.load) {
        await Promise.all([
          document.fonts.load('600 96px "Cormorant Garamond"'),
          document.fonts.load('italic 500 49px "Cormorant Garamond"'),
          document.fonts.load('600 21px "Lora"'),
          document.fonts.load('italic 500 33px "Lora"'),
          document.fonts.load('400 64px "Noto Serif CJK KR"', reading.seal || "己")
        ]).catch(() => {});
      }
      if (document.fonts && document.fonts.ready) await document.fonts.ready;
    } catch (error) { /* draw with the fonts that are there */ }
    return buildReadingCard(reading, format);
  }

  function saveReadingCard() {
    if (!lastReading) return;
    const format = cardFormat;
    const sizes = { post: [1080, 1350], story: [1080, 1920], square: [1080, 1080] };
    const names = { post: "4:5 post", story: "9:16 story", square: "1:1 square" };
    const btn = $("#crSave");
    const label = $("#crSaveTxt");
    const finish = (ok) => {
      if (!ok) { setToolStatus("Couldn't make the image here — copy the line above instead."); return; }
      const size = sizes[format] || sizes.post;
      if (label) label.textContent = "Saved ✓";
      if (btn) btn.classList.add("is-done");
      setToolStatus("Card saved — " + size[0] + "×" + size[1] + " PNG (" + (names[format] || format) + "). Check your downloads or Photos.");
      window.setTimeout(() => {
        if (label) label.textContent = "Save Card";
        if (btn) btn.classList.remove("is-done");
      }, 2400);
    };
    drawReadingCard(lastReading, format).then((canvas) => {
      const slug = String(lastReading.archetype || "reading").toLowerCase()
        .replace(/[^a-z0-9]+/g, "-").replace(/^-|-$/g, "");
      const filename = "k-saju-" + (slug || "reading") + "-" + format + ".png";
      const download = (href, revoke) => {
        const link = document.createElement("a");
        link.href = href;
        link.download = filename;
        link.rel = "noopener";
        document.body.appendChild(link);
        link.click();
        link.remove();
        if (revoke) window.setTimeout(() => URL.revokeObjectURL(href), 5000);
      };
      if (canvas.toBlob) {
        canvas.toBlob((blob) => {
          if (!blob) { finish(false); return; }
          download(URL.createObjectURL(blob), true);
          finish(true);
        }, "image/png");
      } else {
        download(canvas.toDataURL("image/png"), false);
        finish(true);
      }
    }).catch(() => finish(false));
  }

  /* ---------- the doors out of the card ------------------------------------- */

  function freeChatHref(birth, partner) {
    const pad = (n) => String(n).padStart(2, "0");
    const params = new URLSearchParams();
    params.set("mode", "chat");
    params.set("dob", `${birth.year}-${pad(birth.month)}-${pad(birth.day)}`);
    params.set("calendar", birth.calendar || "solar");
    if (birth.calendar === "lunar" && birth.leap) params.set("leap", "1");
    if (birth.time_known) params.set("birth_time", `${pad(birth.hour)}:${pad(birth.minute)}`);
    if (birth.gender && birth.gender !== "unspecified") params.set("gender", birth.gender);
    if (birth.concern) params.set("concern", birth.concern);
    if (birth.birth_place) params.set("place", birth.birth_place);
    let reader = "";
    try { reader = localStorage.getItem("ksaju.reader") || ""; } catch (e) { reader = ""; }
    if (reader) params.set("reader", reader);
    if (partner) {
      params.set("partner_dob", partner.dob);
      if (partner.calendar && partner.calendar !== "solar") params.set("partner_calendar", partner.calendar);
      if (partner.leap) params.set("partner_leap", "1");
      if (partner.birth_time) params.set("partner_birth_time", partner.birth_time);
      if (partner.gender && partner.gender !== "unspecified") params.set("partner_gender", partner.gender);
      if (partner.name) params.set("partner_name", partner.name);
      if (partner.birth_place) params.set("partner_place", partner.birth_place);
    }
    return `/demo?${params.toString()}`;
  }

  function countFreeChat() {
    try {
      if (window.sessionStorage.getItem("kf-sent:demo_chat_click")) return;
      window.sessionStorage.setItem("kf-sent:demo_chat_click", "1");
    } catch (e) { /* a blocked storage must not cost the count */ }
    try {
      const body = JSON.stringify({ event: "demo_chat_click" });
      if (navigator.sendBeacon) {
        navigator.sendBeacon("/api/track", new Blob([body], { type: "application/json" }));
        return;
      }
      fetch("/api/track", {
        method: "POST", headers: { "Content-Type": "application/json" },
        body: body, keepalive: true
      }).catch(function () { /* a lost count is fine */ });
    } catch (e) { /* the door never waits on a count */ }
  }

  function setupReadingTools() {
    const status = $("#crToolStatus");
    if (status) toolHint = status.textContent;
    const copyBtn = $("#crCopy");
    if (copyBtn) copyBtn.addEventListener("click", copyReadingLine);
    const shareBtn = $("#crShare");
    if (shareBtn) {
      if (navigator.share) shareBtn.hidden = false;
      shareBtn.addEventListener("click", shareReading);
    }
    const saveBtn = $("#crSave");
    if (saveBtn) saveBtn.addEventListener("click", saveReadingCard);
    document.querySelectorAll(".cr-fmt-btn").forEach((chip) => {
      chip.addEventListener("click", () => {
        cardFormat = chip.dataset.fmt || "post";
        document.querySelectorAll(".cr-fmt-btn").forEach((other) => {
          other.setAttribute("aria-pressed", String(other === chip));
        });
      });
    });
    /* The card's free 60-second chat: the bridge's door, the one under the top
       $4.99 button and the couple card's under its own — the same birth details
       that drew this chart (and the partner's, when two dates were given) —
       never typed a second time. */
    /* Without a birth of their own — a sample chart opened before any date was
       typed — the door answers with the date prompt instead of silence. */
    const askBirthForChat = () => {
      const field = $("#birthDate");
      const msg = $("#chartMsg");
      if (msg) {
        msg.className = "form-msg";
        msg.textContent = "Pick your birth date to open your free 60-second chat.";
      }
      dateSheet.open({
        mode: "chat",
        message: "Pick your birth date to open your free 60-second chat.",
        field: field || $("#birthDate"),
        after: (iso) => {
          if (field) { field.value = iso; field.removeAttribute("aria-invalid"); }
          const native = $("#birthDateNative");
          if (native) native.value = iso;
          const birth = readBirth();
          if (!birth || birth.year < 1900 || birth.year > 2050) return;
          const partner = isCompatPage() ? readPartner() : null;
          countFreeChat();
          window.location.href = freeChatHref(birth, partner);
        }
      });
    };
    const openCardFreeChat = () => {
      if (!lastBirth) { askBirthForChat(); return; }
      countFreeChat();
      window.location.href = freeChatHref(lastBirth, lastPartner);
    };
    ["#crFreeChat", "#compatFreeChat", "#guideTopFreeChat", "#compatTopFreeChat"].forEach((sel) => {
      const door = $(sel);
      if (door) door.addEventListener("click", openCardFreeChat);
    });
    /* The phone bar's free chat is the same door. The bar only rises once the
       visitor's own chart is drawn, so lastBirth is set by the time it is tapped. */
    const barFree = $("#gbFree");
    if (barFree) {
      barFree.addEventListener("click", () => {
        const free = $("#crFreeChat");
        if (free) free.click();
      });
    }
    /* The topbar's "Start a 60-second free chat" on the two tool pages: it used
       to be a link to the home page's chart card (/#chart, /?mode=couple#chart),
       so the door that promised a chat sent a desktop reader to a different
       page's form. It is the free-chat door now — with a chart already drawn or
       a date just typed it opens the dated room the card's door opens; with no
       usable date it marks the field and says what to do instead of going
       silent. */
    const topFree = $("#topFreeChat");
    if (topFree) {
      topFree.addEventListener("click", () => {
        if (lastBirth) { openCardFreeChat(); return; }
        const birth = readBirth();
        if (birth && birth.year >= 1900 && birth.year <= 2050) {
          const partner = isCompatPage() ? readPartner() : null;
          countFreeChat();
          window.location.href = freeChatHref(birth, partner);
          return;
        }
        askBirthForChat();
      });
    }
  }

  /* The phone bar is raised once the chart is drawn: before that the first
     screen belongs to the date field and the free chart button. It stands down
     again while the reading card's own top $4.99 door block sits where the bar
     would be: on a short phone (375x667, 360x640, 412x732) the bar lay across
     the block's last line ("Next: Gumroad asks email + payment only…"), the
     same door twice. On a 390x844 phone the block ends above the bar, so
     nothing changes there. */
  function visibleTopDoor() {
    const boxes = document.querySelectorAll(".guide-topcta-wrap");
    for (let i = 0; i < boxes.length; i += 1) {
      const box = boxes[i];
      if (box.hidden || !box.offsetParent) continue;
      const rect = box.getBoundingClientRect();
      if (rect.height > 0) return box;
    }
    return null;
  }
  let buybarArmed = false;
  let buybarJumpUntil = 0;
  /* landingY: the scroll position the page is about to land on (a smooth jump
     in flight), so the bar does not rise mid-flight only to stand down again
     on arrival. Omitted: measure where the page is now. */
  function settleBuybar(landingY) {
    const bar = $("#guideBuybar");
    if (!bar || !buybarArmed) return;
    /* The 2027-01-02 single-door rule: the door block counts as on screen
       anywhere in the viewport, not only in the bar's own band. While the
       closing block and its one $4.99 button are visible the screen carries
       one door, so the bar stays down; it rises once the block has scrolled
       away. */
    let doorInView = false;
    const door = visibleTopDoor();
    if (door) {
      const rect = door.getBoundingClientRect();
      const shift = (typeof landingY === "number") ? (window.scrollY - landingY) : 0;
      const top = rect.top + shift;
      const bottom = rect.bottom + shift;
      doorInView = bottom > 4 && top < window.innerHeight - 4;
    }
    if (!doorInView) {
      /* The same single-door rule for the card's own lower door: once the
         bridge's $4.99 button (#crUnlock solo, #compatUnlock couple) is on
         screen, the bar's Unlock stands down as well — one paid door per
         screen — and rises again once the bridge has scrolled away. */
      ["#crUnlock", "#compatUnlock"].forEach((sel) => {
        const anchor = $(sel);
        if (!anchor || !anchor.offsetParent) return;
        const rect = anchor.getBoundingClientRect();
        const shift = (typeof landingY === "number") ? (window.scrollY - landingY) : 0;
        const top = rect.top + shift;
        const bottom = rect.bottom + shift;
        if (bottom > 4 && top < window.innerHeight - 4) doorInView = true;
      });
    }
    bar.classList.toggle("mb-shown", !doorInView);
  }
  function showBuybar() {
    const bar = $("#guideBuybar");
    if (!bar) return;
    buybarArmed = true;
    document.body.classList.add("mb-on");
    window.setTimeout(() => { if (performance.now() >= buybarJumpUntil) settleBuybar(); }, 700);
    settleBuybar();
  }

  /* ---------- the chart below the card: pillars, day master, elements -------- */

  const ELEMENT_CLASS = { Wood: "elem-wood", Fire: "elem-fire", Earth: "elem-earth", Metal: "elem-metal", Water: "elem-water" };

  function esc(value) {
    return String(value == null ? "" : value)
      .replace(/&/g, "&amp;").replace(/</g, "&lt;").replace(/>/g, "&gt;")
      .replace(/"/g, "&quot;").replace(/'/g, "&#39;");
  }

  function hiddenBadge(pillar, rows) {
    if (!rows || !rows.length) return "";
    const main = rows[0];
    const detail = rows.map((row) =>
      `${row.stem} ${row.god.english} ${row.god.hanja} (${row.role_korean})`).join(" · ");
    const chars = rows.map((row) =>
      `<span class="hs-hz" title="${esc(row.stem + " · " + row.god.english + " " + row.god.hanja)}">${esc(row.stem)}</span>`).join("");
    return `<div class="hs-badge" title="Hidden stems (藏干) in ${esc(pillar.branch)}: ${esc(detail)}">` +
      `<span class="hs-tag">藏</span><span class="hs-row">${chars}</span>` +
      `<span class="hs-main">${esc(main.god.english)}</span></div>`;
  }

  function pillarCard(label, pillar, plain, god, hidden) {
    const card = document.createElement("div");
    card.className = "pillar-card";
    const feel = plain && plain.feel
      ? `<div class="feel" title="${plain.line || ""}">${plain.feel}</div>` : "";
    let tenGod = "";
    if (god && god.stem_god) {
      const stemGod = god.stem_god;
      const godTip = god.branch_god
        ? ` title="${god.branch_god.english} ${god.branch_god.hanja} — ${god.branch_god.stem} inside ${god.branch}"`
        : "";
      tenGod = `<div class="god"${godTip}><span class="god-en">${stemGod.english}</span> ` +
        `<span class="god-hz">${stemGod.hanja}</span></div>`;
    }
    card.innerHTML = `
      <div class="lbl">${label}</div>
      <div class="ch">${pillar.hanja}</div>
      <div class="ro">${pillar.roman}</div>
      <div class="ro ro-el">${pillar.element}</div>${tenGod}${feel}${hiddenBadge(pillar, hidden)}`;
    return card;
  }

  function renderPillars(grid, chart, tenGods, hiddenTable) {
    if (!grid || !chart) return;
    const labels = { year: "Year", month: "Month", day: "Day", hour: "Hour" };
    const plain = chart.plain || {};
    const plainPillars = plain.pillars || {};
    grid.innerHTML = "";
    ["year", "month", "day", "hour"].forEach((key) => {
      const pillar = (chart.pillars || {})[key];
      if (pillar) {
        const card = pillarCard(labels[key], pillar, plainPillars[key],
                                (tenGods || {})[key], (hiddenTable || {})[key]);
        if (key === "day") card.classList.add("dm");
        grid.appendChild(card);
        return;
      }
      if (key !== "hour") return;
      const card = document.createElement("div");
      card.className = "pillar-card";
      card.innerHTML = `<div class="lbl">Hour</div><div class="ch" style="opacity:.35">?</div>
        <div class="ro">unknown time</div>`;
      grid.appendChild(card);
    });
  }

  function renderPartnerChart(chart) {
    const grid = $("#compatPillars");
    if (!grid || !chart) return;
    renderPillars(grid, chart, null, null);
    const dm = chart.day_master || {};
    const plainDay = (chart.plain && chart.plain.day) || {};
    const dmLine = $("#compatDayMaster");
    if (dmLine) {
      dmLine.innerHTML =
        `Their day master: <b>${dm.hanja} ${dm.roman}</b> — ${dm.yin_yang} ${dm.element}. ` +
        `Strongest element: <b>${chart.dominant_element}</b> · season: <b>${chart.season}</b>.` +
        (plainDay.line ? `<span class="dm-say">${plainDay.line}</span>` : "");
    }
    const sub = $("#compatPillarsSub");
    if (sub) {
      const input = chart.input || {};
      const known = input.time_known === true && input.hour !== null && input.hour !== undefined;
      const hour = known
        ? `at ${String(input.hour).padStart(2, "0")}:${String(input.minute || 0).padStart(2, "0")}`
        : "· birth time not given";
      const name = (input.name || "").trim();
      sub.textContent = `${name ? name + " · " : ""}born ${chart.solar_date} ${hour}`;
    }
  }

  function renderElements(chart) {
    const host = $("#chartElements");
    if (!host || !chart) return;
    host.innerHTML = "";
    const plain = chart.plain || {};
    const plainElements = plain.elements || {};
    Object.keys(chart.elements || {}).forEach((name) => {
      const count = chart.elements[name];
      const percent = (chart.element_percent || {})[name];
      const say = plainElements[name];
      const row = document.createElement("div");
      row.className = "elem-row";
      row.innerHTML = `<span class="elem-name"${say ? ` title="${esc(say.line || "")}"` : ""}>${esc(name)}` +
        `${say ? `<small>${esc(say.short)}</small>` : ""}</span>
        <span class="elem-bar"><i class="${ELEMENT_CLASS[name] || ""}" style="width:${Math.max(percent || 0, 2)}%"></i></span>
        <span class="elem-val">${count} · ${percent}%</span>`;
      host.appendChild(row);
    });
  }

  function render(data, birth, partner) {
    const chart = data.chart || {};
    const compat = data.compatibility;
    const partnerChart = data.partner_chart;

    const pillars = $("#chartPillars");
    renderPillars(pillars, chart, data.ten_gods, data.hidden_stems);

    const dm = chart.day_master || {};
    const dayLine = (chart.plain && chart.plain.day && chart.plain.day.line) || "";
    const dmLine = $("#chartDayMaster");
    if (dmLine) {
      dmLine.innerHTML =
        `Day master: <b>${dm.hanja} ${dm.roman}</b> — ${dm.yin_yang} ${dm.element}. ` +
        `Strongest element: <b>${chart.dominant_element}</b> · season: <b>${chart.season}</b>.` +
        (dayLine ? `<span class="dm-say">${dayLine}</span>` : "");
    }

    const jeol = chart.month_jeol || {};
    const jeolLine = $("#chartJeol");
    if (jeolLine) {
      jeolLine.innerHTML =
        `<span class="jeol-chip">Month opened by ${esc(jeol.english || "the solar term")} ${esc(jeol.name || "")}</span>` +
        `<span class="jeol-chip">Korean manse-ryeok · KASI-aligned jeolgi, to the minute</span>`;
    }

    const focusLine = $("#chartFocus");
    if (focusLine) {
      focusLine.innerHTML =
        `Reading focus: <b>${esc(data.concern_label || "Life reading (overall)")}</b> — ` +
        `the voice reading and the written report will speak to this.`;
    }

    renderElements(chart);

    const kicker = $("#chartKicker");
    const compatBox = $("#chartCompat");
    const pair = !!(compat && partnerChart);
    if (compatBox) {
      if (pair) {
        drawPairReading(data.pair_reading);
        renderPartnerChart(partnerChart);
        compatBox.hidden = false;
        if (kicker) kicker.textContent = "Your four pillars";
      } else {
        compatBox.hidden = true;
        if (kicker) kicker.textContent = "Your K-Saju · four pillars";
      }
    }

    /* The Hanji free reveal (12-29): only the visitor's own solo chart opens it
       — the core line (Day Master + strongest / missing element) and the one
       decisive 2027 month. A pair's own card stands above it. */
    const readingBox = $("#chartReading");
    if (readingBox) {
      if (!pair && data.reading && (data.reading.core_line || data.reading.verdict)) {
        drawMiniPillars(data.chart);
        drawReading(data.reading);
      } else {
        readingBox.hidden = true;
      }
    }
    /* One top door, not two: a pair already has its own compact CTA under the
       couple title line, so the reading card's copy stays quiet for a pair. */
    const cardTopCta = $("#crTopCta");
    if (cardTopCta) cardTopCta.hidden = pair;

    /* The four-section blurred plan is no longer part of the free page (12-29). */
    const teaserBox = $("#chartTeaser");
    if (teaserBox) teaserBox.hidden = true;

    /* The 12-29 free cut: a result (one chart or a pair) stands on its reveal
       card and the four pillars only — the day-master line, jeol chip, focus
       line and the element bars below the card stand down. */
    ["#chartDayMaster", "#chartJeol", "#chartFocus", "#chartElements"].forEach((sel) => {
      document.querySelectorAll(sel).forEach((node) => { node.hidden = true; });
    });

    /* The chart is drawn: the phone bar rises, so the $4.99 reading and the
       free 60-second chat stay one thumb away however far the card scrolls. */
    showBuybar();
    /* Their own chart has been drawn: the sample card under the form has done
       its job and steps out, so the result the page scrolls to is theirs alone. */
    const sampleCard = document.querySelector(".guide-smp");
    if (sampleCard) sampleCard.hidden = true;
    lastBirth = birth;
    lastPartner = partner || null;
  }

  function jumpToResult() {
    const result = $("#chartResult");
    if (!result) return;
    result.classList.add("show");
    try {
      let y = result.getBoundingClientRect().top + window.scrollY - 12;
      /* On a short phone the card's top door block can end below the fold:
         nudge the landing down by the overflow (capped at 140px) so the whole
         block — the button, the free chat and the "Next: Gumroad…" line — is
         on the first screen. On 390x844 and wider it already fits. */
      const door = visibleTopDoor();
      if (door) {
        const over = (door.getBoundingClientRect().bottom + window.scrollY) - y - (window.innerHeight - 8);
        if (over > 0) y += Math.min(over, 140);
      }
      const top = Math.max(0, y);
      window.scrollTo({ top, behavior: "smooth" });
      if (door) {
        /* The bar is decided at the landing, not mid-flight. */
        settleBuybar(top);
        buybarJumpUntil = performance.now() + 650;
        window.setTimeout(() => { buybarJumpUntil = 0; settleBuybar(); }, 700);
      }
    } catch (e) {
      result.scrollIntoView({ block: "start" });
    }
  }

  function chartPayload(birth, partner) {
    const body = {
      // Which tool page drew it (the same short token the checkout beacon
      // sends): the server files the chart under this page even if the
      // browser sends no Referer.
      page: isCompatPage() ? "compatibility" : "calculator",
      calendar: birth.calendar || "solar",
      year: birth.year, month: birth.month, day: birth.day,
      leap: !!birth.leap,
      time_known: !!birth.time_known,
      hour: birth.time_known ? birth.hour : null,
      minute: birth.time_known ? (birth.minute || 0) : 0,
      gender: birth.gender || "unspecified",
      tz_offset: Number(birth.tz_offset === undefined ? 9 : birth.tz_offset),
      concern: birth.concern || "general",
      birth_place: birth.birth_place || ""
    };
    if (partner && partner.dob) body.partner = partner;
    return body;
  }

  async function submit(event) {
    if (event) event.preventDefault();
    const msg = $("#chartMsg");
    const button = $("#chartBtn");
    const field = $("#birthDate");
    const partnerField = $("#partnerDate");

    const birth = readBirth();
    if (!birth) {
      if (msg) {
        msg.className = "form-msg";
        msg.textContent = "Pick your birth date to see your free 2027 chart.";
      }
      dateSheet.open({
        mode: "chart",
        message: "Pick your birth date to see your free 2027 chart.",
        field: field || $("#birthDate"),
        after: (iso) => {
          if (field) { field.value = iso; field.removeAttribute("aria-invalid"); }
          const native = $("#birthDateNative");
          if (native) native.value = iso;
          const form = $("#chartForm");
          if (form) {
            try { form.requestSubmit(); }
            catch (e) { form.dispatchEvent(new Event("submit", { cancelable: true })); }
          }
        }
      });
      return;
    }
    if (birth.year < 1900 || birth.year > 2050) {
      if (msg) {
        msg.className = "form-msg bad";
        msg.textContent = "Please use a birth year between 1900 and 2050.";
      }
      return;
    }
    let partner = null;
    if (isCompatPage() && partnerField && partnerField.value.trim()) {
      partner = readPartner();
      if (!partner) {
        if (msg) {
          msg.className = "form-msg bad";
          msg.textContent = "Add your partner's date of birth as YYYY-MM-DD — e.g. 1992-03-10 — or leave it empty for your own chart.";
        }
        try { partnerField.focus(); } catch (e) { /* focus is a nicety */ }
        return;
      }
    }

    if (button) button.disabled = true;
    if (msg) {
      msg.className = "form-msg";
      msg.textContent = partner ? "Drawing both charts…" : "Drawing your four pillars…";
    }
    remember(birth);
    try {
      const response = await fetch("/api/chart-preview", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify(chartPayload(birth, partner))
      });
      const data = await response.json().catch(() => ({}));
      if (!response.ok) throw new Error(data.detail || "Could not draw that chart — check the date and try again.");
      render(data, birth, partner);
      /* The visitor's own chart (or the pair's) takes the sample bar and the
         sample kicker back. */
      setSampleBar(false, false);
      const kicker = $("#chartKicker");
      if (kicker && !partner) kicker.textContent = "Your K-Saju · four pillars";
      jumpToResult();
      if (msg) {
        msg.className = "form-msg";
        msg.textContent = partner
          ? "Both charts are ready — the two of you, then your own reading card, just below."
          : "Your chart is ready — your reading card, four pillars and 2027 moves are just below.";
      }
    } catch (error) {
      if (msg) {
        msg.className = "form-msg bad";
        msg.textContent = (error && error.message) || "Could not draw that chart — please try again.";
      }
    }
    if (button) button.disabled = false;
  }

  /* ---------- a sample reading before any date is typed ---------- */

  /* The same 1992-05-18 London chart the home hero card and the sample card
   * under the form show. It carries sample: true, so the server does not count
   * it on the funnel and does not spend the visitor's chart rate limit. One
   * tap draws the full reading card — verdict, hits, elements, 2027 moves and
   * the $4.99 door — for a reader who has not typed a birthday yet; the
   * free-chat doors still ask for their own date because no birth was set. */
  const SAMPLE_BIRTH = {
    calendar: "solar", year: 1992, month: 5, day: 18, leap: false,
    time_known: false, hour: null, minute: 0, gender: "unspecified",
    tz_offset: 1, concern: "new_year", birth_place: "London"
  };
  /* The couple page's sample: the same 1992-05-18 London chart on one side,
     a fictional 1991-09-14 Seoul chart on the other, so "Try a sample couple →"
     shows the pair reading a couple page promises — the same /api/chart-preview
     reply a real two-date submit draws, with sample: true (never counted). */
  const SAMPLE_PARTNER = {
    dob: "1991-09-14", calendar: "solar", leap: false,
    birth_time: "", gender: "unspecified", name: "", birth_place: "Seoul"
  };
  /* The Love & Ex Timing arrival's sample: one date (the same 1992-05-18 London
     chart) with the love focus, so one tap draws the solo "Your free 2027 love
     reveal" a one-date submit draws — never a couple the page no longer
     promises. sample: true keeps it off the funnel. */
  const SAMPLE_LOVE_BIRTH = {
    calendar: "solar", year: 1992, month: 5, day: 18, leap: false,
    time_known: false, hour: null, minute: 0, gender: "unspecified",
    tz_offset: 1, concern: "love", birth_place: "London"
  };
  let sampleData = null;
  let sampleCoupleData = null;
  let sampleLoveData = null;

  async function fetchSample() {
    if (sampleData) return sampleData;
    const response = await fetch("/api/chart-preview", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ sample: true, birth: SAMPLE_BIRTH })
    });
    if (!response.ok) throw new Error("sample");
    sampleData = await response.json();
    return sampleData;
  }

  async function fetchSampleCouple() {
    if (sampleCoupleData) return sampleCoupleData;
    const response = await fetch("/api/chart-preview", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ sample: true, birth: SAMPLE_BIRTH, partner: SAMPLE_PARTNER })
    });
    if (!response.ok) throw new Error("sample");
    sampleCoupleData = await response.json();
    return sampleCoupleData;
  }

  async function fetchSampleLove() {
    if (sampleLoveData) return sampleLoveData;
    const response = await fetch("/api/chart-preview", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ sample: true, birth: SAMPLE_LOVE_BIRTH })
    });
    if (!response.ok) throw new Error("sample");
    sampleLoveData = await response.json();
    return sampleLoveData;
  }

  async function openGuideSample() {
    const result = $("#chartResult");
    if (!result) return;
    const msg = $("#chartMsg");
    const couple = isCompatPage();
    /* The Love & Ex Timing arrival is answered from one date, so its sample is
       the one-date love reading ("Your free 2027 love reveal"). The marriage
       and plain couple page keep the sample couple. */
    const loveSolo = couple && arrivalCard === "ex";
    const pairSample = couple && !loveSolo;
    try {
      const data = pairSample ? await fetchSampleCouple()
        : (loveSolo ? await fetchSampleLove() : await fetchSample());
      try { if (window.ksTrackOnce) window.ksTrackOnce("sample_chart_open"); } catch (e) { /* a lost count is fine */ }
      render(data, null);
      /* Whose chart this is, said on the page: the same 1992-05-18 London
         chart the card above names — never counted as the visitor's own. */
      const kicker = $("#chartKicker");
      if (kicker) {
        if (pairSample) kicker.textContent = "Sample couple · 1992-05-18 London + 1991-09-14 Seoul · not yours";
        else kicker.textContent = "Sample chart · 1992-05-18 London · not yours";
      }
      if (msg) {
        msg.className = "form-msg";
        if (pairSample) msg.textContent = "This is a sample couple (18 May 1992, London + 14 Sep 1991, Seoul) — not yours. Enter your two dates above and your own charts take their place.";
        else msg.textContent = "This is a sample chart (18 May 1992, London) — not yours. Enter your date above and your own chart takes its place.";
      }
      setSampleBar(true, pairSample);
      jumpToResult();
    } catch (error) {
      if (msg) {
        msg.className = "form-msg bad";
        msg.textContent = "Could not open the sample chart just now — enter your date above for your own chart.";
      }
    }
  }

  /* The sample card names itself. A "Try a sample" tap draws the same Hanji
     card a visitor's own chart draws, scrolled to the top of the screen with
     the $4.99 door on it — so the bar at the head of the card says plainly that
     this is the 1992-05-18 London sample ("not yours") and gives the one way
     back: the date field the page scrolled past. The kicker sits at the foot of
     the card and the form message is off-screen by then. Every real chart keeps
     both bars hidden. */
  function setSampleBar(on, pair) {
    const solo = $("#crSample");
    const duo = $("#compatSample");
    if (solo) solo.hidden = !(on && !pair);
    if (duo) duo.hidden = !(on && pair);
  }

  /* "Enter your own birth date ↑": back up the page to the one field the date
     goes in, with the cursor already in it. */
  function backToOwnDate() {
    const field = $("#birthDate");
    if (!field) return;
    try {
      const y = field.getBoundingClientRect().top + window.scrollY - 96;
      window.scrollTo({ top: Math.max(0, y), behavior: "smooth" });
    } catch (e) {
      try { field.scrollIntoView({ block: "center" }); } catch (e2) { /* old browser */ }
    }
    try { field.focus({ preventScroll: true }); } catch (e) { /* a nicety */ }
  }

  /* An answer on Quora links straight to the tool (…?concern=love#guideTool).
     The browser's jump to that anchor leaves the page's own question above the
     screen — the h1 sat at -346px on a 390x844 phone — so a visitor who came
     from "will my ex come back in 2027?" landed on a bare date field with no
     headline and no brand in view (measured live 12-31: h1 -346 at 390x844,
     -257 at 375x667, -393 at 1440x900). The first screen is built so the
     heading, the question shelf and the date field with its button all fit
     together (button bottom 485px at 375x667, 628px at 390x844, 756px at
     1440x900), so an anchored arrival starts at the top of the page instead. */
  function startAnchoredArrivalAtTop() {
    if (window.location.hash !== "#guideTool") return;
    try { window.scrollTo(0, 0); } catch (e) { /* old browser */ }
  }

  /* The browser makes its own jump to the anchor when the page finishes
     loading, after this script has booted, so the top is put back once more
     after that jump. */
  function keepTopAfterTheAnchorJump() {
    startAnchoredArrivalAtTop();
    const alreadyLoaded = document.readyState === "complete";
    if (alreadyLoaded) return;
    window.addEventListener("load", () => {
      startAnchoredArrivalAtTop();
      window.requestAnimationFrame(startAnchoredArrivalAtTop);
      window.setTimeout(startAnchoredArrivalAtTop, 60);
    }, { once: true });
  }

  /* ---------- 2027-01-02 night: a phone tap on a date field opens the sheet ----
   * The home first screen opens the one-tap sheet (#ksDateSheet: year / month /
   * day selects, no keyboard) when the date field is tapped. The two tool pages
   * had the same sheet only after an empty submit, so their date field still
   * brought up an 8-digit keypad. Here the field tap opens the same sheet: on
   * /bazi-calculator the picked date submits the free chart at once; on
   * /bazi-compatibility a picked first date stays put while their date is still
   * empty (the second field opens the sheet too), and the chart submits as soon
   * as both dates are in. A desktop still types. */
  function wirePhoneDateSheet() {
    const phoneTouch = () => (window.matchMedia && window.matchMedia("(pointer: coarse)").matches)
      || ("ontouchstart" in window && window.innerWidth <= 640);
    [["#birthDate", "#birthDateNative"], ["#partnerDate", "#partnerDateNative"]].forEach((ids) => {
      const field = $(ids[0]);
      if (!field) return;
      ["pointerdown", "mousedown"].forEach((name) => field.addEventListener(name, (event) => {
        if (phoneTouch()) event.preventDefault();
      }));
      field.addEventListener("click", (event) => {
        if (!phoneTouch()) return;
        event.preventDefault();
        try { if (window.ksTrackOnce) window.ksTrackOnce("hook_dob_focus"); } catch (e) { /* fine */ }
        try { field.blur(); } catch (e) { /* fine */ }
        openSheetForDate(field, ids[1]);
      });
    });
  }

  function openSheetForDate(field, nativeSel) {
    const isPartner = field.id === "partnerDate";
    dateSheet.open({
      mode: "chart",
      field,
      title: isPartner ? "Pick their birth date \u2014 3 taps, no typing" : undefined,
      goText: isPartner ? "See our free couple chart \u2192" : undefined,
      after: (iso) => {
        field.value = iso;
        field.removeAttribute("aria-invalid");
        const native = $(nativeSel);
        if (native) native.value = iso;
        const partnerField = $("#partnerDate");
        const partnerSet = !!(partnerField && partnerField.value.trim());
        if (!isPartner && isCompatPage() && partnerField && partnerField.offsetParent !== null && !partnerSet) {
          const msg = $("#chartMsg");
          if (msg) {
            msg.className = "form-msg";
            msg.textContent = "Your date is set — now add theirs (optional), then tap the button below.";
          }
          return;
        }
        const form = $("#chartForm");
        if (form) {
          try { form.requestSubmit(); }
          catch (e) { form.dispatchEvent(new Event("submit", { cancelable: true })); }
        }
      }
    });
  }

  /* A birth date carried in the address (?dob=1990-03-15): the guide pages
     (day-master guides, the day-master hub, the 2027 Fire Goat guide) take the
     date in their own top field and send it here, so the visitor types it once
     and lands on their drawn chart. The field is filled and the form submitted
     at once; the date is then taken out of the address so a reload does not
     draw it a second time. Only the calculator page (one date) does this. */
  /* A sample carried in the address (?sample=1): the guide pages' "Try a sample
     chart" link lands on /bazi-calculator and opens the same 1992-05-18 London
     sample the sample tap draws (sample: true — never counted on the funnel),
     then the parameter leaves the address so a reload does not draw it twice. */
  let querySampleOpened = false;
  function applyQuerySample() {
    if (isCompatPage()) return;
    let raw = "";
    try { raw = new URLSearchParams(window.location.search).get("sample") || ""; } catch (e) { return; }
    if (!raw) return;
    try {
      const url = new URL(window.location.href);
      url.searchParams.delete("sample");
      window.history.replaceState(null, "", url.pathname + url.search + url.hash);
    } catch (e) { /* old browser */ }
    querySampleOpened = true;
    openGuideSample();
  }

  function applyQueryDob() {
    if (isCompatPage()) return;
    if (querySampleOpened) return;
    let raw = "";
    try { raw = new URLSearchParams(window.location.search).get("dob") || ""; } catch (e) { return; }
    if (!raw) return;
    const iso = isoFromDateText(raw);
    const parts = dateParts(iso);
    const field = $("#birthDate");
    if (!parts || !field) return;
    field.value = iso;
    const native = $("#birthDateNative");
    if (native) native.value = iso;
    try {
      const url = new URL(window.location.href);
      url.searchParams.delete("dob");
      window.history.replaceState(null, "", url.pathname + url.search + url.hash);
    } catch (e) { /* old browser */ }
    if (parts.year < 1900 || parts.year > 2050) return;
    submit();
  }

  /* ---------- boot ---------- */

  function init() {
    if (!guideTool()) return;
    wireDatePair("#birthDate", "#birthDateNative");
    wireDatePair("#partnerDate", "#partnerDateNative");
    wirePhoneDateSheet();
    setupChips();
    wireShelfInPlace();
    restore();
    applyQueryConcern();
    applyQueryCard();
    setupReadingTools();
    keepTopAfterTheAnchorJump();
    /* The phone bar follows the reading card's top door block: stands down while
       the block is in the bar's band, rises again when it has scrolled away. */
    const followBuybar = () => {
      if (performance.now() >= buybarJumpUntil) settleBuybar();
    };
    window.addEventListener("scroll", followBuybar, { passive: true });
    window.addEventListener("resize", followBuybar, { passive: true });
    const form = $("#chartForm");
    if (form) form.addEventListener("submit", submit);
    const sampleBtn = $("#guideSampleOpen");
    if (sampleBtn) sampleBtn.addEventListener("click", openGuideSample);
    ["#crOwnDate", "#compatOwnDate"].forEach((sel) => {
      const btn = $(sel);
      if (btn) btn.addEventListener("click", backToOwnDate);
    });
    applyQuerySample();
    applyQueryDob();
  }

  if (document.readyState === "loading") {
    document.addEventListener("DOMContentLoaded", init);
  } else {
    init();
  }
})();
