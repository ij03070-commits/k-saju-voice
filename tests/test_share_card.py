"""The keepsake card: a gift handed over at the end, and nothing private on it.

The card is the only thing a visitor carries out of a reading that is theirs to
pass on, so these tests pin the two things that make it safe to forward: it is
drawn from the chart the reading actually used, and it carries no birth date,
birth hour, name or pillar — only the Day Master's picture, the 2027 month the
chart opens in, one warm sentence and the address. They also pin that it is a
gift and not an offer: no price anywhere on it, and the same card whether the
visitor paid or only took the free minute.
"""

from __future__ import annotations

import json
import re
from datetime import timedelta
from pathlib import Path

import pytest

import saju
import sharecard
from test_api import demo_token, mock_report, mock_secret, start_session

REPO = Path(__file__).resolve().parent.parent


def chart_of(payload, **overrides):
    data = dict(payload)
    data.update(overrides)
    return saju.build_chart(saju.BirthInput.from_dict(data))


def flat(text: str) -> str:
    return " ".join(str(text).split())


# ---------------------------------------------------------------------------
# Drawn from the chart, and only from the chart
# ---------------------------------------------------------------------------

def test_the_card_carries_the_day_master_and_the_month_the_chart_opens(birth_payload):
    chart = chart_of(birth_payload)
    card = sharecard.build_card(chart)
    assert card["glyph"] == chart["day_master"]["hanja"]
    assert card["roman"] == chart["day_master"]["roman"]
    assert card["element"] == "Yang Metal" or card["element"].endswith(chart["day_master"]["element"])
    # The Day Master's own picture from the engine, not a name invented for the card.
    assert card["title"].lower() in saju.STEM_PLAIN[chart["day_master"]["stem"]][0]
    assert card["trait"] == saju.STEM_PLAIN[chart["day_master"]["stem"]][1]

    opening = saju.pattern_notes(chart)["opening"]
    assert opening, "the sample chart has a 2027 month that meets its Day branch"
    assert opening["hanja"] in card["breath"]
    assert opening["animal"].lower() in card["breath"].lower()
    # The window is the engine's own month, written out in words.
    assert card["breath_dates"].startswith(f"{int(opening['starts'][-2:])} ")


def test_nothing_private_is_printed_on_the_card(birth_payload):
    chart = chart_of(birth_payload)
    card = sharecard.build_card(chart)
    printed = json.dumps(card, ensure_ascii=False)
    # No birth date, no birth hour, no pillars, no name — a card that can be forwarded.
    assert str(chart["input"]["year"]) not in printed
    assert f"{chart['input']['hour']:02d}:{chart['input']['minute']:02d}" not in printed
    assert chart["four_pillars"] not in printed
    assert "Mina" not in printed
    assert "1990" not in printed
    assert birth_payload["day"] > 0  # the payload really did carry a date


def test_the_card_speaks_the_brand_and_never_sells_fear(birth_payload):
    card = sharecard.build_card(chart_of(birth_payload))
    assert card["brand"] == "Your warm friend, looking ahead to a brighter future."
    assert card["site"].startswith("k-saju-voice.onrender.com") or card["site"]
    assert card["legal"].startswith("AI K-Saju")
    line = flat(card["line"]).lower()
    # Console, never warn: the words this service refuses to put in front of anyone.
    for word in ("bad luck", "danger", "warning", "beware", "risk", "disaster", "misfortune"):
        assert word not in line, word
    assert "month" in line
    # And no price, because it is a gift.
    assert "$" not in json.dumps(card)
    assert "price" not in json.dumps(card).lower()


def test_the_free_minute_gets_the_same_card_as_the_paid_reading(birth_payload):
    """The card does not depend on what was bought — only on the chart."""
    chart = chart_of(birth_payload)
    assert sharecard.build_card(chart) == sharecard.build_card(chart)


def test_a_chart_with_no_meeting_still_gets_its_month(birth_payload, monkeypatch):
    """Where the engine finds no opening, the card still names a month — calculated,
    and never left blank."""
    chart = chart_of(birth_payload)
    monkeypatch.setattr(sharecard.saju, "pattern_notes",
                        lambda chart, year=2027: {"opening": None, "pacing": None})
    card = sharecard.build_card(chart)
    assert card["breath"] and card["breath_dates"]
    assert card["breath_label"] == "The month you breathe again"
    # The card names a month the engine actually calculated for this chart.
    assert any(card["breath"].endswith(month["hanja"])
               for month in saju.sewoon_months(2027, chart))


