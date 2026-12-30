"""The bare ?concern=love arrival: one date first, the ex question on the page.

Every love answer posted on Quora links to
/bazi-compatibility?concern=love (no ?card=). Before 12-30 that page kept the
generic "what two charts say about a couple" copy and two open birth dates, so
a "will my ex come back?" reader met a two-date couple calculator. Now a bare
concern=love arrival takes the Love & Ex Timing copy (one birth date is
enough), keeps only that card marked, and the partner field waits behind a
one-tap row until the visitor asks for the second chart. The marriage card
(?card=marriage) keeps both dates open. The server HTML stays the canonical
couple page — the copy is switched by the script on the query URL only.

Also: the funnel's landing views and the chart_preview's own page.
`human_views`/`home_views` have always counted the home page only, so the
guide/tool arrivals a Quora link brings were invisible in /health;
`landing_views` adds them (all public landing pages, never the room), and a
chart_preview is filed under the page whose Referer path drew it.
"""

from __future__ import annotations

import sqlite3
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]

HUMAN = {"user-agent": ("Mozilla/5.0 (Linux; Android 14; Pixel 8) AppleWebKit/537.36 "
                        "(KHTML, like Gecko) Chrome/131.0.0.0 Mobile Safari/537.36")}
BOT = {"user-agent": "Mozilla/5.0 (compatible; Googlebot/2.1; +http://www.google.com/bot.html)"}


def rows(app_module) -> dict[tuple[str, str], int]:
    with sqlite3.connect(app_module.store.DB_PATH) as conn:
        found = conn.execute("SELECT name, path, count FROM events").fetchall()
    return {(row[0], row[1]): row[2] for row in found}


# ---------------------------------------------------------------------------
# 1) The script: bare concern=love -> ex copy, partner field behind one tap
# ---------------------------------------------------------------------------

def test_a_bare_love_arrival_takes_the_ex_question_in_the_script():
    js = (ROOT / "static" / "guide_chart.js").read_text(encoding="utf-8")
    assert 'if (isCompatPage() && concern === "love") card = "ex";' in js
    body = js[js.index("  function applyQueryCard()"):]
    body = body[:body.index("\n  function ", 10)]
    assert 'get("concern")' in body
    # The love/ex question reads from one date: the second date is folded behind
    # the toggle and only the marriage card leaves it open.
    assert 'if (card !== "marriage") {' in body
    assert 'const pfield = $("#partnerField");' in body
    assert 'const toggle = $("#partnerToggle");' in body
    assert "pfield.hidden = true;" in body
    assert "toggle.hidden = false;" in body
    assert "pfield.hidden = false;" in body
    assert 'toggle.setAttribute("aria-expanded", "true");' in body
    # The copy switch itself is unchanged: the ex question is the one a bare
    # concern=love now receives.
    assert 'h1: "Love & Ex Timing: will they come back in 2027?",' in js
    assert 'partner: "Their date of birth (optional)",' in js
    assert 'button: "See my free 2027 love chart →"' in js
    assert 'h1: "Marriage & Compatibility: two charts, side by side",' in js
    assert 'partner: "Your partner\'s date of birth",' in js


# ---------------------------------------------------------------------------
# 2) The template: the toggle sits between the partner field and the fold
# ---------------------------------------------------------------------------

def test_the_partner_toggle_is_on_the_couple_page_only(client):
    compat = client.get("/bazi-compatibility").text
    assert 'id="partnerToggle"' in compat
    assert compat.index('id="partnerField"') < compat.index('id="partnerToggle"') < compat.index('class="optional-fields')
    toggle = compat[compat.index('id="partnerToggle"') - 90:compat.index('id="partnerToggle"') + 220]
    assert 'class="guide-partner-toggle"' in toggle
    assert 'aria-controls="partnerField"' in toggle
    assert "hidden" in toggle
    assert "Add their birth date too (optional)" in toggle
    for path in ("/", "/bazi-calculator"):
        assert "partnerToggle" not in client.get(path).text, path
    # The server-rendered canonical page keeps its own couple copy.
    assert "<h1>BaZi compatibility: what two charts say about a couple</h1>" in compat
    assert "Love & Ex Timing: will they come back in 2027?" not in compat


