"""The free typed preview: one question, no microphone, then the paid card.

The free preview used to be a spoken minute. It is now a chat room of its own:
`/demo` opens it from the free chart, one typed question is answered from the
whole chart — the 2027 year pillar and the month windows included — and the
answer ends by naming a 2027 variable it did not open. The room then locks the
type box and puts the $4.99 card under the answer.

These tests hold the wire end to end: the door and its counters, the room's own
markup, what the server allows a demo session to spend, and the prompt that has
to prove the chart in one answer.
"""

from __future__ import annotations

import pathlib
import sqlite3
from datetime import timedelta

import pytest

import prompts
import saju

HUMAN = {"user-agent": ("Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 "
                        "(KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36")}
GUMROAD = "https://kfortune.gumroad.com/l/ksaju"


def counters(app_module) -> dict[tuple[str, str], int]:
    with sqlite3.connect(app_module.store.DB_PATH) as conn:
        rows = conn.execute("SELECT name, path, count FROM events").fetchall()
    return {(row[0], row[1]): row[2] for row in rows}


def demo_token(client) -> str:
    response = client.get("/demo?mode=chat&dob=1990-05-14", follow_redirects=False)
    assert response.status_code == 303
    return response.headers["location"].split("token=")[1].split("&")[0]


def chart_of(payload: dict, concern: str = "love") -> dict:
    return saju.build_chart(saju.BirthInput.from_dict(dict(payload, concern=concern)))


def fake_chat(monkeypatch, app_module, box: dict):
    async def reply(instructions, messages, *, model=None, max_tokens=None, temperature=0.85):
        box["calls"] = box.get("calls", 0) + 1
        box["instructions"] = instructions
        return {"text": "Your 庚 metal moves in July. What the 丁 officer does then is the rest.",
                "model": "gpt-4o", "usage": {"total_tokens": 900}}
    monkeypatch.setattr(app_module.realtime, "chat_reply", reply)


@pytest.fixture()
def checkout(monkeypatch, app_module):
    monkeypatch.setattr(app_module, "GUMROAD_CHECKOUT_URL", GUMROAD)
    monkeypatch.setattr(app_module, "PAYMENT_PROVIDER", "gumroad")
    return GUMROAD


# ---------------------------------------------------------------------------
# The door, and the landing page's quieter button
# ---------------------------------------------------------------------------

def test_the_landing_chart_offers_the_typed_question_under_the_gold_button(client):
    """One quiet door beside the paid one — a link, not a second gold button."""
    body = client.get("/").text
    gold = body.index("Sit with me for five minutes")
    chat = body.index("Start My 60-Second Free Chat (Text · No Mic)")
    assert gold < chat                                     # the paid set keeps the eye
    assert body.count('data-demo-door') == 1                # exactly one free door
    assert 'id="chartChatCta" href="#chart" data-demo-door' in body
    assert 'data-track="demo-chat"' in body
    # It says what it is: typed, one question, no microphone.
    flat = " ".join(body.split())
    assert "Type it, don’t say it. 60 seconds" in flat
    for banned in ("free minute", "1-minute", "Start my free minute"):
        assert banned not in body, banned


def test_the_demo_door_issues_a_chat_session_and_counts_it(client, app_module):
    response = client.get("/demo?mode=chat&dob=1990-05-14", headers=HUMAN, follow_redirects=False)
    assert response.status_code == 303
    assert "mode=chat" in response.headers["location"]
    found = counters(app_module)
    assert found[("demo_start", "/demo-room")] == 1
    assert app_module.store.demo_hits_today("0.0.0.0")[0] == 1


def test_the_demo_chat_click_is_on_the_funnel(client, app_module):
    response = client.post("/api/track", json={"event": "demo_chat_click"}, headers=HUMAN)
    assert response.status_code == 204
    assert counters(app_module)[("demo_chat_click", "/")] == 1


