"""One chart, one question, one answer.

A seeker asked the same question twice in a live reading and heard two different
conclusions — "he will pass" and then "it looks difficult" — which is the one
thing a reading cannot do: it read as the master guessing. Two locks hold the
answer now, and these tests hold both of them:

* the master writes at ``temperature=0.0`` (and the request says so), so the
  model's own answer to a question is its one most likely answer;
* an answer already given is kept (``chatcache``) and handed back — in the typed
  room, the voice room and the streamed room — so a second ask cannot be
  rewritten at all.

The rest of the room is unchanged, and that is asserted too: the free preview's
one question is still one question, the paid minutes still count down, and the
transcript still keeps both turns.
"""

from __future__ import annotations

import asyncio
from datetime import timedelta

import chatcache
import realtime
from test_chat_room import open_chat
from test_stream_speech import sse_events
from test_voice_brain import open_voice_room


# ---------------------------------------------------------------------------
# The temperature, and the request that carries it
# ---------------------------------------------------------------------------

def test_the_master_writes_at_zero_temperature():
    assert realtime.CHAT_TEMPERATURE == 0.0
    for function in (realtime.chat_reply, realtime.chat_reply_stream):
        assert function.__kwdefaults__["temperature"] == 0.0, function.__name__


def test_the_typed_turn_sends_zero_temperature_to_the_model(monkeypatch):
    """Not just the default this module declares — the body OpenAI is handed."""
    seen: dict = {}

    class FakeResponse:
        status_code = 200

        def json(self):
            return {"choices": [{"message": {"content": "Yes. The 庚 metal holds."}}],
                    "model": "gpt-4.1-2025-04-14"}

    class FakeClient:
        def __init__(self, *args, **kwargs):
            pass

        async def __aenter__(self):
            return self

        async def __aexit__(self, *exc):
            return False

        async def post(self, url, headers=None, json=None):
            seen["url"] = url
            seen["body"] = json
            return FakeResponse()

    monkeypatch.setenv("OPENAI_API_KEY", "sk-test-temperature")
    monkeypatch.setattr(realtime.httpx, "AsyncClient", FakeClient)

    answer = asyncio.run(realtime.chat_reply(
        "the master's rules", [{"role": "user", "content": "Will he pass?"}]))
    assert answer["text"] == "Yes. The 庚 metal holds."
    assert seen["url"].endswith("/chat/completions")
    assert seen["body"]["temperature"] == 0.0
    assert seen["body"]["messages"][0] == {"role": "system", "content": "the master's rules"}


# ---------------------------------------------------------------------------
# The same question, asked again
# ---------------------------------------------------------------------------

ONE = "Your 庚 metal is wrapped in fire, and the 합 that decides it comes in June. He passes."
TWO = "It looks difficult — the 충 this year falls on his own month. Wait for the second round."


def counting_model(monkeypatch, app_module, texts=(ONE, TWO)):
    """A model that answers differently every time it is asked, and counts asks."""
    calls: list = []

    async def reply(instructions, messages, *, model=None, max_tokens=None, temperature=0.0):
        calls.append(messages)
        text = texts[min(len(calls) - 1, len(texts) - 1)]
        return {"text": text, "model": "gpt-4.1", "usage": {"total_tokens": 900}}

    monkeypatch.setattr(app_module.realtime, "chat_reply", reply)
    return calls


def ask(client, session_id, question, turns=None):
    body = {"session_id": session_id, "message": question}
    if turns is not None:
        body["turns"] = turns
    return client.post("/api/consult/chat", json=body)


def said(app_module, session_id):
    """The talk so far, as the browser would send it back."""
    return app_module.store.get(session_id).get("transcript") or []


def test_the_same_chart_and_the_same_question_is_one_answer(
        client, app_module, monkeypatch, birth_payload):
    calls = counting_model(monkeypatch, app_module)
    session_id, _ = open_chat(client, app_module, monkeypatch, birth_payload)

    first = ask(client, session_id, "Will my son pass the exam?")
    assert first.status_code == 200, first.text
    assert first.json()["reply"] == ONE
    assert first.json()["cached"] is False

    # The seeker asks it again, having heard the answer in between — the case the
    # founder hit: a different conclusion the second time.
    transcript = app_module.store.get(session_id)["transcript"]
    second = ask(client, session_id, "Will my son pass the exam?", turns=transcript)
    assert second.status_code == 200, second.text
    assert second.json()["reply"] == first.json()["reply"]
    assert second.json()["reply"] == ONE
    assert second.json()["cached"] is True
    # One model call for two asks, and both turns are still written for the report.
    assert len(calls) == 1
    saved = app_module.store.get(session_id)["transcript"]
    answers = [turn["text"] for turn in saved if turn["role"] == "master"]
    assert answers == [ONE, ONE]


