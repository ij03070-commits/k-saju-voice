"""The 2027 talisman: what the paid five minutes end on, and nothing the free
minute may take with it.

The talisman is the one thing a buyer carries out of a reading that is theirs to
pass on, so these tests pin the two things that make it safe to forward: it is
drawn from the chart the reading actually used, and it carries no birth date,
birth hour, name or pillar — only the Day Master's picture, the 2027 month the
chart opens in, one warm sentence, the seal and the address. They also pin the
gate the owner drew: the free minute is promised the talisman and gets no file,
and a free report hands over no talisman either.
"""

from __future__ import annotations

import json
import re
from datetime import timedelta
from pathlib import Path

import pytest

import saju
import talisman
from test_api import demo_token, mock_report, mock_secret, start_session

REPO = Path(__file__).resolve().parent.parent


def chart_of(payload, **overrides):
    data = dict(payload)
    data.update(overrides)
    return saju.build_chart(saju.BirthInput.from_dict(data))


def flat(text: str) -> str:
    return " ".join(str(text).split())


def paid_report(client, app_module, payload, *, kind="paid", chart=True):
    """A finished reading and the id of its report."""
    session = app_module.store.create_session(kind=kind, email="mina@example.com")
    if chart:
        drawn = chart_of(payload)
        app_module.store.save_birth(session["id"], payload, drawn, "Mina",
                                    "mina@example.com", reader_id="haneul")
    app_module.store.finish_session(session["id"], [], 300)
    report_id = app_module.store.save_report(session["id"], {
        "headline": "h", "summary": "s", "sections": [], "generated_by": "fallback"})
    return session, report_id


# ---------------------------------------------------------------------------
# Drawn from the chart, and only from the chart
# ---------------------------------------------------------------------------

def test_the_talisman_carries_the_day_master_and_the_month_the_chart_opens(birth_payload):
    chart = chart_of(birth_payload)
    made = talisman.build_talisman(chart)
    assert made["glyph"] == chart["day_master"]["hanja"]
    assert made["roman"] == chart["day_master"]["roman"]
    assert made["element"].endswith(chart["day_master"]["element"])
    # The Day Master's own picture from the engine, not a name invented for it.
    assert made["title"].lower() in saju.STEM_PLAIN[chart["day_master"]["stem"]][0]
    assert made["trait"] == saju.STEM_PLAIN[chart["day_master"]["stem"]][1]
    # The Day Master is the only character the charm is stamped with.
    assert "seal" not in made and "seal_small" not in made

    opening = saju.pattern_notes(chart)["opening"]
    assert opening, "the sample chart has a 2027 month that meets its Day branch"
    assert opening["hanja"] in made["breath"]
    assert opening["animal"].lower() in made["breath"].lower()
    assert made["breath_dates"].startswith(f"{int(opening['starts'][-2:])} ")


def test_nothing_private_is_printed_on_the_talisman(birth_payload):
    chart = chart_of(birth_payload)
    printed = json.dumps(talisman.build_talisman(chart), ensure_ascii=False)
    assert str(chart["input"]["year"]) not in printed
    assert f"{chart['input']['hour']:02d}:{chart['input']['minute']:02d}" not in printed
    assert chart["four_pillars"] not in printed
    assert "Mina" not in printed
    assert "1990" not in printed
    assert birth_payload["day"] > 0  # the payload really did carry a date


def test_the_talisman_speaks_the_brand_and_never_sells_fear(birth_payload):
    made = talisman.build_talisman(chart_of(birth_payload))
    assert made["brand"] == "Your warm friend, looking ahead to a brighter future."
    assert made["site"]
    assert made["legal"].startswith("AI K-Saju")
    line = flat(made["line"]).lower()
    for word in ("bad luck", "danger", "warning", "beware", "risk", "disaster", "misfortune"):
        assert word not in line, word
    assert "month" in line
    # And no price, because it is a gift.
    printed = json.dumps(made)
    assert "$" not in printed and "price" not in printed.lower()


def test_the_same_chart_always_makes_the_same_talisman(birth_payload):
    chart = chart_of(birth_payload)
    assert talisman.build_talisman(chart) == talisman.build_talisman(chart)


def test_a_chart_with_no_meeting_still_gets_its_month(birth_payload, monkeypatch):
    chart = chart_of(birth_payload)
    monkeypatch.setattr(talisman.saju, "pattern_notes",
                        lambda chart, year=2027: {"opening": None, "pacing": None})
    made = talisman.build_talisman(chart)
    assert made["breath"] and made["breath_dates"]
    assert any(made["breath"].endswith(month["hanja"])
               for month in saju.sewoon_months(2027, chart))


