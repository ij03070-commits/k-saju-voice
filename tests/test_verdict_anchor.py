"""The verdict is decided once, so two wordings of one question cannot split it.

The owner's note (2026-12-15): "여전히 이랬다 저랬다해. 합격 불합격을 다른 질문으로
하면" — the same chart answered a pass question and a fail question on two sides,
because the model weighed the same letters afresh each time and only the words had
changed. ``chatcache`` cannot help there: it returns an answer to a question it has
seen word for word.

So the engine decides the direction itself, before a word is written: the pans a
Korean reader keeps for the subject, the decade the seeker is living and the two
years on it (2026 丙午 closing, 2027 丁未 ahead). ``saju.verdict_anchor`` puts that
decision at the top of the topic block, and ``prompts.py`` forbids the reader from
turning it around because the question leaned the other way.
"""

from __future__ import annotations

import pytest

import prompts
import saju


def chart_of(payload, **override):
    data = dict(payload)
    data.update(override)
    return saju.build_chart(saju.BirthInput.from_dict(data))


def anchor_of(chart, question, **kwargs):
    """The anchor block alone, so a test never reads the marks below it."""
    text = saju.verdict_anchor(chart, question, **kwargs)
    return text


def anchor_line(text):
    """The one line that states the verdict, without the rules under it."""
    for line in text.splitlines():
        if line.startswith("DETERMINISTIC VERDICT ANCHOR:"):
            return line
    return ""


# ---------------------------------------------------------------------------
# 1. One question, five wordings, one direction
# ---------------------------------------------------------------------------

EXAM_QUESTIONS = (
    "대학 붙을까요?",
    "이번 수시 합격 가능성 어떨까요?",
    "Will I pass the exam?",
    "시험 떨어질까?",          # the question leans the other way on purpose
    "합격할 수 있을까?",
)


def test_five_wordings_of_one_pass_question_carry_one_anchor(birth_payload):
    chart = chart_of(birth_payload)
    topics = {saju.question_topic(question) for question in EXAM_QUESTIONS}
    assert topics == {"study"}, topics
    lines = {anchor_line(anchor_of(chart, question)) for question in EXAM_QUESTIONS}
    assert len(lines) == 1, lines
    line = lines.pop()
    assert line.startswith("DETERMINISTIC VERDICT ANCHOR: EXAM = ")
    assert "score" in line and "core reasons:" in line


def test_a_negative_wording_does_not_flip_the_verdict(birth_payload):
    """'불합격할까?' is the same chart asked sideways, never a second reading."""
    chart = chart_of(birth_payload)
    assert saju.question_topic("불합격할까요?") == "study"
    assert anchor_line(anchor_of(chart, "불합격할까요?")) == anchor_line(anchor_of(chart, "합격할까요?"))


def test_two_visits_return_the_same_anchor(birth_payload):
    """Same chart, same subject, same block — nothing here reads the clock."""
    chart = chart_of(birth_payload)
    first = anchor_of(chart, "이번 수시 합격 가능성 어떨까요?")
    second = anchor_of(chart_of(birth_payload), "대학 붙을까요?")
    assert first == second


# ---------------------------------------------------------------------------
# 2. Money, love and a career carry their own anchor
# ---------------------------------------------------------------------------

def test_every_verdict_subject_gets_its_own_label(birth_payload):
    chart = chart_of(birth_payload)
    for question, label in (("내 대학 합격될까?", "EXAM"), ("돈이 들어올까요?", "MONEY"),
                            ("결혼할 수 있을까요?", "LOVE"), ("제 진로가 궁금해요", "CAREER")):
        line = anchor_line(anchor_of(chart, question))
        assert line.startswith(f"DETERMINISTIC VERDICT ANCHOR: {label} = "), (question, line)


def test_a_two_subject_question_carries_two_anchors(birth_payload):
    """"이직해도 될까?" is money and a career, and each holds in its own sentence."""
    chart = chart_of(birth_payload)
    text = anchor_of(chart, "이직해도 될까요?")
    labels = [line.split(":")[1].split("=")[0].strip()
              for line in text.splitlines() if line.startswith("DETERMINISTIC VERDICT ANCHOR:")]
    assert labels == ["MONEY", "CAREER"], labels


def test_the_verdict_is_one_of_the_three(birth_payload):
    chart = chart_of(birth_payload)
    for name in ("exam", "money", "love", "career"):
        verdict = saju.topic_verdict(chart, name)
        assert verdict["verdict"] in (saju.VERDICT_LEANS, saju.VERDICT_CLOSE, saju.VERDICT_UPHILL)
        # The verdict is the score, not a mood: the same number every time.
        assert verdict["score"] == sum(points for points, _ in verdict["rows"])


