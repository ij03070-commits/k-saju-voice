"""형(刑)·충(沖)·해(害) and 사고수: answered with a date, never refused.

The owner's note (2026-12-12): "사주는 그럭저럭 잘 보는데 형충 이런건 못보나? 사고
같은거". The engine had always calculated the clashes; the reader had been told not
to sell fear, so a clash question came back as "not much" — or, worse, with a trine
month (one that opens) named as the dangerous one. These tests hold both halves:
the answer is given, and the fear is still not sold.
"""

from __future__ import annotations

import prompts
import saju

OWNER_BIRTH = {"calendar": "lunar", "year": 1973, "month": 1, "day": 12,
               "time_known": False, "gender": "male", "concern": "general"}
FULL_BIRTH = {"calendar": "solar", "year": 1990, "month": 5, "day": 5, "leap": False,
              "time_known": True, "hour": 14, "minute": 30, "gender": "female",
              "tz_offset": 9, "concern": "love"}
PARTNER_BIRTH = {"calendar": "solar", "year": 2007, "month": 9, "day": 14,
                 "time_known": False, "gender": "female", "concern": "love"}


def chart_of(payload):
    return saju.build_chart(saju.BirthInput.from_dict(payload))


def flat(text: str) -> str:
    return " ".join(text.split())


def hard_months(chart):
    """The 2027 months that meet the Day branch as a clash, harm or punishment."""
    out = []
    for month in saju.sewoon_months(2027, chart):
        words = " ".join(month.get("day_relations") or [])
        if any(kind in words for kind in ("clash", "harm", "punishment")):
            out.append(month)
    return out


# ---------------------------------------------------------------------------
# 1. The month is named, and it is the hard one — never the trine that opens
# ---------------------------------------------------------------------------

def test_the_owner_chart_names_its_own_caution_month():
    chart = chart_of(OWNER_BIRTH)
    block = flat(saju.sewoon_month_context(chart))
    assert chart["pillars"]["day"]["hanja"] == "辛巳"
    # 월지 寅 and 일지 巳 meet as harm and punishment — the chart's own 형·해.
    assert "寅" in block and "harm (害)" in block and "punishment (刑)" in block
    pacing = saju.pattern_notes(chart)["pacing"]
    assert pacing["starts"] == "2027-02-04" and pacing["ends"] == "2027-03-06"
    assert "The month to be careful in" in block
    assert f"{pacing['hanja']} {pacing['starts']}→{pacing['ends']}" in block


def test_a_trine_month_is_never_the_month_to_be_careful_in():
    """The failure the owner saw: September's trine read as the dangerous month."""
    chart = chart_of(OWNER_BIRTH)
    block = flat(saju.sewoon_month_context(chart))
    caution = block.split("The month to be careful in", 1)[1]
    openers = [m for m in saju.sewoon_months(2027, chart)
               if "trine" in " ".join(m.get("day_relations") or [])]
    assert openers                        # this chart has one: 己酉, a Metal trine
    for opener in openers:
        assert opener["hanja"] not in caution, opener["hanja"]
    pacing = saju.pattern_notes(chart)["pacing"]
    assert pacing["starts"] in caution and pacing["ends"] in caution


def test_the_caution_month_carries_its_dates_and_the_rule_that_follows():
    chart = chart_of(FULL_BIRTH)
    block = flat(saju.sewoon_month_context(chart))
    caution = block.split("The month to be careful in", 1)[1]
    for month in hard_months(chart)[:1]:
        assert month["starts"] in caution and month["ends"] in caution


# ---------------------------------------------------------------------------
# 2. The permission: every room answers the question, and no room refuses it
# ---------------------------------------------------------------------------

def test_the_paid_reading_is_told_to_answer_a_clash_question():
    text = flat(prompts.build_master_instructions(chart_of(OWNER_BIRTH)))
    assert "# 형·충·해, and a month to be careful in (사고수)" in text
    assert "Answer it, never refuse it" in text
    assert 'never soften it into "not much"' in text
    assert "never a trine or combination month, which opens" in text
    # ...and the ordinary care points the owner asked for, in plain words.
    for point in ("a long drive when tired", "a packed week", "sharp words",
                  "small knocks", "leave slack, take a beat"):
        assert point in text, point
    assert "Uneven ground, never an event" in text


def test_the_free_minute_answers_it_in_its_one_sentence():
    chart = chart_of(OWNER_BIRTH)
    demo = flat(prompts.build_demo_instructions(chart))
    assert "clash or careful-month question (형·충·해, 사고수)" in demo
    pacing_name = prompts.month_name(saju.pattern_notes(chart)["pacing"])
    assert pacing_name in demo
    assert "never refused" in demo


