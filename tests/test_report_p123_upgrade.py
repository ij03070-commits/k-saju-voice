"""P1 · P2 · P3 (2027-01-02): the 2027 calendar, the long four-block report, and the receipt.

The owner approved the competitor comparison's three upgrades in one go:
  P1 — all twelve 2027 months (dates, solar term, pillar, ten god, Go/Watch/Hold, Do /
       Go easy on) with a deterministic 0–100 energy index, an .ics download and a clean
       print / save-as-PDF layout, in the report page, the mail, the .md and the .ics;
  P2 — 3,200–4,300 words in the four scan blocks (In short / From your chart / In daily
       life / Try this), two parallel model batches, and three follow-up questions;
  P3 — the Calculation Receipt: Ipchun to the minute, the twelve month terms, true solar
       time, Korean lunar date, engine version, the energy rule and a deterministic code —
       plus the ten-second card and the pinpoint (No-Vague) prompt rules.

No OpenAI call is made here: the model side is held to what the prompt says and to the
pure functions that merge, salvage and render its output.
"""

from __future__ import annotations

import asyncio
import json
import re
import uuid
from datetime import datetime, timezone
from pathlib import Path

import pytest

import notify
import places
import prompts
import realtime
import report_calendar as rc
import saju
import talisman

ROOT = Path(__file__).resolve().parent.parent


def chart_of(payload):
    return saju.build_chart(saju.BirthInput.from_dict(payload))


def seoul_payload(**extra):
    base = {
        "calendar": "solar", "year": 1992, "month": 5, "day": 18,
        "time_known": True, "hour": 14, "minute": 30, "gender": "female",
        "tz_offset": 9, "concern": "career", "name": "Mina",
        "place": "Seoul", "place_name": "Seoul", "place_country": "South Korea",
        "place_tz": "Asia/Seoul", "longitude": 126.9997,
    }
    base.update(extra)
    return base


# ---------------------------------------------------------------------------
# P1 — the twelve months
# ---------------------------------------------------------------------------

def test_the_calendar_has_all_twelve_months_with_dates_terms_pillars_verdicts_and_lines():
    chart = talisman.sample_chart()
    cal = rc.build(chart)
    months = cal["months"]
    assert len(months) == 12
    assert [m["index"] for m in months] == list(range(1, 13))
    assert months[0]["starts"] == "2027-02-04" and months[0]["jeol"] == "立春"
    assert months[-1]["ends"] == "2028-02-04"
    animals = [m["animal"] for m in months]
    assert animals == ["Tiger", "Rabbit", "Dragon", "Snake", "Horse", "Goat",
                       "Monkey", "Rooster", "Dog", "Pig", "Rat", "Ox"]
    for m in months:
        assert m["ends"] > m["starts"]
        assert re.fullmatch(r"2027-\d\d-\d\d|2028-\d\d-\d\d", m["starts"])
        assert m["jeol"] and m["jeol_english"]
        assert re.fullmatch(r"[甲乙丙丁戊己庚辛壬癸][子丑寅卯辰巳午未申酉戌亥]", m["hanja"])
        assert m["ten_god"] and m["ten_god_ko"]
        assert isinstance(m["energy"], int) and 0 <= m["energy"] <= 100
        assert m["verdict"] in ("go", "watch", "hold")
        assert m["verdict_label"] == rc.VERDICT_LABEL[m["verdict"]]
        assert len(m["do"].split()) >= 6 and len(m["easy_on"].split()) >= 5
        assert "—" in m["span"] or "–" in m["span"]
    # 2027's own year pillar and Ipchun to the minute are carried on the calendar.
    assert cal["year_hanja"] == "丁未"
    assert cal["ipchun"]["date"] == "2027-02-04"
    assert cal["ipchun"]["time"] == "10:46"
    assert cal["ipchun"]["label"] == "4 Feb 2027, 10:46 KST"
    # Three distinct turning dates, Ipchun first.
    turns = cal["turning_points"]
    assert len(turns) == 3 and len({t["date"] for t in turns}) == 3
    assert turns[0]["kind"] == "ipchun" and turns[0]["date"] == "2027-02-04"
    # The year's verdict is the mean of its months, and the conclusion names it.
    mean = round(sum(m["energy"] for m in months) / 12)
    assert cal["year_score"] == mean
    assert cal["year_verdict"] == rc.month_verdict(mean, [])
    assert cal["year_verdict_label"] in cal["conclusion"]
    assert f"{mean}/100" in cal["conclusion"]
    assert cal["first_move"]["element"] in saju.ELEMENTS
    assert "90 days" in cal["first_move"]["line"]


def test_the_calendar_is_deterministic_for_the_same_chart():
    chart = chart_of(seoul_payload())
    first = rc.build(chart)
    second = rc.build(chart_of(seoul_payload()))
    assert json.dumps(first, sort_keys=True) == json.dumps(second, sort_keys=True)


