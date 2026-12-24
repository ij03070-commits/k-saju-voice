"""The voice room's brain: Realtime hears, gpt-4.1 writes, the speech model says it.

The room used to let one low-latency speech model think and speak at once. It
answered in the register of speech — short, flat, and reading the calculated
chart as a list of English labels — and what it said could drift from the
transcript the report is built from. Now the Realtime session is only the ears
(it hears the end of the seeker's turn and transcribes it), gpt-4.1 writes the
answer from the whole chart with the master's rules, and gpt-4o-mini-tts says
that exact text in the reader's own voice.

These tests hold the wire: the session that is opened, the two endpoints, the
prompt that rides to the text model (Korean included, 십이운성 beside every
pillar), the turns written back for the report, the audio that comes out, the
fallback when the text model is down, and the browser that calls all of it.
"""

from __future__ import annotations

import base64
import uuid
from datetime import timedelta

import prompts
import saju


# ---------------------------------------------------------------------------
# 십이운성 — the twelve stages, read from the day master
# ---------------------------------------------------------------------------

def test_the_twelve_stages_follow_the_classical_table():
    """A yang stem runs forward from its 장생, a yin stem backward from its own."""
    known = {
        ("辛", "巳"): "사", ("辛", "子"): "장생", ("辛", "午"): "병", ("辛", "酉"): "건록",
        ("甲", "亥"): "장생", ("甲", "寅"): "건록", ("甲", "子"): "목욕",
        ("庚", "巳"): "장생", ("庚", "酉"): "제왕", ("庚", "戌"): "쇠", ("庚", "丑"): "묘",
        ("乙", "午"): "장생", ("乙", "亥"): "사", ("乙", "卯"): "건록",
        ("丙", "寅"): "장생", ("丁", "酉"): "장생", ("戊", "寅"): "장생",
        ("己", "酉"): "장생", ("己", "卯"): "병",
        ("壬", "申"): "장생", ("癸", "卯"): "장생", ("癸", "酉"): "병",
    }
    for (stem, branch), stage in known.items():
        assert saju.twelve_stage(stem, branch) == stage, (stem, branch)
    # Nothing invented for a value outside the table.
    assert saju.twelve_stage("A", "巳") == ""
    assert saju.twelve_stage("辛", "X") == ""


def test_every_pillar_gets_its_stage_and_the_living_decade_its_own(birth_payload):
    chart = saju.build_chart(saju.BirthInput.from_dict(birth_payload))
    stages = saju.twelve_stages(chart)
    for key in ("year", "month", "day"):
        assert stages.get(key) in saju.TWELVE_STAGES, key
    # The stage beside each pillar is that branch, seen from this day master.
    day_stem = chart["day_master"]["stem"]
    assert stages["year"] == saju.twelve_stage(day_stem, chart["pillars"]["year"]["branch"])
    # The decade they are living in is the one about now, and it is named.
    assert "daewoon" in stages and "daewoon_pillar" in stages
    assert len(stages["daewoon_pillar"]) == 2


def test_the_stage_line_sits_in_the_chart_block_and_stays_short(birth_payload):
    chart = saju.build_chart(saju.BirthInput.from_dict(birth_payload))
    line = saju.stage_line(chart)
    assert line.startswith("12운성 ")
    assert "Year " in line and "Month " in line and "Day " in line
    assert "[" in line and "]" in line
    # The prompt carries the line, and the whole prompt still fits the ceiling.
    text = prompts.build_master_instructions(chart)
    assert line in text
    assert len(text) <= prompts.PROMPT_CHAR_CEILING


def test_a_chart_whose_time_is_unknown_still_shows_three_pillars():
    payload = {"calendar": "solar", "year": 1990, "month": 5, "day": 5, "leap": False,
               "time_known": False, "gender": "female", "tz_offset": 9, "concern": "love"}
    chart = saju.build_chart(saju.BirthInput.from_dict(payload))
    line = saju.stage_line(chart)
    assert "Year " in line and "Month " in line and "Day " in line
    assert "Hour " not in line


# ---------------------------------------------------------------------------
# Korean, with no English word in it
# ---------------------------------------------------------------------------

def test_the_master_is_told_never_to_say_an_english_mark_in_korean(birth_payload):
    chart = saju.build_chart(saju.BirthInput.from_dict(birth_payload))
    for text in (prompts.build_master_instructions(chart),
                 prompts.build_demo_instructions(chart)):
        flat = " ".join(text.split())
        assert "Answering in Korean, not one English word" in flat
        # The examples are the ones that actually leaked into the spoken reads.
        for korean in ("화 1개", "목 2개", "신금(辛)", "일간"):
            assert korean in flat, korean
        assert 'never "Fire 1", "Xin", "Day Master"' in flat


