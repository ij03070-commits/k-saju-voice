"""The chart said in plain English: every screen, every prompt, no bare jargon.

The service reads saju for people who have never met it, so a hanja or a term like
"clash" is never allowed to stand on its own: each one carries an everyday image in the
same breath, and the free chart leaves the visitor with one honest question.
"""

from __future__ import annotations

import re

import pytest

MINIMAL_BIRTH = {"calendar": "solar", "year": 1990, "month": 3, "day": 8,
                 "time_known": False, "gender": "female", "concern": "general"}

FEAR_WORDS = ("disaster", "accident", "death", "illness", "bad luck", "danger",
              "guarantee", "will bring", "curse")


def chart_of(payload: dict, **extra):
    import saju
    return saju.build_chart(saju.BirthInput.from_dict(dict(payload, **extra)))


# ---------------------------------------------------------------------------
# The words themselves
# ---------------------------------------------------------------------------

def test_every_stem_and_branch_has_its_own_picture():
    import saju

    assert set(saju.STEM_PLAIN) == set(saju.STEMS)
    assert set(saju.BRANCH_PLAIN) == set(saju.BRANCHES)
    assert set(saju.ELEMENT_PLAIN) == set(saju.ELEMENTS)
    images = [image for image, _ in saju.STEM_PLAIN.values()]
    assert len(set(images)) == 10                     # ten different pictures
    branches = [image for image, _ in saju.BRANCH_PLAIN.values()]
    assert len(set(branches)) == 12


def test_all_sixty_day_pillars_make_a_sentence():
    """Whichever day they were born on, the card has something to say."""
    import saju

    lines = set()
    for stem in saju.STEMS:
        for branch in saju.BRANCHES:
            chart = {
                "pillars": {"day": {"stem": stem, "branch": branch, "hanja": stem + branch}},
                "day_master": {"stem": stem},
            }
            plain = saju.day_pillar_plain(chart)
            assert plain["line"].startswith("Like ") and plain["line"].endswith(".")
            assert saju.STEM_PLAIN[stem][0] in plain["line"]
            assert saju.BRANCH_PLAIN[branch][0] in plain["line"]
            lines.add(plain["line"])
    assert len(lines) == 120                     # every stem-branch pair reads differently


def test_the_day_pillar_reads_like_the_example_the_brief_gave():
    """庚子 was the worked example: steel over deep water, calm outside, driven inside."""
    import saju

    chart = {"pillars": {"day": {"stem": "庚", "branch": "子", "hanja": "庚子"}},
             "day_master": {"stem": "庚"}}
    plain = saju.day_pillar_plain(chart)
    assert "steel" in plain["line"] and "deep" in plain["line"].lower()
    assert "calm" in plain["line"] or "quiet" in plain["line"]


# ---------------------------------------------------------------------------
# The free chart result
# ---------------------------------------------------------------------------

def test_the_free_chart_carries_a_plain_line_beside_every_term(birth_payload):
    chart = chart_of(birth_payload, concern="new_year")
    plain = chart["plain"]

    assert plain["day"]["line"].startswith("Like ")
    assert plain["day"]["pillar"] == chart["pillars"]["day"]["hanja"]
    for key in ("year", "month", "day", "hour"):
        assert key in plain["pillars"], key
        assert plain["pillars"][key]["feel"]             # one word anyone can nod at
        assert plain["pillars"][key]["role"]
    assert set(plain["elements"]) == {"Wood", "Fire", "Earth", "Metal", "Water"}
    assert all(item["short"] and item["line"] for item in plain["elements"].values())


def test_the_free_chart_ends_on_the_question_it_leaves_open(birth_payload):
    plain = chart_of(birth_payload, concern="new_year")["plain"]
    curiosity = plain["curiosity"]
    assert curiosity["question"] == "Why does the same pattern keep showing up?"
    assert curiosity["line"]
    assert "minute" in curiosity["line"].lower()


def test_the_curiosity_line_names_only_months_the_engine_calculated(birth_payload):
    """The two months are named; their dates are sealed for the five minutes."""
    import saju

    chart = chart_of(birth_payload, concern="new_year")
    curiosity = chart["plain"]["curiosity"]
    line = curiosity["line"]
    assert not re.search(r"\d{4}-\d{2}-\d{2}", line)
    animals = {month["animal"] for month in saju.sewoon_months(2027, chart)}
    for month in (curiosity["pacing"], curiosity["opening"]):
        if month:
            assert month["animal"] in animals
    for word in FEAR_WORDS:
        assert word not in line.lower(), word


def test_a_chart_without_a_birth_time_still_reads_in_plain_english():
    chart = chart_of(MINIMAL_BIRTH)
    plain = chart["plain"]
    assert "hour" not in chart["pillars"]
    assert set(plain["pillars"]) == {"year", "month", "day"}
    assert plain["curiosity"]["line"]
    assert plain["day"]["line"].startswith("Like ")


def test_the_api_hands_the_plain_block_to_the_page(client, birth_payload):
    data = client.post("/api/chart-preview", json={"birth": birth_payload}).json()
    plain = data["chart"]["plain"]
    assert plain["day"]["line"].startswith("Like ")
    assert plain["curiosity"]["question"]
    assert data["summary"][1].startswith("In plain English: Like ")


def test_the_landing_page_renders_the_plain_lines_and_the_question(client):
    body = client.get("/").text
    assert 'id="chartCuriosity"' in body
    assert 'id="curiosityQuestion"' in body and 'id="curiosityLine"' in body
    assert "Hear the whole of it" in body

    script = client.get("/static/landing.js").text
    assert "plain.pillars" in script and 'class="feel"' in script
    assert "elem-name" in script and "curiosityQuestion" in script

    styles = client.get("/static/styles.css").text
    assert ".chart-grid .pillar-card .feel" in styles
    assert ".dm-say" in styles and ".curiosity-cta" in styles