def test_the_verdict_guards_hold_across_charts():
    """A clash/harm/punishment month is never Go; a combination/trine month is never Hold."""
    payloads = [seoul_payload()]
    for year in (1968, 1973, 1981, 1990, 2000, 2005):
        for month in (2, 6, 10):
            payloads.append({"calendar": "solar", "year": year, "month": month, "day": 15,
                             "time_known": False, "gender": "male", "tz_offset": 9,
                             "concern": "general"})
    seen = set()
    for payload in payloads:
        cal = rc.build(chart_of(payload))
        for m in cal["months"]:
            seen.add(m["verdict"])
            kinds = m["relations"]
            if any(k in ("clash", "punishment", "harm") for k in kinds):
                assert m["verdict"] != "go", (payload, m["animal"], kinds)
            if any(k in ("six-combination", "trine") for k in kinds):
                assert m["verdict"] != "hold", (payload, m["animal"], kinds)
        for turn in cal["turning_points"]:
            assert turn["date"]


def test_the_verdict_guard_is_written_into_the_rule_text():
    assert "never Go" in rc.ENERGY_RULE_EN and "never Hold" in rc.ENERGY_RULE_EN
    assert "Go ≥ 66" in rc.ENERGY_RULE_EN and "Hold ≤ 44" in rc.ENERGY_RULE_EN


def test_complete_report_embeds_the_calendar_and_three_followups():
    chart = chart_of(seoul_payload())
    report = prompts.fallback_report(chart, "Seeker: will the move happen?")
    assert len(report["calendar"]["months"]) == 12
    assert len(report["followups"]) == 3
    assert all(len(q) > 20 for q in report["followups"])
    # The follow-ups lean on dated windows from the calendar itself.
    joined = " ".join(report["followups"])
    assert report["calendar"]["best"]["animal"] in joined
    assert report["calendar"]["best"]["span"] in joined


def test_the_free_report_never_carries_the_paid_calendar():
    chart = chart_of(seoul_payload())
    free = prompts.complete_report({}, chart, "", parts=("reading",))
    assert "calendar" not in free
    assert all(section["part"] == "reading" for section in free["sections"])


# ---------------------------------------------------------------------------
# P1 — the report page, .md, mail and .ics as a buyer sees them
# ---------------------------------------------------------------------------

def _open_paid_room(client, app_module, birth_payload, monkeypatch, *, sections=None,
                    followups=None, lang=""):
    monkeypatch.setattr(app_module.realtime, "configured", lambda: True)

    async def fake_create(instructions, max_seconds=300, voice=None, modalities=None,
                          create_response=False):
        return {"client_secret": "ek_test_p123", "expires_at": 0, "model": "gpt-realtime-2.1",
                "voice": voice or "marin", "ttl_seconds": max_seconds + 180,
                "endpoint": "client_secrets"}
    monkeypatch.setattr(app_module.realtime, "create_client_secret", fake_create)

    async def fake_report(chart, transcript, reader=None):
        data = {"headline": "quiet metal", "summary": "A chart of quiet metal",
                "sections": sections if sections is not None else
                [{"heading": "Your Four Pillars", "body": "MODEL-PILLARS"}],
                "generated_by": "model"}
        if followups is not None:
            data["followups"] = followups
        if lang:
            data["lang"] = lang
        return data
    monkeypatch.setattr(app_module.realtime, "generate_report", fake_report)

    session = app_module.store.create_session(kind="paid", email="p123@example.com",
                                              order_id="sale_p123_" + uuid.uuid4().hex[:8])
    started = client.post("/api/consult/start",
                          json={"token": session["token"], "name": "Mina", "birth": birth_payload})
    assert started.status_code == 200
    return started.json()["session_id"]


GOOD_BLOCKS = (
    "In short: You are hard to lie to, and it has cost you friends.\n\n"
    "From your chart: 辛 sits on the day pillar; 卯 meets your 亥 day branch as a trine.\n\n"
    "In daily life: The desk is tidy and the group chat is not — you notice the flaw first.\n\n"
    "Try this: Send the message on 9 March, inside the 癸卯 window (6 March – 5 April)."
)


def _paid_report(client, app_module, birth_payload, monkeypatch, **kwargs):
    session_id = _open_paid_room(client, app_module, birth_payload, monkeypatch, **kwargs)
    finished = client.post("/api/consult/finish", json={
        "session_id": session_id,
        "turns": [{"role": "seeker", "text": "I keep hitting the same wall at work."}],
        "duration_sec": 240})
    assert finished.status_code == 200, finished.text
    return finished.json()["report_id"]


