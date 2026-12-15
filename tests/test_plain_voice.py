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
    # The bad one is the failure the owner named: a plain explanation with no
    # chart in it — no keyword, no figure, nothing a reader would have to look at.
    assert 'not a plain "you are decisive and direct, so take your time"' in text
    # The good one carries the chart's own proof: the day master, the element
    # count and the one thing the person has never said, in one breath.
    assert "庚 metal on the day" in text
    assert "Fire 3 and Water 0" in text
    assert "That is the gap they feel in you" in text


def test_the_readers_notes_come_out_as_one_mark_one_number_and_their_meaning(birth_payload):
    """The founder: "too plain — no keywords, no numbers, not a saju expert".

    The old rule banned every code from the voice. The reading now shows the
    chart off: one or two of its marks and one of its numbers, said with what
    they mean, in the same two or three sentences.
    """
    text = flat(prompts.build_master_instructions(chart_of(birth_payload)))
    assert "# The chart is your private note" in text
    assert "Every answer names one or two of its marks and quotes one of its figures" in text
    # The marks are named, Korean term and plain meaning together.
    for mark in ("庚 metal, 경금", "정관 a duty", "재성 money", "식상 what you make",
                 "합 a meeting", "충 a clash"):
        assert mark in text, mark
    # The numbers are the chart's own, written the way the chart writes them.
    assert '"Fire 3, Water 0"' in text
    assert '"7 July 2027 to 8 August 2027"' in text
    assert 'never "around July"' in text
    # A date belongs only to a question about timing — the founder's third
    # complaint was a 2027 window stapled onto every answer.
    assert "The 2027 block answers only what it is asked" in text
    assert "no 2027 date" in text
    # One or two, never a list, and the term still turns into a feeling.
    assert "never as a list" in text
    assert "a third mark turns a reading into a report" in text
    assert "an answer without both a mark and its meaning is not finished" in text
    assert "a term turns at once into a picture and a feeling" in text or "A term turns at once into a picture and a feeling" in text
    # Nothing in the prompt tells the reader to hide the chart any more.
    assert "Never read its codes out loud" not in text


def test_no_turn_is_a_four_part_checklist_any_more(birth_payload):
    text = flat(prompts.build_master_instructions(chart_of(birth_payload)))
    # The forced four-part form is gone. The long reading says "every turn" in its
    # own sense — a mark this reading has not used yet — never as a checklist.
    for heading in ("Every turn:", "원국", "작용", "시기", "한 수"):
        assert heading not in text, heading
    # What replaced it: the one or two facts that answer the question.
    assert "Pick the one or two things that answer the question" in text
    assert "Never march through four points" in text


def test_the_free_minute_is_spoken_without_hanja_too(birth_payload):
    chart = chart_of(birth_payload)
    demo = flat(prompts.build_demo_instructions(chart))
    assert "no hanja, no codes" in demo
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