def test_the_first_screen_opens_the_free_question_with_the_whole_intake(client):
    """The form above the chart is the whole intake, and its button is the room.

    Date, born hour, solar or lunar, gender, birth city, focus and a partner are
    all still asked there; pressing the button carries them into the typed preview
    instead of drawing a static chart first.
    """
    body = client.get("/").text
    start = body.index('id="chartForm"')
    form = body[start:body.index("</form>", start)]
    for field in ('id="birthDate"', 'id="birthTime"', 'id="timeKnown"',
                  'data-calendar="lunar"', 'data-gender="female"', 'id="birthPlace"',
                  'id="partnerDate"', 'id="partnerPlace"', 'data-concern="love"'):
        assert field in form, field
    assert "See My Free 2027 Chart →" in form

    js = client.get("/static/landing.js").text
    assert 'params.set("mode", "chat")' in js
    for key in ('"dob"', '"calendar"', '"birth_time"', '"gender"', '"concern"', '"place"',
                '"partner_dob"', '"partner_calendar"', '"partner_birth_time"',
                '"partner_gender"', '"partner_place"'):
        assert f"params.set({key}" in js, key
    assert "return `/demo?${params.toString()}`" in js
    # The press is counted once, with the event the server already knows.
    assert "demo_chat_click" in js and "/api/track" in js

    # The submit draws the visitor's own chart on the page (free, /api/chart-preview)
    # instead of jumping into the 60-second countdown; the free chat is the next tap.
    submit = js[js.index("function submit(event)"):]
    submit = submit[:submit.index("\n  function ", 10)]
    assert "showOwnChart(birth, partner, msg" in submit
    assert "window.location.href" not in submit
    assert "function showOwnChart(" in js and "/api/chart-preview" in js
    assert "window.location.href = freeChatHref(birth, partner || null)" in js


def test_the_reader_cards_open_the_free_chat_with_that_reader(client):
    """Ten faces, ten doors: each card's first button is the free typed question."""
    body = client.get("/").text
    assert body.count("Chat 60s Free →") >= 10
    assert body.count("Chat free for 60 seconds with ") >= 10
    assert "Read my free chart" not in body
    assert "Free chart →" not in body
    js = client.get("/static/landing.js").text
    assert 'closest(".roll-chart, .entry-chart")' in js
    assert "selectReader(card, true)" in js
    # With a date already on the first screen, the card goes straight into the room.
    assert "function openRoomFrom(birth, partner)" in js
    assert "openRoomFrom(birth, pairDob && dateParts(pairDob)" in js


def test_no_one_minute_copy_survives_on_any_page(client):
    """The free thing is one typed question, in every place it is named."""
    for path in ("/", "/privacy", "/demo?mode=chat", "/bazi-compatibility"):
        body = client.get(path).text
        for banned in ("1-minute", "1 minute free", "one free minute", "free minute",
                       "Free chart first", "free chart first", "Get my free chart"):
            assert banned not in body, (path, banned)
    limited = (pathlib.Path(__file__).resolve().parents[1] / "templates"
               / "demo_limited.html").read_text(encoding="utf-8")
    assert "1-minute" not in limited


def test_the_topic_tapped_on_the_first_screen_reaches_the_free_minute(client):
    """The topic and gender answered up top are what the free minute opens on.

    The hook hands them to the chart form's own chips before its submit builds
    the link; the date typed up top is mirrored into the chart form so the
    phone bar's Free 60s opens the same chart instead of an empty form.
    """
    js = client.get("/static/landing.js").text
    hook = js[js.index("function setupHook"):]
    assert 'chip.setAttribute("aria-pressed", String(chip.dataset.concern === concern))' in hook
    assert "mirrorDateToChart(iso)" in hook
    assert "function mirrorDateToChart(iso)" in js
    assert 'const barFree = $("#mbFree");' in js
    assert "function openFreeFromPage(event)" in js
    body = client.get("/").text
    assert '<a class="btn btn-ghost btn-sm" href="#chart" id="mbFree">Free 60s</a>' in body
    # The optional answers (birth time, gender, topic) are folded under the button.
    fold = body.index('<details class="hook-more">')
    assert body.index('id="hookCta"') < fold
    inside = body[fold:body.index("</details>", fold)]
    for marker in ('id="hookBirthTime"', 'data-gender="female"', 'data-concern="love"'):
        assert marker in inside, marker


