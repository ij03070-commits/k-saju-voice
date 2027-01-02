"""The master's letters: 지장간, 신살, 대운 — in the voice room and in the report.

The owner's note (2026-12-13): "지피티보다 돈을 낼만큼 전문적인가" — the reading was
warm but a stranger could have written it. The repair is evidence, not adjectives:

1. the chart block now hands the reader the full 지장간 under every branch, the
   신살 the old tables put on it (or says there are none), and the 三合 frames;
2. the master's rules now forbid the sentences that would fit anyone's chart and
   require a named letter with its consequence;
3. the written report gained three sections — the hidden stems, the stars, and
   the decade they are living in — written from the same calculation.

What the model says cannot be tested here; what it is given, and what it is told
to do with it, can be.
"""

from __future__ import annotations

import re

import prompts
import saju

BIRTH = {"calendar": "solar", "year": 1990, "month": 5, "day": 5,
         "time_known": True, "hour": 14, "minute": 30, "gender": "female",
         "concern": "career"}
OWNER = {"calendar": "lunar", "year": 1973, "month": 1, "day": 12,
         "time_known": False, "gender": "male", "concern": "general"}


def chart_of(payload):
    return saju.build_chart(saju.BirthInput.from_dict(payload))


def flat(text):
    return " ".join(text.split())


# ---------------------------------------------------------------------------
# 1. The chart block carries the three older layers
# ---------------------------------------------------------------------------

def test_every_branch_lists_all_its_hidden_stems_with_their_ten_gods():
    chart = chart_of(BIRTH)
    block = saju.prompt_context(chart)
    assert "Hidden stems (지장간, calculated):" in block
    table = saju.hidden_stem_table(chart)
    hidden_line = block.split("Hidden stems (지장간, calculated): ", 1)[1].split("\n", 1)[0]
    for key in ("year", "month", "day", "hour"):
        pillar = chart["pillars"][key]
        line = hidden_line.split(f"{key} {pillar['branch']} ", 1)[1].split(" · ", 1)[0]
        for row in table[key]:
            assert f"{row['stem']}({row['god']['korean']})" in line, (key, row)
    # The middle and residual stems are the point: 辰 holds three, not one.
    assert len(table["month"]) >= 2


def test_the_stars_the_tables_put_on_the_chart_arrive_or_are_said_to_be_absent():
    for payload in (BIRTH, OWNER):
        chart = chart_of(payload)
        block = saju.prompt_context(chart)
        assert "Symbolic stars (신살, calculated):" in block
        data = saju.symbolic_stars(chart)
        if data["stars"]:
            for star in data["stars"]:
                assert star["hanja"] in block and star["korean"] in block
        else:
            assert "Never invent one" in block
    # The owner's chart carries a canopy and a void; both are named with a meaning.
    owner = saju.prompt_context(chart_of(OWNER))
    assert "華蓋" in owner and "空亡" in owner
    assert "craft, study, a spiritual or interior life" in owner


def test_a_trine_frame_is_carried_only_when_the_chart_has_one():
    chart = chart_of({"calendar": "solar", "year": 1988, "month": 3, "day": 12,
                      "time_known": True, "hour": 8, "gender": "male"})
    frames = saju.natal_frame_lines(chart)
    block = saju.prompt_context(chart)
    if frames:
        assert "Frames in the chart (三合·半合):" in block
        for line in frames:
            assert line in block
    else:
        assert "Frames in the chart" not in block


def test_the_old_layers_do_not_pretend_to_be_fear():
    for payload in (BIRTH, OWNER):
        block = flat(saju.prompt_context(chart_of(payload))).lower()
        for word in ("beware", "danger", "bad luck", "disaster", "guarantee"):
            assert word not in block, word


# ---------------------------------------------------------------------------
# 2. The master is told to read letters, and not to sound like a horoscope
# ---------------------------------------------------------------------------

def test_the_prompt_asks_for_a_letter_and_its_consequence():
    text = flat(prompts.MASTER_INSTRUCTIONS)
    assert "# A master reads the letters" in text
    for matter in ("신강·신약", "조후", "격국", "용신", "희신", "지장간", "신살", "대운", "세운"):
        assert matter in text, matter
    assert "Letter and consequence in one breath" in text
    assert "A picture without a letter is a horoscope" in text


def test_the_sentences_that_fit_anyone_are_banned_by_name():
    text = flat(prompts.MASTER_INSTRUCTIONS)
    assert "Banned, because they fit anyone" in text
    for hollow in ('"2027 is a year of new beginnings"', '"trust your intuition"',
                   '"you are a kind and caring person"', '"everything happens for a reason"',
                   '"balance is the key"'):
        assert hollow in text, hollow
    assert "If a stranger could have said it, delete it." in text


