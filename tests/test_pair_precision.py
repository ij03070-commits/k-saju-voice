"""Two charts, read precisely: the stems, the spouse palaces, and each other's 용신.

The owner approved a deeper pair reading on 2026-12-15. The engine already knew
the day masters and the spouse palaces; what it adds here is the classical mark
nobody had calculated — whether the other person's day master *is* this person's
spouse star (재성 for a man, 관성 for a woman) — plus the element each carries that
answers the other's 용신, said as a fact in the pair block the reader reads.
"""

from __future__ import annotations

import pytest

import saju


def chart_of(**kwargs):
    data = {"calendar": "solar", "year": 1990, "month": 5, "day": 5, "leap": False,
            "time_known": True, "hour": 14, "minute": 30, "gender": "female",
            "tz_offset": 9}
    data.update(kwargs)
    return saju.build_chart(saju.BirthInput.from_dict(data))


# ---------------------------------------------------------------------------
# 1. The spouse star across the pair
# ---------------------------------------------------------------------------

def test_a_mans_wife_star_is_the_element_he_controls():
    # 庚 is Metal, and Metal controls Wood: a woman whose day master is Wood is
    # his 재성, the spouse star standing in a day master.
    man = {"day_master": {"hanja": "庚", "element": "Metal"}, "input": {"gender": "male"}}
    woman = {"day_master": {"hanja": "甲", "element": "Wood"}, "input": {"gender": "female"}}
    mark = saju.pair_spouse_stars(man, woman)
    assert mark["a_element"] == "Wood"
    assert mark["partner_as_spouse_star"] is True
    assert "재성" in mark["line"]


def test_a_womans_husband_star_is_the_element_that_controls_her():
    # 丁 is Fire, and Water controls Fire: a man whose day master is Water is her 관성.
    woman = {"day_master": {"hanja": "丁", "element": "Fire"}, "input": {"gender": "female"}}
    man = {"day_master": {"hanja": "壬", "element": "Water"}, "input": {"gender": "male"}}
    mark = saju.pair_spouse_stars(woman, man)
    assert mark["a_element"] == "Water"
    assert mark["partner_as_spouse_star"] is True
    assert "관성" in mark["line"]


def test_a_pair_without_the_mark_says_so_instead_of_inventing_one():
    a = {"day_master": {"hanja": "庚", "element": "Metal"}, "input": {"gender": "male"}}
    b = {"day_master": {"hanja": "戊", "element": "Earth"}, "input": {"gender": "female"}}
    mark = saju.pair_spouse_stars(a, b)
    assert mark["partner_as_spouse_star"] is False
    assert "neither day master is the other's spouse star" in mark["line"]


# ---------------------------------------------------------------------------
# 2. The two relations the pair hangs on
# ---------------------------------------------------------------------------

def test_the_day_master_pair_reads_combination_and_clash():
    combine = saju.day_master_pair("甲", "己")
    assert combine["kind"] == "combine" and "Earth" in combine["english"]
    clash = saju.day_master_pair("甲", "庚")
    assert clash["kind"] == "clash"


def test_the_spouse_palaces_read_six_combination_trine_clash_punishment_and_harm():
    assert saju.day_branch_pair("子", "丑")["kind"] == "six-combination"
    assert saju.day_branch_pair("寅", "午")["kind"] == "trine"
    assert saju.day_branch_pair("子", "午")["kind"] == "clash"
    assert saju.day_branch_pair("寅", "巳")["kind"] in ("punishment", "harm")
    assert saju.day_branch_pair("卯", "辰")["kind"] == "harm"


# ---------------------------------------------------------------------------
# 3. What the reader is handed
# ---------------------------------------------------------------------------

def test_the_pair_block_carries_the_spouse_star_line():
    a = chart_of(gender="female", year=1988, month=11, day=2, time_known=False, hour=None,
                 minute=None)
    b = chart_of(gender="male", year=1990, month=5, day=5)
    compat = saju.build_compatibility(a, b)
    assert "spouse_star" in compat and compat["spouse_star"]["line"]
    context = saju.compatibility_context(compat)
    assert "Spouse star across the pair:" in context
    assert compat["spouse_star"]["line"].split(": ", 1)[-1] in context


def test_the_pair_block_names_the_element_each_answers_in_the_other():
    a = chart_of(gender="female", year=1988, month=11, day=2, time_known=False, hour=None,
                 minute=None)
    b = chart_of(gender="male", year=1990, month=5, day=5)
    compat = saju.build_compatibility(a, b)
    context = saju.compatibility_context(compat)
    gifts = compat["elements"]
    if gifts["a_to_b"]["gives"]:
        assert "supplies" in context
    if gifts["shared_yongsin"]:
        assert "Both charts ask for" in context
    # The harmony figure is the sum of the stated relations, never a verdict.
    assert "never a verdict" in context


def test_the_love_focus_of_a_pair_carries_the_spouse_star_when_it_exists():
    a = chart_of(gender="male", year=1990, month=5, day=5)
    b = chart_of(gender="female", year=1991, month=8, day=20)
    block = saju.topic_focus(a, "Will we marry?", partner_chart=b)
    assert "LOVE · MARRIAGE" in block
    if saju.pair_spouse_stars(a, b)["partner_as_spouse_star"]:
        assert "Spouse star across the pair" in block
