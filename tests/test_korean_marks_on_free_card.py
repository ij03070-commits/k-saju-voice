"""The old Korean words on the free card (2027-01-02 18:00 round).

The owner's note from 01-02 16:30: an unfamiliar term in hanja is itself the
curiosity — it reads as the real old Korean saju — when a short, plain meaning
sits right beside it. So the free reveal card now names at most two marks the
chart actually carries, each from the engine's own tables:

  * a symbolic star (桃花 · 驛馬 · 華蓋 — ``saju.symbolic_stars``) when one falls
    on a pillar, else the Day Master 日主, and
  * 用神 (yongsin — ``saju.yongsin``), the element that balances the chart.

The marks are filled by the page script from ``reading.marks`` (never in the
static HTML), sit between the free-chat line and the locked rows, and name no
month or date. The locked note under the rows now names what the $4.99 written
report actually contains — your 2027 in ten seconds, the twelve months with
dates and a 0–100 energy index, an .ics calendar and the calculation receipt —
and the old "Go / Wait / Hold" wording is gone from the source for good.
"""

from __future__ import annotations

import html
import re
from pathlib import Path

import pytest

import reading_card
import saju

ROOT = Path(__file__).resolve().parents[1]
CHART_TMPL = (ROOT / "templates" / "_chart_reading.html").read_text(encoding="utf-8")
LANDING_JS = (ROOT / "static" / "landing.js").read_text(encoding="utf-8")
GUIDE_JS = (ROOT / "static" / "guide_chart.js").read_text(encoding="utf-8")
CSS = (ROOT / "static" / "styles.css").read_text(encoding="utf-8")

MINA = {"calendar": "solar", "year": 1990, "month": 5, "day": 5, "leap": False,
        "time_known": True, "hour": 14, "minute": 30, "gender": "female",
        "tz_offset": 9, "concern": "new_year", "name": "Mina"}
OWNER = {"calendar": "solar", "year": 1973, "month": 3, "day": 15, "leap": False,
         "time_known": True, "hour": 7, "minute": 30, "gender": "male",
         "tz_offset": 9, "concern": "general"}
NO_TIME = {"calendar": "solar", "year": 1992, "month": 5, "day": 18, "leap": False,
           "time_known": False, "gender": "female", "tz_offset": 0, "concern": "general"}
JUN = {"calendar": "solar", "year": 1992, "month": 11, "day": 3, "leap": False,
       "time_known": True, "hour": 9, "minute": 0, "gender": "male",
       "tz_offset": 9, "concern": "general"}

ISO_DATE = re.compile(r"20\d{2}-\d{2}-\d{2}")
FEAR_WORDS = ("disaster", "accident", "death", "illness", "bad luck", "danger",
              "guarantee", "will bring", "curse", "100%")
STAR_HANJA = ("桃花", "驛馬", "華蓋")


def flat(markup: str) -> str:
    text = re.sub(r"<[^>]+>", " ", markup)
    return re.sub(r"\s+", " ", html.unescape(text)).strip()


def chart_of(payload: dict) -> dict:
    return saju.build_chart(saju.BirthInput.from_dict(payload))


# ---------------------------------------------------------------------------
# 1) the marks come from the engine's own tables — never an invented star
# ---------------------------------------------------------------------------

@pytest.mark.parametrize("payload", [MINA, OWNER, NO_TIME])
def test_two_marks_at_most_each_from_the_calculated_chart(payload):
    chart = chart_of(payload)
    marks = reading_card.build_marks(chart)
    assert 1 <= len(marks) <= 2
    for mark in marks:
        for field in ("key", "hanja", "korean", "name", "line"):
            assert mark[field], (payload, field)
        assert mark["korean"] in mark["name"], (payload, mark)
    stars = saju.symbolic_stars(chart)["stars"]
    if stars:
        assert marks[0]["key"] == stars[0]["key"]
        assert marks[0]["hanja"] == stars[0]["hanja"]
        assert stars[0]["branch"] in marks[0]["line"]
    else:
        assert marks[0]["key"] == "ilju" and marks[0]["hanja"] == "日主"
        assert chart["day_master"]["hanja"] in marks[0]["line"]
        for hanja in STAR_HANJA:
            assert hanja not in marks[0]["hanja"]


