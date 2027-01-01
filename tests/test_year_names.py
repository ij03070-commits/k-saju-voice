"""2026 丙午 and 2027 丁未: the year and the month that share a name.

The live test on 2026-12-15 answered with "this year's 丙午" and then put
"6 June to 7 July 2027" on it. Both statements exist in the engine — 2026 is 丙午
as a year, and 丙午 is the month inside 2027 from 6 June — so the fix is naming:
the months carry the year they fall in, the year block says which two characters
are a year and which are only a month, and no prompt can call a month a year.
"""

from __future__ import annotations

from datetime import date, datetime

import pytest

import prompts
import saju


def _this_and_next():
    """The two year names the guard carries on the day the prompt is built."""
    this_year = datetime.now(saju.KST).year
    this_pillar = prompts.year_pillar(this_year)["hanja"]
    next_pillar = prompts.year_pillar(this_year + 1)["hanja"]
    return this_year, this_pillar, next_pillar


def chart_of(payload):
    return saju.build_chart(saju.BirthInput.from_dict(dict(payload)))


# ---------------------------------------------------------------------------
# 1. The engine marks the month that borrows a year's name
# ---------------------------------------------------------------------------

def test_the_june_month_of_2027_is_marked_as_the_2026_year_s_namesake():
    months = saju.sewoon_months(2027)
    june = next(month for month in months if month["starts"] == "2027-06-06")
    assert june["hanja"] == "丙午"
    assert june["shares_year_name"] == [2026]
    # 2027's own year pillar appears as a month too, and is marked as its own.
    july = next(month for month in months if month["starts"] == "2027-07-07")
    assert july["hanja"] == "丁未"
    assert 2027 in july["shares_year_name"]


def test_a_month_that_shares_no_year_name_is_not_marked():
    months = saju.sewoon_months(2027)
    for month in months:
        if month["hanja"] not in ("丙午", "丁未", "戊申"):
            assert month["shares_year_name"] == [], month


def test_the_month_block_says_a_month_is_never_a_year(birth_payload):
    block = saju.sewoon_month_context(chart_of(birth_payload))
    assert "2027 as a year is 丁未" in block
    assert "a MONTH pillar, never a year of" in block
    assert "2026 is 丙午 as a year" in block
    assert "a MONTH, not the 2026 丙午 year" in block
    assert "this year's 丙午" not in block


# ---------------------------------------------------------------------------
# 2. The prompt's year names
# ---------------------------------------------------------------------------

def test_the_guard_names_this_year_and_next_by_their_pillars():
    guard = prompts.year_name_guard(date(2026, 12, 15))
    assert "2026 丙午 is the YEAR running now" in guard
    assert "2027 丁未 is next" in guard
    assert "If 丙午 appears as a month inside 2027" in guard
    assert "6 June 2027 to 7 July 2027" in guard
    assert "never \"this year's 丙午\"" in guard
    assert "never a 2026 date on it" in guard
    assert "Always name a month as a month" in guard


def test_the_guard_is_right_in_another_year_too():
    guard = prompts.year_name_guard(date(2027, 3, 1))
    assert "2027 丁未 is the YEAR running now" in guard
    assert "2028 戊申 is next" in guard
    # 2027's own 丁未 month is not called a year of 2028's name.
    assert "this year's 丁未" not in guard


def test_the_date_block_carries_the_guard_in_both_lengths():
    for brief in (True, False):
        text = prompts.date_context(date(2026, 12, 15), brief=brief)
        assert "# Year names — a month is never a year" in text
        assert "2026 丙午 is the YEAR running now" in text


def test_the_free_chat_prompt_carries_both_names_and_the_ban(birth_payload):
    this_year, this_pillar, next_pillar = _this_and_next()
    text = prompts.build_demo_chat_instructions(chart_of(birth_payload),
                                               question="When is my turning point?")
    assert f"{this_year} {this_pillar} is the YEAR running now" in text
    assert f"{this_year + 1} {next_pillar} is next" in text
    # The month that borrows a year's name is never called by it. Whichever
    # pillar that is, the guard names it inside a month of today's calendar year
    # (丙午 in 2026, 戊申 in 2027) and forbids "this year's <pillar>".
    namesake_month = next_pillar if f"If {next_pillar} appears as a month inside {this_year}" in text else this_pillar
    assert f"never \"this year's {namesake_month}\"" in text
    # And the year block still names 2027's own pillar.
    assert "THE 2027 YEAR PILLAR" in text


def test_the_paid_prompt_carries_it_too(birth_payload):
    this_year, this_pillar, next_pillar = _this_and_next()
    text = prompts.build_master_instructions(chart_of(birth_payload),
                                             question="What about 2027?")
    assert f"{this_year} {this_pillar} is the YEAR running now" in text
    assert f"never a {this_year + 1} date on it" in text