def test_an_unknown_birth_time_is_read_from_the_pillars_it_has(birth_payload):
    chart = chart_of(birth_payload, time_known=False)
    made = talisman.build_talisman(chart)
    assert made["glyph"] == chart["day_master"]["hanja"]
    assert made["breath"] and made["line"]


def test_no_chart_means_no_talisman():
    assert talisman.build_talisman(None) is None
    assert talisman.build_talisman({}) is None


# ---------------------------------------------------------------------------
# The gate: the free minute is promised it, the paid reading is given it
# ---------------------------------------------------------------------------

def test_the_first_screen_shows_the_charm_and_hands_over_no_file(client):
    """The landing page sells the five minutes with the charm, not with the file.

    A visitor sees the real thing — the sample chart's own talisman, 9:16 for a
    lock screen — but there is nothing to keep until a reading is paid for.
    """
    page = client.get("/").text
    promised = flat(page)
    assert "2027 Korean lucky talisman" in promised
    assert "lock screen" in promised.lower()
    assert 'data-talisman="talismanSampleJson"' in page
    assert 'id="talismanSampleJson"' in page
    assert "9:16" in page and "1080 × 1920" in page
    assert "/static/talisman.js" in page
    # Promised, never handed over: no keep, no share, no download on the front page.
    assert "data-talisman-save" not in page
    assert "data-talisman-share" not in page
    raw = page.split('id="talismanSampleJson">', 1)[1].split("</script>", 1)[0]
    payload = json.loads(raw)
    assert payload["glyph"] and payload["breath"] and payload["element"]
    assert "1990" not in json.dumps(payload)


def test_the_paid_report_hands_the_talisman_over(client, app_module, birth_payload):
    session, report_id = paid_report(client, app_module, birth_payload)
    page = client.get(f"/report/{report_id}").text
    assert 'class="talisman"' in page
    assert 'data-talisman="talismanJson"' in page
    assert "Your 2027 Korean lucky talisman" in flat(page)
    assert "Keep my talisman" in page and "Pass it on" in page
    assert "/static/talisman.js" in page
    # The talisman travels as JSON the page draws, and carries no birth date.
    raw = page.split('id="talismanJson">', 1)[1].split("</script>", 1)[0]
    payload = json.loads(raw)
    assert payload["glyph"] and payload["breath"] and payload["element"]
    assert "1990" not in json.dumps(payload)
    assert payload["site"] == "example.test"


def test_the_free_report_hands_over_nothing_and_promises_instead(client, app_module, birth_payload):
    session, report_id = paid_report(client, app_module, birth_payload, kind="demo")
    page = client.get(f"/report/{report_id}").text
    assert 'class="talisman"' not in page
    assert 'id="talismanJson"' not in page
    assert "/static/talisman.js" not in page
    assert "Keep my talisman" not in page
    # What the five minutes will make is said, not given.
    promised = flat(page)
    assert "Your 2027 talisman is waiting at the end of the five minutes" in promised
    assert "부적" in page


def test_a_paid_report_without_a_chart_has_no_talisman(client, app_module, birth_payload):
    session, report_id = paid_report(client, app_module, birth_payload, chart=False)
    page = client.get(f"/report/{report_id}").text
    assert 'class="talisman"' not in page
    assert "/static/talisman.js" not in page


def test_the_free_minute_is_promised_the_talisman_and_gets_no_file(client, app_module):
    token = demo_token(client)
    page = client.get(f"/start?token={token}").text
    promised = flat(page)
    assert "2027 Korean lucky talisman" in promised
    assert "A gift at the end of the five minutes" in promised
    # No canvas, no download, no share on the free end screen — and no paid
    # continuation panel either, because a free minute does not continue.
    assert "data-talisman-save" not in page
    assert "data-talisman-share" not in page
    assert 'id="talismanExtend"' not in page


def test_the_room_reply_carries_the_talisman_only_for_a_paid_reading(
        client, app_module, birth_payload, monkeypatch):
    mock_secret(monkeypatch, app_module)
    token = demo_token(client)
    demo = start_session(client, token, birth_payload).json()
    assert demo["talisman"] is None

    session = app_module.store.create_session(kind="paid", email="mina@example.com")
    paid = start_session(client, session["token"], birth_payload).json()
    assert paid["talisman"] and paid["talisman"]["glyph"]
    assert paid["talisman"]["site"] == "example.test"


