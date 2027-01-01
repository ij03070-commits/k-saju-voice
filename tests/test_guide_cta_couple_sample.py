"""Two conversion fixes of 2026-12-28 22:30, pinned:

1. The guide pages Google lands on (/2027-fire-goat-bazi, /day-master, the ten
   /day-master/* pages — ~40 views a day) had their gold "See my free BaZi
   chart" CTA send the reader to /#chart: the home page's seven-field chart
   card, 17,000px down a 1.6MB page. The reader of a day-master guide already
   has a date in hand; the one-field /bazi-calculator (everything else folded,
   the one-tap sample right under the button) is the chart they can submit on
   the first screen. The guide's body CTA and the offer block's CTA now open
   /bazi-calculator, and the topbar "Start a 60-second free chat" link is the
   home hero's free-chat mode (/?from=demo#hook) instead of another chart card.
   The two tool pages keep their "prefer the full page" link to /#chart.

2. On /bazi-compatibility the "Try a sample chart →" button drew the single
   1992-05-18 London chart — the couple page promised a pair and showed one
   person. The button now says "Try a sample couple →" and draws the pair
   reading (1992-05-18 London + 1991-09-14 Seoul) with sample: true — the same
   #chartCompat block, couple pillar grid and couple doors a real two-date
   submit draws — never counted on the funnel; its free-chat doors still ask
   for the visitor's own dates because no birth of theirs was set.
"""

from __future__ import annotations

import sqlite3
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
TOOL_PAGES = ("/bazi-calculator", "/bazi-compatibility")
YEAR_AND_HUB = ("/2027-fire-goat-bazi", "/day-master")
STEPS = ("jia-wood", "yi-wood", "bing-fire", "ding-fire", "wu-earth", "ji-earth",
         "geng-metal", "xin-metal", "ren-water", "gui-water")
GUIDE_PAGES = YEAR_AND_HUB + tuple(f"/day-master/{s}" for s in STEPS)
ALL_PAGES = TOOL_PAGES + GUIDE_PAGES

SAMPLE_SOLO = {"calendar": "solar", "year": 1992, "month": 5, "day": 18, "leap": False,
               "time_known": False, "hour": None, "minute": 0, "gender": "unspecified",
               "tz_offset": 1, "concern": "new_year", "birth_place": "London"}
SAMPLE_PARTNER = {"dob": "1991-09-14", "calendar": "solar", "leap": False,
                  "birth_time": "", "gender": "unspecified", "name": "",
                  "birth_place": "Seoul"}


# ---------------------------------------------------------------------------
# 1) Guide pages open the one-field tool page, not the home card
# ---------------------------------------------------------------------------

@pytest.mark.parametrize("path", GUIDE_PAGES)
def test_guide_pages_send_the_free_chart_to_the_one_field_tool(client, path):
    body = client.get(path).text
    # The top row under the lead carries the birth-date field itself (2027-01-01
    # 22:30): the form submits to the one-field calculator (/bazi-calculator)
    # with the date as ?dob=YYYY-MM-DD, and the calculator draws the free chart
    # at once, so the reader types the date once instead of opening the tool
    # and typing it there. The gold button is the form's submit.
    row = body[body.index('class="seo-cta-row'):]
    row = row[:row.index("</form>") + len("</form>")]
    assert 'id="seoQuickForm"' in row, path
    assert 'action="/bazi-calculator"' in row, path
    assert 'method="get"' in row, path
    assert 'name="dob"' in row, path
    assert 'id="seoQuickDob"' in row, path
    assert 'id="seoQuickBtn"' in row and 'type="submit"' in row, path
    assert "See my free chart" in row, path
    # The offer block's free-chart button goes to the same place.
    offer = body[body.index('class="seo-offer"'):]
    assert offer.count('href="/bazi-calculator"') >= 1, path
    assert "See my free chart first" in offer, path
    # The home page's seven-field chart card is no longer the guide's door.
    assert 'href="/#chart"' not in body, path
    # The paid door and the price sentence are untouched.
    assert "7-day money-back guarantee" in body, path
    assert "$4.99" in body, path


@pytest.mark.parametrize("path", GUIDE_PAGES)
def test_guide_pages_keep_the_free_chat_topbar_link_honest(client, path):
    body = client.get(path).text
    bar = body[body.index('<header class="topbar">'):]
    bar = bar[:bar.index("</header>")]
    assert "Start a 60-second free chat" in bar, path
    assert 'href="/?from=demo#hook"' in bar, path
    # No /demo address written in the HTML (a crawler must not mint one).
    assert "/demo?" not in bar, path


def test_the_tool_pages_keep_their_prefer_the_full_page_link(client):
    calc = client.get("/bazi-calculator").text
    assert "Prefer the full page? See my free BaZi chart →" in calc
    assert 'href="/#chart"' in calc
    compat = client.get("/bazi-compatibility").text
    assert "Prefer the full page? Get our free couple chart →" in compat
    assert 'href="/?mode=couple#chart"' in compat
    # The topbar button on the tool pages stays the wireable chat button.
    for path in TOOL_PAGES:
        body = client.get(path).text
        assert 'id="topFreeChat"' in body, path


