"""The owner's long test room (`/admin/free-test?...&deep=1`).

The reading a visitor buys is one breath a turn — three to five sentences — and
read as a customer in their own paid room it was thin, repetitive and dodged the
question that compares two things (the owner, 2026-12-15: "돈 주기 아까운",
"해설이 똑같은 말만 반복해", "한양대는 되고 과기대와 세종대는 안 되는 이유가 뭐냐고
물었는데 그냥 사주풀이만 한다").

So there is a second reading of the same chart, reachable only through the
owner's own admin link with `&deep=1`: the long turn, no repeated evidence
between turns, and a comparison question answered as a comparison. These tests
pin three things — the visitor's reading is byte-for-byte what it was, the deep
room is the one the link asks for and nothing else can set it, and the room
actually answers with it.
"""

from __future__ import annotations

import sqlite3
from urllib.parse import parse_qs, urlsplit

import pytest

OWNER_TOKEN = "owner-deep-token-456"
EXAM_QUESTION = "한양대는 되고 과기대와 세종대는 안 되는 이유가 뭐냐"


@pytest.fixture()
def owner(app_module, monkeypatch):
    monkeypatch.setattr(app_module, "ADMIN_TOKEN", OWNER_TOKEN)
    return OWNER_TOKEN


def mint(client, token=OWNER_TOKEN, **params):
    return client.get("/admin/free-test", params={"token": token, **params},
                      follow_redirects=False)


def token_from(response) -> str:
    return parse_qs(urlsplit(response.headers["location"]).query)["token"][0]


def chart_of(app_module, birth_payload):
    return app_module.saju.build_chart(app_module.saju.BirthInput.from_dict(birth_payload))


def started(app_module, birth_payload, **session_kwargs):
    """A reading that is already at its intake, ready for a typed turn."""
    chart = chart_of(app_module, birth_payload)
    session = app_module.store.create_session(is_test=True, **session_kwargs)
    app_module.store.save_birth(session["id"], birth_payload, chart)
    return app_module.store.get(session["id"])


def fake_model(monkeypatch, app_module, box: dict):
    async def reply(instructions, messages, *, model=None, max_tokens=None, temperature=0.0):
        box.setdefault("calls", []).append(instructions)
        box["instructions"] = instructions
        box["max_tokens"] = max_tokens
        return {"text": f"Your 庚 metal, read again ({len(box['calls'])}).", "model": "gpt-4.1",
                "usage": {}}
    monkeypatch.setattr(app_module.realtime, "configured", lambda: True)
    monkeypatch.setattr(app_module.realtime, "chat_reply", reply)


# ---------------------------------------------------------------------------
# The visitor's reading is what it always was
# ---------------------------------------------------------------------------

def test_a_visitors_paid_reading_is_not_the_long_one(app_module, birth_payload):
    chart = chart_of(app_module, birth_payload)
    text = app_module.prompts.build_master_instructions(chart, question=EXAM_QUESTION)
    assert app_module.prompts.LENGTH_RULE in text
    assert "Three to five sentences — 70 to 140 English words, or 150 to 300 Korean characters" in text
    assert "180 to 350 English words" not in text
    assert "THIS IS THE LONG READING" not in text


def test_a_visitors_free_answer_is_not_the_long_one(app_module, birth_payload):
    chart = chart_of(app_module, birth_payload)
    text = app_module.prompts.build_demo_chat_instructions(chart, question=EXAM_QUESTION)
    assert "150 to 210 English words" in text                     # the free room's own shape
    assert "THE SHAPE OF THIS FREE ANSWER IS THE LONG ONE" not in text
    assert "180 to 350 English words" not in text


def test_the_length_line_is_the_one_this_reading_always_had(app_module, birth_payload):
    """The short line lives in one constant now; the prompt still carries it whole."""
    chart = chart_of(app_module, birth_payload)
    text = " ".join(app_module.prompts.build_master_instructions(chart).split())
    assert app_module.prompts.LENGTH_RULE.split()[0] == "Three"
    assert "plain spoken prose, no headings or lists, then stop and let them answer" in text


# ---------------------------------------------------------------------------
# The long room
# ---------------------------------------------------------------------------