def test_the_paid_report_page_shows_the_ten_second_card_calendar_followups_and_receipt(
        client, app_module, monkeypatch, birth_payload):
    report_id = _paid_report(client, app_module, birth_payload, monkeypatch,
                             sections=[{"heading": "Who You Are at the Core", "body": GOOD_BLOCKS}])
    page = client.get(f"/report/{report_id}").text

    # The ten-second card sits above the calendar, the follow-ups and the receipt.
    assert 'id="ten-seconds"' in page
    assert "Your 2027 in ten seconds" in page
    assert page.index('id="ten-seconds"') < page.index('id="months-2027"')
    assert "Your 2027 in ten seconds" in page and "Do this first" in page
    # the widest month may itself open on Ipchun (then the next opening is named instead)
    assert ("Widest opening" in page or "Next opening" in page) and "Pace this" in page
    assert "Year turns" in page and "2027.02.04" in page
    assert "10:46" in page

    # The twelve-month calendar: twelve bars, twelve rows, verdict badges, Do / Go easy on.
    assert page.count('class="mcal-col v-') == 12
    assert page.count('role="row"') >= 13          # header + 12 months
    assert page.count('class="mcal-tr tr-') == 12
    for label in ('vbadge v-go', 'vbadge v-watch', 'vbadge v-hold'):
        assert label in page
    for word in ("Go easy on", "Energy", "Month stem", "Dates", "Do", "Verdict"):
        assert word in page
    assert "Go ≥ 66" in page and "Hold ≤ 44" in page
    # The deterministic energy rule is shown in the open.
    assert "six-combination +22" in page
    # P1 downloads: .ics and print-to-PDF controls are real.
    assert f'href="/report/{report_id}.ics"' in page
    assert "window.print()" in page
    assert "Add to calendar (.ics)" in page

    # The model's four labelled blocks are split into scan blocks with their labels.
    assert 'class="scan-label">In short</div>' in page
    assert 'class="scan-label">From your chart</div>' in page
    assert 'class="scan-label">In daily life</div>' in page
    assert 'class="scan-label">Try this</div>' in page
    assert "1. You are hard to lie to" not in page   # the label is separate, not glued on

    # Three follow-up questions and the hand-off to the live five minutes + talisman.
    assert 'id="followups"' in page
    assert page.count('class="rfu-n"') == 3
    assert "Ask these in five more minutes" in page
    assert 'href="#talisman"' in page

    # P3 calculation receipt at the foot of the report.
    assert 'id="receipt"' in page and "Calculation Receipt" in page
    assert "4 Feb 2027, 10:46 KST" in page
    for month_term in ("Tiger 2027-02-04 10:46 KST", "Goat 2027-07-07 16:37 KST",
                       "Rat 2027-12-07 17:37 KST"):
        assert month_term in page
    assert "ksaju-engine-1.0.0" in page
    assert "KASI" in page
    assert "Korean lunar" in page
    assert "true solar time" in page.lower() or "True solar time" in page
    assert "KS27-" in page

    # The 404 dossier.css is gone: the report page links a stylesheet that exists.
    assert "/static/dossier.css" in page
    assert (ROOT / "static" / "dossier.css").is_file()
    assert ".mcal-chart" in (ROOT / "static" / "dossier.css").read_text(encoding="utf-8")
    assert "@media print" in (ROOT / "static" / "dossier.css").read_text(encoding="utf-8")


def test_the_free_report_never_shows_the_paid_calendar_or_ics(client, app_module, monkeypatch,
                                                             birth_payload):
    monkeypatch.setattr(app_module.realtime, "configured", lambda: True)

    async def fake_create(instructions, max_seconds=300, voice=None, modalities=None,
                          create_response=False):
        return {"client_secret": "ek_test_free_p123", "expires_at": 0, "model": "gpt-realtime-2.1",
                "voice": voice or "marin", "ttl_seconds": max_seconds + 180,
                "endpoint": "client_secrets"}
    monkeypatch.setattr(app_module.realtime, "create_client_secret", fake_create)

    async def fake_report(chart, transcript, reader=None):
        return {"headline": "quiet metal", "summary": "A chart of quiet metal",
                "sections": [{"heading": "Your Four Pillars", "body": "PAID-ONLY"}],
                "generated_by": "model"}
    monkeypatch.setattr(app_module.realtime, "generate_report", fake_report)

    token = client.get("/demo-room?mode=chat&dob=1990-05-14", follow_redirects=False
                       ).headers["location"].split("token=")[1].split("&")[0]
    started = client.post("/api/consult/start",
                          json={"token": token, "name": "Mina", "birth": birth_payload}).json()
    finished = client.post("/api/consult/finish", json={
        "session_id": started["session_id"],
        "turns": [{"role": "seeker", "text": "What about my love life?"}],
        "duration_sec": 55})
    report_id = finished.json()["report_id"]
    page = client.get(f"/report/{report_id}").text
    assert 'id="ten-seconds"' not in page
    assert 'id="months-2027"' not in page
    assert 'id="receipt"' not in page
    assert ".ics" not in page
    assert client.get(f"/report/{report_id}.ics").status_code == 404
    markdown = client.get(f"/report/{report_id}.md").text
    assert "Month by Month" not in markdown and "Calculation Receipt" not in markdown
    assert "2027-07-07" not in markdown


def _parse_ics(body: str) -> dict:
    """A strict-enough RFC 5545 reader for tests: CRLF, folding, BEGIN/END, properties."""
    assert body.endswith("\r\n")
    assert "\n" not in body.replace("\r\n", "")
    raw_lines = body.split("\r\n")[:-1]
    for line in raw_lines:
        assert len(line.encode("utf-8")) <= 75, line
    # unfold
    lines: list[str] = []
    for line in raw_lines:
        if line.startswith(" ") or line.startswith("\t"):
            lines[-1] += line[1:]
        else:
            lines.append(line)
    assert lines[0] == "BEGIN:VCALENDAR" and lines[-1] == "END:VCALENDAR"
    depth = 0
    events: list[dict] = []
    stack: list[dict] = []
    for line in lines:
        if line.startswith("BEGIN:"):
            comp = line.split(":", 1)[1]
            depth += 1
            node = {"_type": comp, "_props": [], "_children": []}
            if stack:
                stack[-1]["_children"].append(node)
            stack.append(node)
        elif line.startswith("END:"):
            comp = line.split(":", 1)[1]
            assert stack and stack[-1]["_type"] == comp, (comp, stack[-1]["_type"] if stack else None)
            node = stack.pop()
            depth -= 1
            if node["_type"] == "VEVENT":
                events.append(node)
        else:
            assert ":" in line, line
            stack[-1]["_props"].append(line)
    assert depth == 0
    cal = stack
    return {"lines": lines, "events": events, "components": lines}


