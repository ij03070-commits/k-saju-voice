"""One reader, every language: the reading answers in the language it is asked in.

The owner opened the live service, typed in Korean, and got English back — "한글은
안되네" — then approved the change: a global service that still opens in English,
but the moment the seeker writes or speaks Korean it answers in warm, plain
Korean and stays there. The rules were `English only: never answer in Korean`;
these tests hold the new rule, in every prompt that is spoken or typed, and the
shape it must keep in Korean: two or three easy sentences, the ordinary Korean a
reader speaks, the chart's own term and number, never 당신.

On 2026-12-25 the owner widened it ("고처. 그리고 챗도 그렇게 되는거지?"): the same
rule now holds for every language — Spanish, Portuguese, French, Turkish,
Indonesian, German, Japanese and any other — in the chat, the voice, the free
60-second rooms and the written report, which is written in the language the
reading was held in.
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
    # Its first line still opens in English, and says when it turns — to Korean,
    # or to whatever language the seeker actually speaks.
    opening = flat(prompts.build_demo_opening(None, prompts.demo_hook(chart), chart))
    assert "English by default — and Korean once they have spoken Korean" in opening
    assert "Spanish once they speak Spanish" in opening
    assert "whatever language they use" in opening
    # The two timed cues are self-contained instructions, so they carry it as well.
    cues = prompts.demo_cues(chart)
    for step in ("step2", "step3"):
        assert "Korean if they spoke Korean" in flat(cues[step]), step
        assert "Spanish if they spoke Spanish" in flat(cues[step]), step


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


def test_the_intake_tells_the_visitor_they_can_write_in_their_language():
    from pathlib import Path

    consult = flat((Path(__file__).resolve().parent.parent / "templates/consult.html")
                   .read_text(encoding="utf-8"))
    assert "in English by default, and in Korean, Spanish" in consult
    assert "whichever language you write or speak to it in" in consult


# ---------------------------------------------------------------------------
# 2026-12-25 — the rule widens from two languages to every language
# ---------------------------------------------------------------------------

WIDENED = ("Spanish", "Portuguese", "French", "Turkish", "Indonesian", "German", "Japanese")


def test_the_paid_reading_answers_in_every_language_not_only_two(birth_payload):
    text = flat(prompts.build_master_instructions(chart_of(birth_payload)))
    assert "That holds for every language, not only those two" in text
    for lang in WIDENED:
        assert lang in text, lang
    assert "any other language" in text
    assert "never slip back into English because the chart below is written in English" in text
    # The hanja and the elements are said the way that language's own reader
    # says them, glossed in the same breath — never an English aside.
    assert "with the hanja (辛, 寅, 丁未年)" in text
    assert "never an English aside" in text
    # The legal bound and the verdict-first rule are untouched by the widening.
    assert "Never dodge, in any language" in text
    assert "never guaranteed, no medical, legal or financial advice" in text
    assert "the FIRST sentence is the answer" in text


def test_the_free_chat_voice_and_continuation_carry_every_language(birth_payload):
    chart = chart_of(birth_payload)
    demo_chat = flat(prompts.build_demo_chat_instructions(chart, question="¿voy a cambiar de trabajo?"))
    assert "in any other language keep the same three beats" in demo_chat
    assert "answer in the language the visitor wrote in" in demo_chat
    follow = flat(prompts.build_demo_chat_instructions(chart, question="y en marzo?", follow_up=True))
    assert "the same weight in the language they wrote in" in follow
    demo = flat(prompts.build_demo_instructions(chart))
    assert "Answer in the language they speak or write" in demo
    assert "Korean, Spanish, Portuguese, French, Turkish, Indonesian, German, Japanese" in demo
    for opening in (prompts.build_continuation_opening(), prompts.build_resume_opening()):
        assert "English, Korean, Spanish" in flat(opening)
        assert "Japanese or any other" in flat(opening)
    # The length lines say how long a reading in another language is.
    assert "about 180 to 350 words in it" in flat(prompts.LENGTH_RULE_DEEP)
    assert "about 70 to 140 words in that language" in flat(prompts.LENGTH_RULE)


def test_the_report_is_written_in_the_language_the_reading_was_held_in(birth_payload):
    system = flat(prompts.build_report_system())
    assert "in the language the reading was held in" in system
    for lang in WIDENED + ("Korean",):
        assert lang in system, lang
    assert "Keep the section headings and JSON keys exactly as written below in English" in system
    # 2027-01-02 (도사급 9점 마감): the four life lines sit inside the In daily life block
    # of Work, Money, Love and Health, so the language rule names that block.
    assert "the four life lines inside the In daily life block of Work, Money, Love and Health" in system
    assert "that language's words for Work, Money, Love and Health" in system
    user = flat(prompts.build_report_prompt(chart_of(birth_payload), "Seeker: ¿me va a ir bien?"))
    assert "in the language the reading was held in" in user
    assert "The fixed headings and JSON keys stay exactly in English" in user
    # The headings the page reads are still the English ones the parser matches.
    for spec in prompts.REPORT_SECTIONS:
        if spec.get("heading"):
            assert spec["heading"] in prompts.REPORT_SYSTEM


def test_the_speech_model_speaks_whatever_language_the_seeker_uses():
    import realtime

    assert "Korean or English — whichever" not in realtime.TTS_INSTRUCTIONS
    assert "Speak in whichever language the person does" in realtime.TTS_INSTRUCTIONS
    assert "Spanish, Portuguese, French, Turkish, Indonesian, German, Japanese" in realtime.TTS_INSTRUCTIONS
    # The one-shot transcriber no longer names Korean alone as the language heard.
    src = (__import__("pathlib").Path(__file__).resolve().parent.parent / "realtime.py").read_text(encoding="utf-8")
    assert "whatever language the speaker uses" in src


def test_the_site_says_the_reading_comes_in_your_language(client):
    from pathlib import Path

    body = client.get("/").text
    assert "Speak, chat and read your report in" in body
    assert "English, Español, Português, Français, Türkçe, Bahasa Indonesia" in body
    assert "in your language" in body
    guide = flat((Path(__file__).resolve().parent.parent / "templates" / "_checkout_guide.html")
                 .read_text(encoding="utf-8"))
    assert "In your language." in guide
    assert "in the language you use" in guide


def test_the_legal_pages_and_report_footer_say_your_language(client):
    import re
    from pathlib import Path

    for path in ("/privacy", "/terms"):
        body = client.get(path).text
        assert "in your language" in body, path
        assert "English by default" in body, path
        assert not re.search(r"\bin English\b", body), path
    report_tpl = (Path(__file__).resolve().parent.parent / "templates" / "report.html")
    text = report_tpl.read_text(encoding="utf-8")
    assert "Four Pillars of Destiny, read in your language" in text
    assert "read in English" not in text