def test_the_long_room_swaps_the_length_and_closes_on_its_own_note(app_module, birth_payload):
    chart = chart_of(app_module, birth_payload)
    text = app_module.prompts.build_master_instructions(chart, question=EXAM_QUESTION, deep=True)
    # The short count is gone, not stacked under the long one.
    assert "70 to 140 English words" not in text
    assert "180 to 350 English words" in text and "700 to 1,300 Korean characters" in text
    # The three complaints, each its own clause of the note.
    assert "THIS IS THE LONG READING" in text
    assert "Each turn adds a layer; nothing already said is said again" in text
    assert "A question that compares, or asks why" in text
    assert "THE SHAPE OF EACH ANSWER — the long room's own form" in text
    assert "could not have been written last turn" in text
    # It is the last thing read before the answer is written.
    assert text.strip().endswith("all stand exactly as written above.")
    # And it is still the same reading: the answer first, the anchor, the bans.
    assert "DETERMINISTIC VERDICT ANCHOR" in text
    assert "Never sell fear" in text
    assert "THE SEEKER'S CHART" in text


def test_the_long_room_tells_the_reader_what_a_chart_cannot_separate(app_module, birth_payload):
    """Honesty is one clause inside the answer, never the answer instead of it."""
    chart = chart_of(app_module, birth_payload)
    text = app_module.prompts.build_master_instructions(chart, question=EXAM_QUESTION, deep=True)
    assert "a chart does not hold one school's admission list" in text
    assert "straight back to what the chart DOES separate" in text
    assert "This clause is not optional in a comparison answer" in text
    assert 'the word "because" belongs in the first two sentences' in text


def test_the_long_room_replaces_the_closing_formulas_where_they_are_written(app_module, birth_payload):
    """A note at the end did not stop the formula; the rule itself had to change.

    Measured on the live server (2026-12-15): with only an end note, three turns
    produced three "촌철살인 한 줄로 말하면" openers and three week's moves.
    """
    chart = chart_of(app_module, birth_payload)
    deep = app_module.prompts.build_master_instructions(chart, question=EXAM_QUESTION, deep=True)
    plain = app_module.prompts.build_master_instructions(chart, question=EXAM_QUESTION)
    assert "Once, never twice" in plain and "Once, never twice" not in deep
    assert "At most once in the whole reading" in deep
    assert "Close with one move for this week" in plain
    assert "no week's move, no blessing" in deep


def test_a_drifted_prompt_is_refused_rather_than_half_swapped(app_module):
    with pytest.raises(RuntimeError):
        app_module.prompts.deep_swaps("a prompt that no longer says any of it")


def test_the_long_room_does_not_end_every_turn_with_the_same_formula(app_module, birth_payload):
    """The 촌철살인 + week's move + blessing trio every turn was the repetition itself."""
    chart = chart_of(app_module, birth_payload)
    text = app_module.prompts.build_master_instructions(chart, question=EXAM_QUESTION, deep=True)
    assert "at most ONCE in the whole reading" in text
    assert '"촌철살인 한 줄로 말하면"' in text          # named as banned, not offered as a shape
    assert "never repeat it" in text
    # And a pointed question is allowed a short answer: the long room is not a long-winded one.
    assert "250 to 500 Korean characters" in text


def test_the_free_room_can_be_long_and_still_stops_on_its_variable(app_module, birth_payload):
    chart = chart_of(app_module, birth_payload)
    text = app_module.prompts.build_demo_chat_instructions(chart, question=EXAM_QUESTION, deep=True)
    assert "180 to 350 English words" in text
    assert "THE SHAPE OF THIS FREE ANSWER IS THE LONG ONE" in text
    # The closing clause is still LAST BEAT's, and it is still last.
    assert text.index("THE SHAPE OF THIS FREE ANSWER IS THE LONG ONE") < \
        text.index("# LAST BEAT — DECIDED FROM THEIR QUESTION")
    assert text.strip().startswith("You are Master")


def test_a_continuation_in_the_long_room_keeps_the_long_reading(app_module, birth_payload):
    chart = chart_of(app_module, birth_payload)
    text = app_module.prompts.build_continuation_instructions(
        chart, turns=[{"role": "seeker", "text": EXAM_QUESTION}], minutes=5, deep=True)
    assert "180 to 350 English words" in text and "THIS IS THE LONG READING" in text


# ---------------------------------------------------------------------------
# Only the owner's link can open it
# ---------------------------------------------------------------------------

def test_the_plain_test_link_is_still_the_ordinary_room(client, app_module, owner):
    session = app_module.store.get_by_token(token_from(mint(client, kind="paid")))
    assert session["is_test"] == 1
    assert (session.get("deep_mode") or 0) == 0


def test_the_deep_link_mints_the_long_room(client, app_module, owner):
    paid = app_module.store.get_by_token(token_from(mint(client, kind="paid", deep="1")))
    assert paid["kind"] == "paid" and paid["is_test"] == 1 and paid["deep_mode"] == 1
    demo = app_module.store.get_by_token(token_from(mint(client, kind="demo", deep="1")))
    assert demo["kind"] == "demo" and demo["deep_mode"] == 1
    # A deep paid test is still a five-minute reading with no payment behind it.
    assert app_module.remaining_seconds(paid) == 300