def test_the_quiet_door_without_a_date_does_not_spend_the_free_preview(client):
    """A visitor with no date yet is sent to the one field, not to /demo.

    Opening /demo without a date would spend one of the two free previews a
    network gets each day on an intake form with nothing filled in.
    """
    script = client.get("/static/landing.js").text
    carry = script[script.index("function setupDemoBirthCarry"):]
    carry = carry[:carry.index("\n  function ", 10)]
    assert "if (!date)" in carry
    assert "event.preventDefault();" in carry
    # The date prompt is one shared helper now, so the door answers a tap with
    # visible ink, a marked field and the field in view.
    assert 'askForDate("Pick your birth date to open your free 60-second chat.");' in carry
    # The date prompt is now the one-tap date sheet: three selects, no error line.
    ask = script[script.index("function askForDateAt("):]
    assert "dateSheet.open({" in ask
    assert 'msg.className = "form-msg";' in ask
    assert 'mode: "chart"' in ask
    assert "form.requestSubmit()" in ask
    # It picks the field on screen: the first screen's, else the chart form's.
    assert "const chartFirst = chart && onScreen(chart) && !onScreen(hook);" in script
    assert "distance(hook) <= distance(chart)" in script
    assert 'const msg = hookCloser ? $("#hookMsg") : $("#chartMsg");' in script
    assert 'mode: "chat"' in script
    # The sheet itself is built once (year / month / day selects) and never
    # ships a /demo link.
    sheet = script[script.index("const dateSheet = (() => {"):]
    for token in ('root.id = "ksDateSheet"', 'id="ksSheetYear"', 'id="ksSheetMonth"',
                  'id="ksSheetDay"', 'id="ksSheetGo"', "syncDays", "confirmSheet"):
        assert token in sheet, token
    # The calculator lower down is a date source too, not only the first field.
    birth = script[script.index("function carriedBirth()"):]
    birth = birth[:birth.index("\n  function ", 10)]
    assert 'const calc = $("#birthDate");' in birth


def test_the_link_carries_the_birth_city_and_the_room_shows_it(client):
    """The city typed on the first screen travels, and is visible in the room."""
    response = client.get("/demo?dob=1990-05-05&place=Seoul&birth_time=15:20",
                          follow_redirects=False)
    location = response.headers["location"]
    assert "place=Seoul" in location
    assert "birth_time=15%3A20" in location
    page = client.get(f"/start?{location.split('/start?', 1)[1]}")
    assert page.status_code == 200
    assert 'id="birthPlace"' in page.text and 'id="birthCities"' in page.text
    assert '"place": "Seoul"' in page.text          # the room opens with it filled
    # A city the engine's table does not know is not carried at all.
    unknown = client.get("/demo?dob=1990-05-05&place=Atlantis", follow_redirects=False)
    assert "place=" not in unknown.headers["location"]


def test_the_carried_city_draws_the_chart_the_free_screen_would(client, app_module,
                                                               monkeypatch, birth_payload):
    """A birth city moves the clock to the sun's time — the room draws that chart."""
    monkeypatch.setattr(app_module.realtime, "configured", lambda: True)
    token = demo_token(client)
    birth = dict(birth_payload, hour=15, minute=20, birth_place="Seoul")
    started = client.post("/api/consult/start", json={"token": token, "birth": birth})
    assert started.status_code == 200
    # 15:20 clock time is the 申 hour; the sun's time in Seoul puts it in 未.
    assert started.json()["chart"]["four_pillars"] == "庚午 庚辰 庚午 癸未"
    plain = dict(birth_payload, hour=15, minute=20)
    token = demo_token(client)
    without = client.post("/api/consult/start", json={"token": token, "birth": plain}).json()
    assert without["chart"]["four_pillars"] == "庚午 庚辰 庚午 甲申"


