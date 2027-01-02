"""OpenAI Realtime plumbing: ephemeral browser keys, live probe, written reports."""

from __future__ import annotations

import json
import logging
import os
import re
import time
from typing import Any, AsyncIterator, Optional

import httpx

try:  # websockets 13+
    from websockets.asyncio.client import connect as ws_connect
except Exception:  # pragma: no cover - older websockets
    from websockets import connect as ws_connect  # type: ignore

log = logging.getLogger("ksaju.realtime")

OPENAI_BASE = os.getenv("OPENAI_API_BASE", "https://api.openai.com/v1").rstrip("/")
REALTIME_MODEL = os.getenv("OPENAI_REALTIME_MODEL", "gpt-realtime-2.1")
REALTIME_VOICE = os.getenv("OPENAI_REALTIME_VOICE", "coral")
# The ear itself: gpt-4o-transcribe is the full speech model, and it is the one
# that hears a visitor in a noisy room (a cafe, a phone on speaker, English with
# an accent) without inventing words. The mini model was a fraction of a cent
# cheaper per turn and misheard enough of them to cost more in repeated questions.
TRANSCRIBE_MODEL = os.getenv("OPENAI_TRANSCRIBE_MODEL", "gpt-4o-transcribe")
REPORT_MODEL = os.getenv("REPORT_MODEL", "gpt-4.1")
# The typed reading answers with a full text model, not the low-latency Realtime
# one: a chat turn has seconds to spare, and the deeper reasoning is the whole
# point of it. gpt-4.1 reads the master's rules and the whole chart (원국·십신·
# 격국·용신·대운·조후) and writes the answer; the voice room keeps gpt-realtime
# for speech. The ceiling leaves room for the master's long turn in either
# language — 1,300 Korean characters run past 2,000 tokens.
CHAT_MODEL = os.getenv("OPENAI_CHAT_MODEL", "gpt-4.1")
# The long reading is what every room is written with since 2026-12-15 (see
# prompts.LENGTH_RULE_DEEP and prompts.DEEP_NOTE): 180 to 350 English words, or
# up to 1,300 Korean characters a turn. Nothing shorter than its ceiling can hold
# that — a cut-off answer looks like a bad reading rather than a short ceiling —
# so the long reading's ceiling is the floor under every other turn here.
DEEP_CHAT_MAX_TOKENS = int(os.getenv("OPENAI_DEEP_CHAT_MAX_TOKENS", "2400"))
# The ceiling a turn is written under when the caller names none. It is the long
# reading's own: an ordinary visitor's chat and voice turns are long readings too
# now, and a deployment still carrying the old "900" from its environment cannot
# shorten a paying answer back into the thin one.
CHAT_MAX_TOKENS = max(int(os.getenv("OPENAI_CHAT_MAX_TOKENS", "0") or 0), DEEP_CHAT_MAX_TOKENS)
# The free 60-second chat answers in 70 to 100 English words (prompts.DEMO_CHAT_NOTE),
# so its ceiling is its own: roomy enough for that count in either language (English
# ~150 tokens; 450 Korean characters ~700) and low enough that a runaway answer
# cannot eat the visitor's minute. The paid room's ceiling above is untouched.
DEMO_CHAT_MAX_TOKENS = int(os.getenv("OPENAI_DEMO_CHAT_MAX_TOKENS", "800"))
# The master does not guess. The same chart asked the same question has one
# answer, and the temperature is what used to move it: at 0.85 a seeker heard
# "he will pass" and then "it looks difficult" for one question, and at 0.35 it
# still drifted. 0.0 is the model at its one most likely answer; ``chatcache``
# keeps that answer so a second ask cannot even be rewritten.
CHAT_TEMPERATURE = float(os.getenv("OPENAI_CHAT_TEMPERATURE", "0.0"))

