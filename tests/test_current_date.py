"""The reading knows what day it is, and what "next year" means.

A speech model and a text model both answer from a training cut-off: asked
plainly, the live reader said next year was 2025 (乙巳) and today was a day in
2024. Every prompt that answers now opens on the date in Seoul.
"""

from __future__ import annotations

import uuid
from datetime import date

import prompts
import saju


def chart_of(payload) -> dict:
    return saju.build_chart(saju.BirthInput.from_dict(dict(payload)))


def test_the_date_is_seouls_and_computed_at_call_time():
    today = prompts.today_seoul()
    block = prompts.date_context(today=today)
    assert block.startswith("# Today")
    assert today.isoformat() in block
    assert "Asia/Seoul" in block
    assert prompts.date_context() == prompts.date_context(today=prompts.today_seoul())


def test_this_year_and_next_year_carry_their_pillars():
    block = prompts.date_context(today=date(2026, 12, 11))
    assert "This year is 2026, 丙午" in block
    assert "next year is 2027, 丁未 — the Fire Goat" in block
    assert "never 2025 or 2026" in block
    assert "The 2027 block below is that same next year." in block
    assert prompts.year_pillar(2028)["hanja"] == "戊申"


def test_next_year_follows_the_calendar_when_the_year_turns():
    after = prompts.date_context(today=date(2027, 1, 5))
    assert "next year is 2028, 戊申" in after
    assert "use it only when they ask about 2027" in after


def test_every_prompt_that_answers_carries_today(birth_payload):
    chart = chart_of(birth_payload)
    cues = prompts.demo_cues(chart)
    built = [prompts.build_master_instructions(chart),
             prompts.build_demo_instructions(chart),
             prompts.build_continuation_instructions(chart, turns=[]),
             prompts.build_report_system(), cues["step2"], cues["step3"]]
    for text in built:
        assert "# Today" in text
        assert prompts.today_seoul().isoformat() in text
        assert "{today}" not in text


def test_the_voice_room_gets_it_too(app_module, birth_payload):
    session = {"kind": "paid", "chart": chart_of(birth_payload), "reader_id": "",
               "extensions": 0}
    text = app_module._voice_brain_instructions(session, [])
    assert "# Today" in text
    # "Next year" is read off the calendar on the day the room opens.
    next_year = prompts.today_seoul().year + 1
    assert f"next year is {next_year}, {prompts.year_pillar(next_year)['hanja']}" in text


def test_the_prompts_still_fit_their_model(birth_payload):
    chart = chart_of(birth_payload)
    assert len(prompts.build_master_instructions(chart)) <= prompts.PROMPT_CHAR_CEILING
    assert len(prompts.build_demo_instructions(chart)) <= prompts.PROMPT_CHAR_CEILING


def test_a_typed_turn_is_told_what_next_year_means(client, app_module, monkeypatch,
                                                   birth_payload):
    box: dict = {}
    monkeypatch.setattr(app_module.realtime, "configured", lambda: True)
    token = app_module.store.create_session(
        kind="paid", email="date@example.com", order_id="sale_" + uuid.uuid4().hex[:8])["token"]
    started = client.post("/api/consult/start",
                          json={"token": token, "entry_mode": "chat", "birth": birth_payload})
    assert started.status_code == 200

    async def reply(instructions, messages, **kwargs):
        box["instructions"] = instructions
        return {"text": "내년은 2027년 정미년입니다.", "model": "gpt-4.1", "usage": {}}

    monkeypatch.setattr(app_module.realtime, "chat_reply", reply)
    turn = client.post("/api/consult/chat",
                       json={"session_id": started.json()["session_id"],
                             "message": "내년이 몇 년도야?"})
    assert turn.status_code == 200, turn.text
    assert "# Today" in box["instructions"]
    next_year = prompts.today_seoul().year + 1
    assert f"next year is {next_year}, {prompts.year_pillar(next_year)['hanja']}" in box["instructions"]

