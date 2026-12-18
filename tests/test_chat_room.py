"""The typed reading: no WebRTC, a text model, and the same master's chart.

A chat room used to be a muted voice room — the low-latency Realtime model still
doing the thinking, answering in text. Now the Chat door opens its own room:
`POST /api/consult/chat` carries the compressed master's prompt and the talk so
far to `gpt-4o`, and the answer comes back as text the room types out. These
tests hold the wire: the session checks, the history, the prompt that rides with
it, the turns written back for the report, and the browser that calls it.
"""

from __future__ import annotations

import uuid
from datetime import timedelta

import pytest

import prompts


def paid_token(client, app_module, email: str = "chat@example.com") -> str:
    session = app_module.store.create_session(
        kind="paid", email=email, order_id="sale_chat_" + uuid.uuid4().hex[:8])
    return session["token"]


def demo_token(client, app_module) -> str:
    session = app_module.store.create_session(kind="demo", ttl=timedelta(days=1))
    return session["token"]


def open_chat(client, app_module, monkeypatch, birth_payload, token: str | None = None):
    """Start a typed reading and return its session id."""
    monkeypatch.setattr(app_module.realtime, "configured", lambda: True)
    token = token or paid_token(client, app_module)
    response = client.post("/api/consult/start",
                           json={"token": token, "name": "Mina", "entry_mode": "chat",
                                 "birth": birth_payload})
    assert response.status_code == 200
    return response.json()["session_id"], response.json()


def fake_model(monkeypatch, app_module, box: dict):
    async def reply(instructions, messages, *, model=None, max_tokens=None, temperature=0.85):
        box["instructions"] = instructions
        box["messages"] = messages
        box["model"] = model
        return {"text": "Your 庚 metal has fire all around it. What week keeps repeating?",
                "model": "gpt-4o", "usage": {"total_tokens": 900}}
    monkeypatch.setattr(app_module.realtime, "chat_reply", reply)


def test_a_typed_turn_is_answered_by_the_text_model(
        client, app_module, monkeypatch, birth_payload):
    box: dict = {}
    session_id, start = open_chat(client, app_module, monkeypatch, birth_payload)
    fake_model(monkeypatch, app_module, box)

    turn = client.post("/api/consult/chat",
                       json={"session_id": session_id, "message": "What about my career?",
                             "turns": [{"role": "master", "text": start["chat_opening"]}]})
    assert turn.status_code == 200
    body = turn.json()
    assert body["reply"].startswith("Your 庚 metal")
    assert body["model"] == "gpt-4o"
    assert body["remaining_sec"] > 0
    # The model is the high-performance text one, and it answered the question.
    assert box["model"] is None                      # the caller left it at the default
    assert box["messages"][-1] == {"role": "user", "content": "What about my career?"}
    # The prompt is the compressed master's, with this seeker's chart in it — and it
    # is the long reading now (the house reading since 2026-12-15).
    assert "180 to 350 English words" in box["instructions"]
    assert "THIS IS THE LONG READING" in box["instructions"]
    assert "THE SEEKER'S CHART" in box["instructions"]
    assert len(box["instructions"]) <= prompts.PROMPT_CHAR_CEILING
    # The turns are kept for the report the paid reading earns.
    saved = app_module.store.get(session_id)["transcript"]
    assert [item["role"] for item in saved] == ["master", "seeker", "master"]
    assert saved[-1]["text"].startswith("Your 庚 metal")


def test_the_history_alternates_as_chat_messages(client, app_module, monkeypatch, birth_payload):
    box: dict = {}
    session_id, _ = open_chat(client, app_module, monkeypatch, birth_payload)
    fake_model(monkeypatch, app_module, box)
    turns = [
        {"role": "master", "text": "I have your Four Pillars open."},
        {"role": "seeker", "text": "Is this a good year to move?"},
        {"role": "master", "text": "Your day branch meets 未 in combination."},
        {"role": "seeker", "text": "And my work?"},
    ]
    response = client.post("/api/consult/chat",
                           json={"session_id": session_id, "message": "And my work?",
                                 "turns": turns})
    assert response.status_code == 200
    sent = box["messages"]
    assert sent[0] == {"role": "user", "content": "Is this a good year to move?"}
    assert sent[1]["role"] == "assistant"
    assert sent[-1] == {"role": "user", "content": "And my work?"}
    # The opening line the room already showed is not sent twice.
    assert sum(1 for item in sent if "Four Pillars open" in item["content"]) == 0