# ---------------------------------------------------------------------------
# The room: typed, one question, no voice anywhere
# ---------------------------------------------------------------------------

def test_the_free_room_is_typed_and_says_so(client, checkout):
    token = demo_token(client)
    body = client.get(f"/start?token={token}").text

    # What kind of room it is, and how much of it is left.
    assert "Free chat preview · 60 seconds · Text only · No mic" in body
    assert "Your free 60-second chat with" in body
    assert "60-second free chat · the clock starts with your first question" in body
    assert "Start my 60-second free chat — text, no mic" in body

    # No microphone, no voice tab, no microphone advice, no voice alternative.
    assert 'class="mode-switch"' not in body
    assert "For the clearest voice reading" not in body
    assert 'id="startAlt"' not in body
    assert "Start 1-Min Free" not in body
    assert "Headphones make the reading clearer" not in body
    assert 'id="typeBox"' in body and 'id="typeInput"' in body


def test_the_room_reopens_on_the_same_clock_then_locks_once_the_minute_is_spent(
        client, app_module, monkeypatch, birth_payload):
    """A reload inside the minute costs the visitor nothing; past it, the room is the card."""
    import sqlite3
    from datetime import timedelta

    import store as store_module

    monkeypatch.setattr(app_module.realtime, "configured", lambda: True)
    fake_chat(monkeypatch, app_module, {})
    token = demo_token(client)
    started = client.post("/api/consult/start",
                          json={"token": token, "birth": birth_payload}).json()
    answered = client.post("/api/consult/chat",
                           json={"session_id": started["session_id"],
                                 "message": "Will I move?"})
    assert answered.status_code == 200

    # Inside the minute the thread comes back on the server's own count.
    page = client.get(f"/start?token={token}").text
    assert 'mode: "demo_resume"' in page
    assert "Will I move?" in page
    assert 'secondsLeft: ' in page

    # Past the minute the same link is the paid card, with the question kept.
    with sqlite3.connect(app_module.store.DB_PATH) as conn:
        conn.execute("UPDATE sessions SET demo_started_at=? WHERE id=?",
                     (store_module.iso(store_module.now() - timedelta(
                         seconds=app_module.DEMO_SECONDS + app_module.CHAT_DEMO_GRACE + 1)),
                      started["session_id"]))
    spent = client.get(f"/start?token={token}").text
    assert 'mode: "demo_done"' in spent
    assert "Will I move?" in spent
    assert "Your 60 seconds of free chat are done" in spent
    assert 'id="demoChatCard"' in spent
    assert "Unlock Full Saju Reading" in spent


def test_the_paid_card_waits_hidden_with_the_one_press_checkout(client, checkout):
    token = demo_token(client)
    body = client.get(f"/start?token={token}").text
    card = body[body.index('id="demoChatCard"'):]
    card = card[:card.index("</div>\n      </div>") if "</div>\n      </div>" in card else 4000]
    flat = " ".join(card.split())
    assert "Unlock Full Saju Reading · $4.99" in flat
    assert "5-minute live chat or voice" in flat
    assert "Full 2027 report" in flat
    assert "Custom 2027 talisman" in flat and "부적" not in flat
    # One tap to the card form, and the press is counted.
    assert f'href="{GUMROAD}?wanted=true"' in card
    assert 'data-track="checkout"' in card
    assert "no subscription" in flat and "7-day money-back guarantee" in flat


def test_the_room_locks_the_box_and_opens_the_card_after_the_answer(client):
    js = client.get("/static/consult.js").text
    assert "function lockDemoChat()" in js
    assert "state.demoLocked = true" in js
    assert "input.disabled = true" in js                     # the box is shut, not hidden
    assert 'input.placeholder = "Your free 60 seconds are used' in js
    assert 'state.afterTurn = lockDemoChat' in js            # after the answer, not over it
    assert 'card.scrollIntoView' in js
    assert "state.demoLocked) return" in js                  # nothing is answered once locked
    # The minute is the meter: a clock that starts on the first question, and no
    # question count anywhere in the room.
    assert "function startDemoClock(" in js and "demoClockRunning()" in js
    assert "function demoTimeUp(" in js
    assert "questionsLeft" not in js and "freeQuestions" not in js


