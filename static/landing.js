/* Landing page: the free K-Saju chart calculator (timezone, lunar toggle, result card). */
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

  function buildTimezones() {
    const select = $("#tz");
    if (!select) return;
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

  /* ---------- the ten AI readers ---------- */

  const READER_KEY = "ksaju.reader";

  function savedReader() {
    try { return localStorage.getItem(READER_KEY) || ""; } catch (e) { return ""; }
  }

  function demoHref(concern) {
    const reader = savedReader();
    const params = new URLSearchParams();
    if (concern) params.set("concern", concern);
    if (reader) params.set("reader", reader);
    const date = carriedBirth();
    if (date) {
      params.set("dob", date);
      const extras = carriedExtras(date);
      Object.keys(extras).forEach((key) => params.set(key, extras[key]));
    }
    const gender = carriedGender();
    if (gender && gender !== "unspecified") params.set("gender", gender);
    // A pair typed on the chart form travels into the free minute too, so the
    // visitor never types the second birthday twice.
    const partner = partnerFormState();
    if (partner) {
      params.set("partner_dob", partner.dob);
      if (partner.calendar !== "solar") params.set("partner_calendar", partner.calendar);
      if (partner.leap) params.set("partner_leap", "1");
      if (partner.birth_time) params.set("partner_birth_time", partner.birth_time);
      if (partner.gender !== "unspecified") params.set("partner_gender", partner.gender);
      if (partner.name) params.set("partner_name", partner.name);
    }
    const query = params.toString();
    // The free typed preview's own door. A chat room is what opens there — no
    // microphone, sixty seconds from the first question — so the mode is always in the link.
    params.set("mode", "chat");
    return query ? `/demo?${params.toString()}` : "/demo?mode=chat";
  }

  function selectReader(card, save) {
    if (!card) return;
    document.querySelectorAll(".reader-card, .roll-card").forEach((other) => {
      const mine = other.dataset.reader === card.dataset.reader;
      other.classList.toggle("selected", mine);
      const choose = other.querySelector(".reader-choose");
      if (choose) {
        choose.setAttribute("aria-pressed", String(mine));
        choose.textContent = mine ? "Selected ✓" : "Select";
      }
      const face = other.querySelector(".roll-face");
      if (face) face.setAttribute("aria-pressed", String(mine));
    });
    const id = card.dataset.reader;
    if (save) { try { localStorage.setItem(READER_KEY, id); } catch (e) { /* private mode */ } }
    const name = $("#rsName");
    const detail = $("#rsDetail");
    if (name) name.textContent = card.dataset.name || id;
    if (detail) detail.textContent = `K-Saju · ${card.dataset.title || ""} · voice ${card.dataset.voice || ""}`;
    const offerReader = $("#offerReader");
    if (offerReader) offerReader.textContent = card.dataset.name || id;
    const chartReaderName = $("#chartReaderName");
    if (chartReaderName) chartReaderName.textContent = card.dataset.name || id;
    const chartReaderPhoto = $("#chartReaderPhoto");
    if (chartReaderPhoto) {
      const webp = `/static/readers/${encodeURIComponent(id)}.webp`;
      const source = $("#chartReaderSource");
      if (source) source.srcset = webp;
      chartReaderPhoto.src = webp;
      chartReaderPhoto.alt = `${card.dataset.name || id}, K-Saju AI reader`;
    }
  }

  function setupReaders() {
    const cards = Array.from(document.querySelectorAll(".reader-card"));
    if (!cards.length) return;
    cards.forEach((card) => {
      // The whole card selects the reader, except the call button and the choose button.
      card.addEventListener("click", (event) => {
        if (event.target.closest(".reader-actions")) return;
        selectReader(card, true);
      });
      const choose = card.querySelector(".reader-choose");
      if (choose) choose.addEventListener("click", () => selectReader(card, true));
    });
    const remembered = savedReader();
    const match = remembered ? cards.find((card) => card.dataset.reader === remembered) : null;
    selectReader(match || cards.find((card) => card.classList.contains("selected")) || cards[0], false);
  }

  /* A card's "Chat 60s Free →" is the same door as its face: it picks that reader and
   * opens the free 60-second chat — scrolling to the form when nothing is typed yet, and
   * going straight into the typed room when the first screen already has a date. */
  document.addEventListener("click", (event) => {
    const link = event.target.closest(".roll-chart, .entry-chart");
    if (!link) return;
    const card = link.closest(".reader-card, .roll-card");
    if (card) selectReader(card, true);
    const dob = $("#hookDob");
    const iso = dob ? isoFromDateText(dob.value || "") : "";
    if (dob && dateParts(iso)) {
      event.preventDefault();
      const birth = hookBirthState(iso);
      const pairDob = hookForPair() ? hookPartnerIso() : "";
      if (birth) openRoomFrom(birth, pairDob && dateParts(pairDob) ? hookPartnerState(pairDob) : null);
    }
  });

  /* ---------- the reel: the ten faces, rolling past the first screen ---------- */

  function setupReel() {
    const rail = document.getElementById("readerRoll");
    const track = document.getElementById("reelTrack");
    const toggle = document.getElementById("reelToggle");
    if (!rail || !track) return;
    const set = track.querySelector(".reel-set");
    if (!set) return;

    // Two copies behind the original: the strip can then loop both ways with no seam.
    for (let i = 0; i < 2; i += 1) {
      const clone = set.cloneNode(true);
      clone.setAttribute("aria-hidden", "true");
      clone.querySelectorAll("a, button").forEach((el) => { el.tabIndex = -1; });
      track.appendChild(clone);
    }

    const reduce = window.matchMedia("(prefers-reduced-motion: reduce)");
    const canHover = window.matchMedia("(hover: hover) and (pointer: fine)").matches;
    let held = false;        // the visitor pressed Pause
    let hovered = false;     // a mouse is on the strip
    let touched = false;     // a finger is on the strip
    let focused = false;     // reached with the keyboard
    let resumeTimer = 0;

    const gap = () => parseFloat(getComputedStyle(track).columnGap || "0") || 0;
    // Measured once and on resize: reading layout every frame would cost a reflow.
    let periodPx = set.getBoundingClientRect().width + gap();
    const measure = () => {
      const next = set.getBoundingClientRect().width + gap();
      if (next > 0) periodPx = next;
    };
    window.addEventListener("resize", () => {
      measure();
      if (pos > 0 && pos < periodPx) place(periodPx);
    }, { passive: true });
    if (document.fonts && document.fonts.ready) document.fonts.ready.then(measure).catch(() => {});

    // Keep the strip inside [0, two copies), so forward and backward both loop.
    // scrollLeft rounds to whole pixels, so the strip's position is kept as a float
    // here and written out each frame instead of being read back and incremented.
    const norm = (value) => {
      const p = periodPx;
      if (!p) return value;
      let next = value;
      while (next >= p * 2) next -= p;
      while (next < 0) next += p;
      return next;
    };
    let pos = 0;
    let written = -1;
    const place = (value) => {
      pos = norm(value);
      rail.scrollLeft = pos;
      written = pos;
    };

    const running = () => !held && !reduce.matches && !hovered && !touched && !focused;
    const syncToggle = () => {
      if (!toggle) return;
      toggle.setAttribute("aria-pressed", String(held));
      toggle.textContent = held ? "▶ Play" : "❚❚ Pause";
    };

    const resumeIn = (ms) => {
      clearTimeout(resumeTimer);
      resumeTimer = setTimeout(() => {
        if (canHover && !rail.matches(":hover")) hovered = false;
        touched = false;
      }, ms);
    };

    let last = 0;
    const speed = () => (window.innerWidth < 700 ? 20 : 28);
    const frame = (now) => {
      if (!last) last = now;
      const dt = Math.min((now - last) / 1000, 0.08);
      last = now;
      const current = rail.scrollLeft;
      // Someone else moved the strip (a finger, a trackpad): pick that position up.
      if (written >= 0 && Math.abs(current - written) > 1) pos = norm(current);
      if (running() && !document.hidden) {
        place(pos + speed() * dt);
      }
      requestAnimationFrame(frame);
    };

    // A drag with the mouse swipes the strip; a finger uses the browser's own scroll.
    let drag = null;
    let suppressClick = false;

    rail.addEventListener("pointerenter", (event) => {
      if (canHover && event.pointerType === "mouse") { hovered = true; clearTimeout(resumeTimer); }
    });
    rail.addEventListener("pointerleave", (event) => {
      if (canHover && event.pointerType === "mouse") { hovered = false; resumeIn(1000); }
    });
    rail.addEventListener("focusin", (event) => {
      try { focused = event.target.matches(":focus-visible"); } catch (e) { focused = true; }
    });
    rail.addEventListener("focusout", () => { focused = false; resumeIn(900); });
    rail.addEventListener("pointerdown", (event) => {
      touched = true;
      clearTimeout(resumeTimer);
      if (event.pointerType === "mouse") {
        drag = { x: event.clientX, start: rail.scrollLeft, moved: 0 };
      }
    });
    rail.addEventListener("pointermove", (event) => {
      if (!drag) return;
      const dx = event.clientX - drag.x;
      drag.moved = Math.max(drag.moved, Math.abs(dx));
      if (drag.moved > 5) {
        rail.classList.add("dragging");
        if (rail.setPointerCapture) rail.setPointerCapture(event.pointerId);
      }
      if (drag.moved > 5) place(drag.start - dx);
    });
    const endDrag = () => {
      if (!drag) return;
      suppressClick = drag.moved > 6;
      drag = null;
      rail.classList.remove("dragging");
      resumeIn(2600);
    };
    rail.addEventListener("pointerup", endDrag);
    rail.addEventListener("pointercancel", endDrag);
    rail.addEventListener("click", (event) => {
      if (suppressClick) {
        suppressClick = false;
        event.preventDefault();
        event.stopPropagation();
      }
    }, true);

    // Tapping a face (or its name) picks that reader for the chart and the room.
    track.addEventListener("click", (event) => {
      if (event.target.closest("a")) return;
      const card = event.target.closest(".roll-card");
      if (card) selectReader(card, true);
    });

    document.querySelectorAll("[data-reel-dir]").forEach((button) => {
      button.addEventListener("click", () => {
        touched = true;
        const card = set.querySelector(".roll-card");
        const step = card ? card.getBoundingClientRect().width + gap() : 220;
        place(pos + Number(button.dataset.reelDir) * step);
        resumeIn(2600);
      });
    });

    if (toggle) {
      toggle.addEventListener("click", () => {
        held = !held;
        syncToggle();
      });
    }

    syncToggle();
    place(periodPx);
    requestAnimationFrame(frame);
  }

  /* One answer at a time. The gender pair can be cleared by tapping it again,
   * so nobody has to find a “prefer not to say” pill to undo a stray tap. */
  function wireChoice(chips, clearable) {
    chips.forEach((chip) => {
      chip.addEventListener("click", () => {
        const wasOn = chip.getAttribute("aria-pressed") === "true";
        chips.forEach((c) =>
          c.setAttribute("aria-pressed", String(c === chip && !(clearable && wasOn))));
      });
    });
  }

  function setupChips() {
    document.querySelectorAll("[role='group']").forEach((row) => {
      const genders = Array.from(row.querySelectorAll("[data-gender]"));
      if (genders.length) { wireChoice(genders, true); return; }
      const concerns = Array.from(row.querySelectorAll(".chip[data-concern]"));
      if (concerns.length) wireChoice(concerns, false);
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

  function setupCalendar() {
    const calendar = $("#calendar");
    if (!calendar) return;
    // Everything is read from this form, never from the whole page: the id is
    // the same in every room, and a second form must not answer for the first.
    const form = calendar.closest("form") || document;
    const hint = form.querySelector("#leapHint");
    const label = form.querySelector("#dateLabel");
    const preview = form.querySelector("#solarPreview");
    const chips = Array.from(form.querySelectorAll(".chip[data-calendar]"));

    /* A lunar birthday is converted while the visitor watches: "→ Solar
     * 1973-02-14 · 양력 변환" under the date they just typed. A lunar date read
     * as solar draws the wrong chart, and on a phone the choice is easy to
     * miss — this is the proof, before any payment, that the conversion ran. */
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
        // Half a date is not an error yet: nothing is shown until it is whole.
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
    // Solar and lunar are one tap apart, in the open beside the date: a lunar
    // birthday read as solar draws the wrong chart.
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
    const unknown = $("#timeKnown");
    if (time && unknown) {
      // The box is the only thing that turns the hour off. An empty hour is
      // unknown on its own, so no noon is ever invented for it.
      unknown.addEventListener("change", () => {
        time.disabled = unknown.checked;
        if (unknown.checked) time.value = "";
      });
    }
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
      // 2027-01-02 UX funnel P2: the sheet never traps anyone.
      //  - "Type instead" hands the same field back to the keyboard.
      //  - "Try a sample chart" draws the 1992-05-18 sample right away.
      root.querySelector("#ksSheetType").addEventListener("click", () => {
        const target = (pending && pending.field) || $("#hookDob") || $("#birthDate");
        close();
        if (target) { try { target.focus(); } catch (e) { /* a nicety */ } }
      });
      root.querySelector("#ksSheetSample").addEventListener("click", () => {
        close();
        try { if (typeof openSample === "function") openSample(); } catch (e) { /* a nicety */ }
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
      if (goEl) goEl.textContent = pending.mode === "chat"
        ? "Start my free 60-second chat \u2192" : "See my free 2027 chart \u2192";
      const title = root.querySelector("#ksSheetTitle");
      if (title) title.textContent = pending.mode === "chat"
        ? "Pick your birth date \u2014 then your free 60-second chat opens"
        : "Pick your birth date \u2014 3 taps, no typing";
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

  /* ---------- the first screen: one field, one tap ---------- */

  const BIRTH_KEY = "ksaju.birth";

  function rememberedBirth() {
    try { return JSON.parse(localStorage.getItem(BIRTH_KEY) || "null"); } catch (e) { return null; }
  }

  /* The calendar and the hour remembered for this exact date. A chart
   * calculated as lunar, or with a born hour, hands both to the free room so
   * the minute it opens is the same chart — never a solar reading of a lunar
   * birthday. */
  function carriedExtras(date) {
    // The calculator's own answers for that date win while its form is open;
    // otherwise the entry this device remembers for that same date is used.
    const field = $("#birthDate");
    const formDate = field ? isoFromDateText(field.value) : "";
    if (formDate && formDate === date && $("#calendar")) {
      const extras = {};
      if ($("#calendar").value === "lunar") {
        extras.calendar = "lunar";
        if ($("#leap") && $("#leap").checked) extras.leap = "1";
      }
      const timeField = $("#birthTime");
      const unknown = $("#timeKnown");
      const time = timeField && timeField.value && !(unknown && unknown.checked)
        ? timeField.value : "";
      if (time) extras.birth_time = time;
      return extras;
    }
    const saved = rememberedBirth();
    if (!saved || saved.date !== date) return {};
    const extras = {};
    if (saved.calendar === "lunar") {
      extras.calendar = "lunar";
      if (saved.leap === true) extras.leap = "1";
    }
    if (saved.timeKnown === true && saved.time) extras.birth_time = saved.time;
    const hookTimeEl = $("#hookBirthTime");
    if (hookTimeEl && hookTimeEl.value) extras.birth_time = hookTimeEl.value;
    return extras;
  }

  /* The date typed up top, or the one this device remembers from an earlier visit.
   * Every door to the free room uses it, so a card tapped lower down starts the
   * same chart the first screen would have drawn. */
  function carriedBirth() {
    const field = $("#hookDob");
    if (field) {
      const iso = isoFromDateText(field.value);
      if (iso && dateParts(iso)) return iso;
    }
    // The chart calculator lower down may already hold the date even when the
    // first-screen field does not: its link opens the same chart.
    const calc = $("#birthDate");
    if (calc) {
      const iso = isoFromDateText(calc.value);
      if (iso && dateParts(iso)) return iso;
    }
    const saved = rememberedBirth();
    return saved && dateParts(saved.date) ? saved.date : "";
  }

  function hookConcern() {
    const active = document.querySelector(".hook-topic[data-concern][aria-pressed='true']");
    return active ? active.dataset.concern : "new_year";
  }

  function hookGender() {
    const active = document.querySelector(".hook-topic[data-gender][aria-pressed='true']");
    return active ? active.dataset.gender : "unspecified";
  }

  /* The birth details the first screen already holds, in the shape the room link
   * is built from. The gold button opens the dated free room straight from here —
   * it no longer borrows the chart form below (that form only mirrors the answers
   * for its own calculator). A blank birth time stays unknown, never noon. */
  function hookBirthState(iso, extrasIn) {
    const parts = dateParts(iso);
    if (!parts) return null;
    const timeEl = $("#hookBirthTime");
    const timeValue = timeEl ? timeEl.value : "";
    const timed = /^(\d{1,2}):(\d{2})/.exec(timeValue || "");
    const hour = timed ? Number(timed[1]) : null;
    const minute = timed ? Number(timed[2]) : 0;
    const extras = extrasIn || carriedExtras(iso);
    const calendar = extras.calendar === "lunar" ? "lunar" : "solar";
    const tz = $("#tz");
    return {
      calendar, year: parts.year, month: parts.month, day: parts.day,
      leap: calendar === "lunar" && extras.leap === "1",
      time_known: hour !== null, hour, minute,
      gender: hookGender(),
      tz_offset: tz ? Number(tz.value || 9) : -new Date().getTimezoneOffset() / 60,
      concern: hookConcern(),
      birth_place: ""
    };
  }

  /* The second chart the first screen asked for, in the same shape the room's
   * partner_* parameters take: only what was typed (or remembered) is sent. */
  function hookPartnerState(dob) {
    if (!dob || !dateParts(dob)) return null;
    const cal = $("#partnerCalendar");
    const leap = $("#partnerLeap");
    const pGender = document.querySelector("[data-pgender][aria-pressed='true']");
    const calendar = (cal && cal.value) || "solar";
    return {
      dob,
      calendar,
      leap: !!(leap && leap.checked && calendar === "lunar"),
      birth_time: hookPartnerTime(),
      gender: pGender ? pGender.dataset.pgender : "unspecified",
      name: (($("#partnerName") || {}).value || "").trim(),
      birth_place: (($("#partnerPlace") || {}).value || "").trim()
    };
  }

  /* One chart or two on the first screen: the same question the chart form asks
   * lower down, answered in one tap so the free minute can open as a pair. */
  function hookForPair() {
    const active = document.querySelector(".hook-for-chip[data-hookfor][aria-pressed='true']");
    return !!active && active.dataset.hookfor === "pair";
  }

  /* The button under the chips says what the answer is: one chart, or the two
   * of you read together. Both the lines live on the button as data-* values,
   * so the copy is written once in the template and a tap only swaps it. */
  function syncHookCta(pair) {
    const cta = $("#hookCta");
    if (!cta) return;
    const main = cta.querySelector(".hook-cta-main");
    const sub = cta.querySelector(".hook-cta-sub");
    const mainText = pair ? cta.dataset.pairMain : cta.dataset.soloMain;
    const subText = pair ? cta.dataset.pairSub : cta.dataset.soloSub;
    if (main && mainText) main.textContent = mainText;
    if (sub && subText) sub.textContent = subText;
  }

  function hookPartnerIso() {
    const field = $("#hookPartnerDob");
    return field ? isoFromDateText(field.value) : "";
  }

  /* Their hour, typed on the first screen, is theirs only if it was given: the
   * same rule as the seeker's own time — blank means the Hour pillar is not
   * drawn, never that noon is assumed for them. */
  function hookPartnerTime() {
    const field = $("#hookPartnerTime");
    return field ? (field.value || "") : "";
  }

  /* The partner's date, typed on this screen or remembered from an earlier visit.
   * Empty means the reading is one chart, and nothing is guessed for a second. */
  function carriedPartner() {
    if (!hookForPair()) return "";
    const iso = hookPartnerIso();
    if (iso && dateParts(iso)) return iso;
    const saved = rememberedBirth();
    if (saved && saved.partner && dateParts(saved.partner)) return saved.partner;
    return "";
  }

  /* The gender tapped on the first screen travels with the date, so the room
   * never asks a second time. Unanswered means unspecified, not a guess. */
  function carriedGender() {
    const first = document.querySelector(".hook-topic[data-gender][aria-pressed='true']");
    if (first) return first.dataset.gender;
    const saved = rememberedBirth();
    return saved && saved.gender ? saved.gender : "";
  }

  /* A door pressed with no birth date no longer answers with an error line and
   * a focused text field: it opens the one-tap date sheet (year / month / day
   * selects) and then continues the very same door with the date just picked.
   * askForDateAt is the chart door (the gold button's empty submit); askForDate
   * is every free-chat door — either way the visitor is one tap from the chart
   * or the room, never sent back to hunt for a field. */
  function askForDateAt(text, field, msg) {
    if (msg) {
      msg.className = "form-msg";
      msg.textContent = text;
    }
    dateSheet.open({
      mode: "chart",
      message: text,
      field: field || $("#hookDob"),
      after: (iso) => {
        if (field) { field.value = iso; field.removeAttribute("aria-invalid"); }
        const native = field && field.id === "hookDob" ? $("#hookDobNative") : $("#birthDateNative");
        if (native) native.value = iso;
        mirrorDateToChart(iso);
        const form = field && field.id === "hookDob" ? $("#hookForm") : $("#chartForm");
        if (form) {
          try { form.requestSubmit(); }
          catch (e) { form.dispatchEvent(new Event("submit", { cancelable: true })); }
        }
      }
    });
  }

  /* The date field nearest the visitor: the one on screen, or the closer of
   * the two — the first screen's while they are in the hero (even under the
   * reel), the chart form's beside its own card and result — so a door points
   * at the field beside it rather than sending a phone across the page. */
  function askForDate(text) {
    const hook = $("#hookDob");
    const chart = $("#birthDate");
    const view = window.innerHeight || 0;
    const onScreen = (el) => {
      if (!el) return false;
      const r = el.getBoundingClientRect();
      return r.bottom > 0 && r.top < view;
    };
    const distance = (el) => {
      if (!el) return Infinity;
      const r = el.getBoundingClientRect();
      if (r.bottom < 0) return -r.bottom;
      return r.top > view ? r.top - view : 0;
    };
    const chartFirst = chart && onScreen(chart) && !onScreen(hook);
    const hookCloser = !chart || !chartFirst && distance(hook) <= distance(chart);
    const msg = hookCloser ? $("#hookMsg") : $("#chartMsg");
    if (msg) {
      msg.className = "form-msg";
      msg.textContent = text;
    }
    dateSheet.open({
      mode: "chat",
      message: text,
      field: hookCloser ? hook : chart,
      after: (iso) => {
        if (hookCloser) {
          if (hook) { hook.value = iso; hook.removeAttribute("aria-invalid"); }
          const native = $("#hookDobNative");
          if (native) native.value = iso;
          mirrorDateToChart(iso);
        } else {
          if (chart) { chart.value = iso; chart.removeAttribute("aria-invalid"); }
          const native = $("#birthDateNative");
          if (native) native.value = iso;
          if (hook) hook.value = iso;
        }
        openFreeFromPage({ preventDefault() {} });
      }
    });
  }

  function prefillCheckRoom() {
    const msg = $("#hookMsg");
    const field = $("#hookDob");
    const iso = isoFromDateText(field ? field.value : "");
    const parts = iso ? dateParts(iso) : null;
    if (!parts) {
      askForDateAt("Pick your birth date to see your free 2027 chart.", field, msg);
      return null;
    }
    if (parts.year < 1900 || parts.year > 2050) {
      askForDateAt("Please use a birth year between 1900 and 2050.", field, msg);
      return null;
    }
    field.value = iso;
    if (field) field.removeAttribute("aria-invalid");
    return iso;
  }

  /* The room reads this key on arrival: date, focus and the rest of the intake
   * answered with what the visitor already told the first screen. */
  function saveBirth(iso, concern, gender, partner) {
    const saved = rememberedBirth() || {};
    // A different date is a different chart: the calendar and hour remembered
    // for the old one are not carried over to it.
    const sameDate = saved.date === iso;
    const hookTimeEl = $("#hookBirthTime");
    const hookTime = hookTimeEl ? hookTimeEl.value : "";
    const payload = Object.assign({}, saved, {
      date: iso,
      concern,
      gender: gender !== undefined ? gender : (saved.gender || "unspecified"),
      calendar: sameDate ? (saved.calendar || "solar") : "solar",
      leap: sameDate && saved.leap === true,
      tz: saved.tz !== undefined ? saved.tz : -new Date().getTimezoneOffset() / 60,
      timeKnown: hookTime ? true : (sameDate && saved.timeKnown === true),
      time: hookTime || (sameDate ? (saved.time || "") : ""),
      // The second chart, kept only while the pair is chosen: a solo reading
      // leaves nothing of the partner behind.
      partner: partner && dateParts(partner) ? partner : ""
    });
    try { localStorage.setItem(BIRTH_KEY, JSON.stringify(payload)); } catch (e) { /* private mode */ }
  }

  /* The date typed on the first screen is also the date of the chart form
   * below: any other door to the free minute (the phone bar's Free 60s, the
   * quiet free link, a reader card) opens that chart instead of an empty
   * form that asks for the same date a second time. */
  function mirrorDateToChart(iso) {
    if (!iso || !dateParts(iso)) return;
    const calc = $("#birthDate");
    if (calc) calc.value = iso;
    const calcNative = $("#birthDateNative");
    if (calcNative) calcNative.value = iso;
  }

  /* 2027-01-02 UX funnel P2: the first-screen date field opens the one-tap
   * sheet (year / month / day, 3 taps, no typing) on a phone instead of the
   * numeric keypad. The date picked submits the hero form at once, the same
   * door the gold button opens. "Type instead" in the sheet still hands the
   * keyboard back to the same field. */
  function openHookDateSheet() {
    const field = $("#hookDob");
    if (!field) return;
    dateSheet.open({
      mode: "chart",
      field,
      after: (iso) => {
        field.value = iso;
        field.removeAttribute("aria-invalid");
        const native = $("#hookDobNative");
        if (native) native.value = iso;
        mirrorDateToChart(iso);
        const form = $("#hookForm");
        if (form) {
          try { form.requestSubmit(); }
          catch (e) { form.dispatchEvent(new Event("submit", { cancelable: true })); }
        }
      }
    });
  }

  function setupHook() {
    const form = $("#hookForm");
    if (!form) return;
    const field = $("#hookDob");
    const native = $("#hookDobNative");
    const hookTimeEl = $("#hookBirthTime");

    // A visitor sent here from a free-chat link without a birth date (`/demo` or
    // the older `/demo-room` redirect to `/?from=demo#hook`): they tapped "free
    // 60-second chat" and the room needs a date first. Say so on this screen and
    // let the gold button open the room itself, instead of sending them to the
    // chart card further down the page.
    let fromDemo = false;
    try { fromDemo = new URLSearchParams(window.location.search).get("from") === "demo"; } catch (e) { /* old browser */ }
    if (fromDemo) {
      const cta = $("#hookCta");
      if (cta) {
        if (cta.dataset.soloMain) cta.dataset.soloMain = "Start my free 60-second chat →";
        if (cta.dataset.pairMain) cta.dataset.pairMain = "Start our free 60-second chat →";
        const main = cta.querySelector(".hook-cta-main");
        if (main && cta.dataset.soloMain) main.textContent = cta.dataset.soloMain;
      }
      const notice = $("#hookMsg");
      if (notice) {
        notice.className = "form-msg";
        notice.textContent = "Your free 60-second chat is one date away — enter your birth date and tap the button to open the room.";
      }
      // They tapped a free-chat link and landed with no date: open the one-tap
      // date sheet straight away (never a dead-end notice on an empty screen).
      if (!carriedBirth()) {
        window.setTimeout(() => askForDate("Pick your birth date to open your free 60-second chat."), 450);
      }
    }

    // A remembered date is offered back, so a returning visitor only taps.
    if (field && !field.value) {
      const saved = rememberedBirth();
      if (saved && dateParts(saved.date)) {
        field.value = saved.date;
        if (native) native.value = saved.date;
        if (hookTimeEl && saved.timeKnown === true && saved.time) hookTimeEl.value = saved.time;
      }
    }
    if (hookTimeEl) {
      hookTimeEl.addEventListener("change", () => {
        const date = carriedBirth();
        if (date) saveBirth(date, hookConcern(), hookGender(), carriedPartner());
        const calcTime = $("#birthTime");
        const calcUnknown = $("#timeKnown");
        if (calcTime && hookTimeEl.value) {
          calcTime.value = hookTimeEl.value;
          if (calcUnknown) calcUnknown.checked = false;
        }
      });
    }
    // The topic answered last time stays answered.
    const remembered = rememberedBirth();
    if (remembered && remembered.concern) {
      document.querySelectorAll(".hook-topic").forEach((button) => {
        button.setAttribute("aria-pressed", String(button.dataset.concern === remembered.concern));
      });
    }
    // And a pair answered last time stays a pair, with their date already in it.
    if (remembered && remembered.partner && dateParts(remembered.partner)) {
      document.querySelectorAll(".hook-for-chip[data-hookfor]").forEach((chip) =>
        chip.setAttribute("aria-pressed", String(chip.dataset.hookfor === "pair")));
      syncHookCta(true);
      const pairFields = $("#hookPartner");
      if (pairFields) pairFields.hidden = false;
      const pairField = $("#hookPartnerDob");
      if (pairField) pairField.value = remembered.partner;
      const pairNative = $("#hookPartnerDobNative");
      if (pairNative) pairNative.value = remembered.partner;
      syncHookPairChrome(true);
    }

    // A link from the compatibility page asks for the pair outright (`?mode=couple`):
    // the couple chip is chosen and their date field is open before anything is typed,
    // so the free chart that starts on this screen can already be the two of them.
    let wantsPair = false;
    try { wantsPair = new URLSearchParams(window.location.search).get("mode") === "couple"; } catch (e) { /* old browser */ }
    if (wantsPair) {
      document.querySelectorAll(".hook-for-chip[data-hookfor]").forEach((chip) =>
        chip.setAttribute("aria-pressed", String(chip.dataset.hookfor === "pair")));
      syncHookCta(true);
      syncChartPair(true);
      const pairFields = $("#hookPartner");
      if (pairFields) pairFields.hidden = false;
      const pairFold = form.querySelector(".hook-more");
      if (pairFold) pairFold.open = true;
      syncHookPairChrome(true);
    }

    if (field) {
      field.addEventListener("input", () => {
        const cleaned = field.value.replace(/[^\d./ -]/g, "").slice(0, 10);
        if (cleaned !== field.value) field.value = cleaned;
        field.removeAttribute("aria-invalid");
        snapTypedDate(field);
        const iso = isoFromDateText(field.value);
        if (native && iso && dateParts(iso)) native.value = iso;
        mirrorDateToChart(iso);
      });
      field.addEventListener("blur", () => {
        const iso = isoFromDateText(field.value);
        if (iso && dateParts(iso)) {
          field.value = iso;
          if (native) native.value = iso;
          mirrorDateToChart(iso);
        }
      });
    }
    if (native && field) {
      native.addEventListener("change", () => {
        if (native.value) field.value = native.value;
        if (field.value) field.removeAttribute("aria-invalid");
      });
    }

    if (field) {
      // 2027-01-02 UX funnel P1/P2: the field's focus is counted (once a session).
      field.addEventListener("focus", () => {
        try { if (window.ksTrackOnce) window.ksTrackOnce("hook_dob_focus"); } catch (e) { /* fine */ }
      });
      // On a touch phone the tap is heard before the keypad: no focus, no
      // keyboard — the three-select sheet opens instead (3 taps, no typing).
      const phoneTouch = () => (window.matchMedia && window.matchMedia("(pointer: coarse)").matches)
        || ("ontouchstart" in window && window.innerWidth <= 640);
      ["pointerdown", "mousedown"].forEach((name) => field.addEventListener(name, (event) => {
        if (phoneTouch()) event.preventDefault();
      }));
      field.addEventListener("click", (event) => {
        if (!phoneTouch()) return;
        event.preventDefault();
        try { if (window.ksTrackOnce) window.ksTrackOnce("hook_dob_focus"); } catch (e) { /* fine */ }
        try { field.blur(); } catch (e) { /* fine */ }
        openHookDateSheet();
      });
    }

    document.querySelectorAll(".hook-topic[data-concern]").forEach((button) => {
      button.addEventListener("click", () => {
        document.querySelectorAll(".hook-topic[data-concern]").forEach((other) =>
          other.setAttribute("aria-pressed", String(other === button)));
        // Chosen but not yet submitted: the reader cards below still carry it.
        const date = carriedBirth();
        if (date) saveBirth(date, button.dataset.concern, hookGender(), carriedPartner());
      });
    });

    /* 2027-01-02 UX funnel P1: the four focus chips under the sample row set
       the reading's focus where the visitor already is — no page change, no
       reload. The hidden .hook-topic chips in the optional fold carry the same
       concern the chart door reads (hookConcern). */
    document.querySelectorAll(".hook-chip[data-hook-concern]").forEach((chip) => {
      chip.addEventListener("click", () => {
        document.querySelectorAll(".hook-chip[data-hook-concern]").forEach((other) =>
          other.setAttribute("aria-pressed", String(other === chip)));
        const concern = chip.dataset.hookConcern;
        document.querySelectorAll(".hook-topic[data-concern]").forEach((button) =>
          button.setAttribute("aria-pressed", String(button.dataset.concern === concern)));
        const date = carriedBirth();
        if (date) saveBirth(date, concern, hookGender(), carriedPartner());
      });
    });

    // Gender is answered in one tap and kept the same way — it holds no date of
    // its own, so a choice made before the date is remembered with it later.
    document.querySelectorAll(".hook-topic[data-gender]").forEach((button) => {
      button.addEventListener("click", () => {
        const date = carriedBirth();
        if (date) saveBirth(date, hookConcern(), hookGender(), carriedPartner());
      });
    });

    // For Me (Solo) / Couple Compatibility: the pair opens their date a few fields
    // below, the button says it, and the chart form lower down follows the same answer.
    document.querySelectorAll(".hook-for-chip[data-hookfor]").forEach((chip) => {
      chip.addEventListener("click", () => {
        document.querySelectorAll(".hook-for-chip[data-hookfor]").forEach((other) =>
          other.setAttribute("aria-pressed", String(other === chip)));
        const pair = chip.dataset.hookfor === "pair";
        const fields = $("#hookPartner");
        if (fields) fields.hidden = !pair;
        syncHookPairChrome(pair);
        syncChartPair(pair);
        syncHookCta(pair);
        const date = carriedBirth();
        if (pair) {
          const first = $("#hookPartnerDob");
          if (first) {
            // The second date sits under the first person's own two fields; bring
            // it into view before the keyboard opens on it.
            try { first.scrollIntoView({ block: "nearest" }); } catch (e) { /* older browser */ }
            try { first.focus(); } catch (e) { /* focus is a nicety */ }
          }
        }
        if (date) saveBirth(date, hookConcern(), hookGender(), carriedPartner());
      });
    });

    // Their date is read the way their own was: digits become a date, and the
    // native calendar follows both ways.
    const partnerField = $("#hookPartnerDob");
    const partnerNative = $("#hookPartnerDobNative");
    if (partnerField) {
      partnerField.addEventListener("input", () => {
        const cleaned = partnerField.value.replace(/[^\d./ -]/g, "").slice(0, 10);
        if (cleaned !== partnerField.value) partnerField.value = cleaned;
        partnerField.removeAttribute("aria-invalid");
        snapTypedDate(partnerField);
        const iso = isoFromDateText(partnerField.value);
        if (partnerNative && iso && dateParts(iso)) partnerNative.value = iso;
        if (iso && dateParts(iso)) saveBirth(carriedBirth(), hookConcern(), hookGender(), iso);
      });
      partnerField.addEventListener("blur", () => {
        const iso = isoFromDateText(partnerField.value);
        if (iso && dateParts(iso)) {
          partnerField.value = iso;
          if (partnerNative) partnerNative.value = iso;
        }
      });
    }
    if (partnerNative && partnerField) {
      partnerNative.addEventListener("change", () => {
        if (partnerNative.value) partnerField.value = partnerNative.value;
        saveBirth(carriedBirth(), hookConcern(), hookGender(), hookPartnerIso());
      });
    }

    // Their hour travels with their date: typed up here, it lands in the chart
    // form's own field the moment it changes, so the second chart is drawn with
    // the Hour pillar whether the submit came from this button or the one below.
    const partnerTimeField = $("#hookPartnerTime");
    if (partnerTimeField) {
      partnerTimeField.addEventListener("change", () => {
        const calcPartnerTime = $("#partnerTime");
        if (calcPartnerTime) calcPartnerTime.value = partnerTimeField.value || "";
      });
    }

    form.addEventListener("submit", (event) => {
      event.preventDefault();
      const iso = prefillCheckRoom();
      if (!iso) return;
      const concern = hookConcern();
      const extras = carriedExtras(iso);
      const msg = $("#hookMsg");
      // A pair without their date is one chart, not a guess — say so here.
      let partner = "";
      if (hookForPair()) {
        partner = carriedPartner();
        if (!partner) {
          if (msg) {
            msg.className = "form-msg bad";
            msg.textContent = "Add their date of birth as YYYY-MM-DD — or tap For Me (Solo).";
          }
          const field = $("#hookPartnerDob");
          if (field) { try { field.focus(); } catch (e) { /* focus is a nicety */ } }
          return;
        }
      }
      saveBirth(iso, concern, hookGender(), partner);
      const birth = hookBirthState(iso, extras);
      if (!birth) return;
      if (fromDemo) {
        // Came in through a free-chat link: the room opens with the date just
        // typed — the same door the chart card's free chat opens.
        openRoomFrom(birth, partner ? hookPartnerState(partner) : null);
        return;
      }
      // Mirror the answers into the chart calculator below (so its sample and the
      // silent doors stay on the same chart), then go straight to the dated room.
      // The gold button never waits on that form's own submit again.
      document.querySelectorAll(".chip[data-concern]").forEach((chip) =>
        chip.setAttribute("aria-pressed", String(chip.dataset.concern === concern)));
      const pickedGender = hookGender();
      document.querySelectorAll(".chip[data-gender]").forEach((chip) =>
        chip.setAttribute("aria-pressed", String(chip.dataset.gender === pickedGender)));
      const bd = $("#birthDate");
      const bdn = $("#birthDateNative");
      if (bd) bd.value = iso;
      if (bdn) bdn.value = iso;
      const bt = $("#birthTime");
      const hookBt = $("#hookBirthTime");
      const ut = $("#timeKnown");
      if (hookBt && hookBt.value) {
        if (bt) { bt.value = hookBt.value; bt.disabled = false; }
        if (ut) ut.checked = false;
      } else if (ut) {
        ut.checked = true;
        if (bt) { bt.value = ""; bt.disabled = true; }
      }
      const cal = $("#calendar");
      if (cal) cal.value = extras.calendar || "solar";
      const leap = $("#leap");
      if (leap) leap.checked = extras.leap === "1";
      if (partner) {
        const pd = $("#partnerDate");
        const pdn = $("#partnerDateNative");
        if (pd) pd.value = partner;
        if (pdn) pdn.value = partner;
        const pt = $("#partnerTime");
        if (pt) pt.value = hookPartnerTime();
      }
      const chartForm = $("#chartForm");
      if (chartForm) {
        const pairTab = document.querySelector(partner
          ? '.chip[data-compat="pair"]' : '.chip[data-compat="solo"]');
        if (pairTab) pairTab.click();
      }
      const cta = $("#hookCta");
      if (cta) cta.disabled = true;
      remember(birth);
      showOwnChart(birth, partner ? hookPartnerState(partner) : null, msg,
                   function () { if (cta) cta.disabled = false; }, true);
    });
  }

  /* The birth and topic typed on the first screen still travel into a free-minute
   * room reachable from anywhere on the page, so a link that ever appears below
   * opens the same chart with no second form. The landing page itself offers only
   * the free chart and the paid set. */
  function setupDemoBirthCarry() {
    document.addEventListener("click", (event) => {
      const node = event.target;
      if (!node || !node.closest) return;
      // The free-chat door (the chart's quieter link) carries no /demo address of
      // its own: a crawler that reads the HTML must not be able to mint a
      // date-less free session from it. The address is built here from the date
      // the visitor typed; without a date the link only scrolls to the chart.
      const link = node.closest("a[data-demo-door]");
      if (!link) return;
      const date = carriedBirth();
      if (!date) {
        // No date yet: the room cannot draw a chart, and opening /demo without
        // one would spend this visitor's free preview on an empty intake form.
        // Point at the date field instead, so the preview is kept for the tap
        // that actually has a chart to open.
        event.preventDefault();
        askForDate("Pick your birth date to open your free 60-second chat.");
        return;
      }
      try {
        const url = new URL("/demo?mode=chat", window.location.origin);
        url.searchParams.set("dob", date);
        // A pair chosen on the first screen stays a pair on every card below.
        const partner = carriedPartner();
        if (partner) url.searchParams.set("partner_dob", partner);
        const extras = carriedExtras(date);
        Object.keys(extras).forEach((key) => url.searchParams.set(key, extras[key]));
        url.searchParams.set("concern", hookConcern());
        const gender = carriedGender();
        if (gender && gender !== "unspecified") url.searchParams.set("gender", gender);
        event.preventDefault();
        window.location.href = url.pathname + "?" + url.searchParams.toString();
      } catch (e) { /* a broken link still points at the chart form */ }
    }, true);
  }

  /* ---------- one chart or two: the partner's details ----------
   * The compatibility mode is the only thing that opens the second person's
   * fields, so the one-person screen keeps exactly the friction it had. The
   * partner's date is read the same way the visitor's is: digits or a native
   * picker, solar or Korean lunar, and the lunar conversion shown before any
   * payment — a lunar date read as solar draws the wrong second chart too. */
  function compatMode() {
    const active = document.querySelector(".chip[data-compat][aria-pressed='true']");
    return active ? active.dataset.compat : "solo";
  }

  function partnerGender() {
    const active = document.querySelector("[data-pgender][aria-pressed='true']");
    return active ? active.dataset.pgender : "unspecified";
  }

  function partnerIso() {
    const field = $("#partnerDate");
    return field ? isoFromDateText(field.value) : "";
  }

  function partnerFormState() {
    if (compatMode() !== "pair") return null;
    const iso = partnerIso();
    if (!iso || !dateParts(iso)) return null;
    const timeField = $("#partnerTime");
    const timeValue = timeField ? timeField.value : "";
    const calendar = ($("#partnerCalendar") && $("#partnerCalendar").value) || "solar";
    return {
      dob: iso,
      calendar: calendar,
      leap: !!($("#partnerLeap") && $("#partnerLeap").checked && calendar === "lunar"),
      birth_time: timeValue || "",
      gender: partnerGender(),
      name: ($("#partnerName") && $("#partnerName").value.trim()) || "",
      birth_place: (($("#partnerPlace") || {}).value || "").trim()
    };
  }

  /* The couple line under the chips explains the second chart before it is
   * chosen; once the pair is chosen it has done its job and folds away, so the
   * partner's date and the gold button stay on the first phone screen. Their
   * birth time waits in the optional answers with the rest. */
  function syncHookPairChrome(pair) {
    const line = document.querySelector(".hook-pair-line");
    if (line) line.hidden = !!pair;
    const timeWrap = $("#hookPartnerTimeWrap");
    if (timeWrap) timeWrap.hidden = !pair;
  }

  /* Couple mode reads as one gesture: your date, their date, the gold button.
   * The button (and its message) sit right under the partner's date only while
   * the pair is chosen; back on solo they return to the end of the form. */
  function placePairButton(pair) {
    const form = $("#chartForm");
    const button = $("#chartBtn");
    const msg = $("#chartMsg");
    const fields = $("#partnerFields");
    if (!form || !button || !msg || !fields) return;
    if (pair) {
      if (fields.nextSibling !== button) {
        form.insertBefore(button, fields.nextSibling);
        form.insertBefore(msg, button.nextSibling);
      }
    } else if (button.nextSibling !== msg) {
      form.insertBefore(button, msg);
    }
  }

  /* The first screen's answer, carried into the chart form lower down: a visitor
   * who chose Couple Compatibility up top should not find For Me (Solo) selected again.
   * Only the chips and the second person's date move; the rest of the form is
   * left exactly as it was. */
  function syncChartPair(pair) {
    document.querySelectorAll(".chip[data-compat]").forEach((chip) =>
      chip.setAttribute("aria-pressed", String(chip.dataset.compat === (pair ? "pair" : "solo"))));
    const fields = $("#partnerFields");
    if (fields) fields.hidden = !pair;
    placePairButton(!!pair);
    if (!pair) return;
    const carried = hookPartnerIso() || (rememberedBirth() || {}).partner || "";
    const chartDate = $("#partnerDate");
    if (chartDate && carried && !chartDate.value) {
      chartDate.value = carried;
      const chartNative = $("#partnerDateNative");
      if (chartNative && dateParts(carried)) chartNative.value = carried;
    }
    // The pair is chosen while their hour may already sit in the form below:
    // bring it back up to the first screen, so neither field is lost to the other.
    const firstTime = $("#hookPartnerTime");
    const chartTime = $("#partnerTime");
    if (firstTime && chartTime && !firstTime.value && chartTime.value) {
      firstTime.value = chartTime.value;
    }
  }

  function setupPartner() {
    const fields = $("#partnerFields");
    if (!fields) return;
    const dateText = $("#partnerDate");
    const dateNative = $("#partnerDateNative");
    const calendar = $("#partnerCalendar");
    const leapHint = $("#pLeapHint");
    const preview = $("#partnerSolarPreview");

    document.querySelectorAll(".chip[data-compat]").forEach((chip) => {
      chip.addEventListener("click", () => {
        document.querySelectorAll(".chip[data-compat]").forEach((other) =>
          other.setAttribute("aria-pressed", String(other === chip)));
        fields.hidden = chip.dataset.compat !== "pair";
        placePairButton(!fields.hidden);
        if (!fields.hidden) {
          const first = $("#partnerDate");
          if (first) { try { first.focus(); } catch (e) { /* focus is a nicety */ } }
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

    // Typed digits become a date, and the native picker follows both ways.
    if (dateText) {
      dateText.addEventListener("input", () => {
        const digits = dateText.value.replace(/\D/g, "").slice(0, 8);
        let shaped = digits;
        if (digits.length > 4) shaped = digits.slice(0, 4) + "-" + digits.slice(4);
        if (digits.length > 6) shaped = shaped.slice(0, 7) + "-" + digits.slice(6);
        dateText.value = shaped;
        snapTypedDate(dateText);
        const iso = partnerIso();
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
    const leapBox = $("#partnerLeap");
    if (leapBox) leapBox.addEventListener("change", showPartnerConversion);

    let timer = 0;
    let seq = 0;
    function showPartnerConversion() {
      if (!preview || !calendar) return;
      if (calendar.value !== "lunar") {
        preview.hidden = true;
        preview.textContent = "";
        preview.classList.remove("bad");
        return;
      }
      const iso = partnerIso();
      if (!iso || !dateParts(iso)) {
        preview.hidden = true;
        return;
      }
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
        .catch(() => { if (mine === seq) { preview.hidden = true; } });
    }
    // A slow typist's last keystroke wins over the request it replaced.
    if (dateText) {
      dateText.addEventListener("keyup", () => {
        window.clearTimeout(timer);
        timer = window.setTimeout(showPartnerConversion, 300);
      });
    }
  }

  function formState() {
    const parts = dateParts(isoFromDateText($("#birthDate").value));
    if (!parts) return null;
    const { year, month, day } = parts;
    const timeField = $("#birthTime");
    const unknownField = $("#timeKnown");
    const timeValue = timeField ? timeField.value : "";
    // A time counts only when the field holds one and the visitor did not say
    // they don't know it: an untouched form leaves the hour pillar out.
    const timeKnown = !(unknownField && unknownField.checked) && timeValue !== "";
    const [hour, minute] = timeKnown ? timeValue.split(":").map(Number) : [null, 0];
    return {
      calendar: ($("#calendar") && $("#calendar").value) || "solar",
      year, month, day,
      leap: $("#leap").checked && $("#calendar").value === "lunar",
      time_known: timeKnown,
      hour: timeKnown ? hour : null,
      minute: timeKnown ? minute : 0,
      gender: selectedGender(),
      tz_offset: Number($("#tz").value || 9),
      concern: selectedConcern(),
      birth_place: (($("#birthPlace") || {}).value || "").trim()
    };
  }

  function restore() {
    let saved;
    try { saved = JSON.parse(localStorage.getItem("ksaju.birth") || "null"); } catch (e) { saved = null; }
    if (!saved) return;
    if (saved.date) {
      $("#birthDate").value = saved.date;
      const nativePicker = $("#birthDateNative");
      if (nativePicker && dateParts(saved.date)) nativePicker.value = saved.date;
    }
    if (saved.name && $("#name")) $("#name").value = saved.name;
    if (saved.time) $("#birthTime").value = saved.time;
    if (saved.place && $("#birthPlace")) $("#birthPlace").value = saved.place;
    if (saved.calendar) $("#calendar").value = saved.calendar;
    if (saved.tz !== undefined) $("#tz").value = String(saved.tz);
    if (saved.leap) $("#leap").checked = true;
    if (saved.timeKnown === false) { $("#timeKnown").checked = true; $("#birthTime").disabled = true; }
    if (saved.timeKnown === true) { $("#timeKnown").checked = false; $("#birthTime").disabled = false; }
    if (saved.gender) {
      // Both the first screen's pair and the calculator's chips follow it.
      document.querySelectorAll("[data-gender]").forEach((c) =>
        c.setAttribute("aria-pressed", String(c.dataset.gender === saved.gender)));
    }
    if (saved.concern) {
      document.querySelectorAll(".chip[data-concern]").forEach((c) =>
        c.setAttribute("aria-pressed", String(c.dataset.concern === saved.concern)));
    }
    // A pair remembered on the first screen opens the same way down here.
    if (saved.partner && dateParts(saved.partner)) {
      const chartDate = $("#partnerDate");
      if (chartDate) {
        chartDate.value = saved.partner;
        const chartNative = $("#partnerDateNative");
        if (chartNative) chartNative.value = saved.partner;
        document.querySelectorAll(".chip[data-compat]").forEach((chip) =>
          chip.setAttribute("aria-pressed", String(chip.dataset.compat === "pair")));
        const fields = $("#partnerFields");
        if (fields) fields.hidden = false;
        placePairButton(true);
      }
    }
    $("#calendar").dispatchEvent(new Event("change"));
  }

  /* The paid session form reads this back, so the answers carry over to /start. */
  function remember(birth) {
    const date = `${birth.year}-${String(birth.month).padStart(2, "0")}-${String(birth.day).padStart(2, "0")}`;
    const time = birth.time_known
      ? `${String(birth.hour).padStart(2, "0")}:${String(birth.minute).padStart(2, "0")}` : null;
    const payload = {
      date, time, calendar: birth.calendar, leap: birth.leap, tz: birth.tz_offset,
      timeKnown: birth.time_known, gender: birth.gender, concern: birth.concern,
      place: birth.birth_place || "",
      name: ($("#name") && $("#name").value.trim()) || ""
    };
    try { localStorage.setItem("ksaju.birth", JSON.stringify(payload)); } catch (e) { /* private mode */ }
  }

  const ELEMENT_CLASS = { Wood: "elem-wood", Fire: "elem-fire", Earth: "elem-earth", Metal: "elem-metal", Water: "elem-water" };

  function esc(value) {
    return String(value == null ? "" : value)
      .replace(/&/g, "&amp;").replace(/</g, "&lt;").replace(/>/g, "&gt;")
      .replace(/"/g, "&quot;").replace(/'/g, "&#39;");
  }

  /* The hidden stems (藏干) under a pillar: the characters the branch holds, and
   * the ten god of its main one, readable without a tooltip. The full three —
   * main, middle, residual — are listed in the Hidden Stems card below. */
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
    /* The ten god over the pillar — the stem's relation to the day master, with
     * the hanja a Chinese reader knows beside it. The day pillar is the Day
     * Master itself. The branch's own god rides in the tooltip: the second
     * reading, never the card's headline. */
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

  /* The ten-year cycles as one strip: the pillar, its ages, its start year, and
   * the decade being lived, marked. Eight cells are two rows of four on a phone,
   * so nothing runs off the side. No month and no date is in here — what a cycle
   * does inside 2027 is the paid reading's work. */
  function renderLuck(luck) {
    const host = $("#chartLuck");
    if (!host) return;
    const cycles = luck && Array.isArray(luck.cycles) ? luck.cycles : [];
    if (!cycles.length) {
      host.hidden = true;
      return;
    }
    const row = $("#luckRow");
    row.innerHTML = "";
    cycles.forEach((cycle) => {
      const cell = document.createElement("div");
      cell.className = "luck-cell" + (cycle.now ? " now" : "");
      const god = cycle.ten_god || {};
      if (god.english) {
        cell.title = `${cycle.hanja} — ${god.english} ${god.hanja || ""}`.trim();
      }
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

  /* Their own charm, half shown: the day master is pressed into the seal and
   * the year is at the head, but the 2027 month and the one warm line stay
   * sealed — they are not in this payload at all, only in the paid one. */
  function showLockedCharm(preview) {
    const root = $("#chartTalisman");
    if (!root || !preview) return;
    const title = $("#chartTalismanTitle");
    if (title) {
      title.innerHTML = `Your 2027 talisman (bujeok) (Day Master: ` +
        `<b>${preview.glyph} ${preview.roman}</b>) is ready`;
    }
    const seal = $("#chartTalismanSeal");
    if (seal) seal.textContent = `${preview.glyph} · ${preview.roman}`;
    root.hidden = false;
    const mount = () => {
      if (window.KSTalisman) window.KSTalisman.mount(root, preview, { locked: true });
    };
    if (window.KSTalisman) mount();
    else document.addEventListener("DOMContentLoaded", mount, { once: true });
  }

  /* The seals: what this chart already calculated and will not name yet.
   *
   * Each card comes from the API fully written — the month it is about is not in
   * this payload, only the shape of it — so the page has nothing to hide and
   * nothing to invent. Built with DOM calls, not innerHTML: the copy is ours,
   * and it still never becomes markup by accident. */
  function renderLocks(hooks) {
    const root = $("#chartLocks");
    if (!root) return;
    root.textContent = "";
    const list = Array.isArray(hooks) ? hooks : [];
    list.forEach((hook) => {
      if (!hook || (!hook.body && !hook.title)) return;
      const card = document.createElement("div");
      card.className = "lock-card";
      card.dataset.lock = hook.key || "";

      const top = document.createElement("div");
      top.className = "lock-top";
      const seal = document.createElement("span");
      seal.className = "lock-seal";
      seal.setAttribute("aria-hidden", "true");
      /* A drawn padlock, not an emoji: every phone and every desktop draws it
       * the same way, and the card keeps its meaning on a system with no emoji
       * font. */
      seal.innerHTML = '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" ' +
        'stroke-width="2" stroke-linecap="round" stroke-linejoin="round">' +
        '<rect x="4" y="10.5" width="16" height="10" rx="2.2"></rect>' +
        '<path d="M8 10.5V7.5a4 4 0 0 1 8 0v3"></path></svg>';
      const title = document.createElement("span");
      title.className = "lock-title";
      title.textContent = hook.title || "";
      top.appendChild(seal);
      top.appendChild(title);
      if (hook.badge) {
        const badge = document.createElement("span");
        badge.className = "lock-badge";
        badge.setAttribute("aria-label", "sealed");
        badge.textContent = hook.badge;
        top.appendChild(badge);
      }
      card.appendChild(top);

      if (hook.body) {
        const body = document.createElement("p");
        body.className = "lock-body";
        body.textContent = hook.body;
        card.appendChild(body);
      }
      if (hook.note) {
        const note = document.createElement("p");
        note.className = "lock-note";
        note.textContent = hook.note;
        card.appendChild(note);
      }
      root.appendChild(card);
    });
    root.hidden = !list.length;
  }

  /* The one question the chart leaves them with, and the door it opens. The two
   * months are named; their dates are sealed, and this row is where the page says
   * so with the same badge the lock cards below carry. */
  function renderCuriosityLock(curiosity) {
    const host = $("#curiosityLock");
    if (!host) return;
    host.textContent = "";
    if (!curiosity.sealed || !curiosity.sealed_line) {
      host.hidden = true;
      return;
    }
    if (curiosity.badge) {
      const badge = document.createElement("span");
      badge.className = "lock-badge curiosity-badge";
      badge.setAttribute("aria-label", "dates sealed");
      badge.textContent = curiosity.badge;
      host.appendChild(badge);
    }
    const text = document.createElement("span");
    text.className = "curiosity-lock-text";
    text.textContent = curiosity.sealed_line;
    host.appendChild(text);
    host.hidden = false;
  }

  /* The second chart, drawn the same way as the first: four cards, the day master
   * marked, and the hour left blank — not assumed — when their time was never
   * given. It is the proof that the date and the hour just entered became their
   * chart, and nothing about the pair's future is drawn here. */
  function drawPartnerChart(chart) {
    const grid = $("#compatPillars");
    if (!grid || !chart) return;
    const labels = { year: "Year", month: "Month", day: "Day", hour: "Hour" };
    const plainPillars = (chart.plain && chart.plain.pillars) || {};
    grid.innerHTML = "";
    ["year", "month", "day", "hour"].forEach((key) => {
      const pillar = (chart.pillars || {})[key];
      if (pillar) {
        const card = pillarCard(labels[key], pillar, plainPillars[key]);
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

    const dm = chart.day_master || {};
    const plainDay = (chart.plain && chart.plain.day) || {};
    $("#compatDayMaster").innerHTML =
      `Their day master: <b>${dm.hanja} ${dm.roman}</b> — ${dm.yin_yang} ${dm.element}. ` +
      `Strongest element: <b>${chart.dominant_element}</b> · season: <b>${chart.season}</b>.` +
      (plainDay.line ? `<span class="dm-say">${plainDay.line}</span>` : "");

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

  /* What the pair's five minutes open, and none of it handed over here: the seal
   * the engine calculated (no month, no date in this page), then the three things
   * it holds, then the one door. The month line follows the engine — where no
   * 2027 month meets both charts, it says so rather than promising one. */
  /* The hidden stems of all four branches, one line each: the pillar, its
   * branch, and every character inside it with its ten god. */
  function renderHiddenStems(table, chart) {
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
        god.textContent = row.god.english;
        const role = document.createElement("span");
        role.className = "hs-item-role";
        role.textContent = `${row.role_korean} · ${row.god.hanja}`;
        item.appendChild(char);
        item.appendChild(god);
        item.appendChild(role);
        line.appendChild(item);
      });
      host.appendChild(line);
    });
  }

  /* The chart's own combinations, clashes, harms and punishments — the exact
   * pairs, in the words a reader uses. */
  function renderInteractions(interactions) {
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

  /* Peach Blossom, Traveling Horse, Canopy and Void — only the ones this chart
   * actually carries; an empty list says none, rather than inventing one. */
  function renderStars(stars) {
    const host = $("#symbolicStars");
    const empty = $("#starsEmpty");
    if (!host) return;
    host.textContent = "";
    const list = (stars && Array.isArray(stars.stars)) ? stars.stars.slice() : [];
    const void_ = stars && stars.void;
    if (void_ && void_.line) list.push(void_);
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

  function renderAstro(data) {
    const root = $("#chartAstro");
    if (!root) return;
    const chart = data.chart || {};
    const table = data.hidden_stems || {};
    const stars = data.symbolic_stars || {};
    const interactions = data.interactions || {};
    renderHiddenStems(table, chart);
    renderInteractions(interactions);
    renderStars(stars);
    root.hidden = false;
  }

  /* ---------- the short reading card — a printed leaf ------------------------
   * reading_card.build_reading on the server sends the archetype, the verdict on
   * their Day Master, three quick hits, one line worth a screenshot, the year in
   * a sentence, the two calculated 2027 moves — and the chart's own finish: the
   * Day Master's element (the ink accent and the seal), its one-character stem,
   * and the five-element counts. Drawn only for the visitor's own solo chart —
   * never for the sample, never for a pair. */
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

  /* The chart's own five-element counts, one band: the missing element is the
   * gap in the bar and a dimmed column, the Day Master's column carries the
   * accent rule. Pure DOM (textContent only — nothing a chart could type). */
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

  /* Each block lifts into place a beat after the one above it. Quiet enough to
   * miss on purpose; the CSS drops the animation under prefers-reduced-motion. */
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

  /* 2027-01-02 UX funnel P3: the Four Pillars as a four-cell mini table on the
   * free reveal card — the calculation the visitor just got for free, on the
   * first screen before any scroll. Same characters as #chartPillars below. */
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

  /* The free reveal (12-29): the core line (Day Master + strongest / missing
   * element) and the one decisive 2027 month. The three hits, the screenshot
   * line, the year sentence and the two moves are no longer sent for a
   * visitor's own chart; what the $4.99 opens is the four locked preview rows
   * already in the template (blurred, no chart data in the markup). */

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
    /* 2027-01-02 UX funnel P3: the one $4.99 door speaks this chart's name
       ("Unlock the rest of THE TALL TREE's 2027 — $4.99 →"), not a generic
       year. The price comes from the card's own data-price; the default
       server text stays for a reading without an archetype. */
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
        /* The one calendar fact on the free card: the day this month opens,
           from the engine's own solar term (month.opens, e.g. "4 Feb 2027"). */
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
    if (lastReading.one_liner) lines.push("“" + lastReading.one_liner + "”");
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
       $4.99 button and the pair card's under its own — the same birth details
       that drew this chart, in the same link the other free doors build —
       never typed a second time. */
    const openCardFreeChat = () => {
      if (!lastBirth) return;
      countFreeChat();
      window.location.href = freeChatHref(lastBirth, lastPartner);
    };
    ["#crFreeChat", "#compatFreeChat", "#guideTopFreeChat", "#compatTopFreeChat"].forEach((sel) => {
      const door = $(sel);
      if (door) door.addEventListener("click", openCardFreeChat);
    });
  }

  function render(data, options) {
    const sample = !!(options && options.sample);
    const chart = data.chart;
    /* The visitor's own solo chart is the 12-29 free cut: core line + one
     * decisive month in #chartReading, then the four pillars. The sample chart
     * (the shop window) and a pair keep their fuller result. */
    const solo = !sample && !(data.compatibility && data.partner_chart);
    const plain = chart.plain || {};
    const plainPillars = plain.pillars || {};
    const plainElements = plain.elements || {};
    const grid = $("#chartPillars");
    grid.innerHTML = "";
    const labels = { year: "Year", month: "Month", day: "Day", hour: "Hour" };
    const tenGods = data.ten_gods || {};
    const hidden = data.hidden_stems || {};
    ["year", "month", "day", "hour"].forEach((key) => {
      if (chart.pillars[key]) {
        const card = pillarCard(labels[key], chart.pillars[key], plainPillars[key],
                                tenGods[key], hidden[key]);
        if (key === "day") card.classList.add("dm");
        grid.appendChild(card);
      }
    });
    if (!chart.pillars.hour) {
      const card = document.createElement("div");
      card.className = "pillar-card";
      card.innerHTML = `<div class="lbl">Hour</div><div class="ch" style="opacity:.35">?</div>
        <div class="ro">unknown time</div>`;
      grid.appendChild(card);
    }

    const dm = chart.day_master;
    const dayLine = (plain.day && plain.day.line) || "";
    $("#chartDayMaster").innerHTML =
      `Day master: <b>${dm.hanja} ${dm.roman}</b> — ${dm.yin_yang} ${dm.element}. ` +
      `Strongest element: <b>${chart.dominant_element}</b> · season: <b>${chart.season}</b>.` +
      (dayLine ? `<span class="dm-say">${dayLine}</span>` : "");

    const jeol = chart.month_jeol || {};
    $("#chartJeol").innerHTML =
      `<span class="jeol-chip">Month opened by ${jeol.english || "the solar term"} ${jeol.name || ""}</span>` +
      `<span class="jeol-chip">Korean manse-ryeok · KASI-aligned jeolgi, to the minute</span>`;

    const concern = chart.input.concern || "general";
    const focusLabel = data.concern_label || "Life reading (overall)";
    $("#chartFocus").innerHTML =
      `Reading focus: <b>${focusLabel}</b> — the voice reading and the written report will speak to this.`;

    const hook = data.hook || [];
    if (hook.length) {
      $("#hookHead").textContent = hook[0] || "";
      $("#hookDetail").textContent = hook[1] || "";
      $("#hookDetail").hidden = !hook[1];
      $("#chartHook").hidden = false;
    }

    /* The four-section blurred 2027 plan is no longer part of the free page
     * (12-29): the free reveal names ONE month (#crMonth) and the rest of the
     * year sits behind the $4.99 door as the locked preview rows. */
    const teaserBox = $("#chartTeaser");
    if (teaserBox) teaserBox.hidden = true;

    const compat = data.compatibility;
    const partnerChart = data.partner_chart;
    /* A pair is one seal, not three: the pair card carries it, so the three-card
     * row below is not drawn for a couple (never the same promise twice). */
    const hooks = Array.isArray(data.lock_hooks) ? data.lock_hooks : [];
    const pairSeal = compat ? hooks.find((hook) => hook && hook.key === "pair") : null;
    if (compat && partnerChart) {
      /* The 12-29 evening free cut for two: the pair's own reveal card — the
       * core line and ONE decisive 2027 month, the $4.99 door + free chat +
       * terms on the first screen, four locked preview rows, the bridge — with
       * their four pillars at the foot. The insight, the facts and the harmony
       * figure stay in the paid reading. */
      drawPairReading(data.pair_reading);
      drawPartnerChart(partnerChart);
      $("#chartCompat").hidden = false;
      /* The pair card sits at the very top, so the kicker below it introduces
       * only the seeker's own chart — never "your K-Saju" over the pair's card. */
      $("#chartKicker").textContent = "Your four pillars";
    } else {
      $("#chartCompat").hidden = true;
      $("#chartKicker").textContent = "Your K-Saju · four pillars";
    }

    /* The short reading opens the result for the visitor's own solo chart —
     * never for the sample (it is not their life) and never for a pair (the
     * pair's own card stands first). */
    const readingBox = $("#chartReading");
    if (readingBox) {
      if (solo && data.reading && (data.reading.core_line || data.reading.verdict)) {
        drawMiniPillars(chart);
        drawReading(data.reading);
      } else {
        readingBox.hidden = true;
      }
    }

    /* The single sealed watch hook is no longer drawn on the free card: the
     * locked preview rows say what the $4.99 opens. The sample keeps its seals. */
    const topHook = null;

    if (!solo) {
      showLockedCharm(sample ? null : data.talisman_preview);
      if (sample) {
        const charm = $("#chartTalisman");
        if (charm) charm.hidden = true;
      }
      renderLocks(pairSeal ? hooks.filter((hook) => hook && hook.key !== "pair") : hooks);
      renderAstro(data);

      const elements = $("#chartElements");
      elements.innerHTML = "";
      Object.keys(chart.elements).forEach((name) => {
        const count = chart.elements[name];
        const percent = chart.element_percent[name];
        const say = plainElements[name];
        const row = document.createElement("div");
        row.className = "elem-row";
        row.innerHTML = `<span class="elem-name"${say ? ` title="${say.line || ""}"` : ""}>${name}` +
          `${say ? `<small>${say.short}</small>` : ""}</span>
          <span class="elem-bar"><i class="${ELEMENT_CLASS[name]}" style="width:${Math.max(percent, 2)}%"></i></span>
          <span class="elem-val">${count} · ${percent}%</span>`;
        elements.appendChild(row);
      });

      /* The one question the chart leaves them with, and the door it opens. */
      const curiosity = plain.curiosity || {};
      if (curiosity.question && curiosity.line) {
        $("#curiosityQuestion").textContent = curiosity.question;
        $("#curiosityLine").textContent = curiosity.line;
        renderCuriosityLock(curiosity);
        $("#chartCuriosity").hidden = false;
      }
    }

    const notes = [];
    if (chart.unknown_time) notes.push("Birth time unknown — the hour pillar is left out.");
    if (chart.missing_elements.length) notes.push("Missing element(s): " + chart.missing_elements.join(", ") + ".");
    if (chart.boundary_note) notes.push(chart.boundary_note);
    const lunar = chart.lunar_date
      ? ` · Korean lunar ${chart.lunar_date.year}-${String(chart.lunar_date.month).padStart(2, "0")}-${String(chart.lunar_date.day).padStart(2, "0")}${chart.lunar_date.leap ? " (leap)" : ""}`
      : "";
    notes.push(`Solar ${chart.solar_date}${lunar} · ${chart.input.tz_label}`);
    $("#chartNote").textContent = notes.join(" ");

    // True Solar Time: the one line the correction owes the visitor — the clock
    // they typed, the sun's time at that longitude, and the place that moved it.
    const tst = chart.true_solar_time;
    const tstLine = $("#chartTst");
    if (tstLine) {
      if (tst && tst.line) {
        tstLine.textContent = tst.line;
        tstLine.hidden = false;
      } else {
        tstLine.textContent = "";
        tstLine.hidden = true;
      }
    }

    if (!solo) renderLuck(data.luck_pillars);

    /* The 12-29 free cut: a visitor's own solo chart stands on the reveal card
     * and its four pillars only. Everything the older result carried below —
     * day-master line, jeol chip, focus line, element bars, astro layers, luck
     * pillars, 2027 hook, curiosity, seals, charm and the long offer — is hidden
     * for the solo result. The sample chart keeps all of it (the shop window). */
    if (!sample) {
      ["#chartDayMaster", "#chartJeol", "#chartFocus", "#chartElements", "#chartAstro",
       "#chartLuck", "#chartHook", "#chartCuriosity", "#chartLocks", "#chartTalisman",
       ".chart-offer", "#chartNote", "#chartTst"].forEach((sel) => {
        document.querySelectorAll(sel).forEach((node) => { node.hidden = true; });
      });
    }

    /* A sample chart is drawn in place, never as the visitor's own: the banner
     * says so and the page does not jump down to a chart they did not ask for. */
    const banner = $("#sampleBanner");
    if (banner) banner.hidden = !sample;
    if (sample) {
      const kicker = $("#chartKicker");
      if (kicker) kicker.textContent = "A sample chart · four pillars";
      const result = $("#chartResult");
      if (result) result.classList.add("show");
      setBuyBarChartState("sample");
      return;
    }

    setBuyBarChartState(compat && partnerChart ? "pair" : "solo");
    jumpToResult();
  }

  /* The phone bar's subtitle. Before a chart is drawn the bar promises the free
   * chart first; once the visitor's own chart (solo or as a couple) is drawn it
   * says so instead. The sample and every state before a chart keep the promise,
   * so the bar can never tell a visitor a chart of theirs is ready when it is
   * the 1992-05-18 sample. Texts arrive from the template with {{ price }}. */
  const BUY_BAR_PROMISE = (() => {
    const span = document.querySelector(".mobile-buybar .mb-copy span");
    return span ? span.textContent : "";
  })();
  function setBuyBarChartState(state) {
    const bar = $(".mobile-buybar");
    if (!bar) return;
    const span = bar.querySelector(".mb-copy span");
    if (!span || !BUY_BAR_PROMISE) return;
    let text = BUY_BAR_PROMISE;
    if (state === "solo") text = bar.dataset.readySolo || BUY_BAR_PROMISE;
    else if (state === "pair") text = bar.dataset.readyPair || BUY_BAR_PROMISE;
    span.textContent = text;
    const ready = state === "solo" || state === "pair";
    if (ready) span.dataset.chartReady = state;
    else delete span.dataset.chartReady;
    document.body.classList.toggle("mb-ready", ready);
  }

  /* ---------- the first screen's free 60 seconds ----------
   * The form above is the whole intake now: the date, the hour, solar or lunar,
   * the gender, the birth city, the focus and a partner all travel in the link to
   * the free typed preview, which answers from that chart for sixty seconds from
   * the visitor's first question. The static
   * chart result below stays on the page (its sample, its seals, the $4.99 set),
   * but a visitor no longer has to read a picture of their chart first. */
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
    const reader = savedReader();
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

  /* The press that opens the free preview, counted once per tab — the same word
   * `/api/track` already knows for the chart's quieter button. */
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

  function submit(event) {
    event.preventDefault();
    const msg = $("#chartMsg");
    const button = $("#chartBtn");
    const birth = formState();
    if (!birth) {
      if (msg) { msg.className = "form-msg"; msg.textContent = "Pick your birth date to see your free 2027 chart."; }
      dateSheet.open({
        mode: "chart",
        message: "Pick your birth date to see your free 2027 chart.",
        field: $("#birthDate"),
        after: (iso) => {
          const field = $("#birthDate");
          if (field) { field.value = iso; field.removeAttribute("aria-invalid"); }
          const native = $("#birthDateNative");
          if (native) native.value = iso;
          const hook = $("#hookDob");
          if (hook && !hook.value) hook.value = iso;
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
      msg.className = "form-msg bad";
      msg.textContent = "Please use a birth year between 1900 and 2050.";
      return;
    }
    const partner = partnerFormState();
    if (compatMode() === "pair" && !partner) {
      msg.className = "form-msg bad";
      msg.textContent = "Add your partner's date of birth as YYYY-MM-DD to read the two of you.";
      const field = $("#partnerDate");
      if (field) { try { field.focus(); } catch (e) { /* focus is a nicety */ } }
      return;
    }
    /* This form is where the result box belongs: if the hero form carried it
     * up to the first screen, bring it back under this form first. */
    restoreResultHome();
    button.disabled = true;
    msg.className = "form-msg";
    msg.textContent = partner ? "Drawing both charts…" : "Drawing your four pillars…";
    // The device keeps the details for the next visit, and the room drawn below
    // reads the same chart from the same date.
    remember(birth);
    showOwnChart(birth, partner, msg, function () { button.disabled = false; });
  }

  /* The gold button's first job is to show the chart, not to send anyone into a
   * countdown: the same free calculation the chart section uses
   * (/api/chart-preview, pure saju maths, no AI call, no payment) is drawn in
   * the page — four pillars, day master, five elements and the 2027 months.
   * Only then are the two doors offered: 60 seconds of free typed chat, or the
   * full 2027 set. */
  function chartPayload(birth, partner) {
    const body = {
      // Which page drew it (the same short token the checkout beacon sends).
      page: "home",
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
    if (partner && partner.dob) {
      body.partner = {
        dob: partner.dob,
        calendar: partner.calendar || "solar",
        leap: !!partner.leap,
        birth_time: partner.birth_time || "",
        gender: partner.gender || "unspecified",
        name: partner.name || "",
        birth_place: partner.birth_place || ""
      };
    }
    return body;
  }

  async function showOwnChart(birth, partner, msg, done, nearHero) {
    const release = typeof done === "function" ? done : function () {};
    chartAsked = true;
    if (msg) {
      msg.className = "form-msg";
      msg.textContent = partner ? "Drawing both charts…" : "Drawing your four pillars…";
    }
    try {
      const response = await fetch("/api/chart-preview", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify(chartPayload(birth, partner))
      });
      const data = await response.json().catch(() => ({}));
      if (!response.ok) throw new Error(data.detail || "Could not draw that chart — check the date and try again.");
      lastBirth = birth;
      lastPartner = partner || null;
      /* The answer to the hero form opens right under its button, not 19,000px
       * down in the chart section — placed before render() so the card is drawn
       * where the visitor already is and jumpToResult scrolls only a short way.
       * The chart form below passes no flag: restoreResultHome() has already
       * put the box back under its own form for that submit. */
      if (nearHero) placeResultBesideHero();
      render(data);
      if (msg) {
        msg.className = "form-msg";
        msg.textContent = "Your chart is ready — your four pillars, day master and 2027 months are just below.";
      }
    } catch (error) {
      chartAsked = false;
      if (msg) {
        msg.className = "form-msg bad";
        msg.textContent = (error && error.message) || "Could not draw that chart — please try again.";
      }
    }
    release();
  }

  /* One sample chart, drawn when the page opens, so the first screen a visitor
   * scrolls past is never an empty result box. The same 1992-05-18 London
   * chart the hero card and the showcase read. It carries sample: true, so the
   * server does not count it on the funnel and does not spend the visitor's
   * chart rate limit; the banner says whose chart it is not. */
  const SAMPLE_BIRTH = {
    calendar: "solar", year: 1992, month: 5, day: 18, leap: false,
    time_known: false, hour: null, minute: 0, gender: "unspecified",
    tz_offset: 1, concern: "new_year", birth_place: "London"
  };
  let chartAsked = false;
  let sampleData = null;

  /* The phone bar carries the price, so it waits until the first screen is gone.
   * A cold visitor meets the free chart first; someone who has read that far and
   * kept scrolling is the one the price is for. Once past the first screen it
   * stays — except while the reading card's own top $4.99 door block (the
   * button, the free chat and the three lines under them, the "Next: Gumroad
   * asks…" line included) sits where the bar would be: on a short phone
   * (375x667, 360x640, 412x732) the bar lay across that block's last line, the
   * same door twice. While the block is in the bar's band the bar stands down;
   * it rises again as soon as the block has scrolled away. On a 390x844 phone
   * the block ends above the bar, so nothing changes there. */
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
  let barPassed = false;
  let barJumpUntil = 0;
  /* landingY: the scroll position the page is about to land on (a smooth jump
   * in flight), so the bar does not rise mid-flight only to stand down again
   * on arrival. Omitted: measure where the page is now. */
  function settleBuybar(landingY) {
    const bar = $(".mobile-buybar");
    if (!bar) return;
    /* 2027-01-02 UX funnel P1: the $4.99 phone bar waits for the visitor's own
       free chart. Before a chart is drawn (body.mb-ready, set by
       setBuyBarChartState when the solo or pair chart is ready) the first
       screen sells nothing but the free chart — the bar never rises. Once the
       chart is ready it is allowed up and follows the scroll, standing down
       while the card's own door block is in view (single door per screen). */
    const chartReady = document.body.classList.contains("mb-ready");
    barPassed = chartReady && (barPassed || window.scrollY > Math.max(window.innerHeight * 0.75, 420));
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
    bar.classList.toggle("mb-shown", barPassed && !doorInView);
    if (barPassed) document.body.classList.add("mb-on");
  }
  function setupBuyBar() {
    const bar = $(".mobile-buybar");
    if (!bar) return;
    const follow = () => {
      if (performance.now() < barJumpUntil) return;
      settleBuybar();
    };
    window.addEventListener("scroll", follow, { passive: true });
    window.addEventListener("resize", follow, { passive: true });
    settleBuybar();
  }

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

  async function preloadSample() {
    if (chartAsked || !$("#chartResult") || !$("#chartForm")) return;
    try {
      const data = await fetchSample();
      if (chartAsked) return;         // their own chart won the race
      render(data, { sample: true });
    } catch (error) {
      /* A sample is a nicety. The form above works without it. */
    }
  }

  /* One tap from the first screen: the hero sample card's own 1992-05-18 London
   * chart is drawn into the result with sample: true (never counted on the
   * funnel, never spending the visitor's rate limit) and the page scrolls to
   * it. Their own date replaces it the moment they submit one; the banner
   * carries the way back to the date field.
   *
   * The button sits on the first screen, so the sample opens beside the hero
   * the same way the hero's own chart does (placeResultBesideHero): the box
   * used to stay ~19,000px down in the chart section and the tap threw the
   * visitor out of the form to the middle of the page. The sample banner's
   * "Enter your own birth date ↑" then returns to the date field right above. */
  async function openSample() {
    if (!$("#chartResult")) return;
    try {
      const data = await fetchSample();
      try { if (window.ksTrackOnce) window.ksTrackOnce("sample_chart_open"); } catch (e) { /* a lost count is fine */ }
      placeResultBesideHero();
      render(data, { sample: true });
      jumpToResult();
    } catch (error) {
      /* A sample is a nicety. The form above works without it. */
    }
  }

  function setupSampleTry() {
    document.addEventListener("click", (event) => {
      const node = event.target;
      if (!node || !node.closest || !node.closest("[data-try-sample]")) return;
      event.preventDefault();
      openSample();
    });
    const own = $("#sampleOwn");
    if (own) {
      own.addEventListener("click", (event) => {
        const dob = $("#hookDob");
        if (!dob) return;
        event.preventDefault();
        const y = window.scrollY + dob.getBoundingClientRect().top - 84;
        try { window.scrollTo({ top: Math.max(0, y), behavior: "smooth" }); } catch (e) { /* older browser */ }
        try { dob.focus({ preventScroll: true }); } catch (e) { /* a nicety */ }
      });
    }
    /* 2027-01-02 UX funnel P2: the sample's own way forward — "Now see yours →"
       brings the phone back to the date field and opens the one-tap sheet. */
    const nowSee = $("#sampleNowSee");
    if (nowSee) {
      nowSee.addEventListener("click", (event) => {
        event.preventDefault();
        const dob = $("#hookDob");
        if (dob) {
          const y = window.scrollY + dob.getBoundingClientRect().top - 84;
          try { window.scrollTo({ top: Math.max(0, y), behavior: "smooth" }); } catch (e) { /* older browser */ }
        }
        window.setTimeout(() => { openHookDateSheet(); }, 350);
      });
    }
  }

  /* The free room, entered on purpose: the reader cards, the hero's ghost
   * "Start a 60-Second Free Chat" button and the phone bar's Free 60s all come
   * here, with the date the visitor already typed. */
  function openRoomFrom(birth, partner) {
    if (!birth) return;
    remember(birth);
    chartAsked = true;
    countFreeChat();
    window.location.href = freeChatHref(birth, partner || null);
  }

  /* The chart answer, scrolled to the top of the result rather than wherever
   * the browser's "nearest" lands: the visitor has just pressed a button on the
   * first screen and expects to see the answer, not a piece of it. */
  function jumpToResult() {
    const result = $("#chartResult");
    if (!result) return;
    result.classList.add("show");
    try {
      let y = result.getBoundingClientRect().top + window.scrollY - 10;
      /* On a short phone the card's top door block can end below the fold:
         nudge the landing down by the overflow (capped at 140px) so the whole
         block — the button, the free chat and the "Next: Gumroad…" line — is
         on the first screen. On 390x844 and wider it already fits. */
      const door = visibleTopDoor();
      if (door) {
        const over = (door.getBoundingClientRect().bottom + window.scrollY) - y - (window.innerHeight - 8);
        if (over > 0) y += Math.min(over, 140);
      }
      window.scrollTo({ top: Math.max(0, y), behavior: "smooth" });
      /* The bar is decided at the landing, not mid-flight. */
      if (door && door.offsetParent) {
        settleBuybar(Math.max(0, y));
        barJumpUntil = performance.now() + 650;
        window.setTimeout(() => { barJumpUntil = 0; settleBuybar(); }, 700);
      }
    } catch (e) {
      result.scrollIntoView({ block: "start" });
    }
  }

  /* ---------- the hero's answer opens beside the hero ----------
   * On the home page the one #chartResult box sits ~19,000px down inside the
   * chart section, so a date submitted on the first screen was answered with
   * a jump to the middle of the page, far from the form just pressed. When
   * the hero form answers, the same box (same id, same card, same script
   * bindings — the node itself) is moved up right under the gold button, just
   * after #hookMsg, and jumpToResult scrolls a short way to it. The chart form
   * further down still owns the box: its own submit puts it back under itself
   * before drawing. The sample drawn on load is untouched: it stays where the
   * page always kept it until a hero answer moves the box. */
  const resultHome = { parent: null, next: null };

  function rememberResultHome() {
    const result = $("#chartResult");
    if (!result || resultHome.parent) return;
    resultHome.parent = result.parentNode;
    resultHome.next = result.nextSibling;
  }

  function placeResultBesideHero() {
    const result = $("#chartResult");
    const msg = $("#hookMsg");
    if (!result || !msg || !resultHome.parent) return;
    if (result.previousSibling !== msg) {
      msg.parentNode.insertBefore(result, msg.nextSibling);
    }
    result.classList.add("cr-near-hero");
    /* A chart — the sample or the visitor's own — is open beside the hero now.
     * The two sample prompts under it stand down (styles.css): the static
     * 1992-05-18 sample card would sit under a 5,000px sample or under the
     * visitor's own reading, and the Try-a-sample button would swap their
     * own reading for the sample. The proof link to the $4.99 sample stays. */
    const form = $("#hookForm");
    if (form) form.classList.add("hook-chart-open");
  }

  function restoreResultHome() {
    const result = $("#chartResult");
    if (result) result.classList.remove("cr-near-hero");
    const form = $("#hookForm");
    if (form) form.classList.remove("hook-chart-open");
    if (result && resultHome.parent && result.parentNode !== resultHome.parent) {
      resultHome.parent.insertBefore(result, resultHome.next);
    }
  }

  /* The quiet doors to the free minute — the hero's ghost button and the phone
   * bar's Free 60s. With a date already typed (on the first screen, or in the
   * calculator below) each one opens the free chat with that chart; with no date
   * yet the plain #chart anchor stays the door to the form. */
  function openFreeFromPage(event) {
    event.preventDefault();
    const hookIso = isoFromDateText(($("#hookDob") || {}).value || "");
    if (hookIso && dateParts(hookIso)) {
      const birth = hookBirthState(hookIso);
      const pairDob = hookForPair() ? hookPartnerIso() : "";
      openRoomFrom(birth, pairDob && dateParts(pairDob) ? hookPartnerState(pairDob) : null);
      return;
    }
    const chartIso = isoFromDateText(($("#birthDate") || {}).value || "");
    if (chartIso && dateParts(chartIso)) {
      openRoomFrom(formState(), partnerFormState());
      return;
    }
    // No date yet: the door answers with the date prompt, never with silence.
    askForDate("Pick your birth date to open your free 60-second chat.");
  }

  function setupHeroFreeChat() {
    const door = $("#heroFreeChat");
    if (door) door.addEventListener("click", openFreeFromPage);
    const barFree = $("#mbFree");
    if (barFree) barFree.addEventListener("click", openFreeFromPage);
    /* The sample banner's free chat: a sample is not the visitor's chart, so
       the reading card and its top door stay hidden — this one asks for the
       date first (or opens the room with the date already typed). */
    const sampleFree = $("#sampleFreeChat");
    if (sampleFree) sampleFree.addEventListener("click", openFreeFromPage);
  }

  /* "See what $4.99 actually gets you": the three sample panels are all in the
   * HTML (a crawler reads every one); one tab at a time is on screen. Arrow
   * keys move between the tabs, and each panel uses the plain hidden attribute. */
  function setupSampleTabs() {
    const tabs = Array.from(document.querySelectorAll(".sc-tab[role='tab']"));
    if (!tabs.length) return;
    const panels = tabs.map((tab) => document.getElementById(tab.getAttribute("aria-controls")));
    function choose(tab, focus) {
      tabs.forEach((other, index) => {
        const on = other === tab;
        other.setAttribute("aria-selected", String(on));
        other.setAttribute("tabindex", on ? "0" : "-1");
        if (panels[index]) panels[index].hidden = !on;
      });
      if (focus) { try { tab.focus(); } catch (e) { /* a nicety */ } }
    }
    tabs.forEach((tab, index) => {
      tab.addEventListener("click", () => choose(tab));
      tab.addEventListener("keydown", (event) => {
        let next = null;
        if (event.key === "ArrowRight" || event.key === "ArrowDown") next = (index + 1) % tabs.length;
        else if (event.key === "ArrowLeft" || event.key === "ArrowUp") next = (index - 1 + tabs.length) % tabs.length;
        else if (event.key === "Home") next = 0;
        else if (event.key === "End") next = tabs.length - 1;
        if (next === null) return;
        event.preventDefault();
        choose(tabs[next], true);
      });
    });
    choose(tabs.find((tab) => tab.getAttribute("aria-selected") === "true") || tabs[0]);
  }

  buildTimezones();
  setupChips();
  setupCalendar();
  setupPartner();
  setupHook();
  setupDemoBirthCarry();  setupReel();
  setupReaders();
  setupDateField();
  setupBuyBar();
  restore();
  setupHeroFreeChat();
  setupReadingTools();
  setupSampleTabs();
  setupSampleTry();
  rememberResultHome();
  $("#chartForm").addEventListener("submit", submit);
  preloadSample();
})();
