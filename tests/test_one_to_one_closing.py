"""The 1:1 closing on the free chart card (2027-01-02 00:06 round).

Both sales that ever landed on K-Saju came from the same three-line message a
reader sends after looking at a chart (notes.md 성공 케이스 #1 · #2):

  1. the Day Master and how strong it stands, with the element the chart holds
     most and the one it holds least;
  2. the one decisive 2027 month;
  3. what the full reading opens.

`reading_card.build_closing` writes those three lines from the calculated chart
only — `saju.strength` for the Day Master, `saju.decisive_month` for the month
(the same window `teaser2027.free_month` names above it) — and the card shows
them right after the month block, directly above the one $4.99 door. Under the
door sits one line of transparent checkout facts (no signup, no subscription,
local VAT may apply at checkout, card / PayPal / Apple / Google Pay, Gumroad asks email
+ payment only (no birth date), /start back here within 30s, 7-day money-back
guarantee). The free 60-second chat is a quiet text line, not a second button:
on this screen the $4.99 door is the only button, and the phone bar stands down
while the door block is anywhere in view.
"""

from __future__ import annotations

import html
import re
from pathlib import Path

import pytest

import reading_card
import saju

ROOT = Path(__file__).resolve().parents[1]
CSS = (ROOT / "static" / "styles.css").read_text(encoding="utf-8")
CHART_TMPL = (ROOT / "templates" / "_chart_reading.html").read_text(encoding="utf-8")
GUIDE_JS = (ROOT / "static" / "guide_chart.js").read_text(encoding="utf-8")
LANDING_JS = (ROOT / "static" / "landing.js").read_text(encoding="utf-8")

ISO_DATE = re.compile(r"20\d{2}-\d{2}-\d{2}")
ANIMALS = ("Tiger", "Rabbit", "Dragon", "Snake", "Horse", "Goat",
           "Monkey", "Rooster", "Dog", "Pig", "Rat", "Ox")

# 1990-05-05 14:30 (weak, opening) · 1973-03-15 07:30 (weak) · 1985-11-20 05:00 (strong, opening)
WEAK = {"calendar": "solar", "year": 1990, "month": 5, "day": 5, "leap": False,
        "time_known": True, "hour": 14, "minute": 30, "gender": "female",
        "tz_offset": 9, "concern": "general"}
STRONG = {"calendar": "solar", "year": 1985, "month": 11, "day": 20, "leap": False,
          "time_known": True, "hour": 5, "minute": 0, "gender": "male",
          "tz_offset": 9, "concern": "general"}


def flat(markup: str) -> str:
    text = re.sub(r"<[^>]+>", " ", markup)
    return re.sub(r"\s+", " ", html.unescape(text)).strip()


# ---------------------------------------------------------------------------
# 1) the closing: three lines from the calculated chart, nothing invented
# ---------------------------------------------------------------------------

@pytest.mark.parametrize("birth", [WEAK, STRONG])
def test_the_closing_is_three_lines_from_the_calculated_chart(client, birth):
    data = client.post("/api/chart-preview", json={"birth": birth}).json()
    reveal = data["reading"]
    chart = data["chart"]
    dm = chart["day_master"]
    made = saju.strength(chart)
    lines = reveal["closing"]["lines"]
    assert len(lines) == 3
    line1, line2, line3 = lines

    # ① Day Master + strength (saju.strength) + strongest / missing element
    assert f"{dm['hanja']} {dm['roman']}" in line1
    assert f"{dm['yin_yang']} {dm['element']}" in line1
    assert f"a {made['bias']} Day Master" in line1
    assert f"{made['support']} for you, {made['oppose']} against" in line1
    strongest = reveal["strongest"]
    assert f"{strongest['name']} at {strongest['percent']}% is the strongest" in line1
    if reveal["missing"]:
        assert f"{reveal['thin_element']} is missing" in line1
    else:
        assert f"{reveal['thin_element']} is thinnest" in line1

    # ② the one decisive 2027 month — the engine's window, and no other month
    month = reveal["month"]
    assert month["animal"] in line2 and month["hanja"] in line2
    assert month["season"] in line2
    assert "2027" in line2
    assert saju.decisive_month(chart)["animal"] == month["animal"]
    blob = " ".join(lines)
    assert not [a for a in ANIMALS if a != month["animal"] and a in blob]

    # ③ what the $4.99 opens
    assert "five minutes" in line3 and "talisman" in line3

    # never a date, never a promise, never a fear word
    assert not ISO_DATE.search(blob)
    for word in ("guaranteed", "guarantee", "100%", "will bring", "curse"):
        assert word not in blob.lower(), word


