"""The owner could not understand the reading: plain speech, pinned.

He tested the chat reading on gpt-4o and said: "I have no idea what any of this
means — it is worse than before. Can't you talk like a person?" The chart was
right; the words were a compressed report. The rules now ask for whole sentences
a friend would say, the chart's codes are for the reader's eye only, and the
prompt carries one bad answer and one good one so the model can hear the
difference. These tests hold that in place.
"""

from __future__ import annotations

import prompts
import saju


def chart_of(payload, concern: str = "general"):
    return saju.build_chart(saju.BirthInput.from_dict(dict(payload, concern=concern)))


def flat(text: str) -> str:
    return " ".join(text.split())


def test_the_prompt_says_what_a_good_answer_sounds_like(birth_payload):
    text = flat(prompts.build_master_instructions(chart_of(birth_payload)))
    assert "# What good sounds like" in text
    # The bad one is the failure the owner heard: a cryptic compressed report.
    bad = '"Your 庚 metal has fire all around it and no water. In 丁未 July 7 it peaks. Hand one task over."'
    assert bad in text
    # The good one says the same facts in sentences a person would say.
    assert "strong fire energy pushing you to decide fast" in text
    assert "after July 7, 2027" in text
    assert "protect your evenings and let one thing wait" in text


def test_the_readers_own_notes_are_never_read_out_loud(birth_payload):
    text = flat(prompts.build_master_instructions(chart_of(birth_payload)))
    assert "# The chart is your private note" in text
    assert "Never read its codes out loud" in text
    for code in ("no 庚 or 丁未", "no ten-god name", "no 합·충·형·해"):
        assert code in text, code
    # Each code is shown turning into the plain thing a person would say.
    assert '"mostly metal: steady, decisive, a little blunt" for "庚 metal"' in text
    assert '"too much fire and not enough water" for "no water"' in text


def test_no_turn_is_a_four_part_checklist_any_more(birth_payload):
    text = flat(prompts.build_master_instructions(chart_of(birth_payload)))
    for heading in ("Every turn", "원국", "작용", "시기", "한 수"):
        assert heading not in text, heading
    # What replaced it: the one or two facts that answer the question.
    assert "Pick the one or two things in the chart that answer the question" in text
    assert "Never march through four points" in text


def test_the_free_minute_is_spoken_without_hanja_too(birth_payload):
    chart = chart_of(birth_payload)
    demo = flat(prompts.build_demo_instructions(chart))
    assert "no hanja, no chart codes" in demo
    # The opening picture is the chart's plain image, not the pillar's name.
    assert "{day_master}" not in prompts.DEMO_NOTE
    assert "No pillar name, no hanja" in demo
    assert chart["plain"]["day"]["short"] in prompts.build_demo_instructions(chart)


def test_the_typed_room_opens_with_who_is_reading_and_a_plain_picture(birth_payload):
    chart = chart_of(birth_payload)
    opening = prompts.build_chat_opening(chart)
    assert opening.startswith("Hi, I'm Haneul, your AI K-Saju reader")
    assert chart["plain"]["day"]["short"] in opening
    assert "庚" not in opening and "丁" not in opening
    assert opening.endswith("What would you like to look at first?")
    # Without a chart it still hands the floor over.
    assert prompts.build_chat_opening().endswith("What would you like to look at first?")