def test_the_prompt_keeps_its_ceiling_and_the_chart_stays_the_largest_block(birth_payload):
    for concern in ("love", "career", "wealth", "health", "new_year", "general"):
        chart = saju.build_chart(saju.BirthInput.from_dict(dict(birth_payload, concern=concern)))
        paid = prompts.build_master_instructions(chart)
        demo = prompts.build_demo_instructions(chart)
        assert len(paid) <= prompts.PROMPT_CHAR_CEILING, (concern, len(paid))
        assert len(demo) <= prompts.PROMPT_CHAR_CEILING, (concern, len(demo))
        # 0.19 since 2026-12-25: the language rule added about 900 characters of
        # rules and the chart block is about 19.5% of the prompt.
        assert len(saju.prompt_context(chart)) > len(paid) * 0.19


# ---------------------------------------------------------------------------
# The session and the two endpoints
# ---------------------------------------------------------------------------

def _token(app_module, kind: str = "paid") -> str:
    if kind == "demo":
        return app_module.store.create_session(kind="demo", ttl=timedelta(days=1))["token"]
    return app_module.store.create_session(
        kind="paid", email="voice@example.com",
        order_id="sale_voice_" + uuid.uuid4().hex[:8])["token"]


def open_voice_room(client, app_module, monkeypatch, birth_payload, kind: str = "paid"):
    seen: dict = {}

    async def fake_secret(instructions, max_seconds=300, voice=None, modalities=None,
                          create_response=True):
        seen.update(instructions=instructions, max_seconds=max_seconds, voice=voice,
                    modalities=modalities, create_response=create_response)
        return {"client_secret": "ek_test_voice", "expires_at": 0, "model": "gpt-realtime-2.1",
                "voice": voice or "coral", "ttl_seconds": max_seconds + 180}

    monkeypatch.setattr(app_module.realtime, "configured", lambda: True)
    monkeypatch.setattr(app_module.realtime, "create_client_secret", fake_secret)
    token = _token(app_module, kind)
    started = client.post("/api/consult/start",
                          json={"token": token, "name": "", "entry_mode": "voice",
                                "birth": birth_payload})
    assert started.status_code == 200, started.text
    return started.json()["session_id"], started.json(), seen


def fake_model(monkeypatch, app_module, box: dict, reply: str = "당신의 경금은 불이 감싸고 있습니다. 이번 주에 되풀이되는 일은 무엇인가요?"):
    async def answer(instructions, messages, *, model=None, max_tokens=None, temperature=0.85):
        box["instructions"] = instructions
        box["messages"] = messages
        box["model"] = model
        return {"text": reply, "model": "gpt-4.1", "usage": {"total_tokens": 1200}}
    monkeypatch.setattr(app_module.realtime, "chat_reply", answer)


def test_the_voice_session_is_only_the_ear(client, app_module, monkeypatch, birth_payload):
    """The Realtime session transcribes and ends turns — it must not answer."""
    _, _, seen = open_voice_room(client, app_module, monkeypatch, birth_payload)
    assert seen["create_response"] is False
    assert seen["modalities"] == ["audio"]
    # The chart and the rules stay in the session: it is the room's fallback
    # voice if the text model is ever down. The VAD is what is switched off.
    assert "THE SEEKER'S CHART" in seen["instructions"]
    config = app_module.realtime.session_config("hi", "marin", create_response=False)
    vad = config["audio"]["input"]["turn_detection"]
    assert vad["create_response"] is False
    assert vad["silence_duration_ms"] == 950
    assert vad["threshold"] == app_module.realtime.VAD_THRESHOLD
    assert config["audio"]["input"]["noise_reduction"] == {"type": "near_field"}
    assert config["audio"]["input"]["transcription"]["model"] == app_module.realtime.TRANSCRIBE_MODEL


