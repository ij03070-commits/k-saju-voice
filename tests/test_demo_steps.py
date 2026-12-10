"""The free minute's three steps, and the tension the paid reading keeps.

Everything the minute says has to be calculated: the nerve it hits in its first
twenty seconds, the two months it names at twenty, and the move it holds back at
forty-five. These tests pin both the calculation behind each step and the wording
the model is actually given, so a later edit cannot quietly turn the minute back
into a horoscope — or the paid reading back into a narration.
"""

from __future__ import annotations

import saju
import prompts


def chart_of(payload, concern: str = "general"):
    return saju.build_chart(saju.BirthInput.from_dict(dict(payload, concern=concern)))


# ---------------------------------------------------------------------------
# Step 1: the nerve — calculated, never invented
# ---------------------------------------------------------------------------

def test_the_two_years_just_behind_are_read_by_the_same_engine(birth_payload):
    """2025 and 2026 are ordinary 60-cycle pillars, read against this chart."""
    chart = chart_of(birth_payload)
    this_year = saju.recent_year(chart, 2026)
    assert this_year["hanja"] == "丙午" and this_year["animal"] == "Horse"
    assert this_year["starts"] == "2026-02-04"          # Ipchun places the saju year
    assert this_year["ten_god"]["korean"] == "편관"      # 丙 against a 庚 Day Master
    assert saju.recent_year(chart, 2025)["hanja"] == "乙巳"
    # The pressure is the branch meeting, and where it lands, in one sentence.
    hit = saju.recent_pressure(chart)
    assert hit and hit["year"]["year"] == 2026
    assert hit["pillar"] == "day"
    line = saju.recent_pressure_line(chart)
    assert "Since Ipchun on 2026-02-04" in line and "丙午" in line
    assert "Seven Killings" in line and "day branch" in line


def test_the_temperature_of_the_chart_is_calculated(birth_payload):
    """調候: the season plus the Fire and Water counts, nothing more."""
    cool = saju.climate(chart_of({"calendar": "solar", "year": 1985, "month": 1, "day": 20,
                                  "time_known": False, "gender": "female", "tz_offset": 9}))
    assert cool["bias"] == "cool" and "cold half of the year" in cool["line"]
    dry = saju.climate(chart_of({"calendar": "solar", "year": 1991, "month": 7, "day": 22,
                                 "time_known": True, "hour": 9, "minute": 0,
                                 "gender": "female", "tz_offset": 9}))
    assert dry["bias"] == "dry" and "hot half of the year" in dry["line"]
    mild = saju.climate(chart_of(birth_payload))
    assert mild["bias"] == "temperate"


def test_the_chart_own_frictions_come_before_the_weather(birth_payload):
    """沖刑 already inside the chart is the sharpest thing to say first."""
    chart = chart_of(birth_payload)
    frictions = saju.inner_frictions(chart)
    assert frictions, "this chart repeats its day branch in the year pillar"
    top = frictions[0]
    assert top["pillars"] == ("year", "day")
    assert "same branch" in top["kinds"]
    hits = saju.inner_patterns(chart)
    assert [hit["kind"] for hit in hits][0] == "friction"
    assert "the 午 in their year pillar and the 午 in their day" in hits[0]["line"]
    assert any(hit["kind"] == "climate" for hit in hits)
    assert any(hit["kind"] == "element" for hit in hits)
    assert "Wood has no character at all" in hits[-1]["line"]


def test_the_quick_hits_are_offered_to_the_free_minute(birth_payload):
    chart = chart_of(birth_payload)
    block = prompts.demo_quick_hits(chart)
    assert "THE QUICK HITS" in block
    assert "choose ONE for step 1" in block
    for hit in saju.inner_patterns(chart):
        assert hit["line"] in block
    # The free minute's own chart block carries them (not the year pillar it has
    # no seconds for), and the paid chart block carries the two years behind.
    demo = saju.prompt_context(chart, demo=True)
    assert "THE QUICK HITS" in demo
    for hit in saju.inner_patterns(chart):
        if hit["kind"] != "climate":
            assert hit["line"] in demo
    recent = saju.recent_context(chart)
    assert "THE TWO YEARS JUST BEHIND" in recent
    assert "2026-02-04" in recent


# ---------------------------------------------------------------------------
# Step 2: the two months — ten god, what the month supplies, what it heaps
# ---------------------------------------------------------------------------