def test_the_score_sets_the_direction_at_the_cut(birth_payload):
    chart = chart_of(birth_payload)
    for name in ("exam", "money", "love", "career"):
        verdict = saju.topic_verdict(chart, name)
        score = verdict["score"]
        if score >= saju.VERDICT_CUT:
            assert verdict["verdict"] == saju.VERDICT_LEANS
        elif score <= -saju.VERDICT_CUT:
            assert verdict["verdict"] == saju.VERDICT_UPHILL
        else:
            assert verdict["verdict"] == saju.VERDICT_CLOSE


def test_different_charts_get_different_answers(birth_payload):
    """The anchor is counted from the chart, not pasted: two charts can differ."""
    charts = [chart_of(birth_payload),                                    # Leans Yes
              chart_of(birth_payload, year=1960, month=1, day=25, hour=10),  # Uphill
              chart_of(birth_payload, year=1960, month=1, day=15, hour=10)]  # Close Contest
    verdicts = {saju.topic_verdict(chart, "exam")["verdict"] for chart in charts}
    assert len(verdicts) > 1, verdicts


def test_a_subject_the_engine_does_not_judge_has_no_verdict(birth_payload):
    chart = chart_of(birth_payload)
    assert saju.topic_verdict(chart, "health") == {}
    assert anchor_of(chart, "요즘 건강이 안좋은데") == ""
    assert anchor_of(chart, "Tell me about myself") == ""
    # "될까" is a Korean question ending, not a subject: a general question stays
    # general instead of being answered as an exam.
    assert saju.question_topic("올해 잘 될까요?") == "general"
    assert anchor_of(chart, "올해 잘 될까요?") == ""


def test_a_short_follow_up_keeps_the_subject_of_the_turn_before(birth_payload):
    """한 번 더 물을 때 말이 줄어도 주제가 바뀌지 않아야 한다 — "그럼 떨어질까?"."""
    import app

    chart = chart_of(birth_payload)
    turns = [{"role": "seeker", "text": "대학 붙을까요?", "at": ""},
             {"role": "master", "text": "…", "at": ""},
             {"role": "seeker", "text": "그럼 떨어질까?", "at": ""}]
    # On its own the follow-up names no subject at all.
    assert saju.question_topic("그럼 떨어질까?") == "general"
    asked = app._question_with_context("그럼 떨어질까?", turns)
    assert saju.question_topic(asked) == "study"
    assert anchor_line(saju.verdict_anchor(chart, asked)) == \
        anchor_line(saju.verdict_anchor(chart, "대학 붙을까요?"))
    # A question that names its own subject is read alone, never with the old one.
    assert app._question_with_context("결혼할 수 있을까요?", turns) == "결혼할 수 있을까요?"


# ---------------------------------------------------------------------------
# 3. Where it rides: the free room, the paid reading, and where it must not
# ---------------------------------------------------------------------------

def test_the_anchor_opens_the_topic_block(birth_payload):
    chart = chart_of(birth_payload)
    block = saju.topic_focus(chart, "이번 수시 합격 가능성 어떨까요?")
    assert block.startswith("## DETERMINISTIC VERDICT ANCHOR")
    anchor_at = block.index("DETERMINISTIC VERDICT ANCHOR:")
    focus_at = block.index("## TOPIC FOCUS, CALCULATED FOR THIS QUESTION")
    assert anchor_at < focus_at
    assert "EXAMS · STUDY · DOCUMENTS" in block


def test_the_free_room_and_the_paid_reading_both_carry_it(birth_payload):
    chart = chart_of(birth_payload)
    line = anchor_line(anchor_of(chart, "대학 붙을까요?"))
    free = prompts.build_demo_chat_instructions(chart, question="대학 붙을까요?")
    paid = prompts.build_master_instructions(chart, question="대학 붙을까요?")
    assert line in free
    assert line in paid
    # The two rooms answer from the same decision, never two of their own.
    assert line in prompts.build_master_instructions(chart, question="Will I pass the exam?")


def test_a_two_person_reading_carries_no_anchor(birth_payload):
    """A pair's note forbids a verdict on the bond, so no anchor may overrule it."""
    mine = chart_of(birth_payload)
    theirs = chart_of(birth_payload, year=1988, month=2, day=2, gender="male")
    block = saju.topic_focus(mine, "Will we marry?", partner_chart=theirs)
    assert "DETERMINISTIC VERDICT ANCHOR" not in block
    assert saju.verdict_anchor(mine, "Will we marry?")  # one chart alone still has one


def test_the_rule_that_stops_a_flip_is_in_the_master_prompt():
    text = prompts.MASTER_INSTRUCTIONS
    assert "DETERMINISTIC VERDICT ANCHOR" in text        # the rule is named by the block
    assert "Answer that direction" in text and "never its opposite" in text
    assert "could I fail?" in text                        # the negative wording, spelled out


def test_the_anchor_never_uses_a_promise_word(birth_payload):
    chart = chart_of(birth_payload)
    lowered = " ".join(anchor_of(chart, question) for question in EXAM_QUESTIONS).lower()
    for banned in ("guaranteed", "definitely", "100%"):
        assert banned not in lowered