def test_a_spoken_turn_is_written_by_the_master_s_text_model(
        client, app_module, monkeypatch, birth_payload):
    box: dict = {}
    session_id, _, _ = open_voice_room(client, app_module, monkeypatch, birth_payload)
    fake_model(monkeypatch, app_module, box)

    turn = client.post("/api/consult/voice-turn",
                       json={"session_id": session_id, "mode": "answer",
                             "message": "올해 이직해도 될까요?"})
    assert turn.status_code == 200, turn.text
    body = turn.json()
    assert body["reply"].startswith("당신의 경금은")
    assert body["model"] == "gpt-4.1"
    assert body["mode"] == "answer"
    assert body["index"] == 1
    assert body["remaining_sec"] > 0
    assert body["speak_voice"]
    # The room left the model choice at the deployment's own (gpt-4.1).
    assert box["model"] is None
    assert box["messages"][-1] == {"role": "user", "content": "올해 이직해도 될까요?"}
    # The master's whole prompt rides along: the chart, the Korean rule, 십이운성.
    assert "THE SEEKER'S CHART" in box["instructions"]
    assert "Answering in Korean, not one English word" in box["instructions"]
    assert "12운성" in box["instructions"]
    assert len(box["instructions"]) <= prompts.PROMPT_CHAR_CEILING
    # Both sides of the talk are written back for the report.
    saved = app_module.store.get(session_id)["transcript"]
    assert [item["role"] for item in saved] == ["seeker", "master"]
    assert saved[0]["text"] == "올해 이직해도 될까요?"
    assert saved[1]["text"].startswith("당신의 경금은")


def test_the_opening_is_written_from_the_room_s_own_instruction(
        client, app_module, monkeypatch, birth_payload):
    box: dict = {}
    session_id, start, _ = open_voice_room(client, app_module, monkeypatch, birth_payload)
    fake_model(monkeypatch, app_module, box)
    turn = client.post("/api/consult/voice-turn",
                       json={"session_id": session_id, "mode": "opening",
                             "directive": start["opening"]})
    assert turn.status_code == 200
    assert " ".join(start["opening"].split()) in box["instructions"]
    assert "The seeker has just joined" in box["messages"][0]["content"]
    assert turn.json()["index"] == 0


def test_a_demo_session_is_refused_the_voice_room(client, app_module, monkeypatch,
                                                 birth_payload):
    """The free preview has no microphone, so it spends no voice credit.

    A spoken turn and a speech call are both refused for a demo session: its one
    free answer is written by the text model over /api/consult/chat.
    """
    box: dict = {}
    session_id, _, _ = open_voice_room(client, app_module, monkeypatch, birth_payload, kind="demo")
    fake_model(monkeypatch, app_module, box)
    turn = client.post("/api/consult/voice-turn",
                       json={"session_id": session_id, "message": "What do you see?"})
    assert turn.status_code == 403
    assert box == {}                                  # no model call either
    speech = client.post("/api/consult/speak", json={"session_id": session_id})
    assert speech.status_code == 403


def test_a_later_block_carries_the_thread(app_module, birth_payload):
    chart = saju.build_chart(saju.BirthInput.from_dict(birth_payload))
    session = {"kind": "paid", "chart": chart, "reader_id": "haneul", "extensions": 1,
               "spent_sec": 0}
    turns = [{"role": "seeker", "text": "제 직업운이 궁금해요."},
             {"role": "master", "text": "당신의 경금은..."}]
    text = app_module._voice_brain_instructions(session, turns)
    assert "This is a continuation" in text
    assert "제 직업운이 궁금해요." in text


def test_a_recording_sent_instead_of_a_transcript_is_heard_here(
        client, app_module, monkeypatch, birth_payload):
    box: dict = {}
    session_id, _, _ = open_voice_room(client, app_module, monkeypatch, birth_payload)
    fake_model(monkeypatch, app_module, box)
    heard: dict = {}

    async def transcribe(audio, filename="turn.webm", content_type="audio/webm"):
        heard.update(bytes=audio, filename=filename)
        return {"text": "내 사주에 물이 없나요?", "model": "gpt-4o-transcribe"}

    monkeypatch.setattr(app_module.realtime, "transcribe_audio", transcribe)
    payload = base64.b64encode(b"webm-bytes").decode()
    turn = client.post("/api/consult/voice-turn",
                       json={"session_id": session_id, "mode": "answer", "audio": payload,
                             "audio_format": "webm"})
    assert turn.status_code == 200
    assert heard["bytes"] == b"webm-bytes"
    assert turn.json()["utterance"] == "내 사주에 물이 없나요?"
    assert box["messages"][-1]["content"] == "내 사주에 물이 없나요?"


