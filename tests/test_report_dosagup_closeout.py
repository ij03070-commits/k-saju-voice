"""🎯 K-Saju 리포트 도사급 9점 마감 (2027-01-02).

The live report rep_030fd971150241b2838a (3ddb0cf, gpt-4.1, 7/10) showed four defects:

  1. two month windows a day off (Goat "6 July" for 7 Jul; the 2028 Ox opened "5 January")
     and advice not to take on new burdens in "the Ox month (5 January – 4 February 2028)"
     — the month the page's own table prints as the widest opening of the year
     (Ox 癸丑, 6 Jan – 4 Feb 2028, Go 76). The prompt carried only four related months,
     with no energy index and no verdict;
  2. "Work, Money, Love and Health" came as four bare Work./Money./Love./Health.
     paragraphs: its own section-8 wording collided with the global four-label rule;
  3. the REPORT_SYSTEM example line ("The thing you call patience…") was copied into two
     sections, near-banned phrasing ("quiet strength", "holding space", "asks you to slow
     down") slipped through, and a past year was called "the decade behind (2019 己亥)";
  4. 2,425 words against the 3,200 floor — neither parallel call knew its own word budget.

No OpenAI call is made here: the tests hold the prompt to what it must say, the table it
now carries to the deterministic calendar the page prints, and the parser to the shape
the new section-8 rule asks for.
"""

from __future__ import annotations

import re
from pathlib import Path

import prompts
import realtime
import report_calendar as rc
import saju
import talisman

ROOT = Path(__file__).resolve().parent.parent


def flat(text: str) -> str:
    return " ".join(str(text or "").split())


def live_chart(**extra):
    """The corrected chart the live inspection generated the report from."""
    payload = {
        "calendar": "solar", "year": 1990, "month": 7, "day": 3,
        "time_known": True, "hour": 14, "minute": 30, "gender": "female",
        "tz_offset": 9, "concern": "new_year", "name": "",
        "place": "Seoul", "place_name": "Seoul", "place_country": "South Korea",
        "place_tz": "Asia/Seoul", "longitude": 126.9997,
    }
    payload.update(extra)
    return saju.build_chart(saju.BirthInput.from_dict(payload))


# ---------------------------------------------------------------------------
# 1. The twelve-month calendar table rides in the report prompt
# ---------------------------------------------------------------------------

def test_the_report_prompt_carries_all_twelve_calendar_rows_the_page_prints():
    chart = live_chart()
    cal = rc.build(chart)
    prompt = prompts.build_report_prompt(chart, "")
    assert "## THE 2027 SAJU-YEAR CALENDAR — all twelve months (calculated — treat as fact)" in prompt
    assert "Every 2027 month window in your prose must copy its start and end dates from this table" in flat(prompt)
    for month in cal["months"]:
        row = rc._prompt_month_line(month, "")
        assert row.split(" [")[0] in prompt, month["animal"]
        # dates (ISO day of the start), hanja, ten god, energy index and verdict on the row
        assert month["starts"] in prompt
        assert month["ends"] in prompt
        assert f"energy {month['energy']}/100 · {month['verdict'].upper()}" in prompt
        assert month["hanja"] in prompt and month["ten_god"] in prompt
    # the live report's two off-by-one windows are impossible to copy now
    assert "Goat 丁未 (Ding Wei) · 7 Jul – 8 Aug 2027 [2027-07-07 16:37 KST → 2027-08-08 02:26 KST]" in prompt
    assert "Ox 癸丑 (Gui Chou) · 6 Jan – 4 Feb 2028 [2028-01-06 04:54 KST → 2028-02-04" in prompt
    assert "6 July" not in prompt and "5 January" not in prompt
    # the year verdict and the lists come from the same build()
    assert f"Year verdict: {cal['year_verdict_label']} {cal['year_score']}/100" in prompt
    assert "GO months (energy ≥ 66): Rabbit 癸卯 6 Mar – 5 Apr 2027, Rooster 己酉 8 Sep – 8 Oct 2027, Ox 癸丑 6 Jan – 4 Feb 2028." in prompt
    assert "HOLD months (energy ≤ 44): Snake 乙巳 6 May – 6 Jun 2027, Horse 丙午 6 Jun – 7 Jul 2027, Goat 丁未 7 Jul – 8 Aug 2027, Pig 辛亥 8 Nov – 7 Dec 2027." in prompt