# The voice brain: the room's ears are Realtime, its mind is the text model, its
# mouth is the speech model. The Realtime session hears the seeker, finds where a
# turn ends and transcribes it; the answer is written by gpt-4.1 from the master's
# prompt and the whole chart (a low-latency speech model was reading the chart as
# a list, not as a master would); the words are then spoken exactly as written by
# gpt-4o-mini-tts in the reader's own voice. Nothing is paraphrased on the way out,
# which is what the transcript, the report and the talisman are built from.
VOICE_BRAIN_MODEL = os.getenv("OPENAI_VOICE_BRAIN_MODEL", CHAT_MODEL)
TTS_MODEL = os.getenv("OPENAI_TTS_MODEL", "gpt-4o-mini-tts")
TTS_FORMAT = os.getenv("OPENAI_TTS_FORMAT", "mp3").strip().lower() or "mp3"
TTS_SPEECH_URL = os.getenv("OPENAI_TTS_URL", "https://api.openai.com/v1/audio/speech")
# 0.92× the model's own pace, the house pace since the founder heard 1.0 sound
# hurried: unhurried enough to follow, still awake. The speech endpoint clamps to
# 0.25–4.0; a deployment that refuses the field is retried without it.
TTS_SPEED = float(os.getenv("OPENAI_TTS_SPEED", "0.92"))
# How a master sounds, in the words the speech model hears. Kept short: the voice
# itself comes from the reader's own choice (coral, cedar, …), and this only sets
# its temperature.
TTS_INSTRUCTIONS = os.getenv(
    "OPENAI_TTS_INSTRUCTIONS",
    "You are a real Korean saju master sitting across the table from this person — warm, still, "
    "and sure of what you see. Speak the way a person talks, not the way an essay reads: "
    "conversational phrases, small natural breaths between thoughts, a soft pause before the one "
    "line that matters. Let your voice warm and brighten on the sentence that gives relief, and "
    "settle lower on a warning. Never rush, never lilt like a newsreader or an advertisement, never "
    "a whisper, never robotic. Speak in whichever language the person does — Korean, English, "
    "Spanish, Portuguese, French, Turkish, Indonesian, German, Japanese or any other — warm and "
    "natural, never robotic.",
)
# A spoken answer is two or three sentences; the ceiling only stops a runaway.
TTS_MAX_CHARS = int(os.getenv("OPENAI_TTS_MAX_CHARS", "1600"))

# The Realtime session still carries the master's rules and the chart — the
# answer itself is written by the text model (see ``voice-turn``), but the session
# keeps them for the fallback the room uses when the text model is down: an
# explicit ``response.create`` still answers from this chart, so a visitor is
# never left in silence. What it must not do is spend a low-latency model on an
# answer nobody asked it for, so its VAD is created without ``create_response``.
# The session is the room's ears; the master's voice comes from the speech model.
REALTIME_URL = os.getenv("OPENAI_REALTIME_URL", "wss://api.openai.com/v1/realtime")
# Spoken at 0.92× the model's own pace: just under natural speed, so a first-time
# listener still catches every word, but brisk enough to sound young and awake.
# 0.72 dragged each sentence out and made the reader sound old and tired; the
# answers are two or three sentences (a master's evidence, timing and one move)
# and need no extra lengthening. 0.25–1.5 is what the Realtime API accepts
# (audio.output.speed).
OUTPUT_SPEED = float(os.getenv("OPENAI_REALTIME_SPEED", "0.92"))
# How long the seeker may think before the reader answers: a breath, not a gap.
# 700 ms cut people off mid-thought; the dashboard's older 1,400 ms window made
# the room feel slow after every sentence. The house window is capped at 950 ms:
# a thinker still finishes, and the turn closes 450 ms sooner than it did.
SILENCE_MS = min(int(os.getenv("OPENAI_REALTIME_SILENCE_MS", "950") or "950"), 950)
# How much sound has to be there before the server calls it speech. The API's own
# default is 0.5, and it heard a breath, a chair, a passing car or the room's own
# speaker as the start of a turn: it paused the reader mid-answer and spent a
# model call on "아". 0.72 waits for a real voice without asking anyone to shout.
VAD_THRESHOLD = float(os.getenv("OPENAI_REALTIME_VAD_THRESHOLD", "0.55"))
# The audio kept from just before the turn was detected, so the first syllable is
# in the transcript rather than clipped off it.
PREFIX_PADDING_MS = int(os.getenv("OPENAI_REALTIME_PREFIX_MS", "300"))
# Near-field: the seeker talks into the phone or laptop in front of them, so what
# the noise filter should remove is the room around the mouth — a fan, traffic, a
# television — not a crowd across a hall (that would be far_field). "off" drops
# the field for a deployment whose endpoint refuses it.
NOISE_REDUCTION = (os.getenv("OPENAI_REALTIME_NOISE_REDUCTION", "near_field") or "").strip().lower()


class RealtimeError(RuntimeError):
    """Raised when OpenAI refuses or cannot be reached."""


# ---------------------------------------------------------------------------
# Sentences, so the room can start talking before the answer is finished
# ---------------------------------------------------------------------------

