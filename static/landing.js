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
    const query = params.toString();
    return query ? `/demo?${query}` : "/demo";
  }

  function selectReader(card, save) {
    if (!card) return;
    document.querySelectorAll(".reader-card").forEach((other) => {
      const mine = other === card;
      other.classList.toggle("selected", mine);
      const choose = other.querySelector(".reader-choose");
      if (choose) {
        choose.setAttribute("aria-pressed", String(mine));
        choose.textContent = mine ? "Selected ✓" : "Select";
      }
    });
    const id = card.dataset.reader;
    if (save) { try { localStorage.setItem(READER_KEY, id); } catch (e) { /* private mode */ } }
    const name = $("#rsName");
    const detail = $("#rsDetail");
    const demo = $("#rsDemo");
    const heroDemo = $("#heroDemo");
    if (name) name.textContent = card.dataset.name || id;
    if (detail) detail.textContent = `K-Saju · ${card.dataset.title || ""} · voice ${card.dataset.voice || ""}`;
    const offerReader = $("#offerReader");
    if (offerReader) offerReader.textContent = card.dataset.name || id;
    const offerDemo = $("#offerDemo");
    if (offerDemo) {
      offerDemo.href = `/demo?reader=${encodeURIComponent(id)}`;
      offerDemo.textContent = `Hear ${card.dataset.name || id} free for 1 minute first`;
    }
    const chartReaderName = $("#chartReaderName");
    if (chartReaderName) chartReaderName.textContent = card.dataset.name || id;
    const chartReaderPhoto = $("#chartReaderPhoto");
    if (chartReaderPhoto) {
      chartReaderPhoto.src = `/static/readers/${encodeURIComponent(id)}.png`;
      chartReaderPhoto.alt = `${card.dataset.name || id}, K-Saju AI reader`;
    }
    if (demo) demo.href = `/demo?reader=${encodeURIComponent(id)}`;
    if (heroDemo) heroDemo.href = `/demo?reader=${encodeURIComponent(id)}`;
    const chartDemo = $("#demoLink");
    if (chartDemo) chartDemo.href = demoHref(selectedConcern());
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

  function setupChips() {
    // Each chip group (data-gender, data-concern) is single-choice.
    document.querySelectorAll(".chip-row[role='group']").forEach((row) => {
      const chips = Array.from(row.querySelectorAll(".chip"));
      chips.forEach((chip) => {
        chip.addEventListener("click", () => {
          chips.forEach((c) => c.setAttribute("aria-pressed", String(c === chip)));
        });
      });
    });
  }

  function selectedGender() {
    const active = document.querySelector(".chip[data-gender][aria-pressed='true']");
    return active ? active.dataset.gender : "unspecified";
  }

  function selectedConcern() {
    const active = document.querySelector(".chip[data-concern][aria-pressed='true']");
    return active ? active.dataset.concern : "general";
  }

  function setupCalendar() {
    const calendar = $("#calendar");
    const hint = $("#leapHint");
    const label = $("#dateLabel");
    const sync = () => {
      const lunar = calendar.value === "lunar";
      hint.hidden = !lunar;
      label.textContent = lunar ? "Lunar date of birth" : "Date of birth";
    };
    calendar.addEventListener("change", sync);
    sync();

    const time = $("#birthTime");
    $("#timeKnown").addEventListener("change", (event) => {
      time.disabled = event.target.checked;
    });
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

  function formState() {
    const parts = dateParts(isoFromDateText($("#birthDate").value));
    if (!parts) return null;
    const { year, month, day } = parts;
    const timeKnown = !$("#timeKnown").checked;
    const timeValue = $("#birthTime").value || "12:00";
    const [hour, minute] = timeValue.split(":").map(Number);
    return {
      calendar: $("#calendar").value,
      year, month, day,
      leap: $("#leap").checked && $("#calendar").value === "lunar",
      time_known: timeKnown,
      hour: timeKnown ? hour : null,
      minute: timeKnown ? minute : 0,
      gender: selectedGender(),
      tz_offset: Number($("#tz").value || 9),
      concern: selectedConcern()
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
    if (saved.name) $("#name").value = saved.name;
    if (saved.time) $("#birthTime").value = saved.time;
    if (saved.calendar) $("#calendar").value = saved.calendar;
    if (saved.tz !== undefined) $("#tz").value = String(saved.tz);
    if (saved.leap) $("#leap").checked = true;
    if (saved.timeKnown === false) { $("#timeKnown").checked = true; $("#birthTime").disabled = true; }
    if (saved.gender) {
      document.querySelectorAll(".chip[data-gender]").forEach((c) =>
        c.setAttribute("aria-pressed", String(c.dataset.gender === saved.gender)));
    }
    if (saved.concern) {
      document.querySelectorAll(".chip[data-concern]").forEach((c) =>
        c.setAttribute("aria-pressed", String(c.dataset.concern === saved.concern)));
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
      name: ($("#name") && $("#name").value.trim()) || ""
    };
    try { localStorage.setItem("ksaju.birth", JSON.stringify(payload)); } catch (e) { /* private mode */ }
  }

  const ELEMENT_CLASS = { Wood: "elem-wood", Fire: "elem-fire", Earth: "elem-earth", Metal: "elem-metal", Water: "elem-water" };

  function pillarCard(label, pillar) {
    const card = document.createElement("div");
    card.className = "pillar-card";
    card.innerHTML = `
      <div class="lbl">${label}</div>
      <div class="ch">${pillar.hanja}</div>
      <div class="ro">${pillar.roman}</div>
      <div class="ro ro-el">${pillar.element}</div>`;
    return card;
  }

  function render(data) {
    const chart = data.chart;
    const grid = $("#chartPillars");
    grid.innerHTML = "";
    const labels = { year: "Year", month: "Month", day: "Day", hour: "Hour" };
    ["year", "month", "day", "hour"].forEach((key) => {
      if (chart.pillars[key]) {
        const card = pillarCard(labels[key], chart.pillars[key]);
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
    $("#chartDayMaster").innerHTML =
      `Day master: <b>${dm.hanja} ${dm.roman}</b> — ${dm.yin_yang} ${dm.element}. ` +
      `Strongest element: <b>${chart.dominant_element}</b> · season: <b>${chart.season}</b>.`;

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

    const demoLink = $("#demoLink");
    if (demoLink) demoLink.href = demoHref(concern);

    const elements = $("#chartElements");
    elements.innerHTML = "";
    Object.keys(chart.elements).forEach((name) => {
      const count = chart.elements[name];
      const percent = chart.element_percent[name];
      const row = document.createElement("div");
      row.className = "elem-row";
      row.innerHTML = `<span>${name}</span>
        <span class="elem-bar"><i class="${ELEMENT_CLASS[name]}" style="width:${Math.max(percent, 2)}%"></i></span>
        <span class="elem-val">${count} · ${percent}%</span>`;
      elements.appendChild(row);
    });

    const notes = [];
    if (chart.unknown_time) notes.push("Birth time unknown — the hour pillar is left out.");
    if (chart.missing_elements.length) notes.push("Missing element(s): " + chart.missing_elements.join(", ") + ".");
    if (chart.boundary_note) notes.push(chart.boundary_note);
    const lunar = chart.lunar_date
      ? ` · Korean lunar ${chart.lunar_date.year}-${String(chart.lunar_date.month).padStart(2, "0")}-${String(chart.lunar_date.day).padStart(2, "0")}${chart.lunar_date.leap ? " (leap)" : ""}`
      : "";
    notes.push(`Solar ${chart.solar_date}${lunar} · ${chart.input.tz_label}`);
    $("#chartNote").textContent = notes.join(" ");

    $("#chartResult").classList.add("show");
    $("#chartResult").scrollIntoView({ behavior: "smooth", block: "nearest" });
  }

  async function submit(event) {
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
    button.disabled = true;
    msg.className = "form-msg";
    msg.textContent = "Calculating your K-Saju…";
    try {
      const response = await fetch("/api/chart-preview", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ birth })
      });
      const data = await response.json();
      if (!response.ok) throw new Error(data.detail || "Could not calculate the chart.");
      remember(birth);
      msg.className = "form-msg good";
      msg.textContent = "Chart calculated — free.";
      render(data);
    } catch (error) {
      msg.className = "form-msg bad";
      msg.textContent = error.message;
    } finally {
      button.disabled = false;
    }
  }

  buildTimezones();
  setupChips();
  setupCalendar();
  setupReaders();
  setupDateField();
  restore();
  $("#chartForm").addEventListener("submit", submit);
})();