def test_case_spacing_and_the_end_mark_do_not_make_a_new_question(
        client, app_module, monkeypatch, birth_payload):
    calls = counting_model(monkeypatch, app_module)
    session_id, _ = open_chat(client, app_module, monkeypatch, birth_payload)

    assert ask(client, session_id, "Will my son pass the exam?").json()["reply"] == ONE
    again = ask(client, session_id, "  will my son pass the exam   ")
    assert again.json()["reply"] == ONE
    assert again.json()["cached"] is True
    assert len(calls) == 1


def test_a_different_question_is_a_new_reading(client, app_module, monkeypatch, birth_payload):
    calls = counting_model(monkeypatch, app_module)
    session_id, _ = open_chat(client, app_module, monkeypatch, birth_payload)

    assert ask(client, session_id, "Will my son pass the exam?").json()["reply"] == ONE
    other = ask(client, session_id, "When does my money open up?")
    assert other.json()["reply"] == TWO
    assert other.json()["cached"] is False
    assert len(calls) == 2


def test_another_chart_is_another_reading(client, app_module, monkeypatch, birth_payload):
    calls = counting_model(monkeypatch, app_module)
    mine, _ = open_chat(client, app_module, monkeypatch, birth_payload)

    # A second reading with a different chart, opened the same way.
    token = app_module.store.create_session(kind="paid", email="other@example.com",
                                           order_id="sale_same_q_other")["token"]
    started = client.post("/api/consult/start",
                          json={"token": token, "name": "Jun", "entry_mode": "chat",
                                "birth": dict(birth_payload, year=1984, month=11, day=2,
                                              hour=6, minute=5, gender="male", name="Jun")})
    assert started.status_code == 200, started.text
    theirs_id = started.json()["session_id"]

    assert ask(client, mine, "Will my son pass the exam?").json()["reply"] == ONE
    theirs = ask(client, theirs_id, "Will my son pass the exam?")
    assert theirs.json()["reply"] == TWO
    assert theirs.json()["cached"] is False
    assert len(calls) == 2


def test_a_short_question_that_points_at_the_turn_before_keeps_its_context(
        client, app_module, monkeypatch, birth_payload):
    """"What about that?" means what was just said, so it is not one question twice."""
    calls = counting_model(monkeypatch, app_module, texts=("A", "B", "C", "D"))
    session_id, _ = open_chat(client, app_module, monkeypatch, birth_payload)

    ask(client, session_id, "Will my son pass the exam?", turns=said(app_module, session_id))
    after_exam = ask(client, session_id, "What about that?", turns=said(app_module, session_id))
    ask(client, session_id, "Will my money open up this year?", turns=said(app_module, session_id))
    after_money = ask(client, session_id, "What about that?", turns=said(app_module, session_id))
    assert len(calls) == 4
    assert after_exam.json()["reply"] != after_money.json()["reply"]


def test_the_free_preview_still_answers_inside_the_minute_only(
        client, app_module, monkeypatch, birth_payload):
    """The same-question table must not answer a spent minute, nor cost a second call.

    The table is not a free-answer meter any more: inside the minute the same
    question is answered once from the model and handed back from the table
    after that, and a minute that is spent is the paid card — never a third call.
    """
    from datetime import timedelta

    import store as store_module

    calls = counting_model(monkeypatch, app_module)
    monkeypatch.setattr(app_module.realtime, "configured", lambda: True)
    token = app_module.store.create_session(kind="demo", ttl=timedelta(days=1))["token"]
    session_id, _ = open_chat(client, app_module, monkeypatch, birth_payload, token=token)

    first = ask(client, session_id, "Will my son pass the exam?")
    assert first.status_code == 200
    again = ask(client, session_id, "Will my son pass the exam?")
    assert again.status_code == 200                 # the minute is still running
    assert again.json()["cached"] is True            # and the table answered, not the model
    assert len(calls) == 1

    # Once the minute is spent the room is the card, whatever the table holds.
    import sqlite3
    with sqlite3.connect(app_module.store.DB_PATH) as conn:
        conn.execute("UPDATE sessions SET demo_started_at=? WHERE id=?",
                     (store_module.iso(store_module.now() - timedelta(
                         seconds=app_module.DEMO_SECONDS + app_module.CHAT_DEMO_GRACE + 1)),
                      session_id))
    locked = ask(client, session_id, "Will my son pass the exam?")
    assert locked.status_code == 403
    assert locked.json()["locked"] is True
    assert len(calls) == 1