def test_the_calendar_rows_match_the_pages_own_table_for_any_chart():
    for chart in (talisman.sample_chart(), live_chart(), live_chart(time_known=False, concern="career")):
        table = rc.prompt_table(chart)
        cal = rc.build(chart)
        rows = [line for line in table.splitlines() if re.match(r"^- \d+\. ", line)]
        assert len([r for r in rows if "energy " in r]) == 12
        for month in cal["months"]:
            assert f"{month['index']}. {month['animal']} {month['hanja']}" in table
            assert month["span"] in table
            assert f"{month['energy']}/100" in table
        assert table == rc.prompt_table(chart)  # deterministic, no model call


def test_the_calendar_table_rides_in_both_parallel_batches():
    chart = live_chart()
    first, second = prompts.REPORT_BATCHES
    p1 = prompts.build_report_prompt(chart, "", focus=first["keys"], head=True)
    p2 = prompts.build_report_prompt(chart, "", focus=second["keys"], head=False)
    for prompt in (p1, p2):
        assert "## THE 2027 SAJU-YEAR CALENDAR" in prompt
        assert "- 12. Ox 癸丑 (Gui Chou) · 6 Jan – 4 Feb 2028" in prompt
        assert "VERDICT LOCK" in prompt
    # the table sits in the chart block, before the transcript and the call note
    assert p1.index("THE 2027 SAJU-YEAR CALENDAR") < p1.index("## Transcript of the reading")
    assert p1.index("THE 2027 SAJU-YEAR CALENDAR") < p1.index("## This call writes only these sections")
    # a compatibility reading still builds and carries its own partner block after the table
    partner = live_chart(year=1992, month=5, day=18)
    both = prompts.build_report_prompt(chart, "", partner_chart=partner, focus=first["keys"], head=True)
    assert "THE 2027 SAJU-YEAR CALENDAR" in both and "Compatibility — The Two of You" in both


def test_the_verdict_lock_forbids_contradicting_the_table():
    table = rc.prompt_table(live_chart())
    assert "VERDICT LOCK — the page prints this table, so your prose must agree with it in every section" in table
    assert "A GO month is an opening to use: never tell them to hold back from it" in table
    assert "Ox 癸丑 (6 Jan – 4 Feb 2028, GO 76) is the widest opening of the year — never write it as a month to avoid" in table
    assert "A HOLD month is a stretch to pace: never place a big launch, signing, a first ask or a new collaboration in it as the move." in table
    assert "Pig 辛亥 (8 Nov – 7 Dec 2027, HOLD 36) is the hardest month" in table
    assert "A WATCH month is neither: the day-branch meeting on its row decides what it asks." in table
    # the two Ox months on either side of Ipchun are named apart, with both windows
    assert "TWO DIFFERENT OX MONTHS — never merge them" in table
    assert "the Ox month of this table is 癸丑, 2028-01-06 → 2028-02-04 (row 12, Go 76)" in table
    assert "The Ox month before the 2027 saju year turns is 辛丑, 2027-01-05 → 2027-02-04" in table
    assert "the last month of the 2026 丙午 year, NOT a row of this table and NOT covered by its verdict" in table
    assert "no '5 Jan 2027 – 4 Feb 2028' or '2028-01-05'" in table
    # and the user turn repeats the rule where the writing happens
    user = flat(prompts.build_report_prompt(live_chart(), ""))
    assert "Name a 2027 month only from the month-window block and THE 2027 SAJU-YEAR CALENDAR in the chart block, copying its start and end dates exactly as written on its calendar row" in user
    assert "Never contradict its Go / Watch / Hold verdict" in user
    assert "the Ox month on row 12 (Jan 2028) is not the Ox month running in January 2027" in user


def test_the_korean_and_english_calendar_does_not_change_the_voice_prompt_ceiling():
    # The table rides only in the report prompt — the voice master prompt keeps its size.
    chart = live_chart()
    assert "THE 2027 SAJU-YEAR CALENDAR" not in saju.prompt_context(chart)
    assert len(prompts.build_master_instructions(chart)) <= prompts.PROMPT_CHAR_CEILING