def test_the_free_preview_answers_inside_the_minute_and_then_locks(client, app_module,
                                                                  monkeypatch, birth_payload):
    """The free room is the chat room's own: the whole chart behind every answer.

    Inside the free minute the room answers again and again; the clock, not a
    question count, is what locks it, so the first answer comes back unlocked.
    """
    box: dict = {}
    monkeypatch.setattr(app_module.realtime, "configured", lambda: True)
    token = demo_token(client, app_module)
    started = client.post("/api/consult/start",
                          json={"token": token, "name": "", "entry_mode": "chat",
                                "birth": birth_payload})
    assert started.status_code == 200
    fake_model(monkeypatch, app_module, box)
    turn = client.post("/api/consult/chat",
                       json={"session_id": started.json()["session_id"],
                             "message": "What do you see?", "turns": []})
    assert turn.status_code == 200
    body = turn.json()
    assert body["locked"] is False and 58 <= body["seconds_left"] <= 60
    # The free preview's own prompt: the verdict first, one variable left open —
    # and the whole chart, so the letters it cites are real.
    assert "FREE 60-SECOND CHAT" in box["instructions"]
    assert "THE 2027 MONTH WINDOWS" in box["instructions"]
    assert "One variable left open, in the last sentence" in box["instructions"]
    assert "# LAST BEAT" in box["instructions"]
    assert "FREE ONE-MINUTE PREVIEW" not in box["instructions"]


def test_a_typed_turn_needs_an_open_reading(client, app_module, monkeypatch, birth_payload):
    monkeypatch.setattr(app_module.realtime, "configured", lambda: True)
    assert client.post("/api/consult/chat",
                       json={"session_id": "nope", "message": "hi"}).status_code == 404
    # A link that was issued but never opened has no chart to read.
    token = paid_token(client, app_module)
    session = app_module.store.get_by_token(token)
    assert client.post("/api/consult/chat",
                       json={"session_id": session["id"], "message": "hi"}).status_code == 409


def test_an_empty_message_is_refused(client, app_module, monkeypatch, birth_payload):
    box: dict = {}
    session_id, _ = open_chat(client, app_module, monkeypatch, birth_payload)
    fake_model(monkeypatch, app_module, box)
    response = client.post("/api/consult/chat", json={"session_id": session_id, "message": "  "})
    assert response.status_code == 400
    assert "instructions" not in box                 # nothing was spent on the model


def test_a_chat_turn_after_the_minutes_are_spent_is_refused(
        client, app_module, monkeypatch, birth_payload):
    box: dict = {}
    session_id, _ = open_chat(client, app_module, monkeypatch, birth_payload)
    fake_model(monkeypatch, app_module, box)
    budget = app_module.reading_budget(app_module.store.get(session_id))
    client.post("/api/consult/beat", json={"session_id": session_id, "segment_sec": budget})
    response = client.post("/api/consult/chat",
                           json={"session_id": session_id, "message": "one more?"})
    assert response.status_code == 410
    assert "instructions" not in box


def test_a_model_failure_keeps_the_minutes(client, app_module, monkeypatch, birth_payload):
    session_id, _ = open_chat(client, app_module, monkeypatch, birth_payload)

    async def broken(instructions, messages, *, model=None, max_tokens=None, temperature=0.85):
        raise app_module.realtime.RealtimeError("upstream 500")

    monkeypatch.setattr(app_module.realtime, "chat_reply", broken)
    before = app_module.store.get(session_id)["spent_sec"]
    response = client.post("/api/consult/chat",
                           json={"session_id": session_id, "message": "hello?"})
    assert response.status_code == 503
    assert app_module.store.get(session_id)["spent_sec"] == before
    assert not (app_module.store.get(session_id).get("transcript") or [])


def test_the_chat_model_is_configurable(app_module, monkeypatch):
    monkeypatch.setenv("OPENAI_CHAT_MODEL", "")
    assert app_module.realtime.CHAT_MODEL == "gpt-4.1"


def test_the_room_calls_the_endpoint_and_opens_no_channel(client):
    """The browser side: chat mode talks to the server, not to OpenAI's WebRTC."""
    script = client.get("/static/consult.js").text
    assert 'fetch("/api/consult/chat"' in script
    assert "function openChatOnly(" in script
    assert "function askChat(" in script
    # The answer is typed out with the same 50 ms tick a spoken transcript uses.
    assert "pushLiveMaster(data.reply" in script
    assert "endLiveMaster(data.reply" in script
    # Choosing Chat at the door never reaches the WebRTC connect path.
    start = script[script.index("async function startReading("):]
    start = start[:start.index("/* The free minute must never open on an empty stage.")]
    assert "if (!useMic)" in start and "openChatOnly(" in start
    assert start.index("openChatOnly(") < start.index("await connect(stream)")
    # And voice keeps its Realtime channel untouched.
    assert "https://api.openai.com/v1/realtime/calls" in script


def test_the_charms_and_the_voice_pace_are_untouched(app_module):
    assert app_module.realtime.OUTPUT_SPEED == 0.92
    assert app_module.realtime.CHAT_MAX_TOKENS > 0