def test_the_toggle_has_phone_styles_and_the_hidden_rule():
    css = (ROOT / "static" / "styles.css").read_text(encoding="utf-8")
    assert ".guide-partner-toggle {" in css
    assert ".guide-partner-toggle:hover, .guide-partner-toggle:focus-visible {" in css
    assert ".seo-tool-page .guide-partner-toggle {" in css
    assert "[hidden] { display: none !important; }" in css


# ---------------------------------------------------------------------------
# 3) Landing views: home + tool/guide pages, never the room
# ---------------------------------------------------------------------------

def test_landing_views_counts_tool_page_arrivals_that_home_views_miss(client, app_module):
    client.get("/", headers=HUMAN)
    client.get("/bazi-compatibility?concern=love&utm_source=quora", headers=HUMAN)
    client.get("/bazi-calculator?concern=new_year", headers=HUMAN)
    client.get("/2027-fire-goat-bazi", headers=HUMAN)
    client.get("/bazi-calculator", headers=BOT)          # crawler: not a landing view
    summary = app_module.analytics.summary(7)
    assert summary["today"]["home_views"] == 1
    assert summary["today"]["human_views"] == 1           # the old meaning is kept
    assert summary["today"]["landing_views"] == 4
    assert summary["last_days"]["landing_views"] == 4


def test_the_room_is_not_a_landing_view(client, app_module):
    client.get("/", headers=HUMAN)
    client.get("/demo?mode=chat&dob=1990-05-14", headers=HUMAN, follow_redirects=True)
    found = rows(app_module)
    assert ("view", "/start") in found
    assert app_module.analytics.summary(7)["today"]["landing_views"] == 1


# ---------------------------------------------------------------------------
# 4) chart_preview is filed under the page that drew it
# ---------------------------------------------------------------------------

@pytest.mark.parametrize("referer,route", [
    ("", "/"),
    ("https://ksajuvoice.com/", "/"),
    ("https://ksajuvoice.com/?utm_source=quora", "/"),
    ("https://ksajuvoice.com/bazi-calculator?concern=new_year", "/bazi-calculator"),
    ("https://ksajuvoice.com/bazi-compatibility?concern=love&utm_source=quora", "/bazi-compatibility"),
    ("https://ksajuvoice.com/bazi-compatibility/", "/bazi-compatibility"),
    ("https://ksajuvoice.com/2027-fire-goat-bazi", "/"),
    ("https://ksajuvoice.com/day-master/jia-wood", "/"),
    ("not a url ::", "/"),
])
def test_chart_route_reads_the_referer_path(app_module, referer, route):
    assert app_module.analytics.chart_route(referer) == route


def test_a_chart_drawn_on_the_couple_page_is_filed_under_it(client, app_module, birth_payload):
    headers = {**HUMAN, "referer": "https://ksajuvoice.com/bazi-compatibility?concern=love&utm_source=quora"}
    response = client.post("/api/chart-preview", json={"birth": birth_payload}, headers=headers)
    assert response.status_code == 200
    assert rows(app_module) == {("chart_preview", "/bazi-compatibility"): 1}
    # The funnel total still counts it whatever page it was drawn on.
    assert app_module.analytics.summary(7)["today"]["chart_previews"] == 1


def test_a_chart_without_a_referer_stays_filed_under_home(client, app_module, birth_payload):
    response = client.post("/api/chart-preview", json={"birth": birth_payload}, headers=HUMAN)
    assert response.status_code == 200
    assert rows(app_module) == {("chart_preview", "/"): 1}


def test_the_sample_request_is_never_counted_whatever_its_referer(client, app_module, birth_payload):
    headers = {**HUMAN, "referer": "https://ksajuvoice.com/bazi-compatibility?concern=love"}
    response = client.post("/api/chart-preview", json={"sample": True, "birth": birth_payload},
                           headers=headers)
    assert response.status_code == 200
    assert rows(app_module) == {}