def test_a_turn_needs_an_open_reading(client, app_module, monkeypatch):
    monkeypatch.setattr(app_module.realtime, "configured", lambda: True)
    assert client.post("/api/consult/voice-turn",
                       json={"session_id": "nope", "message": "hi"}).status_code == 404
    token = _token(app_module)
    session = app_module.store.get_by_token(token)
    assert client.post("/api/consult/voice-turn",
                       json={"session_id": session["id"], "message": "hi"}).status_code == 409
    assert client.post("/api/consult/voice-turn",
                       json={"session_id": session["id"]}).status_code == 409


def test_an_empty_question_is_refused_without_spending_the_model(
        client, app_module, monkeypatch, birth_payload):
    box: dict = {}
    session_id, _, _ = open_voice_room(client, app_module, monkeypatch, birth_payload)
    fake_model(monkeypatch, app_module, box)
    assert client.post("/api/consult/voice-turn",
                       json={"session_id": session_id, "mode": "answer",
                             "message": "  "}).status_code == 400
    assert "instructions" not in box


def test_a_failed_model_keeps_the_minutes_and_the_transcript(
        client, app_module, monkeypatch, birth_payload):
    session_id, _, _ = open_voice_room(client, app_module, monkeypatch, birth_payload)

    async def broken(instructions, messages, *, model=None, max_tokens=None, temperature=0.85):
        raise app_module.realtime.RealtimeError("upstream 500")

    monkeypatch.setattr(app_module.realtime, "chat_reply", broken)
    before = app_module.store.get(session_id)["spent_sec"]
    response = client.post("/api/consult/voice-turn",
                           json={"session_id": session_id, "message": "hello?"})
    assert response.status_code == 503
    assert app_module.store.get(session_id)["spent_sec"] == before
    assert not (app_module.store.get(session_id).get("transcript") or [])


def test_a_turn_with_the_minutes_spent_is_refused(
        client, app_module, monkeypatch, birth_payload):
    box: dict = {}
    session_id, _, _ = open_voice_room(client, app_module, monkeypatch, birth_payload)
    fake_model(monkeypatch, app_module, box)
    budget = app_module.reading_budget(app_module.store.get(session_id))
    client.post("/api/consult/beat", json={"session_id": session_id, "segment_sec": budget})
    response = client.post("/api/consult/voice-turn",
                           json={"session_id": session_id, "message": "one more?"})
    assert response.status_code == 410
    assert "instructions" not in box


def test_the_speech_endpoint_speaks_the_written_turn(client, app_module, monkeypatch,
                                                     birth_payload):
    box: dict = {}
    session_id, _, _ = open_voice_room(client, app_module, monkeypatch, birth_payload)
    fake_model(monkeypatch, app_module, box)
    turn = client.post("/api/consult/voice-turn",
                       json={"session_id": session_id, "message": "제 직업운은요?"}).json()
    spoken: dict = {}

    async def speak(text, voice=None, **kwargs):
        spoken.update(text=text, voice=voice)
        return {"audio": b"ID3\x03\x00fake-mp3-bytes", "model": "gpt-4o-mini-tts",
                "voice": voice or "coral", "format": "mp3", "chars": len(text),
                "bytes": 19}

    monkeypatch.setattr(app_module.realtime, "speak", speak)
    audio = client.post("/api/consult/speak",
                        json={"session_id": session_id, "index": turn["index"]})
    assert audio.status_code == 200
    assert audio.headers["content-type"] == "audio/mpeg"
    assert audio.content == b"ID3\x03\x00fake-mp3-bytes"
    assert audio.headers["x-tts-model"] == "gpt-4o-mini-tts"
    # The words are the turn the room stored — never a text sent by the browser.
    assert spoken["text"] == turn["reply"]
    assert spoken["voice"]


def test_the_speech_endpoint_will_not_read_a_seeker_s_own_words_or_an_unknown_turn(
        client, app_module, monkeypatch, birth_payload):
    box: dict = {}
    session_id, _, _ = open_voice_room(client, app_module, monkeypatch, birth_payload)
    fake_model(monkeypatch, app_module, box)
    client.post("/api/consult/voice-turn", json={"session_id": session_id, "message": "안녕"})

    async def speak(text, voice=None, **kwargs):
        raise AssertionError("the speech model must not be called")

    monkeypatch.setattr(app_module.realtime, "speak", speak)
    assert client.post("/api/consult/speak",
                       json={"session_id": session_id, "index": 0}).status_code == 400
    assert client.post("/api/consult/speak",
                       json={"session_id": session_id, "index": 9}).status_code == 404
    assert client.post("/api/consult/speak",
                       json={"session_id": "nope", "index": 0}).status_code == 404