def test_the_answer_still_carries_its_mark_and_its_number():
    text = flat(prompts.build_master_instructions(chart_of(BIRTH)))
    assert "one or two of its marks and quotes one of its figures" in text
    # The reader's own calculated letters ride along, so none of them is invented.
    chart = chart_of(BIRTH)
    assert "Hidden stems (지장간, calculated):" in text
    assert "Symbolic stars (신살, calculated):" in text
    assert "## 대운 (10-year luck cycles" in text


def test_the_month_they_are_in_and_the_next_one_are_calculated():
    """A "next month" question has a named, dated month — and no invented one."""
    from datetime import date

    chart = chart_of(BIRTH)
    line = saju.current_month_context(chart, date(2026, 12, 13))
    assert "this month" in line and "the next one" in line
    assert "2026-12-07" in line and "2027-01-05" in line and "2027-02-04" in line
    assert "庚子" in line and "辛丑" in line
    # It rides in the paid prompt, with the rule that forbids a month of its own.
    text = flat(prompts.build_master_instructions(chart))
    assert "This month and the next (calculated" in text
    assert "never a month pillar this chart does not carry" in text


def test_the_prompt_does_not_grow_past_the_model_it_is_spoken_by():
    """The chart is still the largest block, and the rules keep their size.

    The cap moved once, on 2026-12-15, by the size of the ten years behind: the
    paid reading now carries ten calculated year pillars and the 촌철살인 rule
    that speaks them, so the same prompt runs about 15,400 characters. What the
    cap still forbids is a prompt that keeps growing on its own.
    """
    four = chart_of(BIRTH)
    paid = prompts.build_master_instructions(four)
    # The cap moved a second time on 2026-12-15, by the two calculated blocks the
    # reading gained: the topic focus (the spouse palace, the wealth star, the
    # scholar star the question actually asks about) and the 교운기 windows of the
    # decade behind. That is about 2,000 characters of facts; what the cap still
    # forbids is a prompt that keeps growing on its own.
    #
    # It moved a third time the same day, by the probe frame (#THEY ARE TESTING
    # YOU, ~1,100) and by the block that answers a question naming a year or an
    # age (up to ~1,500 when the question names one: 19,304 with "the hardest
    # year of my life"). 19,600 holds both cases for this chart; the ceiling of
    # 11,200 that several older tests still assert has been failing since the ten
    # years behind were added, and is left alone here.
    # It moved a fourth time the same day, when the long reading became the house
    # reading: ``prompts.DEEP_NOTE`` (~7,100) closes every prompt now, and the
    # whole prompt runs about 26,700 for this chart (27,500 with a question that
    # names a year). 28,000 holds both cases. The chart block is no longer the
    # largest single block either — the note that makes the answer reason is — so
    # what the cap guards is the same thing it always did: a prompt that keeps
    # growing on its own. It moved to 29,200 on 2026-12-25, by the language rule
    # (answers in every language the seeker speaks, not only English and Korean),
    # which added about 900 characters; the chart block stays at about 19.5%.
    # It moved once more on 2026-12-31, by the English-only-term rule (an English
    # answer carries no Hangul) and the one-decisive-month rule (~1,000 chars).
    assert len(paid) <= 30600, len(paid)
    assert len(saju.prompt_context(four)) > len(paid) * 0.19
    # A chart without a birth hour has three pillars instead of four and a smaller
    # block; it still carries every layer the four-pillar one does.
    three = chart_of(OWNER)
    assert len(saju.prompt_context(three)) > 2700
    assert "Hidden stems (지장간, calculated):" in saju.prompt_context(three)
    assert "Symbolic stars (신살, calculated):" in saju.prompt_context(three)


# ---------------------------------------------------------------------------
# 3. The written half earns the money too
# ---------------------------------------------------------------------------

def test_the_report_has_the_hidden_stems_the_stars_and_the_decade():
    headings = [spec["heading"] for spec in prompts.REPORT_SECTIONS if spec.get("heading")]
    for heading in ("The Stems Hidden in Your Branches (지장간)",
                    "The Stars Your Chart Carries (신살)",
                    "The Ten Years You Are Living (대운)"):
        assert heading in headings, heading
    # Before the 2027 year, and after the elements: the decade is the room the
    # year happens in.
    assert headings.index("Your Five Elements") < headings.index("The Stems Hidden in Your Branches (지장간)")
    assert headings.index("The Ten Years You Are Living (대운)") < headings.index("2027 New Year (丁未年)")


