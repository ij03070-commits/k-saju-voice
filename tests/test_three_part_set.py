"""The $4.99 set: three parts, actually delivered.

The promise on the landing page, on the end of the free minute and in the report is one
thing — a five-minute reading, a full saju summary report, and a personal 2027 부적, all
in one payment. These tests hold the two written parts to that promise where it counts:
the report that is generated, the page it is read on, the mail it is sent in and the file
it downloads as. They also hold the gate: the free minute's report is Part 1 only.
"""

from __future__ import annotations

import uuid

import pytest

import prompts
import talisman


PAID_SECTIONS = [spec["heading"] for spec in prompts.REPORT_SECTIONS
                 if spec["part"] == "saju" and spec.get("heading")]


def chart_of(birth_payload, **extra):
    import saju

    payload = {**birth_payload, **extra}
    return saju.build_chart(saju.BirthInput.from_dict(payload))


# ---------------------------------------------------------------------------
# The report itself
# ---------------------------------------------------------------------------

def test_the_fallback_report_is_the_whole_set(birth_payload):
    report = prompts.fallback_report(chart_of(birth_payload), "")
    assert [part["key"] for part in report["parts"]] == ["reading", "saju"]
    assert report["parts"][0]["label"] == "Part 1 of 3"
    assert report["parts"][1]["label"] == "Part 2 of 3"
    headings = [section["heading"] for section in report["sections"]]
    for heading in PAID_SECTIONS:
        assert heading in headings, heading
    # The letter is the last thing written, and it signs with the reader.
    assert report["sections"][-1]["heading"] == "A Warm Letter for You"
    assert "Haneul" in report["sections"][-1]["body"]
    assert all(section["body"].strip() for section in report["sections"])


def test_the_full_summary_carries_a_year_plan_with_dates(birth_payload):
    report = prompts.fallback_report(chart_of(birth_payload, concern="new_year"), "")
    body = {section["heading"]: section["body"] for section in report["sections"]}
    year = body["2027 New Year (丁未年)"]
    assert "4 February 2027, 10:46 KST" in year        # the Ipchun minute, not 1 January
    assert "first half" in year.lower() and "second half" in year.lower()
    months = body["The Months to Breathe and the Months to Pace"]
    assert "to" in months and "2027" in months
    assert "breathe" in months and "breath" in months


def test_a_short_call_still_gets_the_full_summary(birth_payload):
    """The model wrote two sections; the set still arrives complete."""
    thin = {"headline": "quiet metal", "summary": "A chart of quiet metal",
            "sections": [{"heading": "Your Four Pillars", "body": "Written by the model."}],
            "generated_by": "model"}
    report = prompts.complete_report(thin, chart_of(birth_payload, concern="career"), "Seeker: hello")
    sections = {section["heading"]: section for section in report["sections"]}
    assert sections["Your Four Pillars"]["body"] == "Written by the model."
    assert sections["Your Four Pillars"]["source"] == "model"
    for heading in PAID_SECTIONS:
        assert heading in sections or heading.startswith("Your Question")
    assert sections["Your Question — Career & purpose"]["source"] == "chart"
    assert all(sections[heading]["body"].strip() for heading in sections)


def test_the_year_concern_has_no_second_year_section(birth_payload):
    report = prompts.fallback_report(chart_of(birth_payload, concern="new_year"), "")
    headings = [section["heading"] for section in report["sections"]]
    assert not [heading for heading in headings if heading.startswith("Your Question")]
    assert "2027 New Year (丁未年)" in headings


def test_the_free_minute_gets_part_one_only(birth_payload):
    report = prompts.complete_report({}, chart_of(birth_payload), "", parts=("reading",))
    assert [part["key"] for part in report["parts"]] == ["reading"]
    assert {section["part"] for section in report["sections"]} == {"reading"}


