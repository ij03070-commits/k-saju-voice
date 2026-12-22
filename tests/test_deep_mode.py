"""The two rooms one chart can be read in, and which room a session is given.

The reading a visitor buys used to be one breath a turn — three to five sentences —
and read as a customer in their own paid room it was thin, repetitive and it dodged
the question that compares two things (the owner, 2026-12-15: "돈 주기 아까운",
"해설이 똑같은 말만 반복해", "한양대는 되고 과기대와 세종대는 안 되는 이유가 뭐냐고
물었는데 그냥 사주풀이만 한다").

So the long reading became the house reading that same day: ``store.create_session``
mints every session with ``deep_mode=1`` — a buyer's chat or voice turn, the free
answer, a continuation — and the short reading of before lives only behind the
owner's own ``/admin/free-test?...&deep=0`` link, so the two can be read side by
side on one chart. These tests pin it in four places: the store's default, the
admin link, the prompt each room is written with, and the answer a room sends.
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
# The long reading is what every room is minted with
# ---------------------------------------------------------------------------

def test_every_session_is_minted_with_the_long_reading(app_module):
    paid = app_module.store.create_session(kind="paid")
    demo = app_module.store.create_session(kind="demo")
    assert paid["deep_mode"] == 1 and demo["deep_mode"] == 1


def test_the_plain_test_link_opens_the_long_room(client, app_module, owner):
    """The link the owner has in a bookmark, with no flag at all, is the house room."""
    for kind in ("paid", "demo"):
        session = app_module.store.get_by_token(token_from(mint(client, kind=kind)))
        assert session["kind"] == kind and session["is_test"] == 1
        assert session["deep_mode"] == 1


def test_the_short_room_is_the_owners_asking(client, app_module, owner):
    """`&deep=0` is the only way a session is short: the room of before, to compare."""
    for flag in ("0", "false", "no", "off"):
        session = app_module.store.get_by_token(token_from(mint(client, deep=flag)))
        assert (session.get("deep_mode") or 0) == 0
    # A deep paid test is still a five-minute reading with no payment behind it.
    paid = app_module.store.get_by_token(token_from(mint(client, kind="paid", deep="0")))
    assert app_module.remaining_seconds(paid) == 300


@pytest.mark.parametrize("flag", ["1", "true", "yes", "on"])
def test_the_flag_is_read_the_way_the_others_are(client, app_module, owner, flag):
    session = app_module.store.get_by_token(token_from(mint(client, deep=flag)))
    assert session["deep_mode"] == 1


def test_the_free_preview_is_the_long_one_too(client, app_module):
    """A visitor's own door mints the house room, with no flag on it anywhere."""
    response = client.get("/demo?mode=chat&dob=1990-05-14", follow_redirects=False)
    assert response.status_code == 303
    session = app_module.store.get_by_token(token_from(response))
    assert session["kind"] == "demo" and session["deep_mode"] == 1


# ---------------------------------------------------------------------------
# The prompt each room is written with
# ---------------------------------------------------------------------------

def test_the_house_prompt_is_the_long_reading(app_module, birth_payload):
    chart = chart_of(app_module, birth_payload)
    text = app_module.prompts.build_master_instructions(chart, question=EXAM_QUESTION)
    assert "180 to 350 English words" in text and "700 to 1,300 Korean characters" in text
    assert "THIS IS THE LONG READING" in text
    # The short count is gone, not stacked under the long one.
    assert "70 to 140 English words" not in text
    # The three complaints, each its own clause of the note.
    assert "Each turn adds a layer; nothing already said is said again" in text
    assert "A question that compares, or asks why" in text
    assert "THE SHAPE OF EACH ANSWER — the long room's own form" in text
    # It is the last thing read before the answer is written.
    assert text.strip().endswith("all stand exactly as written above.")
    # And it is still the same reading: the answer first, the anchor, the bans.
    assert "DETERMINISTIC VERDICT ANCHOR" in text
    assert "Never sell fear" in text
    assert "THE SEEKER'S CHART" in text


