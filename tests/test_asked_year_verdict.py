"""A verdict is read on the year the question is about, and from the 운 first.

The owner's note (2026-12-18): "기가막히게 맞추도록 고처". Three defects sat under the
answer that came back "안 된다" for his wife's 신춘문예 — a debut she had in fact just
won:

1. every verdict was settled on ``VERDICT_YEAR`` (2027 丁未), so a question asked in
   December 2026 about "올해" was weighed on next year's pillar: 丁 재성 pressing 인성
   and 未 punishing the month branch;
2. 신춘문예·당선·등단·공모전·수상 were not a subject at all, so no verdict anchor
   reached the answer and the model free-formed one;
3. the natal counts decided alone, so one 인성 read as "no paper" although the decade
   she lives in (辛卯 正印) supplies exactly that star.

What these tests hold: the year is resolved from the words (``asked_year``), a contest
or a debut has its own subject and its own anchor (``achievement``), the decade is
counted on the pan, and the natal counts move the scale one step rather than deciding
it outright.
"""

from __future__ import annotations

from datetime import date, datetime

import pytest

import prompts
import saju

# The owner's wife: 음력 1975-09-19, no birth hour (乙卯 / 丙戌 / 壬寅, 辛卯 대운).
WIFE = {"calendar": "lunar", "year": 1975, "month": 9, "day": 19, "gender": "female"}
SERVICE_YEAR = prompts.YEAR_BLOCK                       # 2027, the year the report sells


def chart_of(payload, **override):
    data = dict(payload)
    data.update(override)
    return saju.build_chart(saju.BirthInput.from_dict(data))


def anchor_line(text):
    for line in text.splitlines():
        if line.startswith("DETERMINISTIC VERDICT ANCHOR:"):
            return line
    return ""


@pytest.fixture()
def wife():
    return chart_of(WIFE)


# ---------------------------------------------------------------------------
# 1. The year comes from the question
# ---------------------------------------------------------------------------

def test_the_year_is_read_from_the_words_of_the_question():
    today = date(2026, 12, 18)
    cases = {
        "올해 신춘문예에 당선될까요?": 2026,
        "이번 달 안에 될까?": 2026,
        "지금 상황에서 붙을까?": 2026,
        "내년에는 당선될까?": 2027,
        "2026년 공모전 결과가 어떨까": 2026,
        "2027년 3월에 등단할 수 있을까": 2027,
        "작년 공모전은 왜 안 됐어": 2025,
        "Will I be shortlisted this year?": 2026,
        "Will I win next year?": 2027,
    }
    for question, want in cases.items():
        assert saju.asked_year(question, today=today) == want, question


def test_a_question_that_names_no_time_is_read_on_the_house_year():
    assert saju.asked_year("공모전에서 수상할 수 있을까?", today=date(2026, 12, 18)) == SERVICE_YEAR
    assert saju.asked_year("", today=date(2026, 12, 18)) == SERVICE_YEAR


def test_a_question_about_a_past_year_is_read_on_that_year():
    """"1999년엔 왜 힘들었어" is about 1999 since the window opened to any life year."""
    today = date(2026, 12, 18)
    assert saju.asked_year("1999년엔 왜 그렇게 힘들었어?", today=today) == 1999
    # The last time word is the one the question turns on, so a past year for
    # story does not swallow the one asked about now.
    assert saju.asked_year("1999년은 힘들었고 올해는 어때?", today=today) == 2026


def test_the_verdict_is_read_on_the_year_the_question_asks(wife):
    # The calendar moves: the house block is fixed at 2027, so the other year is
    # the one after this calendar year (2028 on 2027-01-01) — never the house
    # year itself, which would read the same block twice.
    this_year_pillar = datetime.now(saju.KST).year
    other_year = this_year_pillar + 1
    other_pillar = prompts.year_pillar(other_year)
    this_year = anchor_line(saju.verdict_anchor(wife, "올해 신춘문예에 당선될까요?"))
    other = anchor_line(saju.verdict_anchor(wife, f"{other_year}년 신춘문예에 당선될까요?"))
    assert f"— read on {this_year_pillar} " in this_year, this_year
    assert f"— read on {other_year} {other_pillar['hanja']}" in other, other
    # And the two years do not return the same block.
    assert this_year != other