def test_the_month_windows_carry_what_each_month_brings(birth_payload):
    chart = chart_of(birth_payload)
    months = {m["hanja"]: m for m in saju.sewoon_months(2027, chart)}
    tiger = months["壬寅"]
    assert tiger["ten_god"]["korean"] == "식신"            # 壬 against a 庚 Day Master
    assert "Wood" in tiger["supplies"]                    # the chart carries no Wood
    horse = months["丙午"]
    assert horse["ten_god"]["korean"] == "편관"
    block = saju.sewoon_month_context(chart)
    assert "stem 壬 = Eating God (식신)" in block
    assert "supplies Wood (thin in the chart)" in block


def test_the_opening_and_the_hard_month_are_different_and_named_with_dates(birth_payload):
    chart = chart_of(birth_payload)
    notes = saju.pattern_notes(chart)
    opening = prompts.demo_month_line(notes["opening"], chart)
    pacing = prompts.demo_month_line(notes["pacing"], chart)
    assert opening and pacing and opening != pacing
    assert "4 February 2027" in opening and "6 June 2027" in pacing
    assert "it hands them Wood" in opening
    assert "against their Day Master" in pacing


def test_a_single_month_named_on_screen_uses_the_date_a_person_would_say(birth_payload):
    chart = chart_of(birth_payload)
    hook = prompts.demo_hook(chart)
    assert "6 June 2027" in hook["text"] and "4 February 2027" in hook["text"]
    assert prompts.human_date("2027-02-04") == "4 February 2027"
    assert prompts.human_date("not-a-date") == "not-a-date"


# ---------------------------------------------------------------------------
# Step 3 and the paid reading: the same tension, carried through
# ---------------------------------------------------------------------------

def test_the_paid_reading_is_told_how_to_hold_the_tension(birth_payload):
    """The pull is the chart, never a countdown: nothing is held back to sell."""
    text = " ".join(prompts.build_master_instructions(chart_of(birth_payload)).split())
    assert "Never sell fear" in text
    assert "no countdown" in text and "no upsell" in text
    assert "no hint that stopping is unsafe" in text
    # Its continuation picks up the thread instead of starting over.
    note = prompts.build_continuation_instructions(chart_of(birth_payload))
    assert "Keep the same temperature and the same tension" in note


def test_the_paid_reading_opens_with_one_sentence_and_the_floor(birth_payload):
    """The greeting is one short sentence and an open door — not a reading recited at them."""
    chart = chart_of(birth_payload)
    opening = prompts.build_greeting_instruction(None, chart)
    assert "ONE short spoken sentence" in opening
    assert "what would you like to know?" in opening
    assert "answer only what they ask" in opening
    assert "No chart, no pillars, no month, no promise, no second sentence" in opening
    # The month is still calculated and handed over — for when they ask about the year,
    # never spent on the greeting.
    pacing = saju.pattern_notes(chart)["pacing"]
    assert prompts.human_date(pacing["starts"]) in opening
    assert "do not spend the greeting on it" in opening
    # Without a chart it still opens the same way.
    plain = prompts.build_greeting_instruction()
    assert "what would you like to know?" in plain


def test_the_extension_carries_the_thread_and_the_temperature(birth_payload):
    chart = chart_of(birth_payload)
    note = prompts.build_continuation_instructions(
        chart, turns=[{"role": "reader", "text": "Your chart is cold steel."}])
    assert "Keep the same temperature and the same tension" in note
    assert "the first thing you open here" in note
    assert "Do not restart the reading and do not re-sell it" in note
    opening = prompts.build_continuation_opening()
    assert "the thread you were holding when the time ran out" in opening
    assert "one to two short spoken sentences" in opening


def test_the_timed_cues_carry_the_months_they_must_name(birth_payload):
    """Step 2 and step 3 are sent with their own instructions, so they bring the facts."""
    chart = chart_of(birth_payload)
    notes = saju.pattern_notes(chart)
    cues = prompts.demo_cues(chart)
    step_two, step_three = cues["step2"], cues["step3"]
    for month in (notes["opening"], notes["pacing"]):
        assert month["hanja"] in step_two
        assert prompts.human_date(month["starts"]) in step_two
    assert "never swapping one for another" in step_two
    assert "never invent a month" in step_two
    assert "AI K-Saju reader" in step_two
    assert prompts.month_name(notes["pacing"]) in step_three
    assert "Name no other month" in step_three
    assert "two 2027 date windows" in step_three
    assert "never invent a month" in step_three
