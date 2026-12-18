"""One reader, two languages: the reading answers in the language it is asked in.

The owner opened the live service, typed in Korean, and got English back — "한글은
안되네" — then approved the change: a global service that still opens in English,
but the moment the seeker writes or speaks Korean it answers in warm, plain
Korean and stays there. The rules were `English only: never answer in Korean`;
these tests hold the new rule, in every prompt that is spoken or typed, and the
shape it must keep in Korean: two or three easy sentences, the ordinary Korean a
reader speaks, the chart's own term and number, never 당신.
"""

from __future__ import annotations

import uuid

import prompts
import saju


def chart_of(payload, concern: str = "general"):
    return saju.build_chart(saju.BirthInput.from_dict(dict(payload, concern=concern)))


def flat(text: str) -> str:
    return " ".join(text.split())


def every_spoken_prompt(chart) -> str:
    """Every instruction the model can be handed, in one string."""
    cues = prompts.demo_cues(chart)
    return flat("\n\n".join([
        prompts.MASTER_INSTRUCTIONS,
        prompts.DEMO_NOTE,
        prompts.GREETING_INSTRUCTION,
        prompts.build_greeting_instruction(None, chart),
        prompts.build_greeting_instruction(),
        prompts.build_demo_instructions(chart),
        prompts.build_demo_opening(None, prompts.demo_hook(chart), chart),
        prompts.build_chat_opening(chart),
        prompts.build_continuation_opening(),
        prompts.build_resume_opening(),
        prompts.build_continuation_instructions(
            chart, turns=[{"role": "seeker", "text": "올해 이직해도 될까요?"}]),
        cues["step2"],
        cues["step3"],
    ]))


# ---------------------------------------------------------------------------
# The old wall is gone
# ---------------------------------------------------------------------------

def test_no_prompt_forbids_korean_any_more(birth_payload):
    text = every_spoken_prompt(chart_of(birth_payload))
    for old in ("English only", "never answer in Korean", "speaking English",
                "English, in two short spoken"):
        assert old not in text, old


# ---------------------------------------------------------------------------
# The rule itself, in each prompt
# ---------------------------------------------------------------------------

def test_the_paid_reading_answers_in_the_language_it_is_asked_in(birth_payload):
    chart = chart_of(birth_payload)
    text = flat(prompts.build_master_instructions(chart))
    # English is still the default; Korean is opened, not merely tolerated.
    assert "Their language is yours: English by default" in text
    assert "once they speak or write Korean" in text
    assert "plain Korean 존댓말" in text
    assert "until they switch back" in text
    # The Korean answer keeps the plain-speaking rule: two or three easy
    # sentences, the term as a Korean reader says it with its number, no stiff
    # pronoun, no second hello.
    assert "three to five easy sentences" in text
    assert "경금(庚), 정관, 합" in text
    assert "화 3개, 수 0개" in text
    assert "never 당신" in text
    assert "never a second introduction" in text
    # The example answer is not a phrase to lift: the Korean rule points at this
    # chart's own day image, never at a worked example.
    assert "차가운 강철" not in text.split("# What good sounds like")[0]
    # And the everyday language of the reading is unchanged: the long reading's own
    # length line, which every room is written with now.
    assert "180 to 350 English words" in text and "700 to 1,300 Korean characters" in text


def test_the_free_minute_follows_the_seeker_too(birth_payload):
    chart = chart_of(birth_payload)
    demo = flat(prompts.build_demo_instructions(chart))
    assert "Their language is yours: English by default" in demo
    # Its first line still opens in English, and says when it turns.
    opening = flat(prompts.build_demo_opening(None, prompts.demo_hook(chart), chart))
    assert "English, or Korean once they have spoken Korean" in opening
    # The two timed cues are self-contained instructions, so they carry it as well.
    cues = prompts.demo_cues(chart)
    for step in ("step2", "step3"):
        assert "Korean if they spoke Korean" in flat(cues[step]), step


def test_the_paid_greeting_opens_in_english_and_hands_the_language_over(birth_payload):
    text = flat(prompts.build_greeting_instruction(None, chart_of(birth_payload)))
    assert "ONE short spoken sentence" in text
    assert "what would you like to know?" in text
    assert "the moment they speak or write Korean, plain warm Korean" in text
    # The module constant older imports use says the same thing.
    assert "Korean if that is the language they came in with" in flat(prompts.GREETING_INSTRUCTION)


def test_the_continuation_and_the_return_keep_the_language_of_the_thread():
    assert "In the language they have been using" in flat(prompts.build_continuation_opening())
    assert "In the language they have been using" in flat(prompts.build_resume_opening())


# ---------------------------------------------------------------------------
# The wire: a Korean question reaches gpt-4o with the Korean rule attached
# ---------------------------------------------------------------------------

def test_a_korean_question_goes_to_the_text_model_carrying_the_korean_rule(
        client, app_module, monkeypatch, birth_payload):
    box: dict = {}

    async def reply(instructions, messages, *, model=None, max_tokens=None, temperature=0.85):
        box["instructions"] = instructions
        box["messages"] = messages
        return {"text": "올해 하반기는 불 기운이 세서 움직이고 싶은 마음이 클 거예요. "
                        "다만 7월 7일이 지나기 전에는 큰 결정을 미루는 편이 좋아요.",
                "model": "gpt-4o", "usage": {"total_tokens": 900}}

    monkeypatch.setattr(app_module.realtime, "configured", lambda: True)
    monkeypatch.setattr(app_module.realtime, "chat_reply", reply)
    session = app_module.store.create_session(
        kind="paid", email="korean@example.com", order_id="sale_ko_" + uuid.uuid4().hex[:8])
    started = client.post("/api/consult/start",
                         json={"token": session["token"], "name": "",
                               "entry_mode": "chat", "birth": birth_payload})
    assert started.status_code == 200

    question = "올해 하반기에 이직해도 될까요?"
    turn = client.post("/api/consult/chat",
                      json={"session_id": started.json()["session_id"], "message": question})
    assert turn.status_code == 200
    # The Korean question is the last thing the model sees...
    assert box["messages"][-1] == {"role": "user", "content": question}
    # ...with the rule that lets it answer in Korean, and nothing forbidding it.
    assert "Their language is yours" in box["instructions"]
    assert "English only" not in box["instructions"]
    assert len(box["instructions"]) <= prompts.PROMPT_CHAR_CEILING
    # The typed room shows what the model returned, untranslated.
    assert turn.json()["reply"].startswith("올해 하반기는")


def test_the_intake_tells_the_visitor_they_can_write_in_korean():
    from pathlib import Path

    consult = flat((Path(__file__).resolve().parent.parent / "templates/consult.html")
                   .read_text(encoding="utf-8"))
    assert "in English, or in Korean if that is how you talk to it" in consult