def test_the_summary_never_sells_fear(birth_payload):
    """Kind saju holds in Part 2 too: no threat, no diagnosis, no promise."""
    chart = chart_of(birth_payload, concern="new_year")
    report = prompts.fallback_report(chart, "")
    joined = " ".join(section["body"] for section in report["sections"]).lower()
    for word in ("disaster", "accident", "death", "illness", "bad luck", "danger",
                 "guarantee", "will bring", "curse", "beware"):
        assert word not in joined, word
    months = next(section["body"] for section in report["sections"]
                  if section["heading"] == "The Months to Breathe and the Months to Pace")
    assert "not a warning" in months.lower()
    # The harder month is framed as rest, and the section ends on hope.
    assert "catch your breath" in months.lower() or "rest" in months.lower()
    assert "not be alone" in months.lower() or "comes towards you" in joined


def test_the_prompt_asks_for_the_three_part_set_and_its_warmth():
    system = " ".join(prompts.build_report_system().split())
    assert "Part 2 is the full saju summary" in system
    assert "When the transcript is thin" in system
    for heading in PAID_SECTIONS:
        assert heading in system, heading
    assert "kind saju" in system.lower()
    assert "never a warning" in system.lower()
    assert "End every section" in system
    user = prompts.build_report_prompt(chart_of({"calendar": "solar", "year": 1990, "month": 5,
                                                 "day": 5, "time_known": True, "hour": 14,
                                                 "minute": 30, "gender": "female",
                                                 "concern": "career"}), "")
    assert "month-window block" in user
    assert "Your Question — Career & purpose" in user


# ---------------------------------------------------------------------------
# The pages, as a buyer sees them
# ---------------------------------------------------------------------------

def _open_paid_room(client, app_module, birth_payload, monkeypatch, *, sections=None):
    monkeypatch.setattr(app_module.realtime, "configured", lambda: True)

    async def fake_create(instructions, max_seconds=300, voice=None, modalities=None, create_response=False):
        return {"client_secret": "ek_test_set", "expires_at": 0,
                "model": "gpt-realtime-2.1", "voice": voice or "marin",
                "ttl_seconds": max_seconds + 180, "endpoint": "client_secrets"}
    monkeypatch.setattr(app_module.realtime, "create_client_secret", fake_create)

    async def fake_report(chart, transcript, reader=None):
        return {"headline": "quiet metal", "summary": "A chart of quiet metal",
                "sections": sections if sections is not None else
                [{"heading": "Your Four Pillars", "body": "MODEL-PILLARS"}],
                "generated_by": "model"}
    monkeypatch.setattr(app_module.realtime, "generate_report", fake_report)

    session = app_module.store.create_session(kind="paid", email="set@example.com",
                                              order_id="sale_set_" + uuid.uuid4().hex[:8])
    started = client.post("/api/consult/start",
                          json={"token": session["token"], "name": "Mina", "birth": birth_payload})
    assert started.status_code == 200
    return started.json()["session_id"]


def test_the_paid_report_page_hands_over_three_parts(client, app_module, monkeypatch,
                                                     birth_payload):
    session_id = _open_paid_room(client, app_module, birth_payload, monkeypatch)
    finished = client.post("/api/consult/finish", json={
        "session_id": session_id,
        "turns": [{"role": "seeker", "text": "I keep hitting the same wall at work."}],
        "duration_sec": 240,
    })
    assert finished.status_code == 200
    page = client.get(finished.json()["url"]).text

    # The strip on the report screen names all three.
    assert 'class="set-strip"' in page
    assert "Full Saju Summary" in page and "Your 2027 talisman (bujeok)" in page
    # Part 1: the conversation, written down.
    assert "Part 1 of 3" in page and "What We Talked About" in page
    assert "I keep hitting the same wall at work" in page
    # Part 2: the whole chart, every promised section, even the model skipped them.
    assert "Part 2 of 3" in page
    for heading in PAID_SECTIONS:
        assert heading in page, heading
    assert page.count("MODEL-PILLARS") == 1                 # the model's own words kept
    assert "The Months to Breathe and the Months to Pace" in page
    # Part 3: the charm itself, unlocked.
    assert "Part 3 of 3" in page
    assert 'id="talisman"' in page and "data-talisman-save" in page
    stored = app_module.store.get(session_id)
    made = talisman.build_talisman(stored["chart"], site="example.test")
    payload = page.split('id="talismanJson">', 1)[1].split("</script>", 1)[0]
    import json as _json
    assert _json.loads(payload)["line"] == made["line"]