def test_the_ics_download_is_a_valid_deterministic_rfc5545_calendar(client, app_module,
                                                                    monkeypatch, birth_payload):
    report_id = _paid_report(client, app_module, birth_payload, monkeypatch)
    first = client.get(f"/report/{report_id}.ics")
    assert first.status_code == 200
    assert first.headers["content-type"].startswith("text/calendar")
    assert "attachment" in first.headers["content-disposition"]
    assert f"k-saju-2027-{report_id}.ics" in first.headers["content-disposition"]
    second = client.get(f"/report/{report_id}.ics")
    assert first.text == second.text               # same report → the same file

    parsed = _parse_ics(first.text)
    events = parsed["events"]
    assert len(events) == 13                      # Ipchun + twelve month starts
    lines = parsed["lines"]
    assert "VERSION:2.0" in lines
    assert "PRODID:-//K-Saju//2027 Month Calendar//EN" in lines
    assert "CALSCALE:GREGORIAN" in lines
    assert "X-WR-TIMEZONE:Asia/Seoul" in lines
    assert any(line == "TZID:Asia/Seoul" for line in lines)
    assert any(line.startswith("DTSTAMP:") and re.fullmatch(r"DTSTAMP:\d{8}T\d{6}Z",
                                                           line) for line in lines)
    ipchun = events[0]
    props = "\n".join(ipchun["_props"])
    assert "DTSTART;TZID=Asia/Seoul:20270204T104600" in props
    assert "SUMMARY:2027 丁未 year turns at Ipchun" in props
    assert "2027" in props and "Ipchun" in props
    uids = []
    for index, event in enumerate(events[1:], start=1):
        props = event["_props"]
        joined = "\n".join(props)
        uid = next(p for p in props if p.startswith("UID:"))
        uids.append(uid)
        assert report_id in uid and f"m{index:02d}" in uid
        assert any(p.startswith("DTSTART;VALUE=DATE:2027") or
                   p.startswith("DTSTART;VALUE=DATE:2028") for p in props)
        assert any(p.startswith("DTEND;VALUE=DATE:") for p in props)
        assert "SUMMARY:2027 " in joined and " opens — " in joined
        assert any(word in joined for word in ("Go ", "Watch ", "Hold "))
        assert "DESCRIPTION:" in joined and "Do:" in joined and "Go easy on:" in joined
        assert "CATEGORIES:" in joined
    assert len(uids) == len(set(uids)) == 12
    # The month starts are the engine's dates, in order: 4 Feb ... 6 Jan, and the
    # calendar finishes by 4 Feb 2028 with the Ox event's DTEND.
    all_lines = "\n".join(lines)
    for date_value in ("20270204", "20270306", "20270405", "20270707", "20271207", "20280106"):
        assert f"DTSTART;VALUE=DATE:{date_value}" in all_lines
    assert "DTEND;VALUE=DATE:20280107" in all_lines
    # Escaped commas/colons in text properties, no bare newlines inside a property.
    assert "\\," in all_lines


def test_the_ics_refuses_unknown_and_free_reports(client):
    assert client.get("/report/rep_does_not_exist.ics").status_code == 404


def test_the_markdown_download_carries_the_same_calendar_followups_and_receipt(
        client, app_module, monkeypatch, birth_payload):
    report_id = _paid_report(client, app_module, birth_payload, monkeypatch)
    body = client.get(f"/report/{report_id}.md").text
    assert "## Your 2027 in Ten Seconds" in body
    assert "### 2027, Month by Month — Go · Watch · Hold" in body
    assert "| Month | Dates | Solar term | Month pillar | Ten god | Energy | Verdict | Do | Go easy on |" in body
    table_rows = [line for line in body.splitlines() if line.startswith("| ") and "/100 |" in line]
    assert len(table_rows) == 12
    for row in table_rows:
        assert any(verdict in row for verdict in ("| Go |", "| Watch |", "| Hold |"))
    assert "## Three Questions to Bring to Your Next Five Minutes" in body
    assert "## Calculation Receipt (계산 영수증)" in body
    assert "KS27-" in body and "4 Feb 2027, 10:46 KST" in body
    assert "ksaju-engine-1.0.0" in body
    assert ".ics" in body


def test_the_report_mail_carries_the_card_calendar_followups_and_receipt(birth_payload):
    chart = chart_of(seoul_payload(**{k: birth_payload[k] for k in ("year", "month", "day")
                                       if k in birth_payload}))
    report = prompts.fallback_report(chart, "Seeker: Will I move jobs this year?")
    made = talisman.build_talisman(chart, site="example.test")
    subject, text, html = notify.report_email(chart, report, "https://example.test/report/rep_p123",
                                              "K-Saju", talisman=made)
    assert "YOUR 2027 IN TEN SECONDS" in text
    assert report["calendar"]["conclusion"] in text
    assert "2027, MONTH BY MONTH - GO / WATCH / HOLD" in text
    assert "https://example.test/report/rep_p123.ics" in text
    assert "THREE QUESTIONS TO BRING TO YOUR NEXT FIVE MINUTES" in text
    assert "CALCULATION RECEIPT (계산 영수증)" in text
    assert "4 Feb 2027, 10:46 KST" in text
    assert "ksaju-engine-1.0.0" in text
    # every month row is in the text mail
    for m in report["calendar"]["months"]:
        assert f"| {m['animal']} |" in text
    # and in the HTML mail: bars, badges, receipt, scan labels
    assert "YOUR 2027 IN TEN SECONDS" in html.replace("Your 2027 in ten seconds", "YOUR 2027 IN TEN SECONDS") or "Your 2027 in ten seconds" in html
    assert "height:" in html and any(c in html for c in ("background:#3f8f5f",
                                                          "background:#c9a86a", "background:#a05a4c"))
    assert "Go easy on" in html.upper() or "GO EASY ON" in html
    assert "CALCULATION RECEIPT (계산 영수증)" in html
    assert "Report code" not in html
    # the mail still carries the three parts, the charm and the warm close
    assert "PART 1 OF 3" in text and "PART 2 OF 3" in text and "PART 3 OF 3" in text
    assert made["line"] in text and notify.CONSOLATION in text


