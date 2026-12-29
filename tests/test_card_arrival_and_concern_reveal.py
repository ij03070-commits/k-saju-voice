"""The chosen question follows the visitor: card arrival + concern-worded reveal.

The 12-29 evening refinement: the two compatibility cards on the question shelf
both open /bazi-compatibility?concern=love, so the tapped question now rides
along (?card=ex / ?card=marriage). The arrival page keeps only the tapped card
marked and speaks that question — Love & Ex Timing can be read from one date
alone (the partner field is optional), Marriage & Compatibility asks for both.
And the free reveal's one month line + eyebrow speak the concern the visitor
chose (Relationships / Money / Work / Energy ...) while the free cut itself —
one core line + one 2027 month, everything else behind $4.99 — is unchanged.
"""

from __future__ import annotations

import html
import re
from pathlib import Path

import pytest

import reading_card
import saju
import teaser2027

ROOT = Path(__file__).resolve().parents[1]

MINA = {"calendar": "solar", "year": 1990, "month": 5, "day": 5, "leap": False,
        "time_known": True, "hour": 14, "minute": 30, "gender": "female",
        "tz_offset": 9, "concern": "new_year", "name": "Mina"}

ISO_DATE = re.compile(r"20\d{2}-\d{2}-\d{2}")
FEAR_WORDS = ("disaster", "accident", "death", "illness", "bad luck", "danger",
              "guarantee", "will bring", "curse", "100%")
FORBIDDEN = ("final sale", "no refunds", "was $7.99", "launch special",
             "1분 무료 체험", "1-minute free", "guaranteed accuracy", "guaranteed future")
COMPETITORS = ("용용사주", "themyeong", "k-mudang", "kmudang")


def flat(markup: str) -> str:
    text = re.sub(r"<[^>]+>", " ", markup)
    return re.sub(r"\s+", " ", html.unescape(text)).strip()


def shelf_of(body: str) -> str:
    start = body.index('class="concern-shelf')
    return body[start:body.index("</section>", start)]


# ---------------------------------------------------------------------------
# 1) The two compatibility cards arrive with their own question
# ---------------------------------------------------------------------------

@pytest.mark.parametrize("path", ["/", "/bazi-calculator", "/bazi-compatibility"])
def test_each_compatibility_card_carries_its_own_question(client, path):
    shelf = shelf_of(client.get(path).text)
    cards = shelf.split('<a class="concern-card"')[1:]
    assert len(cards) == 4, path
    ex = next(c for c in cards if 'data-card="ex"' in c)
    marriage = next(c for c in cards if 'data-card="marriage"' in c)
    assert 'href="/bazi-compatibility?concern=love&amp;card=ex#guideTool"' in ex
    assert "Love &amp; Ex Timing" in ex
    assert 'href="/bazi-compatibility?concern=love&amp;card=marriage#guideTool"' in marriage
    assert "Marriage &amp; Compatibility" in marriage
    # Both still carry the concern the focus chip reads, and the two other
    # cards keep their one-concern links.
    assert 'data-concern-card="love"' in ex and 'data-concern-card="love"' in marriage
    assert 'href="/bazi-calculator?concern=new_year#guideTool"' in shelf
    assert 'href="/bazi-calculator?concern=wealth#guideTool"' in shelf


def test_the_guide_script_switches_the_arrival_to_the_tapped_card():
    js = (ROOT / "static" / "guide_chart.js").read_text(encoding="utf-8")
    assert 'const QUERY_CARDS = ["ex", "marriage"];' in js
    assert "const CARD_ARRIVAL = {" in js
    assert "function applyQueryCard()" in js
    assert "ex: {\n      h1: \"Love & Ex Timing: will they come back in 2027?\"," in js
    assert "marriage: {\n      h1: \"Marriage & Compatibility: two charts, side by side\"," in js
    assert 'get("card")' in js
    # The tapped card is the only one marked; the other love card is cleared.
    assert 'document.querySelectorAll(".concern-card[data-card]")' in js
    assert "el.classList.toggle(\"is-active\", on);" in js
    # The ex question can be read from one date: the partner field says optional.
    ex = js[js.index("  const CARD_ARRIVAL = {"):js.index("  function applyQueryCard()")]
    assert 'partner: "Their date of birth (optional)",' in ex
    assert "Your date of birth is enough to begin; add theirs if you have it." in ex
    # Arrival copy is switched on the couple page only.
    body = js[js.index("  function applyQueryCard()"):]
    body = body[:body.index("\n  function ", 10)]
    assert "if (!isCompatPage()) return;" in body
    assert 'document.querySelector(".seo-doc h1")' in body
    assert 'document.querySelector(".seo-lead")' in body
    assert 'document.querySelector(".seo-hookline")' in body
    assert "document.querySelector('label[for=\"partnerDate\"]')" in body
    # The URL wins over a remembered concern, and the card is applied after it.
    init = js[js.index("function init()"):js.index("if (document.readyState")]
    assert init.index("restore();") < init.index("applyQueryConcern();") < init.index("applyQueryCard();")


