"""The period a question names, and the questions a visitor tests the reader with.

The owner's test on 2026-12-15 was a sentence, not a feature request: "내가
어릴때 교통사고를 당했어. 7세에. 근데 못맞추네" — the reading carried the year ahead
and the ten years behind, so 1980 was simply not in front of the model. These
tests hold the four things that came out of it:

  * the year, the age and the life stage a question names are calculated, both
    counts of a Korean age included, and carried into the prompt as fact;
  * a completed three-way punishment (三刑 寅巳申 · 丑戌未) is named apart from an
    ordinary 刑, because that is the year a body or the ground takes a knock;
  * the whole life is scanned, birth to now, when the visitor asks the reader to
    guess their past — the three years that moved it most;
  * the family and work questions a 점집 visitor arrives with (ancestors,
    childhood, parents, siblings, children, in-laws, relatives, job, spouse) each
    open a calculated block, hidden stems included.

The chart used throughout is the owner's own (lunar 1973-01-12, 09:00: 癸丑 甲寅
辛巳 癸巳), because it is the one the complaint came from: 寅 and 巳 already sit
in the month and the day, so 1980 庚申 completes 寅巳申 — the year he was seven
by the count that starts at birth.
"""

from __future__ import annotations

import datetime

import pytest

import prompts
import saju

OWNER = {"calendar": "lunar", "year": 1973, "month": 1, "day": 12,
         "time_known": True, "hour": 9, "minute": 0, "gender": "male"}
# No birth time: three pillars, so the children block must say so once.
OWNER_NO_TIME = {"calendar": "lunar", "year": 1973, "month": 1, "day": 12,
                 "time_known": False, "gender": "male"}
# A woman's chart of the same era, for the child star and the in-law reading.
WOMAN = {"calendar": "solar", "year": 1979, "month": 6, "day": 20,
         "time_known": True, "hour": 14, "minute": 0, "gender": "female"}


def chart_of(payload: dict) -> dict:
    return saju.build_chart(saju.BirthInput.from_dict(dict(payload)))


@pytest.fixture()
def owner() -> dict:
    return chart_of(OWNER)


# ---------------------------------------------------------------------------
# The year, the age, the stage
# ---------------------------------------------------------------------------


def test_a_korean_age_names_both_counts_of_the_year(owner):
    """\"7세\" is 1979 on one count and 1980 on the other, so both are calculated.

    A Korean speaker who says seven may mean the count that starts at one or the
    one on the birth certificate. Choosing one and being wrong by a year is the
    difference between showing the reader caught it and showing they did not.
    """
    period = saju.asked_periods(owner, "내가 어릴때 교통사고를 당했어. 7세에. 근데 못맞추네")
    assert period["ages"] == [7]
    assert period["years"] == [1979, 1980]


def test_an_english_age_is_read_the_same_way(owner):
    for question in ("I had an accident at age 7", "when I was 7 my family moved",
                     "at 7 years old I got hurt", "age 7 was the year"):
        period = saju.asked_periods(owner, question)
        assert period["years"] == [1979, 1980], question


def test_a_four_digit_year_is_read_and_a_birth_before_the_person_is_not(owner):
    assert saju.asked_periods(owner, "1979년에 무슨 일이 있었어")["years"] == [1979]
    assert saju.asked_periods(owner, "What happened in 1980?")["years"] == [1980]
    # Before the birth and beyond today: not a year this person lived.
    assert saju.asked_periods(owner, "in 1932 and in 2029")["years"] == []
    # "1990s" is a decade, read by the stage words, never as the year 1990.
    assert saju.asked_periods(owner, "the 1990s were hard")["years"] == []


def test_the_asked_year_carries_the_three_way_punishment(owner):
    """1980 庚申 with 寅 month and 巳 day is 寅巳申 완성 — the accident year.

    The engine already named the 沖 and the 刑 pair by pair; without the triple the
    sharpest mark of that year read as an ordinary punishment, which is exactly
    what the owner meant by "못맞추네".
    """
    info = saju.past_year(owner, 1980)
    assert info["hanja"] == "庚申"
    assert [item["triple"] for item in info["triples"]] == ["寅巳申"]
    assert set(info["triples"][0]["pillars"]) == {"month", "day", "hour"}
    block = saju.asked_years_context(owner, "I got hurt at age 7")
    assert "ASKED PERIOD" in block
    assert "1980 庚申" in block and "三刑 寅巳申" in block
    # Both counts of seven are in the block, and the decade the year fell in.
    assert "1979 己未" in block and "대운" in block


def test_a_triple_is_never_invented(owner):
    """1981 辛酉 completes nothing: the absences are facts too."""
    assert saju.past_year(owner, 1981)["triples"] == []
    assert "三刑" not in saju._past_line(saju.past_year(owner, 1981))