def test_the_mail_renders_the_four_scan_labels_when_the_model_uses_them(birth_payload):
    chart = chart_of(birth_payload)
    report = prompts.fallback_report(chart, "")
    for section in report["sections"]:
        if section["heading"] == "Who You Are at the Core":
            section["body"] = GOOD_BLOCKS
    _subject, text, html = notify.report_email(chart, report, "https://example.test/report/rep_scan",
                                               "K-Saju")
    assert ">In short</div>" in html
    assert ">From your chart</div>" in html and ">Try this</div>" in html
    assert "In short:" in text


# ---------------------------------------------------------------------------
# P2 — the long four-block report prompt, batching and follow-ups
# ---------------------------------------------------------------------------

def test_the_report_prompt_asks_for_the_long_four_block_pinpoint_report():
    system = " ".join(prompts.build_report_system().split())
    # length and structure
    assert "3,200 to 4,300 words" in system
    assert "290–350 words" in system
    for label in ("In short", "From your chart", "In daily life", "Try this"):
        assert label in system
    for localised in ("한 줄 요약", "차트 근거", "일상에서", "이번에 해볼 것", "En breve", "Desde tu carta"):
        assert localised in system
    # No-Vague pinpoint rule, with the banned phrases and the bad/good pair
    assert "# Pinpoint, not horoscope — the No-Vague rule" in system
    for vague in ('"big changes are coming"', '"stay open"', '"balance is key"', '"good things await"'):
        assert vague in system
    for element in ("the window", "the arena", "the signal", "the evidence"):
        assert element in system
    assert "Bad: \"Big changes are coming" in system and "Good: \"6 March – 5 April" in system
    assert "Never dodge the direction" in system
    assert "followups" in system and '"lang"' in system
    # The user turn repeats the pinpoint rule and the four blocks too.
    user = " ".join(prompts.build_report_prompt(chart_of(seoul_payload()), "Seeker: hello").split())
    assert "Pinpoint, not horoscope" in user
    assert '"big changes are coming"' in user
    assert "Every judgment section carries the four labelled blocks" in user
    assert "3,200–4,300 words in total" in user


def test_the_batches_cover_every_section_once_with_the_head_in_the_first():
    chart = chart_of(seoul_payload())
    first, second = prompts.REPORT_BATCHES
    assert first["head"] is True and second["head"] is False
    all_keys = list(first["keys"]) + list(second["keys"])
    assert len(all_keys) == len(set(all_keys))
    skeleton = [spec["key"] for spec in prompts._skeleton(chart)]
    assert set(all_keys) == set(skeleton), (all_keys, skeleton)
    heads_first = [item["heading"] for item in prompts.report_batch_headings(chart, first["keys"])]
    heads_second = [item["heading"] for item in prompts.report_batch_headings(chart, second["keys"])]
    assert heads_first[0] == "What You Brought to the Five Minutes"
    assert "The Months to Breathe and the Months to Pace" in heads_second
    assert heads_second[-1] == "A Warm Letter for You"
    assert not set(heads_first) & set(heads_second)
    note_first = prompts.batch_scope_note(chart, first["keys"], head=True)
    note_second = prompts.batch_scope_note(chart, second["keys"], head=False)
    assert "2027 New Year" not in note_first and "2027 New Year (丁未年)" in note_second
    assert '"headline", "summary", "lang" and "followups"' in note_first
    assert 'Return only {"sections": [...]}' in note_second
    # The new-year concern adds no "Your Question" heading anywhere.
    new_year = prompts.report_batch_headings(chart_of(seoul_payload(concern="new_year")),
                                             prompts.REPORT_BATCHES[1]["keys"])
    assert not any(item["heading"].startswith("Your Question") for item in new_year)
    # A two-person reading rides its compatibility section in the first batch, after elements.
    heads = [item["heading"] for item in prompts.report_batch_headings(
        chart, first["keys"], partner_chart=chart_of({**seoul_payload(), "year": 1990, "month": 5, "day": 5}))]
    assert heads.index("Your Five Elements") < heads.index(prompts.COMPATIBILITY_HEADING)
    assert heads.index(prompts.COMPATIBILITY_HEADING) < heads.index(
        "The Stems Hidden in Your Branches (지장간)")
    # build_report_prompt with a focus appends the scope block.
    focused = prompts.build_report_prompt(chart, "Seeker: hello", focus=first["keys"], head=True)
    assert "This call writes only these sections" in focused
    assert "Who You Are at the Core" in focused