# ---------------------------------------------------------------------------
# The wire actually used by the room
# ---------------------------------------------------------------------------

def test_the_browser_asks_the_text_and_speech_models_and_plays_one_file(client):
    script = client.get("/static/consult.js").text
    assert 'fetch("/api/consult/voice-turn"' in script
    assert 'fetch("/api/consult/speak"' in script
    assert "function voiceAnswer(" in script and "function openTurn(" in script
    assert "function speakTurn(" in script
    # The answer is typed into the bubble at reading speed and then said.
    assert "pushLiveMaster(text)" in script and "endLiveMaster(text)" in script
    # The seeker speaking over the reader stops the file, and an echo is not a turn.
    assert "function pauseSpeaking(" in script and "function looksLikeEcho(" in script
    # The chat switch is a brake, not just a silence.
    switch = script[script.index("async function switchMode("):]
    switch = switch[:switch.index("async function upgradeToVoice(")]
    assert "stopSpeaking(true)" in switch


def test_a_transcript_is_normalised_in_javascript_not_in_python(client):
    """The turn that arrives from the Realtime ear is cleaned with JS.

    ``" ".join(x.split())`` is Python: in the browser it threw on every
    ``input_audio_transcription.completed``, so a seeker who spoke was never heard
    (the founder heard exactly that on the live room). The line is pinned, and
    every shipped script is scanned for the same class of mistake.
    """
    script = client.get("/static/consult.js").text
    assert '" ".join(' not in script
    assert ".trim().replace(/\\s+/g, \" \")" in script
    for name in ("consult.js", "landing.js", "talisman.js", "track.js", "extend-watch.js"):
        body = client.get("/static/" + name).text
        assert '" ".join(' not in body, name
        assert ".strip()" not in body and ".split())" not in body, name
    # The handler still hands the recognised words to an answer.
    handler = script[script.index('case "conversation.item.input_audio_transcription.completed"'):]
    handler = handler[:handler.index("case \"input_audio_buffer.speech_started\"")]
    assert "addTurn(\"seeker\", heard)" in handler
    assert "voiceAnswer(heard)" in handler


def test_the_room_falls_back_to_the_realtime_voice_when_the_text_model_is_down(client):
    script = client.get("/static/consult.js").text
    assert "function fallbackToRealtime(" in script
    # A response is still asked of the session, but only on that path.
    calls = script.count('type: "response.create"')
    assert calls <= 2, calls


def test_a_breath_is_not_the_seeker_taking_the_floor(client):
    """A cough or a thinking-out-loud "아" comes back from the ear as one filler.

    The room used to treat it as a turn: the answer was cut at that word and a
    model call was spent on nothing. Only a word that is nothing but filler is
    dropped; "네", "왜?" and every real answer still reach the master.
    """
    script = client.get("/static/consult.js").text
    assert "function isJustNoise(heard)" in script
    assert "FILLER_WORDS.has(clean)" in script
    # The guard sits in the ear's handler, ahead of the turn it would have made.
    handler = script[script.index('case "conversation.item.input_audio_transcription.completed"'):]
    handler = handler[:handler.index('case "input_audio_buffer.speech_started"')]
    assert handler.index("isJustNoise(heard)") < handler.index("addTurn(\"seeker\", heard)")
    assert "resumeSpeaking()" in handler
    # The words a visitor actually answers with are not in the list.
    fillers = script[script.index("const FILLER_WORDS = new Set(["):]
    fillers = fillers[:fillers.index("]);")]
    for real in ("네", "예", "왜", "yes", "no", "ok"):
        assert '"' + real + '"' not in fillers, real


# ---------------------------------------------------------------------------
# The room that showed every word and said nothing
# ---------------------------------------------------------------------------

