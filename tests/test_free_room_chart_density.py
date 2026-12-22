"""The free room's chart, drawn at the density of the landing page's sample.

A visitor who typed their birth details into the free room met a thinner chart
than the sample on the landing page: four pillars and an element balance, while
the sample carried the hidden stems (藏干), the chart's own interactions
(合·沖·刑), the symbolic stars (神煞) and the ten-year cycles (大運). The same
four blocks are now drawn on the visitor's own chart, from their own birth
details, and the 2027 calendar is the one thing still sealed — exactly where the
landing page seals it.

The 60-second chat itself is not touched by any of this: same meter, same answer
prompt, same card.
"""

from __future__ import annotations

import json
import re

import prompts
import saju

MINA = {"calendar": "solar", "year": 1990, "month": 5, "day": 5, "leap": False,
        "time_known": True, "hour": 14, "minute": 30, "gender": "female",
        "tz_offset": 9, "concern": "new_year", "name": "Mina"}
ISO_DATE = re.compile(r"20\d{2}-\d{2}-\d{2}")
MONTH_NAMES = re.compile(r"\b(January|February|March|April|May|June|July|August|September|"
                         r"October|November|December)\b")


def demo_token(client) -> str:
    response = client.get("/demo-room?mode=chat&dob=1990-05-14", follow_redirects=False)
    assert response.status_code == 303
    return response.headers["location"].split("token=")[1].split("&")[0]


def open_room(client, app_module, monkeypatch, birth=None):
    monkeypatch.setattr(app_module.realtime, "configured", lambda: True)
    token = demo_token(client)
    response = client.post("/api/consult/start",
                           json={"token": token, "name": "Mina",
                                 "email": "mina@example.com", "birth": birth or MINA})
    assert response.status_code == 200, response.text
    return response.json()


# ---------------------------------------------------------------------------
# The start reply carries the four blocks, calculated from this chart
# ---------------------------------------------------------------------------

def test_the_free_rooms_start_reply_carries_the_four_blocks(client, app_module, monkeypatch):
    data = open_room(client, app_module, monkeypatch)
    chart = data["chart"]

    assert data["hidden_stems"] == saju.hidden_stem_table(chart)
    assert data["interactions"] == saju.natal_interactions(chart)
    assert data["symbolic_stars"] == saju.symbolic_stars(chart)
    assert data["luck_pillars"] == saju.luck_pillars(chart)

    # The four pillars are still the ones the strip draws, and the blocks are
    # that chart's — not a sample's.
    assert data["hidden_stems"]["day"][0]["stem"] == saju.HIDDEN_STEMS[chart["pillars"]["day"]["branch"]][0]
    assert data["luck_pillars"]["cycles"]
    assert any(cycle["now"] for cycle in data["luck_pillars"]["cycles"])


def test_the_free_charts_four_blocks_carry_no_2027_date(client, app_module, monkeypatch):
    data = open_room(client, app_module, monkeypatch)
    blob = json.dumps({key: data[key] for key in
                       ("hidden_stems", "interactions", "symbolic_stars", "luck_pillars")},
                      ensure_ascii=False)
    assert not ISO_DATE.search(blob)
    # A decade is named by its starting year, never by a month inside it.
    assert not MONTH_NAMES.search(blob)


def test_an_unknown_hour_leaves_the_hour_out_of_the_free_rooms_blocks(client, app_module,
                                                                     monkeypatch):
    data = open_room(client, app_module, monkeypatch,
                     birth=dict(MINA, time_known=False, hour=None, minute=None))
    assert "hour" not in data["hidden_stems"]
    assert all("hour" not in item["pillars"] for item in data["interactions"]["items"])
    assert all("hour" not in star["pillars"] for star in data["symbolic_stars"]["stars"])


# ---------------------------------------------------------------------------
# The room itself: the blocks and the one sealed line
# ---------------------------------------------------------------------------