def test_the_paid_end_screen_carries_the_talisman(client, app_module, birth_payload, monkeypatch):
    session = app_module.store.create_session(kind="paid", email="mina@example.com")
    app_module.store.save_birth(session["id"], birth_payload, chart_of(birth_payload),
                                "Mina", "mina@example.com", reader_id="haneul")
    page = client.get(f"/start?token={session['token']}").text
    assert 'id="talismanExtend"' in page
    assert "Keep my talisman" in page
    # Before the reading starts there is no chart yet: the room gets the talisman
    # with its start reply, and draws it when the five minutes are done.


def test_the_expired_paid_reading_points_at_its_report(client, app_module, birth_payload):
    """The 5-minute clock running out is an end screen too: the talisman is
    waiting in the report the link still opens."""
    session = app_module.store.create_session(
        kind="paid", email="mina@example.com", ttl=timedelta(days=2))
    app_module.store.save_birth(session["id"], birth_payload, chart_of(birth_payload),
                                "Mina", "mina@example.com", reader_id="haneul")
    app_module.store.finish_session(session["id"], [], 300)
    report_id = app_module.store.save_report(session["id"], {
        "headline": "h", "summary": "s", "sections": [], "generated_by": "fallback"})
    assert 'class="talisman"' in client.get(f"/report/{report_id}").text


# ---------------------------------------------------------------------------
# The page draws it without a syntax error
# ---------------------------------------------------------------------------

def test_the_talisman_script_and_the_room_still_parse():
    esprima = pytest.importorskip("esprima", reason="js syntax check needs esprima")
    for name in ("static/talisman.js", "static/consult.js"):
        esprima.parseScript((REPO / name).read_text(encoding="utf-8"))
    script = (REPO / "static/talisman.js").read_text(encoding="utf-8")
    # The talisman's size: a phone screen, 1080×1920 — 9:16, kept as a lock screen.
    assert "var W = 1080;" in script and "var H = 1920;" in script
    # Nothing on the drawing path reaches for the birth details.
    code = re.sub(r"/\*.*?\*/", "", script, flags=re.S)
    code = re.sub(r"//[^\n]*", "", code)
    assert "birth" not in code.lower()


# ---------------------------------------------------------------------------
# The locked half: their own charm, made from their chart, sealed at the month
# ---------------------------------------------------------------------------

def test_the_preview_carries_the_seal_and_never_the_month(birth_payload):
    """What a free visitor is shown is theirs — and is not the paid sheet.

    The day master, the year and the identity line travel, because they say
    *this one is mine* and the free chart already prints them. The month the
    chart breathes in, its dates and the warm line do not leave the server at
    all, so no page, no devtools and no saved JSON can read them out.
    """
    chart = chart_of(birth_payload)
    full = talisman.build_talisman(chart)
    preview = talisman.preview_talisman(chart)
    assert preview["locked"] is True
    assert preview["glyph"] == full["glyph"] == chart["day_master"]["hanja"]
    assert preview["roman"] == chart["day_master"]["roman"] and preview["roman"]
    assert preview["year_hanja"] == full["year_hanja"]
    assert preview["breath"] == "" and preview["breath_dates"] == "" and preview["line"] == ""
    dumped = json.dumps(preview, ensure_ascii=False)
    assert full["breath"] and full["breath"] not in dumped
    assert full["line"] and full["line"] not in dumped
    assert "1990" not in dumped
    # A paid sheet is never marked locked: the gate is the absence of that flag.
    assert "locked" not in full


def test_a_preview_needs_a_chart_like_the_paid_one():
    assert talisman.preview_talisman(None) is None
    assert talisman.preview_talisman({}) is None


def test_the_free_chart_hands_back_the_locked_half(client, birth_payload):
    response = client.post("/api/chart-preview", json={"birth": birth_payload})
    assert response.status_code == 200
    data = response.json()
    preview = data["talisman_preview"]
    assert preview["locked"] is True
    assert preview["glyph"] == data["chart"]["day_master"]["hanja"]
    assert preview["breath"] == "" and preview["line"] == ""
    page = client.get("/").text
    assert 'id="chartTalisman"' in page
    assert "Unlock your full 9:16 lock-screen charm" in flat(page)
    assert "Yours only" in page
    # The free chart's card is a promise with a picture, never a file.
    assert "data-talisman-save" not in page and "data-talisman-share" not in page


