"""Any year a question names is read on that year — past, far ahead, or counted.

The owner's note (2026-12-18): "올해와 내년만이 아니자나". The asked-year verdict
opened two years and left the rest falling onto the house year (2027 丁未): a
question about 2028, about 2030, about "3년 뒤", or "2020년에는 왜 힘들었을까" was
weighed on next year's pillar and, worse, on *today's* decade (辛卯 for the wife)
even when the year asked about sits in another decade (壬辰 from 2031).

What these tests hold: ``asked_year`` reads past, far and counted years (with the
birth year as the floor); ``_decade_at`` returns the decade the asked year stands
in; the asked year's own pillar, months and decade ride into the prompt; and a
"which year?" question that names none is answered from the years ahead
(``timing_outlook``) instead of one fixed year.
"""

from __future__ import annotations

from datetime import date, datetime

import prompts
import saju

# The owner's wife: 음력 1975-09-19, no birth hour (乙卯 / 丙戌 / 壬寅, 辛卯 대운).
WIFE = {"calendar": "lunar", "year": 1975, "month": 9, "day": 19, "gender": "female"}
TODAY = date(2026, 12, 18)
SERVICE_YEAR = prompts.YEAR_BLOCK           # 2027, the year the report sells


def chart_of(payload, **override):
    data = dict(payload)
    data.update(override)
    return saju.build_chart(saju.BirthInput.from_dict(data))


def anchor_line(text):
    for line in text.splitlines():
        if line.startswith("DETERMINISTIC VERDICT ANCHOR:"):
            return line
    return ""


# ---------------------------------------------------------------------------
# 1. Any reasonable year, past or ahead, counted or typed
# ---------------------------------------------------------------------------

def test_asked_year_reads_far_past_and_future_years():
    cases = {
        "2028년에 운이 어떨까요?": 2028,
        "2030년 재물운은?": 2030,
        "2045년 운세": 2045,
        "2020년에는 왜 힘들었을까요?": 2020,
        "2024년에 왜 그랬어?": 2024,
        "1999년엔 왜 그렇게 힘들었어?": 1999,
        "3년 뒤에 돈운은?": 2029,
        "삼년 후는?": 2029,
        "5년 지나면?": 2031,
        "2년 전에는?": 2024,
        "십년 전": 2016,
        "in 3 years, will money come?": 2029,
        "three years ago": 2023,
        "3 years from now": 2029,
        "a year from now": 2027,
    }
    for question, want in cases.items():
        assert saju.asked_year(question, today=TODAY) == want, question


def test_the_year_window_starts_at_birth_and_ignores_prices():
    """A year before birth, a price or a year past the horizon is not a year."""
    wife = chart_of(WIFE)
    assert saju.asked_year("1980년 어땠어?", today=TODAY, chart=wife) == 1980
    assert saju.asked_year("1970년 운세", today=TODAY, chart=wife) == SERVICE_YEAR
    assert saju.asked_year("2000만원 벌었어", today=TODAY, chart=wife) == SERVICE_YEAR
    assert saju.asked_year("2090년 운세", today=TODAY, chart=wife) == SERVICE_YEAR


def test_the_last_time_word_is_the_year_the_question_asks():
    assert saju.asked_year("1999년은 힘들었고 올해는 어때?", today=TODAY) == 2026
    assert saju.asked_year("올해는 안 되고 내년은?", today=TODAY) == 2027


# ---------------------------------------------------------------------------
# 2. The lifted window reaches the verdict, the context and the months
# ---------------------------------------------------------------------------

def test_each_year_brings_its_own_pillar_months_and_decade():
    wife = chart_of(WIFE)
    future = saju.prompt_context(wife, question="2028년에 운이 어떨까요?")
    assert "THE 2028 YEAR PILLAR — THE YEAR THIS QUESTION ASKS" in future
    assert "2028 is 戊申" in future
    assert "THE 2028 MONTH WINDOWS" in future
    assert "The decade in 2028: 辛卯 정인" in future
    # 2033 sits in the next decade (壬辰, 2031–2041), not today's 辛卯.
    later = saju.prompt_context(wife, question="2033년 운세")
    assert "THE 2033 YEAR PILLAR — THE YEAR THIS QUESTION ASKS" in later
    assert "The decade in 2033: 壬辰 비견" in later
    # A past year is the same arithmetic backwards.
    past = saju.prompt_context(wife, question="2020년에는 왜 힘들었을까요?")
    assert "THE 2020 YEAR PILLAR — THE YEAR THIS QUESTION ASKS" in past
    assert "THE 2020 MONTH WINDOWS" in past
    assert "The decade in 2020: 庚寅 편인" in past
    assert "ASKED PERIOD" in past


def test_the_verdict_is_read_on_the_year_a_counted_phrase_names():
    # "3년 뒤" counts from the day the question is asked, so the years follow the
    # calendar: 2030 庚戌 on 2027-01-01. The far year named beside it is one later.
    wife = chart_of(WIFE)
    counted = datetime.now(saju.KST).year + 3
    counted_pillar = prompts.year_pillar(counted)
    focus = saju.topic_focus(wife, "3년 뒤에 돈운은?")
    assert f"— read on {counted} {counted_pillar['hanja']}" in anchor_line(focus)
    chart = saju.prompt_context(wife, question="3년 뒤에 돈운은?")
    assert f"THE {counted} YEAR PILLAR — THE YEAR THIS QUESTION ASKS" in chart
    assert f"THE {counted} MONTH WINDOWS" in chart
    # And the far year answers on its own pillar, not the house year's.
    far_year = counted + 1
    far_pillar = prompts.year_pillar(far_year)
    far = anchor_line(saju.verdict_anchor(wife, f"{far_year}년 재물운은?"))
    assert f"— read on {far_year} {far_pillar['hanja']}" in far
    assert "2027 丁未" not in far


