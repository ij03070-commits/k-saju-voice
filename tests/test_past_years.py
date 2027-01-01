"""The ten years behind — calculated year by year, and the rules that let them be spoken.

The owner's note (2026-12-15): "과거를 맞추는게 좀약한것 같기도 하고" and then
"소름돋게 고쳐". A reading that only carries the year ahead and the two years just
behind cannot place a stretch the seeker already lived, so every hard year came
back as weather instead of as 2022. The ten years are the same 60-cycle pillars
as 2027, read with the same ten-god and branch rules, so they are calculated here
— and these tests pin both the arithmetic and the exact words the reader is given
so a later edit cannot let it invent a past, or slide back into the old excuse.
"""

from __future__ import annotations

from datetime import datetime

import pytest

import prompts
import saju


def chart_of(payload, concern: str = "general"):
    return saju.build_chart(saju.BirthInput.from_dict(dict(payload, concern=concern)))


# ---------------------------------------------------------------------------
# 1. The decade behind is the same cycle as the year ahead
# ---------------------------------------------------------------------------

def test_the_ten_years_behind_are_ordinary_pillars_of_the_sixty_cycle(birth_payload):
    chart = chart_of(birth_payload)
    years = saju.past_years(chart)
    # The ten years just behind this calendar year (2017–2026 on 2027-01-01).
    first = datetime.now(saju.KST).year - 10
    last = first + 9
    assert [info["year"] for info in years] == list(range(first, last + 1))
    # The pillar is the sixty-cycle arithmetic: (year - 4) % 10 / % 12.
    stems = "甲乙丙丁戊己庚辛壬癸"
    branches = "子丑寅卯辰巳午未申酉戌亥"
    stems_roman = "Jia Yi Bing Ding Wu Ji Geng Xin Ren Gui".split()
    branches_roman = "Zi Chou Yin Mao Chen Si Wu Wei Shen You Xu Hai".split()
    assert years[0]["hanja"] == stems[(first - 4) % 10] + branches[(first - 4) % 12]
    assert years[-1]["hanja"] == stems[(last - 4) % 10] + branches[(last - 4) % 12]
    # The age is the age they reached in that year, not a Korean count.
    assert years[0]["age"] == first - 1990
    assert years[0]["roman"] == (stems_roman[(first - 4) % 10] + " "
                                  + branches_roman[(first - 4) % 12])


def test_a_past_year_is_read_by_the_very_same_rules_as_the_year_ahead(birth_payload):
    chart = chart_of(birth_payload)
    info = saju.past_year(chart, 2022)
    god_en, god_ko = saju.ten_god(chart["day_master"]["stem"], info["stem"])
    assert (info["ten_god"]["english"], info["ten_god"]["korean"]) == (god_en, god_ko)
    for key, pillar in chart["pillars"].items():
        assert info["branch_relations"][key] == saju.branch_relations(info["branch"],
                                                                     pillar["branch"])
        assert info["pillars"][key] == pillar["branch"]
    assert info["stem_meeting"] in ("", "clash", "combine")
    assert info["score"] >= 0


def test_the_decade_bands_carry_the_dates_the_cycle_really_turns_on(birth_payload):
    """대운수 is years *and* months, so the cut can fall inside a calendar year."""
    chart = chart_of(birth_payload)
    bands = saju.daewoon_bands(chart)
    assert bands, "a chart with a gender always has a gate"
    first, second = bands[0], bands[1]
    assert first["from_year"] == int(first["starts"][:4])
    assert first["to_year"] == int(first["ends"][:4])
    # Ten years apart to the day, and the next band opens the day after this one shuts.
    assert (saju.date.fromisoformat(first["ends"]) + saju.timedelta(days=1)).isoformat() == \
        second["starts"]
    assert second["starts"] > first["ends"]
    # The year a band turns is that band's first calendar year, said as a turn.
    info = saju.past_year(chart, int(first["from_year"]))
    assert info["turns_decade"] is True
    assert info["band"]["hanja"] == first["hanja"]