def test_the_health_page_reports_the_typed_preview(client):
    demo = client.get("/health").json()["demo"]
    assert demo["mode"] == "chat"
    assert demo["voice"] is False
    assert demo["chat_seconds"] == 60
    assert demo["unlimited_questions_within_the_minute"] is True


# ---------------------------------------------------------------------------
# What the server allows a demo session to spend
# ---------------------------------------------------------------------------

def test_questions_inside_the_minute_are_answered_and_only_the_card_after_it(
        client, app_module, monkeypatch, birth_payload):
    """Sixty seconds of chat: no question count inside, the card once it is spent."""
    box: dict = {}
    monkeypatch.setattr(app_module.realtime, "configured", lambda: True)
    fake_chat(monkeypatch, app_module, box)
    token = demo_token(client)
    started = client.post("/api/consult/start",
                          json={"token": token, "birth": birth_payload}).json()
    turns: list = []
    for asked in ("When does my money move?", "And love?", "What about work?"):
        turns.append({"role": "seeker", "text": asked})
        answer = client.post("/api/consult/chat",
                             json={"session_id": started["session_id"],
                                   "message": asked, "turns": turns})
        assert answer.status_code == 200, asked
        assert answer.json()["locked"] is False
        turns.append({"role": "master", "text": answer.json()["reply"]})
    assert box["calls"] == 3                       # one model call a question, no more

    # The minute spent: the same questions now get the card, and cost nothing.
    # (The stamp is written once by the first question, so the clock is moved
    # back on the row itself — the same thing the passing of time does.)
    import store as store_module
    with sqlite3.connect(app_module.store.DB_PATH) as conn:
        conn.execute("UPDATE sessions SET demo_started_at=? WHERE id=?",
                     (store_module.iso(store_module.now() - timedelta(
                         seconds=app_module.DEMO_SECONDS + app_module.CHAT_DEMO_GRACE + 1)),
                      started["session_id"]))
    refused = client.post("/api/consult/chat",
                          json={"session_id": started["session_id"],
                                "message": "And health?"})
    assert refused.status_code == 403
    assert refused.json()["locked"] is True and refused.json()["seconds_left"] == 0
    assert box["calls"] == 3


def test_the_free_room_refuses_voice_and_speech(client, app_module, monkeypatch, birth_payload):
    monkeypatch.setattr(app_module.realtime, "configured", lambda: True)
    box: dict = {}
    fake_chat(monkeypatch, app_module, box)
    token = demo_token(client)
    started = client.post("/api/consult/start",
                          json={"token": token, "birth": birth_payload}).json()
    assert started["client_secret"] == ""
    for path in ("/api/consult/voice-turn", "/api/consult/speak"):
        refused = client.post(path, json={"session_id": started["session_id"],
                                          "message": "speak to me"})
        assert refused.status_code == 403, path
    assert box == {}                               # nothing was spent by the attempts


# ---------------------------------------------------------------------------
# The one answer's prompt: the chart's letters, then one open variable
# ---------------------------------------------------------------------------