# A sentence shorter than this is carried into the next one before it is spoken:
# the speech model reads a whole sentence as one clip and a bare "Yes." lands in
# the room as a strange little bark. 14 characters still keeps "Yes." offered
# to the next sentence, while letting a normal 40-character first sentence start
# playing sooner — the first audio begins while the answer is still being written.
SPEECH_PART_MIN_CHARS = int(os.getenv("OPENAI_TTS_PART_MIN_CHARS", "14"))
# What ends a sentence in every language the masters speak.
_TERMINALS = ".!?。！？…"
# Marks that belong to the sentence they close: "He said \"go.\""
_CLOSERS = "\"'”’)]}"
# A full stop after one of these is not the end of a sentence. Kept short: only
# the forms a master actually writes, since "No." alone is a real sentence.
_ABBREVIATIONS = {
    "mr", "mrs", "ms", "dr", "prof", "st", "sr", "jr", "vs", "etc",
    "e.g", "i.e", "u.s", "a.m", "p.m", "no", "fig", "inc", "ltd", "co",
}


def _is_abbreviation(piece: str) -> bool:
    word = piece.rstrip(_TERMINALS + _CLOSERS).rsplit(" ", 1)[-1].lower()
    return word in _ABBREVIATIONS


def _raw_sentences(text: str) -> tuple[list[str], str]:
    """The finished sentences of ``text``, and the sentence still being written.

    A sentence is finished when its end mark is followed by a space or by nothing
    — so ``4.1``, ``e.g.x`` and the dots inside a URL stay inside their sentence —
    and when the mark does not belong to an abbreviation (``Mr. Kim``).
    """
    out: list[str] = []
    buf = ""
    i = 0
    n = len(text)
    while i < n:
        ch = text[i]
        buf += ch
        i += 1
        if ch not in _TERMINALS:
            continue
        while i < n and text[i] in _TERMINALS:      # "?!", "…"
            buf += text[i]
            i += 1
        while i < n and text[i] in _CLOSERS:        # \"go.\"  (the quote is ours)
            buf += text[i]
            i += 1
        nxt = text[i] if i < n else ""
        if nxt and not nxt.isspace():
            continue                                # inside a word: 4.1, e.g.x
        if ch == "." and _is_abbreviation(buf):
            continue                                # Mr. Kim, e.g. this
        out.append(buf.strip())
        buf = ""
        while i < n and text[i].isspace():
            i += 1
    return out, buf.strip()


def split_sentences(text: str, *, final: bool = True,
                    min_chars: Optional[int] = None) -> list[str]:
    """An answer's sentences, grouped so that none is too short to speak.

    The cut has to be the same one every time the same words are read: the room
    asks for a sentence by its number and the server finds it in the turn it has
    stored, so a text written in two passes is still spoken in the same pieces.

    ``final=False`` is the answer still being written: a sentence with no end
    mark yet is left out, and the parts that are returned are exactly the first
    parts of the final list — which is what lets the room hear part 3 while part
    4 is still being typed by the model.
    """
    floor = SPEECH_PART_MIN_CHARS if min_chars is None else int(min_chars)
    sentences, tail = _raw_sentences(text or "")
    parts: list[str] = []
    buf = ""
    for sentence in sentences:
        buf = f"{buf} {sentence}".strip() if buf else sentence
        if len(buf) >= floor:
            parts.append(buf)
            buf = ""
    if final:
        if tail:
            buf = f"{buf} {tail}".strip() if buf else tail
        if buf:
            # The last words are heard whatever their length: there is no next
            # sentence for a short one to lean on.
            parts.append(buf)
    return parts


def _api_key() -> str:
    return (os.getenv("OPENAI_API_KEY") or "").strip()


def configured() -> bool:
    return bool(_api_key())


def _noise_reduction() -> Optional[dict[str, str]]:
    """The noise filter the session asks for, or ``None`` when it is turned off."""
    kind = (NOISE_REDUCTION or "").strip().lower()
    if kind in {"", "off", "none", "false", "0"}:
        return None
    return {"type": kind}


def vad_settings() -> dict[str, Any]:
    """How the room's ear is tuned right now, for ``/health`` and for the probe.

    The threshold, the silence window and the filter are what stand between a
    visitor and being cut off by their own room, so they are published: a
    deployment can be checked from outside without reading the source.
    """
    return {
        "threshold": VAD_THRESHOLD,
        "silence_duration_ms": SILENCE_MS,
        "prefix_padding_ms": PREFIX_PADDING_MS,
        "noise_reduction": (NOISE_REDUCTION or "off"),
        "transcription_model": TRANSCRIBE_MODEL,
    }