def test_the_star_is_the_one_the_engine_found_and_the_second_is_yongsin():
    chart = chart_of(OWNER)
    star = saju.symbolic_stars(chart)["stars"][0]
    balance = saju.yongsin(chart)
    marks = reading_card.build_marks(chart)
    assert [m["key"] for m in marks] == [star["key"], "yongsin"]
    assert marks[0]["hanja"] == star["hanja"] and marks[0]["korean"] == star["korean"]
    assert "branch" in marks[0]["line"] and star["meaning"] in marks[0]["line"]
    assert marks[1]["hanja"] == "用神" and marks[1]["korean"] == "용신"
    element = balance["primary"]
    assert saju.ELEMENT_HANJA[element] in marks[1]["line"] and element in marks[1]["line"]


def test_a_time_unknown_chart_reads_three_pillars_only():
    chart = chart_of(NO_TIME)
    marks = reading_card.build_marks(chart)
    assert marks[0]["key"] == "horse" and marks[0]["hanja"] == "驛馬"
    assert "Year branch" in marks[0]["line"]


def test_no_star_chart_gets_the_day_master_and_yongsin():
    assert saju.symbolic_stars(chart_of(MINA))["stars"] == []
    marks = reading_card.build_marks(chart_of(MINA))
    assert [m["key"] for m in marks] == ["ilju", "yongsin"]
    assert marks[0]["name"] == "Day Master · 일주"
    assert marks[1]["name"] == "Yongsin · 용신"


@pytest.mark.parametrize("payload", [MINA, OWNER, NO_TIME])
def test_the_marks_name_no_date_no_month_and_no_fear(payload):
    blob = " ".join(m["name"] + " " + m["line"] for m in reading_card.build_marks(chart_of(payload)))
    assert not ISO_DATE.search(blob), payload
    for word in FEAR_WORDS:
        assert word not in blob.lower(), (payload, word)
    if payload is not NO_TIME:
        # no calendar month of 2027 is named on the marks
        for animal in ("Tiger", "Rabbit", "Dragon", "Snake", "Horse", "Goat",
                       "Monkey", "Rooster", "Dog", "Pig", "Rat", "Ox"):
            assert animal not in blob, (payload, animal)


def test_the_same_chart_gets_the_same_marks_twice(client):
    first = client.post("/api/chart-preview", json={"birth": OWNER}).json()["reading"]["marks"]
    second = client.post("/api/chart-preview", json={"birth": OWNER}).json()["reading"]["marks"]
    assert first == second


# ---------------------------------------------------------------------------
# 2) the reply: marks on the solo reveal, none travelling with a pair
# ---------------------------------------------------------------------------

def test_the_free_reveal_reply_carries_the_marks(client):
    data = client.post("/api/chart-preview", json={"birth": OWNER}).json()
    marks = data["reading"]["marks"]
    assert [m["hanja"] for m in marks] == ["桃花", "用神"]
    assert not ISO_DATE.search(str(marks))
    for gone in ("hits", "one_liner", "moves", "sections", "paywall"):
        assert gone not in data["reading"], gone


def test_a_pair_gets_no_solo_marks(client):
    data = client.post("/api/chart-preview", json={"birth": MINA, "partner": JUN}).json()
    assert data["reading"]["marks"] is None
    assert "marks" not in data["pair_reading"]


def test_the_sample_chart_keeps_the_same_marks(client):
    sample = client.post("/api/chart-preview", json={"sample": True, "birth": MINA}).json()
    own = client.post("/api/chart-preview", json={"birth": MINA}).json()
    assert sample["reading"]["marks"] == own["reading"]["marks"]


# ---------------------------------------------------------------------------
# 3) the page: an empty, hidden marks box filled by the script only
# ---------------------------------------------------------------------------