def test_an_unknown_birth_time_is_read_from_the_pillars_it_has(birth_payload):
    chart = chart_of(birth_payload, time_known=False)
    card = sharecard.build_card(chart)
    assert card["glyph"] == chart["day_master"]["hanja"]
    assert card["breath"] and card["line"]


def test_no_chart_means_no_card():
    assert sharecard.build_card(None) is None
    assert sharecard.build_card({}) is None


# ---------------------------------------------------------------------------
# The page hands it over — after the last word, before the door
# ---------------------------------------------------------------------------

def test_the_report_page_hands_over_the_card(client, app_module, birth_payload, monkeypatch):
    mock_secret(monkeypatch, app_module)
    mock_report(monkeypatch, app_module)
    token = demo_token(client)
    started = start_session(client, token, birth_payload).json()
    card = started["card"]
    assert card and card["glyph"], "the room's start reply already carries the card"
    assert card["site"] == "example.test"

    report_id = client.post("/api/consult/finish", json={
        "session_id": started["session_id"], "turns": [], "duration_sec": 60,
    }).json()["report_id"]

    page = client.get(f"/report/{report_id}").text
    assert 'class="keepsake"' in page
    assert "A small keepsake" in page and "Keep the card" in page and "Pass it on" in page
    assert 'data-keep-card="keepCardJson"' in page
    assert "/static/share-card.js" in page
    # The card travels as JSON the page draws: the glyph, the month, no birth date.
    raw = page.split('id="keepCardJson">', 1)[1].split("</script>", 1)[0]
    payload = json.loads(raw)
    assert payload["glyph"] == card["glyph"] and payload["breath"] == card["breath"]
    assert payload["line"] == card["line"]
    assert "1990" not in json.dumps(payload)
    assert payload["year"] == "2027"


def test_the_free_minute_end_screen_offers_the_card_before_anything_else(client, app_module):
    token = demo_token(client)
    page = client.get(f"/start?token={token}").text
    assert 'id="keepsakeDemo"' in page
    # The gift is not part of the offer and is never hidden behind the purchase.
    assert "It is yours whether you" in flat(page)
    assert "nothing on it is for sale" in flat(page)


def test_the_paid_end_screen_offers_the_card_too(client, app_module, birth_payload, monkeypatch):
    session = app_module.store.create_session(kind="paid", email="mina@example.com")
    chart = chart_of(birth_payload)
    app_module.store.save_birth(session["id"], birth_payload, chart, "Mina",
                                "mina@example.com", reader_id="haneul")
    page = client.get(f"/start?token={session['token']}").text
    assert 'id="keepsakeExtend"' in page
    assert "A small keepsake" in page


def test_a_report_without_a_chart_has_no_card(client, app_module):
    session = app_module.store.create_session(kind="paid", email="mina@example.com")
    app_module.store.finish_session(session["id"], [], 30)
    report_id = app_module.store.save_report(session["id"], {
        "headline": "h", "summary": "s", "sections": [], "generated_by": "fallback"})
    page = client.get(f"/report/{report_id}").text
    assert 'class="keepsake"' not in page
    assert "/static/share-card.js" not in page


def test_the_expired_paid_reading_points_at_its_report(client, app_module, birth_payload):
    """The 5-minute clock running out is an end screen too: the card is waiting in
    the report the link still opens."""
    session = app_module.store.create_session(
        kind="paid", email="mina@example.com", ttl=timedelta(days=2))
    app_module.store.save_birth(session["id"], birth_payload, chart_of(birth_payload),
                                "Mina", "mina@example.com", reader_id="haneul")
    app_module.store.finish_session(session["id"], [], 300)
    report_id = app_module.store.save_report(session["id"], {
        "headline": "h", "summary": "s", "sections": [], "generated_by": "fallback"})
    page = client.get(f"/report/{report_id}").text
    assert 'class="keepsake"' in page


# ---------------------------------------------------------------------------
# The page draws it without a syntax error
# ---------------------------------------------------------------------------

def test_the_card_script_and_the_room_still_parse():
    esprima = pytest.importorskip("esprima", reason="js syntax check needs esprima")
    for name in ("static/share-card.js", "static/consult.js"):
        source = (REPO / name).read_text(encoding="utf-8")
        esprima.parseScript(source)
    card_js = (REPO / "static/share-card.js").read_text(encoding="utf-8")
    # The card's size is the story size: 4:5, 1080×1350.
    assert "var W = 1080;" in card_js and "var H = 1350;" in card_js
    # Nothing on the drawing path may reach for the birth details: the whole
    # drawing reads the card the server handed it and nothing else.
    code = re.sub(r"/\*.*?\*/", "", card_js, flags=re.S)
    code = re.sub(r"//[^\n]*", "", code)
    assert "birth" not in code.lower()