def _session_echo(data: dict[str, Any]) -> dict[str, Any]:
    """What OpenAI says it stored for the session it just made.

    The GA endpoint echoes the session it accepted. That echo is the only proof
    from outside that the threshold and the noise filter landed instead of being
    quietly dropped, so it is carried back with the secret.
    """
    session = data.get("session")
    if not isinstance(session, dict):
        return {}
    audio = ((session.get("audio") or {}).get("input")) or {}
    vad = audio.get("turn_detection") or {}
    return {
        "threshold": vad.get("threshold"),
        "silence_duration_ms": vad.get("silence_duration_ms"),
        "prefix_padding_ms": vad.get("prefix_padding_ms"),
        "noise_reduction": (audio.get("noise_reduction") or {}).get("type"),
        "transcription_model": (audio.get("transcription") or {}).get("model"),
    }


def _headers() -> dict[str, str]:
    key = _api_key()
    if not key:
        raise RealtimeError("OPENAI_API_KEY is not configured on the server.")
    return {"Authorization": f"Bearer {key}", "Content-Type": "application/json"}


def session_config(instructions: str, voice: Optional[str] = None,
                   modalities: Optional[list[str]] = None,
                   create_response: bool = True) -> dict[str, Any]:
    """The Realtime session object used for the browser (WebRTC) and the probe.

    ``voice`` is the reader's own Realtime voice; the deployment default is used
    only when no reader was chosen. ``modalities`` is ``["text"]`` for a reader
    who chose to read quietly with the keyboard: the session then never produces
    audio at all, so nothing can reach the speaker. A voice reading asks for
    audio (with its transcript) as before.

    ``create_response=False`` is the voice room's setting: the server-side VAD
    still finds the end of the seeker's turn and still transcribes it, but it
    must not spend a low-latency model on an answer the text model is writing.
    """
    audio_input: dict[str, Any] = {
        "transcription": {"model": TRANSCRIBE_MODEL},
        "turn_detection": {
            "type": "server_vad",
            "threshold": VAD_THRESHOLD,
            "silence_duration_ms": SILENCE_MS,
            "prefix_padding_ms": PREFIX_PADDING_MS,
            "create_response": bool(create_response),
            "interrupt_response": True,
        },
    }
    reduced = _noise_reduction()
    if reduced:
        audio_input["noise_reduction"] = reduced
    return {
        "type": "realtime",
        "model": REALTIME_MODEL,
        "instructions": instructions,
        "output_modalities": list(modalities or ["audio"]),
        "audio": {
            "input": audio_input,
            "output": {"voice": (voice or REALTIME_VOICE), "speed": OUTPUT_SPEED},
        },
    }


def legacy_session_body(instructions: str, voice: str,
                        modalities: Optional[list[str]] = None,
                        create_response: bool = True) -> dict[str, Any]:
    """The pre-GA ``/v1/realtime/sessions`` body, used only if the GA endpoint
    refuses. The same voice settings as ``session_config``: 0.92× pace and a 1.1 s
    silence before the answer, so the two endpoints sound alike.
    """
    return {
        "model": REALTIME_MODEL,
        "voice": voice,
        "speed": OUTPUT_SPEED,
        "instructions": instructions,
        "modalities": list(modalities or ["audio"]),
        "input_audio_transcription": {"model": TRANSCRIBE_MODEL},
        # The pre-GA shape has no ``audio.input`` nest and no noise filter; the
        # earlier field (``input_audio_noise_reduction``) is refused by some
        # accounts, so a legacy session keeps the ear's threshold and its silence
        # window and nothing else. This path is only taken if the GA endpoint
        # itself refuses, which the newer models no longer do.
        "turn_detection": {"type": "server_vad", "threshold": VAD_THRESHOLD,
                           "silence_duration_ms": SILENCE_MS,
                           "prefix_padding_ms": PREFIX_PADDING_MS,
                           "create_response": bool(create_response)},
    }