# ---------------------------------------------------------------------------
# 3. The decade is the one the asked year stands in
# ---------------------------------------------------------------------------

def test_decade_at_returns_the_cycle_of_the_year():
    wife = chart_of(WIFE)
    assert saju._decade_at(wife, 2026)["hanja"] == "辛卯"
    assert saju._decade_at(wife, 2033)["hanja"] == "壬辰"
    assert saju._decade_at(wife, 2020)["hanja"] == "庚寅"
    # A child's year before the first cycle turns has no decade to borrow.
    young = chart_of(WIFE, year=2018, month=3, day=10, gender="male")
    assert saju._decade_at(young, 2020) is None


def test_the_decade_of_the_asked_year_is_the_one_counted():
    wife = chart_of(WIFE)
    in_this_decade = " ".join(reason for _, reason in saju.topic_verdict(wife, "exam", 2026)["rows"])
    next_decade = " ".join(reason for _, reason in saju.topic_verdict(wife, "exam", 2033)["rows"])
    assert "the decade 辛卯 is 정인 — it supplies 인성" in in_this_decade
    assert "the decade 壬辰 is 비견 — 비겁 sits on the far pan" in next_decade
    assert saju.topic_verdict(wife, "exam", 2026)["score"] != saju.topic_verdict(wife, "exam", 2033)["score"]


def test_the_achievement_marks_name_the_decade_of_the_asked_year():
    wife = chart_of(WIFE)
    near = saju.topic_focus(wife, "2028년에 신춘문예에 당선될까요?")
    assert "The decade in 2028: 辛卯 정인" in near
    far = saju.topic_focus(wife, "2033년에 신춘문예에 당선될까요?")
    assert "The decade in 2033: 壬辰 비견" in far


# ---------------------------------------------------------------------------
# 4. "언제쯤 좋을까?" — a which-year question names no single year
# ---------------------------------------------------------------------------

def test_which_year_questions_are_told_apart():
    assert saju.asks_which_year("언제쯤 이직 운이 가장 좋을까?", today=TODAY)
    assert saju.asks_which_year("몇 년도에 결혼운이 좋아?", today=TODAY)
    assert saju.asks_which_year("When will I meet someone?", today=TODAY)
    assert not saju.asks_which_year("2028년에 운이 어떨까요?", today=TODAY)
    assert not saju.asks_which_year("3년 뒤에 돈운은?", today=TODAY)
    # A probe about the past keeps its turning-point block, never a search ahead.
    assert not saju.asks_which_year("언제 제일 힘들었어?", today=TODAY)
    assert not saju.asks_which_year("When was the hardest year of my life?", today=TODAY)


def test_the_outlook_lays_out_the_years_ahead_with_the_decade():
    wife = chart_of(WIFE)
    question = "언제쯤 이직 운이 가장 좋을까?"
    text = saju.timing_outlook_context(wife, question, today=TODAY)
    assert "THE YEARS AHEAD — THE QUESTION ASKS WHEN" in text
    for year in ("2026", "2027", "2028", "2029", "2030"):
        assert year in text, year
    assert "decade 辛卯 정인 (2021–2031)" in text
    assert "Best for MONEY:" in text and "Best for CAREER:" in text
    # A general which-year question falls back to 용신·희신 supply.
    general = saju.timing_outlook_context(wife, "언제 제일 좋을까?", today=TODAY)
    assert "Strongest lean" in general


def test_a_which_year_anchor_picks_the_best_year_not_2027_by_habit():
    wife = chart_of(WIFE)
    question = "언제쯤 이직 운이 가장 좋을까?"
    text = saju.verdict_anchor(wife, question)
    assert "— the question asks WHEN:" in text
    assert "The year is fixed with the direction" not in text
    assert "never settle on 2027 by habit" in text
    assert "best " in text and "(score" in text
    # The same subject asked about one year still gets the fixed-year rule.
    single = saju.verdict_anchor(wife, "2028년에 이직해도 될까?")
    assert "The year is fixed with the direction: answer about 2028 戊申" in single


def test_a_which_year_question_reaches_paid_and_free_prompts():
    wife = chart_of(WIFE)
    question = "언제쯤 이직 운이 가장 좋을까?"
    chart = saju.prompt_context(wife, question=question)
    assert "THE YEARS AHEAD — THE QUESTION ASKS WHEN" in chart
    paid = prompts.build_master_instructions(wife, question=question)
    assert "the question asks WHEN" in paid
    assert "best year first" in paid
    assert len(paid) <= prompts.PROMPT_CHAR_CEILING
    demo = prompts.build_demo_chat_instructions(wife, question=question)
    assert "THE YEARS AHEAD" in demo
    assert "asks which year" in demo
    assert len(demo) <= prompts.PROMPT_CHAR_CEILING
    # A timing search uses the best year's month marks, not the house year's by habit.
    best = saju.timing_best_year(wife, question, today=TODAY)
    assert best is not None and 2026 <= best <= 2030


def test_pattern_notes_names_the_year_it_is_given():
    wife = chart_of(WIFE)
    notes = saju.pattern_notes(wife, 2028)
    assert "2028" in notes["repeat"] and "2027" not in notes["repeat"]