def test_the_first_tap_unlocks_the_room_with_a_real_sound(client):
    """An <audio> with no `src` refuses play(), and the phone remembers it.

    The unlock ran on an empty element on every phone, so the one muted play that
    buys the right to speak later never happened: the answer was fetched, printed
    and never heard. The unlock now plays a real (silent) WAV, and the element is
    left unmuted at full volume — a sticky `muted = true` is the same silence with
    a playing element behind it.
    """
    script = client.get("/static/consult.js").text
    # The tiny WAV the element can actually decode, pinned byte for byte.
    assert "data:audio/wav;base64,UklGRigAAABXQVZFZm10IBIAAAABAAEARKwAAIhYAQACABAAAABkYXRhAgAAAAEA" in script
    assert "if (!player.src) player.src = SILENT_WAV;" in script
    # The unlock is only counted once the play settled, so a refusal is retried.
    unlock = script[script.index("function unlockAudio("):]
    unlock = unlock[:unlock.index("function finishSpeaking(")]
    assert "const settle = () => {" in unlock
    settle = unlock[unlock.index("const settle = () => {"):]
    settle = settle[:settle.index("const played = player.play();")]
    assert "state.unlocked = true;" in settle
    refused = unlock[unlock.index(".catch(() => {"):]
    assert "state.unlocked = true;" not in refused
    assert "player.muted = false;" in unlock and "player.volume = 1;" in unlock
    # Speaking is never done through a muted or zero-volume element.
    speak = script[script.index("function playVoicePart("):]
    speak = speak[:speak.index("function nextVoicePart(")]
    assert speak.index("player.src = state.speakingUrl;") < speak.index("player.muted = false;")
    assert "player.volume = 1;" in speak
    # A play() that resolves on a paused element is caught a beat later.
    assert "offerSound()" in speak[script.index("setStatus(\"speaking\");"):] or "offerSound();" in speak


def test_a_held_answer_is_never_left_held(client):
    """`speech_started` pauses the file; nothing used to resume it.

    If the ear heard a sound and handed back no words — an empty transcript, a
    `speech_stopped` with nothing after it, a recognizer hiccup — `resumeSpeaking`
    was never called and the reading stayed paused for the rest of the visit.
    A held answer now carries on by itself: 2.5s after the hold, and 4s after the
    ear says the sound ended, unless the seeker is still talking.
    """
    script = client.get("/static/consult.js").text
    assert "const BARGE_RECOVERY_MS = 2500;" in script
    assert "function armResume(ms, tries)" in script and "function clearResume()" in script
    # The hold itself arms the recovery.
    pause = script[script.index("function pauseSpeaking("):]
    pause = pause[:pause.index("const BARGE_RECOVERY_MS")]
    assert "armResume();" in pause
    # A person still mid-question keeps the hold: the microphone is the signal.
    assert "function micIsLoud()" in script
    assert "if (attempt < 6 && micIsLoud()) { armResume(1200, attempt + 1); return; }" in script
    # An empty transcript hands the floor back instead of ending in silence.
    handler = script[script.index('case "conversation.item.input_audio_transcription.completed"'):]
    handler = handler[:handler.index('case "input_audio_buffer.speech_started"')]
    empty = handler[handler.index("if (!heard) {"):handler.index("if (!heard) {") + 160]
    assert "resumeSpeaking();" in empty
    # And both doors out of a turn take the timer with them.
    for name, end in (("function stopSpeaking(quiet) {", "function pauseSpeaking()"),
                      ("function finishSpeaking() {", "/* The reader is cut off at once")):
        body = script[script.index(name):]
        body = body[:body.index(end)]
        assert "clearResume();" in body, name
    # The ear saying the sound ended restarts the clock, not the hold.
    stopped = script[script.index('case "input_audio_buffer.speech_stopped":'):]
    stopped = stopped[:stopped.index('case "output_audio_buffer.started":')]
    assert "armResume(4000);" in stopped


def test_the_sound_button_is_where_a_phone_shows_it(client):
    """The tap that fixes a blocked room must be on screen, not near the bottom edge.

    It used to be a small pill at `bottom: 18px` inside the room — under the
    message box on a phone, which is what "the sound does not work" looked like.
    It now sits in the room's column directly above the message box, full width
    and pulsing, and the status line under the reader's name says what to press.
    """
    script = client.get("/static/consult.js").text
    offer = script[script.index("function offerSound()"):]
    offer = offer[:offer.index("async function requestMic(")]
    assert 'button.id = "soundUnlock";' in offer
    assert 'room.insertBefore(button, box);' in offer
    assert "Tap to hear " in offer
    # The tap itself unlocks, and retries the unlock if the first one was refused.
    assert "unlockAudio();" in offer
    assert "el.muted = false;" in offer and "el.volume = 1;" in offer
    assert "tap the gold 🔊 button" in offer
    css = client.get("/static/styles.css").text
    rule = css[css.index(".sound-unlock {"):]
    rule = rule[:rule.index("}")]
    # In the room's own column, so it can never cover the message box.
    assert "position: fixed" not in rule
    assert "width: 100%" in rule
    assert "soundUnlockPulse" in css