@pytest.mark.parametrize("flag", ["1", "true", "yes", "on"])
def test_the_flag_is_read_the_way_the_others_are(client, app_module, owner, flag):
    session = app_module.store.get_by_token(token_from(mint(client, deep=flag)))
    assert session["deep_mode"] == 1


def test_a_word_that_is_not_a_yes_leaves_the_room_ordinary(client, app_module, owner):
    for flag in ("", "0", "deep", "no"):
        session = app_module.store.get_by_token(token_from(mint(client, deep=flag)))
        assert (session.get("deep_mode") or 0) == 0


def test_a_visitors_session_is_never_deep(app_module):
    """The only writer of `deep_mode` is the admin link."""
    session = app_module.store.create_session(kind="paid")
    assert (session.get("deep_mode") or 0) == 0
    demo = app_module.store.create_session(kind="demo")
    assert (demo.get("deep_mode") or 0) == 0


def test_an_older_database_gains_the_column(app_module):
    with sqlite3.connect(app_module.store.DB_PATH) as conn:
        columns = {row[1] for row in conn.execute("PRAGMA table_info(sessions)")}
    assert "deep_mode" in columns


# ---------------------------------------------------------------------------
# The room answers with it
# ---------------------------------------------------------------------------

def test_the_chat_room_answers_a_deep_session_with_the_long_reading(
        client, app_module, monkeypatch, birth_payload):
    box: dict = {}
    fake_model(monkeypatch, app_module, box)
    session = started(app_module, birth_payload, kind="paid", deep_mode=True)

    response = client.post("/api/consult/chat",
                           json={"session_id": session["id"], "message": EXAM_QUESTION})
    assert response.status_code == 200
    assert "THIS IS THE LONG READING" in box["instructions"]
    assert "180 to 350 English words" in box["instructions"]
    # A long turn does not fit the short ceiling, so the long room has its own.
    assert box["max_tokens"] == app_module.realtime.DEEP_CHAT_MAX_TOKENS


def test_an_ordinary_room_is_answered_exactly_as_before(
        client, app_module, monkeypatch, birth_payload):
    box: dict = {}
    fake_model(monkeypatch, app_module, box)
    session = started(app_module, birth_payload, kind="paid")

    response = client.post("/api/consult/chat",
                           json={"session_id": session["id"], "message": EXAM_QUESTION})
    assert response.status_code == 200
    assert "180 to 350 English words" not in box["instructions"]
    assert "THIS IS THE LONG READING" not in box["instructions"]
    assert box["max_tokens"] is None                       # the reading's own 900


def test_a_visitors_kept_answer_is_not_handed_to_the_long_room(
        client, app_module, monkeypatch, birth_payload):
    """One answer per question was kept; the long room asks its own question."""
    box: dict = {}
    fake_model(monkeypatch, app_module, box)
    ordinary = started(app_module, birth_payload, kind="paid")
    first = client.post("/api/consult/chat",
                        json={"session_id": ordinary["id"], "message": EXAM_QUESTION})
    assert first.status_code == 200 and first.json()["cached"] is False

    deep = started(app_module, birth_payload, kind="paid", deep_mode=True)
    second = client.post("/api/consult/chat",
                         json={"session_id": deep["id"], "message": EXAM_QUESTION})
    assert second.status_code == 200
    assert len(box["calls"]) == 2                          # written again, not re-used
    assert "THIS IS THE LONG READING" in box["calls"][-1]
    assert "THIS IS THE LONG READING" not in box["calls"][0]
    assert second.json()["reply"] != first.json()["reply"]


def test_the_free_room_answers_a_deep_session_too(client, app_module, monkeypatch, birth_payload):
    box: dict = {}
    fake_model(monkeypatch, app_module, box)
    session = started(app_module, birth_payload, kind="demo", deep_mode=True)

    response = client.post("/api/consult/chat",
                           json={"session_id": session["id"], "message": EXAM_QUESTION})
    assert response.status_code == 200
    assert "THE SHAPE OF THIS FREE ANSWER IS THE LONG ONE" in box["instructions"]


def test_a_spoken_turn_in_the_long_room_gets_the_long_reading(app_module, birth_payload):
    session = started(app_module, birth_payload, kind="paid", deep_mode=True)
    text = app_module._voice_brain_instructions(session, [], question=EXAM_QUESTION)
    assert "THIS IS THE LONG READING" in text
    assert "180 to 350 English words" in text


def test_whoever_is_not_the_owner_still_gets_a_404(client):
    assert client.get("/admin/free-test", params={"token": "", "deep": "1"},
                      follow_redirects=False).status_code == 404
