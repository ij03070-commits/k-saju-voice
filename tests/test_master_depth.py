"""The master's reading: chart evidence in, a grounded answer out.

The owner listened to the paid reading and said the answers were thin. The repair
has two halves, and these tests hold both:

1. the instructions now ask for the master's four moves — 원국, 작용, 시기, 한 수 —
   in two or three sentences a turn, with no reassurance glued onto the end, and
2. the reader is handed the natal ten gods, the meetings already inside the
   chart, the temperature it was born into, the 2027 year pillar and the month
   windows with their dates.

The behaviour itself (a master-sounding answer) comes from the model; what can be
tested here is that the material and the mandate are both in the prompt.
"""

from __future__ import annotations

import prompts
import saju


def chart_of(payload):
    return saju.build_chart(saju.BirthInput.from_dict(payload))


def flat(text):
    return " ".join(text.split())


# ---------------------------------------------------------------------------
# 1. The prompt asks for a reading, not for comfort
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
    assert "Comfort is not a formula" in text


def test_the_paid_reading_is_the_long_turn_of_chart(birth_payload):
    text = flat(prompts.build_master_instructions(chart_of(birth_payload)))
    assert "ten to fifteen words" not in text
    assert "180 to 350 English words" in text and "700 to 1,300 Korean characters" in text
    # The free minute keeps its own sixty-second shape: one sentence a turn.
    demo = flat(prompts.build_demo_instructions(chart_of(birth_payload)))
    assert "One sentence a turn" in demo
    assert "FREE ONE-MINUTE PREVIEW" in demo


# ---------------------------------------------------------------------------
# 2. The master is handed the material a master reads
# ---------------------------------------------------------------------------

def test_the_chart_block_carries_the_natal_ten_gods_meetings_and_temperature(birth_payload):
    chart = chart_of(birth_payload)
    block = flat(saju.prompt_context(chart))
    # 십신 — every pillar's stem against the Day Master, by name.
    assert "Ten gods (十神, calculated)" in block
    assert "Friend (비견)" in block      # this chart's year and month stems repeat the Day stem
    for stem in ("year", "month", "hour"):
        assert f"{stem} " in saju.prompt_context(chart)
    # 合 · 沖 · 刑 · 害 inside the seeker's own pillars.
    assert "Meetings inside the chart (branch relations)" in block
    assert "the same branch again (伏吟)" in block
    # 調候 — the temperature they were born into, with the counts behind it.
    assert "Temperature it was born into (調候, 한난조습)" in block
    assert "Fire " in block and "Water " in block


def test_the_reader_is_told_to_answer_from_the_evidence_and_the_dates(birth_payload):
    """The chart is evidence the reader reads — and shows, one mark and one figure.

    The four-part checklist (원국, 작용, 시기, 한 수) is gone: the reader names the
    one or two things that answer the question and one real number or date from
    the chart, then says what they mean in the same breath.
    """
    chart = chart_of(birth_payload)
    text = flat(prompts.build_master_instructions(chart))
    assert "# Every turn: 원국, 작용, 시기, 한 수" not in text
    # The chart rides with the rules, and the rules say how to read it.
    assert "# The chart is your private note" in text
    assert "one or two of its marks and quotes one of its figures" in text
    assert "정관 a duty" in text
    # The seeker's own calculated facts arrive with the instructions.
    assert chart["day_master"]["hanja"] in text
    pacing = saju.pattern_notes(chart)["pacing"]
    assert pacing["starts"] in text
    # And the answer must land on one concrete move, never a list of them: the long
    # reading keeps the week's move for the answer that earns one.
    assert "one move for this week" in text


def test_the_year_pillar_and_its_months_arrive_with_their_dates(birth_payload):
    chart = chart_of(birth_payload)
    text = flat(prompts.build_master_instructions(chart))
    assert "THE 2027 YEAR PILLAR" in text and "丁未" in text
    assert "THE 2027 MONTH WINDOWS" in text
    # The two months that answer a timing question — the one that opens and the
    # one that asks for pacing — are always in the block, with their dates. The
    # list is capped, because a chart can meet its Day branch in most of a year.
    context = saju.prompt_context(chart)
    notes = saju.pattern_notes(chart)
    for month in (notes["pacing"], notes["opening"]):
        if month:
            assert month["starts"] in context
    listed = [m for m in saju.sewoon_months(2027, chart)
              if m.get("day_relations") and m["starts"] in context]
    assert 0 < len(listed) <= 4
    # The demo's own block is lean: it carries what sixty seconds can say.
    demo = saju.prompt_context(chart, demo=True)
    assert "THE QUICK HITS" in demo
    assert "THE 2027 MONTH WINDOWS" not in demo