def test_the_closing_says_the_strong_day_master_where_the_engine_says_strong(client):
    data = client.post("/api/chart-preview", json={"birth": STRONG}).json()
    made = saju.strength(data["chart"])
    assert made["bias"] == "strong"
    assert "a strong Day Master" in data["reading"]["closing"]["lines"][0]


def test_the_closing_names_the_same_month_every_time_and_is_the_free_month(client):
    first = client.post("/api/chart-preview", json={"birth": WEAK}).json()["reading"]
    second = client.post("/api/chart-preview", json={"birth": WEAK}).json()["reading"]
    assert first["closing"] == second["closing"]
    month = first["month"]
    assert month["animal"] in first["closing"]["lines"][1]
    assert month["hanja"] in first["closing"]["lines"][1]


def test_a_pair_gets_no_solo_closing(client):
    partner = dict(WEAK, year=1992, month=11, day=3, gender="male")
    data = client.post("/api/chart-preview", json={"birth": WEAK, "partner": partner}).json()
    assert data["reading"]["closing"] is None
    assert data["pair_reading"] is not None


def test_the_month_kind_wording_covers_opening_pacing_carry_and_plain():
    assert reading_card._closing_month_kind(
        {"day_relations": ["six-combination (六合) — 巳申"]}) == "opening"
    assert reading_card._closing_month_kind(
        {"day_relations": ["Wood trine affinity (三合 Wood局) — complete only with 亥"]}) == "opening"
    assert reading_card._closing_month_kind(
        {"day_relations": ["clash (沖) — 子午"]}) == "pacing"
    assert reading_card._closing_month_kind({"supplies": ["Water"]}) == "carry"
    assert reading_card._closing_month_kind({}) == "plain"
    assert reading_card._closing_month_kind(None) == "plain"
    for kind in ("opening", "pacing", "carry", "plain"):
        why = reading_card.CLOSING_MONTH_WHY[kind].format(thin="Water")
        assert why and "{" not in why and "}" not in why


# ---------------------------------------------------------------------------
# 2) the card: closing right after the month block, then the one $4.99 door
# ---------------------------------------------------------------------------

@pytest.mark.parametrize("path", ["/", "/bazi-calculator"])
def test_the_card_draws_the_closing_between_the_month_and_the_door(client, path):
    body = client.get(path).text
    card = body[body.index('id="chartReading"'):body.index('id="chartKicker"')]
    assert card.count('id="crClosing"') == 1
    assert 'id="crClosingKicker"' in card
    pos = [card.index(t) for t in ('id="crMonth"', 'id="crClosing"', 'id="guideTopCta"',
                                   'id="crLocked"')]
    assert pos == sorted(pos), path
    # filled by the page script only: the visitor's chart is never in the markup
    block = card[card.index('id="crClosing"'):card.index('id="crTopCta"')]
    for n in (1, 2, 3):
        assert f'id="crClosing{n}"></p>' in block


def _checkout(monkeypatch, app_module):
    monkeypatch.setattr(app_module, "GUMROAD_CHECKOUT_URL",
                        "https://pay.ksajuvoice.com/l/k-saju-voice")
    monkeypatch.setattr(app_module, "PAYMENT_PROVIDER", "gumroad")


