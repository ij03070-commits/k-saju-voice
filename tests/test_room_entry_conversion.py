"""Room entry → first question → the $4.99 card.

The owner's brief (2026-12-21 19:41): "방진입 무료체험이 결제로 되도록 개선".
The data said the room was reached (room_views) and almost nobody typed a first
question (chat_messages). So the free room's first screen now says, before
anything is typed, the one thing about them a stranger recognises and the 2027
fork their chart turns on; the three one-tap questions are drawn from that same
chart (the pair's own three for a two-person room); the clock gives back the
seconds the reader spent writing; and the paid card says what happens after
checkout so the payment is not a leap of faith.
"""

from __future__ import annotations

from datetime import timedelta
from uuid import uuid4

import prompts
import saju

SAMPLE = {"calendar": "solar", "year": 1990, "month": 5, "day": 5, "time_known": True,
          "hour": 14, "minute": 30, "gender": "female", "tz_offset": 9, "concern": "new_year"}
JUN = {"calendar": "solar", "year": 1988, "month": 11, "day": 2, "time_known": False,
       "gender": "male", "name": "Jun"}


def chart_of(payload: dict, concern: str = "new_year") -> dict:
    return saju.build_chart(saju.BirthInput.from_dict(dict(payload, concern=concern)))


def demo_token(app_module) -> str:
    return app_module.store.create_session(kind="demo", ttl=timedelta(days=1))["token"]


# ---------------------------------------------------------------------------
# 1. The 調候 recognition, in second person
# ---------------------------------------------------------------------------

def test_the_climate_line_is_also_said_to_the_visitor_in_second_person():
    shapes = {
        "cool": {"year": 1975, "month": 1, "day": 5, "time_known": False},
        "dry": {"year": 1991, "month": 7, "day": 22, "time_known": True, "hour": 9, "minute": 0},
        "hot": {"year": 1985, "month": 7, "day": 5, "time_known": True, "hour": 22, "minute": 0},
        "cold": {"year": 1975, "month": 11, "day": 25, "time_known": True, "hour": 22, "minute": 0},
        "temperate": {"year": 1975, "month": 2, "day": 5, "time_known": False},
    }
    for bias, birth in shapes.items():
        payload = {"calendar": "solar", "gender": "female", "tz_offset": 9, "concern": "general", **birth}
        warmth = saju.climate(chart_of(payload))
        assert warmth["bias"] == bias
        assert warmth["you"].startswith("You were born")
        assert "their" not in warmth["you"] and "someone who" not in warmth["you"]
        # The third-person quick hit the model sees is untouched.
        assert warmth["line"].startswith("born ")


# ---------------------------------------------------------------------------
# 2. The 2027 fork before the first question, and the three own questions
# ---------------------------------------------------------------------------

def test_the_fork_names_the_month_that_asks_and_the_month_that_opens_with_dates():
    chart = chart_of(SAMPLE)
    fork = prompts.demo_fork_line(chart)
    hook = prompts.demo_hook(chart)
    assert hook["caution"]["animal"] in fork and hook["opening"]["animal"] in fork
    assert prompts.human_date(hook["caution"]["starts"]) in fork
    assert prompts.human_date(hook["opening"]["starts"]) in fork
    assert "asks the most of you" in fork and "opens a door" in fork
    # Plain English on the free room's first screen.
    for hanja in ("丁", "未", "癸", "卯", "午", "寅"):
        assert hanja not in fork
    # No chart, no invention.
    assert prompts.demo_fork_line(None) == ""


def test_the_three_chips_stay_the_owners_three_when_there_is_no_chart():
    assert prompts.demo_ask_chips() == [
        "When is my 2027 turning-point month?",
        "What does my chart say about love & marriage?",
        "Career or money move in 2027?",
    ]