def test_the_reading_room_and_the_report_carry_the_plain_word(client):
    script = client.get("/static/consult.js").text
    assert "chart.plain" in script and "chip-feel" in script
    styles = client.get("/static/styles.css").text
    assert ".plain-say" in styles                      # the report's plain-English line


# ---------------------------------------------------------------------------
# The prompts: every reading speaks this way
# ---------------------------------------------------------------------------

def test_the_reader_is_told_the_metaphor_rule(birth_payload):
    import prompts

    text = prompts.build_master_instructions(chart_of(birth_payload))
    assert "# The chart is your private note" in text
    assert "cold steel" in text                              # the worked example
    assert "turns at once into a picture and a feeling" in text
    assert "does that sound like you" not in text            # said of the picture, not scripted
    assert "Could they nod before they could argue?" in text
    assert "The chart is the evidence, not the itinerary" in text
    # The chart block hands over the day's image to build on.
    assert "## Day image" in text
    assert chart_of(birth_payload)["plain"]["day"]["line"] in text


def test_the_free_minute_keeps_its_cliffhanger_and_gains_the_rule(birth_payload):
    import prompts

    text = " ".join(prompts.build_demo_instructions(chart_of(birth_payload)).split())
    assert "ONE sentence, ten to fifteen words" in text
    assert "Keep the dates; drop the gloss first" in text
    assert "one breath short" in text
    assert "in the five minutes below" in text
    assert "FREE ONE-MINUTE PREVIEW" in text


def test_the_report_is_written_for_someone_who_never_studied_saju(birth_payload):
    import prompts

    system = prompts.build_report_system()
    assert "# How it has to read" in system
    assert "everyday picture" in system
    assert "never studied saju" in system
    prompt = prompts.build_report_prompt(chart_of(birth_payload), "")
    # The report is written from the same calculated chart, plain word and all.
    assert "THE SEEKER'S CHART" in prompt
    assert chart_of(birth_payload)["plain"]["day"]["line"] in prompt


def test_the_fallback_report_speaks_in_images(birth_payload):
    import prompts

    chart = chart_of(birth_payload, concern="new_year")
    report = prompts.fallback_report(chart, "")
    day_line = chart["plain"]["day"]["line"]
    assert day_line in report["summary"]
    assert report["headline"].startswith("2027 丁未")
    assert any(day_line in section["body"] for section in report["sections"])
    assert all(section["body"].strip() for section in report["sections"])
    joined = " ".join(section["body"] for section in report["sections"]).lower()
    for word in FEAR_WORDS:
        assert word not in joined, word


def test_the_law_still_stands_where_the_plain_english_was_added(birth_payload):
    """The new wording may not smuggle in a diagnosis, a promise or a fear."""
    import prompts

    text = " ".join(prompts.build_master_instructions(chart_of(birth_payload)).split())
    for line in ("not a licensed professional", "guidance for reflection",
                 "no prediction of death", "AI K-Saju reader"):
        assert line in text, line
    demo = " ".join(prompts.build_demo_instructions(chart_of(birth_payload)).split())
    assert "No fear" in demo
    assert "never a forecast" in demo


# ---------------------------------------------------------------------------
# The pages that show a finished chart or a finished report
# ---------------------------------------------------------------------------

def _open_paid_room(client, app_module, monkeypatch, birth_payload):
    monkeypatch.setattr(app_module.realtime, "configured", lambda: True)

    async def fake_create(instructions, max_seconds=300, voice=None, modalities=None, create_response=False):
        return {"client_secret": "ek_test_plain", "expires_at": 0,
                "model": "gpt-realtime-2.1", "voice": voice or "marin",
                "ttl_seconds": max_seconds + 180, "endpoint": "client_secrets"}
    monkeypatch.setattr(app_module.realtime, "create_client_secret", fake_create)

    async def fake_report(chart, transcript, reader=None):
        return {"headline": "quiet metal", "summary": "A chart of quiet metal",
                "sections": [{"heading": "Your Four Pillars", "body": "庚午 庚辰."},
                             {"heading": "Who You Are at the Core", "body": "Steady."}],
                "generated_by": "model"}
    monkeypatch.setattr(app_module.realtime, "generate_report", fake_report)

    import uuid
    session = app_module.store.create_session(kind="paid", email="plain@example.com",
                                              order_id="sale_plain_" + uuid.uuid4().hex[:8])
    started = client.post("/api/consult/start",
                          json={"token": session["token"], "name": "Mina",
                                "birth": birth_payload})
    assert started.status_code == 200
    return started.json()["session_id"]


def test_the_room_shows_the_plain_word_beside_the_hanja(client, app_module, monkeypatch,
                                                        birth_payload):
    session_id = _open_paid_room(client, app_module, monkeypatch, birth_payload)
    page = client.get(f"/start?token={app_module.store.get(session_id)['token']}").text
    import json
    start = page.split("chart: ", 1)[1].split(",\n", 1)[0]
    chart = json.loads(start)
    assert chart["plain"]["day"]["line"].startswith("Like ")
    assert chart["plain"]["pillars"]["day"]["feel"]
    assert "chip-feel" in client.get("/static/consult.js").text


def test_the_report_page_prints_the_plain_line(client, app_module, monkeypatch, birth_payload):
    session_id = _open_paid_room(client, app_module, monkeypatch, birth_payload)
    finished = client.post("/api/consult/finish", json={
        "session_id": session_id,
        "turns": [{"role": "seeker", "text": "What about my career?"}],
        "duration_sec": 200,
    })
    assert finished.status_code == 200
    page = client.get(finished.json()["url"]).text
    assert 'class="plain-say"' in page
    assert "Like " in page