# ---------------------------------------------------------------------------
# 2. Section 8 carries the four labelled blocks, life lines inside In daily life
# ---------------------------------------------------------------------------

def test_section_eight_carries_the_four_labelled_blocks_with_life_lines_inside_daily_life():
    system = flat(prompts.build_report_system())
    eight = system.split('8. "Work, Money, Love and Health" —', 1)[1][:900]
    assert "carries the same four labelled blocks as every other judgment section" in eight
    assert "In short / From your chart / In daily life / Try this" in eight
    assert "never four bare paragraphs and never another labelling" in eight
    assert 'The four life lines sit inside the "In daily life" block' in eight
    assert "each opening with Work, Money, Love or Health and a full stop" in eight
    # the old colliding wording (which beat the label rule in the live report) is gone
    assert "four short paragraphs, each opening with the word Work, Money" not in system
    # the JSON closing paragraph says the same
    assert 'Work, Money, Love and Health included, its four life lines (Work. Money. Love. Health.) inside the "In daily life" block' in system
    # the user turn repeats it
    user = flat(prompts.build_report_prompt(live_chart(), ""))
    assert "Work, Money, Love and Health carries the same four labels — never four bare Work./Money./Love./Health. paragraphs" in user
    assert "with those four life lines inside the In daily life block" in user


def test_the_parser_keeps_the_four_life_lines_inside_the_daily_life_block():
    body = "\n\n".join([
        "In short: Your month pillar makes you the carrier, and it is capping your pay.",
        "From your chart: 壬 You is Direct Wealth over your 己 day master; 午午 doubles the month branch.",
        "In daily life: Work. You take the meeting nobody else will. Money. It arrives in waves, not floods. "
        "Love. You are warm but hard to read. Health. Fire runs dry when you skip sleep.",
        "Try this: In the Ox month (6 Jan – 4 Feb 2028, Go 76), ask for the raise in writing; stop covering for the same person.",
    ])
    blocks = prompts.scan_blocks(body)
    keys = [b["key"] for b in blocks]
    assert keys == ["short", "chart", "life", "try"]
    life = next(b for b in blocks if b["key"] == "life")
    for word in ("Work.", "Money.", "Love.", "Health."):
        assert word in life["text"]
    assert "Try this" in blocks[-1]["label"]


# ---------------------------------------------------------------------------
# 3. The prompt example line is quarantined; the near-banned lines are named
# ---------------------------------------------------------------------------

def test_the_example_sentence_is_quarantined_and_never_copied():
    system = flat(prompts.build_report_system())
    assert "FORMAT EXAMPLE ONLY — NEVER COPY THIS SENTENCE OR ITS PHRASING" in system
    assert 'FORMAT EXAMPLE ONLY — NEVER COPY THIS SENTENCE OR ITS PHRASING: "The thing you call patience is the reason your best door is still shut."' in system
    assert "It is a shape, not a line to reuse" in system
    assert "never use one sentence (the example, a near-copy of it, or your own line) in two sections" in system
    # the example stays once in the report system prompt
    assert system.count("The thing you call patience") == 1
    # the user turn says it too
    user = flat(prompts.build_report_prompt(live_chart(), ""))
    assert "Never copy the system prompt's example sentence (\"The thing you call patience…\") or its phrasing" in user
    assert "write your own line from this chart's letters, and use it in that section only" in user


def test_the_near_banned_lines_are_named_in_both_prompts():
    system = flat(prompts.build_report_system())
    assert '"quiet strength" (with or without "your" — "a quiet strength", "your quiet strength")' in system
    assert '"hold space" / "holding space" (also "holding space for others")' in system
    assert '"asking you to slow down" / "asks you to slow down" (as advice or as a verdict)' in system
    assert "A reworded version of any of these is the same line and is banned too." in system
    user = flat(prompts.build_report_prompt(live_chart(), ""))
    assert 'no "quiet strength" (with or without "your")' in user
    assert 'no "holding space" / "hold space"' in user
    assert 'no "asks you to slow down"' in user


