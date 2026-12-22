"""The reader card the free instant chart opens on — the short, popular reading.

The owner's note (2026-12-22 15:58): "인기있는 해설로" — the verdict first about the
person, the concrete 2027 month with a do and a don't, and one line short enough
to screenshot. The card is built by ``reading_card.build_reading`` from the same
chart arithmetic as the rest of the free page: no model call, no cost, and the
month's calendar dates stay sealed for the five minutes.
"""

from __future__ import annotations

import re

import pytest

import reading_card
import saju

MINA = {"calendar": "solar", "year": 1990, "month": 5, "day": 5, "leap": False,
        "time_known": True, "hour": 14, "minute": 30, "gender": "female",
        "tz_offset": 9, "concern": "new_year", "name": "Mina"}
NO_TIME = dict(MINA, time_known=False, hour=None, minute=None)
OWNER = {"calendar": "solar", "year": 1973, "month": 3, "day": 15, "leap": False,
         "time_known": True, "hour": 7, "minute": 30, "gender": "male",
         "tz_offset": 9, "concern": "general"}

ISO_DATE = re.compile(r"20\d{2}-\d{2}-\d{2}")
FEAR_WORDS = ("disaster", "accident", "death", "illness", "bad luck", "danger",
              "guarantee", "will bring", "curse", "100%")

SAMPLE_KEYS = {"eyebrow", "archetype", "archetype_tag", "badge", "verdict", "hits",
               "one_liner", "one_liner_label", "year", "moves", "moves_label",
               "moves_note"}


def chart_of(payload):
    return saju.build_chart(saju.BirthInput.from_dict(payload))


def all_text(reading: dict) -> str:
    parts = [reading.get("eyebrow"), reading.get("archetype"), reading.get("archetype_tag"),
             reading.get("verdict"), reading.get("one_liner")]
    parts += [f"{hit['label']} {hit['text']}" for hit in reading.get("hits") or []]
    parts += [reading["year"].get("label"), reading["year"].get("take")]
    for move in reading.get("moves") or []:
        parts += [move.get("tag"), move.get("when"), move.get("do"), move.get("dont"),
                  move.get("brings")]
    return " ".join(str(part) for part in parts if part)


# ---------------------------------------------------------------------------
# The engine: what the card says
# ---------------------------------------------------------------------------

def test_the_free_chart_reply_carries_the_reading_card(client):
    data = client.post("/api/chart-preview", json={"birth": MINA}).json()
    reading = data["reading"]
    assert SAMPLE_KEYS <= set(reading)
    assert reading["archetype"].isupper()
    # The verdict opens on the Day Master's own sentence.
    master = data["chart"]["day_master"]
    assert reading["badge"].startswith(master["hanja"])
    assert reading["verdict"].startswith(reading_card.VERDICT[master["stem"]])
    # Three quick hits, each labelled and written.
    assert [hit["label"] for hit in reading["hits"]] == [
        "How you think", "How you love", "Your blind spot"]
    for hit in reading["hits"]:
        assert len(hit["text"]) > 30
    # One screenshot line, the year in one sentence, and the 2027 moves.
    assert reading["one_liner"].endswith(".")
    assert "2027" in reading["year"]["label"] and reading["year"]["take"]
    assert [move["tone"] for move in reading["moves"]][0] == "pace"
    for move in reading["moves"]:
        assert move["tag"] in ("Pace", "Move")
        assert "2027" in move["when"] and "month" in move["when"]
        assert move["do"] and move["dont"]


def test_every_day_stem_gets_its_own_archetype_verdict_and_line():
    seen = {"archetype": set(), "verdict": set(), "one_liner": set(), "think": set()}
    for stem in saju.STEMS:
        chart = {"pillars": {"day": {"stem": stem, "branch": "子", "hanja": stem + "子"}},
                 "day_master": {"stem": stem, "hanja": stem, "roman": "X",
                                "korean": "x", "element": saju.STEM_ELEMENT[stem],
                                "yin_yang": "Yin"},
                 "elements": {"Wood": 1, "Fire": 1, "Earth": 1, "Metal": 2, "Water": 0},
                 "element_percent": {"Wood": 16.7, "Fire": 16.7, "Earth": 16.7,
                                     "Metal": 33.3, "Water": 0.0},
                 "dominant_element": "Metal", "weakest_element": "Water",
                 "missing_elements": ["Water"], "season": "Winter"}
        reading = reading_card.build_reading(chart)
        seen["archetype"].add(reading["archetype"])
        seen["verdict"].add(reading["verdict"])
        seen["one_liner"].add(reading["one_liner"])
        seen["think"].add(reading["hits"][0]["text"])
    for key, values in seen.items():
        assert len(values) == 10, key


def test_every_day_branch_gets_its_own_love_line():
    lines = set()
    for branch in saju.BRANCHES:
        heart = reading_card.LOVE[branch]
        assert len(heart) > 30
        lines.add(heart)
    assert len(lines) == 12


def test_the_blind_spot_is_about_the_element_the_chart_lacks(client):
    data = client.post("/api/chart-preview", json={"birth": MINA}).json()
    chart = data["chart"]
    reading = data["reading"]
    blind = reading["hits"][2]["text"]
    # The verdict's twist names the missing element; the blind spot answers the
    # thinnest of the rest, so one card never says the same thing twice.
    assert blind in reading_card.BLIND.values()
    assert blind == reading_card.BLIND[reading["thin_element"]]
    if chart["missing_elements"]:
        assert reading["thin_element"] != chart["missing_elements"][0]
    # The verdict's twist is the chart's own figure — the count it was read from.
    assert any(word in reading["verdict"] for word in ("0 of your", "fills", "chart"))


