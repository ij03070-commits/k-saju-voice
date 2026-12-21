"""The free room's first screen: one column, and one line that proves the chart.

The owner's brief (2026-12-15): on a 390px phone the free room opened with a
band of empty space between the four pillars and the greeting, the greeting
typed itself out one letter at a time, and nothing in it said what the chart
had already read. A visitor waited in front of a half-written hello and left —
``demo_starts 26 → room_views 15 → chat_messages 3``.

So the first screen holds the four pillars, then the greeting whole and already
personal (the element that fills the chart, the one it lacks, and the way 2027
meets the Day branch), then the three one-tap questions and the type box, with
no dead space between them. Everything the greeting says is calculated: the
same bytes come back for the same birth date, and nothing about a month or a
date is opened before the five minutes are paid for.
"""

from __future__ import annotations

from datetime import timedelta
from uuid import uuid4

import prompts
import saju

SAMPLE = {"calendar": "solar", "year": 1990, "month": 5, "day": 5,
          "time_known": True, "hour": 14, "minute": 30, "gender": "female",
          "tz_offset": 9, "concern": "new_year"}
OTHER = dict(SAMPLE, year=1973, month=3, day=15, hour=6, minute=0, gender="male")


def chart_of(payload: dict) -> dict:
    return saju.build_chart(saju.BirthInput.from_dict(dict(payload)))


def demo_token(app_module) -> str:
    session = app_module.store.create_session(kind="demo", ttl=timedelta(days=1))
    return session["token"]


def paid_token(app_module) -> str:
    session = app_module.store.create_session(kind="paid", email="first-screen@example.com",
                                              order_id=f"sale_first_screen_{uuid4().hex[:8]}")
    return session["token"]


# ---------------------------------------------------------------------------
# 1. The line inside the greeting
# ---------------------------------------------------------------------------

def test_the_free_greeting_carries_one_calculated_line_of_this_chart():
    chart = chart_of(SAMPLE)
    opening = prompts.build_chat_opening(chart, hook=True)

    # The greeting is still a greeting, and it hands the floor to the questions
    # that are already on screen under it.
    assert opening.startswith("Hi, I'm Haneul, your AI K-Saju reader")
    assert chart["plain"]["day"]["short"] in opening
    assert opening.endswith("Pick one below — or type your own question.")

    # The hook is the chart's own arithmetic, said to the visitor's face before
    # a question is typed: the chart's element figure fused into the day line, the
    # past turning-point cue, then the 2027 fork — the month that asks the most of
    # them and the month that opens a door, each with the day it starts.
    assert prompts.element_figure(chart) in opening
    assert "of your chart is" in opening
    gate = prompts.past_gate_line(chart)
    assert gate and gate in opening and "sharpest turn so far" in opening
    hook = prompts.demo_hook(chart)
    assert "2027" in opening
    for month in (hook["caution"], hook["opening"]):
        assert f"the {month['animal']} month (from {prompts.human_date(month['starts'])})" in opening
    assert "asks the most of you" in opening and "opens a door" in opening

    # A free visitor's first line stays plain English: no hanja at all.
    for hanja in ("庚", "丁", "午", "未", "六合"):
        assert hanja not in opening

    # The same date always draws the same words.
    assert opening == prompts.build_chat_opening(chart_of(SAMPLE), hook=True)


def test_the_hook_is_read_off_the_chart_and_not_written_once_for_everyone():
    first = prompts.build_chat_opening(chart_of(SAMPLE), hook=True)
    second = prompts.build_chat_opening(chart_of(OTHER), hook=True)
    assert first != second
    assert prompts.chat_hook_line(chart_of(SAMPLE)) == prompts.chat_hook_line(chart_of(SAMPLE))
    # No chart, no invention.
    assert prompts.chat_hook_line(None) == ""


def test_the_paid_room_keeps_the_opening_it_had():
    chart = chart_of(SAMPLE)
    paid = prompts.build_chat_opening(chart)
    assert paid == (f"Hi, I'm Haneul, your AI K-Saju reader — I have your chart open, and your "
                    f"day reads like {chart['plain']['day']['short']}. "
                    "What would you like to look at first?")
    assert "You were born" not in paid
    assert "sharpest turn" not in paid


def test_the_free_start_carries_the_hook_and_the_paid_start_does_not(client, app_module,
                                                                    monkeypatch, birth_payload):
    monkeypatch.setattr(app_module.realtime, "configured", lambda: True)
    demo = client.post("/api/consult/start",
                       json={"token": demo_token(app_module), "name": "Mina",
                             "email": "hook@example.com", "entry_mode": "chat",
                             "birth": birth_payload})
    assert demo.status_code == 200
    opening = demo.json()["chat_opening"]
    assert "of your chart is" in opening and "2027" in opening
    assert "sharpest turn so far" in opening
    assert "asks the most of you" in opening and "opens a door" in opening
    assert opening.endswith("Pick one below — or type your own question.")

    paid = client.post("/api/consult/start",
                       json={"token": paid_token(app_module), "name": "Mina",
                             "email": "hook@example.com", "entry_mode": "chat",
                             "birth": birth_payload})
    assert paid.status_code == 200
    assert "You were born" not in paid.json()["chat_opening"]
    assert "sharpest turn" not in paid.json()["chat_opening"]
    assert paid.json()["ask_chips"] == []


# ---------------------------------------------------------------------------
# 2. The first screen: no dead space, and the greeting already there
# ---------------------------------------------------------------------------

def test_the_free_room_says_which_kind_of_room_it_is(client, app_module):
    free = client.get(f"/start?token={demo_token(app_module)}").text
    assert 'class="room room-demo"' in free
    paid = client.get(f"/start?token={paid_token(app_module)}").text
    assert 'class="room"' in paid and "room-demo" not in paid


def test_the_free_room_does_not_float_the_greeting_down_the_screen(client):
    css = client.get("/static/styles.css").text
    # The chat is as tall as what it holds, so the four pillars, the greeting and
    # the questions follow each other instead of a band of paper between them.
    assert "body.room-demo .chat { flex: 0 1 auto; }" in css
    assert "body.room-demo .chat::before { display: none; }" in css
    # The paid and the voice rooms keep the conversation sitting above the input.
    assert ".chat::before { content: \"\"; display: block; margin-top: auto; }" in css


def test_the_greeting_is_on_screen_whole_when_the_room_opens(client):
    js = client.get("/static/consult.js").text
    assert "function showOpening(" in js
    # Placed, not typed: the 50 ms tick is for answers only.
    room = js[js.index("function openChatOnly("):]
    room = room[:room.index("/* ---------- the free preview's clock")]
    assert "showOpening(line)" in room
    assert "pushLiveMaster(line)" not in room
    assert "endLiveMaster(line)" not in room
    # A hello is not a line to pass on, so it draws no Share row.
    opening = js[js.index("function showOpening("):]
    opening = opening[:opening.index("function openChatOnly(")]
    assert "shareRow" not in opening
    # It is still a turn, so the chart's own history and the report keep it.
    assert 'state.turns.push({ role: "master", text: clean, at: sayTime() })' in opening


def test_the_free_room_says_its_one_sentence_once(client):
    js = client.get("/static/consult.js").text
    # "Type it and press Enter, no mic" is on the screen under the reader's name;
    # the type box does not repeat it on the same 390px screen.
    assert 'state.kind === "demo" && state.typingHint === TYPING_HINTS.demo' in js
    css = client.get("/static/styles.css").text
    assert ".ask-chips[hidden] { display: none !important; }" in css