async def create_client_secret(instructions: str, max_seconds: int = 300,
                               voice: Optional[str] = None,
                               modalities: Optional[list[str]] = None,
                               create_response: bool = True) -> dict[str, Any]:
    """Create a short-lived browser key for a direct WebRTC connection.

    Uses the GA endpoint ``/v1/realtime/client_secrets`` and falls back to the
    older ``/v1/realtime/sessions`` shape for accounts that still return it.
    ``modalities`` picks what the session may answer with — text only for the
    quiet chat room, audio for a voice reading.
    """
    chosen_voice = voice or REALTIME_VOICE
    output = list(modalities or ["audio"])
    ttl = max(120, int(max_seconds) + 180)
    body = {
        "expires_after": {"anchor": "created_at", "seconds": ttl},
        "session": session_config(instructions, chosen_voice, output, create_response),
    }
    timeout = httpx.Timeout(30.0, connect=10.0)
    async with httpx.AsyncClient(timeout=timeout) as client:
        resp = await client.post(
            f"{OPENAI_BASE}/realtime/client_secrets", headers=_headers(), json=body
        )
        if resp.status_code < 400:
            data = resp.json()
            value = data.get("value") or (data.get("client_secret") or {}).get("value")
            if not value:
                raise RealtimeError("OpenAI returned no client secret.")
            return {
                "client_secret": value,
                "expires_at": data.get("expires_at"),
                "model": REALTIME_MODEL,
                "voice": chosen_voice,
                "ttl_seconds": ttl,
                "endpoint": "client_secrets",
                "session_echo": _session_echo(data),
            }
        first_error = f"{resp.status_code}: {resp.text[:300]}"

        legacy = legacy_session_body(instructions, chosen_voice, output, create_response)
        resp = await client.post(f"{OPENAI_BASE}/realtime/sessions", headers=_headers(), json=legacy)
        if resp.status_code < 400:
            data = resp.json()
            value = (data.get("client_secret") or {}).get("value")
            if not value:
                raise RealtimeError("OpenAI returned no client secret (legacy endpoint).")
            return {
                "client_secret": value,
                "expires_at": data.get("expires_at"),
                "model": REALTIME_MODEL,
                "voice": chosen_voice,
                "ttl_seconds": ttl,
                "endpoint": "sessions",
                "session_echo": _session_echo(data),
            }
        raise RealtimeError(
            f"OpenAI client secret failed ({first_error}) / legacy "
            f"{resp.status_code}: {resp.text[:300]}"
        )


async def chat_reply(instructions: str, messages: list[dict[str, str]], *,
                     model: Optional[str] = None, max_tokens: Optional[int] = None,
                     temperature: float = CHAT_TEMPERATURE) -> dict[str, Any]:
    """One typed turn from the text model: the master's instructions, the talk so far.

    The Realtime API is built for speech and answers best in that register; a
    typed reading is where a full text model earns its keep — it can hold the
    whole chart and reason over the four moves before it writes three sentences.

    ``temperature`` is 0.0: the same chart asked the same question is the same
    reading, and a seeker who asks twice must not hear two conclusions.
    """
    if not configured():
        raise RealtimeError("OPENAI_API_KEY is not configured on the server.")
    chosen_model = model or CHAT_MODEL
    body = {
        "model": chosen_model,
        "temperature": temperature,
        "max_tokens": int(max_tokens or CHAT_MAX_TOKENS),
        "messages": [{"role": "system", "content": instructions}, *messages],
    }
    timeout = httpx.Timeout(60.0, connect=10.0)
    try:
        async with httpx.AsyncClient(timeout=timeout) as client:
            resp = await client.post(f"{OPENAI_BASE}/chat/completions",
                                     headers=_headers(), json=body)
    except httpx.HTTPError as exc:
        raise RealtimeError(f"The text model could not be reached: {exc}") from exc
    if resp.status_code >= 400:
        raise RealtimeError(f"Chat model error {resp.status_code}: {resp.text[:300]}")
    try:
        data = resp.json()
        text = (data["choices"][0]["message"]["content"] or "").strip()
    except (KeyError, IndexError, ValueError) as exc:
        raise RealtimeError("The text model returned no answer.") from exc
    if not text:
        raise RealtimeError("The text model returned an empty answer.")
    return {"text": text, "model": data.get("model") or chosen_model,
            "usage": data.get("usage") or {}}


