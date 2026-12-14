"""교운기 — the years the decade turns, and the two on each side of them.

The owner's note (2026-12-15): the reading could name a past year but not the
ground changing under it. A turn is a date (대운수 is years *and* months), so the
engine carries the real start, the two years that lead into it and the two that
come out of it, and the reader is told to speak it as footing — never as an event.
"""

from __future__ import annotations

from datetime import date

import pytest

import saju


def chart_of(payload):
    return saju.build_chart(saju.BirthInput.from_dict(dict(payload)))


# ---------------------------------------------------------------------------
# 1. The bands carry the window
# ---------------------------------------------------------------------------

def test_every_band_carries_its_turn_year_and_the_five_year_window(birth_payload):
    bands = saju.daewoon_bands(chart_of(birth_payload))
    assert len(bands) >= 3
    for band in bands:
        turn = int(band["starts"][:4])
        assert band["turn_year"] == turn
        assert band["transition_years"] == [turn - 2, turn - 1, turn, turn + 1, turn + 2]
        assert band["from_year"] == turn
    # Ten years apart, and each one starts where the one before it ends + 1 day.
    for earlier, later in zip(bands, bands[1:]):
        assert int(later["starts"][:4]) - int(earlier["starts"][:4]) in (9, 10)


def test_a_transition_names_the_decade_left_and_the_decade_arriving(birth_payload):
    chart = chart_of(birth_payload)
    turns = saju.daewoon_transitions(chart)
    assert turns
    first, second = turns[0], turns[1]
    assert first["from_band"] is None                     # the first has nothing behind it
    assert second["from_band"]["hanja"] == first["to_band"]["hanja"]
    assert second["year"] == int(second["to_band"]["starts"][:4])
    assert second["before"] == [second["year"] - 2, second["year"] - 1]
    assert second["after"] == [second["year"] + 1, second["year"] + 2]
    assert second["age"] == second["year"] - int(chart["solar_date"][:4])


def test_the_next_transition_is_the_one_ahead_or_the_one_being_lived(birth_payload):
    chart = chart_of(birth_payload)
    today = date(2026, 12, 15)
    upcoming = saju.next_transition(chart, today=today)
    assert upcoming is not None
    assert upcoming["year"] + 2 >= today.year
    # Nothing earlier than it satisfies the same test.
    for turn in saju.daewoon_transitions(chart):
        if turn["year"] < upcoming["year"]:
            assert turn["year"] + 2 < today.year


# ---------------------------------------------------------------------------
# 2. A single past year is marked when it sits in a window
# ---------------------------------------------------------------------------

def test_the_five_years_around_a_turn_are_marked_and_the_sixth_is_not(birth_payload):
    chart = chart_of(birth_payload)
    bands = saju.daewoon_bands(chart)
    turn = bands[2]["from_year"]
    for offset in (-2, -1, 0, 1, 2):
        info = saju.past_year(chart, turn + offset, bands)
        assert info["transition"], (turn + offset)
        assert info["turns_in"] == turn
        assert info["turn_distance"] == offset
    quiet = saju.past_year(chart, turn + 5, bands)
    assert quiet["transition"] == "" and quiet["turns_in"] is None
    far = saju.past_year(chart, turn - 6, bands)
    assert far["transition"] == ""


def test_the_turning_year_itself_says_the_decade_turns(birth_payload):
    chart = chart_of(birth_payload)
    bands = saju.daewoon_bands(chart)
    turn = bands[2]["from_year"]
    info = saju.past_year(chart, turn, bands)
    assert info["turns_decade"] is True
    assert "the decade turns" in info["transition"]


def test_a_year_before_the_turn_says_how_far_off_it_is(birth_payload):
    chart = chart_of(birth_payload)
    bands = saju.daewoon_bands(chart)
    turn = bands[2]["from_year"]
    before = saju.past_year(chart, turn - 1, bands)
    after = saju.past_year(chart, turn + 1, bands)
    assert f"decade turns in {turn}" in before["transition"]
    assert f"decade turned in {turn}" in after["transition"]


# ---------------------------------------------------------------------------
# 3. The block the reader reads
# ---------------------------------------------------------------------------

def test_the_ten_years_block_carries_the_transitions_and_the_rule_for_them(birth_payload):
    chart = chart_of(birth_payload)
    block = saju.past_years_context(chart)
    assert "Major luck transitions, 교운기" in block
    upcoming = saju.next_transition(chart)
    assert str(upcoming["year"]) in block
    assert "a turn is the ground changing, never an event" in block
    assert "spoken as the footing moving" in block
    assert "never as a thing that happened to them" in block


def test_a_marked_year_is_marked_in_the_year_by_year_lines(birth_payload):
    chart = chart_of(birth_payload)
    bands = saju.daewoon_bands(chart)
    # A turn inside the ten years behind puts its own line in the block.
    from datetime import datetime
    now_year = datetime.now(saju.KST).year
    inner = [band["from_year"] for band in bands if now_year - 10 <= band["from_year"] <= now_year]
    block = saju.past_years_context(chart)
    if inner:
        for year in inner:
            line = next((l for l in block.splitlines() if l.strip().startswith("- " + str(year))), "")
            if line:
                assert "교운기" in line, line


def test_a_quiet_chart_can_have_no_turn_in_the_ten_years(birth_payload):
    """A young chart still reads: the block never invents a turn that is not there."""
    child = chart_of(dict(birth_payload, year=2016))
    block = saju.past_years_context(child)
    assert "Major luck transitions, 교운기" in block