def test_the_anchor_forbids_sliding_to_another_year(wife):
    text = saju.verdict_anchor(wife, "올해 신춘문예에 당선될까요?")
    assert "The year is fixed with the direction" in text
    assert "never answer a question about" in text


# ---------------------------------------------------------------------------
# 2. A contest, a debut, a prize is its own subject
# ---------------------------------------------------------------------------

@pytest.mark.parametrize("question", (
    "올해 신춘문예에 당선될까요?",
    "공모전에서 수상할 수 있을까요?",
    "이번 공모전 붙을까?",
    "등단할 수 있을까?",
    "작품이 선정될까?",
    "My manuscript was shortlisted — will it win?",
    "I submitted to a literary contest; will it be selected?",
))
def test_a_contest_or_a_debut_is_read_as_achievement(question):
    assert saju.question_topic(question) == "achievement"


@pytest.mark.parametrize("question", (
    "그분은 수상한 사람이야",          # 수상하다, not 수상
    "선정적인 장면",                  # 선정적, not 선정
    "안녕하세요",
    "올해 잘 될까요?",                # "될까" is an ending, not a subject
    "오늘 날씨 어때",
))
def test_the_achievement_subject_does_not_swallow_ordinary_questions(question):
    assert saju.question_topic(question) == "general"


def test_an_exam_question_stays_an_exam():
    assert saju.question_topic("시험 붙을까?") == "study"
    assert saju.question_topic("대학 붙을까요?") == "study"


def test_a_debut_question_carries_its_own_anchor(wife):
    line = anchor_line(saju.verdict_anchor(wife, "올해 신춘문예에 당선될까요?"))
    assert line.startswith("DETERMINISTIC VERDICT ANCHOR: ACHIEVEMENT = "), line
    assert "core reasons:" in line


def test_the_debut_that_was_won_is_not_read_as_uphill(wife):
    """The ground truth: the 광주일보 신춘문예 debut landed in December 2026."""
    verdict = saju.topic_verdict(wife, "achievement", datetime.now(saju.KST).year)
    assert verdict["verdict"] != saju.VERDICT_UPHILL, verdict
    assert verdict["verdict"] == saju.VERDICT_LEANS, verdict


def test_a_chart_with_no_paper_and_no_work_is_not_told_yes(birth_payload):
    """A chart loud in 재성 and 비겁 with nothing to send is the harder side."""
    chart = chart_of(birth_payload, year=1960, month=1, day=25, hour=10)
    verdict = saju.topic_verdict(chart, "achievement", 2026)
    assert verdict["verdict"] in (saju.VERDICT_CLOSE, saju.VERDICT_UPHILL), verdict


# ---------------------------------------------------------------------------
# 3. The 운 before the natal counts
# ---------------------------------------------------------------------------

def test_the_decade_supplies_a_star_the_natal_chart_is_thin_in(wife):
    """인성 1 in the chart, 정인 from the 辛卯 decade: not thin this decade."""
    verdict = saju.topic_verdict(wife, "exam", 2026)
    reasons = " ".join(reason for _, reason in verdict["rows"])
    assert "the decade 辛卯 is 정인 — it supplies 인성" in reasons, reasons
    # The row is on the answer's own side.
    row = next((points, reason) for points, reason in verdict["rows"]
               if "it supplies 인성" in reason)
    assert row[0] == 1


def test_the_pans_move_the_scale_one_step_not_their_whole_difference(wife):
    """A natal margin of six letters may not settle the verdict on its own."""
    groups = saju.god_counts(wife)["by_group"]
    support, against = saju.VERDICT_PANS["money"]
    margin = (sum(groups.get(g, 0) for g in support)
              - sum(groups.get(g, 0) for g in against))
    assert margin > 2                       # a wide natal margin
    first_point = saju.topic_verdict(wife, "money", 2026)["rows"][0][0]
    assert abs(first_point) == 1