async def chat_reply_stream(instructions: str, messages: list[dict[str, str]], *,
                            model: Optional[str] = None, max_tokens: Optional[int] = None,
                            temperature: float = CHAT_TEMPERATURE,
                            meta: Optional[dict[str, Any]] = None) -> AsyncIterator[str]:
    """The same turn as ``chat_reply``, handed over as it is written.

    One text piece at a time, in the order the model writes it: the room cuts the
    pieces into sentences and speaks each one the moment it is finished, instead
    of waiting for the whole answer and then for the whole answer to be read
    aloud. ``meta`` is filled with the model that actually answered (the API
    names a dated snapshot), for the log and the reply.
    """
    if not configured():
        raise RealtimeError("OPENAI_API_KEY is not configured on the server.")
    chosen_model = model or CHAT_MODEL
    body = {
        "model": chosen_model,
        "temperature": temperature,
        "max_tokens": int(max_tokens or CHAT_MAX_TOKENS),
        "messages": [{"role": "system", "content": instructions}, *messages],
        "stream": True,
    }
    timeout = httpx.Timeout(60.0, connect=10.0)
    try:
        async with httpx.AsyncClient(timeout=timeout) as client:
            async with client.stream("POST", f"{OPENAI_BASE}/chat/completions",
                                     headers=_headers(), json=body) as resp:
                if resp.status_code >= 400:
                    detail = (await resp.aread()).decode("utf-8", "replace")[:300]
                    raise RealtimeError(f"Chat model error {resp.status_code}: {detail}")
                async for line in resp.aiter_lines():
                    line = line.strip()
                    if not line.startswith("data:"):
                        continue
                    data = line[5:].strip()
                    if data == "[DONE]":
                        break
                    try:
                        event = json.loads(data)
                    except ValueError:      # a keep-alive or a comment
                        continue
                    if isinstance(meta, dict) and event.get("model"):
                        meta["model"] = event["model"]
                    choices = event.get("choices") or []
                    if not choices:
                        continue
                    delta = (choices[0].get("delta") or {}).get("content")
                    if delta:
                        yield delta
    except httpx.HTTPError as exc:
        raise RealtimeError(f"The text model could not be reached: {exc}") from exc


async def transcribe_audio(audio: bytes, filename: str = "turn.webm",
                           content_type: str = "audio/webm") -> dict[str, Any]:
    """The seeker's recorded turn as text, with the model this service settles on.

    Only used when the browser sends the audio instead of the transcript the
    Realtime session already made (a browser whose live transcription failed, or
    a caller testing the chain): the room's own turns arrive as text and cost no
    second transcription.
    """
    if not configured():
        raise RealtimeError("OPENAI_API_KEY is not configured on the server.")
    if not audio:
        raise RealtimeError("The recording was empty.")
    fields = {
        "model": TRANSCRIBE_MODEL,
        # Names the room's own words before the recording starts, so 목/화/일간
        # and the readers' names do not come back as English guesses — and the
        # speaker's own language is transcribed as spoken, not forced to English.
        "prompt": "Korean saju reading in whatever language the speaker uses — transcribe their "
                  "own words in their own language. 사주, 일간, 격국, 용신, 대운, 세운, 목, 화, 토, 금, 수, "
                  "정재, 편관, 신금, 경금.",
    }
    files = {"file": (filename, audio, content_type or "audio/webm")}
    timeout = httpx.Timeout(60.0, connect=10.0)
    try:
        async with httpx.AsyncClient(timeout=timeout) as client:
            resp = await client.post(f"{OPENAI_BASE}/audio/transcriptions",
                                     headers={"Authorization": f"Bearer {_api_key()}"},
                                     data=fields, files=files)
    except httpx.HTTPError as exc:
        raise RealtimeError(f"The transcriber could not be reached: {exc}") from exc
    if resp.status_code >= 400:
        raise RealtimeError(f"Transcription error {resp.status_code}: {resp.text[:300]}")
    try:
        text = " ".join((resp.json().get("text") or "").split())
    except ValueError as exc:
        raise RealtimeError("The transcriber returned no text.") from exc
    return {"text": text, "model": TRANSCRIBE_MODEL}


async def speak(text: str, voice: Optional[str] = None, *, instructions: Optional[str] = None,
                speed: Optional[float] = None, fmt: Optional[str] = None) -> dict[str, Any]:
    """One answer read aloud, exactly as written, in the reader's own voice.

    The speech model takes the text as data and never rewrites it, which is the
    point of the whole change: the transcript on screen, the audio in the ear and
    the written report are one text. Returns the encoded bytes, not a URL: the
    room plays them at once and nothing is stored anywhere.
    """
    if not configured():
        raise RealtimeError("OPENAI_API_KEY is not configured on the server.")
    spoken = " ".join((text or "").split())
    if not spoken:
        raise RealtimeError("There is nothing to say.")
    spoken = spoken[:TTS_MAX_CHARS]
    chosen_voice = voice or REALTIME_VOICE
    chosen_format = (fmt or TTS_FORMAT).strip().lower()
    payload = {
        "model": TTS_MODEL,
        "voice": chosen_voice,
        "input": spoken,
        "response_format": chosen_format,
        "instructions": TTS_INSTRUCTIONS if instructions is None else instructions,
    }
    pace = TTS_SPEED if speed is None else float(speed)
    if pace and abs(pace - 1.0) > 0.001:
        payload["speed"] = pace
    timeout = httpx.Timeout(90.0, connect=10.0)
    async with httpx.AsyncClient(timeout=timeout) as client:
        resp = await client.post(TTS_SPEECH_URL, headers=_headers(), json=payload)
        if resp.status_code == 400 and "speed" in payload:
            # Some deployments of the speech endpoint do not take a pace; the
            # words matter more than the speed, so the pace is dropped, not the turn.
            payload.pop("speed", None)
            resp = await client.post(TTS_SPEECH_URL, headers=_headers(), json=payload)
    if resp.status_code >= 400:
        raise RealtimeError(f"Speech error {resp.status_code}: {resp.text[:300]}")
    audio = resp.content
    if not audio:
        raise RealtimeError("The speech model returned no audio.")
    return {"audio": audio, "model": TTS_MODEL, "voice": chosen_voice,
            "format": chosen_format, "chars": len(spoken), "bytes": len(audio)}