def test_the_free_report_never_carries_the_paid_summary(client, app_module, monkeypatch,
                                                        birth_payload):
    """A demo report keeps Part 1 and the chart, and none of Part 2's writing."""
    monkeypatch.setattr(app_module.realtime, "configured", lambda: True)

    async def fake_create(instructions, max_seconds=300, voice=None, modalities=None, create_response=False):
        return {"client_secret": "ek_test_free", "expires_at": 0,
                "model": "gpt-realtime-2.1", "voice": voice or "marin",
                "ttl_seconds": max_seconds + 180, "endpoint": "client_secrets"}
    monkeypatch.setattr(app_module.realtime, "create_client_secret", fake_create)

    async def fake_report(chart, transcript, reader=None):
        return {"headline": "quiet metal", "summary": "A chart of quiet metal",
                "sections": [{"heading": "Your Four Pillars", "body": "SECRET-PAID-TEXT"},
                             {"heading": "Your Five Elements", "body": "SECRET-PAID-TEXT"}],
                "generated_by": "model"}
    monkeypatch.setattr(app_module.realtime, "generate_report", fake_report)

    token = client.get("/demo-room?mode=chat&dob=1990-05-14", follow_redirects=False).headers["location"].split("token=")[1].split("&")[0]
    started = client.post("/api/consult/start",
                          json={"token": token, "name": "Mina", "birth": birth_payload}).json()
    finished = client.post("/api/consult/finish", json={
        "session_id": started["session_id"],
        "turns": [{"role": "seeker", "text": "What about my love life?"}],
        "duration_sec": 55,
    })
    assert finished.status_code == 200
    page = client.get(finished.json()["url"]).text
    assert "Part 1 of 3" in page and "What We Talked About" in page
    assert "What about my love life" in page
    assert "SECRET-PAID-TEXT" not in page                  # the gate is on the server
    assert "Part 2 of 3 · with the five minutes" in page    # the promise, not the text
    assert "Part 3 of 3" in page
    assert "Your 2027 talisman is waiting" in page


# ---------------------------------------------------------------------------
# The mail and the file
# ---------------------------------------------------------------------------

def test_the_report_mail_carries_all_three_parts(birth_payload):
    import notify

    chart = chart_of(birth_payload, concern="career")
    report = prompts.fallback_report(chart, "Seeker: Will I move jobs this year?")
    made = talisman.build_talisman(chart, site="example.test")
    subject, text, html = notify.report_email(chart, report, "https://example.test/report/rep_1",
                                              "K-Saju", talisman=made)
    assert "PART 1 OF 3" in text and "PART 2 OF 3" in text and "PART 3 OF 3" in text
    assert "WHAT WE TALKED ABOUT" in text
    assert "YOUR FIVE ELEMENTS" in text
    assert "THE MONTHS TO BREATHE AND THE MONTHS TO PACE" in text
    assert "YOUR PERSONAL 2027 KOREAN TALISMAN (BUJEOK)" in text
    # The charm is delivered, not merely mentioned: the month and its line are in the mail.
    assert made["breath"] in text and made["line"] in text
    assert "https://example.test/report/rep_1#talisman" in text
    for part in ("PART 1 OF 3", "PART 2 OF 3", "PART 3 OF 3"):
        assert part in html
    assert notify.CONSOLATION in text and notify.BRAND_LINE in text


def test_the_download_is_the_same_set(client, app_module, monkeypatch, birth_payload):
    session_id = _open_paid_room(client, app_module, birth_payload, monkeypatch)
    finished = client.post("/api/consult/finish", json={
        "session_id": session_id, "turns": [], "duration_sec": 200})
    report_id = finished.json()["report_id"]
    body = client.get(f"/report/{report_id}.md").text
    assert "1. What We Talked About" in body
    assert "2. Your Full Saju Summary" in body
    assert "3. Your Personal 2027 Korean Talisman (bujeok)" in body
    for heading in PAID_SECTIONS:
        assert heading in body, heading