def test_상관패인_is_read_when_the_letters_carry_it(wife):
    """식상 3 held by 인성: the classical mark of the writer whose work is read."""
    reasons = " ".join(reason for _, reason in saju.topic_verdict(wife, "achievement", 2026)["rows"])
    assert "상관패인" in reasons, reasons


def test_the_old_order_is_written_into_the_master_prompt():
    text = prompts.MASTER_INSTRUCTIONS
    assert "# The 운 before the counts" in text
    assert "Never settle by a count alone" in text
    assert "인성이 하나뿐이라 안 됩니다" in text


# ---------------------------------------------------------------------------
# 4. Where it rides: the chart block and the free room
# ---------------------------------------------------------------------------

def test_the_asked_year_block_reaches_the_chart(wife):
    # A year other than the house year (2027): the one after this calendar year.
    # (Asking about the house year itself needs no second block — the house
    # block is already that year's.)
    other_year = datetime.now(saju.KST).year + 1
    other_pillar = prompts.year_pillar(other_year)
    asked = saju.prompt_context(wife, question=f"{other_year}년 신춘문예에 당선될까요?")
    assert f"THE {other_year} YEAR PILLAR — THE YEAR THIS QUESTION ASKS" in asked
    assert f"{other_year} is {other_pillar['hanja']}" in asked
    # The house year stays in the block: the report and other answers need it.
    assert "THE 2027 YEAR PILLAR" in asked
    # And the months named belong to the asked year.
    assert f"THE {other_year} MONTH WINDOWS" in asked


def test_a_question_that_names_no_year_carries_no_extra_block(wife):
    plain = saju.prompt_context(wife)
    assert "THE 2027 YEAR PILLAR" in plain
    assert "THE YEAR THIS QUESTION ASKS" not in plain


def test_the_free_room_answers_the_year_that_was_asked(wife):
    # A named year other than the house year (2027) so the asked-year block and
    # the closing-window note both ride in: the year after this calendar year.
    other_year = datetime.now(saju.KST).year + 1
    other_pillar = prompts.year_pillar(other_year)
    text = prompts.build_demo_chat_instructions(wife, question=f"{other_year}년 신춘문예에 당선될까요?")
    assert "DETERMINISTIC VERDICT ANCHOR: ACHIEVEMENT" in text
    assert f"— read on {other_year} {other_pillar['hanja']}" in anchor_line(text)
    assert f"THE {other_year} YEAR PILLAR — THE YEAR THIS QUESTION ASKS" in text
    # The closing window is the asked year's, and the note says so.
    assert f"ONE decisive {other_year} month" in text
    assert f"is {other_year}: the window in the last beat" in text


def test_the_paid_reading_carries_the_same_anchor(wife):
    text = prompts.build_master_instructions(wife, question="올해 신춘문예에 당선될까요?")
    assert anchor_line(text) == anchor_line(saju.verdict_anchor(wife, "올해 신춘문예에 당선될까요?"))


def test_one_question_one_direction_across_wordings(wife):
    """The wording never moves the direction — the year does, and only deliberately.

    "올해 공모전에서 뽑힐까?" and "올해 신춘문예 탈락할까?" are one chart, one year and
    one direction; the same question without the year would be read on the house year,
    which is a different year and so a different (also fixed) line.
    """
    wordings = ("올해 신춘문예에 당선될까요?", "올해 신춘문예 탈락할까요?",
                "올해 등단할 수 있을까?", "올해 공모전에서 뽑힐까?")
    lines = {anchor_line(saju.verdict_anchor(wife, question)) for question in wordings}
    assert len(lines) == 1, lines
    house = anchor_line(saju.verdict_anchor(wife, "공모전에서 뽑힐까?"))
    assert "— read on 2027 丁未" in house, house


def test_the_verdict_still_carries_the_year_it_was_read_on(wife):
    verdict = saju.topic_verdict(wife, "achievement", 2026)
    assert verdict["year"] == 2026 and verdict["hanja"] == "丙午"