def test_the_year_a_decade_turns_belongs_to_the_decade_it_opens(birth_payload):
    """2016 is in two bands when the turn lands in July; the new one names it."""
    chart = chart_of(birth_payload)
    bands = saju.daewoon_bands(chart)
    turning = next(band for band in bands if band["from_year"] <= 2025 <= band["to_year"])
    year = turning["from_year"]
    info = saju.past_year(chart, year)
    assert info["band"]["hanja"] == turning["hanja"]
    assert info["turns_decade"] is True
    # A year wholly inside the band after it is not a turning year.
    assert saju.past_year(chart, year + 1)["turns_decade"] is False


def test_a_band_is_found_for_every_year_between_birth_and_now(birth_payload):
    chart = chart_of(birth_payload)
    bands = saju.daewoon_bands(chart)
    for year in (2016, 2019, 2022, 2025):
        band = saju._daewoon_band_in(bands, year)
        assert band, year
        assert band["from_year"] <= year <= band["to_year"]


def test_a_year_before_the_first_band_still_reads_and_says_so():
    """A young chart has no decade yet; the block must not pretend otherwise."""
    chart = chart_of({"calendar": "solar", "year": 2022, "month": 3, "day": 3,
                      "time_known": False, "gender": "female", "tz_offset": 9})
    years = saju.past_years(chart)
    # From the birth year to last calendar year (2022–2026 on 2027-01-01).
    last = datetime.now(saju.KST).year - 1
    assert [info["year"] for info in years] == list(range(2022, last + 1))
    assert all(info["band"] is None for info in years)
    block = saju.past_years_context(chart)
    assert "no cycle has turned yet" in block and "대운수" in block


# ---------------------------------------------------------------------------
# 2. Which years moved the chart — ranked, and never invented
# ---------------------------------------------------------------------------

def test_the_sharpest_years_are_the_ones_that_met_the_day_branch(birth_payload):
    chart = chart_of(birth_payload)
    ranked = saju.past_movements(chart, top=3)
    assert ranked, "a decade of ten pillars always meets a chart somewhere"
    day_hits = [info for info in ranked
                if any(kind in ("clash", "punishment", "harm", "same branch")
                       for kind in info["kinds"].get("day", []))]
    assert day_hits, "the day branch outranks every other pillar"
    scores = [info["score"] for info in ranked]
    assert scores == sorted(scores, reverse=True)


def test_a_quiet_year_is_left_out_instead_of_dressed_up():
    """A year that met nothing is not ranked, and the block says "no meeting"."""
    chart = chart_of({"calendar": "solar", "year": 1960, "month": 8, "day": 15,
                      "time_known": False, "gender": "male", "tz_offset": 9})
    quiet = saju.past_year(chart, 2017)
    assert quiet["score"] == 0 and quiet["stem_meeting"] == ""
    assert all(not kinds for kinds in quiet["kinds"].values())
    assert saju.past_movements(chart, count=1, through=2017) == []
    assert "2017 丁酉 (火/金), age 57: 丁 식신 · no meeting" in saju.past_years_context(chart)


def test_the_sharp_mark_names_one_thing_not_a_list(birth_payload):
    chart = chart_of(birth_payload)
    for info in saju.past_years(chart):
        mark = saju._past_sharp_mark(info) if info["score"] else ""
        assert "·" not in mark


# ---------------------------------------------------------------------------
# 3. The words the model is given
# ---------------------------------------------------------------------------

def test_the_paid_prompt_carries_the_ten_years_year_by_year(birth_payload):
    chart = chart_of(birth_payload)
    block = saju.past_years_context(chart)
    first = datetime.now(saju.KST).year - 10
    last = first + 9
    assert f"## THE TEN YEARS BEHIND, {first}–{last}" in block
    for info in saju.past_years(chart):
        assert f"{info['year']} {info['hanja']}" in block
    assert "Sharpest movements, ranked:" in block
    # The permission, and the one limit that keeps it honest.
    assert "Place ONE of these when a past stretch matters" in block
    assert "Never say what happened, never list three" in block
    paid = saju.prompt_context(chart)
    assert block in paid
    assert paid.index("## THE TEN YEARS BEHIND") > paid.index("## 대운 (10-year luck cycles")


