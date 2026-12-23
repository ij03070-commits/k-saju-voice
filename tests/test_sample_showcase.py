"""The real sample reading a stranger can inspect before paying.

One engine-built chart — 18 May 1992, London, no birth hour given, Yang Wood
day master — shown three ways on the landing page: the 2027 month windows with
their solar-term dates, the five lock-screen charm paintings, and a typed chat
exchange. These tests hold that the numbers are the engine's own, that the
sample is labelled as a sample, that the showcase carries the trust proof with
no invented social proof, and that the first-screen hook is one tap from it.
"""

from __future__ import annotations

import html
import json
import re

import saju
import showcase
import talisman


def flat(markup: str) -> str:
    text = re.sub(r"<[^>]+>", " ", markup)
    return re.sub(r"\s+", " ", html.unescape(text)).strip()


def section_of(page: str) -> str:
    start = page.index('id="report-sample"')
    end = page.index('class="talisman-preview"', start)
    return page[start:end]


def test_the_sample_is_one_engine_built_chart():
    data = showcase.sample_showcase()
    assert data["label"] == "Sample reading · 1992-05-18 London · Wood Day Master"
    assert data["day_master"]["hanja"] == "甲" and data["day_master"]["element"] == "Wood"
    # Three pillars from the date, and the hour is never guessed.
    assert [p["hanja"] for p in data["pillars"][:3]] == ["壬申", "乙巳", "甲午"]
    assert data["pillars"][3]["hanja"] == ""
    assert data["missing"] == "Earth" and data["counts_total"] == 6
    assert {e["name"]: e["count"] for e in data["elements"]} == {
        "Wood": 2, "Fire": 2, "Earth": 0, "Metal": 1, "Water": 1}


def test_the_showcase_months_are_the_engines_windows_and_dates():
    data = showcase.sample_showcase()
    chart = talisman.sample_chart()
    months = saju.sewoon_months(2027, chart)
    assert [m["hanja"] for m in data["months"]] == [m["hanja"] for m in months]
    assert [m["starts"] for m in data["months"]] == [m["starts"] for m in months]
    assert [m["ends"] for m in data["months"]] == [m["ends"] for m in months]
    assert len(data["months"]) == 12
    assert data["months"][0]["span"] == "4 Feb to 6 Mar 2027"
    assert data["months"][-1]["span"] == "6 Jan to 4 Feb 2028"
    assert data["opening"]["animal"] == "Tiger" and data["opening"]["tone"] == "open"
    assert data["pacing"]["animal"] == "Horse" and data["pacing"]["tone"] == "pace"
    goat = next(m for m in data["months"] if m["animal"] == "Goat")
    assert "six-combination" in " ".join(goat["relations"]) and goat["tone"] == "open"
    rat = next(m for m in data["months"] if m["animal"] == "Rat")
    assert "clash" in " ".join(rat["relations"]) and rat["tone"] == "pace"
    assert all(m["line"] for m in data["months"])
    # Every month is marked open, steady or pace, never left blank.
    assert {m["tone"] for m in data["months"]} <= {"open", "steady", "pace"}


def test_the_landing_shows_the_sample_three_ways(client):
    section = section_of(client.get("/").text)
    assert section.count('role="tab"') == 3
    for panel in ("scPanelReport", "scPanelTalisman", "scPanelChat"):
        assert f'id="{panel}"' in section
    assert 'aria-selected="true"' in section
    assert section.count(" hidden>") >= 2
    # The five real charm paintings that live in the repo.
    for key in ("love", "wealth", "success", "protection", "blessing"):
        assert f"/static/talisman-wish-{key}.webp" in section
    assert "Sample exchange · 1992-05-18 London" in section
    assert "no microphone" in section
    # The 12 month rows and the two headline windows are all in the HTML.
    assert section.count('class="sc-m ') == 12
    assert "Opens a door" in section and "Asks the most" in section
    assert "Sample chart · not a customer" in section


def test_the_showcase_carries_its_trust_proof_with_no_invented_social_proof(client):
    section = section_of(client.get("/").text)
    text = flat(section)
    for phrase in ("KASI solar terms, to the minute", "True Solar Time for 359 cities",
                   "Equation of Time", "Deterministic engine", "7-day money-back guarantee",
                   "No signup, no subscription", "A note from the founder",
                   "What $4.99 includes"):
        assert phrase in text, phrase
    for word in ("★", "5/5", "testimonial", "reviews", "trusted by", "customers"):
        assert word not in text.lower() if word.islower() else word not in text


def test_the_showcase_and_the_talisman_preview_are_one_chart(client):
    page = client.get("/").text
    wishes = json.loads(page.split('id="talismanWishesJson">', 1)[1].split("</script>", 1)[0])
    assert len(wishes) == len(talisman.WISH_TYPE_ORDER)
    assert all(w["glyph"] == "甲" for w in wishes)
    assert all(w["element_key"] == "wood" for w in wishes)
    assert all("壬寅" in w["breath"] for w in wishes)
    sample = json.loads(page.split('id="talismanSampleJson">', 1)[1].split("</script>", 1)[0])
    assert sample["glyph"] == "甲"


def test_the_new_showcase_copy_has_no_em_dash_and_no_personal_details(client):
    section = section_of(client.get("/").text)
    assert "—" not in flat(section)
    for leaked in ("이광현", "김인정", "Gapyeong", "가평", "SK브로드밴드", "010-"):
        assert leaked not in section


def test_the_first_screen_hook_is_new_and_one_tap_from_the_proof(client):
    body = client.get("/").text
    h1 = body[body.index("<h1"):body.index("</h1>")]
    assert "Your 2027 has two turning-point months" in h1
    assert "—" not in h1
    assert 'href="#report-sample"' in body
    assert body.index('href="#report-sample"') < body.index('id="report-sample"')


def test_the_sample_showcase_survives_a_bad_chart_gracefully(monkeypatch):
    """If the engine cannot build the sample, the section disappears, not the page."""
    monkeypatch.setattr(talisman, "sample_chart", lambda: None)
    assert showcase.sample_showcase() is None
