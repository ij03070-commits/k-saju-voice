"""The question decides which marks the engine hands the reader.

The owner's note (2026-12-15): the free room had no question at all, and the
answers toured the chart before landing. The engine now reads the question first
and hands over the marks that question hangs on — the spouse palace and the
spouse star for love, 재성·식상·재고 for money, 인성·관성·문창 for an exam, the thin
element and the hard months for the body — so an answer starts on the right
letters and has nothing left to invent.
"""

from __future__ import annotations

import pytest

import saju


def chart_of(payload, **override):
    data = dict(payload)
    data.update(override)
    return saju.build_chart(saju.BirthInput.from_dict(data))


# ---------------------------------------------------------------------------
# 1. Reading the question
# ---------------------------------------------------------------------------

def test_an_english_question_is_read_by_whole_words():
    assert saju.question_topic("Will I get the job at the new company?") == "wealth"
    assert saju.question_topic("Do I pass the exam in November?") == "study"
    assert saju.question_topic("Will I marry my partner this year?") == "love"
    assert saju.question_topic("Why is my health so low this spring?") == "health"


def test_a_korean_question_is_read_with_its_particles_attached():
    assert saju.question_topic("올해 결혼할 수 있을까요?") == "love"
    assert saju.question_topic("이번에 시험에 합격할까?") == "study"
    assert saju.question_topic("사업이 잘 될까요") == "wealth"
    assert saju.question_topic("요즘 건강이 안 좋은데") == "health"


def test_a_birth_date_is_not_a_love_question():
    """"date" inside "birth date" must not open the spouse-palace block."""
    assert saju.question_topic("What does my birth date say about me?") == "general"
    assert saju.question_topic("When is my 2027 turning point?") == "general"


def test_two_subjects_are_carried_and_the_rest_dropped():
    topics = saju.question_topics("Love or money — which comes first for me?")
    assert topics == ["love", "wealth"]
    block = saju.topic_focus(chart_of({"calendar": "solar", "year": 1990, "month": 5,
                                       "day": 5, "time_known": True, "hour": 14,
                                       "minute": 30, "gender": "female", "tz_offset": 9}),
                             "Love or money — which comes first for me?")
    assert "LOVE · MARRIAGE" in block and "MONEY · WORK · BUSINESS" in block
    assert "HEALTH" not in block


# ---------------------------------------------------------------------------
# 2. The marks each subject gets
# ---------------------------------------------------------------------------

def test_a_woman_s_love_question_gets_the_spouse_palace_and_the_officer(birth_payload):
    chart = chart_of(birth_payload, gender="female")
    block = saju.topic_focus(chart, "Will I marry soon?")
    assert "LOVE · MARRIAGE · THE SPOUSE PALACE" in block
    assert "Spouse palace (배우자궁)" in block
    assert chart["pillars"]["day"]["branch"] in block
    assert "Her spouse star is 관성" in block
    # The year and its months are named with the dates they cover.
    assert "2027" in block and "2027-0" in block


def test_a_man_s_love_question_gets_the_wealth_star_instead(birth_payload):
    chart = chart_of(birth_payload, gender="male")
    block = saju.topic_focus(chart, "When do I marry?")
    assert "His spouse star is 재성" in block
    assert "관성" not in block.split("Attraction stars")[0]


def test_no_gender_shows_both_spouse_stars_and_says_so(birth_payload):
    chart = chart_of(birth_payload, gender="unspecified")
    block = saju.topic_focus(chart, "Marriage?")
    assert "gender not given" in block
    assert "관성" in block and "재성" in block


def test_the_attraction_stars_are_named_where_they_sit(birth_payload):
    owner = chart_of(birth_payload, year=1973, month=3, day=15, hour=5, minute=30,
                     gender="male")
    block = saju.topic_focus(owner, "Love?", topic="love")
    chart_stars = saju.symbolic_stars(owner)
    assert any(star["key"] == "peach" for star in chart_stars["stars"])
    assert "桃花 peach blossom" in block
    assert "紅艶" in block
    # A chart with none says so rather than inventing one.
    plain = saju.topic_focus(chart_of(birth_payload), "Love?", topic="love")
    assert "no 桃花 or 紅艶 branch" in plain


def test_a_money_question_counts_the_wealth_star_the_output_and_the_vault(birth_payload):
    chart = chart_of(birth_payload)
    block = saju.topic_focus(chart, "Will I make money this year?")
    counts = saju.god_counts(chart)
    assert "MONEY · WORK · BUSINESS" in block
    assert f"재성 (財星) {counts['by_group']['재성']}" in block
    assert f"식상 (食傷) {counts['by_group']['식상']}" in block
    assert "재고" in block
    assert ("storage branches" in block) if any(
        (chart["pillars"].get(key) or {}).get("branch") in ("辰", "戌", "丑", "未")
        for key in ("year", "month", "day", "hour")) else ("none" in block)


def test_an_exam_question_counts_resource_and_officer_and_the_scholar_stars(birth_payload):
    chart = chart_of(birth_payload)
    block = saju.topic_focus(chart, "Will I pass the exam?")
    counts = saju.god_counts(chart)
    assert "EXAMS · STUDY · DOCUMENTS" in block
    assert f"인성 (印星) {counts['by_group']['인성']}" in block
    assert f"관성 (官星) {counts['by_group']['관성']}" in block
    assert " Scholar stars:" in block
    assert ("文昌" in block) or ("no 文昌 or 學堂" in block)


def test_a_health_question_gets_the_thin_element_the_climate_and_the_hard_months(birth_payload):
    chart = chart_of(birth_payload)
    block = saju.topic_focus(chart, "How is my health?")
    assert "HEALTH · ENERGY · THE BODY" in block
    assert chart["weakest_element"] in block
    assert chart["dominant_element"] in block
    assert "Climate it was born into" in block
    assert "press on the Day branch" in block


def test_a_question_with_no_subject_gets_the_chart_s_own_three_marks(birth_payload):
    chart = chart_of(birth_payload)
    block = saju.topic_focus(chart, "Tell me about myself")
    assert "WHOLE CHART" in block
    assert chart["day_master"]["hanja"] in block
    assert chart["weakest_element"] in block
    # The ONE decisive month (saju.decisive_month — the same month the free card
    # names, 2026-12-31) is a month of 2027, written as one.
    month = saju.decisive_month(chart, 2027)
    assert month is not None
    assert f"{month['hanja']} " in block and "decisive month" in block


# ---------------------------------------------------------------------------
# 3. The block is fact, and the reader is told how to use it
# ---------------------------------------------------------------------------

def test_the_block_bans_invention_and_lists(birth_payload):
    block = saju.topic_focus(chart_of(birth_payload), "Will I marry?")
    assert "CALCULATED FOR THIS QUESTION (treat as fact)" in block
    assert "never list the block" in block
    lowered = block.lower()
    for banned in ("guaranteed", "definitely", "100%"):
        assert banned not in lowered


def test_every_number_in_the_block_is_one_the_engine_carries(birth_payload):
    chart = chart_of(birth_payload)
    counts = saju.god_counts(chart)
    block = saju.topic_focus(chart, "Money and marriage?")
    # Every god count printed is the count the engine itself holds.
    for group in ("재성", "관성", "식상", "인성"):
        if f"{group} (" in block:
            assert f"{group} ({saju.GROUP_HANJA[group]}) {counts['by_group'][group]}" in block