def test_the_short_room_is_the_reading_of_before(app_module, birth_payload):
    """`deep=False` is the prompt this service was sold with until 2026-12-15."""
    chart = chart_of(app_module, birth_payload)
    text = app_module.prompts.build_master_instructions(chart, question=EXAM_QUESTION,
                                                       deep=False)
    assert app_module.prompts.LENGTH_RULE in text
    assert "70 to 140 English words" in text
    assert "180 to 350 English words" not in text
    assert "THIS IS THE LONG READING" not in text
    assert "plain spoken prose, no headings or lists, then stop and let them answer" in text


def test_the_long_room_tells_the_reader_what_a_chart_cannot_separate(app_module, birth_payload):
    """Honesty is one clause inside the answer, never the answer instead of it."""
    chart = chart_of(app_module, birth_payload)
    text = app_module.prompts.build_master_instructions(chart, question=EXAM_QUESTION)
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
    deep = app_module.prompts.build_master_instructions(chart, question=EXAM_QUESTION)
    plain = app_module.prompts.build_master_instructions(chart, question=EXAM_QUESTION,
                                                        deep=False)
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
    text = app_module.prompts.build_master_instructions(chart, question=EXAM_QUESTION)
    assert "at most ONCE in the whole reading" in text
    assert '"촌철살인 한 줄로 말하면"' in text          # named as banned, not offered as a shape
    assert "never repeat it" in text
    # And a pointed question is allowed a short answer: the long room is not a long-winded one.
    assert "250 to 500 Korean characters" in text


def test_the_free_answer_is_short_and_still_stops_on_its_variable(app_module, birth_payload):
    """The free minute's own shape (2026-12-16): 70 to 100 words, two or three
    questions inside the sixty seconds; the paid reading stays long."""
    chart = chart_of(app_module, birth_payload)
    text = app_module.prompts.build_demo_chat_instructions(chart, question=EXAM_QUESTION)
    assert "70 to 100 English words in all" in text
    assert "Never more than 100 English words" in text
    assert "180 to 350 English words" not in text
    assert "THE SHAPE OF THIS FREE ANSWER IS THE LONG ONE" not in text
    assert "THIS IS THE LONG READING" not in text
    # The closing clause is still LAST BEAT's, and it is still last.
    assert text.index("# THIS IS THE FREE 60-SECOND CHAT") < \
        text.index("# LAST BEAT — DECIDED FROM THEIR QUESTION")
    assert text.strip().startswith("You are Master")
    # The paid room is still the long reading on the same chart.
    paid = app_module.prompts.build_master_instructions(chart, question=EXAM_QUESTION)
    assert "180 to 350 English words" in paid and "THIS IS THE LONG READING" in paid


def test_a_continuation_keeps_the_long_reading(app_module, birth_payload):
    chart = chart_of(app_module, birth_payload)
    text = app_module.prompts.build_continuation_instructions(
        chart, turns=[{"role": "seeker", "text": EXAM_QUESTION}], minutes=5)
    assert "180 to 350 English words" in text and "THIS IS THE LONG READING" in text


# ---------------------------------------------------------------------------
# The schema, and the readings that were already open
# ---------------------------------------------------------------------------

def test_an_older_database_gains_the_column(app_module):
    with sqlite3.connect(app_module.store.DB_PATH) as conn:
        columns = {row[1] for row in conn.execute("PRAGMA table_info(sessions)")}
    assert "deep_mode" in columns


def test_the_readings_already_open_move_onto_the_long_one(app_module, tmp_path, monkeypatch):
    """A buyer's link already in hand was minted short; the switch reaches it once.

    A link lasts PAID_TOKEN_DAYS, so the thin reading would otherwise outlive the
    deploy by two weeks. The move is written once, on the first boot that carries
    the switch: an owner's `&deep=0` room minted afterwards stays short.
    """
    monkeypatch.setattr(app_module.store, "DB_PATH", tmp_path / "old.db")
    app_module.store.init_db()
    opened = app_module.store.create_session(kind="paid")
    with sqlite3.connect(app_module.store.DB_PATH) as conn:
        # The database as it was before the switch: no flag, and a short row.
        conn.execute("DELETE FROM meta WHERE key=?", (app_module.store.DEEP_DEFAULT_KEY,))
        conn.execute("UPDATE sessions SET deep_mode=0 WHERE id=?", (opened["id"],))

    app_module.store.init_db()
    assert app_module.store.get(opened["id"])["deep_mode"] == 1
    assert app_module.store.get_meta(app_module.store.DEEP_DEFAULT_KEY)

    later = app_module.store.create_session(kind="paid", deep_mode=False)
    app_module.store.init_db()                      # a redeploy must not touch it again
    assert app_module.store.get(later["id"])["deep_mode"] == 0