def test_the_continuation_and_the_pair_carry_it_too():
    chart = chart_of(FULL_BIRTH)
    continued = flat(prompts.build_continuation_instructions(chart, turns=[], minutes=5))
    assert "Answer it, never refuse it" in continued
    pair = flat(prompts.build_master_instructions(
        chart, partner_chart=chart_of(PARTNER_BIRTH)))
    assert "Answer it, never refuse it" in pair
    pair_demo = flat(prompts.build_demo_instructions(
        chart, partner_chart=chart_of(PARTNER_BIRTH)))
    assert "clash or a careful-month question about the pair" in pair_demo


def test_the_pair_is_told_its_own_month_to_be_careful_in():
    """A live reading named a month the pair's block did not contain: 乙巳."""
    mine, theirs = chart_of(FULL_BIRTH), chart_of(PARTNER_BIRTH)
    compat = saju.build_compatibility(mine, theirs)
    hard = compat["months"]["hardest"]
    text = flat(prompts.build_master_instructions(mine, partner_chart=theirs))
    assert "The pair's month to be careful in is" in text
    assert f"{hard['hanja']} ({hard['animal']}), " + prompts.human_date(hard["starts"]) in text
    assert prompts.human_date(hard["ends"]) in text
    others = [m["hanja"] for m in saju.sewoon_months(2027, mine)
              if m["hanja"] != hard["hanja"]]
    caution = text.split("The pair's month to be careful in is", 1)[1].split(" Their own", 1)[0]
    for hanja in others:
        assert hanja not in caution, hanja


def test_the_written_report_answers_it_as_well():
    system = flat(prompts.build_report_system())
    assert "형·충·해" in system
    assert "is answered, not softened" in system
    assert "no accident, illness or loss" in system


# ---------------------------------------------------------------------------
# 3. The law survives the permission
# ---------------------------------------------------------------------------

FORBIDDEN_IN_THE_NOTE = ("bad luck", "beware", "danger", "disaster", "accident",
                         "death", "illness", "guarantee", "100%", "curse", "misfortune")


def test_the_friction_note_sells_no_fear():
    note = flat(prompts.FRICTION_NOTE).lower()
    for word in FORBIDDEN_IN_THE_NOTE:
        assert word not in note, word


def test_the_never_block_is_untouched():
    text = flat(prompts.MASTER_INSTRUCTIONS)
    for line in ("Never sell fear: no bad luck, no dangerous month, no \"act before\", "
                 "no countdown, no upsell, no charm to buy, no hint that stopping is unsafe",
                 "no prediction of death, illness, accident or disaster",
                 "no prediction of death",
                 "Never say the reading is \"accurate\", \"guaranteed\"",
                 "not a licensed professional"):
        assert line in text, line


def test_the_chart_block_says_it_without_a_warning():
    for payload in (OWNER_BIRTH, FULL_BIRTH):
        block = flat(saju.sewoon_month_context(chart_of(payload))).lower()
        for word in ("beware", "danger", "bad luck", "disaster", "guarantee"):
            assert word not in block, word


# ---------------------------------------------------------------------------
# 4. The prompt still fits, and the chart is still the largest block
# ---------------------------------------------------------------------------

def test_the_prompt_keeps_its_ceiling():
    for payload in (OWNER_BIRTH, FULL_BIRTH,
                    dict(FULL_BIRTH, gender="unspecified", calendar="solar",
                         year=1979, month=5, day=1, time_known=False)):
        chart = chart_of(payload)
        assert len(prompts.build_master_instructions(chart)) <= prompts.PROMPT_CHAR_CEILING, payload
        assert len(prompts.build_demo_instructions(chart)) <= prompts.PROMPT_CHAR_CEILING, payload


def test_the_chart_is_still_the_largest_calculated_block():
    """The chart is still the block the answer is read from, not a footnote.

    The long reading's note (prompts.DEEP_NOTE) is instructions for reasoning, no
    facts, and it is larger than the chart block on its own — the chart is still
    about a fifth of the prompt, and the only calculated block of its size.

    The ratio moved from 0.20 to 0.19 on 2026-12-25: the language rule (every
    language the seeker speaks, not only English and Korean) added about 900
    characters of rules, and the chart block is now about 19.5% of the prompt.
    """
    chart = chart_of(FULL_BIRTH)
    paid = prompts.build_master_instructions(chart)
    assert len(saju.prompt_context(chart)) > len(paid) * 0.19