def test_the_moves_name_the_months_the_engine_found_and_seal_their_dates(client):
    data = client.post("/api/chart-preview", json={"birth": MINA}).json()
    chart = data["chart"]
    notes = saju.pattern_notes(chart, 2027)
    moves = {move["tone"]: move for move in data["reading"]["moves"]}
    if notes["pacing"]:
        assert notes["pacing"]["animal"] in moves["pace"]["when"]
    if notes["opening"]:
        assert notes["opening"]["animal"] in moves["go"]["when"]
    for move in data["reading"]["moves"]:
        assert not ISO_DATE.search(move["when"] + " " + move["do"] + " " + move["dont"])
        assert "\u2192" not in move["when"]


def test_no_reading_line_sells_fear_or_carries_a_date(client):
    for payload in (MINA, NO_TIME, OWNER):
        reading = client.post("/api/chart-preview", json={"birth": payload}).json()["reading"]
        text = all_text(reading)
        assert not ISO_DATE.search(text), payload
        for word in FEAR_WORDS:
            assert word not in text.lower(), (payload, word)


def test_the_same_chart_gets_the_same_reading_twice(client):
    first = client.post("/api/chart-preview", json={"birth": MINA}).json()["reading"]
    second = client.post("/api/chart-preview", json={"birth": MINA}).json()["reading"]
    assert first == second


def test_a_chart_without_a_birth_time_still_gets_the_full_card(client):
    reading = client.post("/api/chart-preview", json={"birth": NO_TIME}).json()["reading"]
    assert reading["verdict"] and reading["one_liner"]
    assert len(reading["hits"]) == 3
    assert reading["moves"]


def test_the_samples_reading_is_the_same_shared_arithmetic(client):
    """``sample`` only skips the funnel count — the card is the same calculation."""
    first = client.post("/api/chart-preview",
                        json={"sample": True, "birth": MINA}).json()["reading"]
    second = client.post("/api/chart-preview", json={"birth": MINA}).json()["reading"]
    assert first == second


# ---------------------------------------------------------------------------
# The page: the card opens the result
# ---------------------------------------------------------------------------

def test_the_landing_page_carries_the_reader_card_markup(client):
    body = client.get("/").text
    assert 'id="chartReading"' in body
    for node in ("crEyebrow", "crBadge", "crArchetype", "crVerdict", "crHits",
                 "crLine", "crYear", "crMoves"):
        assert f'id="{node}"' in body, node
    # The card sits at the top of the result, before the 2027 teaser.
    assert body.index('id="chartResult"') < body.index('id="chartReading"') < body.index(
        'id="teaserHead"')


def test_the_page_draws_the_card_from_the_reply_and_hides_it_for_a_sample(client):
    script = client.get("/static/landing.js").text
    assert "drawReading" in script and "data.reading" in script
    assert "readingBox.hidden = true" in script
    # A sample chart or a pair never gets the solo reading.
    assert "!sample && !(compat && partnerChart)" in script
    styles = client.get("/static/styles.css").text
    for rule in (".chart-reading", ".cr-verdict", ".cr-hits", ".cr-line",
                 ".cr-move", ".cr-move-go", ".cr-do", ".cr-dont"):
        assert rule in styles, rule


@pytest.mark.parametrize("payload", [MINA, OWNER])
def test_the_reading_speaks_in_second_person_about_them(payload):
    reading = reading_card.build_reading(chart_of(payload))
    assert reading["verdict"].count("you") + reading["verdict"].count("You") >= 1
    assert "Your " in reading["one_liner"] or "you" in reading["one_liner"]


# ---------------------------------------------------------------------------
# The prompts: the same three habits in the paid room, the free chat, the report
# ---------------------------------------------------------------------------

def test_the_popular_reading_habits_reach_every_prompt_that_writes_a_reading():
    import prompts

    chart = chart_of(MINA)
    # The paid five minutes: the one-line version, just above the closing note.
    paid = prompts.build_master_instructions(chart)
    assert prompts.POPULAR_LINE in paid
    assert "scene before trait" in prompts.POPULAR_LINE.lower()
    assert "a month gets a verb" in prompts.POPULAR_LINE.lower()
    assert paid.index(prompts.POPULAR_LINE) < paid.index("# THIS IS THE LONG READING")
    # The free 60-second chat: the full note, inside its word-count ceiling.
    demo = prompts.build_demo_chat_instructions(chart, question="why does my love life stall?")
    assert prompts.POPULAR_READING_NOTE in demo
    assert "Scene before trait" in demo and "A month gets a verb" in demo
    assert "WORTH A SCREENSHOT" in demo.upper()
    # The written report: its short half-line, inside the 21,600-char ceiling.
    report = prompts.build_report_system()
    assert prompts.POPULAR_REPORT_NOTE in report
    assert "month with a verb" in report
    assert len(report) <= 21600


def test_the_popular_note_never_breaks_the_deep_rooms_own_rule():
    """The deep room's 촌철살인-once rule stays its own: the short line is not a second formula."""
    import prompts

    chart = chart_of(MINA)
    deep = prompts.build_master_instructions(chart, question="will I get the job?")
    assert "Once, never twice" not in deep
    assert "At most once in the whole reading" in deep
