"""The room starts talking before the answer is finished.

A spoken answer is three to five sentences. It used to be one file end to end:
the model wrote all of it, the speech model read all of it, and only then did the
first word play — six to twelve seconds of a silent room, which on a phone is a
room the visitor has already left. Now the answer streams in, the server cuts it
into sentences, and the browser asks for one sentence's audio at a time: the
first is heard while the rest is still being written, and the next two are
fetched while the one before is playing.

These tests hold the two halves of that wire: the cut (the same sentences every
time the same words are read, whether they are read at once or as they arrive),
and the stream (each sentence handed over as it is finished, the turn written
down as it grows, the minutes counted once).
"""

from __future__ import annotations

import json

import realtime
from test_voice_brain import _token, open_voice_room

REPLY = (
    "Your Gyeong metal is wrapped in fire, so the same week keeps returning. "
    "It is the month that asks the most of you, not the year. "
    "Tell me what repeated this week and I will show you the move."
)


# ---------------------------------------------------------------------------
# The cut
# ---------------------------------------------------------------------------

def test_a_sentence_is_cut_where_the_room_should_breathe():
    parts = realtime.split_sentences(REPLY)
    assert parts == [
        "Your Gyeong metal is wrapped in fire, so the same week keeps returning.",
        "It is the month that asks the most of you, not the year.",
        "Tell me what repeated this week and I will show you the move.",
    ]


def test_a_mark_inside_a_word_or_an_abbreviation_is_not_the_end_of_a_sentence():
    text = ("It came back in 4.1 days, and Mr. Kim called the same evening. "
            "Mr. Kim, e.g. this week, is the one asking. \"Go now.\" She left.")
    parts = realtime.split_sentences(text)
    assert parts[0] == "It came back in 4.1 days, and Mr. Kim called the same evening."
    assert "Go now." in parts[-1]


def test_a_short_sentence_leans_on_the_next_one():
    """A bare "Yes." read on its own is a strange little bark in the room."""
    parts = realtime.split_sentences("Yes. The Wood day master is fed by your Metal month.")
    assert parts == ["Yes. The Wood day master is fed by your Metal month."]
    # The last words are heard whatever their length: there is nothing after them.
    assert realtime.split_sentences("The Wood day master is fed. 끝.")[-1] == "끝."


def test_a_sentence_with_no_end_mark_is_still_being_written():
    """The sentence the model is in the middle of is not a sentence yet."""
    text = "The Wood day master is fed by your Metal month. That is why the same"
    assert realtime.split_sentences(text, final=False) == [
        "The Wood day master is fed by your Metal month."]
    # Read once the answer is over, the unfinished words are the last sentence.
    assert realtime.split_sentences(text, final=True)[-1].startswith("That is why the same")


def test_the_parts_of_a_text_are_the_same_while_it_is_still_being_written():
    """Part 3 is asked for by number while part 4 does not exist yet.

    The room fetches a sentence the moment the server names it, so the cut of a
    half-written answer has to be the first sentences of the finished answer —
    otherwise the words spoken and the words asked for drift apart.
    """
    full = realtime.split_sentences(REPLY)
    for length in range(1, len(REPLY) + 1):
        prefix = realtime.split_sentences(REPLY[:length], final=False)
        assert prefix == full[:len(prefix)], REPLY[:length]
    # Even a short sentence that leans forward: it is held until it is long
    # enough, and never handed over as a piece of its own.
    text = "Yes. It is the month that asks the most of you."
    assert realtime.split_sentences("Yes.", final=False) == []
    assert realtime.split_sentences(text, final=False) == [text]


# ---------------------------------------------------------------------------
# The stream
# ---------------------------------------------------------------------------

def fake_stream(monkeypatch, app_module, box: dict, reply: str = REPLY,
                chunks: int = 7, fail: bool = False):
    pieces = [reply[i:i + chunks] for i in range(0, len(reply), chunks)]

    async def stream(instructions, messages, *, model=None, max_tokens=None,
                     temperature=0.85, meta=None):
        box["instructions"] = instructions
        box["messages"] = messages
        if isinstance(meta, dict):
            meta["model"] = "gpt-4.1-2025-04-14"
        for piece in pieces:
            yield piece
        if fail:
            raise app_module.realtime.RealtimeError("the model stopped mid-sentence")

    monkeypatch.setattr(app_module.realtime, "chat_reply_stream", stream)