def test_the_first_chip_names_this_charts_own_fork_month():
    chart = chart_of(SAMPLE)
    hook = prompts.demo_hook(chart)
    chips = prompts.demo_ask_chips(chart, hook=hook)
    assert len(chips) == 3
    caution = hook["caution"]
    assert chips[0] == (f"Why does the {caution['animal']} month (from "
                        f"{prompts.human_date(caution['starts'])}) ask the most of me?")
    assert chips[1] == "What does my chart say about love & marriage?"
    assert chips[2] == "Career or money move in 2027?"
    # The chart decides the first chip: another chart, another month.
    other = chart_of({"calendar": "solar", "year": 1973, "month": 3, "day": 15,
                      "time_known": False, "gender": "male", "tz_offset": 9})
    other_hook = prompts.demo_hook(other)
    assert prompts.demo_ask_chips(other, hook=other_hook)[0] != chips[0] or (
        other_hook["caution"]["hanja"] == caution["hanja"])


def test_the_topic_picked_on_the_first_screen_comes_first():
    chart = chart_of(SAMPLE)
    hook = prompts.demo_hook(chart)
    love = prompts.demo_ask_chips(chart, hook=hook, concern="love")
    assert love[0] == "What does my chart say about love & marriage?"
    work = prompts.demo_ask_chips(chart, hook=hook, concern="career")
    assert work[0] == "Career or money move in 2027?"
    wealth = prompts.demo_ask_chips(chart, hook=hook, concern="wealth")
    assert wealth[0] == "Career or money move in 2027?"
    assert set(love) == set(work) == set(wealth)


def test_the_free_start_reply_carries_the_chips_and_a_free_room_without_chips_stays(client, app_module,
                                                                                     monkeypatch):
    monkeypatch.setattr(app_module.realtime, "configured", lambda: True)
    token = demo_token(app_module)
    payload = dict(SAMPLE, concern="love")
    started = client.post("/api/consult/start", json={
        "token": token, "entry_mode": "chat", "birth": payload}).json()
    chips = started["ask_chips"]
    assert len(chips) == 3
    assert chips[0] == "What does my chart say about love & marriage?"
    hook = started["hook"]
    assert any(hook["caution"]["animal"] in chip for chip in chips)
    # The greeting and the chips agree on the same chart.
    assert hook["caution"]["animal"] in started["chat_opening"]

    # A room that was never told its chart keeps the server-rendered three.
    page = client.get(f"/start?token={demo_token(app_module)}").text
    assert "When is my 2027 turning-point month?" in page


def test_a_couple_room_opens_on_the_pairs_insight_and_the_pairs_own_three(client, app_module,
                                                                          monkeypatch):
    monkeypatch.setattr(app_module.realtime, "configured", lambda: True)
    token = demo_token(app_module)
    partner = {"dob": "1988-11-02", "calendar": "solar", "gender": "male", "name": "Jun"}
    started = client.post("/api/consult/start", json={
        "token": token, "entry_mode": "chat", "birth": SAMPLE, "partner": partner}).json()
    opening = started["chat_opening"]
    assert "both charts" in opening
    assert opening.endswith("Pick one below — or type your own question.")
    hook = started["hook"]
    assert hook["one_line"].strip() and hook["one_line"] in opening
    chips = started["ask_chips"]
    assert len(chips) == 3
    assert chips[0] == "What do the two of us give each other?"
    assert hook["best_month"]["animal"] in chips[1]
    assert hook["hardest_month"]["animal"] in chips[2]
    # The pair's own opening is not the one-person one.
    solo = prompts.build_chat_opening(chart_of(SAMPLE), hook=True)
    assert solo != opening and "both charts" not in solo


def test_the_room_script_puts_the_charts_own_chips_on_the_buttons(client):
    js = client.get("/static/consult.js").text
    assert "paintDemoAskChips(data.ask_chips)" in js
    assert "buttons[index].setAttribute(\"data-ask\", clean)" in js
    assert "buttons[index].textContent = clean" in js
    # The server-rendered three stay as the fallback when a reply has none.
    assert "if (!box || !Array.isArray(chips) || !chips.length) return;" in js


# ---------------------------------------------------------------------------
# 3. The clock gives back the seconds the reader spent writing
# ---------------------------------------------------------------------------