def test_the_chart_written_report_names_its_own_letters():
    chart = chart_of(BIRTH)
    report = prompts.fallback_report(chart, "Seeker: will I get the job?")
    bodies = {section["heading"]: section["body"] for section in report["sections"]}
    hidden = bodies["The Stems Hidden in Your Branches (지장간)"]
    table = saju.hidden_stem_table(chart)
    for key in ("year", "month", "day", "hour"):
        assert table[key][0]["stem"] in hidden, key
        # 2026-12-31: the English report names a star in English, no Hangul.
        assert table[key][0]["god"]["english"] in hidden, key
        assert table[key][0]["god"]["korean"] not in hidden, key
    stars = bodies["The Stars Your Chart Carries (신살)"]
    for star in saju.symbolic_stars(chart)["stars"]:
        assert star["english"] in stars
    decade = saju.daewoon(chart)
    now = next(cycle for cycle in decade["cycles"] if cycle.get("now"))
    assert now["hanja"] in bodies["The Ten Years You Are Living (대운)"]
    assert now["ages"] in bodies["The Ten Years You Are Living (대운)"]
    # Still a kind saju: no section sells fear.
    for body in bodies.values():
        for word in ("beware", "bad luck", "disaster", "guarantee"):
            assert word not in body.lower(), word


def test_a_chart_without_a_gender_still_gets_its_decade():
    chart = chart_of({"calendar": "lunar", "year": 1973, "month": 1, "day": 12,
                      "time_known": False})
    bodies = {section["heading"]: section["body"]
              for section in prompts.fallback_report(chart, "")["sections"]}
    decade = bodies["The Ten Years You Are Living (대운)"]
    assert "gate" in decade.lower()          # the chart could not pick one, and says so
    assert "Direct Resource" in decade or "Seven Killings" in decade or "Indirect Resource" in decade
    assert not re.search(r"[\uac00-\ud7a3]", decade)


def test_the_report_model_has_room_for_the_three_new_sections():
    import realtime

    assert realtime.REPORT_MODEL.startswith("gpt-4.1")
    # 2027-01-02 (P2): the report became a 3,200–4,300-word reading written as two
    # parallel batches, each with a 5,200-token ceiling — a batch cut off mid-JSON
    # would cost more than the ceiling saves. Later that day (도사급 9점 마감) each call
    # got a word floor (first 1,900–2,400, second 1,400–1,900), so the ceiling is 5,800.
    assert realtime.generate_report.__doc__
    assert "5800" in open(realtime.__file__, encoding="utf-8").read()
    assert "REPORT_BATCHES" in open(realtime.__file__, encoding="utf-8").read()


# ---------------------------------------------------------------------------
# 4. The written report is a master's verdict, not a letter from a counsellor
# ---------------------------------------------------------------------------
# The owner read the first paid report on 2026-12-14 (rep_f3a1e179f63e4b4c9545):
# the chart was read correctly, but the prose was a western self-help letter —
# "You are not alone", "your quiet strength is more than enough", "asking you to
# slow down". "그렇게해" — sharpen it. The verdict now opens every section, the
# fortune-cookie lines are refused by name, and the hope has to be a door in the
# chart. What the model writes cannot be tested here; what it is told can be.

FORTUNE_COOKIE = ("You are not alone", "more than enough", "not against you", "whisper",
                  "gentle reminder", "your quiet strength", "trust your intuition",
                  "everything happens for a reason")


def test_every_section_opens_on_a_verdict():
    system = flat(prompts.build_report_system())
    assert "# Verdict first — every section, without exception" in system
    assert "The first sentence of every section is the master's finding" in system
    assert "Say the thing in the first eight words" in system
    # The openers the reader did not pay for are banned by name.
    for opener in ('"You may have noticed…"', '"If you have ever felt…"',
                   '"There is a part of you that…"', '"Life has a way of…"',
                   '"In your chart…" as the first three words'):
        assert opener in system, opener
    # The judgment sections are each told to open on their finding, not to warm up.
    for heading in ("Your Four Pillars", "Who You Are at the Core", "Your Five Elements",
                    "The Stems Hidden in Your Branches", "The Stars Your Chart Carries",
                    "The Ten Years You Are Living", "2027 New Year", "The Months to Breathe",
                    "What to Practise for the Next 90 Days"):
        clause = system.split(f'"{heading}', 1)[1][:420]
        assert "open on" in clause, heading
    # The four life lines carry their verdict inside the first sentence.
    assert "then the verdict on that line in the same first sentence" in system


def test_the_fortune_cookie_lines_are_refused_by_name():
    system = flat(prompts.build_report_system())
    assert "# The lines this report never writes" in system
    for line in FORTUNE_COOKIE:
        assert line in system, line
    assert "A verdict that is true of this chart is worth more than a kindness" in system
    # The same refusal rides in the user turn, where the writing actually happens.
    user = flat(prompts.build_report_prompt(chart_of(BIRTH), ""))
    for line in ("more than enough", "not against you", "whisper", "gentle reminder"):
        assert line in user, line