def sse_events(body: str) -> list[tuple[str, dict]]:
    events = []
    for block in body.split("\n\n"):
        if not block.strip():
            continue
        event, data = "message", ""
        for line in block.splitlines():
            if line.startswith("event:"):
                event = line[len("event:"):].strip()
            elif line.startswith("data:"):
                data += line[len("data:"):].strip()
        events.append((event, json.loads(data)))
    return events


def test_the_stream_hands_over_each_sentence_before_the_answer_is_finished(
        client, app_module, monkeypatch, birth_payload):
    """The first sentence is an event of its own, and it comes before the end."""
    box: dict = {}
    session_id, _, _ = open_voice_room(client, app_module, monkeypatch, birth_payload)
    fake_stream(monkeypatch, app_module, box)

    response = client.post("/api/consult/voice-turn-stream",
                           json={"session_id": session_id, "message": "제 직업운은요?"})
    assert response.status_code == 200, response.text
    assert response.headers["content-type"].startswith("text/event-stream")
    events = sse_events(response.text)
    names = [name for name, _ in events]
    assert names[0] == "start"
    assert names[-1] == "done"
    assert "error" not in names

    start = events[0][1]
    assert start["mode"] == "answer"
    assert isinstance(start["index"], int) and start["index"] == 1

    sentences = [data for name, data in events if name == "sentence"]
    parts = realtime.split_sentences(REPLY)
    assert [item["text"] for item in sentences] == parts
    assert [item["part"] for item in sentences] == list(range(len(parts)))
    assert all(item["index"] == start["index"] for item in sentences)

    done = events[-1][1]
    assert done["reply"] == REPLY
    assert done["index"] == start["index"]
    assert done["parts"] == len(parts)
    assert done["model"] == "gpt-4.1-2025-04-14"
    assert done["remaining_sec"] > 0
    assert done["partial"] is False
    assert done["speak_voice"]
    assert "THE SEEKER'S CHART" in box["instructions"]

    saved = app_module.store.get(session_id)["transcript"]
    assert [item["role"] for item in saved] == ["seeker", "master"]
    assert saved[1]["text"] == REPLY


def test_the_turn_is_written_down_as_it_grows(
        client, app_module, monkeypatch, birth_payload):
    """`/speak?part=n` reads the turn from the session: the words must be there."""
    box: dict = {}
    session_id, _, _ = open_voice_room(client, app_module, monkeypatch, birth_payload)
    fake_stream(monkeypatch, app_module, box)
    saved: list[str] = []
    real_save = app_module.store.save_turns

    def spy(session_id_, turns):
        if turns and turns[-1].get("role") == "master":
            saved.append(turns[-1].get("text") or "")
        return real_save(session_id_, turns)

    monkeypatch.setattr(app_module.store, "save_turns", spy)
    client.post("/api/consult/voice-turn-stream",
                json={"session_id": session_id, "message": "제 직업운은요?"})
    parts = realtime.split_sentences(REPLY)
    # The first sentence was in the transcript before the answer was finished,
    # and every save grew by what had been written.
    assert any(text and parts[0] in text and text != REPLY for text in saved), saved
    assert saved[-1] == REPLY
    lengths = [len(text) for text in saved]
    assert lengths == sorted(lengths)


def test_a_streamed_turn_is_spoken_by_the_part_it_is_written_in(
        client, app_module, monkeypatch, birth_payload):
    box: dict = {}
    session_id, _, _ = open_voice_room(client, app_module, monkeypatch, birth_payload)
    fake_stream(monkeypatch, app_module, box)
    turn = client.post("/api/consult/voice-turn-stream",
                       json={"session_id": session_id, "message": "제 직업운은요?"})
    index = sse_events(turn.text)[-1][1]["index"]
    spoken: list[str] = []

    async def speak(text, voice=None, **kwargs):
        spoken.append(text)
        return {"audio": b"ID3\x03\x00part", "model": "gpt-4o-mini-tts",
                "voice": voice or "coral", "format": "mp3", "chars": len(text),
                "bytes": 11}

    monkeypatch.setattr(app_module.realtime, "speak", speak)
    parts = realtime.split_sentences(REPLY)
    for part in range(len(parts)):
        audio = client.post("/api/consult/speak",
                            json={"session_id": session_id, "index": index, "part": part})
        assert audio.status_code == 200, audio.text
        assert audio.headers["content-type"] == "audio/mpeg"
        assert audio.headers["x-turn-parts"] == str(len(parts))
        assert audio.headers["x-turn-part"] == str(part)
    assert spoken == parts