async def probe_realtime(prompt: str = "In one short sentence, welcome me to my saju reading.") -> dict[str, Any]:
    """Open a real Realtime session with an ephemeral key and speak one turn.

    Returns evidence (audio chunks, transcript, timings) so the deployment can
    prove that model, voice and transcription actually work.
    """
    started = time.time()
    secret = await create_client_secret(
        "You are Master Haneul, a warm Korean saju reader speaking English. "
        "Answer in one or two short sentences.",
        max_seconds=60,
    )
    url = f"{REALTIME_URL}?model={secret['model']}"
    try:
        conn = await ws_connect(
            url,
            additional_headers={"Authorization": f"Bearer {secret['client_secret']}"},
            max_size=None,
        )
    except TypeError:  # websockets < 14
        conn = await ws_connect(
            url,
            extra_headers={"Authorization": f"Bearer {secret['client_secret']}"},
            max_size=None,
        )

    audio_chunks = 0
    transcript = ""
    error = ""
    async with conn:
        await conn.send(json.dumps({
            "type": "conversation.item.create",
            "item": {"type": "message", "role": "user",
                     "content": [{"type": "input_text", "text": prompt}]},
        }))
        await conn.send(json.dumps({"type": "response.create",
                                    "response": {"output_modalities": ["audio"]}}))
        deadline = time.time() + 60
        while time.time() < deadline:
            raw = await conn.recv()
            event = json.loads(raw)
            kind = event.get("type", "")
            if kind == "response.output_audio.delta":
                audio_chunks += 1
            elif kind == "response.output_audio_transcript.delta":
                transcript += event.get("delta", "")
            elif kind == "response.output_audio_transcript.done":
                transcript = event.get("transcript", transcript)
            elif kind == "error":
                error = json.dumps(event.get("error", {}), ensure_ascii=False)[:300]
                break
            elif kind == "response.done":
                break
    return {
        "ok": audio_chunks > 0 and not error,
        "model": secret["model"],
        "voice": secret["voice"],
        "endpoint": secret["endpoint"],
        "vad": vad_settings(),
        "session_echo": secret.get("session_echo") or {},
        "audio_chunks": audio_chunks,
        "transcript": transcript.strip()[:400],
        "error": error,
        "elapsed_sec": round(time.time() - started, 2),
    }


def _parse_report_payload(content: str) -> Optional[dict[str, Any]]:
    """Parse one report batch's JSON; salvage every complete section when cut off."""
    text = (content or "").strip()
    if not text:
        return None
    try:
        data = json.loads(text)
        if isinstance(data, dict):
            return data
    except Exception:
        pass

    def grab_string(key: str) -> str:
        match = re.search(r'"%s"\s*:\s*("(?:[^"\\]|\\.)*")' % key, text, re.S)
        if not match:
            return ""
        try:
            return json.loads(match.group(1))
        except Exception:
            return ""

    sections = []
    for match in re.finditer(
            r'\{\s*"heading"\s*:\s*("(?:[^"\\]|\\.)*")\s*,\s*"body"\s*:\s*("(?:[^"\\]|\\.)*")\s*\}',
            text, re.S):
        try:
            heading, body = json.loads(match.group(1)), json.loads(match.group(2))
        except Exception:
            continue
        if heading and body:
            sections.append({"heading": heading, "body": body})
    followups = []
    block = re.search(r'"followups"\s*:\s*\[(.*?)\]', text, re.S)
    if block:
        for item in re.finditer(r'"((?:[^"\\]|\\.)*)"', block.group(1)):
            try:
                followups.append(json.loads('"' + item.group(1) + '"'))
            except Exception:
                pass
    headline, summary = grab_string("headline"), grab_string("summary")
    if not sections and not headline and not summary:
        return None
    return {"headline": headline, "summary": summary, "lang": grab_string("lang"),
            "followups": followups, "sections": sections}