def test_the_free_minute_ends_on_its_own_locked_charm(client, app_module, birth_payload, monkeypatch):
    """The end of the free minute shows the charm this chart already made.

    It is theirs in the seal and not yet theirs in the month, and the copy says
    so: cut just now, from this chart, for them alone.
    """
    from test_api import mock_secret
    mock_secret(monkeypatch, app_module)
    token = demo_token(client)
    page = client.get(f"/start?token={token}").text
    assert 'id="demoTalisman"' in page
    assert "Yours only" in page
    assert "Made for you alone" in flat(page)
    assert "Unlock your full 9:16 lock-screen charm" in flat(page)
    assert "no two charts" in flat(page)
    assert "data-talisman-save" not in page and "data-talisman-share" not in page

    started = start_session(client, token, birth_payload)
    assert started.status_code == 200
    data = started.json()
    preview = data["talisman_preview"]
    assert preview["locked"] is True
    assert preview["glyph"] == data["chart"]["day_master"]["hanja"]
    assert preview["breath"] == "" and preview["line"] == ""
    # The paid sheet is not in a free minute's reply.
    assert data["talisman"] is None


def test_the_paid_minute_still_gets_the_whole_charm(client, app_module, birth_payload, monkeypatch):
    from test_api import mock_secret
    mock_secret(monkeypatch, app_module)
    session = app_module.store.create_session(kind="paid", email="mina@example.com")
    started = start_session(client, session["token"], birth_payload)
    assert started.status_code == 200
    data = started.json()
    assert data["talisman"]["breath"] and data["talisman"]["line"]
    assert not data["talisman"].get("locked")
    assert data["talisman_preview"] is None


def test_the_paid_talisman_says_it_was_cut_for_this_chart_alone(client, app_module, birth_payload):
    session, report_id = paid_report(client, app_module, birth_payload)
    page = flat(client.get(f"/report/{report_id}").text)
    assert "cut for your chart" in page
    assert "no two charts make the same sheet" in page


# ---------------------------------------------------------------------------
# Five sheets: a charm is cut for an element before it is cut for a person
# ---------------------------------------------------------------------------

# One birth per day master element: the day stem decides it, and these five
# dates (1990) land on 甲 Wood, 丙 Fire, 戊 Earth, 庚 Metal and 壬 Water.
ELEMENT_BIRTHS = {"Wood": 9, "Fire": 11, "Earth": 13, "Metal": 5, "Water": 7}


def element_chart(payload, element):
    return chart_of(payload, day=ELEMENT_BIRTHS[element])


def test_each_day_master_gets_its_own_element_sheet(birth_payload):
    seen = {}
    for element in ELEMENT_BIRTHS:
        chart = element_chart(birth_payload, element)
        assert chart["day_master"]["element"] == element
        made = talisman.build_talisman(chart)
        assert made["element_key"] == element.lower()
        assert made["element_art"] == talisman.ELEMENT_ART[element.lower()]
        seen[element] = made["element_art"]
    # Five elements, five distinct sheets.
    paths = list(seen.values())
    assert len(set(paths)) == 5
    for path in paths:
        assert (REPO / path.lstrip("/")).is_file(), path


def test_an_unknown_element_falls_back_to_the_clean_gold_sheet():
    assert talisman.element_art("") == talisman.DEFAULT_ART
    assert talisman.element_art(None) == talisman.DEFAULT_ART
    assert talisman.element_art("aether") == talisman.DEFAULT_ART
    assert talisman.element_art("Water") == talisman.ELEMENT_ART["water"]
    assert talisman.element_art(" metal ") == talisman.ELEMENT_ART["metal"]


def test_the_locked_preview_keeps_the_sheet_of_the_chart_it_was_cut_from(birth_payload):
    for element in ELEMENT_BIRTHS:
        chart = element_chart(birth_payload, element)
        assert (talisman.preview_talisman(chart)["element_art"]
                == talisman.build_talisman(chart)["element_art"])
    # The sheet is not the paid part: a preview names its paper like the full one.
    preview = talisman.preview_talisman(chart_of(birth_payload))
    assert preview["element_art"] == talisman.ELEMENT_ART["metal"]
    assert preview["breath"] == "" and preview["line"] == ""


def test_the_page_offers_one_sheet_for_each_element():
    page = flat((REPO / "templates" / "landing.html").read_text(encoding="utf-8"))
    assert "One of five, cut to your element" in page
    assert "A secret charm (비밀 부적)" in page
    script = (REPO / "static" / "talisman.js").read_text(encoding="utf-8")
    for element in ("wood", "fire", "earth", "metal", "water"):
        assert talisman.ELEMENT_ART[element].split("/")[-1] in script, element