# ---------------------------------------------------------------------------
# The voice room, whole and streamed
# ---------------------------------------------------------------------------

def test_the_voice_room_repeats_the_answer_it_gave(
        client, app_module, monkeypatch, birth_payload):
    calls = counting_model(monkeypatch, app_module,
                           texts=("당신의 경금은 불이 감싸고 있습니다. 합격합니다.",))
    session_id, _, _ = open_voice_room(client, app_module, monkeypatch, birth_payload)

    first = client.post("/api/consult/voice-turn",
                        json={"session_id": session_id, "mode": "answer",
                              "message": "아들이 대학에 합격할까요?"})
    assert first.status_code == 200, first.text
    second = client.post("/api/consult/voice-turn",
                         json={"session_id": session_id, "mode": "answer",
                               "message": "아들이 대학에 합격할까요?"})
    assert second.status_code == 200, second.text
    assert second.json()["reply"] == first.json()["reply"]
    assert second.json()["cached"] is True
    assert len(calls) == 1
    saved = app_module.store.get(session_id)["transcript"]
    assert [turn["text"] for turn in saved if turn["role"] == "master"] == [first.json()["reply"]] * 2


def test_the_streamed_room_speaks_the_same_sentences_again(
        client, app_module, monkeypatch, birth_payload):
    reply = ("당신의 경금은 불이 감싸고 있습니다. 합격의 달은 유월입니다. "
             "그 달에 한 번만 움직이세요.")
    calls: list = []

    async def stream(instructions, messages, *, model=None, max_tokens=None,
                     temperature=0.0, meta=None):
        calls.append(messages)
        if isinstance(meta, dict):
            meta["model"] = "gpt-4.1-2025-04-14"
        for piece in [reply[i:i + 9] for i in range(0, len(reply), 9)]:
            yield piece

    monkeypatch.setattr(app_module.realtime, "chat_reply_stream", stream)
    session_id, _, _ = open_voice_room(client, app_module, monkeypatch, birth_payload)

    def streaming_turn():
        response = client.post("/api/consult/voice-turn-stream",
                               json={"session_id": session_id, "mode": "answer",
                                     "message": "아들이 대학에 합격할까요?"})
        assert response.status_code == 200, response.text
        return sse_events(response.text)

    first = streaming_turn()
    second = streaming_turn()
    first_sentences = [data["text"] for name, data in first if name == "sentence"]
    second_sentences = [data["text"] for name, data in second if name == "sentence"]
    assert first_sentences == second_sentences
    assert first[-1][0] == "done" and second[-1][0] == "done"
    assert second[-1][1]["cached"] is True
    assert second[-1][1]["reply"] == first[-1][1]["reply"]
    assert len(calls) == 1


# ---------------------------------------------------------------------------
# The table itself
# ---------------------------------------------------------------------------

def test_the_table_is_an_lru_of_answers():
    chatcache.clear()
    keys = [f"k{index}" for index in range(3)]
    for key in keys:
        chatcache.put(key, f"answer {key}", "gpt-4.1")
    assert chatcache.get(keys[0])["text"] == "answer k0"

    old_max = chatcache.CHAT_CACHE_MAX
    try:
        chatcache.CHAT_CACHE_MAX = 2
        chatcache.put("k3", "answer k3", "gpt-4.1")
        # k0 was just read, so k1 is the oldest and leaves.
        assert chatcache.stats()["entries"] == 2
        assert chatcache.get("k3")["text"] == "answer k3"
    finally:
        chatcache.CHAT_CACHE_MAX = old_max
        chatcache.clear()


def test_a_question_normalizes_to_one_key():
    base = dict(chart={"input": {"year": 1990, "month": 5, "day": 5}, "four_pillars": "庚午 庚辰 庚午 癸未"},
                kind="paid", reader_id="haneul")
    first = chatcache.key(question="Will my son pass the exam?", **base)
    assert first == chatcache.key(question="  will my son pass the exam  ", **base)
    assert first == chatcache.key(question="Will my son pass the exam", **base)
    assert first != chatcache.key(question="Will my son pass the exam?", **dict(base, kind="demo"))
    assert first != chatcache.key(question="Will my daughter pass the exam?", **base)
    assert chatcache.key(question="   ", **base) is None