def test_the_arrival_copy_is_not_written_into_the_static_page(client):
    """The server still serves one canonical page; the card copy is applied by
    the script only when ?card= is present (query URLs are not the canonical)."""
    body = client.get("/bazi-compatibility").text
    assert "Love & Ex Timing: will they come back in 2027?" not in body
    assert "Marriage & Compatibility: two charts, side by side" not in body
    assert "<h1>BaZi compatibility: what two charts say about a couple</h1>" in body


# ---------------------------------------------------------------------------
# 2) The one free month speaks the concern the visitor chose
# ---------------------------------------------------------------------------

@pytest.mark.parametrize("concern,lead", [
    ("love", "Relationships move here — "),
    ("career", "Work moves here — "),
    ("wealth", "Money moves here — "),
    ("health", "Your energy moves here — "),
    ("new_year", "Money and relationships move here — "),
    ("general", "Money and relationships move here — "),
])
def test_the_free_month_line_leads_with_the_chosen_concern(client, concern, lead):
    birth = dict(MINA, concern=concern)
    data = client.post("/api/chart-preview", json={"birth": birth}).json()
    chart = data["chart"]
    month = data["reading"]["month"]
    assert month["line"].startswith(lead), (concern, month["line"])
    # The same engine window and the same ten-god sentence — only the lead moves.
    god = saju.sewoon(2027, chart)["ten_god"]["english"]
    assert god in month["line"]
    assert "2027" in month["label"]
    assert not ISO_DATE.search(month["label"] + " " + month["line"])
    for word in FEAR_WORDS:
        assert word not in month["line"].lower(), word


def test_the_month_window_itself_is_the_same_for_every_concern(client):
    labels = set()
    for concern in ("love", "career", "wealth", "health", "new_year", "general"):
        data = client.post("/api/chart-preview", json={"birth": dict(MINA, concern=concern)}).json()
        month = data["reading"]["month"]
        labels.add((month["label"], month["animal"], month["hanja"]))
    assert len(labels) == 1


def test_a_missing_or_unknown_concern_keeps_the_general_lead(client):
    no_concern = {k: v for k, v in MINA.items() if k != "concern"}
    for payload in (no_concern, dict(MINA, concern="something_else")):
        data = client.post("/api/chart-preview", json={"birth": payload}).json()
        assert data["reading"]["month"]["line"].startswith("Money and relationships move here — ")


def test_the_free_reveal_eyebrow_names_the_concern(client):
    expected = {
        "love": "Your free 2027 love reveal",
        "career": "Your free 2027 career reveal",
        "wealth": "Your free 2027 wealth reveal",
        "health": "Your free 2027 health reveal",
        "new_year": "Your free 2027 reveal",
        "general": "Your free 2027 reveal",
    }
    for concern, eyebrow in expected.items():
        data = client.post("/api/chart-preview", json={"birth": dict(MINA, concern=concern)}).json()
        assert data["reading"]["eyebrow"] == eyebrow, concern


def test_the_free_cut_stays_one_line_and_one_month_whatever_the_concern(client):
    for concern in ("love", "career", "wealth", "health", "new_year"):
        reveal = client.post("/api/chart-preview", json={"birth": dict(MINA, concern=concern)}).json()["reading"]
        for gone in ("hits", "one_liner", "moves", "sections", "paywall", "year"):
            assert gone not in reveal, (concern, gone)
        assert reveal["core_line"] == reading_card.VERDICT[
            client.post("/api/chart-preview", json={"birth": dict(MINA, concern=concern)}).json()["chart"]["day_master"]["stem"]]
        blob = str(reveal)
        assert not ISO_DATE.search(blob)
        for word in FEAR_WORDS:
            assert word not in blob.lower(), (concern, word)


def test_the_concern_lead_does_not_reach_the_pair_or_the_sample(client):
    partner = dict(MINA, year=1992, month=11, day=3, gender="male")
    pair = client.post("/api/chart-preview", json={"birth": dict(MINA, concern="love"), "partner": partner}).json()
    assert pair["reading"]["month"] is None
    assert "opens a door for both" in pair["pair_reading"]["month"]["line"] or \
        "asks the most of both" in pair["pair_reading"]["month"]["line"] or \
        "month by month for each of you" in pair["pair_reading"]["month"]["line"]
    sample = client.post("/api/chart-preview", json={"sample": True, "birth": MINA}).json()
    assert sample["reading"]["eyebrow"] == "Your free 2027 reveal"
    assert sample["reading"]["month"]["line"].startswith("Money and relationships move here — ")


def test_the_public_pages_keep_the_anchor_and_the_bans(client):
    for path in ("/", "/bazi-calculator", "/bazi-compatibility"):
        text = flat(client.get(path).text).lower()
        assert "$30–$60 report walls" in text, path
        for bad in FORBIDDEN:
            assert bad not in text, (path, bad)
        for name in COMPETITORS:
            assert name not in text, (path, name)
        assert "$4.99" in text and "7-day money-back guarantee" in text, path