@pytest.mark.parametrize("path", ["/", "/bazi-calculator"])
def test_the_first_screen_top_holds_one_paid_button_and_one_line_of_facts(client, app_module,
                                                                         monkeypatch, path):
    _checkout(monkeypatch, app_module)
    body = client.get(path).text
    card = body[body.index('id="chartReading"'):body.index('id="chartKicker"')]
    top = card[card.index('id="crClosing"'):card.index('id="crLocked"')]
    # one paid door: the $4.99 button with the checkout beacon
    assert top.count('data-track="checkout"') == 1
    anchor = top[top.index('id="guideTopCta"') - 160:top.index("</a>", top.index('id="guideTopCta"'))]
    assert "Unlock the rest of 2027 · $4.99 →" in anchor
    assert 'data-track="checkout"' in anchor and 'id="guideTopCta"' in anchor
    # the free 60-second chat is a quiet text line under the terms, not a button
    assert 'class="guide-topfree' not in top
    assert 'class="cr-topfree"' in top and 'id="guideTopFreeChat"' in top
    # the one line of checkout facts sits directly under the door
    terms = top[top.index('<p class="guide-topcta-terms'):top.index('</p>', top.index('<p class="guide-topcta-terms'))]
    assert top.index('id="guideTopCta"') < top.index('<p class="guide-topcta-terms') < top.index('id="guideTopFreeChat"')
    assert 'class="guide-terms-what"' not in terms
    # 2027-01-02 UX funnel P3: one compressed line under the door; the checkout
    # steps fold into "How checkout works" and no unexplained /start stays.
    text = flat(terms)
    for fact in ("$4.99 once", "7-day money-back", "no signup", "no subscription",
                 "card, PayPal, Apple/Google Pay"):
        assert fact in text, (path, fact)
    assert "/start" not in text, path
    folded = flat(top)
    assert '<details class="guide-terms-more"' in top
    for fact in ("How checkout works (2 steps · ~10s)", "no birth date",
                 "local VAT may apply at checkout", "7-day money-back guarantee"):
        assert fact in folded, (path, fact)


def test_the_bridge_below_the_locked_rows_keeps_its_own_door_and_free_chat(client):
    body = client.get("/bazi-calculator").text
    card = body[body.index('id="chartReading"'):body.index('id="chartKicker"')]
    assert 'id="crFreeChat"' in card and 'id="crUnlock"' in card
    assert card.index('id="crLocked"') < card.index('id="crFreeChat"') < card.index('id="crUnlock"')


# ---------------------------------------------------------------------------
# 3) the scripts fill and reveal the closing; the phone bar stands down
# ---------------------------------------------------------------------------

@pytest.mark.parametrize("js", [GUIDE_JS, LANDING_JS])
def test_the_page_scripts_fill_the_closing_from_the_reply(js):
    assert 'const closingBox = $("#crClosing");' in js
    assert 'const lines = (reading.closing && reading.closing.lines) || [];' in js
    assert 'const node = $("#crClosing" + n);' in js
    assert "node.textContent = text;" in js
    assert "closingBox.hidden = filled === 0;" in js
    assert ".cr-month, .cr-closing, .guide-topcta-wrap, .cr-locked, .cr-bridge" in js


def test_the_styles_carry_the_closing_and_its_short_phone_line():
    assert ".cr-closing {" in CSS and ".cr-closing-line {" in CSS
    assert ".cr-closing-line[hidden] { display: none; }" in CSS
    assert ".cr-closing { margin: 0 0 6px; padding: 6px 10px 7px 11px; }" in CSS
    assert ".cr-closing-line { font-size: 11.5px; line-height: 1.34; margin-bottom: 3px; }" in CSS
    assert ".guide-topcta-terms.guide-terms-oneline span { display: inline; }" in CSS
    assert ".cr-topfree {" in CSS


# ---------------------------------------------------------------------------
# 4) the guide pages' own first screen on a short phone
# ---------------------------------------------------------------------------

def test_the_guide_pages_first_screen_is_tight_on_a_short_phone():
    i = CSS.index("@media (max-width: 400px) and (max-height: 720px)")
    block = CSS[i:]
    for token in (".hook .hook-lang, .seo-lang {",
                  ".seo-doc h1 { font-size: 23px; line-height: 1.08; margin: 3px 0 4px; }",
                  "-webkit-line-clamp: 2; -webkit-box-orient: vertical; overflow: hidden;",
                  ".seo-lang { font-size: 10px; line-height: 1.35; margin: -2px 0 6px; }",
                  ".seo-fine { font-size: 11px; line-height: 1.4; margin-top: 8px; }"):
        assert token in block, token
    # the compact language line is for every page on the short phone, not only the tools
    assert ".hook .hook-lang .lang-compact, .seo-lang .lang-compact { display: inline; }" in block