def test_a_past_year_is_a_year_never_a_decade():
    system = flat(prompts.build_report_system())
    assert "A named year is a year, never a decade" in system
    assert 'write "the year 2019 己亥", never "the decade behind (2019 己亥)"' in system
    core = system.split('4. "Who You Are at the Core"', 1)[1][:600]
    assert 'call it a year ("the year 2019 己亥"), never a decade' in core
    user = flat(prompts.build_report_prompt(live_chart(), ""))
    assert 'A past year is a year, never a decade: write "the year 2019 己亥", never "the decade behind (2019 己亥)".' in user


# ---------------------------------------------------------------------------
# 4. Per-call word budgets, the 5,800-token ceiling, and the In daily life rule
# ---------------------------------------------------------------------------

def test_the_per_call_word_budgets_are_in_the_system_prompt_and_each_call_note():
    system = flat(prompts.build_report_system())
    assert "3,200 to 4,300 words in total" in system
    assert "the first call comes to 1,900–2,400 words" in system
    assert "the second call comes to 1,400–1,900 words" in system
    assert "with Your Question, 300–360 words, this call is 1,700–2,000" in system
    assert "The Thread You Leave With 90–140 words" in system
    assert "Coming in under a call's floor is as much a failure as a wrong date" in system
    assert "290–350 words" in system and "320–400 words" in system and "240–300 words" in system and "140–180 words" in system

    chart = live_chart()
    first, second = prompts.REPORT_BATCHES
    note1 = prompts.batch_scope_note(chart, first["keys"], head=True)
    assert "**Word budget for this call: 1,900–2,400 words**" in note1
    assert "- The Thread You Leave With — unlabelled prose · 90–140 words" in note1
    assert "- Work, Money, Love and Health — four labelled blocks (In short / From your chart / In daily life / Try this) · 320–400 words" in note1
    assert all("words" in line for line in note1.splitlines() if line.startswith("- "))

    note2 = prompts.batch_scope_note(chart, second["keys"], head=False)
    assert "**Word budget for this call: 1,400–1,900 words**" in note2
    assert "- 2027 New Year (丁未年) — four labelled blocks (In short / From your chart / In daily life / Try this) · 340–420 words" in note2
    assert "- A Warm Letter for You — unlabelled prose · 140–180 words" in note2

    # a career concern adds Your Question, and the second call's budget rises with it
    career = live_chart(concern="career")
    note2c = prompts.batch_scope_note(career, second["keys"], head=False)
    assert "**Word budget for this call: 1,700–2,000 words**" in note2c
    assert "- Your Question — Career & purpose — four labelled blocks (In short / From your chart / In daily life / Try this) · 300–360 words" in note2c

    assert prompts.report_call_words(first["keys"], head=True) == (1900, 2400)
    assert prompts.report_call_words(second["keys"], head=False, has_question=False) == (1400, 1900)
    assert prompts.report_call_words(second["keys"], head=False, has_question=True) == (1700, 2000)

    # the full batch prompts carry their call note
    p1 = prompts.build_report_prompt(chart, "", focus=first["keys"], head=True)
    p2 = prompts.build_report_prompt(chart, "", focus=second["keys"], head=False)
    assert "Word budget for this call: 1,900–2,400 words" in p1
    assert "Word budget for this call: 1,400–1,900 words" in p2

    user = flat(prompts.build_report_prompt(chart, ""))
    assert "first call 1,900–2,400 words, second call 1,400–1,900 words (1,700–2,000 with Your Question)" in user
    assert "Never come in under a floor." in user


def test_the_report_call_ceiling_has_room_for_the_new_floor():
    source = Path(realtime.__file__).read_text(encoding="utf-8")
    assert 'os.getenv("OPENAI_REPORT_MAX_TOKENS", "5800")' in source
    assert "5,800-token ceiling" in source
    assert "5200" not in source.split("def generate_report", 1)[1]


def test_in_daily_life_carries_the_four_pinpoint_elements():
    system = flat(prompts.build_report_system())
    assert "At least once in this block, put all four pinpoint elements in one breath" in system
    assert "the dated window copied from the 2027 calendar table, the arena, the signal if they push now versus wait, and the chart evidence" in system
    user = flat(prompts.build_report_prompt(live_chart(), ""))
    assert "In daily life carries the four pinpoint elements at least once in every judgment section" in user
    assert "dated window copied from the 2027 calendar table" in user


def test_the_report_system_prompt_still_fits_its_ceiling():
    length = len(prompts.build_report_system())
    assert length <= 29400, length
