"""The 2027 teaser: one calculated line about this chart, then the plan under blur.

The approved change (2026-12-17): the free chart says the year first — one sharp,
personal line built from the visitor's own Day Master, the element the chart holds
least and the element 2027 leads with — and directly under it the 2027 action plan
is shown with its four section titles crisp and its sentences blurred, one $4.99
door under it. Nothing here is invented: the line and the plan come from the same
``sewoon`` / ``sewoon_months`` arithmetic the paid reading explains, and every
calendar date is the seal the rest of the free page already uses.
"""

from __future__ import annotations

import json
import re

import saju

MINA = {"calendar": "solar", "year": 1990, "month": 5, "day": 5, "leap": False,
        "time_known": True, "hour": 14, "minute": 30, "gender": "female",
        "tz_offset": 9, "concern": "new_year", "name": "Mina"}
PARTNER = {"calendar": "solar", "year": 1992, "month": 11, "day": 3, "time_known": False,
           "gender": "male", "tz_offset": 9, "concern": "new_year"}

ISO_DATE = re.compile(r"20\d{2}-\d{2}-\d{2}")
FEAR_WORDS = ("disaster", "accident", "death", "illness", "bad luck", "danger",
              "guarantee", "will bring", "curse", "100%")
SECTION_KEYS = ["turning", "money", "love", "charm"]
SECTION_TITLES = ["1. Exact Turning-Point Months in 2027",
                  "2. Wealth & Career Move",
                  "3. Love & Relationship Timing",
                  "4. Personal 2027 Talisman Prescription"]


def teaser_text(teaser: dict) -> str:
    return " ".join([teaser.get("headline") or "", teaser.get("detail") or ""]
                    + [line for section in teaser.get("sections") or []
                       for line in section.get("lines") or []])


def demo_token(client) -> str:
    response = client.get("/demo-room?mode=chat&dob=1990-05-14", follow_redirects=False)
    assert response.status_code == 303
    return response.headers["location"].split("token=")[1].split("&")[0]


def start_demo(client, app_module, monkeypatch, payload=None):
    monkeypatch.setattr(app_module.realtime, "configured", lambda: True)
    token = demo_token(client)
    response = client.post("/api/consult/start",
                           json={"token": token, "name": "", "email": "",
                                 "birth": payload or MINA})
    assert response.status_code == 200, response.text
    return token, response.json()


# ---------------------------------------------------------------------------
# The line: calculated, personal, and never a promise
# ---------------------------------------------------------------------------

def test_the_free_chart_reply_carries_the_2027_teaser(client):
    data = client.post("/api/chart-preview", json={"birth": MINA}).json()
    teaser = data["teaser"]
    master = data["chart"]["day_master"]
    thin = (data["chart"]["missing_elements"] or [data["chart"]["weakest_element"]])[0]

    assert "2027" in teaser["headline"] and "丁未" in teaser["headline"]
    assert master["hanja"] in teaser["headline"]
    assert master["roman"] in teaser["headline"]
    assert master["element"] in teaser["headline"]
    assert thin in teaser["headline"]
    # The year leads with Fire; the line says so from the engine's own pillar.
    assert saju.sewoon(2027, data["chart"])["stem_element"] in teaser["headline"]

    # The second line names the season window and the month, and the ten god.
    assert teaser["season"] in teaser["detail"]
    assert saju.sewoon(2027, data["chart"])["ten_god"]["english"] in teaser["detail"]

    assert [section["key"] for section in teaser["sections"]] == SECTION_KEYS
    assert [section["title"] for section in teaser["sections"]] == SECTION_TITLES
    for section in teaser["sections"]:
        assert section["lines"], section["key"]


def test_the_line_names_the_month_the_engine_found(client):
    """The teaser is checkable against the chart drawn above it."""
    data = client.post("/api/chart-preview", json={"birth": MINA}).json()
    teaser = data["teaser"]
    notes = saju.pattern_notes(data["chart"], 2027)
    window = notes["opening"] or notes["pacing"]
    if window:
        assert window["animal"] in teaser["detail"]
        assert window["hanja"] in teaser["detail"]
    # The months are named by their animals; their dates stay sealed.
    for section in teaser["sections"]:
        for line in section["lines"]:
            assert not ISO_DATE.search(line), line


def test_the_teaser_opens_nothing_and_sells_no_fear(client):
    payloads = (MINA, dict(MINA, time_known=False),
                dict(MINA, year=1973, month=2, day=14, hour=3, minute=50,
                     gender="male", concern="career"))
    for payload in payloads:
        teaser = client.post("/api/chart-preview", json={"birth": payload}).json()["teaser"]
        text = teaser_text(teaser)
        assert not ISO_DATE.search(text), payload
        assert "→" not in text
        for word in FEAR_WORDS:
            assert word not in text.lower(), (payload, word)


def test_the_same_chart_gets_the_same_teaser_twice(client):
    first = client.post("/api/chart-preview", json={"birth": MINA}).json()["teaser"]
    second = client.post("/api/chart-preview", json={"birth": MINA}).json()["teaser"]
    assert first == second


def test_a_pair_keeps_its_own_card_and_no_single_chart_teaser(client):
    data = client.post("/api/chart-preview",
                       json={"birth": MINA, "partner": PARTNER}).json()
    assert data.get("teaser") is None
    assert data["compatibility"]


# ---------------------------------------------------------------------------
# The room: where the visitor really meets their own chart
# ---------------------------------------------------------------------------

def test_the_free_rooms_start_reply_carries_the_teaser(client, app_module, monkeypatch):
    _, data = start_demo(client, app_module, monkeypatch)
    teaser = data["teaser"]
    assert teaser and teaser["headline"]
    assert data["chart"]["day_master"]["roman"] in teaser["headline"]
    assert [section["key"] for section in teaser["sections"]] == SECTION_KEYS