# ---------------------------------------------------------------------------
# The room answers with it
# ---------------------------------------------------------------------------

def test_the_chat_room_answers_with_the_long_reading(client, app_module, monkeypatch,
                                                     birth_payload):
    box: dict = {}
    fake_model(monkeypatch, app_module, box)
    session = started(app_module, birth_payload, kind="paid")

    response = client.post("/api/consult/chat",
                           json={"session_id": session["id"], "message": EXAM_QUESTION})
    assert response.status_code == 200
    assert "THIS IS THE LONG READING" in box["instructions"]
    assert "180 to 350 English words" in box["instructions"]
    # No ceiling is named per room any more: every room is written under the long
    # one, which is the floor under realtime.CHAT_MAX_TOKENS.
    assert box["max_tokens"] is None
    assert app_module.realtime.CHAT_MAX_TOKENS >= app_module.realtime.DEEP_CHAT_MAX_TOKENS


def test_the_short_room_is_answered_short(client, app_module, monkeypatch, birth_payload):
    box: dict = {}
    fake_model(monkeypatch, app_module, box)
    session = started(app_module, birth_payload, kind="paid", deep_mode=False)

    response = client.post("/api/consult/chat",
                           json={"session_id": session["id"], "message": EXAM_QUESTION})
    assert response.status_code == 200
    assert "180 to 350 English words" not in box["instructions"]
    assert "THIS IS THE LONG READING" not in box["instructions"]
    assert app_module.prompts.LENGTH_RULE in box["instructions"]


def test_the_two_rooms_do_not_share_a_kept_answer(client, app_module, monkeypatch,
                                                  birth_payload):
    """One answer per question was kept; each room asks and keeps its own."""
    box: dict = {}
    fake_model(monkeypatch, app_module, box)
    short = started(app_module, birth_payload, kind="paid", deep_mode=False)
    first = client.post("/api/consult/chat",
                        json={"session_id": short["id"], "message": EXAM_QUESTION})
    assert first.status_code == 200 and first.json()["cached"] is False

    long = started(app_module, birth_payload, kind="paid")
    second = client.post("/api/consult/chat",
                         json={"session_id": long["id"], "message": EXAM_QUESTION})
    assert second.status_code == 200
    assert len(box["calls"]) == 2                          # written again, not re-used
    assert "THIS IS THE LONG READING" in box["calls"][-1]
    assert "THIS IS THE LONG READING" not in box["calls"][0]
    assert second.json()["reply"] != first.json()["reply"]


def test_the_free_room_answers_short_under_its_own_ceiling(client, app_module, monkeypatch,
                                                            birth_payload):
    box: dict = {}
    fake_model(monkeypatch, app_module, box)
    session = started(app_module, birth_payload, kind="demo")

    response = client.post("/api/consult/chat",
                           json={"session_id": session["id"], "message": EXAM_QUESTION})
    assert response.status_code == 200
    assert "70 to 100 English words in all" in box["instructions"]
    assert "THIS IS THE LONG READING" not in box["instructions"]
    # A runaway free answer cannot eat the minute; the paid ceiling is untouched.
    assert box["max_tokens"] == app_module.realtime.DEMO_CHAT_MAX_TOKENS
    assert app_module.realtime.CHAT_MAX_TOKENS >= app_module.realtime.DEEP_CHAT_MAX_TOKENS


def test_a_spoken_turn_gets_the_long_reading(app_module, birth_payload):
    session = started(app_module, birth_payload, kind="paid")
    text = app_module._voice_brain_instructions(session, [], question=EXAM_QUESTION)
    assert "THIS IS THE LONG READING" in text
    assert "180 to 350 English words" in text


def test_whoever_is_not_the_owner_still_gets_a_404(client):
    assert client.get("/admin/free-test", params={"token": "", "deep": "1"},
                      follow_redirects=False).status_code == 404