def test_the_year_they_are_standing_in_is_named_too(birth_payload):
    """The current year is mostly spent, and it is the one they ask about."""
    from datetime import datetime

    chart = chart_of(birth_payload)
    this_year = datetime.now(saju.KST).year
    block = saju.past_years_context(chart)
    line = next(line for line in block.splitlines() if "(this year so far)" in line)
    assert str(this_year) in line
    # The decade it stands in is named in the header, so the turning decade is
    # never spoken of without its characters.
    band = saju.past_year(chart, this_year)["band"]
    assert band["hanja"] in block.splitlines()[1]


def test_the_free_preview_carries_the_two_sharpest_years_only(birth_payload):
    chart = chart_of(birth_payload)
    short = saju.past_short_context(chart)
    assert "## PAST YEARS THAT MOVED THIS CHART" in short
    lines = [line for line in short.splitlines() if line.startswith("  - ")]
    assert len(lines) == 2
    demo = saju.prompt_context(chart, demo=True)
    assert short in demo
    # The paid block's ten lines stay out of the sixty-second prompt.
    assert "THE TEN YEARS BEHIND" not in demo


def test_the_old_excuse_no_longer_covers_a_past_year():
    text = prompts.build_master_instructions(chart_of(
        {"calendar": "solar", "year": 1990, "month": 5, "day": 5, "time_known": False,
         "gender": "female", "tz_offset": 9}))
    flat = " ".join(text.split())
    assert "THE TEN YEARS BEHIND is the calendar for the years they have lived" in flat
    assert 'never answer a past year with "the calendar for that stretch is not in this reading"' in flat
    # The rule that answered a past year from the decade alone is now the failure.
    assert "never read a past year from the 대운 alone" in flat


def test_the_sharp_line_is_asked_for_and_kept_kind():
    flat = " ".join(prompts.MASTER_INSTRUCTIONS.split())
    assert "# The line that lands (촌철살인)" in flat
    assert "eight to sixteen words" in flat
    assert "Sharp is precision, not injury" in flat
    assert "the one true line is the reading" in flat
    # Kind saju and the no-fear line are not weakened by the sharper register.
    assert "Never sell fear" in flat
    assert "no prediction of death, illness, accident or disaster" in flat


def test_the_written_report_knows_the_years_behind():
    system = " ".join(prompts.build_report_system().split())
    assert "THE TEN YEARS BEHIND" in system
    assert "at most one past year" in system
    assert "촌철살인" in system
    user = " ".join(prompts.build_report_prompt(
        chart_of({"calendar": "solar", "year": 1990, "month": 5, "day": 5,
                  "time_known": False, "gender": "female", "tz_offset": 9}), "").split())
    assert "THE TEN YEARS BEHIND are the calendar for where they have been" in user


def test_the_free_question_may_name_one_past_year():
    flat = " ".join(prompts.DEMO_CHAT_NOTE.split())
    assert "PAST YEARS THAT MOVED THIS CHART" in flat
    assert 'why was that year so hard?' in flat
    assert "never what happened to them" in flat
    # No fixed year sits in the note as an example: the free answer used to end
    # every reading with the same 2022, whatever the visitor had asked.
    assert "2022" not in flat


def test_movement_never_becomes_a_prediction(birth_payload):
    """A past year is a fact about the calendar; the block never says what it brought."""
    chart = chart_of(birth_payload)
    block = saju.past_years_context(chart)
    for word in ("died", "divorce", "accident", "lost your", "you were fired"):
        assert word not in block.lower()
    # And the same temperature keeps the same chart answering the same way: the
    # master writes at 0.0, so a question asked twice is not thought twice.
    import inspect

    import realtime
    assert inspect.signature(realtime.chat_reply).parameters["temperature"].default == 0.0
    assert inspect.signature(
        realtime.chat_reply_stream).parameters["temperature"].default == 0.0
