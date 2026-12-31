/* Consultation room: intake → WebRTC voice with the Realtime API → report. */
(function () {
  "use strict";

  const $ = (sel) => document.querySelector(sel);
  const OFFSETS = [
    [-12, "UTC−12:00"], [-11, "UTC−11:00"], [-10, "UTC−10:00 (Hawaii)"], [-9, "UTC−09:00 (Alaska)"],
    [-8, "UTC−08:00 (Los Angeles)"], [-7, "UTC−07:00 (Denver)"], [-6, "UTC−06:00 (Chicago)"],
    [-5, "UTC−05:00 (New York)"], [-4, "UTC−04:00 (New York, summer)"], [-3.5, "UTC−03:30"],
    [-3, "UTC−03:00 (São Paulo)"], [-2, "UTC−02:00"], [-1, "UTC−01:00"], [0, "UTC±00:00 (London)"],
    [1, "UTC+01:00 (Paris, Berlin)"], [2, "UTC+02:00"], [3, "UTC+03:00"], [3.5, "UTC+03:30"],
    [4, "UTC+04:00 (Dubai)"], [4.5, "UTC+04:30"], [5, "UTC+05:00"], [5.5, "UTC+05:30 (India)"],
    [6, "UTC+06:00"], [6.5, "UTC+06:30"], [7, "UTC+07:00 (Bangkok)"], [8, "UTC+08:00 (Beijing)"],
    [9, "UTC+09:00 (Seoul, Tokyo)"], [9.5, "UTC+09:30"], [10, "UTC+10:00 (Sydney)"],
    [11, "UTC+11:00"], [12, "UTC+12:00"], [13, "UTC+13:00"], [14, "UTC+14:00 (Kiritimati)"]
  ];

  const KS = window.KSAJU || {};
  const state = {
    startData: null,
    pc: null,
    dc: null,
    stream: null,
    audioCtx: null,
    turns: [],
    liveEl: null,
    liveText: "",
    /* the answer is typed into the bubble from this queue (see pushLiveMaster) */
    liveQueue: "",
    liveShown: "",
    liveFinal: null,
    liveTimer: null,
    startedAt: 0,
    timerId: null,
    remaining: 0,
    nudgeSent: false,
    /* the free minute's held-back answer: one cue, sent when the reader is free */
    demoStepTwoSent: false,
    demoCueSent: false,
    /* the visitor has said something: from then on the clock never speaks for them */
    seekerSpoke: false,
    responding: false,
    finished: false,
    connected: false,
    greeted: false,
    /* no microphone: the visitor reads with the keyboard */
    typingMode: false,
    typingHint: "",
    /* the typed room: no WebRTC at all, answers from the text model */
    chatOnly: false,
    chatBusy: false,
    /* the free chat preview: one minute of typed chat from the first question,
     * then the paid card. No question count — the minute is the meter. */
    demoChat: false,
    demoLocked: false,
    chatSeconds: (window.KSAJU && window.KSAJU.chatSeconds) || 0,
    secondsLeft: (window.KSAJU && window.KSAJU.secondsLeft) || 0,
    /* the free minute's own clock: 0 until the first question is sent */
    demoClockAt: 0,
    demoClockLeft: 0,
    demoCheckout: (window.KSAJU && window.KSAJU.demoCheckout) || "",
    /* the spoken room: the Realtime session is the ear, gpt-4.1 the mind, and the
     * speech model the mouth — one answer, one file, spoken word for word */
    voiceBusy: false,
    speaking: false,
    speakingText: "",
    speakingIndex: -1,
    speakingUrl: "",
    player: null,
    bargeAt: 0,
    pauseTimer: null,
    micCtx: null,
    micAnalyser: null,
    micSamples: null,
    echoHeard: 0,
    /* the last-minute note, carried with the next answer instead of a turn */
    /* the answer is written and heard sentence by sentence: these are the parts
     * of the turn being spoken (see resetVoice / voicePump) */
    voiceGen: 0,
    voiceQueue: [],
    voiceCurrent: null,
    voiceParts: 0,
    voiceIndex: -1,
    voiceText: "",
    voiceAwaitingParts: false,
    lateCue: "",
    queuedTurn: "",
    unlocked: false,
    upgrading: false,
    opening: "",
    /* chat or voice — a switch that stays usable while the room is open */
    entryMode: (window.KSAJU && window.KSAJU.entryMode) || "voice",
    micOn: false,
    micStream: null,
    silentStream: null,
    audioSender: null,
    liveDots: null,
    readerId: (window.KSAJU && window.KSAJU.reader) || "haneul",
    readerName: (window.KSAJU && window.KSAJU.readerName) || "Haneul",
    /* the owner's own test reading: free, repeatable, and kept out of the counts */
    testMode: !!(window.KSAJU && window.KSAJU.testMode),
    /* paid continuation */
    mode: KS.mode || "start",
    kind: KS.kind || "",
    maxSeconds: KS.maxSeconds || 300,
    extendSeconds: KS.extendSeconds || 300,
    extendMinutes: KS.extendMinutes || 5,
    extendPrice: KS.extendPrice || KS.price || "$4.99",
    canExtend: !!KS.canExtend,
    pendingExtensions: KS.pendingExtensions || 0,
    nextSeconds: 0,
    elapsedTotal: 0,
    pollTimer: null,
    pollDeadline: 0,
    countdownTimer: null,
    autoFinishAt: 0,
    extensionNo: 0,
    /* a step that waits for the answer to finish typing (the free card) */
    afterTurn: null,
    beatTimer: null,
    exitArmed: false,
    /* the visitor pressed Home: the page is on its way out on purpose */
    leavingHome: false,
    /* the 2027 talisman, drawn from the chart on the server (paid readings) */
    talisman: (window.KSAJU && window.KSAJU.talisman) || null,
    /* the same charm with its month and line sealed: the free minute's own */
    talismanPreview: (window.KSAJU && window.KSAJU.talisman_preview) || null
  };

  const READER_KEY = "ksaju.reader";

  function masterName() {
    return "Master " + (state.readerName || "Haneul");
  }

  function readerFace() {
    return `/static/readers/${encodeURIComponent(state.readerId || "haneul")}.webp`;
  }

  /* The clock in a bubble is the visitor's own, not UTC. */
  function sayTime() {
    const now = new Date();
    return String(now.getHours()).padStart(2, "0") + ":" + String(now.getMinutes()).padStart(2, "0");
  }

  function scrollChat(force) {
    const chat = $("#transcript");
    if (!chat) return;
    // Someone reading further up should not be yanked down by a new line.
    if (force || state.pinned !== false) chat.scrollTop = chat.scrollHeight;
    state.pinned = true;
  }

  /* In the free room the page itself is the scroller (the thread grows with
   * the answer instead of scrolling inside a fixed box). A tapped question
   * therefore sits low on the screen and the answer would be written below the
   * fold: bring the question the visitor just sent to the top of the screen so
   * the reply it earns writes into the space under it. */
  function bringQuestionIntoView() {
    if (state.kind !== "demo") return;
    const chat = $("#transcript");
    if (!chat) return;
    const turns = chat.querySelectorAll(".turn.seeker");
    const last = turns[turns.length - 1];
    if (!last) return;
    const top = last.getBoundingClientRect().top + window.scrollY - 76;
    if (top > window.scrollY + 2) {
      try { window.scrollTo({ top: top, behavior: "smooth" }); }
      catch (e) { window.scrollTo(0, top); }
    }
  }

  function savedReader() {
    try { return localStorage.getItem(READER_KEY) || ""; } catch (e) { return ""; }
  }

  function setupReaderPick() {
    const picks = Array.from(document.querySelectorAll("#readerPick .pick"));
    if (!picks.length) return;

    const apply = (pick, save) => {
      if (!pick) return;
      picks.forEach((other) => other.setAttribute("aria-pressed", String(other === pick)));
      state.readerId = pick.dataset.reader;
      state.readerName = pick.dataset.name;
      window.KSAJU.reader = state.readerId;
      window.KSAJU.readerName = state.readerName;
      if (save) { try { localStorage.setItem(READER_KEY, state.readerId); } catch (e) { } }
      const hint = $("#readerHint");
      if (hint) hint.textContent = `${state.readerName} — K-Saju · ${pick.dataset.title || ""} · ` +
        `voice ${pick.dataset.voice || ""}. Every reader is a K-Saju AI reader, not a human.`;
      // The compact bar of the room carries the same face and name.
      const face = $("#barAvatar");
      if (face) {
        face.src = readerFace();
        face.alt = `${state.readerName}, K-Saju AI reader`;
      }
      const barName = $("#roomBar .rb-name");
      if (barName) barName.textContent = state.readerName;
      const barRole = $("#barRole");
      if (barRole) barRole.textContent = "K-Saju · " + (pick.dataset.title || "");
      const input = $("#typeInput");
      if (input) input.placeholder = `Message ${state.readerName}…`;
      const sub = $("#intakeSub");
      if (sub) sub.textContent = sub.textContent.replace(/^[A-Z][a-z]+ reads/, `${state.readerName} reads`);
    };

    picks.forEach((pick) => pick.addEventListener("click", () => apply(pick, true)));
    const remembered = savedReader();
    const match = remembered ? picks.find((pick) => pick.dataset.reader === remembered) : null;
    const chosen = window.KSAJU.readerPinned ? null : match;
    if (chosen) apply(chosen, false);
  }

  /* ---------- date of birth: typed digits or a calendar ---------- */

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

  function setupDateField() {
    const text = $("#birthDate");
    const native = $("#birthDateNative");
    if (!text) return;
    const syncNative = () => {
      const iso = isoFromDateText(text.value);
      if (native && iso && dateParts(iso)) native.value = iso;
    };
    text.addEventListener("input", () => {
      const cleaned = text.value.replace(/[^\d./ -]/g, "").slice(0, 10);
      if (cleaned !== text.value) text.value = cleaned;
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

  /* ---------- intake ---------- */

  function buildTimezones() {
    const select = $("#tz");
    const browserOffset = -new Date().getTimezoneOffset() / 60;
    OFFSETS.forEach(([value, label]) => {
      const option = document.createElement("option");
      option.value = String(value);
      option.textContent = label;
      if (Math.abs(value - browserOffset) < 0.01) option.selected = true;
      select.appendChild(option);
    });
    if (!select.value) select.value = "9";
  }

  function setupChips() {
    const chips = Array.from(document.querySelectorAll(".chip[data-gender]"));
    chips.forEach((chip) => chip.addEventListener("click", () => {
      // One answer, and a way back: a second tap on the chosen pill clears it.
      const wasOn = chip.getAttribute("aria-pressed") === "true";
      chips.forEach((c) =>
        c.setAttribute("aria-pressed", String(c === chip && !wasOn)));
    }));
    const concerns = Array.from(document.querySelectorAll(".chip[data-concern]"));
    concerns.forEach((chip) => chip.addEventListener("click", () => {
      concerns.forEach((c) => c.setAttribute("aria-pressed", String(c === chip)));
    }));
  }

  function selectedGender() {
    const active = document.querySelector(".chip[data-gender][aria-pressed='true']");
    return active ? active.dataset.gender : "unspecified";
  }

  /* The focus is one tap where the room offers chips, the old dropdown where it
   * does not, and the 2027 year when neither was answered. */
  function selectedConcern() {
    const active = document.querySelector(".chip[data-concern][aria-pressed='true']");
    if (active) return active.dataset.concern;
    return valueOf("#concern") || "new_year";
  }

  /* The free demo folds most of the form away, so a field can be absent.
   * Reading a missing field as its default keeps one code path for both rooms. */
  function valueOf(sel) {
    const el = $(sel);
    return el && typeof el.value === "string" ? el.value : "";
  }

  function checkedOf(sel) {
    const el = $(sel);
    return !!(el && el.checked);
  }

  function setupCalendar() {
    const calendar = $("#calendar");
    if (!calendar) return;
    // Read from this form only: the two rooms share every id, and whichever
    // one is on screen must be the only one answering.
    const form = calendar.closest("form") || document;
    const chips = Array.from(form.querySelectorAll(".chip[data-calendar]"));
    const hint = form.querySelector("#leapHint");
    const label = form.querySelector("#dateLabel");
    const preview = form.querySelector("#solarPreview");

    /* The lunar date, converted while it is typed: "→ Solar 1973-02-14 ·
     * 양력 변환" under the field. The room draws the chart from the solar date,
     * so this is the visitor seeing the conversion before the reading starts. */
    let previewTimer = 0;
    let previewSeq = 0;
    const clearPreview = () => {
      if (!preview) return;
      preview.hidden = true;
      preview.textContent = "";
      preview.classList.remove("bad");
    };
    const showConversion = () => {
      if (!preview) return;
      if (calendar.value !== "lunar") { clearPreview(); return; }
      const text = form.querySelector("#birthDate");
      const iso = text ? isoFromDateText(text.value) : "";
      if (!iso || !dateParts(iso)) {
        clearPreview();
        return;
      }
      const leapBox = form.querySelector("#leap");
      const leap = !!(leapBox && leapBox.checked);
      const seq = ++previewSeq;
      preview.hidden = false;
      preview.classList.remove("bad");
      preview.textContent = "Converting…";
      fetch(`/api/lunar-to-solar?date=${encodeURIComponent(iso)}&leap=${leap ? "true" : "false"}`)
        .then((response) => response.json().then((data) => ({ ok: response.ok, data })))
        .then(({ ok, data }) => {
          if (seq !== previewSeq) return;   // a slower, older answer never wins
          if (!ok) {
            preview.classList.add("bad");
            preview.textContent = data.detail
              || "That lunar date does not exist — check the day or the leap month.";
            return;
          }
          preview.classList.remove("bad");
          preview.textContent = `→ Solar ${data.solar} · 양력 변환`;
        })
        .catch(() => {
          if (seq !== previewSeq) return;
          clearPreview();
        });
    };
    const sync = () => {
      const lunar = calendar.value === "lunar";
      if (hint) hint.hidden = !lunar;
      if (label) label.textContent = lunar ? "Lunar date of birth" : "Date of birth";
      chips.forEach((chip) =>
        chip.setAttribute("aria-pressed", String(chip.dataset.calendar === calendar.value)));
      showConversion();
    };
    // The calendar and the hour are in the open, right under the date: one tap
    // for solar or lunar, and the hour typed in — or left empty, which is unknown.
    chips.forEach((chip) => chip.addEventListener("click", () => {
      calendar.value = chip.dataset.calendar || "solar";
      calendar.dispatchEvent(new Event("change"));
    }));
    calendar.addEventListener("change", sync);

    const typed = form.querySelector("#birthDate");
    if (typed) {
      typed.addEventListener("input", () => {
        window.clearTimeout(previewTimer);
        previewTimer = window.setTimeout(showConversion, 300);
      });
      typed.addEventListener("blur", showConversion);
    }
    const nativePicker = form.querySelector("#birthDateNative");
    if (nativePicker) nativePicker.addEventListener("change", showConversion);
    const leapBox = form.querySelector("#leap");
    if (leapBox) leapBox.addEventListener("change", showConversion);
    sync();
    const time = $("#birthTime");
    const timeKnown = $("#timeKnown");
    if (time && timeKnown) {
      timeKnown.addEventListener("change", () => {
        time.disabled = timeKnown.checked;
        if (timeKnown.checked) time.value = "";
      });
    }
  }

  function restore() {
    let saved;
    try { saved = JSON.parse(localStorage.getItem("ksaju.birth") || "null"); } catch (e) { return; }
    if (!saved) return;
    if (saved.date) {
      $("#birthDate").value = saved.date;
      const nativePicker = $("#birthDateNative");
      if (nativePicker && dateParts(saved.date)) nativePicker.value = saved.date;
    }
    if (saved.time && $("#birthTime")) $("#birthTime").value = saved.time;
    if (saved.calendar && $("#calendar")) $("#calendar").value = saved.calendar;
    if (saved.tz !== undefined && $("#tz")) $("#tz").value = String(saved.tz);
    if (saved.concern && $("#concern")) $("#concern").value = saved.concern;
    if (saved.name && $("#name")) $("#name").value = saved.name;
    if (saved.email && $("#email")) $("#email").value = saved.email;
    if (saved.leap && $("#leap")) $("#leap").checked = true;
    if (saved.timeKnown === false && $("#timeKnown") && $("#birthTime")) {
      $("#timeKnown").checked = true; $("#birthTime").disabled = true;
    }
    if (saved.timeKnown === true && $("#timeKnown") && $("#birthTime")) {
      // A time given earlier is kept: the box is the only thing that hides it.
      $("#timeKnown").checked = false; $("#birthTime").disabled = false;
    }
    if (saved.gender) {
      document.querySelectorAll("[data-gender]").forEach((c) =>
        c.setAttribute("aria-pressed", String(c.dataset.gender === saved.gender)));
    }
    if (saved.concern) {
      const chips = document.querySelectorAll(".chip[data-concern]");
      if (chips.length) {
        chips.forEach((c) =>
          c.setAttribute("aria-pressed", String(c.dataset.concern === saved.concern)));
      }
    }
    if ($("#calendar")) $("#calendar").dispatchEvent(new Event("change"));
  }

  /* The birth city saved with the last chart, if there was one. */
  function savedPlace() {
    try {
      const saved = JSON.parse(localStorage.getItem("ksaju.birth") || "null");
      return (saved && saved.place) || "";
    } catch (e) { return ""; }
  }

  function readForm() {
    const parts = dateParts(isoFromDateText($("#birthDate").value));
    if (!parts) return null;
    const { year, month, day } = parts;
    const timeValue = valueOf("#birthTime");
    // An empty hour, or the box saying the hour is unknown, leaves the fourth
    // pillar out — no noon is put in its place.
    const timeKnown = !checkedOf("#timeKnown") && timeValue !== "";
    const [hour, minute] = timeKnown ? timeValue.split(":").map(Number) : [null, 0];
    return {
      name: valueOf("#name").trim(),
      email: valueOf("#email").trim(),
      reader_id: state.readerId,
      birth: {
        calendar: valueOf("#calendar") || "solar",
        year, month, day,
        leap: checkedOf("#leap") && valueOf("#calendar") === "lunar",
        time_known: timeKnown,
        hour: timeKnown ? hour : null,
        minute: timeKnown ? minute : 0,
        gender: selectedGender(),
        tz_offset: Number(valueOf("#tz") || 9),
        concern: selectedConcern(),
        /* A birthplace entered on the free chart is the chart they were shown;
         * the room draws the same one rather than quietly changing the hour. */
        birth_place: valueOf("#birthPlace") || savedPlace()
      },
      partner: partnerFormState() || undefined
    };
  }

  /* ---------- one chart or two: the partner's details ----------
   * The same shape the landing page uses: the pair's fields are hidden until the
   * compatibility mode is chosen, and the partner's lunar date gets the same live
   * conversion the seeker's gets. Without a partner the room is unchanged. */
  function compatMode() {
    const active = document.querySelector(".chip[data-compat][aria-pressed='true']");
    return active ? active.dataset.compat : "solo";
  }

  function partnerFormState() {
    if (compatMode() !== "pair" || !$("#partnerDate")) return null;
    const iso = isoFromDateText($("#partnerDate").value);
    if (!iso || !dateParts(iso)) return null;
    const timeValue = valueOf("#partnerTime");
    const calendar = valueOf("#partnerCalendar") || "solar";
    const active = document.querySelector("[data-pgender][aria-pressed='true']");
    return {
      dob: iso,
      calendar: calendar,
      leap: checkedOf("#partnerLeap") && calendar === "lunar",
      birth_time: timeValue || "",
      gender: active ? active.dataset.pgender : "unspecified",
      name: valueOf("#partnerName").trim()
    };
  }

  function setCompatMode(pair) {
    document.querySelectorAll(".chip[data-compat]").forEach((chip) =>
      chip.setAttribute("aria-pressed", String((chip.dataset.compat === "pair") === pair)));
    const fields = $("#partnerFields");
    if (fields) fields.hidden = !pair;
  }

  function setupPartner() {
    const fields = $("#partnerFields");
    if (!fields) return;
    const dateText = $("#partnerDate");
    const dateNative = $("#partnerDateNative");
    const calendar = $("#partnerCalendar");
    const preview = $("#partnerSolarPreview");
    const leapHint = $("#pLeapHint");

    document.querySelectorAll(".chip[data-compat]").forEach((chip) => {
      chip.addEventListener("click", () => {
        setCompatMode(chip.dataset.compat === "pair");
        if (fields.hidden === false && dateText) {
          try { dateText.focus(); } catch (e) { /* focus is a nicety */ }
        }
      });
    });
    document.querySelectorAll(".chip[data-pcalendar]").forEach((chip) => {
      chip.addEventListener("click", () => {
        calendar.value = chip.dataset.pcalendar === "lunar" ? "lunar" : "solar";
        document.querySelectorAll(".chip[data-pcalendar]").forEach((other) =>
          other.setAttribute("aria-pressed", String(other === chip)));
        if (leapHint) leapHint.hidden = calendar.value !== "lunar";
        showPartnerConversion();
      });
    });
    document.querySelectorAll("[data-pgender]").forEach((chip) => {
      chip.addEventListener("click", () => {
        document.querySelectorAll("[data-pgender]").forEach((other) =>
          other.setAttribute("aria-pressed", String(other === chip)));
      });
    });
    if (dateText) {
      dateText.addEventListener("input", () => {
        const digits = dateText.value.replace(/\D/g, "").slice(0, 8);
        let shaped = digits;
        if (digits.length > 4) shaped = digits.slice(0, 4) + "-" + digits.slice(4);
        if (digits.length > 6) shaped = shaped.slice(0, 7) + "-" + digits.slice(6);
        dateText.value = shaped;
        snapTypedDate(dateText);
        const iso = isoFromDateText(dateText.value);
        if (dateNative && dateParts(iso)) dateNative.value = iso;
        showPartnerConversion();
      });
    }
    if (dateNative) {
      dateNative.addEventListener("change", () => {
        if (!dateNative.value) return;
        if (dateText) dateText.value = dateNative.value;
        showPartnerConversion();
      });
    }
    if ($("#partnerLeap")) {
      $("#partnerLeap").addEventListener("change", showPartnerConversion);
    }

    let seq = 0;
    function showPartnerConversion() {
      if (!preview || !calendar) return;
      if (calendar.value !== "lunar") {
        preview.hidden = true;
        preview.textContent = "";
        preview.classList.remove("bad");
        return;
      }
      const iso = dateText ? isoFromDateText(dateText.value) : "";
      if (!iso || !dateParts(iso)) { preview.hidden = true; return; }
      const leap = !!($("#partnerLeap") && $("#partnerLeap").checked);
      const mine = ++seq;
      preview.hidden = false;
      preview.classList.remove("bad");
      preview.textContent = "Converting…";
      fetch(`/api/lunar-to-solar?date=${encodeURIComponent(iso)}&leap=${leap ? "true" : "false"}`)
        .then((response) => response.json().then((data) => ({ ok: response.ok, data })))
        .then(({ ok, data }) => {
          if (mine !== seq) return;
          if (!ok) {
            preview.classList.add("bad");
            preview.textContent = data.detail
              || "That lunar date does not exist — check the day or the leap month.";
            return;
          }
          preview.classList.remove("bad");
          preview.textContent = `→ Solar ${data.solar} · 양력 변환`;
        })
        .catch(() => { if (mine === seq) preview.hidden = true; });
    }
    // A compatibility link arrives with both people already in it.
    const carried = (window.KSAJU && window.KSAJU.prefillPartner) || {};
    if (carried.dob) {
      setCompatMode(true);
      if (dateText) dateText.value = carried.dob;
      if (dateNative && dateParts(carried.dob)) dateNative.value = carried.dob;
      if (carried.calendar === "lunar" && calendar) {
        calendar.value = "lunar";
        if (leapHint) leapHint.hidden = false;
        if (carried.leap && $("#partnerLeap")) $("#partnerLeap").checked = true;
        document.querySelectorAll(".chip[data-pcalendar]").forEach((chip) =>
          chip.setAttribute("aria-pressed", String(chip.dataset.pcalendar === "lunar")));
      }
      if (carried.birth_time && $("#partnerTime")) $("#partnerTime").value = carried.birth_time;
      if (carried.gender) {
        document.querySelectorAll("[data-pgender]").forEach((chip) =>
          chip.setAttribute("aria-pressed", String(chip.dataset.pgender === carried.gender)));
      }
      if (carried.name && $("#partnerName")) $("#partnerName").value = carried.name;
      showPartnerConversion();
    }
  }

  /* ---------- room UI ---------- */

  const STATUS = {
    connecting: ["Connecting…", "Opening a secure voice channel."],
    ready: ["Ready", "Speak whenever you like — the reader will greet you."],
    listening: ["I'm listening", "Speak naturally. Pause when you're done and the reader will answer."],
    speaking: [() => `${masterName()} is ${chatMode() ? "writing" : "speaking"}`,
               "You can interrupt at any time — just start talking."],
    ended: ["Reading complete", "Your written report is being prepared."]
  };

  /* A blocked microphone is not the end of a reading. The channel carries the
   * reader's voice either way, so the room joins with a silent local track and
   * the visitor types — these lines say so instead of leaving a dead stage. */
  const TYPING_HINTS = {
    mic: "Microphone blocked (often inside in-app browsers). Open in Chrome/Safari or allow mic & reload to speak — for now, listen and type your question below.",
    chosen: "Chat mode — nothing is played aloud. Type your question and press Enter; switch to Voice at the top any time.",
    note: "Your microphone is off. Switch to Voice above (or allow the microphone and reload) whenever you want to speak.",
    /* the free preview: typed only, sixty seconds from the first question, and
     * there is no voice to switch to */
    demo: "Type your first question below — the 60 seconds start when you send it."
  };

  function typingStatus(kind) {
    if (kind === "speaking") {
      if (chatMode()) return `${state.readerName} is writing the answer below — no sound is played.`;
      return `${state.readerName} is answering aloud — type below and it picks the question up next.`;
    }
    // The free room already carries its sentence in the strip above the
    // pillars: repeating it as a status line pushes the first question down a
    // phone screen, and after the first question it would be stale.
    if (state.kind === "demo" && chatMode()) return "";
    return state.typingHint || TYPING_HINTS.mic;
  }

  /* ---------- a quiet room: chat never reaches the speaker ----------
   * Two locks, not one. The player that carries the Realtime audio track is
   * muted and at zero volume, and the session itself is told to answer in text
   * — so even a stray audio frame has nowhere to go. Picking Voice undoes both. */
  function chatMode() {
    return state.entryMode === "chat";
  }

  function answerModalities() {
    return chatMode() ? ["text"] : ["audio"];
  }

  function sessionModalities() {
    // The API takes exactly ["text"] or ["audio"]; a voice answer still carries
    // its transcript, which is what the bubbles are built from.
    return chatMode() ? ["text"] : ["audio"];
  }

  function applySilence() {
    const audio = $("#remoteAudio");
    if (audio) {
      const quiet = chatMode();
      audio.muted = quiet;
      audio.volume = quiet ? 0 : 1;
    }
    // Sent again whenever the session is (re)opened; a closed channel ignores it.
    // `type` is required on the update, and the modalities are one or the other.
    send({ type: "session.update",
           session: { type: "realtime", output_modalities: sessionModalities() } });
  }

  function setStatus(kind, sub) {
    const entry = STATUS[kind] || [kind, ""];
    const title = typeof entry[0] === "function" ? entry[0]() : entry[0];
    let line = sub || entry[1];
    if (!sub && kind === "connecting" && chatMode()) {
      line = "Opening a quiet room — the reader answers in text. No sound is played.";
    }
    if (!sub && state.typingMode && (kind === "ready" || kind === "listening" || kind === "speaking")) {
      line = typingStatus(kind);
    }
    $("#stageTitle").textContent = title;
    $("#stageSub").textContent = line;
    const orb = $("#orb");
    orb.classList.remove("listening", "speaking");
    if (kind === "speaking") orb.classList.add("speaking");
    if (kind === "listening" || kind === "ready") orb.classList.add("listening");
  }

  function renderChartStrip(chart) {
    const strip = $("#chartStrip");
    strip.innerHTML = "";
    const labels = { year: "Year", month: "Month", day: "Day", hour: "Hour" };
    ["year", "month", "day", "hour"].forEach((key) => {
      const pillar = chart.pillars[key];
      const plain = (chart.plain && chart.plain.pillars && chart.plain.pillars[key]) || null;
      const chip = document.createElement("div");
      chip.className = "chart-chip" + (key === "day" ? " dm" : "");
      if (pillar && plain) chip.title = plain.line || plain.feel || "";
      chip.innerHTML = pillar
        ? `<span>${labels[key]}</span><b>${pillar.hanja}</b><span>${pillar.element}</span>`
          + (plain && plain.feel ? `<span class="chip-feel">${plain.feel}</span>` : "")
        : `<span>${labels[key]}</span><b style="opacity:.35">?</b><span>unknown</span>`;
      strip.appendChild(chip);
    });
    if (!$("#timer").hidden) return;
  }

  /* ---------- the visitor's own chart, in full ----------
   * The landing page's sample chart carries the hidden stems (藏干), the chart's
   * own combinations and clashes (合·沖·刑), the symbolic stars (神煞) and the
   * ten-year cycles (大運). The free room's chart is the visitor's own and must
   * not be thinner than the sample: the same four blocks are drawn here from the
   * chart the server just calculated. Nothing in them names a 2027 month or
   * date — that one line with the seal under them is where the paid reading
   * starts. The block folds to its head so the minute's conversation keeps the
   * room, and the head still says what is inside. */
  let chartBriefOpen = true;

  function paintHiddenStems(table, chart) {
    const host = $("#hiddenStems");
    if (!host) return;
    host.textContent = "";
    const labels = { year: "Year", month: "Month", day: "Day", hour: "Hour" };
    ["year", "month", "day", "hour"].forEach((key) => {
      const rows = (table && table[key]) || [];
      const pillar = (chart.pillars || {})[key];
      if (!pillar || !rows.length) return;
      const line = document.createElement("div");
      line.className = "hs-line";
      const head = document.createElement("span");
      head.className = "hs-line-head";
      head.textContent = `${labels[key]} ${pillar.branch}`;
      line.appendChild(head);
      rows.forEach((row) => {
        const item = document.createElement("span");
        item.className = "hs-item";
        const char = document.createElement("b");
        char.textContent = row.stem;
        const god = document.createElement("span");
        god.className = "hs-item-god";
        god.textContent = (row.god || {}).english || "";
        const role = document.createElement("span");
        role.className = "hs-item-role";
        role.textContent = `${row.role_korean || ""} · ${(row.god || {}).hanja || ""}`;
        item.appendChild(char);
        item.appendChild(god);
        item.appendChild(role);
        line.appendChild(item);
      });
      host.appendChild(line);
    });
  }

  function paintInteractions(interactions) {
    const host = $("#natalInteractions");
    const empty = $("#interactionsEmpty");
    if (!host) return;
    host.textContent = "";
    const items = (interactions && Array.isArray(interactions.items)) ? interactions.items : [];
    items.forEach((item) => {
      const row = document.createElement("li");
      const mark = document.createElement("span");
      mark.className = "astro-mark";
      mark.textContent = item.hanja || "";
      const text = document.createElement("span");
      text.textContent = item.text || "";
      row.appendChild(mark);
      row.appendChild(text);
      host.appendChild(row);
    });
    if (empty) empty.hidden = items.length > 0;
  }

  function paintStars(stars) {
    const host = $("#symbolicStars");
    const empty = $("#starsEmpty");
    if (!host) return;
    host.textContent = "";
    const list = (stars && Array.isArray(stars.stars)) ? stars.stars.slice() : [];
    const voidMark = stars && stars.void;
    if (voidMark && voidMark.line) list.push(voidMark);
    list.forEach((star) => {
      const row = document.createElement("li");
      const mark = document.createElement("span");
      mark.className = "astro-mark";
      mark.textContent = star.hanja || "";
      const text = document.createElement("span");
      text.textContent = star.line || "";
      row.appendChild(mark);
      row.appendChild(text);
      host.appendChild(row);
    });
    if (empty) empty.hidden = list.length > 0;
  }

  function paintLuck(luck) {
    const host = $("#chartLuck");
    if (!host) return;
    const cycles = (luck && Array.isArray(luck.cycles)) ? luck.cycles : [];
    if (!cycles.length) { host.hidden = true; return; }
    const row = $("#luckRow");
    row.innerHTML = "";
    cycles.forEach((cycle) => {
      const cell = document.createElement("div");
      cell.className = "luck-cell" + (cycle.now ? " now" : "");
      const god = cycle.ten_god || {};
      if (god.english) cell.title = `${cycle.hanja} — ${god.english} ${god.hanja || ""}`.trim();
      const lead = cycle.ellipsis ? "… " : "";
      cell.innerHTML = `<div class="luck-age">${lead}${cycle.ages}</div>` +
        `<div class="luck-hz">${cycle.hanja}</div>` +
        `<div class="luck-year">${cycle.from_year}</div>` +
        (cycle.now ? '<span class="luck-now">now</span>' : "");
      row.appendChild(cell);
    });
    const gate = luck.gate === "backward" ? "counted back" : "counted forward";
    const sub = $("#luckSub");
    if (sub) {
      const start = luck.start && luck.start.text ? luck.start.text : "birth";
      sub.textContent = `${gate} · starts at ${start} · ten years each`;
    }
    const note = $("#luckNote");
    if (note) {
      note.textContent = luck.note || "";
      note.hidden = !luck.note;
    }
    host.hidden = false;
  }

  function setChartBriefOpen(open) {
    const root = $("#chartBrief");
    if (!root) return;
    chartBriefOpen = !!open;
    root.classList.toggle("collapsed", !chartBriefOpen);
    const toggle = $("#chartBriefToggle");
    if (toggle) toggle.setAttribute("aria-expanded", chartBriefOpen ? "true" : "false");
    const label = $("#chartBriefState");
    if (label) label.textContent = chartBriefOpen ? "Hide" : "Show";
  }

  /* The head says what the box holds even when it is folded, so a chart is never
   * thin on this page: 藏干 12 · 合沖 3 · 神煞 2 · 大運 8. */
  function chartBriefCounts(extras) {
    const stems = Object.values((extras && extras.hidden_stems) || {})
      .reduce((total, rows) => total + (Array.isArray(rows) ? rows.length : 0), 0);
    const marks = ((extras && extras.interactions) || {}).items || [];
    const stars = ((extras && extras.symbolic_stars) || {}).stars || [];
    const voidMark = ((extras && extras.symbolic_stars) || {}).void;
    const cycles = ((extras && extras.luck_pillars) || {}).cycles || [];
    const parts = [];
    if (stems) parts.push(`藏干 ${stems}`);
    if (marks.length) parts.push(`合·沖 ${marks.length}`);
    const starCount = stars.length + (voidMark && voidMark.line ? 1 : 0);
    if (starCount) parts.push(`神煞 ${starCount}`);
    if (cycles.length) parts.push(`大運 ${cycles.length}`);
    return parts.join(" · ");
  }

  /* `extras` is the four blocks the server calculated for this chart — from the
   * room's start reply, or from the page itself when a free room is opened
   * again. Without them there is nothing to draw and the box stays hidden. */
  function renderChartBrief(chart, extras, options) {
    const root = $("#chartBrief");
    if (!root || state.kind !== "demo") return;
    if (!chart || !chart.pillars || !extras) return;
    const hasAny = (extras.hidden_stems && Object.keys(extras.hidden_stems).length)
      || (extras.symbolic_stars && extras.symbolic_stars.stars)
      || (extras.luck_pillars && extras.luck_pillars.cycles);
    if (!hasAny) return;
    paintHiddenStems(extras.hidden_stems || {}, chart);
    paintInteractions(extras.interactions || {});
    paintStars(extras.symbolic_stars || {});
    paintLuck(extras.luck_pillars || {});
    const count = $("#chartBriefCount");
    if (count) count.textContent = chartBriefCounts(extras);
    root.hidden = false;
    setChartBriefOpen(!(options && options.open === false));
  }

  /* The first question opens the minute, so the chart folds to its head and the
   * answer gets the room. The chart is still one tap away. */
  function foldChartBrief() {
    if (!chartBriefOpen) return;
    if (!$("#chartBrief") || $("#chartBrief").hidden) return;
    setChartBriefOpen(false);
  }

  function addTurn(role, text) {
    const clean = (text || "").trim();
    if (!clean) return;
    const last = state.turns[state.turns.length - 1];
    if (last && last.role === role && last.text === clean) return;
    const turn = { role, text: clean, at: sayTime() };
    state.turns.push(turn);
    renderTurn(turn);
  }

  /* A bubble: the reader on the left with her face, the visitor on the right. */
  function bubble(role) {
    const wrap = document.createElement("div");
    wrap.className = "turn " + role;
    if (role === "master") {
      const face = document.createElement("img");
      face.className = "turn-face";
      face.src = readerFace();
      face.alt = "";
      face.width = 30;
      face.height = 30;
      face.loading = "lazy";
      wrap.appendChild(face);
    }
    const body = document.createElement("div");
    body.className = "turn-body";
    const who = document.createElement("div");
    who.className = "who";
    const txt = document.createElement("div");
    txt.className = "txt";
    body.appendChild(who);
    body.appendChild(txt);
    wrap.appendChild(body);
    return { wrap, body, who, txt };
  }

  function labelWho(who, role, at) {
    who.textContent = "";
    const name = document.createElement("b");
    name.textContent = role === "seeker" ? "You" : state.readerName;
    who.appendChild(name);
    if (role !== "seeker") {
      const tag = document.createElement("span");
      tag.className = "turn-tag";
      tag.textContent = "AI reader";
      who.appendChild(tag);
    }
    if (at) {
      const time = document.createElement("span");
      time.className = "turn-at";
      time.textContent = at;
      who.appendChild(time);
    }
  }

  function renderTurn(turn) {
    const role = turn.role === "seeker" ? "seeker" : "master";
    const { wrap, body, who, txt } = bubble(role);
    labelWho(who, role, turn.at || "");
    txt.textContent = turn.text;
    if (role === "master" && turn.text) body.appendChild(shareRow(turn.text));
    const chat = $("#transcript");
    if (chat) chat.appendChild(wrap);
    scrollChat();
  }

  function addDivider(text) {
    const el = document.createElement("div");
    el.className = "extend-divider";
    el.textContent = text;
    $("#transcript").appendChild(el);
    scrollChat();
  }

  /* ---------- the free room's three questions ---------- */
  /* A visitor who does not know what to ask is the bottleneck this room was
   * losing: three of the questions they actually have sit above the type box,
   * one tap each, and each one sends itself. They are gone the moment a
   * question is on its way, and never come back in a room that is locked. */
  function askedAlready() {
    return state.turns.some((turn) => turn && turn.role === "seeker");
  }

  function paintAskChips() {
    const box = $("#askChips");
    if (!box) return;
    box.hidden = !(state.demoChat && !state.demoLocked && !state.chatBusy && !askedAlready());
  }

  /* The three questions are this chart's own as soon as the chart exists: the
   * free room's start reply carries them, the first naming the 2027 month that
   * just called the visitor out, the other two the topics they came for. The
   * server-rendered three stay as the fallback for a reply without them. */
  function paintDemoAskChips(chips) {
    const box = $("#askChips");
    if (!box || !Array.isArray(chips) || !chips.length) return;
    const buttons = box.querySelectorAll(".ask-chip");
    chips.slice(0, buttons.length).forEach((text, index) => {
      const clean = String(text || "").trim();
      if (!clean) return;
      buttons[index].setAttribute("data-ask", clean);
      buttons[index].textContent = clean;
    });
  }

  /* The chart box's head is its own control: one tap folds it or opens it, and
   * what it holds is named on the head either way. */
  function setupChartBrief() {
    const toggle = $("#chartBriefToggle");
    if (!toggle) return;
    toggle.addEventListener("click", () => setChartBriefOpen(!chartBriefOpen));
  }

  function setupAskChips() {
    const box = $("#askChips");
    if (!box) return;
    box.addEventListener("click", (event) => {
      const chip = event.target.closest("[data-ask]");
      if (!chip || state.demoLocked || state.chatBusy) return;
      const input = $("#typeInput");
      if (!input || input.disabled) return;
      input.value = chip.getAttribute("data-ask") || (chip.textContent || "").trim();
      box.hidden = true;
      sendTyped();
    });
  }

  /* ---------- one line of the reading, passed on ---------- */
  /* A share carries the sharpest sentence of the answer and the address, and
   * nothing else: no birth date, no birth time, no chart. What the visitor
   * sends a friend is the line that made them go quiet. */
  const SHARE_URL = "https://ksajuvoice.com";

  function shareQuote(text) {
    let line = String(text || "").replace(/\s+/g, " ").trim();
    line = line.replace(/\b\d{4}-\d{2}-\d{2}\b/g, " ")
               .replace(/\b\d{1,2}:\d{2}\b/g, " ")
               .replace(/\(?\bborn\b[^.;]*/gi, " ")
               .replace(/\s+/g, " ").trim();
    const first = (line.match(/^.*?[.!?。？！](?=\s|$)/) || [line])[0].trim();
    const cut = first.length > 180 ? first.slice(0, 177).trimEnd() + "…" : first;
    return `${cut || "A reading from K-Saju"} — ${state.readerName}, K-Saju\n${SHARE_URL}`;
  }

  function toast(message) {
    let el = document.querySelector(".room-toast");
    if (!el) {
      el = document.createElement("div");
      el.className = "room-toast";
      el.setAttribute("role", "status");
      el.setAttribute("aria-live", "polite");
      document.body.appendChild(el);
    }
    el.textContent = message;
    el.classList.add("on");
    clearTimeout(state.toastTimer);
    state.toastTimer = setTimeout(() => el.classList.remove("on"), 2400);
  }

  function copyText(text) {
    if (navigator.clipboard && navigator.clipboard.writeText) {
      return navigator.clipboard.writeText(text);
    }
    return new Promise((resolve, reject) => {
      const area = document.createElement("textarea");
      area.value = text;
      area.setAttribute("readonly", "");
      area.style.position = "fixed";
      area.style.top = "-1000px";
      document.body.appendChild(area);
      area.select();
      let ok = false;
      try { ok = document.execCommand("copy"); } catch (e) { ok = false; }
      area.remove();
      if (ok) resolve(); else reject(new Error("copy failed"));
    });
  }

  async function shareReading(button, text) {
    const share = shareQuote(text);
    if (navigator.share) {
      try {
        await navigator.share({ title: "My K-Saju reading", text: share });
        toast("Shared.");
        return;
      } catch (error) {
        if (error && error.name === "AbortError") return;
      }
    }
    try {
      await copyText(share);
      if (button) { button.dataset.state = "done"; button.textContent = "Copied ✓"; }
      toast("Copied — paste it anywhere.");
    } catch (error) {
      toast("Could not copy — long-press the line instead.");
    }
  }

  /* Under a finished answer only: a half-typed bubble is not a reading yet. */
  function shareRow(text) {
    const row = document.createElement("div");
    row.className = "turn-share";
    const button = document.createElement("button");
    button.type = "button";
    button.className = "share-btn";
    button.dataset.share = "1";
    button.innerHTML = '<span aria-hidden="true">↗</span> Share this reading';
    button.addEventListener("click", () => shareReading(button, text));
    row.appendChild(button);
    return row;
  }

  function beginLiveMaster() {
    if (state.liveEl) return;
    const { wrap, body, who, txt } = bubble("master");
    labelWho(who, "master", sayTime());
    wrap.classList.add("live");
    const dots = document.createElement("div");
    dots.className = "turn-typing";
    dots.innerHTML = "<i></i><i></i><i></i>";
    body.appendChild(dots);
    $("#transcript").appendChild(wrap);
    state.liveEl = txt;
    state.liveDots = dots;
    state.liveText = "";
    state.liveQueue = "";
    state.liveShown = "";
    state.liveFinal = null;
    scrollChat();
  }

  /* The answer is not dumped into the bubble: it is typed out at the speed a
   * person reads. Deltas arrive in bursts (a chat turn often lands in one),
   * so they go into a queue and a 50 ms tick lets one letter at a time out —
   * about twenty letters a second, slow enough to read a single sentence
   * comfortably. Only a queue that has fallen far behind drains two letters at
   * once, so a long answer never lags minutes behind the voice. */
  const LIVE_TICK_MS = 50;

  function stopLiveTyping() {
    if (state.liveTimer) {
      clearInterval(state.liveTimer);
      state.liveTimer = null;
    }
  }

  function liveStep() {
    if (!state.liveEl) { stopLiveTyping(); return; }
    if (state.liveQueue) {
      // The free 60-second room cannot spend its minute on a slow typewriter:
      // its short answer lands at streaming pace, while a paid answer keeps
      // the reading pace below.
      const size = state.demoChat ? 6 : (state.liveQueue.length > 240 ? 2 : 1);
      state.liveShown += state.liveQueue.slice(0, size);
      state.liveQueue = state.liveQueue.slice(size);
      state.liveEl.textContent = state.liveShown;
      scrollChat();
    }
    if (!state.liveQueue) {
      stopLiveTyping();
      if (state.liveFinal !== null) finishLiveMaster();
    }
  }

  function startLiveTyping() {
    if (state.liveTimer) return;
    state.liveTimer = setInterval(liveStep, LIVE_TICK_MS);
  }

  function pushLiveMaster(delta) {
    beginLiveMaster();
    if (state.liveDots) { state.liveDots.remove(); state.liveDots = null; }
    state.liveText += delta;
    state.liveQueue += delta;
    startLiveTyping();
  }

  /* The turn is done being received; the last letters may still be in the
   * queue. The bubble keeps its .live class and the turn is only recorded once
   * the queue is empty, so the text finishes on screen at reading speed even
   * when the model sent all of it at once. */
  function finishLiveMaster() {
    const clean = (state.liveFinal !== null ? state.liveFinal : state.liveText || "").trim();
    const node = state.liveEl;
    const wrap = node ? node.closest(".turn") : null;
    stopLiveTyping();
    state.liveEl = null;
    state.liveQueue = "";
    state.liveShown = "";
    state.liveFinal = null;
    state.liveText = "";
    if (state.liveDots) { state.liveDots.remove(); state.liveDots = null; }
    if (wrap) wrap.classList.remove("live");
    if (!node) { if (clean) addTurn("master", clean); runAfterTurn(); return; }
    if (!clean) { if (wrap) wrap.remove(); return; }
    node.textContent = clean;
    // The answer is whole on screen: the line that landed can be passed on.
    const body = node.parentElement;
    if (body && !body.querySelector(".share-btn")) body.appendChild(shareRow(clean));
    const last = state.turns[state.turns.length - 1];
    if (!(last && last.role === "master" && last.text === clean)) {
      state.turns.push({ role: "master", text: clean, at: sayTime() });
    }
    runAfterTurn();
  }

  /* Something that must wait for the answer to be fully on screen — the free
   * preview's paid card, which would otherwise cover the last sentence. */
  function runAfterTurn() {
    const next = state.afterTurn;
    state.afterTurn = null;
    if (!next) return;
    try { next(); } catch (e) { /* a card never breaks the room */ }
  }

  function endLiveMaster(finalText) {
    if (!state.liveEl) {
      const clean = ((finalText !== undefined && finalText !== null && finalText !== "")
        ? finalText : state.liveText || "").trim();
      if (clean) addTurn("master", clean);
      runAfterTurn();
      return;
    }
    const text = (finalText !== undefined && finalText !== null && finalText !== "")
      ? finalText : state.liveText;
    state.liveFinal = (text || "").trim();
    // The streamed text is the answer already received: never re-type it, and
    // never cut it short. What is left in the queue is shown first.
    if (state.liveQueue) { startLiveTyping(); return; }
    finishLiveMaster();
  }

  /* A new turn, or the visitor talking over the reader, means the last bubble
   * is finished now: whatever is still waiting in the queue goes up at once and
   * the turn is recorded, so two answers never share one bubble. */
  function flushLiveMaster() {
    if (!state.liveEl) return;
    if (state.liveQueue) {
      state.liveShown += state.liveQueue;
      state.liveQueue = "";
      state.liveEl.textContent = state.liveShown;
    }
    finishLiveMaster();
  }

  function startTimer(seconds) {
    stopTimer();
    state.maxSeconds = seconds || state.maxSeconds || 300;
    state.startedAt = Date.now();
    state.nudgeSent = false;
    $("#timer").hidden = false;
    $("#endBtn").hidden = false;
    const tick = () => {
      const elapsed = Math.floor((Date.now() - state.startedAt) / 1000);
      const left = Math.max(0, state.maxSeconds - elapsed);
      state.remaining = left;
      const mm = String(Math.floor(left / 60)).padStart(2, "0");
      const ss = String(left % 60).padStart(2, "0");
      const timer = $("#timer");
      timer.textContent = `${mm}:${ss} left`;
      timer.classList.toggle("warn", left <= 60 && left > 20);
      timer.classList.toggle("urgent", left <= 20);
      // The last-minute cue belongs to a five-minute reading. A one-minute
      // demo would fire it on its first tick and the reader would open by
      // wrapping up, so short segments are left to the tease line instead.
      // The last-minute cue is a note for the answers still to come, not a turn
      // of its own: an unsolicited extra answer at second 240 would repeat what
      // was just said. It rides along with the next question instead.
      if (left <= 60 && state.maxSeconds > 90 && !state.nudgeSent) {
        state.nudgeSent = true;
        state.lateCue = "About one minute remains in this segment. From here keep it to two or three sentences a turn: the chart's evidence, the one thing that matters now, and the move — then stop and let them answer. Do not start a new topic, and do not spend the last minute selling.";
      }
      /* Step two has to land on time even when the visitor only listens: the two
         months are the point of the minute, and the timer keeps its pace. Sent
         only while the reader is silent AND the visitor has not said a word —
         once they speak, the minute belongs to their question, not the clock. */
      if (state.kind === "demo" && !state.demoStepTwoSent && !state.seekerSpoke &&
          state.maxSeconds >= 45 &&
          left <= state.maxSeconds - 20 && left > 15 &&
          !state.responding && !state.speaking && !state.voiceBusy && state.connected) {
        state.demoStepTwoSent = true;
        /* The cue carries its own months and dates: it is sent with the free
         * minute's own prompt, so the step-two sentence is this chart's. */
        cueTurn(demoCue("step2", "Step two of the free minute now: ONE short sentence, " +
          "under fifteen words, then stop. Name the month that asks the most first, with its " +
          "date, and if the words still fit, the month that opens a door. " +
          "Promise no event and invent no month, and never add a second sentence."));
      }
      /* Step two names the months; the move that changes the harder one, and the two windows
         2027 really turns on, are the paid answer. Step three opens the door instead of closing
         a topic: sent only while the reader is silent, because starting a response mid-sentence
         would cut them off. */
      if (state.kind === "demo" && !state.demoCueSent && !state.seekerSpoke && left <= 15 &&
          left > 3 && !state.responding && !state.speaking && !state.voiceBusy &&
          state.connected) {
        state.demoCueSent = true;
        cueTurn(demoCue("step3", "The free minute is nearly over, and this is step three: " +
          "ONE short sentence, under fifteen words — the exact move for that month and the two " +
          "2027 date windows are opened in the five minutes right below, computed from their own " +
          "chart; tap it and I will pick up from here. Say nothing about what the move is, " +
          "name no other month, no fear, no promise. Then stop talking."));
      }
      if (state.kind === "demo") {
        const tease = $("#demoTease");
        if (tease && left <= 10 && left > 0) {
          tease.hidden = false;
          tease.textContent = `${left}s left · the exact move for that month, the two ` +
            `2027 date windows, and the talisman cut for you — ${state.readerName} opens them in the 5 full minutes`;
        }
      }
      if (left === 0) {
        timeUp();
      }
    };
    state.timerId = setInterval(tick, 1000);
    tick();
  }

  function stopTimer() {
    if (state.timerId) clearInterval(state.timerId);
    state.timerId = null;
  }

  function segmentElapsed() {
    return state.startedAt ? Math.max(0, Math.round((Date.now() - state.startedAt) / 1000)) : 0;
  }

  /* ---------- the minutes are the buyer's, so they are counted as they go ----------
   * A paid reading is five short minutes on a phone: the tab gets closed, the
   * screen locks, the browser reloads. The room reports the seconds it has
   * spoken every few seconds, so whatever is left is known when the buyer comes
   * back through the same link — and a lost connssion never eats paid time. */
  function beat(sessionId, seconds) {
    try {
      const body = JSON.stringify({ session_id: sessionId, segment_sec: Math.max(0, Math.round(seconds)) });
      if (navigator.sendBeacon) {
        navigator.sendBeacon("/api/consult/beat", new Blob([body], { type: "application/json" }));
        return;
      }
      fetch("/api/consult/beat", {
        method: "POST", headers: { "Content-Type": "application/json" },
        body: body, keepalive: true
      }).catch(function () { /* a lost count is repaired by the next beat */ });
    } catch (e) { /* metering never interrupts a reading */ }
  }

  function startBeat(sessionId) {
    stopBeat();
    if (!sessionId || (KS.kind || "") !== "paid") return;
    state.beatTimer = setInterval(function () {
      if (state.finished) return;
      beat(sessionId, state.elapsedTotal + segmentElapsed());
    }, 10000);
  }

  function stopBeat() {
    if (state.beatTimer) clearInterval(state.beatTimer);
    state.beatTimer = null;
  }

  function beatNow() {
    const data = state.startData || {};
    if (!data.session_id || state.finished) return;
    if ((KS.kind || "") !== "paid") return;
    beat(data.session_id, state.elapsedTotal + segmentElapsed());
  }

  function closeVoice() {
    stopSpeaking(true);
    try { if (state.stream) state.stream.getTracks().forEach((t) => t.stop()); } catch (e) { }
    state.stream = null;
    state.micStream = null;
    state.silentStream = null;
    state.audioSender = null;
    state.micOn = false;
    try { if (state.pc) state.pc.close(); } catch (e) { }
    state.pc = null;
    state.dc = null;
    state.connected = false;
    state.greeted = false;
    state.responding = false;
    try { if (state.audioCtx) state.audioCtx.close(); } catch (e) { }
    state.audioCtx = null;
  }

  /* ---------- paid continuation ---------- */

  function timeUp() {
    if (state.finished) return;
    stopTimer();
    state.elapsedTotal += segmentElapsed();
    state.startedAt = 0;
    beatNow();
    endLiveMaster();
    closeVoice();
    if (state.kind === "demo" && $("#demoPanel")) {
      setStatus("ended", "Your 60 seconds are up. Everything you said is kept.");
      const tease = $("#demoTease");
      if (tease) tease.hidden = true;
      openDemoPanel();
      return;
    }
    setStatus("ended", "The five minutes are up. Everything you have said is kept.");
    if (!state.canExtend || !$("#extendPanel")) { finish("time"); return; }
    openExtensionPanel();
  }

  /* The one-minute demo stops short of the reading on purpose. The reader who
   * was just speaking is the offer: same chart, same question, five more
   * minutes, and the move that was held back is the first thing they say. */
  const DEMO_OFFER = {
    new_year: {
      title: "The month is named — the move inside it, the two 2027 date windows and the talisman that answers this chart are five warm minutes away.",
      hook: "the exact move that changes how the harder month lands, the day it has to " +
        "start, and the two 2027 date windows — the obvious one is not the one that counts"
    },
    love: {
      title: "The month your love line turns is named — the move inside it, the two 2027 date windows and the talisman cut for this chart are five warm minutes away.",
      hook: "the exact move that changes how that month lands in your love line, and the " +
        "two 2027 date windows for that bond"
    },
    career: {
      title: "The month your career line turns is named — the move inside it, the two 2027 date windows and the talisman cut for this chart are five warm minutes away.",
      hook: "the exact move that changes how that month lands in your career line, and the " +
        "two 2027 date windows for that choice"
    },
    wealth: {
      title: "The month your money line turns is named — the move inside it, the two 2027 date windows and the talisman cut for this chart are five warm minutes away.",
      hook: "the exact move that changes how that month lands in your money line, and the " +
        "two 2027 date windows for it"
    },
    health: {
      title: "The month your energy turns is named — the move inside it, the two 2027 date windows and the talisman cut for this chart are five warm minutes away.",
      hook: "the exact move that changes how that month lands in your energy, and the two " +
        "2027 date windows — one of them is a window to rest instead of push"
    },
    general: {
      title: "The month your 2027 flow turns is named — the move inside it, the two 2027 date windows and the talisman that answers this chart are five warm minutes away.",
      hook: "the exact move that changes how the harder month lands, the day it has to " +
        "start, and the two 2027 date windows — the obvious one is not the one that counts"
    }
  };

  /* The timed cues are written on the server with this chart's months in them,
     and fall back to the wording above only if the payload is old. */
  function demoCue(step, fallback) {
    const cues = (state.startData && state.startData.cues) || {};
    return (typeof cues[step] === "string" && cues[step].trim()) || fallback;
  }

  function demoConcern() {
    const chart = (state.startData && state.startData.chart) || {};
    return ((chart.input || {}).concern) || "general";
  }

  function openDemoPanel() {
    const panel = $("#demoPanel");
    if (!panel) return;
    panel.hidden = false;
    document.body.classList.add("room-extended");
    // The offer is the only thing to read now; the transcript is kept for the report.
    ["#transcript", "#typeBox", "#demoTease", "#chartStrip", "#chartTeaser"].forEach((sel) => { const el = $(sel); if (el) el.hidden = true; });
    ["#roomBar", "#stageSub"].forEach((sel) => { const el = $(sel); if (el) el.hidden = true; });
    const offer = DEMO_OFFER[demoConcern()] || DEMO_OFFER.general;
    const compat = state.startData && state.startData.compatibility;
    const title = $("#upsellTitle");
    if (title) {
      // A two-person minute ends on the pair: the chemistry stays on screen, and
      // the five minutes are sold as the months both charts share.
      title.textContent = compat
        ? "That is the chemistry between your two charts. The months you share — the one that " +
          "opens a door for both and the one that asks both to pace — open in the five minutes " +
          "below, and your 2027 talisman is already cut and waiting."
        : offer.title;
    }
    const hook = $("#upsellHook");
    if (hook) {
      hook.textContent = compat
        ? (compat.one_line || `${state.readerName} can read the two of you together.`)
        : `${state.readerName} can see ${offer.hook}.`;
    }
    showTalismanPreview("#demoTalisman");
    panel.scrollIntoView({ block: "nearest" });
  }

  /* ---------- the 2027 talisman ---------- */

  /* It is built on the server from the same chart the reading used, so the image
   * and the spoken reading cannot drift apart — and only for a paid reading: the
   * free minute gets the promise in its own panel, never the file. */
  function talismanData() {
    if (state.talisman) return state.talisman;
    const holder = document.getElementById("talismanJson");
    if (holder) {
      try { state.talisman = JSON.parse(holder.textContent || "null"); } catch (e) { state.talisman = null; }
    }
    return state.talisman;
  }

  /* Handed over when the five minutes are done and the panel is on screen. */
  function showTalisman(selector) {
    const root = $(selector);
    const talisman = talismanData();
    if (!root || !talisman || !window.KSTalisman) return;
    window.KSTalisman.mount(root, talisman, { shareTitle: "My 2027 talisman" });
    root.classList.add("talisman-in");
  }

  /* The free minute's own charm: the same sheet, cut from the same chart, with
   * the month and the line still sealed. What is already theirs is in it — the
   * day master in the seal, the year at the head — and what is not has to be
   * paid for. The month is not in this payload at all, so nothing in devtools
   * can open it, and there is no keep and no share. */
  function showTalismanPreview(selector) {
    const root = $(selector);
    const preview = state.talismanPreview;
    if (!root || !preview || !window.KSTalisman) return;
    const title = root.querySelector("[data-talisman-title]");
    if (title) {
      title.innerHTML = `Your 2027 talisman (bujeok) (Day Master: ` +
        `<b>${preview.glyph} ${preview.roman}</b>) is ready`;
    }
    const seal = root.querySelector("[data-talisman-seal]");
    if (seal) seal.textContent = `${preview.glyph} · ${preview.roman}`;
    window.KSTalisman.mount(root, preview, { locked: true });
  }

  function showStage() {
    document.body.classList.remove("room-extended");
    closeModeSheet();
    const panel = $("#extendPanel");
    if (panel) panel.hidden = true;
    ["#transcript", "#typeBox", "#roomBar", "#stageSub", "#chartStrip"].forEach((sel) => {
      const el = $(sel); if (el) el.hidden = false;
    });
    const cue = $("#demoTease");
    if (cue && state.kind === "demo") cue.hidden = true;
  }

  function openExtensionPanel(withCountdown) {
    const panel = $("#extendPanel");
    if (!panel) return;
    panel.hidden = false;
    document.body.classList.add("room-extended");
    // The five minutes are over: there is nothing to type into until they continue.
    const box = $("#typeBox");
    if (box) box.hidden = true;
    const cue = $("#demoTease");
    if (cue) cue.hidden = true;
    refreshExtensionButtons();
    if (withCountdown !== false) startAutoFinish(180);
    prepareCheckoutLink();
    showTalisman("#talismanExtend");
    panel.scrollIntoView({ block: "nearest" });
  }

  function refreshExtensionButtons() {
    const buy = $("#extendBuy");
    const start = $("#extendStart");
    if (!buy || !start) return;
    if (state.pendingExtensions > 0) {
      buy.hidden = true;
      start.hidden = false;
      start.disabled = false;
      $("#extendEyebrow").textContent = "Five more minutes are waiting";
    } else {
      start.hidden = true;
      buy.hidden = false;
    }
  }

  function startAutoFinish(seconds) {
    stopAutoFinish();
    state.autoFinishAt = Date.now() + seconds * 1000;
    const tick = () => {
      const left = Math.max(0, Math.round((state.autoFinishAt - Date.now()) / 1000));
      const mm = String(Math.floor(left / 60)).padStart(1, "0");
      const ss = String(left % 60).padStart(2, "0");
      const status = $("#extendStatus");
      if (status) status.textContent = `Your report is written automatically in ${mm}:${ss} unless you continue.`;
      if (left === 0) { stopAutoFinish(); finish("time"); }
    };
    state.countdownTimer = setInterval(tick, 1000);
    tick();
  }

  function stopAutoFinish() {
    if (state.countdownTimer) clearInterval(state.countdownTimer);
    state.countdownTimer = null;
  }

  async function prepareCheckoutLink() {
    const buy = $("#extendBuy");
    if (!buy || buy.dataset.ready === "1") return;
    // The page arrives with the card form's address already on the button, so
    // merely opening the room asks the server for nothing. This path is only for
    // a page built without it (an old page, or no extension product).
    const status = $("#extendStatus");
    try {
      const response = await fetch("/api/consult/extend/checkout", {
        method: "POST", headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ token: KS.token, session_id: (state.startData || {}).session_id || "" })
      });
      const data = await response.json();
      if (!response.ok) throw new Error(data.detail || "The checkout is not available.");
      buy.href = data.url;
      buy.dataset.ready = "1";
      if (!state.pendingExtensions && status && !state.countdownTimer) {
        status.textContent = "Payment is taken on Gumroad, in a new tab.";
      }
    } catch (error) {
      buy.dataset.ready = "";
      if (status) status.textContent = error.message;
    }
  }

  function stopPoll() {
    if (state.pollTimer) clearTimeout(state.pollTimer);
    state.pollTimer = null;
  }

  function pollForExtension() {
    if (state.pollTimer) return;
    state.pollDeadline = Date.now() + 20 * 60 * 1000;
    const status = $("#extendStatus");
    const step = async () => {
      if (state.finished) return;
      try {
        const url = "/api/consult/extend/status?token=" + encodeURIComponent(KS.token || "");
        const response = await fetch(url);
        if (response.ok) {
          const data = await response.json();
          state.pendingExtensions = data.pending || 0;
          if (state.pendingExtensions > 0) {
            stopPoll();
            if (status) status.textContent = "Payment confirmed — opening your five more minutes…";
            await beginExtension(state.entryMode);
            return;
          }
        }
      } catch (e) { /* a dropped poll is not a failure */ }
      if (Date.now() > state.pollDeadline) {
        stopPoll();
        if (status) status.textContent = "Still no confirmation. If Gumroad charged you, reply to the receipt and a person will add the time.";
        return;
      }
      state.pollTimer = setTimeout(step, 3000);
    };
    state.pollTimer = setTimeout(step, 2000);
  }

  async function beginExtension(mode) {
    state.entryMode = (mode || state.entryMode) === "chat" ? "chat" : "voice";
    applySilence();
    closeModeSheet();
    const start = $("#extendStart");
    const status = $("#extendStatus");
    if (start) start.disabled = true;
    let stream = null;
    if (state.entryMode === "voice") {
      try {
        stream = await requestMic();
      } catch (error) {
        // Same rule as the first segment: a blocked microphone does not cancel
        // minutes the visitor has paid for. Continue with the keyboard.
        console.warn("Microphone unavailable for the extension — typing mode", error);
        stream = null;
        state.typingHint = TYPING_HINTS.mic;
      }
    }
    state.typingMode = !stream;
    let data;
    try {
      const response = await fetch("/api/consult/extend/claim", {
        method: "POST", headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ token: KS.token, session_id: (state.startData || {}).session_id || "",
                               entry_mode: state.entryMode, turns: state.turns })
      });
      data = await response.json();
      if (!response.ok) throw new Error(data.detail || "The extension could not be opened.");
    } catch (error) {
      try { stream.getTracks().forEach((t) => t.stop()); } catch (e) { }
      if (status) status.textContent = error.message;
      if (start) start.disabled = false;
      pollForExtension();
      return;
    }
    if (data.status !== "active") {
      try { stream.getTracks().forEach((t) => t.stop()); } catch (e) { }
      state.pendingExtensions = data.pending || 0;
      if (status) status.textContent = "The payment is not confirmed yet — this page keeps checking.";
      if (start) start.disabled = false;
      pollForExtension();
      return;
    }
    state.startData = Object.assign({}, state.startData || {}, {
      session_id: data.session_id, client_secret: data.client_secret,
      model: data.model, voice: data.voice
    });
    state.opening = data.opening || "";
    state.greeted = false;
    state.pendingExtensions = 0;
    state.extensionNo = data.extension_no || state.extensionNo + 1;
    state.nextSeconds = data.max_seconds || state.extendSeconds;
    stopAutoFinish();
    showStage();
    addDivider(`— ${state.extendMinutes} more minutes —`);
    $("#stageTitle").textContent = "Continuing…";
    $("#stageSub").textContent = state.entryMode === "chat"
      ? "Reopening the room quietly — nothing is played aloud."
      : "Reopening the voice channel where you left off.";
    try {
      if (state.entryMode === "chat") {
        // The extra minutes are typed too: no channel, the text model answers.
        state.chatOnly = true;
        setModeButtons("chat");
        openChatOnly(data.chat_opening || "");
        if (data.chart) renderChartStrip(data.chart);
        return;
      }
      await connect(stream);
      setModeButtons(state.entryMode);
      if (state.typingMode) openTypingMode();
      if (data.chart) renderChartStrip(data.chart);
    } catch (error) {
      setStatus("connecting", "Could not reopen the voice channel: " + error.message);
      showReconnect();
    }
  }

  /* ---------- WebRTC ---------- */

  function send(message) {
    if (state.dc && state.dc.readyState === "open") {
      state.dc.send(JSON.stringify(message));
      return true;
    }
    return false;
  }

  function greet() {
    if (state.greeted) return;
    state.greeted = true;
    openTurn();
  }

  /* ---------- the master's mouth: gpt-4.1 writes, the speech model says it ----------
   * The Realtime session is the room's ear now. It hears where the seeker's turn
   * ended and transcribes it, and it is created with `create_response: false` so
   * it never answers on its own. The answer is written by the text model from the
   * whole chart (the same prompt the typed room uses) and spoken by the speech
   * model word for word — so the bubble on screen, the voice in the ear and the
   * written report are one text, and every brake (a tap on Chat, a question over
   * the reader, the clock) has only one thing to stop.
   *
   * The answer is played one sentence at a time (see the queue below): the first
   * sentence is heard while the rest is still being written, and the ones after
   * it are fetched while the one before is playing. One <audio> element stays the
   * room's mouth, so pause, resume, echo and barge-in all still have one thing to
   * hold.
   */
  function masterPlayer() {
    if (!state.player) {
      let el = document.getElementById("masterAudio");
      if (!el) {
        el = document.createElement("audio");
        el.id = "masterAudio";
        el.setAttribute("playsinline", "");
        document.body.appendChild(el);
      }
      el.preload = "auto";
      // The end of a part is not the end of the turn: the next sentence starts.
      el.addEventListener("ended", () => nextVoicePart());
      el.addEventListener("error", () => nextVoicePart());
      state.player = el;
    }
    return state.player;
  }

  /* ---------- the answer, sentence by sentence ----------
   * An answer is three to five sentences. It used to be one file: the room waited
   * for the model to finish writing it, then for the speech model to read all of
   * it, and only then did the first word play — six to twelve seconds in which a
   * phone shows a silent room and the visitor leaves. Now the first sentence is
   * fetched and played the moment it exists, and the next two are fetched while
   * it is being heard: a sentence takes about a second to make, which the
   * sentence before it covers.
   *
   * The server cuts the sentences (`/api/consult/speak` with `part`), never the
   * browser: the words spoken are the words stored, and the speech endpoint still
   * cannot be used as a free text-to-speech proxy.
   */
  const VOICE_FETCH_AHEAD = 2;

  function releaseVoiceUrls() {
    state.voiceQueue.forEach((entry) => {
      if (entry.url) { try { URL.revokeObjectURL(entry.url); } catch (e) { /* gone */ } }
      entry.url = "";
    });
  }

  /* A new answer, or the seeker taking the floor: whatever was queued or being
   * fetched belongs to the turn that is over. The generation makes every fetch
   * already in the air land as stale, so a late sentence can never speak over
   * the question that interrupted it. */
  function resetVoice() {
    state.voiceGen += 1;
    releaseVoiceUrls();
    state.voiceQueue = [];
    state.voiceCurrent = null;
    state.voiceParts = 0;
    state.voiceIndex = -1;
    state.voiceText = "";
    state.voiceAwaitingParts = false;
  }

  function beginVoiceTurn(index) {
    resetVoice();
    state.voiceIndex = typeof index === "number" ? index : -1;
    state.responding = true;
  }

  /* One sentence's audio, as a blob URL. The request carries no words: the
   * server reads sentence `part` of turn `index` from the session's own
   * transcript, so the room can only ever hear what the master said. */
  async function fetchPart(index, part, gen) {
    let response;
    try {
      response = await fetch("/api/consult/speak", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ token: KS.token,
                               session_id: (state.startData || {}).session_id || "",
                               index: index, part: part })
      });
    } catch (e) {
      return null;
    }
    if (!response.ok) return null;
    const total = Number(response.headers.get("X-Turn-Parts") || 0);
    let blob;
    try { blob = await response.blob(); } catch (e) { return null; }
    if (gen !== state.voiceGen) return null;
    if (total && gen === state.voiceGen) state.voiceParts = Math.max(state.voiceParts, total);
    if (!blob || !blob.size) return null;
    return URL.createObjectURL(blob);
  }

  /* A sentence has been written. Its index is the one the server gave it, so a
   * part that arrives late still lands in its own place in the answer. */
  function queueVoicePart(text, part) {
    const entry = {
      part: typeof part === "number" ? part : state.voiceQueue.length + (state.voiceCurrent ? 1 : 0),
      text: text || "",
      url: "",
      ready: null
    };
    state.voiceQueue.push(entry);
    state.voiceParts = Math.max(state.voiceParts, entry.part + 1);
    voicePump();
  }

  function startPartFetch(entry, gen) {
    if (entry.ready) return entry.ready;
    entry.ready = fetchPart(state.voiceIndex, entry.part, gen).then((url) => {
      if (gen !== state.voiceGen) {
        if (url) { try { URL.revokeObjectURL(url); } catch (e) { /* gone */ } }
        return "";
      }
      entry.url = url || "";
      return entry.url;
    });
    return entry.ready;
  }

  /* One part on the player, the next two in the air. Called when a sentence
   * arrives, when the player goes quiet, and when a part is over. */
  function voicePump() {
    const gen = state.voiceGen;
    if (!state.voiceCurrent && state.voiceQueue.length) {
      const entry = state.voiceQueue.shift();
      state.voiceCurrent = entry;
      startPartFetch(entry, gen).then((url) => {
        if (gen !== state.voiceGen) return;
        // This sentence could not be fetched: the rest of the answer still can be,
        // and its words are on screen either way.
        if (!url) { state.voiceCurrent = null; voicePump(); return; }
        playVoicePart(entry);
      });
    }
    let ahead = 0;
    for (let i = 0; i < state.voiceQueue.length && ahead < VOICE_FETCH_AHEAD; i += 1) {
      const entry = state.voiceQueue[i];
      if (entry.ready) continue;
      ahead += 1;
      startPartFetch(entry, gen);
    }
  }

  function playVoicePart(entry) {
    const player = masterPlayer();
    if (state.speakingUrl) { try { URL.revokeObjectURL(state.speakingUrl); } catch (e) { /* gone */ } }
    state.speakingUrl = entry.url;
    state.speakingText = state.voiceText || entry.text || "";
    state.speakingIndex = state.voiceIndex;
    state.echoHeard = 0;
    state.speaking = true;
    state.responding = true;
    clearResume();
    player.src = state.speakingUrl;
    // An unlock that left the element muted (or at zero) is a room that writes
    // every word and says none of it: the answer is played by name, out loud.
    player.muted = false;
    player.volume = 1;
    const gen = state.voiceGen;
    player.play().then(() => {
      if (gen !== state.voiceGen) return;
      setStatus("speaking");
      // A play() that resolves on a paused element is the silent-failure shape:
      // one beat later, the tap that fixes it is offered.
      setTimeout(() => {
        if (state.speaking && !state.bargeAt && player.paused) offerSound();
      }, 700);
    }).catch(() => {
      // Autoplay blocked (a room reopened without a tap): one press plays it.
      offerSound();
    });
    voicePump();
  }

  /* The part just heard is done: the next one starts at once — its file was
   * fetched while this one played — or, while the answer is still being written,
   * the room waits a beat for the sentence that comes after it. */
  function nextVoicePart() {
    if (!state.speaking) { voicePump(); return; }
    if (state.speakingUrl) {
      try { URL.revokeObjectURL(state.speakingUrl); } catch (e) { /* gone */ }
      state.speakingUrl = "";
    }
    state.voiceCurrent = null;
    if (!state.voiceQueue.length && !state.voiceAwaitingParts) {
      finishSpeaking();
      return;
    }
    clearResume();
    if (state.voiceQueue.length || state.voiceCurrent) voicePump();
  }

  /* A quarter second of silence, as a file the element can actually decode.
   * An <audio> with no `src` refuses play() outright (NotSupportedError), and
   * the phone reads that refusal as "this page may not play sound" for the rest
   * of the visit — which is why the room could show every word and stay silent.
   * A real, tiny source makes the muted play in the tap succeed, and that one
   * muted play is what lets the answer, fetched seconds later, be heard. */
  const SILENT_WAV =
    "data:audio/wav;base64,UklGRigAAABXQVZFZm10IBIAAAABAAEARKwAAIhYAQACABAAAABkYXRhAgAAAAEA";

  /* The player is unlocked while the tap still counts (muted, half a beat), so
   * the first answer can be played from a fetch seconds later without a second
   * gesture. iPhone Safari and Android Chrome both refuse that first
   * programmatic play otherwise. The element is left unmuted and at full volume
   * afterwards: an unlock that stays muted is a room that looks alive and says
   * nothing. */
  function unlockAudio() {
    if (state.unlocked || state.speaking) return;
    try {
      const player = masterPlayer();
      if (!player.src) player.src = SILENT_WAV;
      player.muted = true;
      player.volume = 1;
      const settle = () => {
        try { player.pause(); } catch (e) { /* not playing */ }
        try { player.currentTime = 0; } catch (e) { /* not seekable */ }
        player.muted = false;
        player.volume = 1;
        state.unlocked = true;
      };
      const played = player.play();
      if (played && played.then) {
        played.then(settle).catch(() => {
          // The gesture was not enough on this browser: a later tap retries.
          player.muted = false;
          player.volume = 1;
        });
      } else {
        settle();
      }
    } catch (e) { /* the tap button below covers it */ }
  }

  function finishSpeaking() {
    clearResume();
    // The answer is over: nothing queued or prefetched belongs to it any more.
    state.voiceGen += 1;
    releaseVoiceUrls();
    state.voiceQueue = [];
    state.voiceCurrent = null;
    state.voiceAwaitingParts = false;
    state.speaking = false;
    state.responding = false;
    state.bargeAt = 0;
    if (state.speakingUrl) {
      const url = state.speakingUrl;
      state.speakingUrl = "";
      try { URL.revokeObjectURL(url); } catch (e) { /* already gone */ }
    }
    if (state.connected && !state.finished) setStatus("listening");
  }

  /* The reader is cut off at once — the seeker spoke over them, tapped Chat or
   * Interrupt, or the clock took the ending. The turn stays on screen; only the
   * voice stops at the word it had reached. */
  function stopSpeaking(quiet) {
    clearResume();
    const el = state.player;
    if (el) {
      try { el.pause(); } catch (e) { /* nothing playing */ }
      try { el.currentTime = 0; } catch (e) { /* not seekable yet */ }
    }
    // Everything still queued or being fetched is the answer that was cut off:
    // the generation makes those fetches land as stale, so no late sentence can
    // speak over the question that took the floor.
    state.voiceGen += 1;
    releaseVoiceUrls();
    state.voiceQueue = [];
    state.voiceCurrent = null;
    state.voiceAwaitingParts = false;
    state.speaking = false;
    state.speakingText = "";
    state.speakingIndex = -1;
    state.bargeAt = 0;
    state.echoHeard = 0;
    state.responding = false;
    if (state.speakingUrl) {
      const url = state.speakingUrl;
      state.speakingUrl = "";
      try { URL.revokeObjectURL(url); } catch (e) { /* already gone */ }
    }
    if (!quiet && state.connected && !state.finished) setStatus("listening");
  }

  /* A sound that is not the reader, heard while the seeker has the floor: the
   * voice is held, not thrown away — if it turns out to have been the reader's
   * own speaker (a phone whose echo cancellation failed), it carries on from the
   * word it stopped at. */
  function pauseSpeaking() {
    const el = state.player;
    if (!state.speaking || !el) return false;
    state.bargeAt = Date.now();
    try { el.pause(); } catch (e) { return false; }
    // Held is not the same as finished: if nothing takes the floor back, the
    // answer must carry on by itself (see armResume).
    armResume();
    return true;
  }

  /* How long a held answer waits for the words before it goes on alone. The
   * Realtime ear transcribes ~1.1s after the seeker stops; this is that plus a
   * beat, so a cough, a door, or a `speech_stopped` with no transcript ever
   * after it can never leave the room paused for good. */
  const BARGE_RECOVERY_MS = 2500;

  function clearResume() {
    if (state.pauseTimer) {
      clearTimeout(state.pauseTimer);
      state.pauseTimer = null;
    }
  }

  function armResume(ms, tries) {
    clearResume();
    const attempt = tries || 0;
    state.pauseTimer = setTimeout(() => {
      state.pauseTimer = null;
      // The answer ended, or a turn came in and took the floor back.
      if (!state.speaking || !state.bargeAt) return;
      // Still their question (bounded: ten seconds of a loud room at most).
      if (attempt < 6 && micIsLoud()) { armResume(1200, attempt + 1); return; }
      resumeSpeaking();
    }, ms || BARGE_RECOVERY_MS);
  }

  /* Is the seeker speaking right now? Between `speech_started` and the words
   * there are no events, and a person mid-question is the one case where the
   * held answer must keep waiting. The microphone itself is the only signal.
   * When it cannot be read, the answer resumes — silence is the worse fault. */
  function micIsLoud() {
    const stream = state.micStream || state.stream;
    if (!stream || !stream.getAudioTracks || !stream.getAudioTracks().length) return false;
    const Ctx = window.AudioContext || window.webkitAudioContext;
    if (!Ctx) return false;
    try {
      if (!state.micAnalyser) {
        state.micCtx = new Ctx();
        state.micAnalyser = state.micCtx.createAnalyser();
        state.micAnalyser.fftSize = 512;
        state.micSamples = new Uint8Array(state.micAnalyser.fftSize);
        state.micCtx.createMediaStreamSource(stream).connect(state.micAnalyser);
      }
      if (state.micCtx.state === "suspended") state.micCtx.resume().catch(() => { });
      state.micAnalyser.getByteTimeDomainData(state.micSamples);
      let peak = 0;
      for (let i = 0; i < state.micSamples.length; i += 1) {
        peak = Math.max(peak, Math.abs(state.micSamples[i] - 128));
      }
      return peak > 12;
    } catch (e) {
      return false;
    }
  }

  function resumeSpeaking() {
    const el = state.player;
    if (!el || !state.speakingUrl) return;
    clearResume();
    state.bargeAt = 0;
    el.muted = false;
    el.volume = 1;
    el.play().then(() => setStatus("speaking")).catch(() => {
      // The browser will not restart it without a tap: the transcript carries the
      // answer, and the tap button below is one press away.
      offerSound();
    });
  }

  function bigrams(text) {
    const clean = String(text || "").toLowerCase().replace(/[^0-9a-z가-힣]+/g, " ").trim();
    const out = [];
    for (let i = 0; i < clean.length - 1; i += 1) {
      if (clean[i] === " ") continue;
      out.push(clean.slice(i, i + 2));
    }
    return out;
  }

  /* Was what the microphone just heard the reader's own voice coming back? A
   * person talking over the reader uses their own words; a speaker repeats these.
   * Two hits in one answer and the room stops braking for the rest of it, so a
   * phone with poor echo cancellation gets a complete answer instead of a stutter. */
  function looksLikeEcho(heard, spoken) {
    const a = bigrams(heard), b = bigrams(spoken);
    if (!a.length || !b.length) return false;
    const pool = new Map();
    b.forEach((pair) => pool.set(pair, (pool.get(pair) || 0) + 1));
    let hit = 0;
    a.forEach((pair) => {
      const left = pool.get(pair) || 0;
      if (left > 0) { hit += 1; pool.set(pair, left - 1); }
    });
    return hit / a.length >= 0.6;
  }

  /* A sound that is not a question: a cough, a door, a breath, the tail of the
   * seeker's own thinking-out-loud. The recognizer hands back one filler — "아",
   * "음", "uh" — and the room used to take it as a turn: the answer was cut and a
   * model call spent on nothing. Only a word that is nothing but filler is
   * dropped here; "네", "왜?" and every real answer still count. */
  const FILLER_WORDS = new Set([
    "아", "어", "음", "으", "에", "오", "uh", "um", "uhm", "hmm", "hm", "mm", "mmm",
    "ah", "eh", "er", "erm", "oh"
  ]);

  function isJustNoise(heard) {
    const clean = String(heard || "").toLowerCase().replace(/[.\u2026,!?~\s]+/g, "");
    return clean.length > 0 && FILLER_WORDS.has(clean);
  }

  async function voiceTurn(mode, extra) {
    const response = await fetch("/api/consult/voice-turn", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(Object.assign({
        token: KS.token,
        session_id: (state.startData || {}).session_id || "",
        mode: mode,
        turns: state.turns
      }, extra || {}))
    });
    const data = await response.json();
    if (!response.ok) throw new Error(data.detail || "The reader could not answer.");
    return data;
  }

  /* The turn as it is written: the server streams the model's answer and names
   * every sentence the moment it is finished, so the bubble fills as the words
   * arrive and the first sentence is already playing while the rest is still
   * being typed. Each sentence is queued for the voice by its own number.
   *
   * Returns null when this deployment (or this browser) has no stream, so the
   * caller can take the whole-turn door instead; it throws when the reader could
   * not answer at all, which is the room's cue to fall back to the Realtime voice. */
  async function voiceTurnStream(mode, extra) {
    const payload = Object.assign({
      token: KS.token,
      session_id: (state.startData || {}).session_id || "",
      mode: mode,
      turns: state.turns
    }, extra || {});
    let response;
    try {
      response = await fetch("/api/consult/voice-turn-stream", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify(payload)
      });
    } catch (e) {
      throw new Error("The reader could not be reached.");
    }
    if (!response.ok) {
      if (response.status === 404 || response.status === 405) return null;
      let detail = "The reader could not answer.";
      try { const body = await response.json(); detail = body.detail || detail; } catch (e) { /* not json */ }
      throw new Error(detail);
    }
    if (!response.body || !response.body.getReader) return null;

    const reader = response.body.getReader();
    const decoder = new TextDecoder();
    let buffer = "";
    let done = null;
    let failed = "";

    const dispatch = (block) => {
      let event = "message";
      let data = "";
      block.split("\n").forEach((line) => {
        if (line.startsWith("event:")) event = line.slice(6).trim();
        else if (line.startsWith("data:")) data += line.slice(5).trim();
      });
      if (!data) return;
      let body;
      try { body = JSON.parse(data); } catch (e) { return; }
      if (event === "start") {
        beginVoiceTurn(typeof body.index === "number" ? body.index : -1);
        // The answer is still being written: the player may fall quiet between
        // two sentences without the turn being over.
        state.voiceAwaitingParts = true;
      } else if (event === "sentence") {
        pushLiveMaster(body.text + " ");
        state.voiceText += body.text + " ";
        queueVoicePart(body.text, body.part);
      } else if (event === "done") {
        done = body;
      } else if (event === "error") {
        failed = body.detail || "The reader could not answer.";
      }
    };

    while (true) {
      const chunk = await reader.read();
      if (chunk.done) break;
      buffer += decoder.decode(chunk.value, { stream: true });
      let cut;
      while ((cut = buffer.indexOf("\n\n")) >= 0) {
        dispatch(buffer.slice(0, cut));
        buffer = buffer.slice(cut + 2);
      }
    }
    if (buffer.trim()) dispatch(buffer);

    state.voiceAwaitingParts = false;
    const heard = state.liveText || "";
    if (failed) {
      endLiveMaster("");
      if (!state.voiceCurrent && !state.voiceQueue.length) finishSpeaking();
      throw new Error(failed);
    }
    if (!done) {
      // The stream ended without its last word: what was already heard stays.
      endLiveMaster("");
      if (!state.voiceCurrent && !state.voiceQueue.length) finishSpeaking();
      return { streamed: true, index: state.voiceIndex, reply: heard };
    }
    endLiveMaster(done.reply || "");
    state.voiceText = done.reply || state.voiceText;
    if (done.parts && done.parts > state.voiceParts) {
      for (let part = state.voiceParts; part < done.parts; part += 1) queueVoicePart("", part);
    }
    if (!state.voiceCurrent && !state.voiceQueue.length) finishSpeaking();
    else voicePump();
    return Object.assign({}, done, { streamed: true });
  }

  /* A turn through whichever door the deployment has: the streamed one when it
   * works, the whole answer otherwise. Either way it is spoken sentence by
   * sentence, so the first words are heard long before the last are written. */
  async function answerTurn(mode, extra) {
    const streamed = await voiceTurnStream(mode, extra);
    if (streamed) return streamed;
    const data = await voiceTurn(mode, extra);
    await speakTurn(data);
    return data;
  }

  /* The answer is on screen the moment it exists, and the voice follows it: the
   * sentences are fetched only after the words are readable, so a slow speech
   * call never holds the bubble back — and in the quiet room nothing is fetched.
   * The first sentence goes first; the server names how many parts the turn has,
   * and the rest are fetched while it is being heard. */
  async function speakTurn(data) {
    const text = data && data.reply ? data.reply : "";
    if (!text) return;
    pushLiveMaster(text);
    endLiveMaster(text);
    if (chatMode()) return;                    // the quiet room plays nothing
    const index = typeof data.index === "number" ? data.index : -1;
    beginVoiceTurn(index);
    state.voiceText = text;
    const gen = state.voiceGen;
    const first = { part: 0, text: "", url: "", ready: null };
    state.voiceQueue.push(first);
    first.ready = fetchPart(index, 0, gen).then((url) => { first.url = url || ""; return first.url; });
    const url = await first.ready;
    if (gen !== state.voiceGen) return;
    if (!url) {
      // The text is written and the voice is not coming: say so, rather than let
      // a visitor sit in front of words that never speak.
      state.voiceQueue = [];
      setStatus("speaking", "The words are yours on screen — the voice could not be fetched just now.");
      return;
    }
    state.voiceQueue.shift();
    state.voiceCurrent = first;
    playVoicePart(first);
    // Everything after the first sentence follows it, fetched two at a time.
    for (let part = 1; part < (state.voiceParts || 0); part += 1) queueVoicePart("", part);
  }

  /* The seeker asked something aloud. The transcript is already the room's own,
   * so only the answer is asked for — three to five sentences from the whole
   * chart, with the Korean rule and the 십이운성 beside each pillar. */
  async function voiceAnswer(text) {
    if (state.voiceBusy) {
      // A question that lands while another is being written is not lost: it is
      // asked the moment the first answer is on its way.
      state.queuedTurn = text;
      return;
    }
    state.voiceBusy = true;
    state.responding = true;
    beginLiveMaster();
    setStatus("speaking");
    try {
      const data = await answerTurn("answer", { message: text, directive: state.lateCue || "" });
    } catch (error) {
      endLiveMaster("");
      // The Realtime session still holds this chart and these rules. If the text
      // model or the speech model is down, the room answers the old way rather
      // than leaving the seeker in silence — the minutes are theirs either way.
      if (!fallbackToRealtime(text)) {
        state.responding = false;
        $("#stageSub").textContent = String((error && error.message) || error);
      }
    } finally {
      state.voiceBusy = false;
      if (state.queuedTurn && !state.finished) {
        const next = state.queuedTurn;
        state.queuedTurn = "";
        voiceAnswer(next);
      }
    }
  }

  /* The first line of the reading: written by the text model from the opening
   * instruction the room already holds (with this chart's month in it), and then
   * spoken in the reader's voice like every other answer. */
  async function openTurn() {
    if (state.voiceBusy) return;
    state.voiceBusy = true;
    state.responding = true;
    beginLiveMaster();
    setStatus("speaking");
    try {
      const data = await answerTurn("opening", { directive: state.opening || "" });
    } catch (error) {
      endLiveMaster("");
      if (!fallbackToRealtime(null, state.opening ||
          "Greet the seeker warmly in two short sentences and invite them to begin.")) {
        state.responding = false;
        $("#stageSub").textContent = String((error && error.message) || error);
      }
    } finally {
      state.voiceBusy = false;
    }
  }

  /* A timed line of the free minute (step two, step three, the last-minute cue):
   * the directive is the one written on the server with this chart's months in it,
   * and the answer is spoken like any other — so the clock still speaks for a
   * seeker who has said nothing. */
  async function cueTurn(directive) {
    if (!directive || state.voiceBusy) return;
    state.voiceBusy = true;
    state.responding = true;
    beginLiveMaster();
    setStatus("speaking");
    try {
      const data = await answerTurn("cue", { directive: directive });
    } catch (error) {
      endLiveMaster("");
      state.responding = false;
    } finally {
      state.voiceBusy = false;
    }
  }

  /* The floor goes back to the Realtime session when the text model cannot
   * answer: an explicit ``response.create`` still reads this chart, and its
   * transcript still lands in the bubble and in the report. */
  function fallbackToRealtime(text, directive) {
    if (state.chatOnly || !state.dc || state.dc.readyState !== "open") return false;
    if (text) {
      if (!send({ type: "conversation.item.create", item: {
        type: "message", role: "user", content: [{ type: "input_text", text: text }]
      }})) return false;
    }
    const spec = { output_modalities: answerModalities() };
    if (directive) spec.instructions = directive;
    if (!send({ type: "response.create", response: spec })) return false;
    state.responding = true;
    setStatus("speaking");
    return true;
  }

  function markConnected() {
    if (state.connected) return;
    state.connected = true;
    startTimer(state.nextSeconds || state.maxSeconds);
    state.nextSeconds = 0;
    // Keep the minutes spoken on the server while the room is open.
    startBeat((state.startData || {}).session_id || "");
    setStatus("ready");
  }

  function handleEvent(event) {
    switch (event.type) {
      case "session.created":
        markConnected();
        greet();
        break;
      case "response.output_audio_transcript.delta":
      case "response.audio_transcript.delta":
      case "response.output_text.delta":
      case "response.text.delta":
        pushLiveMaster(event.delta || "");
        break;
      case "response.output_audio_transcript.done":
      case "response.audio_transcript.done":
        endLiveMaster(event.transcript || "");
        break;
      /* A text-only answer (chat) arrives as text parts, not as a transcript. */
      case "response.output_text.done":
      case "response.text.done":
        endLiveMaster(event.text || state.liveText || "");
        break;
      case "conversation.item.input_audio_transcription.completed": {
        const heard = String(event.transcript || "").trim().replace(/\s+/g, " ");
        // A sound the ear could not turn into a word — a cough, a knock, the
        // recognizer's own empty result. The held answer carries on from the
        // word it reached; no turn is spent, and nothing stays paused.
        if (!heard) {
          if (state.speaking && state.bargeAt) resumeSpeaking();
          break;
        }
        // The reader's own voice coming back through the microphone is not the
        // seeker speaking: the voice is held while the recognizer settles it.
        if (state.speaking && looksLikeEcho(heard, state.speakingText)) {
          state.echoHeard += 1;
          if (state.echoHeard < 3) resumeSpeaking();
          break;
        }
        // A breath or a cough is not the seeker taking the floor: the answer
        // carries on from where it paused, and no turn is spent on it.
        if (isJustNoise(heard)) {
          if (state.speaking && state.bargeAt) resumeSpeaking();
          break;
        }
        state.seekerSpoke = true;
        if (state.speaking) stopSpeaking(true);
        addTurn("seeker", heard);
        voiceAnswer(heard);
        break;
      }
      case "input_audio_buffer.speech_started":
        if (state.liveEl) { flushLiveMaster(); }
        // A question over the reader stops the file where it is; whether it was a
        // question or the room's own echo is decided when the words arrive.
        if (state.speaking) { pauseSpeaking(); break; }
        setStatus("listening", "I'm listening…");
        break;
      case "input_audio_buffer.speech_stopped":
        // The ear says the sound ended: transcription follows a beat later. The
        // held answer waits for it, then goes on alone rather than stay paused.
        if (state.speaking && state.bargeAt) armResume(4000);
        break;
      case "output_audio_buffer.started":
      case "response.created":
        // An empty bubble with three dots: the reader is thinking/starting to speak.
        if (state.liveEl) flushLiveMaster();
        state.responding = true;
        beginLiveMaster();
        setStatus("speaking");
        break;
      case "output_audio_buffer.stopped":
        // Only the fallback speaks through the channel; the file's own end is
        // handled by its player.
        if (!state.speaking) setStatus("listening");
        break;
      case "response.done":
        if (!state.speaking) state.responding = false;
        endLiveMaster();
        break;
      case "error": {
        const message = (event.error && (event.error.message || event.error.code)) || "Unknown error";
        console.warn("Realtime error", event);
        // A timed cue that lands a moment late is refused by the API, not by the
        // network: that is a scheduling race, not something to show the visitor.
        if (event.error && /active response/i.test(String(message))) break;
        $("#stageSub").textContent = "Voice error: " + String(message).slice(0, 160);
        break;
      }
      default:
        break;
    }
  }

  function silentStream() {
    const Ctx = window.AudioContext || window.webkitAudioContext;
    if (!Ctx) return null;
    try {
      const ctx = new Ctx();
      const destination = ctx.createMediaStreamDestination();
      const oscillator = ctx.createOscillator();
      const gain = ctx.createGain();
      gain.gain.value = 0;
      oscillator.connect(gain);
      gain.connect(destination);
      oscillator.start();
      state.audioCtx = ctx;
      return destination.stream;
    } catch (error) {
      console.warn("Silent audio track unavailable", error);
      return null;
    }
  }

  async function connect(stream) {
    setStatus("connecting");
    const pc = new RTCPeerConnection({
      iceServers: [{ urls: "stun:stun.l.google.com:19302" }]
    });
    state.pc = pc;

    // Typing mode has no microphone, but the Realtime API refuses an offer with
    // no audio section. A silent local track keeps the channel usable without
    // asking for a device — and it is what a switch to Chat swaps in later.
    if (!stream) {
      if (!state.silentStream) state.silentStream = silentStream();
      stream = state.silentStream;
    } else if (stream !== state.silentStream) {
      state.micStream = stream;
    }
    if (stream) {
      state.stream = stream;
      stream.getTracks().forEach((track) => {
        const sender = pc.addTrack(track, stream);
        if (track.kind === "audio") state.audioSender = sender;
      });
      state.micOn = !!state.micStream;
    }

    const audio = $("#remoteAudio");
    // Chat is silent from the first frame: the player is muted before the track
    // is ever attached, so a session that somehow produced audio could not play.
    applySilence();
    pc.ontrack = (event) => {
      audio.srcObject = event.streams[0];
      applySilence();
      audio.play().catch(() => { /* user gesture already happened */ });
    };

    const dc = pc.createDataChannel("oai-events");
    state.dc = dc;
    dc.onmessage = (event) => {
      let parsed;
      try { parsed = JSON.parse(event.data); } catch (e) { return; }
      handleEvent(parsed);
    };
    dc.onopen = () => {
      markConnected();
      // The channel is open: tell the session which way this reading answers.
      applySilence();
      $("#stageSub").textContent = state.typingMode
        ? typingStatus("ready")
        : "Channel open — the master is about to speak.";
      // session.created normally arrives here; greet if it never does.
      setTimeout(greet, 1500);
    };
    dc.onclose = () => {
      if (!state.finished) $("#stageSub").textContent = "The voice channel closed.";
    };

    pc.onconnectionstatechange = () => {
      if (state.finished) return;
      if (pc.connectionState === "failed" || pc.connectionState === "disconnected") {
        setStatus("connecting", "Connection lost. Check your network and tap Reconnect.");
        showReconnect();
      }
    };

    const offer = await pc.createOffer();
    await pc.setLocalDescription(offer);

    const sdpResponse = await fetch(
      "https://api.openai.com/v1/realtime/calls?model=" + encodeURIComponent(state.startData.model),
      {
        method: "POST",
        body: offer.sdp,
        headers: {
          Authorization: "Bearer " + state.startData.client_secret,
          "Content-Type": "application/sdp"
        }
      }
    );
    if (!sdpResponse.ok) {
      const detail = await sdpResponse.text();
      throw new Error("Voice connection refused (" + sdpResponse.status + "): " + detail.slice(0, 180));
    }
    const answer = await sdpResponse.text();
    await pc.setRemoteDescription({ type: "answer", sdp: answer });
    // The room does not wait on a channel event to open. The clock, the greeting
    // and every answer come over HTTP now, so a data channel that is late (or
    // kept shut by a network that drops SCTP) must not leave the room silent with
    // a dead clock. Both calls are idempotent; the channel's own open is earlier
    // when it works, and this is what catches it when it does not.
    setTimeout(() => { markConnected(); greet(); }, 1200);
  }

  function showReconnect() {
    const button = document.createElement("button");
    button.className = "btn btn-ghost btn-sm";
    button.textContent = "Reconnect";
    button.style.marginTop = "12px";
    button.onclick = async () => {
      button.remove();
      try {
        await connect(state.stream || null);
      } catch (error) {
        $("#stageSub").textContent = "Could not reconnect: " + error.message;
      }
    };
    $("#stageSub").appendChild(button);
  }

  /* The room can open without a gesture of its own — a visitor who typed one
   * date on the landing page is carried straight in. Browsers then hold the
   * reader's voice back until something is tapped, and a press that is a phone
   * screen below the words is a press nobody makes: the button sits over the
   * page, just above the message box, until it is used. */
  function offerSound() {
    if ($("#soundUnlock")) return;
    const button = document.createElement("button");
    button.id = "soundUnlock";
    button.type = "button";
    button.className = "btn btn-gold btn-sm sound-unlock";
    button.textContent = "🔊 Tap to hear " + (state.readerName || "the reading");
    button.onclick = () => {
      button.remove();
      unlockAudio();                       // this tap is the permission itself
      const el = state.player;
      if (el) { el.muted = false; el.volume = 1; }
      if (state.speaking && state.speakingUrl) { resumeSpeaking(); return; }
      const audio = $("#remoteAudio");
      if (audio) audio.play().catch(() => { /* still blocked; the transcript carries it */ });
    };
    // Above the message box, in the room's own column: a fixed bar would sit on
    // top of the input on a phone, and an answer nobody hears is not helped by a
    // button nobody can press.
    const room = $("#room");
    const box = $("#typeBox");
    if (room && box) room.insertBefore(button, box);
    else if (room) room.appendChild(button);
    else document.body.appendChild(button);
    const sub = $("#stageSub");
    if (sub && !chatMode()) {
      sub.textContent = "The voice is ready — tap the gold 🔊 button to hear it.";
    }
  }

  async function requestMic() {
    return navigator.mediaDevices.getUserMedia({
      audio: { echoCancellation: true, noiseSuppression: true, autoGainControl: true }
    });
  }

  async function startReading(birthPayload, useMic) {
    // Before anything is awaited: a phone only lets a page play sound inside a
    // tap, and this reading begins with one.
    unlockAudio();
    const msg = $("#intakeMsg");
    msg.className = "form-msg";
    msg.textContent = "Calculating your chart…";
    $("#beginBtn").disabled = true;
    // The first seconds are the ones a visitor spends deciding to leave: the
    // hook card opens on the spot and fills in as soon as the chart exists.
    showHookLoading();
    try {
      if (!state.startData) {
        const response = await fetch("/api/consult/start", {
          method: "POST",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify({
            token: window.KSAJU.token,
            name: birthPayload.name,
            email: birthPayload.email,
            reader_id: birthPayload.reader_id,
            /* how the visitor chose to begin: the room is counted as a chat or
             * a voice reading, so the two doors can be compared */
            entry_mode: useMic ? "voice" : "chat",
            birth: birthPayload.birth,
            partner: birthPayload.partner || null
          })
        });
        const data = await response.json();
        if (!response.ok) throw new Error(data.detail || "Could not start the reading.");
        state.startData = data;
        state.opening = data.opening || "";
        paintDemoAskChips(data.ask_chips);
        /* the talisman only a paid reading earns arrives with the start reply;
         * the free minute gets the same charm with its month still sealed */
        if (data.talisman) state.talisman = data.talisman;
        if (data.talisman_preview) state.talismanPreview = data.talisman_preview;
        if (data.reader && data.reader.name) {
          state.readerId = data.reader.id;
          state.readerName = data.reader.name;
          window.KSAJU.readerName = state.readerName;
        }
        try { localStorage.setItem("ksaju.birth", JSON.stringify({
          date: `${birthPayload.birth.year}-${String(birthPayload.birth.month).padStart(2, "0")}-${String(birthPayload.birth.day).padStart(2, "0")}`,
          time: birthPayload.birth.time_known ? `${String(birthPayload.birth.hour).padStart(2, "0")}:${String(birthPayload.birth.minute).padStart(2, "0")}` : null,
          calendar: birthPayload.birth.calendar, leap: birthPayload.birth.leap,
          tz: birthPayload.birth.tz_offset, concern: birthPayload.birth.concern,
          name: birthPayload.name, email: birthPayload.email,
          timeKnown: birthPayload.birth.time_known, gender: birthPayload.birth.gender,
          place: birthPayload.birth.birth_place || ""
        })); } catch (e) { /* ignore */ }
      }

      $("#intake").hidden = true;
      $("#room").hidden = false;
      // The opening card (consult.html `roomBoot`) has done its job: the room
      // is on screen, so the card and the autostart hold are both retired.
      document.documentElement.classList.remove("ks-autostart");
      window.__ksRoomShown = true;
      renderChartStrip(state.startData.chart);
      // The visitor's own chart opens in full, at the density of the landing
      // sample, the moment it is calculated — before the first question.
      renderChartBrief(state.startData.chart, state.startData, { open: true });
      renderTeaser(state.startData.teaser, state.startData.partner_chart);
      renderHook(state.startData.hook);
      if (state.kind === "demo") {
        // A typed preview has no sixty seconds to fill: the hook card would take
        // the room the conversation needs, and the answer itself names the year.
        const hookCard = $("#roomHook");
        if (hookCard) hookCard.hidden = true;
      }
      msg.textContent = "";

      let stream = null;
      let typingHint = TYPING_HINTS.chosen;
      if (useMic) {
        typingHint = TYPING_HINTS.mic;
        try {
          stream = await requestMic();
        } catch (error) {
          // In-app browsers (X, Instagram, Quora) refuse the microphone without
          // ever showing a prompt. The visitor came here to hear the reader, so
          // join without a mic rather than stop at an error: the greeting and
          // every answer still play, and the keyboard is opened for questions.
          console.warn("Microphone unavailable — continuing in typing mode", error);
          stream = null;
        }
      }
      state.typingMode = !stream;
      state.typingHint = typingHint;
      // The door the visitor picked decides whether anything is heard: a chat
      // room is muted before the channel opens. A voice room with a blocked
      // microphone is still a voice room — the reader is heard, the keyboard asked.
      state.entryMode = useMic ? "voice" : "chat";
      // The chat door is not a muted voice room any more: it is its own room,
      // answered by the text model over HTTP. No WebRTC channel is opened, so
      // there is no audio to mute and no low-latency model in the way of the
      // reading. Voice keeps the Realtime room exactly as it was.
      if (!useMic) {
        state.chatOnly = true;
        showStage();
        setModeButtons("chat");
        openChatOnly(state.startData.chat_opening || state.opening);
        return;
      }
      applySilence();
      // The toggle in the bar says the same thing the room is about to do.
      setModeButtons(state.typingMode ? "chat" : "voice");
      try {
        await connect(stream);
      } catch (error) {
        // Only the channel itself failing is a real dead end — say so and keep
        // the chart on screen with a retry.
        showConnectionRetry(error);
        return;
      }
      // The choice was made: the room's own chrome comes back (the bar, the
      // clock, the chart, the input), and the sheet is gone.
      showStage();
      setModeButtons(state.micOn ? "voice" : "chat");
      if (state.typingMode) {
        openTypingMode();
      } else {
        const note = $("#typeNote");
        if (note) { note.hidden = true; note.textContent = ""; }
      }
    } catch (error) {
      // A reader who was already inside a paid reading has nothing to type:
      // sending them back to the intake would look like starting over (and the
      // minutes are still theirs). Stay in the room with the reason and a retry.
      if (state.mode === "resume") {
        setStatus("ended", error && error.message ? String(error.message).slice(0, 200) :
          "The room could not open just now. Your minutes are kept — try again.");
        const again = document.createElement("button");
        again.className = "btn btn-gold btn-sm";
        again.textContent = "Open the room again";
        again.style.marginTop = "12px";
        again.onclick = () => { again.remove(); startReading({ name: "", email: "",
          reader_id: state.readerId, birth: KS.resumeBirth }, state.entryMode === "voice"); };
        const stage = $("#transcript") || $("#room");
        if (stage) stage.appendChild(again);
        return;
      }
      $("#intake").hidden = false;
      $("#room").hidden = true;
      document.documentElement.classList.remove("ks-autostart");
      msg.className = "form-msg bad";
      msg.textContent = error.message;
      $("#beginBtn").disabled = false;
    }
  }

  /* The free minute must never open on an empty stage. The card is on screen in
   * the first instant, carries the day pillar and the two 2027 month windows as
   * soon as the chart is calculated, and the reader says the same two lines
   * aloud — so the hook is heard and read at the same time. */
  function showHookLoading() {
    if (state.kind !== "demo") return;
    const card = $("#roomHook");
    if (!card) return;
    card.hidden = false;
    card.classList.add("loading");
    const day = $("#rhDay");
    if (day) day.textContent = `${state.readerName} is opening your four pillars…`;
  }

  function renderHook(hook) {
    if (state.kind !== "demo") return;
    const card = $("#roomHook");
    if (!card || !hook) return;
    card.hidden = false;
    card.classList.remove("loading");
    const day = $("#rhDay");
    if (day) {
      // A two-person minute opens on the pair: the chemistry line, then the one
      // insight, both already on the card before the reader says them.
      day.textContent = hook.one_line
        ? `${hook.day_line || ""} ${hook.one_line}`.trim() : (hook.day_line || "");
    }
    const pace = $("#rhPace");
    const opens = $("#rhOpen");
    const paceMonth = hook.caution || hook.hardest_month;
    const openMonth = hook.opening || hook.best_month;
    if (paceMonth && pace) {
      pace.hidden = false;
      pace.querySelector("b").textContent =
        `${paceMonth.animal} month · ${paceMonth.hanja}`;
      pace.querySelector("span.rh-dates").textContent =
        `${paceMonth.starts} → ${paceMonth.ends}`;
    } else if (pace) {
      pace.hidden = true;
    }
    if (openMonth && opens) {
      opens.hidden = false;
      opens.querySelector("b").textContent =
        `${openMonth.animal} month · ${openMonth.hanja}`;
      opens.querySelector("span.rh-dates").textContent =
        `${openMonth.starts} → ${openMonth.ends}`;
    } else if (opens) {
      opens.hidden = true;
    }
    state.hook = hook;
  }

  /* The paywall card's three blurred lines: the same engine sentences as the
   * room's 2027 plan, cut to the key month, the money reading and the month to
   * pace. The card opens when the minute ends; the lines are filled when the
   * chart arrives — from the start reply or from the saved chart on a reload. */
  function renderPaywallTeaser(teaser, partnerChart) {
    const box = $("#dcTeaser");
    if (!box) return;
    const lines = (teaser && !partnerChart && Array.isArray(teaser.paywall)) ? teaser.paywall : [];
    const bodies = {};
    const hints = {};
    lines.forEach((item) => {
      if (!item || !item.key) return;
      bodies[item.key] = item.line || "";
      hints[item.key] = item.hint || "";
    });
    let any = false;
    box.querySelectorAll("[data-dct]").forEach((node) => {
      const text = bodies[node.dataset.dct] || "";
      node.textContent = text;
      if (text) any = true;
    });
    box.querySelectorAll("[data-dct-hint]").forEach((node) => {
      const text = hints[node.dataset.dctHint] || "";
      node.textContent = text;
      node.hidden = !text;
    });
    box.hidden = !(state.kind === "demo" && !partnerChart && teaser && any);
  }

  /* The 2027 teaser at the top of the free chart: one calculated line about this
   * chart, then the four-part plan under blur and the one $4.99 door. Only the
   * free room draws it — a paid reading has already bought the plan, and a
   * two-person room opens on its own card. The words come from the engine, never
   * from the page, so the line can be checked against the pillars above it. */
  function renderTeaser(teaser, partnerChart) {
    renderPaywallTeaser(teaser, partnerChart);
    const box = $("#chartTeaser");
    if (!box) return;
    if (state.kind !== "demo" || partnerChart || !teaser || !teaser.headline) {
      box.hidden = true;
      document.body.classList.remove("room-teaser");
      return;
    }
    const head = $("#teaserHead");
    if (head) head.textContent = teaser.headline;
    const line = $("#teaserLine");
    if (line) {
      line.textContent = teaser.detail || "";
      line.hidden = !teaser.detail;
    }
    const bodies = {};
    (teaser.sections || []).forEach((section) => {
      if (section && section.key) bodies[section.key] = (section.lines || []).join(" ");
    });
    box.querySelectorAll("[data-teaser]").forEach((node) => {
      node.textContent = bodies[node.dataset.teaser] || "";
    });
    box.hidden = false;
    // The room is taller than one screen with the plan on it: let the page
    // scroll rather than squeeze the chat into nothing.
    document.body.classList.add("room-teaser");
  }

  function openTypingMode() {
    state.typingMode = true;
    const box = $("#typeBox");
    if (box) box.hidden = false;
    // A line that stays put: the stage line changes while the reader speaks.
    const note = $("#typeNote");
    if (note) {
      // A deliberate Chat choice needs no warning line; a blocked mic does.
      if (state.kind === "demo" && state.typingHint === TYPING_HINTS.demo) {
        // The free room already says this once, under the reader's name at the
        // top of the same screen: two copies of one sentence on a 390px phone is
        // a line of the first screen spent on nothing.
        note.textContent = "";
        note.hidden = true;
      } else if (state.typingHint && state.typingHint !== TYPING_HINTS.chosen) {
        note.textContent = state.typingHint;
        note.hidden = false;
      } else {
        note.textContent = "";
        note.hidden = true;
      }
    }
    const input = $("#typeInput");
    if (input) { try { input.focus({ preventScroll: true }); } catch (e) { /* focus is a nicety */ } }
    setModeButtons("chat");
    paintAskChips();
    setStatus("ready", state.typingHint === TYPING_HINTS.chosen
      ? TYPING_HINTS.chosen : (state.typingHint || TYPING_HINTS.chosen));
  }

  /* ---------- chat ⇄ voice, at any moment of a live reading ---------- */

  function setModeButtons(mode) {
    document.querySelectorAll(".mode-btn").forEach((button) => {
      button.setAttribute("aria-pressed", String(button.dataset.mode === mode));
    });
    const input = $("#typeInput");
    if (input) {
      input.placeholder = mode === "voice"
        ? `Type to ${state.readerName} too…`
        : `Message ${state.readerName}…`;
    }
  }
  function silentTrack() {
    if (!state.silentStream) state.silentStream = silentStream();
    return state.silentStream ? state.silentStream.getAudioTracks()[0] : null;
  }

  function showMicNote(text) {
    state.typingHint = text;
    state.typingMode = true;
    const note = $("#typeNote");
    if (note) { note.textContent = text; note.hidden = false; }
    const box = $("#typeBox");
    if (box) box.hidden = false;
    setModeButtons("chat");
    setStatus("ready", text);
  }

  async function switchMode(mode) {
    state.entryMode = mode === "chat" ? "chat" : "voice";
    // A typed room that asks for voice keeps the same reading: the minutes are
    // already claimed, so the server hands back a Realtime secret for what is
    // left and the channel opens on top of the chat that was already had.
    if (state.chatOnly) {
      if (mode === "chat") { openTypingMode(); setModeButtons("chat"); return; }
      await upgradeToVoice();
      return;
    }
    // The toggle is the promise: no sound at all in chat, the reader's voice
    // back (unmuted, answering in audio) in voice.
    applySilence();
    if (mode === "chat") {
      // The quiet room: the reader's voice stops where it is, and nothing new is
      // played — the answer is typed out instead.
      stopSpeaking(true);
      if (state.micStream) {
        state.micStream.getTracks().forEach((track) => track.stop());
        state.micStream = null;
      }
      const quiet = silentTrack();
      if (quiet && state.audioSender) {
        try { await state.audioSender.replaceTrack(quiet); } catch (e) { /* keep the old track */ }
      }
      state.micOn = false;
      state.typingHint = TYPING_HINTS.chosen;
      openTypingMode();
      return;
    }

    // → voice: ask for the microphone now, and never lose the room if it is refused.
    if (state.micOn) { setModeButtons("voice"); return; }
    if (!navigator.mediaDevices || !navigator.mediaDevices.getUserMedia) {
      showMicNote(TYPING_HINTS.note);
      return;
    }
    setModeButtons("voice");
    setStatus("connecting", "Waiting for the microphone…");
    let stream;
    try {
      stream = await requestMic();
    } catch (error) {
      console.warn("Microphone unavailable — staying in chat", error);
      showMicNote(TYPING_HINTS.mic);
      return;
    }
    const track = stream.getAudioTracks()[0];
    if (state.audioSender && track) {
      try { await state.audioSender.replaceTrack(track); } catch (e) { console.warn("Mic swap failed", e); }
    } else if (state.pc && track) {
      state.audioSender = state.pc.addTrack(track, stream);
    }
    state.micStream = stream;
    state.micOn = true;
    state.typingMode = false;
    state.typingHint = "";
    const note = $("#typeNote");
    if (note) { note.hidden = true; note.textContent = ""; }
    setModeButtons("voice");
    setStatus("listening");
  }

  async function upgradeToVoice() {
    if (state.upgrading) return;
    if (!navigator.mediaDevices || !navigator.mediaDevices.getUserMedia) {
      showMicNote(TYPING_HINTS.note);
      return;
    }
    let stream;
    try {
      stream = await requestMic();
    } catch (error) {
      console.warn("Microphone unavailable — staying in chat", error);
      showMicNote(TYPING_HINTS.mic);
      return;
    }
    state.upgrading = true;
    setStatus("connecting", "Opening the voice channel where this reading left off…");
    try {
      const response = await fetch("/api/consult/start", {
        method: "POST", headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          token: KS.token,
          session_id: (state.startData || {}).session_id || "",
          entry_mode: "voice"
        })
      });
      const data = await response.json();
      if (!response.ok) throw new Error(data.detail || "The voice channel could not open.");
      state.startData = Object.assign({}, state.startData || {}, {
        client_secret: data.client_secret, model: data.model, voice: data.voice,
        session_id: data.session_id || (state.startData || {}).session_id
      });
      state.opening = data.opening || "";
      state.greeted = false;
      state.chatOnly = false;
      state.typingMode = false;
      state.typingHint = "";
      const note = $("#typeNote");
      if (note) { note.hidden = true; note.textContent = ""; }
      await connect(stream);
      setModeButtons("voice");
      setStatus("listening");
      if (data.chart) renderChartStrip(data.chart);
    } catch (error) {
      try { stream.getTracks().forEach((t) => t.stop()); } catch (e) { /* already gone */ }
      setStatus("ready", "The voice channel could not open — this reading carries on in text.");
    } finally {
      state.upgrading = false;
    }
  }

  function setupModeSwitch() {
    document.querySelectorAll(".mode-btn").forEach((button) => {
      button.addEventListener("click", () => {
        // The tap that asks for the voice is also the tap that lets sound out.
        if (button.dataset.mode === "voice") unlockAudio();
        switchMode(button.dataset.mode);
      });
    });
    setModeButtons(state.entryMode === "chat" ? "chat" : "voice");
  }

  /* ---------- the intake: chat or voice is a choice before it starts ---------- */

  function setupEntryChoice() {
    const buttons = Array.from(document.querySelectorAll("#entryChoice [data-entry-mode]"));
    if (!buttons.length) return;
    const apply = (mode) => {
      buttons.forEach((b) => b.setAttribute("aria-pressed", String(b.dataset.entryMode === mode)));
      const label = $("#beginLabel");
      if (label) label.textContent = mode === "chat" ? "Start chatting" : "Begin the reading";
      state.entryMode = mode;
    };
    buttons.forEach((button) => button.addEventListener("click", () => apply(button.dataset.entryMode)));
    apply(state.entryMode === "chat" ? "chat" : "voice");
  }

  function chosenEntryMode() {
    const active = document.querySelector("#entryChoice [data-entry-mode][aria-pressed='true']");
    // The free demo has no two-card chooser: its one button carries the mode,
    // seeded from the link the visitor arrived on.
    if (!active) return state.entryMode === "chat" ? "chat" : "voice";
    return active.dataset.entryMode === "chat" ? "chat" : "voice";
  }

  /* ---------- free demo: one date, one tap ---------- */

  function fastStartLabel(mode) {
    if (state.kind === "demo") return `Start my ${demoTotal()}-second free chat — text, no mic`;
    return mode === "chat" ? "Start 1-Min Free Chat" : "Start 1-Min Free Voice";
  }

  function paintFastStart() {
    const mode = state.entryMode === "chat" ? "chat" : "voice";
    const label = $("#beginLabel");
    if (label) label.textContent = fastStartLabel(mode);
    const alt = $("#startAlt");
    if (alt) {
      const other = mode === "chat" ? "voice" : "chat";
      alt.dataset.entryMode = other;
      alt.textContent = other === "chat"
        ? "💬 Start 1-Min Free Chat instead"
        : "☎ Start 1-Min Free Voice instead";
    }
  }

  function fastStartProblem(payload) {
    const msg = $("#intakeMsg");
    if (!payload) {
      msg.className = "form-msg bad";
      msg.textContent = "Please enter your date of birth as YYYY-MM-DD — e.g. 1988-05-14.";
      const field = $("#birthDate");
      if (field) { try { field.focus(); } catch (e) { /* focus is a nicety */ } }
      return true;
    }
    if (payload.birth.year < 1900 || payload.birth.year > 2050) {
      msg.className = "form-msg bad";
      msg.textContent = "Please use a birth year between 1900 and 2050.";
      return true;
    }
    if (compatMode() === "pair" && !payload.partner) {
      msg.className = "form-msg bad";
      msg.textContent = "Add your partner's date of birth as YYYY-MM-DD to read the two of you.";
      const field = $("#partnerDate");
      if (field) { try { field.focus(); } catch (e) { /* focus is a nicety */ } }
      return true;
    }
    if (!payload.partner) delete payload.partner;
    return false;
  }

  function setupFastStart() {
    const alt = $("#startAlt");
    if (!alt) return;
    paintFastStart();
    // The second door starts the same minute with the other mode — one tap,
    // no separate choice screen.
    alt.addEventListener("click", () => {
      const payload = readForm();
      if (fastStartProblem(payload)) return;
      const mode = alt.dataset.entryMode === "chat" ? "chat" : "voice";
      state.entryMode = mode;
      paintFastStart();
      startReading(payload, mode === "voice");
    });
  }

  function showConnectionRetry(error) {
    setStatus("connecting", "The reading room could not open" +
      (error && error.message ? ": " + String(error.message).slice(0, 160) : ".") +
      " Your chart is ready — try again in a moment.");
    const button = document.createElement("button");
    button.className = "btn btn-ghost btn-sm";
    button.textContent = "Try again";
    button.style.marginTop = "12px";
    button.onclick = async () => {
      button.remove();
      try {
        await connect(state.stream || null);
        if (state.typingMode) openTypingMode();
      } catch (again) {
        showConnectionRetry(again);
      }
    };
    $("#stageSub").appendChild(button);
  }

  /* ---------- the typed room: a text model, a clock, and the same bubble ----------
   * A reading opened through the Chat door never opens a WebRTC channel. The
   * first line is written for it by the server, and every question after that is
   * sent to /api/consult/chat, answered by gpt-4o from the same compressed
   * master's chart, and typed into the bubble at reading speed — the 50 ms tick
   * below is the same one a spoken transcript uses.
   */
  /* The opening line is already written when the room is handed over, so it is
   * placed whole the moment the room appears — one bubble, no typewriter. A
   * greeting that arrives one letter at a time is a wait in front of the first
   * question, and a visitor who came to try the free 60-second chat leaves during it.
   * Only the answers are typed at reading speed. The greeting carries no Share
   * line either: a hello is not a line to pass on. */
  function showOpening(text) {
    const clean = String(text || "").trim();
    if (!clean) return;
    const { wrap, who, txt } = bubble("master");
    labelWho(who, "master", sayTime());
    txt.textContent = clean;
    const chat = $("#transcript");
    if (chat) chat.appendChild(wrap);
    state.turns.push({ role: "master", text: clean, at: sayTime() });
    // Reading starts at the top: on a short phone the last line of the greeting
    // can wait, but the AI disclosure above it is not the thing to scroll off.
    if (chat) chat.scrollTop = 0;
  }

  function openChatOnly(first) {
    state.chatOnly = true;
    state.typingMode = true;
    state.typingHint = state.kind === "demo" ? TYPING_HINTS.demo : TYPING_HINTS.chosen;
    openTypingMode();
    if (state.kind === "demo") {
      /* The free preview is not on the page's clock: the visitor's minute starts
       * with their first question (see startDemoClock), and there is no question
       * limit inside it. Until then the meter says so and no timer runs. */
      state.demoChat = true;
      state.connected = true;
      const timer = $("#timer");
      if (timer) timer.hidden = true;
      const end = $("#endBtn");
      if (end) end.hidden = true;
      paintDemoMeter();
      paintAskChips();
    } else {
      // The clock and the minute-meter start here, exactly as they do when a
      // Realtime channel opens.
      markConnected();
    }
    const line = (first || "").trim();
    if (line) showOpening(line);
    setStatus("ready");
  }

  /* ---------- the free preview's clock, its meter and its paid card ---------- */
  /* The free room is sixty seconds of text chat, and the minute is the visitor's
   * own: it does not start when the page opens, only when they send their first
   * question — so nobody is counted down at while they are still reading the
   * intake. Inside the minute there is no question limit; the clock is what
   * closes the room, and the answer already being written when it runs out is
   * finished on screen before the paid card opens under it. */

  function demoTotal() {
    const total = Number(state.chatSeconds || (window.KSAJU && window.KSAJU.chatSeconds) || 0);
    return total > 0 ? total : 60;
  }

  function demoClockRunning() {
    return !!state.demoClockAt;
  }

  function demoLeft() {
    if (!demoClockRunning()) return demoTotal();
    const elapsed = Math.floor((Date.now() - state.demoClockAt) / 1000);
    return Math.max(0, state.demoClockLeft - elapsed);
  }

  function paintDemoMeter() {
    const meter = $("#demoMeter");
    if (!meter) return;
    const total = demoTotal();
    if (state.demoLocked) {
      meter.textContent = `Free chat preview · your ${total} seconds are done`;
      meter.classList.add("used");
      return;
    }
    meter.classList.remove("used");
    meter.textContent = demoClockRunning()
      ? `${total}-second free chat · ${demoLeft()}s left`
      : `${total}-second free chat · the clock starts with your first question`;
  }

  /* The first question opens the minute. ``seconds`` is the server's own count
   * when the room was reopened on a thread that already started, so a reload
   * picks the clock up where it was instead of starting it over. */
  function startDemoClock(seconds) {
    stopTimer();
    const total = demoTotal();
    const left = (typeof seconds === "number" && seconds > 0)
      ? Math.min(Math.floor(seconds), total) : total;
    state.demoClockLeft = left;
    state.demoClockAt = Date.now();
    const timer = $("#timer");
    if (timer) {
      timer.hidden = false;
      timer.textContent = `${left}s left`;
    }
    const tick = () => {
      const rest = demoLeft();
      const clock = $("#timer");
      if (clock) {
        clock.textContent = `${rest}s left`;
        clock.classList.toggle("warn", rest <= 20 && rest > 10);
        clock.classList.toggle("urgent", rest <= 10);
      }
      paintDemoMeter();
      const tease = $("#demoTease");
      if (tease && rest <= 10 && rest > 0) {
        tease.hidden = false;
        tease.textContent = `${rest}s left · the move inside that month and the two ` +
          `2027 date windows are what ${state.readerName} opens in the full five minutes`;
      }
      if (rest === 0) demoTimeUp();
    };
    state.timerId = setInterval(tick, 1000);
    tick();
  }

  /* The minute is spent. An answer still being written is allowed to land — the
   * card opens under it, never over it — and everything asked so far stays on
   * screen while the type box locks. */
  function demoTimeUp() {
    if (state.demoLocked) return;
    stopTimer();
    state.demoClockLeft = 0;
    const tease = $("#demoTease");
    if (tease) tease.hidden = true;
    paintDemoMeter();
    setStatus("ended", "Your 60 seconds are up — everything you asked is kept.");
    if (state.chatBusy || state.liveEl) {
      state.afterTurn = lockDemoChat;
      return;
    }
    lockDemoChat();
  }

  /* The minute is over and nothing more will be answered in this room: the type
   * box stays where it is, locked, and the paid card opens under the answer that
   * earned it. */
  function lockDemoChat() {
    if (state.demoLocked) return;
    state.demoLocked = true;
    stopTimer();
    paintDemoMeter();
    const input = $("#typeInput");
    const send = $("#typeSend");
    const box = $("#typeBox");
    if (input) {
      input.value = "";
      input.disabled = true;
      input.placeholder = "Your free 60 seconds are used — the full reading is below";
    }
    if (send) send.disabled = true;
    if (box) box.classList.add("typebox-locked");
    paintAskChips();
    setStatus("ended", "That is your free 60 seconds — your full Saju reading is one tap below.");
    renderPaywallTeaser((state.startData || {}).teaser || KS.teaser,
                        (state.startData || {}).partner_chart);
    const card = $("#demoChatCard");
    if (card) {
      // Inside the conversation, under the last answer: the room is a fixed-height
      // column and the transcript is what scrolls, so the card rides the same
      // scroll instead of pushing the room out of the viewport.
      const log = $("#transcript");
      if (log && card.parentElement !== log) log.appendChild(card);
      card.hidden = false;
      // The card opens on its own top — the title, the three blurred 2027 lines
      // and the gold button — rather than at its foot, so the locked preview is
      // the first thing the visitor sees when the minute stops.
      try { card.scrollIntoView({ block: "start", behavior: "smooth" }); } catch (e) { /* a nicety */ }
    }
  }

  async function askChat(text) {
    if (state.chatBusy || state.demoLocked) return;
    if (state.demoChat) foldChartBrief();
    state.chatBusy = true;
    startLiveTyping();
    beginLiveMaster();
    setStatus("speaking");
    try {
      const response = await fetch("/api/consult/chat", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          token: KS.token,
          session_id: (state.startData || {}).session_id || "",
          message: text,
          turns: state.turns
        })
      });
      const data = await response.json();
      if (!response.ok) {
        // The free minute is spent (or another tab spent it): the card is the
        // answer, not an error line.
        if (state.demoChat && data && data.locked) {
          stopLiveTyping();
          state.liveEl = null;
          endLiveMaster("");
          lockDemoChat();
          return;
        }
        throw new Error(data.detail || "The reader could not answer.");
      }
      if (state.demoChat) {
        if (typeof data.seconds_left === "number") state.secondsLeft = data.seconds_left;
        if (data.checkout_url) state.demoCheckout = data.checkout_url;
        if (data.locked) state.afterTurn = lockDemoChat;
        // The wait while the reader was writing was given back to the minute by
        // the server: the room's clock moves to the count the answer came with.
        if (demoClockRunning() && typeof data.seconds_left === "number") {
          state.demoClockLeft = Math.max(0, Math.floor(data.seconds_left));
          state.demoClockAt = Date.now();
          const clock = $("#timer");
          if (clock) {
            clock.textContent = `${state.demoClockLeft}s left`;
            clock.classList.toggle("warn", state.demoClockLeft <= 20 && state.demoClockLeft > 10);
            clock.classList.toggle("urgent", state.demoClockLeft <= 10);
          }
          paintDemoMeter();
        }
      }
      pushLiveMaster(data.reply || "");
      endLiveMaster(data.reply || "");
    } catch (error) {
      endLiveMaster("");
      $("#stageSub").textContent = String((error && error.message) || error);
    } finally {
      state.chatBusy = false;
      if (!state.finished && !state.demoLocked &&
          !(state.demoChat && demoClockRunning() && demoLeft() <= 0)) setStatus("ready");
      // A failed turn keeps the minute, so the chips come back with it.
      paintAskChips();
    }
  }

  function sendTyped() {
    if (state.demoLocked) return;
    const input = $("#typeInput");
    const text = input.value.trim();
    if (!text) return;
    // The answer is what the visitor reads next: the chart folds to its head so
    // the reply has the room, and it stays one tap away above it.
    if (state.demoChat) foldChartBrief();
    // The free minute belongs to the visitor: it opens on this question, and it
    // is spent the moment the clock says so — a question typed into a room that
    // has already run out is the card, not another turn.
    if (state.demoChat && !state.demoLocked) {
      if (demoClockRunning() && demoLeft() <= 0) {
        demoTimeUp();
        return;
      }
      if (!demoClockRunning()) startDemoClock();
    }
    if (state.chatOnly) {
      // The typed room: no channel to send through, so the turn goes to the
      // server and the answer comes back from the text model. A greeting still
      // being typed is finished first, or the answer would land in its bubble and
      // the question would appear under the answer it asked for.
      if (state.liveEl) flushLiveMaster();
      input.value = "";
      state.seekerSpoke = true;
      addTurn("seeker", text);
      bringQuestionIntoView();
      paintAskChips();
      countChatMessage();
      askChat(text);
      return;
    }
    // A typed question in the spoken room is answered the same way a spoken one
    // is: gpt-4.1 writes it, the speech model says it, the bubble keeps it. The
    // channel's own history is left alone — the fallback adds the item itself if
    // the text model is ever the one that fails.
    state.seekerSpoke = true;
    addTurn("seeker", text);
    input.value = "";
    countChatMessage();
    if (state.speaking) stopSpeaking(true);
    voiceAnswer(text);
  }

  /* One anonymous tick per message actually sent: the word "chat_messages" and
   * nothing else — no text, no length, no address. A lost tick costs a count. */
  function countChatMessage() {
    if (state.testMode) return;   // a test reading is not a visitor
    try {
      const body = JSON.stringify({ event: "chat_messages" });
      if (navigator.sendBeacon) {
        navigator.sendBeacon("/api/track", new Blob([body], { type: "application/json" }));
        return;
      }
      fetch("/api/track", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: body,
        keepalive: true
      }).catch(function () { /* a lost count is fine */ });
    } catch (e) { /* metering never interrupts a reading */ }
  }

  /* ---------- finishing ---------- */

  function overlay(title, text, spinner) {
    $("#overlay").hidden = false;
    $("#overlayTitle").textContent = title;
    $("#overlayText").textContent = text;
    $("#spinner").style.display = spinner ? "block" : "none";
    $("#overlayActions").innerHTML = "";
  }

  async function postReport() {
    const duration = state.elapsedTotal + segmentElapsed();
    const response = await fetch("/api/consult/finish", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({
        session_id: (state.startData || {}).session_id || "",
        turns: state.turns,
        duration_sec: duration
      })
    });
    const data = await response.json();
    if (!response.ok) throw new Error(data.detail || "Report generation failed.");
    return data;
  }

  async function finish(reason) {
    if (state.finished) return;
    // The last few seconds of the reading are counted before the page leaves,
    // so nothing spoken is lost from the buyer's own time.
    if (state.startedAt) { state.elapsedTotal += segmentElapsed(); state.startedAt = 0; }
    beatNow();
    state.finished = true;
    stopTimer();
    stopBeat();
    stopAutoFinish();
    stopPoll();
    setStatus("ended");
    closeVoice();
    endLiveMaster();

    overlay("Writing your report…", "Your chart, the reading and the transcript are being put " +
      "together. It takes a few seconds.", true);

    try {
      const data = await postReport();
      window.location.href = data.url;
    } catch (error) {
      overlay("The report didn't come through",
        error.message + " Your transcript is kept in this tab — you can try again.",
        false);
      const retry = document.createElement("button");
      retry.className = "btn btn-gold btn-sm";
      retry.textContent = "Try again";
      retry.onclick = async () => {
        state.finished = false;
        await finish(reason);
      };
      $("#overlayActions").appendChild(retry);
      const link = document.createElement("a");
      link.href = "/";
      link.className = "btn btn-ghost btn-sm";
      link.style.marginLeft = "8px";
      link.textContent = "Home";
      $("#overlayActions").appendChild(link);
    }
  }

  /* ---------- coming back in: voice or chat before anything is heard ---------- */

  /* The room is on screen, the reader and the chart are the ones already
   * spoken for, and the clock has not started: nothing connects, nothing plays,
   * until the visitor taps Voice or Chat. */
  function openModeSheet() {
    const sheet = $("#modeSheet");
    if (!sheet) return;
    // Nothing of the room shows yet — no empty transcript, no clock, no bar.
    ["#roomBar", "#stageSub", "#typeBox", "#chartStrip", "#transcript"].forEach((sel) => {
      const el = $(sel);
      if (el) el.hidden = true;
    });
    document.body.classList.add("mode-first");
    sheet.hidden = false;
    // The extend room opens with its panel in view; the sheet is what comes first
    // now, so the room scrolls back to it.
    if (document.body.classList.contains("room-extended")) {
      try { sheet.scrollIntoView({ block: "start" }); } catch (e) { /* scroll is a nicety */ }
    }
  }

  function closeModeSheet() {
    const sheet = $("#modeSheet");
    if (sheet) sheet.hidden = true;
    document.body.classList.remove("mode-first");
  }

  function paintSheetChoice(mode) {
    document.querySelectorAll("#modeSheet [data-continue-mode]").forEach((button) => {
      button.setAttribute("aria-pressed", String(button.dataset.continueMode === mode));
    });
  }

  function sheetNote(text) {
    const note = $("#modeSheetNote");
    if (note) note.textContent = text;
  }

  async function continueResume() {
    const birth = KS.resumeBirth;
    if (!birth || !birth.year) {
      sheetNote("This reading needs the birth details it was started with.");
      return;
    }
    sheetNote("Opening the room…");
    // The room's own chrome comes back with the choice: connecting, the clock,
    // the chart, the input — and a retry has somewhere to appear if it fails.
    showStage();
    await startReading({ name: "", email: "", reader_id: state.readerId, birth: birth },
                       state.entryMode === "voice");
  }

  async function continueExtension() {
    if (state.pendingExtensions > 0) {
      closeModeSheet();
      await beginExtension(state.entryMode);
      return;
    }
    // Nothing has been paid for yet: one press opens the card form, the session
    // id riding along, and the room continues by itself in the chosen mode once
    // Gumroad confirms. Music stays off while that happens.
    sheetNote("Opening Gumroad — the five minutes start when the payment is confirmed.");
    stopAutoFinish();
    const buy = $("#extendBuy");
    if (buy && buy.dataset.ready === "1") {
      // The address is already on the button: open it inside the tap itself, so
      // the browser treats it as the visitor's own new tab.
      const opened = window.open(buy.href, "_blank", "noopener");
      if (opened) { pollForExtension(); return; }
      // A blocked pop-up is not a dead end: the gold button below is the same
      // link and opens natively.
      showStage();
      openExtensionPanel(false);
      const status = $("#extendStatus");
      if (status) status.textContent = "Tap the gold button to open the card form.";
      return;
    }
    await prepareCheckoutLink();
    if (buy && buy.dataset.ready === "1") {
      window.open(buy.href, "_blank", "noopener");
      pollForExtension();
      return;
    }
    sheetNote("The payment page could not be opened — use the button below.");
  }

  function setupModeSheet() {
    const sheet = $("#modeSheet");
    if (!sheet) return;
    document.querySelectorAll("#modeSheet [data-continue-mode]").forEach((button) => {
      button.addEventListener("click", async () => {
        state.entryMode = button.dataset.continueMode === "chat" ? "chat" : "voice";
        applySilence();
        paintSheetChoice(state.entryMode);
        if (state.mode === "resume") await continueResume();
        else await continueExtension();
      });
    });
    // Neither door is pressed yet: the choice is the visitor's, not a default.
    paintSheetChoice("");
    openModeSheet();
  }

  /* ---------- boot ---------- */

  /* A visitor who typed a birth date on the landing page arrives with it in the
   * link (`/demo?mode=chat&dob=…`). The chart needs nothing else, so the room
   * opens by itself: the first screen and the reader are one tap apart, and the
   * free minute starts while the visitor is still reading the page it opened.
   * A failure is not a dead end — the intake comes back with the date filled in
   * and its own start button, exactly as it was before. */
  function prefillRoom() {
    const prefill = (window.KSAJU && window.KSAJU.prefill) || {};
    if (!prefill.dob || !$("#birthDate") || !$("#intakeForm")) return;
    if (state.mode === "extend") return;
    if (state.kind !== "demo" && !state.testMode) return;
    // What the form held before the link (the date remembered on this device).
    const shown = isoFromDateText($("#birthDate").value);
    // The calendar and the hour ride the link too, so a lunar birthday or a
    // known hour typed on the landing page is not lost on the way in.
    if (prefill.calendar && $("#calendar")) {
      $("#calendar").value = prefill.calendar;
      $("#calendar").dispatchEvent(new Event("change"));
      if (prefill.leap && $("#leap")) $("#leap").checked = true;
    } else if ($("#calendar") && shown && shown !== prefill.dob) {
      // A different date is a different chart: the calendar remembered for the
      // old date (lunar, say) must not silently apply to this one.
      $("#calendar").value = "solar";
      $("#calendar").dispatchEvent(new Event("change"));
    }
    $("#birthDate").value = prefill.dob;
    // The solar preview follows the date that was just put in the field.
    $("#birthDate").dispatchEvent(new Event("input"));
    const native = $("#birthDateNative");
    if (native && dateParts(prefill.dob)) native.value = prefill.dob;
    if (prefill.birth_time && $("#birthTime")) {
      $("#birthTime").value = prefill.birth_time;
      $("#birthTime").disabled = false;
      if ($("#timeKnown")) $("#timeKnown").checked = false;
    }
    // The birth city typed on the first screen, so the room draws the same hour
    // pillar the free chart would have.
    if (prefill.place && $("#birthPlace")) $("#birthPlace").value = prefill.place;
    const partnerPlace = (KS.prefillPartner || {}).place;
    if (partnerPlace && $("#partnerPlace")) $("#partnerPlace").value = partnerPlace;
    const concern = $("#concern");
    if (concern && prefill.concern) concern.value = prefill.concern;
    if (prefill.gender) {
      document.querySelectorAll(".chip[data-gender]").forEach((c) =>
        c.setAttribute("aria-pressed", String(c.dataset.gender === prefill.gender)));
    }
    const payload = readForm();
    if (!payload || fastStartProblem(payload)) {
      // Nothing can open by itself: bring the form (date already filled in)
      // back on screen instead of leaving the opening card up.
      document.documentElement.classList.remove("ks-autostart");
      return;
    }
    // An owner test reading fills the form and waits for its button: a clock
    // must not start while the owner is still looking at the page.
    if (state.testMode) return;
    const msg = $("#intakeMsg");
    if (msg) { msg.className = "form-msg"; msg.textContent = "Opening your free 60-second chat…"; }
    startReading(payload, chosenEntryMode() === "voice");
  }

  buildTimezones();
  setupChips();
  setupAskChips();
  setupChartBrief();
  setupCalendar();
  setupPartner();
  setupReaderPick();
  setupDateField();
  setupEntryChoice();
  setupFastStart();
  setupModeSwitch();
  const chatEl = $("#transcript");
  if (chatEl) chatEl.addEventListener("scroll", () => {
    state.pinned = chatEl.scrollHeight - chatEl.scrollTop - chatEl.clientHeight < 80;
  }, { passive: true });
  restore();
  $("#intakeForm").addEventListener("submit", (event) => {
    event.preventDefault();
    const payload = readForm();
    if (fastStartProblem(payload)) return;
    startReading(payload, chosenEntryMode() === "voice");
  });

  const textOnlyBtn = $("#textOnlyBtn");
  if (textOnlyBtn) textOnlyBtn.addEventListener("click", () => {
    const payload = readForm();
    if (!payload) {
      $("#intakeMsg").textContent = "Please enter your date of birth as YYYY-MM-DD first.";
      return;
    }
    startReading(payload, false);
  });

  prefillRoom();

  $("#endBtn").addEventListener("click", () => finish("user"));
  $("#typeSend").addEventListener("click", sendTyped);
  $("#typeInput").addEventListener("keydown", (event) => {
    if (event.key === "Enter") { event.preventDefault(); sendTyped(); }
  });

  /* paid continuation wiring */
  const extendFinishBtn = $("#extendFinish");
  if (extendFinishBtn) extendFinishBtn.addEventListener("click", () => finish("user"));
  const upsellReportBtn = $("#upsellReport");
  if (upsellReportBtn) upsellReportBtn.addEventListener("click", () => finish("time"));
  const upsellBuyLink = $("#upsellBuy");
  if (upsellBuyLink) {
    upsellBuyLink.addEventListener("click", () => {
      const note = $("#upsellNoteLead");
      if (note) {
        // Only the lead line changes: the AI and final-sale notices stay put.
        note.textContent = "Gumroad opens in a new tab. When the payment goes through, your " +
          "link arrives on the confirmation screen and by email — this reading stays as it is.";
      }
    });
  }
  const extendStartBtn = $("#extendStart");
  if (extendStartBtn) extendStartBtn.addEventListener("click", () => beginExtension(state.entryMode));
  /* The free card's second line: the charm already cut from this chart, with its
   * month still sealed. It opens below the conversation — the answer stays on
   * screen, because that answer is what is being sold. */
  const demoDetailBtn = $("#demoDetail");
  if (demoDetailBtn) demoDetailBtn.addEventListener("click", () => {
    const panel = $("#demoPanel");
    if (!panel) return;
    panel.hidden = false;
    document.body.classList.add("room-extended");
    showTalismanPreview("#demoTalisman");
    try { panel.scrollIntoView({ block: "start", behavior: "smooth" }); } catch (e) { /* a nicety */ }
  });
  const extendBuyLink = $("#extendBuy");
  if (extendBuyLink) {
    extendBuyLink.addEventListener("click", (event) => {
      // The ready button is an ordinary link to Gumroad: the browser opens it in
      // its own tab and this page keeps watching. Only a page without an address
      // needs the server asked first.
      if (extendBuyLink.dataset.ready !== "1") { event.preventDefault(); prepareCheckoutLink(); return; }
      stopAutoFinish();
      const status = $("#extendStatus");
      if (status) status.textContent = "Gumroad is open in another tab — this page continues by itself when the payment is confirmed.";
      pollForExtension();
    });
  }

  if (state.mode === "extend") {
    // Back into a reading that already exists: no intake, the chart and the
    // transcript so far are loaded from the session, and the five minutes are
    // either already paid for or one click away.
    $("#intake").hidden = true;
    $("#room").hidden = false;
    if (KS.chart && KS.chart.pillars) renderChartStrip(KS.chart);
    (KS.priorTurns || []).forEach((turn) => {
      if (!turn || !turn.text) return;
      state.turns.push(turn);
      renderTurn(turn);
    });
    if ($("#extendFinish")) $("#extendFinish").hidden = true;
    $("#timer").hidden = true;
    $("#endBtn").hidden = true;
    setStatus("ended", "This reading is paused. The chart and everything said so far are below.");
    openExtensionPanel(false);
    // The sheet above is the door here — one “start” with the mode already
    // chosen, not a second button that would always pick voice.
    if ($("#extendStart")) $("#extendStart").hidden = true;
    if (state.pendingExtensions > 0) {
      $("#extendStatus").textContent = "Five more minutes are already paid for this reading.";
    } else if (!KS.token) {
      $("#extendStatus").textContent = "This page needs the link from your reading or its report.";
    }
    // Nothing connects by itself: voice or chat is the visitor's choice first.
    if (KS.token) setupModeSheet();
  }

  if (state.mode === "resume") {
    // Back into a paid reading that was interrupted: the chart and the thread
    // are the ones already on the server, and the minutes left are the ones
    // the room's clock counts down. No intake, nobody types a birth date twice
    // — and nothing is heard until Voice or Chat is chosen.
    $("#intake").hidden = true;
    $("#room").hidden = false;
    if (KS.chart && KS.chart.pillars) renderChartStrip(KS.chart);
    (KS.priorTurns || []).forEach((turn) => {
      if (!turn || !turn.text) return;
      state.turns.push(turn);
      renderTurn(turn);
    });
    setStatus("connecting", "Your minutes are kept — choose Voice or Chat to pick up where you left off.");
    setupModeSheet();
  }

    if (state.mode === "demo_done" || state.mode === "demo_resume") {
      // Back on a free preview whose first question was already asked: while the
      // minute still has seconds in it the same thread opens again on the same
      // clock, so a reload or a second tab costs the visitor nothing. Once it is
      // spent, the answers are theirs and the paid card is the only thing left.
      $("#intake").hidden = true;
      $("#room").hidden = false;
      if (KS.chart && KS.chart.pillars) renderChartStrip(KS.chart);
      // The same chart in full, folded to its head: the thread and the card have
      // the room here, and the chart is one tap above them.
      renderChartBrief(KS.chart, KS.chartExtras, { open: false });
      renderTeaser(KS.teaser);
    (KS.priorTurns || []).forEach((turn) => {
      if (!turn || !turn.text) return;
      state.turns.push(turn);
      renderTurn(turn);
    });
    state.chatOnly = true;
    state.demoChat = true;
    state.typingMode = true;
    state.connected = false;
    const left = typeof KS.secondsLeft === "number" ? KS.secondsLeft : 0;
    $("#timer").hidden = true;
    $("#endBtn").hidden = true;
    if (state.turns.length === 0) {
      // Nothing was asked yet: the room is still theirs to ask in.
      openTypingMode();
      paintDemoMeter();
    } else if (left > 0) {
      // The minute is still running: the thread comes back and the clock picks
      // up from the server's own count instead of starting over.
      openTypingMode();
      paintDemoMeter();
      startDemoClock(left);
    } else {
      paintDemoMeter();
      lockDemoChat();
    }
  }

  /* Leaving a live reading is a two-step act, never a slip of the thumb: the
   * browser asks first while the room is open, and stops asking the moment the
   * reading is finished (the report, the extension sheet, the home page). The
   * same guard catches reloads, the back button and a closed tab.
   *
   * The two ways home the room itself puts on screen — the K·SAJU mark and
   * the Home button — are not slips: they are pressed on purpose, so they leave
   * at once. The seconds spoken so far are reported before the page turns; only
   * an accidental exit (reload, back, a closed tab) still meets the prompt. */
  function leaveForHome(event) {
    if (event && (event.metaKey || event.ctrlKey || event.shiftKey || event.altKey)) return;
    if (event && typeof event.button === "number" && event.button !== 0) return;
    if (event) event.preventDefault();
    if (!state.leavingHome) {
      state.leavingHome = true;
      if (state.startedAt) { state.elapsedTotal += segmentElapsed(); state.startedAt = 0; }
      stopTimer();
      stopBeat();
      stopAutoFinish();
      stopPoll();
      closeVoice();
      beatNow();          /* the paid minutes actually spoken are not lost */
    }
    window.location.href = (event && event.currentTarget && event.currentTarget.getAttribute("href")) || "/";
  }

  const homeBtn = $("#homeBtn");
  if (homeBtn) homeBtn.addEventListener("click", leaveForHome);
  const homeBrand = $(".room-top .brand");
  if (homeBrand) homeBrand.addEventListener("click", leaveForHome);

  window.addEventListener("beforeunload", (event) => {
    if (state.leavingHome || !state.connected || state.finished) return;
    // The free preview's answer is kept on the server and comes back with the
    // same link, so a reload costs the visitor nothing to guard against.
    if (state.kind === "demo") return;
    event.preventDefault();
    event.returnValue = "Your reading is still open. Leave and you can come back from the same link.";
    return event.returnValue;
  });
  /* The page going away does not have to cost the minutes spoken so far. */
  window.addEventListener("pagehide", () => { beatNow(); });
  document.addEventListener("visibilitychange", () => {
    if (document.visibilityState === "hidden") beatNow();
  });
})();
