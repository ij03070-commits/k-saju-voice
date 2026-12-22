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
    const digits = text.replace(/\D/g, "");
    if (digits.length === 8) {
      return `${digits.slice(0, 4)}-${digits.slice(4, 6)}-${digits.slice(6, 8)}`;
    }
    const parts = /^(\d{4})[-./ ](\d{1,2})[-./ ](\d{1,2})$/.exec(text);
    if (parts) {
      return `${parts[1]}-${parts[2].padStart(2, "0")}-${parts[3].padStart(2, "0")}`;
    }
    return "";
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

  function prefillCheckRoom() {
    const msg = $("#hookMsg");
    const field = $("#hookDob");
    const iso = isoFromDateText(field ? field.value : "");
    const parts = iso ? dateParts(iso) : null;
    if (!parts) {
      if (msg) {
        msg.className = "form-msg bad";
        msg.textContent = "Enter your date of birth as YYYY-MM-DD — e.g. 1988-05-14.";
      }
      if (field) { try { field.focus(); } catch (e) { /* focus is a nicety */ } }
      return null;
    }
    if (parts.year < 1900 || parts.year > 2050) {
      if (msg) {
        msg.className = "form-msg bad";
        msg.textContent = "Please use a birth year between 1900 and 2050.";
      }
      return null;
    }
    field.value = iso;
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

  function setupHook() {
    const form = $("#hookForm");
    if (!form) return;
    const field = $("#hookDob");
    const native = $("#hookDobNative");
    const hookTimeEl = $("#hookBirthTime");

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
      syncHookPairChrome(true);
    }

    if (field) {
      field.addEventListener("input", () => {
        const cleaned = field.value.replace(/[^\d./ -]/g, "").slice(0, 10);
        if (cleaned !== field.value) field.value = cleaned;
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
      native.addEventListener("change", () => { if (native.value) field.value = native.value; });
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
                   function () { if (cta) cta.disabled = false; });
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
        const dob = $("#hookDob");
        const msg = $("#hookMsg");
        if (msg) {
          msg.className = "form-msg";
          msg.textContent = "Enter your date of birth — your free 60-second chat opens right after.";
        }
        if (dob && window.scrollTo) {
          // The date field is the landmark: it lands 84px under the top edge, so
          // the field, the button and this line all sit on one phone screen and
          // above the sticky price bar at the bottom (centring the tall form
          // clipped the field; centring the field put the line under the bar).
          const y = window.scrollY + dob.getBoundingClientRect().top - 84;
          try { window.scrollTo({ top: Math.max(0, y), behavior: "smooth" }); } catch (e) { /* older browser */ }
        }
        if (dob) { try { dob.focus({ preventScroll: true }); } catch (e) { /* a nicety */ } }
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
      title.innerHTML = `Your 2027 <span class="hanja-inline">부적</span> (Day Master: ` +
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
  function renderCompatLock(seal, months) {
    const badge = $("#compatLockBadge");
    const body = $("#compatSealBody");
    const note = $("#compatSealNote");
    if (badge) {
      if (seal && seal.badge) { badge.textContent = seal.badge; badge.hidden = false; }
      else badge.hidden = true;
    }
    if (body) {
      if (seal && seal.body) { body.textContent = seal.body; body.hidden = false; }
      else { body.textContent = ""; body.hidden = true; }
    }
    if (note) {
      if (seal && seal.note) { note.textContent = seal.note; note.hidden = false; }
      else { note.textContent = ""; note.hidden = true; }
    }
    const named = !!(months && (months.best || months.hardest));
    const title = $("#compatLockMonthsTitle");
    const text = $("#compatLockMonthsText");
    if (title) title.textContent = named ? "The exact 2027 months" : "Each chart's 2027 months";
    if (text) {
      text.textContent = named
        ? "— which one presses on both charts, which one opens a door for both"
        : "— read side by side, month by month, each chart on its own weather";
    }
  }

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

  /* The short reading the visitor meets first (reading_card.build_reading on
   * the server): the archetype, the verdict on their Day Master, three quick
   * hits, one line worth a screenshot, the year in a sentence and the two
   * calculated 2027 moves with a do and a don't. Drawn only for the visitor's
   * own solo chart — never for the sample, never for a pair. */
  function drawReading(reading) {
    const box = $("#chartReading");
    if (!box || !reading) return;
    const set = (id, text) => { const n = $(id); if (n) n.textContent = text || ""; };
    set("#crEyebrow", reading.eyebrow || "Your reading · the short version");
    set("#crBadge", reading.badge || "");
    set("#crArchetype", reading.archetype || "");
    set("#crTag", reading.archetype_tag || "");
    set("#crVerdict", reading.verdict || "");
    const hits = $("#crHits");
    if (hits) {
      hits.innerHTML = "";
      (reading.hits || []).forEach((hit) => {
        if (!hit || !hit.text) return;
        const item = document.createElement("div");
        item.className = "cr-hit";
        const label = document.createElement("b");
        label.textContent = hit.label || "";
        const text = document.createElement("p");
        text.textContent = hit.text;
        item.appendChild(label);
        item.appendChild(text);
        hits.appendChild(item);
      });
    }
    set("#crLineLabel", reading.one_liner_label || "");
    set("#crLine", reading.one_liner || "");
    const lineBox = $("#crLine");
    if (lineBox) lineBox.hidden = !reading.one_liner;
    const lineLabel = $("#crLineLabel");
    if (lineLabel) lineLabel.hidden = !reading.one_liner;
    const yearBox = $("#crYear");
    const year = reading.year || {};
    if (yearBox) {
      set("#crYearLabel", year.label || "");
      set("#crYearTake", year.take || "");
      yearBox.hidden = !(year.label && year.take);
    }
    const moves = $("#crMoves");
    const movesWrap = $("#crMovesWrap");
    set("#crMovesLabel", reading.moves_label || "");
    set("#crMovesNote", reading.moves_note || "");
    if (moves) {
      moves.innerHTML = "";
      (reading.moves || []).forEach((move) => {
        if (!move) return;
        const li = document.createElement("li");
        li.className = "cr-move cr-move-" + (move.tone === "go" ? "go" : "pace");
        const head = document.createElement("div");
        head.className = "cr-move-head";
        const tag = document.createElement("span");
        tag.className = "cr-move-tag";
        tag.textContent = move.tag || "";
        const when = document.createElement("span");
        when.className = "cr-move-when";
        when.textContent = move.when || "";
        head.appendChild(tag);
        head.appendChild(when);
        if (move.brings) {
          const brings = document.createElement("span");
          brings.className = "cr-move-brings";
          brings.textContent = "brings " + move.brings;
          head.appendChild(brings);
        }
        li.appendChild(head);
        const act = (cls, word, text) => {
          if (!text) return;
          const p = document.createElement("p");
          p.className = "cr-move-act " + cls;
          const b = document.createElement("b");
          b.textContent = word;
          p.appendChild(b);
          p.appendChild(document.createTextNode(" " + text));
          li.appendChild(p);
        };
        act("cr-do", "Do", move.do);
        act("cr-dont", "Don't", move.dont);
        moves.appendChild(li);
      });
    }
    if (movesWrap) movesWrap.hidden = !(reading.moves && reading.moves.length);
    box.hidden = false;
  }

  function render(data, options) {
    const sample = !!(options && options.sample);
    const chart = data.chart;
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

    /* The 2027 teaser: one calculated line about this chart, then the plan under
     * blur. It belongs to the visitor's own chart and to no one else's, so the
     * sample chart — and a pair, whose own card opens the result — never shows
     * it. A chart drawn here fills it from the same reply that drew the chart. */
    const teaser = data.teaser || null;
    const teaserBox = $("#chartTeaser");
    if (teaserBox) {
      const solo = !(data.compatibility && data.partner_chart);
      if (!sample && solo && teaser && teaser.headline) {
        $("#teaserHead").textContent = teaser.headline;
        const line = $("#teaserLine");
        if (line) {
          line.textContent = teaser.detail || "";
          line.hidden = !teaser.detail;
        }
        const bodies = {};
        (teaser.sections || []).forEach((section) => {
          if (section && section.key) bodies[section.key] = (section.lines || []).join(" ");
        });
        teaserBox.querySelectorAll("[data-teaser]").forEach((node) => {
          node.textContent = bodies[node.dataset.teaser] || "";
        });
        teaserBox.hidden = false;
      } else {
        teaserBox.hidden = true;
      }
    }

    const compat = data.compatibility;
    const partnerChart = data.partner_chart;
    /* A pair is one seal, not three: the pair card carries it, so the three-card
     * row below is not drawn for a couple (never the same promise twice). */
    const hooks = Array.isArray(data.lock_hooks) ? data.lock_hooks : [];
    const pairSeal = compat ? hooks.find((hook) => hook && hook.key === "pair") : null;
    if (compat && partnerChart) {
      /* Free: both charts and two lines of chemistry — what they came for.
       * Locked: the facts, the harmony figure and the 2027 windows, all of it in
       * the paid reading. A fact list printed here would answer the question the
       * five minutes sell. */
      $("#compatDay").textContent = compat.day_line || "";
      $("#compatOne").textContent = compat.one_line || "";
      drawPartnerChart(partnerChart);
      renderCompatLock(pairSeal, compat.months || {});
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
      if (!sample && !(compat && partnerChart) && data.reading && data.reading.verdict) {
        drawReading(data.reading);
      } else {
        readingBox.hidden = true;
      }
    }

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

    renderLuck(data.luck_pillars);

    /* A sample chart is drawn in place, never as the visitor's own: the banner
     * says so and the page does not jump down to a chart they did not ask for. */
    const banner = $("#sampleBanner");
    if (banner) banner.hidden = !sample;
    if (sample) {
      const kicker = $("#chartKicker");
      if (kicker) kicker.textContent = "A sample chart · four pillars";
      const result = $("#chartResult");
      if (result) result.classList.add("show");
      return;
    }

    jumpToResult();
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
      msg.className = "form-msg bad";
      msg.textContent = "Please enter your date of birth as YYYY-MM-DD — e.g. 1988-05-14.";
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

  async function showOwnChart(birth, partner, msg, done) {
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
   * scrolls past is never an empty result box. It carries sample: true, so the
   * server does not count it on the funnel and does not spend the visitor's
   * chart rate limit; the banner says whose chart it is not. */
  const SAMPLE_BIRTH = {
    calendar: "solar", year: 1994, month: 8, day: 21, leap: false,
    time_known: true, hour: 19, minute: 20, gender: "unspecified",
    tz_offset: 9, concern: "general"
  };
  let chartAsked = false;

  /* The phone bar carries the price, so it waits until the first screen is gone.
   * A cold visitor meets the free chart first; someone who has read that far and
   * kept scrolling is the one the price is for. Once shown, it stays. */
  function setupBuyBar() {
    const bar = $(".mobile-buybar");
    if (!bar) return;
    let shown = false;
    function check() {
      if (shown) return;
      const passed = window.scrollY > Math.max(window.innerHeight * 0.75, 420);
      if (!passed) return;
      shown = true;
      bar.classList.add("mb-shown");
      document.body.classList.add("mb-on");
    }
    window.addEventListener("scroll", check, { passive: true });
    check();
  }

  async function preloadSample() {
    if (chartAsked || !$("#chartResult") || !$("#chartForm")) return;
    try {
      const response = await fetch("/api/chart-preview", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ sample: true, birth: SAMPLE_BIRTH })
      });
      if (!response.ok || chartAsked) return;
      const data = await response.json();
      if (chartAsked) return;         // their own chart won the race
      render(data, { sample: true });
    } catch (error) {
      /* A sample is a nicety. The form above works without it. */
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
      const y = result.getBoundingClientRect().top + window.scrollY - 10;
      window.scrollTo({ top: Math.max(0, y), behavior: "smooth" });
    } catch (e) {
      result.scrollIntoView({ block: "start" });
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
    }
  }

  function setupHeroFreeChat() {
    const door = $("#heroFreeChat");
    if (door) door.addEventListener("click", openFreeFromPage);
    const barFree = $("#mbFree");
    if (barFree) barFree.addEventListener("click", openFreeFromPage);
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
  $("#chartForm").addEventListener("submit", submit);
  preloadSample();
})();
