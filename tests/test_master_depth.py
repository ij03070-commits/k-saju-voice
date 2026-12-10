"""The master's reading: chart evidence in, a grounded answer out.

The owner listened to the paid reading and said the answers were thin and that
every turn ended with the same "don't worry, you are okay". These tests hold the
two halves of the repair in place:

1. the per-turn reassurance formula and the ten-word clip are gone from the paid
   reading's instructions, and
2. the reader is handed — and told to use — the natal ten gods, the meetings
   already inside the chart, the temperature it was born into, the 2027 year
   pillar and the month windows with their dates.

The behaviour itself (a master-sounding answer) comes from the model; what can be
tested here is that the material and the mandate are both in the prompt, and that
no instruction asks for the parrot line that was there before.
"""

from __future__ import annotations

import prompts
import saju


def chart_of(payload):
    return saju.build_chart(saju.BirthInput.from_dict(payload))


def flat(text):
    return " ".join(text.split())


# ---------------------------------------------------------------------------
# 1. The parrot reassurance is gone
# ---------------------------------------------------------------------------

def test_no_prompt_asks_for_a_reassurance_after_every_answer():
    """The old rule was literal: two pieces, the second one always comfort."""
    every_spoken_prompt = "\n\n".join([
        prompts.MASTER_INSTRUCTIONS,
        prompts.DEMO_NOTE,
        prompts.GREETING_INSTRUCTION,
        prompts.build_greeting_instruction(),
        prompts.build_report_system(),
        prompts.build_demo_opening(),
    ])
    text = flat(every_spoken_prompt)
    assert "The turn has exactly two pieces" not in text
    assert "don't worry, you are okay" not in text
    assert "this is a season, not a verdict" not in text
    # The ban is stated plainly, in its own words.
    assert "Never end a turn with a formula" in text


def test_the_paid_reading_is_no_longer_clipped_to_ten_words(birth_payload):
    text = flat(prompts.build_master_instructions(chart_of(birth_payload)))
    assert "ten to fifteen words" not in text
    assert "Two or three sentences a turn, thirty-five to fifty-five words" in text
    # The free minute keeps its own sixty-second shape.
    demo = flat(prompts.build_demo_instructions(chart_of(birth_payload)))
    assert "one sentence a turn" in demo


# ---------------------------------------------------------------------------
# 2. The master is handed the material a master reads
# ---------------------------------------------------------------------------

def test_the_chart_block_carries_the_natal_ten_gods_meetings_and_temperature(birth_payload):
    chart = chart_of(birth_payload)
    block = flat(saju.prompt_context(chart))
    # 십신 — every pillar's stem against the Day Master, by name.
    assert "Ten gods against the Day Master (十神, calculated)" in block
    for pillar in ("year", "month", "hour"):
        assert f"  - {pillar} " in saju.prompt_context(chart)
    assert "Friend (비견)" in block  # this chart's year and month stems repeat the Day stem
    # 合 · 沖 · 刑 · 害 inside the seeker's own pillars.
    assert "Meetings already inside the chart (branch relations, calculated)" in block
    assert "the same branch again (伏吟)" in block
    # 調候 — the temperature they were born into, with the counts behind it.
    assert "The temperature it was born into (調候, 한난조습)" in block
    assert "Fire " in block and "Water " in block


def test_the_reader_is_told_to_answer_from_the_evidence_and_the_dates(birth_payload):
    chart = chart_of(birth_payload)
    text = flat(prompts.build_master_instructions(chart))
    assert "# The master's reading — 원국, 시기, 한 수" in text
    for move in ("원국", "작용", "시기", "한 수"):
        assert move in text, move
    # The four moves are named in order, with what each one uses.
    assert "the natal ten gods" in text.lower() or "the ten gods the pillars bring" in text
    assert "the temperature of the chart (調候" in text
    # The seeker's own calculated facts ride with the instructions.
    assert chart["day_master"]["hanja"] in text
    pacing = saju.pattern_notes(chart)["pacing"]
    assert pacing["starts"] in text
    # And the answer must land on one concrete move, never a list of them.
    assert "One move, spoken like" in text
    assert "never say a bracketed phrase aloud" in text


def test_the_year_pillar_and_its_months_arrive_with_their_dates(birth_payload):
    chart = chart_of(birth_payload)
    text = flat(prompts.build_master_instructions(chart))
    assert "THE 2027 YEAR PILLAR" in text and "丁未" in text
    assert "THE 2027 MONTH WINDOWS" in text
    for month in saju.sewoon_months(2027, chart):
        if month.get("day_relations"):
            assert month["starts"] in saju.prompt_context(chart)