async def _report_call(client: httpx.AsyncClient, *, system: str, prompt: str,
                       max_tokens: int) -> Optional[dict[str, Any]]:
    """One chat-completion call for a batch of the written report."""
    body = {
        "model": REPORT_MODEL,
        "temperature": 0.35,
        "max_tokens": max_tokens,
        "response_format": {"type": "json_object"},
        "messages": [
            {"role": "system", "content": system},
            {"role": "user", "content": prompt},
        ],
    }
    try:
        resp = await client.post(f"{OPENAI_BASE}/chat/completions", headers=_headers(), json=body)
    except Exception as exc:  # network, timeout
        log.warning("Report model call failed: %s", exc)
        return None
    if resp.status_code >= 400:
        log.warning("Report model error %s: %s", resp.status_code, resp.text[:300])
        return None
    try:
        content = resp.json()["choices"][0]["message"]["content"]
    except Exception as exc:
        log.warning("Report model response unreadable: %s", exc)
        return None
    data = _parse_report_payload(content)
    if not isinstance(data, dict):
        log.warning("Report model reply could not be parsed (%s chars)", len(content or ""))
        return None
    sections = []
    for item in data.get("sections", []) or []:
        if isinstance(item, dict) and item.get("heading") and item.get("body"):
            sections.append({"heading": str(item["heading"])[:120],
                             "body": str(item["body"]).strip()})
    data["sections"] = sections
    data["headline"] = str(data.get("headline") or "")[:120]
    data["summary"] = str(data.get("summary") or "")
    return data


async def generate_report(chart: dict[str, Any], transcript: str,
                          reader: Optional[dict[str, Any]] = None,
                          partner_chart: Optional[dict[str, Any]] = None) -> Optional[dict[str, Any]]:
    """Ask the report model for the written report (JSON), in the reader's voice.

    A two-person reading hands over the partner's chart too, so Part 1 and Part 2
    can speak about the pair and carry the written compatibility section.

    2027-01-02 (P2): the report is a 3,200–4,300-word reading in the four-block scan
    format. One call for all of it would keep the finish screen waiting too long, so the
    same sitting is written as two parallel calls — Part 1 plus the first half of Part 2
    (which also returns headline, summary, lang, followups), and the rest — each with a
    5,800-token ceiling and a 150-second timeout. A failed batch is tried once more; what
    is still missing is filled from the chart by complete_report, as it always was.
    """
    if not configured():
        return None
    import asyncio

    from prompts import REPORT_BATCHES, build_report_prompt, build_report_system

    system = build_report_system(reader)
    # 2027-01-02 (도사급 9점 마감): each call now carries a word floor (first 1,900–2,400,
    # second 1,400–1,900 — 2,400 words ≈ 3,300 output tokens plus the JSON shell), so the
    # ceiling is 5,800: a batch cut off mid-JSON would cost more than the room saves.
    # OPENAI_REPORT_MAX_TOKENS still overrides it for an emergency.
    max_tokens = int(os.getenv("OPENAI_REPORT_MAX_TOKENS", "5800"))
    timeout = httpx.Timeout(float(os.getenv("OPENAI_REPORT_TIMEOUT", "150")), connect=10.0)

    async with httpx.AsyncClient(timeout=timeout) as client:
        async def one(batch: dict[str, Any]) -> Optional[dict[str, Any]]:
            prompt = build_report_prompt(chart, transcript, partner_chart=partner_chart,
                                         focus=batch["keys"], head=batch["head"])
            data = await _report_call(client, system=system, prompt=prompt, max_tokens=max_tokens)
            if data is None:
                data = await _report_call(client, system=system, prompt=prompt,
                                          max_tokens=max_tokens)
            return data

        results = await asyncio.gather(*(one(batch) for batch in REPORT_BATCHES),
                                       return_exceptions=True)

    merged: dict[str, Any] = {"sections": [], "headline": "", "summary": "", "lang": "",
                              "followups": [], "generated_by": "model"}
    got = False
    for result in results:
        if isinstance(result, Exception):
            log.warning("Report batch failed: %s", result)
            continue
        if not result:
            continue
        got = True
        for key in ("headline", "summary", "lang"):
            if result.get(key) and not merged[key]:
                merged[key] = result[key]
        if result.get("followups") and not merged["followups"]:
            merged["followups"] = result["followups"]
        merged["sections"].extend(result.get("sections") or [])
    if not got or not merged["sections"]:
        return None
    return merged