def test_the_preview_prompt_proves_the_chart_in_one_answer(birth_payload):
    chart = chart_of(birth_payload)
    text = prompts.build_demo_chat_instructions(chart)
    dm = chart["day_master"]

    # 1. The answer is the only one, and it starts with the verdict.
    assert "FREE 60-SECOND CHAT" in text
    assert "The verdict, in the first sentence" in text
    # The minute, not a question count, is the meter: the note may not tell the
    # reader the room closes after this answer.
    assert "Never ask them a question of your own" in text
    assert "the room closes after this answer" not in text
    # 2. The real letters: the day master by name, in this chart's own words.
    assert dm["hanja"] in text and dm["roman"] in text
    assert "THE SEEKER'S CHART" in text
    assert "THE 2027 YEAR PILLAR" in text and "丁未" in text
    # 3. What it leaves open is decided from the question, not assumed to be
    # 2027: the decision rides in as the LAST BEAT block the note points at.
    assert "One variable left open, in the last sentence" in text
    assert "LAST BEAT" in text
    assert "THE 2027 MONTH WINDOWS" in text
    notes = saju.pattern_notes(chart)
    month = notes.get("pacing") or notes.get("opening")
    assert month is not None
    # 4. No fear, no promise, no preview-speak: the bans are stated in the note.
    note = text[text.index("# THIS IS THE FREE 60-SECOND CHAT"):].lower()
    assert "never an amount" in note and "never fear" in note
    assert "never call it a preview, a teaser or a sample" in note
    assert "never invent a month, a date, an event" in note
    # 5. Short enough for a text model to hold with the chart in it — the cap
    # moved by the ten years behind (2026-12-15), which the free answer may use
    # once when the visitor asks about a past year, and again that day by the
    # topic focus: the marks the question itself points at (the spouse palace for
    # a love question, 재성·식상 for money) that now ride in front of the note.
    # It moved once more the same day for the two beats the owner asked for
    # ("내용이 돈낼만큼 좋아야해", "소름": the blind spot and the calculated past
    # year), which are instructions rather than chart, so 24,000 stood where
    # 21,500 did.
    #
    # The free answer is its own short shape again (2026-12-16: 70 to 100 words),
    # so the long reading's notes are not in it and the prompt is smaller.
    assert "180 to 350 English words" not in text
    assert "70 to 100 English words" in text
    assert len(text) < 33000
    answered = prompts.build_demo_chat_instructions(
        chart, question="Will I get the job in 2027, and why was 2022 so hard?")
    assert len(answered) < 36500


# ---------------------------------------------------------------------------
# The answer's density: a blind spot, then the open 2027 month — no past year
# ---------------------------------------------------------------------------

def test_the_free_answer_asks_for_the_blind_spot_and_closes_on_the_open_month(birth_payload):
    """The owner's notes: a correct answer was not a stopping one, and the minute
    must hold two or three of them (2026-12-16: 70 to 100 words).

    A visitor who reaches checkout and does not pay has usually read a verdict
    they could have guessed, so the free answer keeps the blind spot — the inner
    contradiction they never say out loud — inside its three beats: the verdict
    in the first sentence, the evidence in one or two sentences, and the one
    open variable in the last sentence.
    """
    chart = chart_of(birth_payload)
    text = prompts.build_demo_chat_instructions(chart)
    note = text[text.index("# THIS IS THE FREE 60-SECOND CHAT"):]
    flat_note = " ".join(note.split())
    # The free room's own short shape: three beats, 70 to 100 words, no long count
    # stacked under it.
    assert "70 to 100 English words in all" in flat_note
    assert "Never more than 100 English words" in flat_note
    assert "150 to 210" not in note
    assert "180 to 350 English words" not in text
    assert "THE SHAPE OF THIS FREE ANSWER IS THE LONG ONE" not in text
    assert "THIS IS THE LONG READING" not in text
    # A follow-up inside the minute is shorter still.
    follow = prompts.DEMO_CHAT_FOLLOWUP_NOTE
    assert "45 to 70 English words" in " ".join(follow.split())
    # Three beats, in order: the verdict, the evidence, the last-sentence variable.
    assert flat_note.index("The verdict, in the first sentence") < \
        flat_note.index("The evidence — one or two sentences") < \
        flat_note.index("One variable left open, in the last sentence")
    # The blind spot is read from marks that are in this chart's block.
    assert "The blind spot" in flat_note
    assert "지장간" in flat_note and "조후" in flat_note
    assert "Never a compliment" in flat_note
    # The mandatory past year is gone, and the rule that replaces it is stated:
    # a question about now or ahead names no past year at all.
    assert "The past year that moved them" not in flat_note
    assert "The years behind stay closed unless the question opens them" in flat_note
    assert "names no past year at all" in flat_note
    assert "Never name a past year nobody asked about" in flat_note
    # Asked for a year, the answer still comes from the calculated block.
    assert "PAST YEARS THAT MOVED THIS CHART" in flat_note
    assert "Sharpest movements, ranked" not in flat_note
    # The fixed year that leaked into every answer is gone from the note.
    assert "2022" not in note
    # The answer still ends on the calculated 2027 window: the block is in the
    # prompt, and the note says the last clause of the answer is that variable.
    assert "THE 2027 MONTH WINDOWS" in text
    assert "The last clause of the answer is the variable" in flat_note