@pytest.mark.parametrize("path", ["/", "/bazi-calculator"])
def test_the_card_has_the_empty_marks_box_before_the_locked_rows(client, path):
    body = client.get(path).text
    card = body[body.index('id="chartReading"'):body.index('id="chartKicker"')]
    assert 'id="crMarks"' in card and 'id="crMarksList"' in card
    assert card.index('id="guideTopFreeChat"') < card.index('id="crMarks"') < card.index('id="crLocked"')
    # empty and hidden in the static HTML: the visitor's chart is never in the markup
    box = card[card.index('id="crMarks"'):card.index('id="crLocked"')]
    assert "hidden" in box[:box.index(">")]
    assert "<li" not in box and "cr-mark-hanja\">" not in box
    for hanja in STAR_HANJA + ("用神", "日主"):
        assert hanja not in body, (path, hanja)


@pytest.mark.parametrize("js", [LANDING_JS, GUIDE_JS])
def test_the_scripts_fill_the_marks_with_text_only(js):
    assert "function drawMarks(marks)" in js
    assert "drawMarks(reading.marks);" in js
    assert 'const box = $("#crMarks");' in js
    assert 'const list = $("#crMarksList");' in js
    assert "hanja.textContent = m.hanja;" in js
    assert "line.textContent = m.line || \"\";" in js
    assert "box.hidden = list.children.length === 0;" in js


def test_the_marks_are_styled_as_an_accent_note():
    assert ".cr-marks {" in CSS and ".cr-marks[hidden] { display: none; }" in CSS
    for rule in (".cr-marks-kicker", ".cr-marks-list", ".cr-mark", ".cr-mark-hanja",
                 ".cr-mark-body b", ".cr-mark-body em"):
        assert rule in CSS, rule


# ---------------------------------------------------------------------------
# 4) the locked note names the $4.99 report's real deliverables
# ---------------------------------------------------------------------------

def test_the_locked_note_names_what_the_written_report_contains(client):
    body = client.get("/").text
    locked = body[body.index('id="crLocked"'):body.index('id="crBridge"')]
    note = flat(locked[locked.index('class="cr-locked-note"'):])
    for kept in ("One payment of $4.99 opens all four", "5-minute live voice or chat reading",
                 "Full Saju Summary Report", "No $30–$60 report walls, no subscription."):
        assert kept in note, kept
    for fact in ("your 2027 in ten seconds", "all twelve months with dates",
                 "0–100 energy index", ".ics calendar", "calculation receipt (계산 영수증)"):
        assert fact in note, fact


def test_the_report_really_carries_those_deliverables():
    report = (ROOT / "templates" / "report.html").read_text(encoding="utf-8")
    for needle in ('id="ten-seconds"', "icsDownload", "mcal-chart", 'id="receipt"'):
        assert needle in report, needle
    assert "계산 영수증" in (ROOT / "report_calendar.py").read_text(encoding="utf-8")


# ---------------------------------------------------------------------------
# 5) the old wording is gone: Go / Watch / Hold everywhere
# ---------------------------------------------------------------------------

def test_no_old_go_wait_hold_wording_stays_in_the_source():
    paths = [ROOT / "reading_card.py", ROOT / "app.py", ROOT / "seo_pages.py",
             ROOT / "report_calendar.py", ROOT / "teaser2027.py",
             ROOT / "templates" / "_chart_reading.html",
             ROOT / "templates" / "_compat_card.html",
             ROOT / "templates" / "landing.html",
             ROOT / "templates" / "seo_page.html",
             ROOT / "static" / "landing.js", ROOT / "static" / "guide_chart.js",
             ROOT / "static" / "styles.css"]
    for path in paths:
        text = path.read_text(encoding="utf-8")
        for old in ("Go / Wait", "Go/Wait", "Go · Wait", "Go, Wait", "Wait / Hold", "Wait/Hold"):
            assert old not in text, (path.name, old)
    assert "Hold off for a better moment" in reading_card.OPEN_ADVICE["six-combination"][1]
