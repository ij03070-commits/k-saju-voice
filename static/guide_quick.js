/* The guide pages' own birth-date fields (the ten day-master guides, the
 * day-master hub and the 2027 Fire Goat guide).
 *
 * A reader who lands on a guide already has a birth date in hand. The top row
 * takes it right where they are reading, and since 2027-01-02 12:30 a second
 * field sits under the paragraph that tells them to open their own chart
 * ("Find your own chart", "Find yours in ten seconds", "The months in words"),
 * so the intent moment 2,700–7,000px down the page has the same one-field
 * door. Either form hands the date to the one-field calculator as
 * /bazi-calculator?dob=YYYY-MM-DD, where guide_chart.js fills its own date
 * field and draws the free reading card at once. The date is typed once. The
 * same date typed on a number pad (19900315) or with slashes (03/15/1990) is
 * read the way guide_chart.js reads it (day-first or month-first by the
 * browser's own language), and an incomplete date says so here instead of
 * sending the reader on. With no script the form's own GET submit still lands
 * on the same calculator address with the same dob=.
 */
(function () {
  "use strict";

  const form = document.getElementById("seoQuickForm");
  const field = document.getElementById("seoQuickDob");
  const msg = document.getElementById("seoQuickMsg");

  /* Day-first or month-first: the browser's own language list, the same rule
     guide_chart.js uses (en-US writes 03/15/1990, most other places 15/03). */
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

  function isoFromShortDigits(digits) {
    if (digits.length === 6) {
      const shortYear = Number(digits.slice(2, 6));
      if (shortYear < 1930) return "";
    }
    const candidates = digits.length === 7
      ? [
        `${digits.slice(3, 7)}-${digits.slice(0, 2)}-0${digits.slice(2, 3)}`,
        `${digits.slice(3, 7)}-0${digits.slice(0, 1)}-${digits.slice(1, 3)}`,
        `${digits.slice(3, 7)}-0${digits.slice(2, 3)}-${digits.slice(0, 2)}`,
        `${digits.slice(3, 7)}-${digits.slice(1, 3)}-0${digits.slice(0, 1)}`
      ]
      : [
        `${digits.slice(2, 6)}-0${digits.slice(0, 1)}-0${digits.slice(1, 2)}`,
        `${digits.slice(2, 6)}-0${digits.slice(1, 2)}-0${digits.slice(0, 1)}`
      ];
    for (let i = 0; i < candidates.length; i += 1) {
      const parts = dateParts(candidates[i]);
      if (parts && parts.year >= 1900 && parts.year <= 2050) return candidates[i];
    }
    return "";
  }

  /* The date as typed, in the shapes people write it: 1990-03-15, 03/15/1990,
     15.03.1990, 19900315, 3151990. Returns "" when it is not a real date. */
  function parseDate(raw) {
    const text = String(raw || "").trim();
    if (!text) return "";
    const named = /^(\d{1,2})[-./ ](\d{1,2})[-./ ](\d{4})$/.exec(text);
    if (named) {
      let month = Number(named[1]);
      let day = Number(named[2]);
      if (month > 12 && day <= 12) {
        const swap = month;
        month = day;
        day = swap;
      }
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
    if (digits.length === 8) return isoFromDigits(digits);
    if (digits.length === 6 || digits.length === 7) {
      const short = isoFromShortDigits(digits);
      if (short) return short;
    }
    const parts = /^(\d{4})[-./ ](\d{1,2})[-./ ](\d{1,2})$/.exec(text);
    if (parts) {
      const iso = `${parts[1]}-${parts[2].padStart(2, "0")}-${parts[3].padStart(2, "0")}`;
      if (dateParts(iso)) return iso;
    }
    return "";
  }

  /* One birth-date form, wired with its own field and its own status line.
     The top row (#seoQuickForm) and the mid-article field (#seoMidForm) share
     these rules; each says its own message and marks its own field. */
  function bindForm(form, field, msg) {
    if (!form || !field) return;

    function say(text, bad) {
      if (!msg) return;
      msg.textContent = text || "";
      msg.className = "seo-quick-msg" + (bad ? " bad" : "");
    }

    function clearInvalid() {
      field.removeAttribute("aria-invalid");
    }

    /* Eight digits typed on a number pad write themselves out as a date the
       moment they are whole (19900315 → 1990-03-15), like the tool page. */
    function snapTypedDate() {
      const raw = field.value || "";
      const digits = raw.replace(/\D/g, "");
      if (digits.length !== 8 && digits.length !== 7) return;
      const iso = digits.length === 8 ? isoFromDigits(digits) : isoFromShortDigits(digits);
      if (iso && iso !== raw && dateParts(iso)) field.value = iso;
    }

    /* A returning reader who typed a date on this site before finds it already
       in the field: one tap and their chart opens. Only this browser's own
       saved date (localStorage ksaju.birth) is read. */
    function prefillSaved() {
      if (field.value) return;
      try {
        const saved = JSON.parse(localStorage.getItem("ksaju.birth") || "null");
        if (saved && saved.date && dateParts(saved.date)) field.value = saved.date;
      } catch (e) { /* private mode */ }
    }

    field.addEventListener("input", () => {
      snapTypedDate();
      clearInvalid();
      if (msg && msg.textContent) say("", false);
    });

    form.addEventListener("submit", (event) => {
      event.preventDefault();
      const iso = parseDate(field.value);
      if (!iso || !dateParts(iso)) {
        field.setAttribute("aria-invalid", "true");
        say("Enter your birth date as YYYY-MM-DD — for example 1990-03-15.", true);
        try { field.focus(); } catch (e) { /* a nicety */ }
        return;
      }
      const parts = dateParts(iso);
      if (parts.year < 1900 || parts.year > 2050) {
        field.setAttribute("aria-invalid", "true");
        say("Please use a birth year between 1900 and 2050.", true);
        try { field.focus(); } catch (e) { /* a nicety */ }
        return;
      }
      field.value = iso;
      clearInvalid();
      say("Opening your free chart…", false);
      window.location.href = "/bazi-calculator?dob=" + encodeURIComponent(iso);
    });

    prefillSaved();
  }

  bindForm(form, field, msg);

  /* The mid-article field (2027-01-02 12:30): every other quick form on the
     page is wired with the same rules, its own field and its own status line. */
  const forms = document.querySelectorAll("form.seo-quick-form");
  for (let i = 0; i < forms.length; i += 1) {
    const other = forms[i];
    if (other === form) continue;
    bindForm(other, other.querySelector('input[name="dob"]'), other.querySelector(".seo-quick-msg"));
  }
})();