# ---------------------------------------------------------------------------
# The closing clause: the year when they asked about the year, their own subject
# otherwise ("나머지 질문도 꼬리를 물어야지" — 2026-12-15)
# ---------------------------------------------------------------------------

def test_the_engine_decides_whether_the_question_asks_about_time():
    for asked in ("Will I get the job in 2027?", "내년 운세 어때?", "요즘 흐름이 어때",
                  "When will I meet someone?", "what month is good for a move",
                  "what about 2028"):
        assert saju.asks_about_time(asked), asked
    for not_asked in ("Do I have a soulmate coming?", "why do my relationships always end",
                      "Will I be rich?", "Read my personality", "우리 애 성격", ""):
        assert not saju.asks_about_time(not_asked), not_asked


def test_a_timing_question_closes_on_the_calculated_2027_month(birth_payload):
    """Asked about the year, the last clause is the chart's ONE decisive month, with its date.

    2026-12-31: the chat named a different month from the free card (the pacing
    month instead of the card's decisive one). The beat now carries only
    ``saju.decisive_month`` — the same month the card, the paywall and the paid
    prompts read — so the visitor cannot see two different "2027 months".
    """
    chart = chart_of(birth_payload)
    text = prompts.build_demo_chat_instructions(chart, question="When does my money move in 2027?")
    beat = text[text.index("# LAST BEAT"):]
    month = saju.decisive_month(chart, 2027)
    notes = saju.pattern_notes(chart)
    assert "2027" in beat
    assert month["hanja"] in beat                        # the one decisive month
    assert prompts.human_date(month["starts"]) in beat
    assert "ONE decisive 2027 month" in beat
    # The other window (when it is a different month) is never offered as a choice.
    other = notes["pacing"] if month is notes["opening"] else notes["opening"]
    if other and other["hanja"] != month["hanja"]:
        assert other["hanja"] not in beat
    assert "no year at all" not in beat


def test_a_question_about_love_closes_on_its_own_mark_and_never_on_2027(birth_payload):
    """The complaint that started this: a love question was sold next year."""
    chart = chart_of(birth_payload)
    text = prompts.build_demo_chat_instructions(chart, question="Do I have a soulmate coming?")
    beat = text[text.index("# LAST BEAT"):]
    assert "no 2027 month and no 2027 timing" in beat
    assert beat.count("2027") == 2                        # only the ban, no month offered
    assert saju.pattern_notes(chart)["pacing"]["hanja"] not in beat
    assert prompts.human_date(saju.pattern_notes(chart)["pacing"]["starts"]) not in beat
    # The mark it does close on is this chart's own letters, not a made-up hook.
    assert chart["pillars"]["day"]["branch"] in beat
    assert str(saju.god_counts(chart)["by_group"]["관성"]) in beat
    assert "the spouse palace" in beat


def test_the_phrases_visitors_actually_type_land_on_their_subject(birth_payload):
    """"the person I am supposed to be with" is a love question, not a general one."""
    chart = chart_of(birth_payload)
    for question in ("Will I ever find the person I am supposed to be with?",
                     "I want to settle down, and I am scared it will not last",
                     "Do I have a soulmate coming?"):
        beat = saju.open_variable(chart, question)
        assert beat["kind"] == "topic" and beat["topic"] == "love", question
        assert "spouse" in beat["mark"], question
    # A question with no subject of its own still gets a calculated mark: the
    # decade they are living, which may carry its own years — never a 2027 month.
    general = saju.open_variable(chart, "What do you see for me?")
    assert general["kind"] == "topic" and general["topic"] == "general"
    assert general["mark"] and "2027" not in general["mark"]