def test_scan_blocks_parses_colon_dash_newline_bold_and_translations():
    body = GOOD_BLOCKS
    blocks = prompts.scan_blocks(body)
    assert [b["key"] for b in blocks] == ["short", "chart", "life", "try"]
    assert blocks[0]["label"] == "In short" and blocks[0]["text"].startswith("You are hard to lie to")
    assert blocks[3]["text"].startswith("Send the message on 9 March")
    # em dash separator, label on its own line, bold markdown tolerated
    variants = [
        "In short — Verdict one.\n\nFrom your chart — 辛 on 酉.\n\nIn daily life — The desk.\n\nTry this — Send it.",
        "In short:\nVerdict one.\n\nFrom your chart:\n辛 on 酉.\n\nIn daily life:\nThe desk.\n\nTry this:\nSend it.",
        "**In short:** Verdict one.\n\n**From your chart:** 辛 on 酉.\n\n**In daily life:** The desk.\n\n**Try this:** Send it.",
    ]
    for variant in variants:
        parsed = prompts.scan_blocks(variant)
        assert [b["key"] for b in parsed] == ["short", "chart", "life", "try"], variant
    korean = ("한 줄 요약: 길게 말하지 않는다.\n\n차트 근거: 辛 일간.\n\n일상에서: 책상은 깔끔하다.\n\n이번에 해볼 것: 3월 9일에 보낸다.")
    parsed = prompts.scan_blocks(korean)
    assert [b["key"] for b in parsed] == ["short", "chart", "life", "try"]
    assert parsed[0]["label"] == "한 줄 요약"
    spanish = "En breve: Verdad.\n\nDesde tu carta: 丁.\n\nEn la vida diaria: Casa.\n\nPrueba esto: Hazlo."
    assert [b["key"] for b in prompts.scan_blocks(spanish)] == ["short", "chart", "life", "try"]
    # an ordinary prose body is left as one unlabelled paragraph per blank line
    plain = prompts.scan_blocks("First paragraph.\n\nSecond paragraph.")
    assert [b["key"] for b in plain] == ["", ""]
    assert prompts.has_scan_blocks(GOOD_BLOCKS) and not prompts.has_scan_blocks("Just prose.")
    # a paragraph that merely starts with the words (no colon/dash/newline) stays prose
    prose = prompts.scan_blocks("In short the year asks for rest, and the chart says why.")
    assert prose[0]["key"] == ""


def test_complete_report_keeps_usable_model_followups_and_replaces_unusable_ones():
    chart = chart_of(seoul_payload())
    model = {"headline": "H", "summary": "S", "lang": "English",
             "followups": ["What should I prepare before the Goat month opens?",
                           "In the Rat month, what do I put down first?"],
             "sections": [{"heading": "Who You Are at the Core", "body": GOOD_BLOCKS}]}
    report = prompts.complete_report(model, chart, "")
    assert report["lang"] == "en"
    assert report["followups"][0].startswith("What should I prepare")
    assert len(report["followups"]) == 2
    core = next(section for section in report["sections"] if section["key"] == "core")
    assert core["body"] == GOOD_BLOCKS                   # scan blocks survive untouched
    # one usable question is not enough — the chart's own three fill in
    thin = dict(model, followups=["Only one question here?"])
    filled = prompts.complete_report(thin, chart, "")
    assert len(filled["followups"]) == 3
    assert filled["followups"][0].startswith("The ")


def test_report_word_count_counts_prose_and_the_long_target_is_reachable():
    chart = chart_of(seoul_payload())
    words = ("word " * 70).strip()                   # four blocks ≈ 280 words per section
    four_blocks = (f"In short: {words}\n\nFrom your chart: {words}\n\n"
                   f"In daily life: {words}\n\nTry this: {words}")
    sections = []
    for spec in prompts.REPORT_SECTIONS:
        if spec["key"] in ("talked", "thread", "practice", "letter"):
            sections.append({"heading": spec["heading"], "body": " ".join(["word"] * 120)})
        else:
            heading = spec["heading"] or "Your Question — Career & purpose"
            sections.append({"heading": heading, "body": four_blocks})
    report = prompts.complete_report({"headline": "Verdict " * 10,
                                      "summary": " ".join(["word"] * 80),
                                      "sections": sections}, chart, "Seeker: hi")
    count = prompts.report_word_count(report)
    assert 3200 <= count <= 4500, count
    # and the fallback set is a floor, never empty
    fallback = prompts.fallback_report(chart, "")
    assert prompts.report_word_count(fallback) > 1500


def test_report_payload_salvage_reads_complete_sections_from_a_cut_off_reply():
    cut = ('{"headline": "A quiet verdict", "summary": "Two sentences.", "lang": "en", '
           '"followups": ["Q one is here?", "Q two is here?"], "sections": ['
           '{"heading": "Who You Are at the Core", "body": "In short: Sharp.\\n\\nFrom your chart: 辛 on 酉."}, '
           '{"heading": "Your Five Elements", "body": "In short: Wood rules.\\n\\nFrom your chart: 甲 on 寅."}, '
           '{"heading": "The Stars Your Chart Carries (신살)", "body": "This one is cut')
    parsed = realtime._parse_report_payload(cut)
    assert parsed["headline"] == "A quiet verdict"
    assert parsed["lang"] == "en"
    assert len(parsed["sections"]) == 2
    assert parsed["sections"][0]["heading"] == "Who You Are at the Core"
    assert parsed["followups"] == ["Q one is here?", "Q two is here?"]
    # completely unusable text returns None, and valid JSON passes straight through
    assert realtime._parse_report_payload("not json at all") is None
    good = realtime._parse_report_payload(json.dumps({"headline": "x", "sections": []}))
    assert good["headline"] == "x"