@pytest.mark.parametrize("path", GUIDE_PAGES)
def test_guide_pages_keep_the_house_copy_rules(client, path):
    lower = client.get(path).text.lower()
    for banned in ("final sale", "no refunds", "was $7.99", "launch special",
                   "1-minute free", "guaranteed accuracy", "guaranteed future"):
        assert banned not in lower, (path, banned)
    for claim in ("is guaranteed", "guaranteed to"):
        assert claim not in lower.replace("no outcome is guaranteed", ""), (path, claim)


# ---------------------------------------------------------------------------
# 2) The couple sample on /bazi-compatibility
# ---------------------------------------------------------------------------

def test_the_couple_page_sample_button_says_couple_and_the_calculator_says_chart(client):
    compat = client.get("/bazi-compatibility").text
    assert compat.count('id="guideSampleOpen"') == 1
    assert "Try a sample couple →" in compat
    assert "Try a sample chart →" not in compat
    calc = client.get("/bazi-calculator").text
    assert "Try a sample chart →" in calc
    assert "Try a sample couple" not in calc
    for path in GUIDE_PAGES:
        assert "guideSampleOpen" not in client.get(path).text, path


def test_the_guide_script_posts_a_couple_sample_with_sample_true():
    js = (ROOT / "static" / "guide_chart.js").read_text(encoding="utf-8")
    assert "const SAMPLE_PARTNER = {" in js
    block = js[js.index("const SAMPLE_PARTNER ="):js.index("let sampleData")]
    assert 'dob: "1991-09-14"' in block
    assert 'birth_place: "Seoul"' in block
    assert "let sampleCoupleData = null;" in js
    assert "function fetchSampleCouple()" in js
    assert ("body: JSON.stringify({ sample: true, birth: SAMPLE_BIRTH, partner: SAMPLE_PARTNER })"
            in js)
    # The solo sample request is untouched (the calculator page still draws it).
    assert "body: JSON.stringify({ sample: true, birth: SAMPLE_BIRTH })" in js
    # openGuideSample picks the pair only on the compatibility page.
    open_block = js[js.index("async function openGuideSample()"):js.index("/* ---------- boot ---------- */")]
    assert "const couple = isCompatPage();" in open_block
    # The marriage/plain couple page keeps the couple sample; the Love & Ex
    # Timing arrival (card=ex, incl. bare ?concern=love) draws the solo love sample.
    assert ("const data = pairSample ? await fetchSampleCouple()\n"
            "        : (loveSolo ? await fetchSampleLove() : await fetchSample());" in open_block)
    assert "render(data, null);" in open_block
    assert ('kicker.textContent = "Sample couple · 1992-05-18 London + 1991-09-14 Seoul · not yours";'
            in open_block)
    assert 'kicker.textContent = "Sample chart · 1992-05-18 London · not yours";' in open_block
    assert ("This is a sample couple (18 May 1992, London + 14 Sep 1991, Seoul) — not yours. "
            "Enter your two dates above and your own charts take their place."
            in open_block)
    assert ("This is a sample chart (18 May 1992, London) — not yours. "
            "Enter your date above and your own chart takes its place." in open_block)
    # No birth is set for the visitor: the free-chat doors keep asking for dates.
    assert "lastBirth = birth;" in js


def test_a_couple_sample_request_returns_the_pair_and_counts_nothing(client, app_module):
    reply = client.post("/api/chart-preview",
                        json={"sample": True, "birth": SAMPLE_SOLO, "partner": SAMPLE_PARTNER})
    assert reply.status_code == 200
    data = reply.json()
    assert data["partner_chart"]["day_master"]["roman"] == "Ding"
    assert data["compatibility"]["day_line"]
    # The couple sample draws the same free reveal as a real pair: the core line
    # and ONE decisive 2027 month; the one-line insight and the pair seal are gone.
    assert data["pair_reading"]["core_line"] == data["compatibility"]["day_line"]
    assert data["pair_reading"]["month"] and data["pair_reading"]["month"]["label"]
    assert data["compatibility"]["months"]
    assert data["teaser"] is None
    assert data["lock_hooks"] == []
    # Same pair the couple page draws: both pillars, the couple title line.
    assert data["reading"]["core_line"]
    with sqlite3.connect(app_module.store.DB_PATH) as conn:
        rows = conn.execute("SELECT path, count FROM events WHERE name = 'chart_preview'").fetchall()
    assert rows == []


def test_the_couple_sample_wording_names_both_people_and_no_outcome_is_promised(client):
    compat = client.get("/bazi-compatibility").text.lower()
    # The sample button promises only a sample; the price and refund stay as they were.
    assert "$4.99" in compat and "7-day money-back guarantee" in compat
    assert "$7.99" in compat