def test_a_sentence_that_is_not_in_the_turn_is_refused(
        client, app_module, monkeypatch, birth_payload):
    box: dict = {}
    session_id, _, _ = open_voice_room(client, app_module, monkeypatch, birth_payload)
    fake_stream(monkeypatch, app_module, box)
    turn = client.post("/api/consult/voice-turn-stream",
                       json={"session_id": session_id, "message": "제 직업운은요?"})
    index = sse_events(turn.text)[-1][1]["index"]

    async def speak(text, voice=None, **kwargs):
        raise AssertionError("the speech model must not be called")

    monkeypatch.setattr(app_module.realtime, "speak", speak)
    assert client.post("/api/consult/speak",
                       json={"session_id": session_id, "index": index,
                             "part": 99}).status_code == 404
    assert client.post("/api/consult/speak",
                       json={"session_id": session_id, "index": index,
                             "part": "first"}).status_code == 400
    # A seeker's own words are still not spoken, by part or whole.
    assert client.post("/api/consult/speak",
                       json={"session_id": session_id, "index": 0, "part": 0}).status_code == 400


def test_a_stream_that_says_nothing_leaves_no_turn_and_keeps_the_minutes(
        client, app_module, monkeypatch, birth_payload):
    box: dict = {}
    session_id, _, _ = open_voice_room(client, app_module, monkeypatch, birth_payload)
    fake_stream(monkeypatch, app_module, box, reply="", chunks=9, fail=True)

    response = client.post("/api/consult/voice-turn-stream",
                           json={"session_id": session_id, "message": "제 직업운은요?"})
    assert response.status_code == 200
    events = sse_events(response.text)
    assert [name for name, _ in events] == ["start", "error"]
    assert "minutes" in events[-1][1]["detail"]
    saved = app_module.store.get(session_id)["transcript"]
    assert [item["role"] for item in saved] == ["seeker"]


def test_a_stream_that_stops_mid_answer_keeps_what_was_said(
        client, app_module, monkeypatch, birth_payload):
    box: dict = {}
    session_id, _, _ = open_voice_room(client, app_module, monkeypatch, birth_payload)
    fake_stream(monkeypatch, app_module, box, fail=True)

    response = client.post("/api/consult/voice-turn-stream",
                           json={"session_id": session_id, "message": "제 직업운은요?"})
    events = sse_events(response.text)
    names = [name for name, _ in events]
    assert names[-1] == "done"
    done = events[-1][1]
    assert done["partial"] is True
    assert done["reply"] == REPLY
    assert app_module.store.get(session_id)["transcript"][-1]["text"] == REPLY


def test_the_stream_is_refused_where_a_turn_is_refused(
        client, app_module, monkeypatch):
    monkeypatch.setattr(app_module.realtime, "configured", lambda: True)
    assert client.post("/api/consult/voice-turn-stream",
                       json={"session_id": "nope", "message": "hi"}).status_code == 404
    token = _token(app_module)
    session = app_module.store.get_by_token(token)
    assert client.post("/api/consult/voice-turn-stream",
                       json={"session_id": session["id"], "message": "hi"}).status_code == 409
    assert client.post("/api/consult/voice-turn-stream",
                       json={"session_id": session["id"]}).status_code == 409


# ---------------------------------------------------------------------------
# The wire the browser uses
# ---------------------------------------------------------------------------

def test_the_browser_asks_for_one_sentence_at_a_time(client):
    script = client.get("/static/consult.js").text
    assert 'fetch("/api/consult/voice-turn-stream"' in script
    assert "function voicePump(" in script and "function queueVoicePart(" in script
    assert "part: part" in script
    # The first sentence is queued before the answer is over, and the parts of a
    # turn that was already heard as it was written are not fetched again.
    assert 'event === "sentence"' in script and 'event === "done"' in script
    assert "state.voiceAwaitingParts" in script