def test_the_free_minute_gives_back_the_wait_for_the_answer(app_module):
    from datetime import datetime, timezone

    now = datetime.now(timezone.utc)
    plain = {"demo_started_at": (now - timedelta(seconds=30)).isoformat()}
    assert app_module.demo_seconds_left(plain) == 30
    assert app_module.demo_chat_over(plain) is False
    given = dict(plain, demo_bonus_sec=6.0)
    assert app_module.demo_seconds_left(given) == 36
    # A wait is never allowed to push the clock above its own length.
    early = {"demo_started_at": (now - timedelta(seconds=2)).isoformat(), "demo_bonus_sec": 20.0}
    assert app_module.demo_seconds_left(early) == 60
    # The wait counts against the closing grace too: 69s after the question with
    # 10s given back is 59s spent, still inside the minute.
    edge = {"demo_started_at": (now - timedelta(seconds=69)).isoformat(), "demo_bonus_sec": 10.0}
    assert app_module.demo_seconds_left(edge) > 0
    assert app_module.demo_chat_over(edge) is False
    spent = {"demo_started_at": (now - timedelta(seconds=80)).isoformat(), "demo_bonus_sec": 10.0}
    assert app_module.demo_chat_over(spent) is True


def test_a_typed_free_answer_adds_its_writing_time_to_the_session(client, app_module,
                                                                  monkeypatch, birth_payload):
    import asyncio

    monkeypatch.setattr(app_module.realtime, "configured", lambda: True)

    async def slow_reply(instructions, messages, *, model=None, max_tokens=None, temperature=0.85):
        await asyncio.sleep(0.06)
        return {"text": "Your month is the Horse month.", "model": "gpt-4.1"}

    monkeypatch.setattr(app_module.realtime, "chat_reply", slow_reply)
    started = client.post("/api/consult/start", json={
        "token": demo_token(app_module), "entry_mode": "chat", "birth": birth_payload}).json()
    turn = client.post("/api/consult/chat", json={
        "session_id": started["session_id"], "message": "When is my 2027 turning-point month?"})
    assert turn.status_code == 200
    session = app_module.store.get(started["session_id"])
    assert float(session.get("demo_bonus_sec") or 0) >= 0.05
    # The wait was given back, so the answer came with the whole minute still on it.
    assert turn.json()["seconds_left"] >= 59
    assert turn.json()["locked"] is False


def test_the_room_script_resyncs_its_clock_to_the_servers_count_after_an_answer(client):
    js = client.get("/static/consult.js").text
    assert "state.demoClockLeft = Math.max(0, Math.floor(data.seconds_left));" in js
    assert "state.demoClockAt = Date.now();" in js
    assert "paintDemoMeter();" in js


def test_the_free_room_brings_the_question_it_just_sent_into_view(client):
    """The free thread grows the page: a tapped question would leave its answer below the fold."""
    js = client.get("/static/consult.js").text
    assert "function bringQuestionIntoView()" in js
    assert 'chat.querySelectorAll(".turn.seeker")' in js
    assert 'if (state.kind !== "demo") return;' in js
    assert "addTurn(\"seeker\", text);\n      bringQuestionIntoView();" in js


def test_the_paid_card_says_how_the_reading_arrives_after_checkout(client, app_module):
    body = client.get(f"/start?token={demo_token(app_module)}").text
    card = body[body.index('id="demoChatCard"'):]
    card = card[:card.index("</div>\n      </div>") if "</div>\n      </div>" in card else 6000]
    flat = " ".join(card.split())
    assert 'id="demoAfterPay"' in card
    assert "confirmation page" in flat and "emailed to you" in flat
    assert "ksajuvoice.com/retrieve" in flat
    assert "local sales tax" in flat and "VAT" in flat
    # The one press is still the card's own buy button.
    assert 'id="demoChatBuy"' in card
    assert "7-day money-back guarantee" in flat and "no subscription" in flat
    # The label style exists for that line.
    css = client.get("/static/styles.css").text
    assert ".demo-card .dc-after" in css