def test_the_other_triple_completes_too():
    """丑戌未 — the earth set — with the year branch as the third piece."""
    chart = chart_of({"calendar": "solar", "year": 1990, "month": 5, "day": 5,
                      "time_known": True, "hour": 10, "minute": 0, "gender": "male"})
    branches = {key: pillar["branch"] for key, pillar in chart["pillars"].items()}
    if set(branches.values()) >= {"丑", "戌"}:
        year = next(year for year in range(1991, 2027)
                    if saju._year_hanja(year)[1] == "未")     # any 未 year
        assert saju.past_year(chart, year)["triples"], branches
    # A chart with none of a triple's branches never reports one.
    assert saju.past_year(chart, 2021)["triples"] == []


def test_a_life_stage_is_read_as_the_years_that_moved_most(owner):
    """"어릴 때" and "childhood" are the same stretch, and it has an inside order."""
    for question in ("How was my childhood?", "어릴 때 어땠어?", "as a kid, what was it like?"):
        period = saju.asked_periods(owner, question)
        assert [stage["key"] for stage in period["stages"]] == ["childhood"], question
        assert period["stages"][0]["from_year"] == 1973
        assert period["stages"][0]["to_year"] == 1985
    block = saju.asked_years_context(owner, "어릴 때 어땠어?")
    assert "childhood (age 0–12, 1973–1985)" in block
    # The sharpest year of the stretch is in it: the 1980 triple.
    assert "1980 庚申" in block


def test_a_decade_stage_names_the_decade_it_covers(owner):
    twenties = saju.asked_periods(owner, "my twenties were hard")["stages"]
    assert [stage["key"] for stage in twenties] == ["twenties"]
    assert (twenties[0]["from_year"], twenties[0]["to_year"]) == (1993, 2002)
    assert saju.asked_periods(owner, "20대 때 어떻게 지냈어")["stages"][0]["key"] == "twenties"
    assert saju.asked_periods(owner, "30대는 어땠어")["stages"][0]["key"] == "thirties"


def test_a_quiet_stretch_says_so_instead_of_inventing_a_year(owner, monkeypatch):
    """A stretch with no meeting in it must be said plain, never given a drama."""
    monkeypatch.setattr(saju, "past_year",
                        lambda chart, year, bands=None: {"score": 0, "year": year, "age": 0})
    block = saju.asked_years_context(owner, "my childhood")
    assert "ASKED PERIOD" in block
    assert "no year in it makes a clash, punishment, three-way punishment" in block
    assert "never invent one" in block
    # And the real chart does build years for the same question.
    monkeypatch.undo()
    real = saju.asked_years_context(owner, "my childhood")
    assert "never invent one" not in real and "庚" in real


def test_no_period_means_no_block(owner):
    # A year still ahead is not a period the block calculates (the window ends
    # at this calendar year), so the year after this one stands in for "a year
    # that is no period".
    future = datetime.datetime.now(saju.KST).year + 1
    assert saju.asked_years_context(owner, f"What does {future} hold for money?") == ""
    assert saju.asked_years_context(owner, "") == ""
    assert "ASKED PERIOD" not in saju.prompt_context(owner)


# ---------------------------------------------------------------------------
# The whole life, when the visitor asks the reader to guess
# ---------------------------------------------------------------------------


def test_the_whole_life_is_scanned_when_the_past_is_challenged(owner):
    """"When was the hardest year?" is not a question about the last decade."""
    points = saju.life_turning_points(owner)
    assert len(points) == saju.TURNING_POINTS
    years = [item["year"] for item in points]
    # 1980 (the accident, 三刑) is one of the three years this life turns on.
    assert 1980 in years, years
    # They are spaced, so one event is not counted three times.
    for first, second in zip(sorted(years), sorted(years)[1:]):
        assert second - first >= 1
    # Every point carries what a reader needs to say it: pillar, age, decade.
    for item in points:
        assert item["hanja"] and item["age"] >= 0
        assert item["band"] and item["band"]["hanja"]


def test_the_turning_point_block_opens_only_for_a_probe(owner):
    probe = saju.turning_points_context(owner, "When was the hardest year of my life?")
    assert "TURNING POINTS OF THE WHOLE LIFE" in probe
    assert "1980 庚申" in probe
    for question in ("언제 제일 힘들었어?", "Guess my past", "내 과거 맞혀봐",
                     "when did my life shake?"):
        assert "TURNING POINTS" in saju.turning_points_context(owner, question), question
    # A question about the year ahead does not pay for a scan of 1979.
    assert saju.turning_points_context(owner, "What does 2027 bring for money?") == ""


def test_the_scan_starts_after_the_birth_year(owner):
    """The year of the birth is the natal chart itself, never a turning point."""
    points = saju.life_turning_points(owner, top=12, gap=1)
    assert all(item["year"] > 1973 for item in points)
    assert all(item["year"] <= datetime.datetime.now().year for item in points)


# ---------------------------------------------------------------------------
# The eight questions a 점집 visitor arrives with
# ---------------------------------------------------------------------------


PROBES = (
    ("When was the hardest year of my life?", "turning"),
    ("How was my childhood?", "period"),
    ("Read my personality — what do I hide?", "self"),
    ("Guess what I am worried about right now", "general"),
    ("Have I changed jobs or moved a lot?", "career"),
    ("Why do my relationships always fail?", "love"),
    ("Tell me about my parents and my siblings", "parents"),
    ("How will things go with my children?", "children"),
    ("What about my in-laws and relatives?", "family"),
    ("Tell me about my ancestors and the house I came from", "roots"),
)


