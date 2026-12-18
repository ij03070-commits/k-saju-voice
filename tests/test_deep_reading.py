"""The master a paying seeker meets: whole chart, no dodging, no forced 2027.

The owner read three complaints off his own test reading, and this file holds the
repair to all three:

1. asked about the chart, the reader answered that it could not know — so the
   instructions now forbid the dodge outright and hand the reader 대운, 격국,
   용신, 신강신약 and 조후 beside the natal pillars, which is everything a
   question can land on;
2. asked for a master's depth, it sounded thin — the turn is now the long reading
   (180 to 350 words, or 700 to 1,300 characters, in paragraphs) with the natal
   structure, the principle under it and the reasoning earned;
3. asked about its own nature, it kept tacking a 2027 date onto the end — so 丁未
   and its months belong only to questions about timing.

What the model says cannot be tested here; what it is given and what it is told
can be.
"""

from __future__ import annotations

import prompts
import saju


def chart_of(payload):
    return saju.build_chart(saju.BirthInput.from_dict(payload))


def flat(text):
    return " ".join(text.split())


LUNAR_1973 = {"calendar": "lunar", "year": 1973, "month": 1, "day": 12, "time_known": False}


# ---------------------------------------------------------------------------
# 1. No dodge — and the material that makes a dodge unnecessary
# ---------------------------------------------------------------------------

def test_the_reader_is_forbidden_to_say_it_cannot_tell():
    text = flat(prompts.MASTER_INSTRUCTIONS)
    assert "Never dodge" in text
    for excuse in ('"I cannot tell"', '"there is no information about that"',
                   '"it is hard to say"'):
        assert excuse in text, excuse
    assert "are not answers this reading gives" in text
    # Everything a seeker can ask is named, so nothing is left as "unknown".
    for matter in ("격국", "용신", "대운", "조후"):
        assert matter in text, matter


def test_only_the_missing_birth_hour_is_named_as_a_limit():
    text = flat(prompts.MASTER_INSTRUCTIONS)
    assert "One limit only, when true" in text
    assert "태어난 시간(시주) 없이 세 기둥으로 보면" in text
    assert "reading three pillars without the birth hour" in text
    # And even then the cycle and the years are read to the end.
    assert "the 대운 and the years on" in text


def test_the_chart_block_carries_the_yongsin_strength_structure_and_daewoon():
    chart = chart_of(LUNAR_1973)
    block = flat(saju.prompt_context(chart))
    # 원국 — 癸丑 甲寅 辛巳, the day master and the elements with their ratios.
    assert "癸丑 甲寅 辛巳" in block
    assert "Day Master 辛 (Xin)" in block
    assert "Wood 2 33%" in block and "Fire 1 17%" in block
    # 신강·신약, 격국, 용신 — calculated, with the reason beside each.
    assert "Day-master strength (신강·신약, calculated): weak (신약)" in block
    assert "Structure (격국, calculated): 정재격" in block
    assert "Yongsin (용신, calculated): Earth first, Metal beside it" in block
    assert "month branch 寅 (Wood) 실령" in block
    # 지지 십신 — each branch's main stem read against the day master.
    assert "branch main stems (지지 본기)" in block
    assert "day 丙 정관" in block


def test_the_branches_own_ten_gods_and_the_stem_combinations_are_calculated():
    chart = chart_of(LUNAR_1973)
    gods = saju.branch_ten_gods(chart)
    assert gods["month"] == {"stem": "甲", "english": "Direct Wealth", "korean": "정재"}
    assert gods["day"]["korean"] == "정관"
    # 天干合: a chart whose year and hour stems are 甲 and 己 reads as a combination.
    combined = chart_of({"calendar": "solar", "year": 1985, "month": 1, "day": 5,
                         "time_known": True, "hour": 9, "gender": "male"})
    said = saju.stem_meetings(combined)
    assert any("combine (合) into Earth" in line for line in said), said


# ---------------------------------------------------------------------------
# 2. 대운 — the ten-year cycles, with the decade they are in
# ---------------------------------------------------------------------------

def test_the_daewoon_runs_from_the_month_pillar_by_gender_and_year_stem():
    # 庚 is a Yang year: a man runs forward, a woman backward (양남음녀 순행).
    male = chart_of({"calendar": "solar", "year": 1990, "month": 5, "day": 5,
                     "time_known": True, "hour": 14, "gender": "male"})
    female = dict(male["input"], gender="female")
    female = chart_of({**female, "calendar": "solar"})
    assert saju.daewoon_direction(male) == "forward"
    assert saju.daewoon_direction(female) == "backward"
    run = saju.daewoon(male)
    assert run["direction"] == "forward"
    assert run["cycles"][0]["hanja"] == "辛巳"      # the month pillar itself, first
    assert run["start"]["years"] >= 0
    # Ten years each, and the current decade is marked for the reader.
    assert run["cycles"][1]["from_age"] == run["cycles"][0]["from_age"] + 10
    assert any(cycle.get("now") for cycle in run["cycles"])