def test_a_paid_start_reply_has_no_teaser(client, app_module, monkeypatch):
    monkeypatch.setattr(app_module.realtime, "configured", lambda: True)
    session = app_module.store.create_session(kind="paid", email="teaser@example.com",
                                              order_id="sale_teaser_paid")
    response = client.post("/api/consult/start",
                           json={"token": session["token"], "name": "", "email": "",
                                 "birth": MINA, "entry_mode": "chat"})
    assert response.status_code == 200, response.text
    assert response.json()["teaser"] is None


def test_a_reopened_free_room_draws_the_teaser_from_its_stored_chart(client, app_module,
                                                                   monkeypatch):
    token, data = start_demo(client, app_module, monkeypatch)
    page = client.get(f"/start?token={token}")
    assert page.status_code == 200
    body = page.text
    head = body.index("\n    teaser: ") + len("\n    teaser: ")
    teaser, _ = json.JSONDecoder().raw_decode(body[head:].lstrip())
    assert teaser and teaser["headline"]
    assert teaser["headline"] == data["teaser"]["headline"]


# ---------------------------------------------------------------------------
# The page: the line, the locked plan, the one price
# ---------------------------------------------------------------------------

def test_the_free_room_puts_the_conversation_first_and_the_teaser_under_it(client):
    """The first screen is the chat: pillars, greeting, three questions, box.

    The 2027 teaser and the chart in full follow the conversation, not the
    other way round: a visitor who opens the room meets the question chips
    without scrolling, and the $4.99 plan is the next thing under the box.
    """
    body = client.get("/demo?mode=chat&dob=1990-05-14").text
    flat = re.sub(r"\s+", " ", body)
    assert 'id="chartStrip"' in body
    assert 'id="chartTeaser"' in body
    assert 'id="teaserHead"' in body and 'id="teaserLine"' in body
    assert 'id="teaserPlan"' in body
    assert flat.index('id="chartStrip"') < flat.index('id="transcript"')
    assert flat.index('id="transcript"') < flat.index('id="askChips"')
    assert flat.index('id="askChips"') < flat.index('id="typeBox"')
    assert flat.index('id="typeBox"') < flat.index('id="chartTeaser"')
    assert flat.index('id="chartTeaser"') < flat.index('id="chartBrief"')


def test_the_locked_plan_shows_its_titles_and_hides_its_sentences(client):
    body = client.get("/demo?mode=chat&dob=1990-05-14").text
    flat = re.sub(r"\s+", " ", body)
    assert "Locked 2027 Action Plan &amp; Monthly Timing" in flat
    for title in SECTION_TITLES:
        escaped = title.replace("&", "&amp;")
        assert escaped in flat, title
    # The four blurred bodies are places the engine fills, keyed by section.
    for key in SECTION_KEYS:
        assert f'data-teaser="{key}"' in body, key

    styles = client.get("/static/teaser.css").text
    rule = re.search(r"\.ct-blur \{([^}]*)\}", styles)
    assert rule, "no blur rule"
    assert "filter: blur(5px)" in rule.group(1), rule.group(1)
    assert "user-select: none" in rule.group(1), rule.group(1)
    assert "-webkit-user-select: none" in rule.group(1), rule.group(1)


def test_the_one_door_under_the_plan_says_what_it_opens(client, app_module, monkeypatch):
    monkeypatch.setattr(app_module, "GUMROAD_CHECKOUT_URL",
                        "https://pay.ksajuvoice.com/l/ksaju2027")
    monkeypatch.setattr(app_module, "PAYMENT_PROVIDER", "gumroad")
    body = client.get("/demo?mode=chat&dob=1990-05-14").text
    flat = re.sub(r"\s+", " ", body)
    assert 'id="teaserUnlock"' in body
    assert "Unlock Full 2027 Reading + 5-Min Live Voice Consultation + 2027 Talisman" in flat
    assert "https://pay.ksajuvoice.com/l/ksaju2027" in body
    assert 'data-track="checkout"' in body[body.index('id="teaserUnlock"') - 400:
                                           body.index('id="teaserUnlock"') + 400]
    assert "Apple Pay · Google Pay · Card · PayPal" in flat
    # The button sits under the plan it explains.
    assert flat.index('id="teaserPlan"') < flat.index('id="teaserUnlock"')


def test_the_room_draws_the_teaser_from_the_reply_and_only_for_a_solo_free_chart(client):
    script = client.get("/static/consult.js").text
    assert "function renderTeaser" in script
    assert "renderTeaser(state.startData.teaser, state.startData.partner_chart)" in script
    assert "renderTeaser(KS.teaser)" in script
    assert "data-teaser" in script
    # A paid room and a pair never draw it.
    assert 'state.kind !== "demo"' in script and "partnerChart" in script
    # With the plan on screen the room is taller than one screen, so the page
    # scrolls instead of squeezing the chat.
    assert 'classList.add("room-teaser")' in script
    assert 'classList.remove("room-teaser")' in script
    styles = client.get("/static/teaser.css").text
    assert "body.room-teaser" in styles and "overflow-y: auto" in styles


def test_the_landing_page_holds_the_same_block_for_a_visitor_chart(client):
    body = client.get("/").text
    assert 'id="chartTeaser"' in body
    assert 'id="teaserUnlock"' in body
    script = client.get("/static/landing.js").text
    assert "data.teaser" in script
    # A sample chart is never given the visitor's line, and never the plan.
    assert "!sample && solo && teaser" in script
    assert "teaserBox.hidden = true" in script
