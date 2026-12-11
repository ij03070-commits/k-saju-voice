"""Every question is answered in the first sentence — and the law survives the law.

The owner's note (2026-12-12): a guest asked "올해 대학 합격할까요?" and the reader read
the pillars without ever answering. Then: "무슨 질문이든 그렇게 해야해."
"""

from __future__ import annotations

import prompts
import saju


def chart_of(payload):
    return saju.build_chart(saju.BirthInput.from_dict(payload))


def flat(text):
    return " ".join(text.split())


BIRTH = {"calendar": "solar", "year": 2008, "month": 4, "day": 30,
         "time_known": False, "gender": "male", "concern": "general"}
PARTNER = {"calendar": "solar", "year": 2007, "month": 9, "day": 14,
           "time_known": False, "gender": "female"}

# The hedges the fix forbids, in both languages the reading speaks.
DODGES = (
    "I cannot predict that",
    "saju does not decide outcomes",
    "only the examiners know",
    "예측할 수 없습니다",
    "말씀드릴 수 없습니다",
    "사주는 결과를 정해주지 않습니다",
    "마음을 다 걸지 마세요",
)

# ---------------------------------------------------------------------------
# 1. The law, at the top of the paid reading (voice and typed share it)
# ---------------------------------------------------------------------------

def test_the_first_sentence_is_the_answer_for_any_question():
    text = flat(prompts.MASTER_INSTRUCTIONS)
    assert "# Answer first — every question, every time" in text
    assert "the FIRST sentence is the answer: take a side" in text
    # The law sits above the answering rules, so a long model reads it first.
    assert text.index("# Answer first") < text.index("# How you answer")


def test_the_law_is_not_only_about_a_pass_or_a_no():
    text = flat(prompts.MASTER_INSTRUCTIONS)
    for matter in ("work", "money", "love", "marriage", "a date", "which of two paths",
                   "what they are like"):
        assert matter in text, matter
    # ...and a pass or a no is still named inside it.
    assert "a pass or a no (a university place, an exam, a job, a promotion, a business, a proposal)" in text


def test_a_verdict_takes_a_side_in_plain_words():
    text = flat(prompts.MASTER_INSTRUCTIONS)
    assert '"Yes, this one goes your way."' in text
    assert '"No — this year is the wrong door; the better one is next spring."' in text
    assert '"The money comes late this year."' in text
    assert "Then one or two sentences of reason" in text

def test_the_reason_carries_the_stars_the_answer_hangs_on():
    chart = prompts.MASTER_INSTRUCTIONS
    assert "인성 문서·합격, 관성 직장·명예, 식상 실력, 재성 돈" in chart
    assert "the month that decides, with its date when the chart has one" in flat(chart)


def test_no_chart_lecture_before_the_answer():
    text = flat(prompts.MASTER_INSTRUCTIONS)
    assert "Never open with the chart" in text
    assert "no 일간·오행·십신 tour, no lecture on the natal chart before the answer" in text
    assert "an explanation that arrives first is the failure this reading forbids" in text
    assert "Comfort follows the answer, in the same turn, never instead of it" in text
    assert "three questions get three answers, a sentence each" in text


def test_every_dodge_is_named_as_forbidden():
    text = flat(prompts.MASTER_INSTRUCTIONS)
    assert "Never dodge, in either language" in text
    for dodge in DODGES:
        assert dodge in text, dodge
    assert "are sentences this reading never says" in text


def test_a_hard_answer_is_still_an_answer():
    text = flat(prompts.MASTER_INSTRUCTIONS)
    assert '"this year does not carry it; the month that opens for it is ..."' in text


def test_the_korean_answer_opens_with_its_conclusion():
    text = flat(prompts.MASTER_INSTRUCTIONS)
    assert "올해는 문서·합격운이 강하게 들어와 붙는 쪽으로 기운이 기울어 있습니다" in text
    assert "막판 집중이 승부를 가르는 접전 흐름입니다" in text
    assert "결론 먼저" in text

# ---------------------------------------------------------------------------
# 2. The law is untouched — a firm answer is not a guarantee
# ---------------------------------------------------------------------------

def test_the_legal_defence_lines_survive_the_change():
    text = flat(prompts.MASTER_INSTRUCTIONS)
    for line in ('Never say the reading is "accurate", "guaranteed"',
                 "no prediction of death",
                 "No medical, legal, financial or mental-health advice",
                 "not a licensed professional"):
        assert line in text, line
    # ...and the ban is explained as a ban on the word, never on the answer.
    assert "The ban is on the word and on the guarantee, never on the answer" in text


def test_no_outcome_can_be_promised_either():
    text = flat(prompts.MASTER_INSTRUCTIONS)
    assert "Clear, not certain" in text
    assert 'never "you will certainly get it", never 100%, never guaranteed' in text


def test_the_month_still_brings_weather_not_an_invented_event():
    text = flat(prompts.MASTER_INSTRUCTIONS)
    assert "a month brings weather, never an event" in text
    assert "an outcome is read from the marks above, never written into a month as a fact" in text

# ---------------------------------------------------------------------------
# 3. Every room carries the law
# ---------------------------------------------------------------------------

def test_the_paid_reading_carries_it():
    text = flat(prompts.build_master_instructions(chart_of(BIRTH)))
    assert "# Answer first — every question, every time" in text
    assert "Never open with the chart" in text


def test_the_free_minute_answers_the_question_in_its_one_sentence():
    text = flat(prompts.build_demo_instructions(chart_of(BIRTH)))
    assert "that sentence is the ANSWER to what they asked" in text
    assert "never a chart tour before the answer" in text
    assert "Never dodge a yes or a no" in text
    # Its own legal shape is kept.
    assert "No fear" in text and "never a forecast" in text


def test_the_free_minute_turn_keeps_answer_first_too():
    text = flat(prompts.DEMO_TURN_NOTE)
    assert "That one sentence is the answer first" in text
    assert "never a line of 일간·오행·십신 before it" in text


def test_the_continuation_reading_carries_it():
    text = flat(prompts.build_continuation_instructions(chart_of(BIRTH), turns=[], minutes=5))
    assert "# Answer first — every question, every time" in text

def test_compatibility_answers_a_yes_or_no_about_the_pair():
    mine = prompts.build_master_instructions(chart_of(BIRTH), partner_chart=chart_of(PARTNER))
    text = flat(mine)
    assert "A yes-or-no about the two of them" in text
    assert "will they say yes, will it last, should we take the next step" in text
    assert "Answer first here too, as in every reading" in text
    # The pair's verdict rule is still there, unbroken.
    assert "Never give a verdict on the relationship" in text
    demo = flat(prompts.build_demo_instructions(chart_of(BIRTH), partner_chart=chart_of(PARTNER)))
    assert "Never dodge a yes or a no about the pair" in demo


def test_the_written_report_answers_the_question_first():
    system = flat(prompts.REPORT_SYSTEM)
    assert "A yes-or-no the client asked" in system
    assert "the first sentence gives the" in system
    user = flat(prompts.build_report_prompt(chart_of(BIRTH), "asked: will I pass?"))
    assert "opens with the answer: one line on which way it leans" in user