def test_a_chart_without_a_gender_gets_both_gates_and_is_never_asked():
    chart = chart_of(LUNAR_1973)
    assert saju.daewoon_direction(chart) == "undetermined"
    text = saju.daewoon_context(chart)
    assert "forward (woman)" in text and "backward (man)" in text
    assert "never leave it unsaid" in text
    # 癸 is a Yin year: the woman's gate opens with 乙卯 from the month pillar.
    assert "6–15 乙卯 편재" in text
    # The decade the seeker is living in must be on the list even when it is late,
    # so the man's line starts where his present decade needs it.
    assert "← now" in text
    assert "53–62 戊申 정인 ← now" in text
    assert "… 23–32 辛亥 비견" in text


def test_the_daewoon_block_arrives_with_the_prompt():
    text = flat(prompts.build_master_instructions(chart_of(LUNAR_1973)))
    assert "## 대운 (10-year luck cycles, calculated" in text
    assert "대운수" in text


# ---------------------------------------------------------------------------
# 3. Depth — a master's three to five sentences
# ---------------------------------------------------------------------------

def test_the_turn_is_a_long_readings_turn_of_master():
    """The house reading is the long one: the turn earns its space mark by mark."""
    text = flat(prompts.build_master_instructions(chart_of(LUNAR_1973)))
    assert "180 to 350 English words" in text and "700 to 1,300 Korean characters" in text
    assert "three to six paragraphs of flowing prose" in text
    # The old clips are gone: neither the forty-to-seventy-word one nor the three-to
    # five-sentence one that read thin to the owner (2026-12-15).
    assert "40 to 70 words" not in text
    assert "70 to 140 English words" not in text
    # Structure, principle, one move — named as the shape of every answer.
    assert "why this structure makes that habit, that luck, that kind of person" in text
    assert "what they are made of, what is short, what the next stretch does to it" in text
    assert "one move for this week" in text


def test_the_reading_is_told_to_name_what_the_person_never_said():
    text = flat(prompts.MASTER_INSTRUCTIONS)
    assert "# The master's eye" in text
    assert "A reading is recognition, not description" in text
    assert "the gap between the face they show and the room inside" in text
    assert "the pattern repeated for years without a name" in text
    assert "Could they nod before they could argue?" in text


def test_the_master_speaks_with_weight_not_like_a_friendly_horoscope():
    text = flat(prompts.MASTER_INSTRUCTIONS)
    assert "a Korean master of myeongri (명리)" in text
    assert "still, unhurried, warm with long practice" in text
    # A persona is colour, not a licence to go thin.
    assert "Its colour only: all ten readers read this deep" in text
    # The Korean register is a master's, with the term and its gloss together.
    assert "glossed in the same breath" in text


# ---------------------------------------------------------------------------
# 4. 2027 only when it was asked for
# ---------------------------------------------------------------------------

def test_the_2027_dates_belong_only_to_a_timing_question():
    text = flat(prompts.build_master_instructions(chart_of(LUNAR_1973)))
    assert "The 2027 block answers only what it is asked" in text
    assert "no 2027 date" in text
    assert '"and next year..." stitched on' in text
    # The window and its dates are still there for the question that earns them.
    assert "丁未" in text and "2027-08-08" in text
    # The example answer no longer staples 2027 onto a natal reading.
    good = text.split("# What good sounds like", 1)[1].split("# Warmth", 1)[0]
    assert "2027" not in good


def test_the_free_minute_is_the_one_room_that_may_name_the_two_months():
    demo = flat(prompts.build_demo_instructions(chart_of(LUNAR_1973)))
    assert "The 2027 rule above is the paid reading's" in demo
    assert "the two months are named once, at step two" in demo


# ---------------------------------------------------------------------------
# 5. The prompt still fits the model it is spoken by
# ---------------------------------------------------------------------------

def test_every_prompt_fits_under_eleven_thousand_two_hundred_characters():
    for year in (1952, 1973, 1988, 1990, 2004):
        for hour in (None, 3, 14):
            payload = {"calendar": "solar", "year": year, "month": 5, "day": 15,
                       "gender": "female", "name": "Mina"}
            if hour is not None:
                payload.update({"time_known": True, "hour": hour, "minute": 30})
            chart = chart_of(payload)
            assert len(prompts.build_master_instructions(chart)) <= prompts.PROMPT_CHAR_CEILING, year
            assert len(prompts.build_demo_instructions(chart)) <= prompts.PROMPT_CHAR_CEILING, year


def test_the_chat_model_is_the_deeper_text_model():
    import realtime

    assert realtime.CHAT_MODEL.strip().startswith("gpt-4.1")
    # Room for a master's five Korean sentences, which run past four hundred tokens.
    assert realtime.CHAT_MAX_TOKENS >= 700