def test_the_free_room_draws_the_four_blocks_under_the_four_pillars(client):
    body = client.get("/demo?mode=chat&dob=1990-05-14").text
    flat = re.sub(r"\s+", " ", body)
    assert 'id="chartStrip"' in body
    assert 'id="chartBrief"' in body
    assert 'id="hiddenStems"' in body and "Hidden Stems" in flat and "藏干" in flat
    assert 'id="natalInteractions"' in body and "Interactions" in flat and "合 · 沖 · 刑" in flat
    assert 'id="symbolicStars"' in body and "Symbolic Stars" in flat and "神煞" in flat
    assert 'id="luckRow"' in body and "10-Year Luck Pillars" in flat and "大運" in flat

    # The four pillars keep their strip, and the blocks sit under it.
    assert flat.index('id="chartStrip"') < flat.index('id="chartBrief"')
    assert flat.index('id="hiddenStems"') < flat.index('id="luckRow"')
    # The calendar is the one line still sealed, below the cycles.
    assert "2027 Fire Goat Interactions" in flat
    assert "exact clash &amp; opportunity dates unlocked in the full reading." in flat
    assert flat.index('id="luckRow"') < flat.index("2027 Fire Goat Interactions")
    assert "████ 2027" in flat
    # And nothing of a 2027 month or date is inside the chart block itself.
    block = flat[flat.index('id="chartBrief"'):flat.index('</main>')]
    assert not MONTH_NAMES.search(block)
    assert not ISO_DATE.search(block)


def test_the_room_renders_the_blocks_from_the_chart_it_was_given(client):
    script = client.get("/static/consult.js").text
    for marker in ("renderChartBrief", "paintHiddenStems", "paintInteractions",
                   "paintStars", "paintLuck", "chartBriefCounts"):
        assert marker in script, marker
    # Drawn from the room's own start reply, and from the page when a room is
    # opened again — never from a sample.
    assert "renderChartBrief(state.startData.chart, state.startData" in script
    assert "renderChartBrief(KS.chart, KS.chartExtras" in script
    body = client.get("/demo?mode=chat&dob=1990-05-14").text
    assert "chartExtras:" in body


def test_the_chart_folds_to_its_head_when_the_first_question_goes(client):
    body = client.get("/demo?mode=chat&dob=1990-05-14").text
    assert 'id="chartBriefToggle"' in body
    assert 'aria-expanded="true"' in body
    script = client.get("/static/consult.js").text
    assert "foldChartBrief" in script
    # The visitor's first question folds it, and the head still names what is in it.
    assert script.index("function sendTyped") < script.index("foldChartBrief();", script.index("function sendTyped"))
    assert "function setChartBriefOpen" in script


def test_a_returning_free_room_still_has_its_chart_in_full(client, app_module, monkeypatch):
    """A reload of the free room after the first question: the page itself carries
    the four blocks, because the start reply is not fetched a second time."""
    monkeypatch.setattr(app_module.realtime, "configured", lambda: True)
    token = demo_token(client)
    started = client.post("/api/consult/start",
                          json={"token": token, "birth": MINA}).json()
    session_chart = started["chart"]

    async def fake_reply(instructions, messages, *, model=None, max_tokens=None, temperature=0.85):
        return {"text": "Your 庚 metal reads the move clearly.", "model": "gpt-4o",
                "usage": {"total_tokens": 900}}

    monkeypatch.setattr(app_module.realtime, "chat_reply", fake_reply)
    answer = client.post("/api/consult/chat",
                         json={"token": token, "session_id": started["session_id"],
                               "message": "When is my 2027 turning point?"})
    assert answer.status_code == 200, answer.text

    page = client.get(f"/start?token={token}")
    assert page.status_code == 200
    body = page.text
    assert "chartExtras:" in body
    head = body.index("chartExtras:") + len("chartExtras:")
    extras, _ = json.JSONDecoder().raw_decode(body[head:].lstrip())
    assert set(extras) == {"hidden_stems", "interactions", "symbolic_stars", "luck_pillars"}
    assert extras["hidden_stems"] == saju.hidden_stem_table(session_chart)
    assert extras["luck_pillars"] == saju.luck_pillars(session_chart)


# ---------------------------------------------------------------------------
# What this change must not touch: the 60 seconds and the answer's length
# ---------------------------------------------------------------------------

def test_the_sixty_seconds_are_untouched(client, app_module, monkeypatch):
    data = open_room(client, app_module, monkeypatch)
    assert app_module.DEMO_SECONDS == 60
    assert data["chat_seconds"] == 60
    assert data["max_seconds"] == 60
    assert data["demo_chat"] is True
    # The typing meter, not a question count: the room still opens on its own
    # 60 seconds and the same chat note answers it.
    body = client.get("/demo?mode=chat&dob=1990-05-14").text
    assert "60 seconds" in re.sub(r"\s+", " ", body)
    # The free room keeps its short shape: 70 to 100 words, so the sixty seconds
    # hold two or three questions.
    assert "70 to 100 English words in all" in prompts.DEMO_CHAT_NOTE