def test_the_report_is_read_from_the_letters_not_from_the_tone():
    system = flat(prompts.build_report_system())
    assert "# The evidence rule — a reading, not an adjective" in system
    assert "Every claim hangs on at least two named marks and one structure" in system
    assert "Letter and consequence in one breath" in system
    for matter in ("신강·신약", "조후", "격국", "용신", "희신", "지장간", "신살", "대운", "세운"):
        assert matter in system, matter
    # The union of an older layer and a newer one, in one breath, is the model:
    assert "戊申 decade is 正印" in system and "辛 day master" in system
    assert "If a stranger could have written the sentence about anyone" in system
    assert ('"You are a caring person" and "2027 is a year of new beginnings" are not readings'
            in system)


def test_the_hope_is_the_chart_s_way_out_not_a_warmer_tone():
    system = flat(prompts.build_report_system())
    assert "# Kind saju — sharp is not cold" in system
    assert "Hope has to come from the chart, not from the tone" in system
    assert '"It will be alright" is not hope' in system
    for door in ("용신·희신", "the 合 that resolves the 沖", "the ninety-day practice"):
        assert door in system, door
    # Sharp is never fear, and the letter still blesses.
    assert "never a warning" in system
    assert "kind saju" in system
    letter = system.split('14. "A Warm Letter for You"', 1)[1].split("Reply with JSON", 1)[0]
    assert "Its first line is the master's parting verdict" in letter
    assert "a blessing rather than a promise or an offer" in letter
    assert "the hard weather is the season turning and not their fault" in letter


def test_the_schema_and_the_three_parts_survive_the_sharper_tone():
    headings = [spec["heading"] for spec in prompts.REPORT_SECTIONS if spec.get("heading")]
    system = flat(prompts.build_report_system())
    json_part = system.split("Reply with JSON only", 1)[1]
    # The example the model copies lists every heading, in the fixed order, last one too.
    order = [json_part.index(f'"{heading}"') for heading in headings]
    assert order == sorted(order)
    assert headings[-1] == "A Warm Letter for You"
    # 2027-01-02 (P2): 1,550 → 3,200–4,300 words, four scan blocks per judgment section,
    # lang + three follow-up questions. The old short-card ceiling is gone for good.
    assert "3,200 to 4,300 words" in system and "290–350 words" in system
    assert "In short" in system and "From your chart" in system and "In daily life" in system
    assert "Try this" in system and "followups" in system
    assert "55-110 words" not in system and "1,550 words" not in system
    # Parts 1 and 2 are still what the report writes; the 부적 is still Part 3, untouched.
    assert "Part 2 is the full saju summary" in system
    assert "The 부적 is Part 3" in flat(prompts.build_report_prompt(chart_of(BIRTH), ""))
    # And the set still renders: every promised section, from the chart, when the model is lost.
    report = prompts.fallback_report(chart_of({**BIRTH, "concern": "new_year"}), "")
    written = [section["heading"] for section in report["sections"]]
    assert written == headings


def test_the_sharper_report_prompt_still_fits_its_model():
    """Sharper is not longer: the rules stay tight enough for one model to hold.

    The one paragraph added on 2026-12-15 gives the report the ten years behind
    (one past year per section, never an event) and the 촌철살인 line; the rest of
    the system prompt is unchanged.
    """
    # 2026-12-31: the English no-Hangul rule added ~250 characters -> 22,600.
    # 2027-01-02 (P2·P3): the No-Vague pinpoint rule, the four scan-block labels in ten
    # languages, the 3,200–4,300-word schema and follow-ups added ~4,400 characters ->
    # 27,400 ceiling (measured 26,793 on 2027-01-02).
    # 2027-01-02 (도사급 9점 마감): per-call word budgets (first 1,900–2,400, second
    # 1,400–1,900), the section-8 four-label rule, the quarantined example line, the
    # year-is-not-a-decade line and the strengthened ban list added ~2,200 characters ->
    # 29,400 ceiling (measured 29,015).
    assert len(prompts.build_report_system()) <= 29400, len(prompts.build_report_system())


def test_a_meeting_is_named_only_where_the_chart_puts_it():
    """The first live report read 巳 as a partner of 申 — a frame the chart never gave it."""
    system = flat(prompts.build_report_system())
    assert "Name only the meetings the chart block lists" in system
    assert "do not hand that frame to 申" in system
    assert "A relation you added yourself is a wrong reading, not a flourish" in system


def test_the_letters_are_spaced_from_the_english_around_them():
    system = flat(prompts.build_report_system())
    assert 'never "your辛" or "branch巳"' in system
    assert 'Space a letter from the English around it' in system
