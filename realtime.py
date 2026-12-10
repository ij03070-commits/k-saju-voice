"""OpenAI Realtime plumbing: ephemeral browser keys, live probe, written reports."""

from __future__ import annotations

import json
import logging
import os
import time
from typing import Any, Optional

import httpx

try:  # websockets 13+
    from websockets.asyncio.client import connect as ws_connect
except Exception:  # pragma: no cover - older websockets
    from websockets import connect as ws_connect  # type: ignore

log = logging.getLogger("ksaju.realtime")

OPENAI_BASE = os.getenv("OPENAI_API_BASE", "https://api.openai.com/v1").rstrip("/")
REALTIME_MODEL = os.getenv("OPENAI_REALTIME_MODEL", "gpt-realtime-2.1")
REALTIME_VOICE = os.getenv("OPENAI_REALTIME_VOICE", "coral")
TRANSCRIBE_MODEL = os.getenv("OPENAI_TRANSCRIBE_MODEL", "gpt-4o-mini-transcribe")
REPORT_MODEL = os.getenv("REPORT_MODEL", "gpt-4o-mini")
# The typed reading answers with a full text model, not the low-latency Realtime
# one: a chat turn has seconds to spare, and the deeper reasoning is the whole
# point of it. gpt-4.1 reads the master's rules and the whole chart (원국·십신·
# 격국·용신·대운·조후) and writes the answer; the voice room keeps gpt-realtime
# for speech. The ceiling leaves room for the master's three to five sentences in
# either language — a Korean turn of 300 characters is close to 600 tokens.
CHAT_MODEL = os.getenv("OPENAI_CHAT_MODEL", "gpt-4.1")
CHAT_MAX_TOKENS = int(os.getenv("OPENAI_CHAT_MAX_TOKENS", "900"))
REALTIME_URL = os.getenv("OPENAI_REALTIME_URL", "wss://api.openai.com/v1/realtime")
# Spoken at 0.92× the model's own pace: just under natural speed, so a first-time
# listener still catches every word, but brisk enough to sound young and awake.
# 0.72 dragged each sentence out and made the reader sound old and tired; the
# answers are two or three sentences (a master's evidence, timing and one move)
# and need no extra lengthening. 0.25–1.5 is what the Realtime API accepts
# (audio.output.speed).
OUTPUT_SPEED = float(os.getenv("OPENAI_REALTIME_SPEED", "0.92"))
# How long the seeker may think before the reader answers: a breath, not a gap.
# 700 ms cut people off mid-thought; 1100 ms lets them finish and is still quick.
SILENCE_MS = int(os.getenv("OPENAI_REALTIME_SILENCE_MS", "1100"))


class RealtimeError(RuntimeError):
    """Raised when OpenAI refuses or cannot be reached."""


def _api_key() -> str:
    return (os.getenv("OPENAI_API_KEY") or "").strip()


def configured() -> bool:
    return bool(_api_key())


def _headers() -> dict[str, str]:
    key = _api_key()
    if not key:
        raise RealtimeError("OPENAI_API_KEY is not configured on the server.")
    return {"Authorization": f"Bearer {key}", "Content-Type": "application/json"}


def session_config(instructions: str, voice: Optional[str] = None,
                   modalities: Optional[list[str]] = None) -> dict[str, Any]:
    """The Realtime session object used for the browser (WebRTC) and the probe.

    ``voice`` is the reader's own Realtime voice; the deployment default is used
    only when no reader was chosen. ``modalities`` is ``["text"]`` for a reader
    who chose to read quietly with the keyboard: the session then never produces
    audio at all, so nothing can reach the speaker. A voice reading asks for
    audio (with its transcript) as before.
    """
    return {
        "type": "realtime",
        "model": REALTIME_MODEL,
        "instructions": instructions,
        "output_modalities": list(modalities or ["audio"]),
        "audio": {
            "input": {
                "transcription": {"model": TRANSCRIBE_MODEL},
                "turn_detection": {
                    "type": "server_vad",
                    "silence_duration_ms": SILENCE_MS,
                    "prefix_padding_ms": 300,
                    "create_response": True,
                    "interrupt_response": True,
                },
            },
            "output": {"voice": (voice or REALTIME_VOICE), "speed": OUTPUT_SPEED},
        },
    }


def legacy_session_body(instructions: str, voice: str,
                        modalities: Optional[list[str]] = None) -> dict[str, Any]:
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
        "turn_detection": {"type": "server_vad", "silence_duration_ms": SILENCE_MS},
    }


async def create_client_secret(instructions: str, max_seconds: int = 300,
                               voice: Optional[str] = None,
                               modalities: Optional[list[str]] = None) -> dict[str, Any]:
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
        "session": session_config(instructions, chosen_voice, output),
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
            }
        first_error = f"{resp.status_code}: {resp.text[:300]}"

        legacy = legacy_session_body(instructions, chosen_voice, output)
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
            }
        raise RealtimeError(
            f"OpenAI client secret failed ({first_error}) / legacy "
            f"{resp.status_code}: {resp.text[:300]}"
        )


async def chat_reply(instructions: str, messages: list[dict[str, str]], *,
                     model: Optional[str] = None, max_tokens: Optional[int] = None,
                     temperature: float = 0.85) -> dict[str, Any]:
    """One typed turn from the text model: the master's instructions, the talk so far.

    The Realtime API is built for speech and answers best in that register; a
    typed reading is where a full text model earns its keep — it can hold the
    whole chart and reason over the four moves before it writes three sentences.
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
        "audio_chunks": audio_chunks,
        "transcript": transcript.strip()[:400],
        "error": error,
        "elapsed_sec": round(time.time() - started, 2),
    }


async def generate_report(chart: dict[str, Any], transcript: str,
                          reader: Optional[dict[str, Any]] = None) -> Optional[dict[str, Any]]:
    """Ask the report model for the written English report (JSON), in the reader's voice."""
    if not configured():
        return None
    from prompts import build_report_prompt, build_report_system

    body = {
        "model": REPORT_MODEL,
        "temperature": 0.8,
        "max_tokens": 2600,
        "response_format": {"type": "json_object"},
        "messages": [
            {"role": "system", "content": build_report_system(reader)},
            {"role": "user", "content": build_report_prompt(chart, transcript)},
        ],
    }
    try:
        async with httpx.AsyncClient(timeout=httpx.Timeout(60.0, connect=10.0)) as client:
            resp = await client.post(f"{OPENAI_BASE}/chat/completions", headers=_headers(), json=body)
        if resp.status_code >= 400:
            log.warning("Report model error %s: %s", resp.status_code, resp.text[:300])
            return None
        content = resp.json()["choices"][0]["message"]["content"]
        data = json.loads(content)
        if not isinstance(data, dict) or not data.get("sections"):
            return None
        sections = []
        for item in data.get("sections", []):
            if isinstance(item, dict) and item.get("heading") and item.get("body"):
                sections.append({"heading": str(item["heading"])[:120],
                                 "body": str(item["body"]).strip()})
        if not sections:
            return None
        data["sections"] = sections
        data["headline"] = str(data.get("headline") or "")[:120]
        data["summary"] = str(data.get("summary") or "")
        data["generated_by"] = "model"
        return data
    except Exception as exc:  # network, parse, shape
        log.warning("Report generation failed: %s", exc)
        return None