def test_generate_report_runs_two_batches_in_parallel_and_merges_them(monkeypatch):
    chart = chart_of(seoul_payload())
    calls = []

    async def fake_call(client, *, system, prompt, max_tokens):
        calls.append(prompt)
        if 'Also return "headline"' in prompt:
            assert '"headline", "summary", "lang" and "followups"' in prompt
            return {"headline": "Head A", "summary": "Summary A", "lang": "en",
                    "followups": ["A?", "B?", "C?"],
                    "sections": [{"heading": "Your Four Pillars", "body": "In short: A."},
                                 {"heading": "Who You Are at the Core", "body": "In short: B."}]}
        assert 'Return only {"sections": [...]}' in prompt
        return {"sections": [{"heading": "2027 New Year (丁未年)", "body": "In short: C."},
                             {"heading": "A Warm Letter for You", "body": "Letter."}]}

    monkeypatch.setattr(realtime, "configured", lambda: True)
    monkeypatch.setattr(realtime, "_report_call", fake_call)
    merged = asyncio.run(realtime.generate_report(chart, "Seeker: hello"))
    assert len(calls) == 2
    assert merged["headline"] == "Head A" and merged["summary"] == "Summary A"
    assert merged["lang"] == "en" and merged["followups"] == ["A?", "B?", "C?"]
    assert [s["heading"] for s in merged["sections"]] == [
        "Your Four Pillars", "Who You Are at the Core", "2027 New Year (丁未年)", "A Warm Letter for You"]
    assert merged["generated_by"] == "model"


def test_generate_report_retries_a_failed_batch_and_fills_the_rest_from_the_chart(monkeypatch):
    chart = chart_of(seoul_payload())
    calls = {"first": 0, "second": 0}

    async def fake_call(client, *, system, prompt, max_tokens):
        if 'Also return "headline"' in prompt:
            calls["first"] += 1
            return {"headline": "Head A", "summary": "Summary A", "lang": "en",
                    "sections": [{"heading": "Your Four Pillars", "body": "In short: A."},
                                 {"heading": "Who You Are at the Core", "body": "In short: B."}]}
        calls["second"] += 1
        return None

    monkeypatch.setattr(realtime, "configured", lambda: True)
    monkeypatch.setattr(realtime, "_report_call", fake_call)
    merged = asyncio.run(realtime.generate_report(chart, "Seeker: hello"))
    assert calls == {"first": 1, "second": 2}       # batch 2 tried twice
    report = prompts.complete_report(merged, chart, "Seeker: hello")
    sources = {s["key"]: s["source"] for s in report["sections"]}
    assert sources["pillars"] == "model" and sources["core"] == "model"
    assert sources["year"] == "chart" and sources["letter"] == "chart"
    assert report["parts"] and report["calendar"]["months"]

    # both batches dead → None, so the chart-only fallback set is used
    async def all_dead(client, *, system, prompt, max_tokens):
        return None
    monkeypatch.setattr(realtime, "_report_call", all_dead)
    assert asyncio.run(realtime.generate_report(chart, "Seeker: hello")) is None


def test_report_call_uses_the_bigger_ceiling_and_json_mode(monkeypatch):
    captured = {}

    class Resp:
        status_code = 200
        text = ""

        def json(self):
            return {"choices": [{"message": {"content": json.dumps(
                {"headline": "H", "sections": [{"heading": "Your Four Pillars", "body": "B"}]})}}]}

    class Client:
        async def post(self, url, headers=None, json=None):
            captured.update(json)
            return Resp()

    monkeypatch.setattr(realtime, "_headers", lambda: {"Authorization": "Bearer test"})
    data = asyncio.run(realtime._report_call(Client(), system="sys", prompt="usr", max_tokens=5200))
    assert data["headline"] == "H" and data["sections"][0]["heading"] == "Your Four Pillars"
    assert captured["model"].startswith("gpt-4.1")
    assert captured["max_tokens"] == 5200
    assert captured["response_format"] == {"type": "json_object"}
    assert captured["messages"][0] == {"role": "system", "content": "sys"}
    assert "5800" in Path(realtime.__file__).read_text(encoding="utf-8")
    assert "150" in Path(realtime.__file__).read_text(encoding="utf-8")


# ---------------------------------------------------------------------------
# P3 — the Calculation Receipt and the multilingual labels
# ---------------------------------------------------------------------------