@pytest.mark.parametrize("question,topic", PROBES)
def test_every_probe_opens_a_calculated_block(owner, question, topic):
    """Each one gets marks, never a refusal and never an empty prompt."""
    if topic == "turning":
        assert "TURNING POINTS OF THE WHOLE LIFE" in saju.turning_points_context(owner, question)
    elif topic == "period":
        assert "ASKED PERIOD" in saju.asked_years_context(owner, question)
    else:
        if topic == "general":
            assert saju.question_topics(question) == []
        else:
            assert topic in saju.question_topics(question), (question, saju.question_topics(question))
    text = saju.topic_focus(owner, question)
    assert "TOPIC FOCUS" in text
    assert "treat as fact" in text
    # The block is never empty of letters: a day master, a star or a date.
    assert "Day master" in text or "日" in text or ":" in text


def test_the_parents_block_names_the_month_palace_and_the_three_stars(owner):
    text = saju.topic_focus(owner, "Tell me about my parents and my siblings")
    assert "부모·형제궁" in text
    assert "Mother star (인성" in text and "Father star (재성" in text
    assert "비겁" in text
    # Hidden stems are read too: a star can be buried in the month branch.
    assert "지장간" in text and "藏" in text


def test_the_children_block_reads_the_hour_and_says_when_it_is_missing(owner):
    with_hour = saju.topic_focus(owner, "How will things go with my children?")
    assert "자녀궁" in with_hour
    assert "관성 (官星" in with_hour            # a man's child star
    without = chart_of(OWNER_NO_TIME)
    missing = saju.topic_focus(without, "How will things go with my children?")
    assert "no Hour pillar" in missing and "child star alone" in missing
    woman = saju.topic_focus(chart_of(WOMAN), "Will I have children?")
    assert "식상 (食傷" in woman               # a woman's child star


def test_the_family_block_reads_the_bed_and_the_in_law_house(owner):
    text = saju.topic_focus(owner, "What about my in-laws and relatives?")
    assert "배우자궁" in text
    assert "시댁" in text or "처가" in text
    assert "Relatives and the support of people" in text
    assert "지장간" in text


def test_the_career_block_reads_the_structure_the_gods_and_the_stars(owner):
    text = saju.topic_focus(owner, "Have I changed jobs or moved a lot?")
    for mark in ("Structure (격국)", "용신", "식상", "관성", "재성", "驛馬", "華蓋"):
        assert mark in text, mark
    assert "Employment or one's own business" in text


def test_the_roots_block_reads_the_year_pillar_and_the_first_decade(owner):
    text = saju.topic_focus(owner, "Tell me about my ancestors and the house I came from")
    assert "조상·초년" in text
    assert "초년 대운" in text
    assert "지장간" in text


def test_the_self_block_opens_the_stems_hidden_under_the_day(owner):
    text = saju.topic_focus(owner, "Read my personality — what do I hide?")
    assert "THE SELF" in text
    assert "지장간" in text and "day 巳" in text


# ---------------------------------------------------------------------------
# The prompt: the blocks ride along, and the notes say what to do with them
# ---------------------------------------------------------------------------


def test_the_prompt_carries_the_asked_year_and_the_rule_around_it(owner):
    question = "I had a car accident when I was 7. You could not catch it."
    text = prompts.build_master_instructions(owner, question=question)
    assert "ASKED PERIOD" in text and "1980 庚申" in text
    assert prompts.ASKED_PERIOD_NOTE in text
    assert "Never invent" in text and "three-way punishment" in text
    # The ban the owner asked for: a level of meaning, never a named event.
    assert "No disease, no accident type, no name" in text


def test_the_free_chat_carries_the_same_year(owner):
    """The free room is where the owner tests it, so the block is there too."""
    text = prompts.build_demo_chat_instructions(
        owner, question="내가 어릴때 교통사고를 당했어. 7세에. 근데 못맞추네")
    assert "ASKED PERIOD" in text and "三刑 寅巳申" in text
    assert prompts.DEMO_PROBE_NOTE in text


def test_the_prompt_keeps_the_same_question_answering_the_same_way(owner):
    """A cached answer is keyed on the prompt, so the blocks must be deterministic."""
    question = "When was the hardest year of my life?"
    first = prompts.build_master_instructions(owner, question=question)
    second = prompts.build_master_instructions(owner, question=question)
    assert first == second
    assert "TURNING POINTS OF THE WHOLE LIFE" in first


def test_the_temperature_and_the_cache_are_untouched():
    """The consistency fix of 2026-12-15 stands: 0.0 and one answer per question."""
    import chatcache

    assert "temperature" in open("realtime.py", encoding="utf-8").read()
    assert "0.0" in open("realtime.py", encoding="utf-8").read()
    assert hasattr(chatcache, "put") and hasattr(chatcache, "get")