def test_every_subject_leaves_a_real_mark_of_its_own(birth_payload):
    """Whatever they ask about, the free answer has a calculated thing left to open."""
    chart = chart_of(birth_payload)
    for topic in saju.OPEN_TOPIC_NAMES:
        beat = saju.open_variable(chart, topic=topic)
        assert beat["kind"] == "topic", topic
        assert beat["mark"], topic
        assert "2027" not in beat["mark"], topic
    # The subjects a visitor actually types land on their own block.
    for question, topic in (("Do I have a soulmate coming?", "love"),
                            ("Will I be rich?", "wealth"),
                            ("will I pass the exam", "study"),
                            ("Am I healthy?", "health"),
                            ("Read my personality", "self"),
                            ("What about my parents", "parents"),
                            ("How about children", "children")):
        beat = saju.open_variable(chart, question)
        assert beat["kind"] == "topic" and beat["topic"] == topic, question
        assert beat["mark"], question


def test_a_chart_without_a_birth_time_still_gets_its_mark(birth_payload):
    """No hour pillar is said once, not turned into an invented child star."""
    without_hour = saju.build_chart(saju.BirthInput.from_dict(
        dict(birth_payload, time_known=False)))
    mark = saju.open_variable(without_hour, topic="children")["mark"]
    assert "no hour pillar" in mark and "hour pillar " not in mark.replace("no hour pillar", "")
    assert mark.strip()


def test_the_paid_reading_keeps_the_concrete_scene_rule():
    """Paid turns stay 촌철살인: one scene of the pattern, never an adjective."""
    text = " ".join(prompts.MASTER_INSTRUCTIONS.split())
    assert "one concrete scene of that pattern in a real week" in text
    assert "never an adjective about their character" in text
    assert "the contract that keeps sliding" in text
    # The blind spot the paid reading names is the same one the free answer does.
    assert "the gap between the face they show and the room inside" in text


def test_the_paired_preview_prompt_carries_both_charts(birth_payload):
    mine = chart_of(birth_payload)
    theirs = saju.build_chart(saju.BirthInput.from_dict(
        {"calendar": "solar", "year": 1988, "month": 11, "day": 2,
         "time_known": False, "gender": "male"}))
    text = prompts.build_demo_chat_instructions(mine, partner_chart=theirs)
    assert "THE TWO OF YOU" in text
    assert mine["day_master"]["hanja"] in text and theirs["day_master"]["hanja"] in text
    assert "FREE 60-SECOND CHAT OF A TWO-PERSON READING" in text
    assert "Never take a side" in text


def test_the_paired_preview_closes_on_the_pair_when_the_year_was_not_asked(birth_payload):
    """Same rule for two charts: a question about the pair gets the pair's mark."""
    mine = chart_of(birth_payload)
    theirs = saju.build_chart(saju.BirthInput.from_dict(
        {"calendar": "solar", "year": 1988, "month": 11, "day": 2,
         "time_known": False, "gender": "male"}))
    asked = prompts.build_demo_chat_instructions(mine, partner_chart=theirs,
                                                 question="Are we a good match?")
    beat = asked[asked.index("# LAST BEAT"):]
    assert "no 2027 month and no 2027 timing" in beat
    assert beat.count("2027") == 2
    assert "the pair" in beat or "chart is thin in" in beat
    timed = prompts.build_demo_chat_instructions(mine, partner_chart=theirs,
                                                 question="Will we marry in 2027?")
    timed_beat = timed[timed.index("# LAST BEAT"):]
    assert "2027" in timed_beat and "month (" in timed_beat
    assert "no year at all" not in timed_beat


def test_the_preview_keeps_the_same_legal_line_as_the_paid_reading(birth_payload):
    text = prompts.build_demo_chat_instructions(chart_of(birth_payload))
    assert "not medical" in text.lower() or "never medical" in text.lower() \
        or "AI Cultural" in text or "reflection" in text.lower()
    assert "fear" in text.lower()                  # the ban is stated, not implied