def test_the_receipt_opens_every_calculation_input():
    chart = chart_of(seoul_payload())
    cal = rc.build(chart)
    receipt = rc.receipt(chart, "rep_receipt01", cal)
    assert receipt["report_id"] == "rep_receipt01"
    assert re.fullmatch(r"KS27-[0-9A-F]{8}", receipt["id"])
    assert receipt["ipchun"] == "4 Feb 2027, 10:46 KST"
    assert "2027 丁未" in receipt["year_pillar"]
    assert receipt["engine"] == "K-Saju saju engine ksaju-engine-1.0.0 · rules 2027.01"
    assert "KASI" in receipt["terms_source"]
    terms = receipt["month_terms"]
    assert len(terms) == 12
    assert terms[0] == "Tiger 2027-02-04 10:46 KST"
    assert terms[5] == "Goat 2027-07-07 16:37 KST"
    assert terms[-1] == "Ox 2028-01-06 04:54 KST"
    assert "Year 壬申 (Ren Shen)" in receipt["pillars"] and "Hour" in receipt["pillars"]
    assert "甲 Jia (Yang Wood)" in receipt["day_master"] and "Start of Summer" in receipt["day_master"]
    assert "Korean lunar" in receipt["lunar"] and "1992-05-18" in receipt["lunar"]
    tst = receipt["true_solar_time"]
    assert "Seoul" in tst and "126.9997" in tst or "127.0°E" in tst
    assert "Equation of time" in tst and "true solar time" in tst and "min" in tst
    assert "six-combination +22" in receipt["energy_rule"]
    assert "Same birth details" in receipt["determinism"]
    assert "not medical, legal, financial" in receipt["ai_line"]
    # deterministic: same chart + report → same code; a different report changes the code
    assert rc.receipt(chart_of(seoul_payload()), "rep_receipt01", cal)["id"] == receipt["id"]
    assert rc.receipt(chart, "rep_receipt02", cal)["id"] != receipt["id"]
    assert rc.receipt_id(chart, "") != rc.receipt_id(chart_of(seoul_payload(day=19)), "")


def test_the_receipt_says_plainly_when_there_was_no_birthplace_or_hour():
    chart = chart_of({"calendar": "solar", "year": 1990, "month": 5, "day": 5,
                      "time_known": False, "gender": "female", "tz_offset": 9, "concern": "love"})
    receipt = rc.receipt(chart, "rep_noplace", rc.build(chart))
    assert "No birthplace given" in receipt["true_solar_time"]
    assert "true solar time not applied" in receipt["true_solar_time"]
    assert "three pillars" in receipt["pillars"] and "never guessed" in receipt["pillars"]
    assert "Korean lunar" in receipt["lunar"]


def test_ui_labels_korean_and_fallback_to_english():
    ko = rc.ui_labels("ko")
    assert ko["ten_sec"].startswith("10초 결론")
    assert ko["receipt_title"] == "계산 영수증 (Calculation Receipt)"
    assert rc.ui_labels("es")["col_do"] == "Haz"
    assert rc.ui_labels("ja")["ten_sec"] == "10秒でわかる2027年"
    unknown = rc.ui_labels("tlh")                      # Klingon falls back to English, key by key
    assert unknown["ten_sec"] == rc.ui_labels("en")["ten_sec"]
    assert unknown["col_dates"] == "Dates"
    assert rc.normalize_lang("English") == "en" and rc.normalize_lang("KO") == "ko"
    assert rc.normalize_lang("zh-Hant") == "zh-hant" and rc.normalize_lang("") == ""
    hangul_report = {"sections": [{"body": "너는 단단한 사람이다. " * 20}]}
    assert rc.detect_lang(hangul_report) == "ko"
    assert rc.detect_lang({"lang": "spanish", "sections": [{"body": "Eres fuerte. " * 20}]}) == "es"
    assert rc.detect_lang({"sections": [{"body": "You are steady. " * 20}]}) == "en"


def test_an_older_paid_report_without_a_calendar_gets_it_lazily(client, app_module,
                                                                  monkeypatch, birth_payload):
    """Reports saved before 2027-01-02 have no calendar, lang or followups in the JSON."""
    session_id = _open_paid_room(client, app_module, birth_payload, monkeypatch)
    session = app_module.store.get(session_id)
    chart = saju.build_chart(saju.BirthInput.from_dict(birth_payload))
    legacy = prompts.complete_report(
        {"headline": "old report", "summary": "old summary",
         "sections": [{"heading": "Your Four Pillars", "body": "OLD-BODY"}]},
        chart, "Seeker: hi")
    # strip everything the 2027-01-02 upgrade added — the old stored shape
    for key in ("calendar", "followups", "lang"):
        legacy.pop(key, None)
    report_id = app_module.store.save_report(session_id, legacy)
    page = client.get(f"/report/{report_id}").text
    assert "OLD-BODY" in page
    assert 'id="ten-seconds"' in page and 'id="months-2027"' in page
    assert page.count('class="mcal-col v-') == 12
    assert page.count('class="rfu-n"') == 3
    assert 'id="receipt"' in page
    ics = client.get(f"/report/{report_id}.ics")
    assert ics.status_code == 200 and ics.text.count("BEGIN:VEVENT") == 13
    markdown = client.get(f"/report/{report_id}.md").text
    assert "Calculation Receipt" in markdown and "Month by Month" in markdown


def test_a_korean_language_report_renders_korean_labels_on_the_page(client, app_module,
                                                                     monkeypatch, birth_payload):
    report_id = _paid_report(client, app_module, birth_payload, monkeypatch, lang="ko")
    page = client.get(f"/report/{report_id}").text
    assert "10초 결론" in page
    assert "계산 영수증 (Calculation Receipt)" in page
    assert "캘린더에 추가 (.ics)" in page
    # the receipt's data lines stay exact even in a Korean shell
    assert "4 Feb 2027, 10:46 KST" in page
    assert "Tiger 2027-02-04 10:46 KST" in page
