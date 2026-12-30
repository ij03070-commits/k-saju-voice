"""API tests: chart preview, one-time tokens, webhook, report, health."""

from __future__ import annotations

import hashlib
import hmac
import json
import time
from datetime import timedelta
from urllib.parse import urlencode
from xml.etree import ElementTree

import pytest


def mock_secret(monkeypatch, app_module):
    monkeypatch.setattr(app_module.realtime, "configured", lambda: True)

    async def fake_create(instructions, max_seconds=300, voice=None, modalities=None, create_response=False):
        assert "THE SEEKER'S CHART" in instructions
        return {"client_secret": "ek_test_123", "expires_at": 0,
                "model": "gpt-realtime-2.1", "voice": voice or "marin",
                "ttl_seconds": max_seconds + 180, "endpoint": "client_secrets"}
    monkeypatch.setattr(app_module.realtime, "create_client_secret", fake_create)


def mock_report(monkeypatch, app_module, payload=None):
    async def fake_report(chart, transcript, reader=None):
        return payload or {
            "headline": "A chart of quiet metal",
            "summary": "Your day master is Yang Metal, clear and steady.",
            "sections": [
                {"heading": "Your Four Pillars", "body": "庚午 庚辰 庚午 癸未."},
                {"heading": "Who You Are at the Core", "body": "Steady, exacting, warm underneath."},
            ],
            "generated_by": "model",
        }
    monkeypatch.setattr(app_module.realtime, "generate_report", fake_report)


def demo_token(client) -> str:
    """The token a free preview link hands to its room (the link carries mode=chat)."""
    response = client.get("/demo-room?mode=chat&dob=1990-05-14", follow_redirects=False)
    assert response.status_code == 303
    return response.headers["location"].split("token=")[1].split("&")[0]


def fake_chat(monkeypatch, app_module, box: dict):
    """The text model, stubbed: the demo preview answers without a network call."""
    async def reply(instructions, messages, *, model=None, max_tokens=None, temperature=0.85):
        box["calls"] = box.get("calls", 0) + 1
        box["instructions"] = instructions
        box["messages"] = messages
        return {"text": "Your 庚 metal reads the move clearly.", "model": "gpt-4o",
                "usage": {"total_tokens": 900}}
    monkeypatch.setattr(app_module.realtime, "chat_reply", reply)


def start_session(client, token, birth_payload):
    return client.post("/api/consult/start",
                       json={"token": token, "name": "Mina", "email": "mina@example.com",
                             "birth": birth_payload})


def test_landing_page(client):
    response = client.get("/")
    assert response.status_code == 200
    assert "Your <em>K-Saju</em>" in response.text
    assert "$4.99" in response.text
    assert "Master Haneul" in response.text


def test_landing_leads_with_the_k_saju_difference(client):
    """The hero must say, up top, what no static-PDF competitor offers."""
    body = client.get("/").text
    assert "Authentic K-Saju" in body
    assert "Not a static PDF" in body
    assert "five-minute voice conversation" in body
    assert "in your language" in body
    assert "interrupt" in body and "follow-up questions" in body
    assert "No subscription" in body
    assert "$4.99 once" in body


def test_landing_grounds_k_saju_in_the_korean_calendar(client):
    """Authenticity is the calculation basis, stated plainly — no invented history."""
    body = client.get("/").text
    assert "KASI" in body
    assert "minute-level" in body
    assert "Korean lunar calendar" in body
    assert "Chinese BaZi" in body
    assert "manse-ryeok" in body
    # No historical overclaiming.
    assert "invented" not in body.lower()


def test_landing_has_the_first_screen_free_chart_calculator(client):
    body = client.get("/").text
    assert 'id="chartForm"' in body                      # the calculator lives on the first screen
    assert 'id="chart"' in body and 'class="hero' in body
    assert "Free K-Saju chart" in body
    assert "See My Free 2027 Chart →" in body
    assert 'id="chartResult"' in body
    assert 'id="timeKnown"' in body                      # birth time may be unknown
    assert 'data-calendar="lunar"' in body                # Korean lunar input, in the open
    assert 'id="email"' not in body                     # no email wall before the chart
    assert "free, no signup" in body                    # the free promise is still made first
    # The quieter door: one typed question, no microphone — never a free minute.
    # Its address is built from the date on the page, so the HTML holds no /demo link.
    assert 'id="chartChatCta" href="#chart" data-demo-door' in body
    assert "1-minute" not in body and "free minute" not in body
    assert "Sit with me for five minutes — $4.99" in body
    for topic in ("Overall", "Love", "Career", "Wealth", "Health"):
        assert f'>{topic}</button>' in body, topic        # Focus / Topic chips
    assert 'id="chartFocus"' in body


def test_free_chart_carries_the_chosen_focus(client, birth_payload):
    """The topic picked on the landing page reaches the chart response as its label."""
    payload = dict(birth_payload, concern="love")
    data = client.post("/api/chart-preview", json={"birth": payload}).json()
    assert data["concern_label"] == "Love & relationships"
    assert data["chart"]["input"]["concern"] == "love"


# ---------------------------------------------------------------------------
# 2027 New Year (丁未年)
# ---------------------------------------------------------------------------

def test_landing_offers_the_2027_new_year_topic(client):
    body = client.get("/").text
    assert 'data-concern="new_year"' in body
    assert ">2027 New Year</button>" in body
    assert "2027 New Year (丁未年)" in body
    assert "Includes 2027 (丁未年) New Year outlook" in body
    # The seasonal topic sits in front of the other chips.
    assert body.index('data-concern="new_year"') < body.index('data-concern="general"')


def test_free_chart_carries_the_2027_new_year_focus(client, birth_payload):
    for concern in ("new_year", "new-year", "newyear"):
        data = client.post("/api/chart-preview",
                           json={"birth": dict(birth_payload, concern=concern)}).json()
        assert data["concern_label"] == "2027 New Year (丁未年)"
        assert data["chart"]["input"]["concern"] == "new_year"


def test_2027_year_pillar_is_read_against_the_chart(birth_payload):
    import saju

    chart = saju.build_chart(saju.BirthInput.from_dict(dict(birth_payload, concern="new_year")))
    year = saju.sewoon(2027, chart)
    assert year["hanja"] == "丁未" and year["korean"] == "정미"
    assert year["stem_element"] == "Fire" and year["branch_element"] == "Earth"
    assert year["animal"] == "Goat" and year["cycle_number"] == 44
    # The saju year turns at Ipchun, not on 1 January.
    assert year["ipchun"].startswith("2027-02-04")
    # 丁 (Yin Fire) against a 庚 (Yang Metal) day master is 정관 / Direct Officer.
    assert year["ten_god"]["korean"] == "정관"
    assert year["ten_god"]["english"] == "Direct Officer"
    # 未 meets this chart's branches: 午六合, 辰 nothing, 午六合, 未伏吟.
    assert any("六合" in item for item in year["branch_relations"]["day"])
    assert any("伏吟" in item for item in year["branch_relations"]["hour"])
    assert year["branch_relations"]["month"] == []
    # Fire and Earth are both present here, so the year tops up rather than fills a gap.
    assert year["element_support"]["Fire"]["count"] == 2
    assert year["element_support"]["Earth"]["state"] == "present"


def test_master_instructions_carry_the_2027_year_pillar(birth_payload):
    import prompts
    import saju

    chart = saju.build_chart(saju.BirthInput.from_dict(dict(birth_payload, concern="new_year")))
    instructions = prompts.build_master_instructions(chart)
    assert "THE 2027 YEAR PILLAR" in instructions
    assert "丁未" in instructions and "정미" in instructions
    assert "Direct Officer" in instructions
    assert "Ipchun" in instructions and "2027-02-04" in instructions
    assert "丁未年" in instructions


def test_master_instructions_keep_the_legal_guardrails(birth_payload):
    """The live voice prompt itself must refuse professional advice and handle crisis safely."""
    import prompts
    import saju

    chart = saju.build_chart(saju.BirthInput.from_dict(birth_payload))
    instructions = prompts.build_master_instructions(chart)
    assert "not a licensed" in instructions
    assert "Never say the reading is \"accurate\", \"guaranteed\"" in instructions
    assert "self-harm" in instructions and "emergency services" in instructions
    assert "under 18" in instructions
    assert "no prediction of death" in instructions.lower()
    report_rules = prompts.build_report_system()
    assert "licensed professional opinion" in report_rules
    assert "Never claim accuracy" in report_rules


def test_landing_puts_the_ai_and_final_sale_notice_beside_the_offer(client, app_module, monkeypatch):
    """The disclaimers must sit with the buy buttons, not only in the footer."""
    monkeypatch.setattr(app_module, "GUMROAD_CHECKOUT_URL",
                        "https://kfortune.gumroad.com/l/ksaju")
    monkeypatch.setattr(app_module, "PAYMENT_PROVIDER", "gumroad")
    body = client.get("/").text
    assert body.count("AI Cultural &amp; Self-Reflection Guide") >= 3
    assert "not licensed medical, legal, financial" in body
    assert "Instant digital AI session · 7-day money-back guarantee" in " ".join(body.split())
    assert "No outcome is guaranteed" in body
    lowered = body.lower()
    for claim in ("guaranteed accuracy", "predicts your exact", "guaranteed future"):
        assert claim not in lowered


def test_demo_upsell_carries_the_same_notices(client, app_module, monkeypatch):
    monkeypatch.setattr(app_module, "GUMROAD_CHECKOUT_URL",
                        "https://kfortune.gumroad.com/l/ksaju")
    monkeypatch.setattr(app_module, "PAYMENT_PROVIDER", "gumroad")
    token = demo_token(client)
    page = client.get(f"/start?token={token}").text
    assert "AI Cultural &amp; Self-Reflection Guide" in page
    assert "not licensed medical, legal, financial or mental health advice" in page
    assert "Instant digital AI session · 7-day money-back guarantee" in " ".join(page.split())


def test_report_prompt_and_fallback_read_the_new_year(birth_payload):
    import prompts
    import saju

    chart = saju.build_chart(saju.BirthInput.from_dict(dict(birth_payload, concern="new_year")))
    assert "2027 New Year (丁未年)" in prompts.build_report_prompt(chart, "")

    report = prompts.fallback_report(chart, "")
    headings = [section["heading"] for section in report["sections"]]
    assert "2027 New Year (丁未年)" in headings
    body = next(s["body"] for s in report["sections"] if s["heading"] == "2027 New Year (丁未年)")
    assert "丁未" in body and "Ipchun" in body
    assert "Direct Officer" in body
    assert report["headline"].startswith("2027 丁未")


def test_consult_page_offers_the_2027_new_year(client):
    token = demo_token(client)
    page = client.get(f"/start?token={token}")
    assert page.status_code == 200
    assert '<option value="new_year">2027 New Year (丁未年) — the year ahead</option>' in page.text


def test_consult_room_offers_a_way_home_at_the_top(client):
    """Deep in a reading, the front page is one visible press away."""
    token = demo_token(client)
    body = client.get(f"/start?token={token}").text
    header = body.split('<header class="room-top">', 1)[1].split("</header>", 1)[0]
    assert 'id="homeBtn"' in header
    assert 'href="/"' in header                 # the home page, not a hash
    assert "> Home</a>" in header or "Home</a>" in header
    # the logo still goes home and End reading is still beside it
    assert '<a class="brand" href="/">' in header
    assert 'id="endBtn"' in header


def test_home_leaves_the_room_without_the_exit_prompt(client):
    """The Home button and the K·SAJU mark are not slips, so no beforeunload
    question stands between them and the front page — but a reload, the back
    button or a closed tab still ask first."""
    script = client.get("/static/consult.js").text
    assert "function leaveForHome" in script
    assert 'const homeBtn = $("#homeBtn")' in script
    assert 'homeBtn.addEventListener("click", leaveForHome)' in script
    assert 'const homeBrand = $(".room-top .brand")' in script
    assert 'homeBrand.addEventListener("click", leaveForHome)' in script

    leave = script.split("function leaveForHome", 1)[1].split("window.location.href", 1)
    assert leave, "the way home has to end in a navigation"
    body, tail = leave[0], leave[1]
    assert "state.leavingHome = true" in body    # the flag the guard reads
    assert "beatNow()" in body                    # the minutes spoken are reported
    assert 'window.location.href' in script.split("function leaveForHome", 1)[1]
    assert "/" in tail.split(";", 1)[0] or "getAttribute" in tail.split(";", 1)[0]

    guard = script.split('addEventListener("beforeunload"', 1)[1].split("});", 1)[0]
    assert "state.leavingHome" in guard
    assert "!state.connected" in guard            # the guard itself is kept
    assert "Leaving" in script or "still open" in guard


def test_health_lists_the_new_year_topic(client):
    data = client.get("/health").json()
    assert "new_year" in data["saju"]["concerns"]
    assert data["saju"]["sewoon"] == ["丁未"]


def test_chart_preview_endpoint_calculates_without_openai(client, birth_payload):
    response = client.post("/api/chart-preview", json={"birth": birth_payload})
    assert response.status_code == 200
    data = response.json()
    chart = data["chart"]
    assert chart["four_pillars"] == "庚午 庚辰 庚午 癸未"
    assert chart["day_master"]["element"] == "Metal"
    assert chart["day_master"]["yin_yang"] == "Yang"
    assert chart["month_jeol"]["english"] and chart["month_jeol"]["name"]
    assert sum(chart["element_percent"].values()) == pytest.approx(100, abs=0.2)
    assert data["summary"]


def test_chart_preview_endpoint_rejects_bad_input(client):
    bad = {"calendar": "solar", "year": 1990, "month": 2, "day": 31, "time_known": False}
    assert client.post("/api/chart-preview", json={"birth": bad}).status_code == 400
    future = {"calendar": "solar", "year": 2099, "month": 1, "day": 1, "time_known": False}
    assert client.post("/api/chart-preview", json={"birth": future}).status_code == 400


def test_landing_shows_the_sample_written_report(client):
    body = client.get("/").text
    assert "Sample Written Report" in body
    assert "What you keep forever" in body
    assert "Four Pillars" in body
    assert "Element balance" in body
    # The one sample chart is the engine-built 18 May 1992, London chart.
    assert "壬申" in body and "甲午" in body
    assert "Master Haneul" in body
    assert "Core reflection" in body


def test_chart_actions_appear_below_the_result(client, app_module, monkeypatch):
    monkeypatch.setattr(app_module, "GUMROAD_CHECKOUT_URL",
                        "https://kfortune.gumroad.com/l/ksaju")
    monkeypatch.setattr(app_module, "PAYMENT_PROVIDER", "gumroad")
    body = client.get("/").text
    assert 'class="chart-cta"' in body
    assert 'id="chartHook"' in body
    # The only free door under the gold button is the typed question — no minute.
    # The door is built by the page from the date typed, never a bare /demo link.
    assert 'id="chartChatCta" href="#chart" data-demo-door' in body
    assert "1-min" not in body and "free minute" not in body
    assert "Sit with me for five minutes" in body
    assert "https://kfortune.gumroad.com/l/ksaju" in body


def test_landing_states_the_k_culture_reason_in_the_first_screen(client):
    """What makes the Korean reading desirable, said up front and without invention."""
    body = client.get("/").text
    assert "What Koreans check" in body
    assert "before a big move" in body
    assert "10 K-culture AI readers" in body
    assert "Seoul storyteller" in body and "K-drama romance" in body and "hanok sage" in body
    assert "Not Chinese BaZi" in body
    assert "4 February 2027, 10:46 KST" in body
    assert "about two coffees" in body
    assert "Or skip the chart" in body


def test_landing_has_a_phone_buy_bar(client, app_module, monkeypatch):
    """On a 390px screen the price and the two doors stay within reach."""
    monkeypatch.setattr(app_module, "GUMROAD_CHECKOUT_URL",
                        "https://kfortune.gumroad.com/l/ksaju?wanted=true")
    monkeypatch.setattr(app_module, "PAYMENT_PROVIDER", "gumroad")
    body = client.get("/").text
    assert 'class="mobile-buybar"' in body
    assert "Book my reading" in body
    assert "AI guide · once · 7-day money-back" in body
    bar = body[body.index('class="mobile-buybar"'):]
    assert "https://kfortune.gumroad.com/l/ksaju?wanted=true" in bar[:1200]


def test_chart_preview_returns_a_personalised_hook(client, birth_payload):
    """The free result says what 2027 does to this chart, from calculated data only."""
    data = client.post("/api/chart-preview",
                       json={"birth": dict(birth_payload, concern="new_year")}).json()
    hook = data["hook"]
    assert isinstance(hook, list) and len(hook) == 2
    assert hook[0].startswith("2027 arrives as 丁未")
    assert "Direct Officer" in hook[0] and "庚 Geng" in hook[0]
    assert "Fire" in hook[1]
    assert "Day branch 午" in hook[1]                 # the Goat's 六合 with the day branch
    assert "prediction" not in " ".join(hook).lower()


def test_chart_preview(client, birth_payload):
    response = client.post("/api/chart", json={"birth": birth_payload})
    assert response.status_code == 200
    data = response.json()
    assert data["chart"]["four_pillars"] == "庚午 庚辰 庚午 癸未"
    assert data["chart"]["day_master"]["element"] == "Metal"
    assert data["concern_label"] == "Love & relationships"


def test_chart_preview_rejects_bad_input(client):
    bad = {"calendar": "solar", "year": 1990, "month": 2, "day": 31, "time_known": False}
    response = client.post("/api/chart", json={"birth": bad})
    assert response.status_code == 400
    assert "date" in response.json()["detail"].lower()

    future = {"calendar": "solar", "year": 2099, "month": 1, "day": 1, "time_known": False}
    assert client.post("/api/chart", json={"birth": future}).status_code == 400


def test_the_free_preview_is_sixty_seconds_of_typed_chat(client, app_module, birth_payload,
                                                         monkeypatch):
    """The free room is a chat room: no Realtime secret, sixty seconds from the first question.

    Inside that minute there is no question limit, and the link still opens once:
    the session it opened comes back — with the answers already given — rather
    than dying at "this link has already started".
    """
    mock_secret(monkeypatch, app_module)
    box: dict = {}
    fake_chat(monkeypatch, app_module, box)
    token = demo_token(client)
    page = client.get(f"/start?token={token}")
    assert page.status_code == 200
    assert "Your free 60-second chat with" in page.text
    assert "Free chat preview" in page.text and "No mic" in page.text

    first = start_session(client, token, birth_payload)
    assert first.status_code == 200
    body = first.json()
    assert body["client_secret"] == ""            # no Realtime session for a demo
    assert body["chat"] is True and body["demo_chat"] is True
    assert body["max_seconds"] == 60
    assert body["chat_seconds"] == 60 and 58 <= body["seconds_left"] <= 60
    assert body["chart"]["four_pillars"] == "庚午 庚辰 庚午 癸未"
    assert body["chat_opening"].startswith("Hi, I'm")

    # The minute is the meter: the first question opens it, and the questions
    # after it inside the same minute are answered too.
    turn = client.post("/api/consult/chat",
                       json={"session_id": body["session_id"], "message": "Will I move?",
                             "turns": [{"role": "master", "text": body["chat_opening"]}]})
    assert turn.status_code == 200
    answered = turn.json()
    assert answered["locked"] is False and 58 <= answered["seconds_left"] <= 60
    assert answered["chat_seconds"] == 60
    again = client.post("/api/consult/chat",
                        json={"session_id": body["session_id"], "message": "And money?",
                              "turns": [{"role": "seeker", "text": "Will I move?"},
                                        {"role": "master", "text": answered["reply"]},
                                        {"role": "seeker", "text": "And money?"}]})
    assert again.status_code == 200            # no question count inside the minute
    assert box["calls"] == 2                    # one model call a question, no more
    # The follow-up is written by the free minute's follow-up note, not by the
    # first answer's shape, so the minute is not spent on three paragraphs again.
    assert "A FOLLOW-UP INSIDE THE SAME FREE MINUTE" in box["instructions"]

    # The claim itself is still one-time, but the link re-opens on the thread.
    second = start_session(client, token, birth_payload)
    assert second.status_code == 409
    revisit = client.get(f"/start?token={token}")
    assert revisit.status_code == 200
    assert "Will I move?" in revisit.text                  # the questions are kept
    assert 'id="demoChatCard"' in revisit.text             # and so is the card


def test_a_question_typed_at_the_last_second_still_lands(client, app_module, monkeypatch,
                                                        birth_payload):
    """A question written at second 59 is answered, and the card opens under it.

    The minute is spent the moment its last second is, but a request that crossed
    the line on its way in was written inside the minute: it gets its answer, and
    the answer carries ``locked`` so the room opens the paid card below it.
    """
    from datetime import datetime, timezone

    mock_secret(monkeypatch, app_module)
    box: dict = {}
    fake_chat(monkeypatch, app_module, box)
    token = demo_token(client)
    started = start_session(client, token, birth_payload).json()
    app_module.store.start_demo_chat(
        started["session_id"],
        at=datetime.now(timezone.utc) - timedelta(seconds=app_module.DEMO_SECONDS + 1))
    late = client.post("/api/consult/chat",
                       json={"session_id": started["session_id"], "message": "And in March?"})
    assert late.status_code == 200
    assert late.json()["locked"] is True and late.json()["seconds_left"] == 0
    assert box["calls"] == 1


def test_a_spent_minute_answers_with_the_card(client, app_module, monkeypatch, birth_payload):
    """Past the minute and its grace, the room is the card: nothing is spent."""
    from datetime import datetime, timezone

    monkeypatch.setattr(app_module, "GUMROAD_CHECKOUT_URL", "https://kfortune.gumroad.com/l/ksaju")
    monkeypatch.setattr(app_module, "PAYMENT_PROVIDER", "gumroad")
    mock_secret(monkeypatch, app_module)
    box: dict = {}
    fake_chat(monkeypatch, app_module, box)
    token = demo_token(client)
    started = start_session(client, token, birth_payload).json()
    app_module.store.start_demo_chat(
        started["session_id"],
        at=datetime.now(timezone.utc) - timedelta(
            seconds=app_module.DEMO_SECONDS + app_module.CHAT_DEMO_GRACE + 1))
    refused = client.post("/api/consult/chat",
                          json={"session_id": started["session_id"], "message": "And love?"})
    assert refused.status_code == 403
    assert refused.json()["locked"] is True and refused.json()["seconds_left"] == 0
    assert refused.json()["checkout_url"].startswith("https://kfortune.gumroad.com/l/ksaju")
    assert box.get("calls", 0) == 0             # a spent minute costs no model call


def test_demo_room_offers_the_full_reading_when_the_minute_ends(client, app_module, monkeypatch):
    """The 60 seconds end on an offer that keeps the reader and the chart, not a dead end."""
    monkeypatch.setattr(app_module, "GUMROAD_CHECKOUT_URL",
                        "https://kfortune.gumroad.com/l/ksaju")
    monkeypatch.setattr(app_module, "PAYMENT_PROVIDER", "gumroad")
    token = demo_token(client)
    page = client.get(f"/start?token={token}")
    body = page.text
    assert 'id="demoPanel"' in body
    # The card sells what the free minute held back — the move that changes the
    # harder month, and the two windows 2027 turns on — at the launch price, on a
    # sample of the report.
    assert "Stay for the full five minutes — $4.99" in body
    assert 'class="upsell-sample"' in body
    assert "未 month · 丁未" in body and "子 month · 壬子" in body
    flat = " ".join(body.split())
    # No invented strikethrough: the one real price, one-time, with the guarantee.
    assert "Launch Special" not in body and "price-was" not in body
    assert "7-day money-back guarantee" in flat
    assert "the move, the two date windows" in flat
    assert "the exact move for the month that asks the most" in flat.lower()
    assert "the two 2027 date windows your chart opens" in flat.lower()
    # The one payment is sold as the three-part set, not as a longer call.
    assert "Your Full Saju Summary Report" in flat
    assert "Your Personal 2027 Korean talisman" in flat
    assert "all three in one $4.99 set" in flat
    assert "data-track=\"checkout\"" in body             # checkout clicks stay counted
    assert "Keep what I already heard" in body
    assert "still has your chart and the thread" in body
    assert "10:46 KST" in body                      # the KASI Ipchun minute, plainly stated
    assert "https://kfortune.gumroad.com/l/ksaju?wanted=true" in body
    assert 'id="demoTease"' in body                  # the last-10-seconds teaser


def test_demo_room_copy_switches_the_cta_for_each_concern(client):
    """The panel names the thread the visitor actually came in on."""
    script = client.get("/static/consult.js").text
    lowered = script.lower()
    for phrase in ("the month your love line turns", "the month your career line turns",
                   "the month your money line turns", "the month your 2027 flow turns"):
        assert phrase in lowered
    # The held-back answer is nudged into the last seconds of the free minute.
    import re
    flat = " ".join(re.sub(r'"\s*\+\s*"', " ", script).split())
    assert "demoCueSent" in flat
    assert "the exact move that changes how the harder month lands" in flat
    assert "two 2027 date windows" in flat
    assert "the exact move for that month" in flat   # the card answers the cliffhanger
    assert "response.create" in flat


def test_demo_prompt_runs_the_minute_in_three_steps(birth_payload):
    """Step 1 hits the nerve, step 2 names the months, step 3 stops one breath short."""
    import prompts
    import saju

    chart = saju.build_chart(saju.BirthInput.from_dict(dict(birth_payload, concern="career")))
    instructions = prompts.build_demo_instructions(chart)
    assert "FREE ONE-MINUTE PREVIEW" in instructions
    # The three steps, each with the second it belongs to.
    assert "Step 1 — 0 to 20s: the nod" in instructions
    assert "Step 2 — 20 to 45s: the two months, with their dates" in instructions
    assert "Step 3 — 45 to 60s: one breath short" in instructions
    # Step one is a nod about this chart, not a tour of the pillars.
    assert "THE QUICK HITS" in instructions
    assert "does that sound like you" in instructions
    # The months arrive in step two, with the day each begins.
    assert "opens a door" in instructions and "asks the most" in instructions
    assert "Keep the dates; drop the gloss first" in instructions
    # Trust is built on calculated facts, not generic New Year talk.
    assert "庚 (Geng), Yang Metal" in instructions
    assert "六合" in instructions or "伏吟" in instructions
    # The legal guard the paid reading keeps applies to the free minute too.
    assert "not a licensed" in instructions
    assert "Never say the reading is \"accurate\"" in instructions
    assert "guidance for reflection" in instructions
    # No fear as a sales lever.
    assert "No fear, no promise about money" in instructions
    assert "never a forecast" in instructions


def test_the_free_minute_holds_back_the_move_and_the_two_windows(birth_payload):
    """The last seconds open an information gap: it exists, its content stays paid."""
    import prompts
    import saju

    chart = saju.build_chart(saju.BirthInput.from_dict(dict(birth_payload, concern="career")))
    instructions = " ".join(prompts.build_demo_instructions(chart).split())
    assert "the exact move and the two 2027 date windows" in instructions
    assert "the two 2027 date windows" in instructions
    assert "in the five minutes below" in instructions
    assert "tap it right below and I will pick up from here" in instructions
    # One sentence, not a paragraph: the clock is what ends the minute.
    assert "ONE sentence" in instructions
    # The tap line survives a tight clock; the rest is what gets cut.
    assert "keep only" in instructions
    # The content stays held back, and the tease may not turn into a threat.
    assert "Never say what the move is" in instructions
    assert "never hint at what ignoring the month would bring" in instructions
    assert "no comparison to another service" in instructions


def test_the_free_chat_preview_sends_no_voice_cues(client, app_module, birth_payload,
                                                   monkeypatch):
    """The timed cues belong to the spoken minute; the typed preview gets none.

    A cue carries its own instructions and with them the month and its date, so
    it has to be built from this chart (``prompts.demo_cues`` still does, for the
    owner's voice tests). The typed room needs none of it.
    """
    script = client.get("/static/consult.js").text
    assert "function demoCue(step, fallback)" in script
    assert "state.startData.cues" in script
    flat = " ".join(script.split())
    # The fallbacks still never let the reader invent a month or a promise.
    assert "Promise no event and invent no month" in flat
    assert "name no other month, no fear, no promise" in flat

    import prompts
    import saju
    chart = saju.build_chart(saju.BirthInput.from_dict(birth_payload))
    cues = prompts.demo_cues(chart)
    assert cues and "step2" in cues and "step3" in cues
    assert "Step two of the free minute" in cues["step2"]
    assert "February 2027" in cues["step2"]
    assert "the month that asks the most of them" in cues["step3"]

    mock_secret(monkeypatch, app_module)
    response = start_session(client, demo_token(client), birth_payload)
    assert response.status_code == 200
    assert response.json()["cues"] == {}          # nothing timed in a typed room


def test_the_clock_never_talks_over_the_visitor(client, owner=None):
    """Once the visitor says anything, the minute belongs to their question, not
    the timer: both timed cues are gated on them never having spoken."""
    js = client.get("/static/consult.js").text
    assert "state.seekerSpoke = true;" in js            # a typed or spoken turn sets it
    assert js.count("!state.seekerSpoke &&") == 2       # step two and step three
    assert "if (state.testMode) return;" in js


def test_demo_opening_speaks_step_one_and_keeps_the_months_for_step_two(birth_payload):
    """The reader talks before the visitor does, and does not spend step one on dates."""
    import prompts
    import saju

    opening = prompts.build_demo_opening()
    assert opening.startswith("The seeker has just joined")
    assert "Speak first and immediately" in opening
    assert "step one of the minute" in opening
    assert "Do not name the two 2027 months yet" in opening

    chart = saju.build_chart(saju.BirthInput.from_dict(birth_payload))
    hook = prompts.demo_hook(chart)
    opening = prompts.build_demo_opening(None, hook, chart)
    assert hook["day_line"] in opening                  # the screen and the voice agree
    assert prompts.inner_patterns(chart)[0]["line"] in opening   # the hit is this chart's
    # The months are on the screen but not in the opening: they belong to step two.
    assert "2027 丁未, the" not in opening


def test_the_free_preview_never_opens_a_realtime_voice_session(client, app_module,
                                                             birth_payload, monkeypatch):
    """A demo session mints no voice secret, however the page asks for one.

    The free room is typed, so its whole cost is one text answer: whatever mode
    the link carries, the claim answers with chat and an empty client secret.
    """
    calls: list = []

    async def capture(*args, **kwargs):
        calls.append((args, kwargs))
        return {"client_secret": "ek_test_123", "expires_at": 0, "model": "gpt-realtime-2.1",
                "voice": "coral", "ttl_seconds": 480}

    monkeypatch.setattr(app_module.realtime, "configured", lambda: True)
    monkeypatch.setattr(app_module.realtime, "create_client_secret", capture)
    token = demo_token(client)
    response = client.post("/api/consult/start",
                           json={"token": token, "entry_mode": "voice", "birth": birth_payload})
    assert response.status_code == 200
    body = response.json()
    assert calls == []                              # no Realtime session at all
    assert body["client_secret"] == ""
    assert body["chat"] is True and body["demo_chat"] is True
    assert body["max_seconds"] == 60
    assert body["cues"] == {}                       # the minute's timed cues are voice's
    assert body["chat_seconds"] == 60 and 58 <= body["seconds_left"] <= 60


def test_the_2027_month_windows_are_calculated_not_improvised(birth_payload):
    """The month the paid reading names comes from the solar terms, one per jeol."""
    import saju

    chart = saju.build_chart(saju.BirthInput.from_dict(birth_payload))
    months = saju.sewoon_months(2027, chart)
    assert len(months) == 12
    assert months[0]["hanja"] == "壬寅" and months[0]["starts"] == "2027-02-04"
    goat = next(m for m in months if m["hanja"] == "丁未")
    assert goat["starts"] == "2027-07-07" and goat["ends"] == "2027-08-08"
    assert goat["doubles_the_year"] is True
    # Against this chart's 午 day branch the Goat month is a six-combination.
    assert any("六合" in item for item in goat["day_relations"])
    clash = next(m for m in months if m["hanja"] == "壬子")
    assert any("沖" in item for item in clash["day_relations"])
    block = saju.sewoon_month_context(chart)
    assert "THE 2027 MONTH WINDOWS" in block and "2027-07-07" in block
    assert "Name one only, with its dates" in block
    # And it is part of every chart block the readers see.
    assert "THE 2027 MONTH WINDOWS" in saju.prompt_context(chart)


def test_the_demo_link_opens_the_free_chat_preview(client, app_module):
    """`/demo` is a door again: one typed question, no microphone.

    The link the landing page's free chart carries issues a demo session and hands
    it to the room in chat mode — never a Realtime voice session, which is what
    the free minute used to cost.
    """
    before = app_module.store.count_today("demo")
    # A door opened without a date mints nothing and spends no free preview: it is
    # sent to the first screen's date field.
    bare = client.get("/demo", follow_redirects=False)
    assert bare.status_code == 302
    assert bare.headers["location"] == "/?from=demo#hook"
    assert app_module.store.count_today("demo") == before
    # A dated door issues a demo session and hands it to the room in chat mode.
    response = client.get("/demo?mode=chat&dob=1990-05-14", follow_redirects=False)
    assert response.status_code == 303
    location = response.headers["location"]
    assert location.startswith("/start?token=")
    assert "mode=chat" in location
    assert app_module.store.count_today("demo") == before + 1
    # The date typed on the landing page rides into the room, so no second form, and
    # an old link that asked for voice still opens the typed room.
    typed = client.get("/demo?mode=voice&dob=1990-05-05&concern=love", follow_redirects=False)
    assert typed.status_code == 303
    assert "dob=1990-05-05" in typed.headers["location"]
    assert "mode=voice" not in typed.headers["location"]
    assert "mode=chat" in typed.headers["location"]


def test_following_the_demo_link_lands_in_the_typed_room(client):
    """A browser that follows the door reads the free question's own intake."""
    page = client.get("/demo?dob=1990-05-05", follow_redirects=True)
    assert page.status_code == 200
    assert "Your free 60-second chat with" in page.text
    assert "Free chat preview" in page.text and "No mic" in page.text
    # Nothing of the voice room is on the page: no microphone advice, no mode switch.
    assert "For the clearest voice reading" not in page.text
    assert 'class="mode-switch"' not in page.text
    assert 'class="timer"' in page.text                    # the element stays, hidden


def test_demo_daily_cap(client, app_module, monkeypatch):
    app_module.store.record_demo_hit("9.9.9.9")
    monkeypatch.setattr(app_module, "DEMO_DAILY_CAP", 1)
    response = client.get("/demo-room?mode=chat&dob=1990-05-14", follow_redirects=False)
    assert response.status_code == 429
    text = response.text.lower()
    assert "free demo quota is full" in text
    assert "$4.99" in text and "5-minute" in text
    assert "preview your full four pillars chart" in text


def test_demo_daily_cap_opens_no_session(client, app_module, monkeypatch):
    app_module.store.record_demo_hit("9.9.9.9")
    monkeypatch.setattr(app_module, "DEMO_DAILY_CAP", 1)
    before = app_module.store.count_today("demo")
    response = client.get("/demo-room?mode=chat&dob=1990-05-14", follow_redirects=False)
    assert response.status_code == 429
    assert app_module.store.count_today("demo") == before     # no token minted
    assert app_module.store.demo_hits_today("1.2.3.4")[0] == 1  # the attempt is not counted


def test_demo_per_network_cap(client, app_module, monkeypatch):
    monkeypatch.setattr(app_module, "DEMO_IP_DAILY_CAP", 1)
    first = client.get("/demo-room?mode=chat&dob=1990-05-14", follow_redirects=False)
    assert first.status_code == 303
    second = client.get("/demo-room?mode=chat&dob=1990-05-14", follow_redirects=False)
    assert second.status_code == 429
    assert "connection has already had today" in second.text
    assert "$4.99" in second.text
    # A different network still gets its demo.
    other = client.get("/demo-room?mode=chat&dob=1990-05-14", follow_redirects=False,
                       headers={"X-Forwarded-For": "203.0.113.9"})
    assert other.status_code == 303
    assert app_module.store.demo_hits_today("203.0.113.9")[1] == 1


def test_demo_limits_can_be_disabled(client, app_module, monkeypatch):
    app_module.store.record_demo_hit("1.2.3.4")
    monkeypatch.setattr(app_module, "DEMO_DAILY_CAP", 0)
    monkeypatch.setattr(app_module, "DEMO_IP_DAILY_CAP", 0)
    assert client.get("/demo-room?mode=chat&dob=1990-05-14", follow_redirects=False).status_code == 303


def test_demo_hourly_limit_shows_a_page_not_raw_json(client, app_module, monkeypatch):
    """Six taps in an hour: the hourly window, not a white screen of JSON."""
    monkeypatch.setattr(app_module, "GUMROAD_CHECKOUT_URL",
                        "https://ijaydreamer66.gumroad.com/l/k-saju-voice")
    monkeypatch.setattr(app_module, "DEMO_DAILY_CAP", 0)
    monkeypatch.setattr(app_module, "DEMO_IP_DAILY_CAP", 0)
    for _ in range(5):
        assert client.get("/demo-room?mode=chat&dob=1990-05-14", follow_redirects=False).status_code == 303
    blocked = client.get("/demo-room?mode=chat&dob=1990-05-14", follow_redirects=False)
    assert blocked.status_code == 429
    assert blocked.headers["content-type"].startswith("text/html")
    assert '"detail"' not in blocked.text
    text = blocked.text.lower()
    assert "free preview needs a moment" in text
    assert "$4.99" in text and "5-minute" in text
    # Both exits, the paid one first.
    assert blocked.text.index("Start my 5-minute reading") < blocked.text.index("Back to home")
    assert 'href="https://ijaydreamer66.gumroad.com/l/k-saju-voice?wanted=true"' in blocked.text
    assert 'href="/"' in blocked.text


def test_demo_hourly_limit_keeps_json_for_api_callers(client, app_module, monkeypatch):
    monkeypatch.setattr(app_module, "DEMO_DAILY_CAP", 0)
    monkeypatch.setattr(app_module, "DEMO_IP_DAILY_CAP", 0)
    api = {"Accept": "application/json"}
    for _ in range(5):
        assert client.get("/demo-room?mode=chat&dob=1990-05-14", follow_redirects=False, headers=api).status_code == 303
    blocked = client.get("/demo-room?mode=chat&dob=1990-05-14", follow_redirects=False, headers=api)
    assert blocked.status_code == 429
    assert blocked.headers["content-type"].startswith("application/json")
    assert blocked.json() == {"detail": "Too many demo sessions from this network. "
                                        "Please try again later."}


def test_demo_limit_page_can_be_asked_for_json_in_the_query(client, app_module, monkeypatch):
    app_module.store.record_demo_hit("9.9.9.9")
    monkeypatch.setattr(app_module, "DEMO_DAILY_CAP", 1)
    blocked = client.get("/demo-room?format=json&mode=chat&dob=1990-05-14", follow_redirects=False)
    assert blocked.status_code == 429
    assert blocked.json() == {"detail": "Today's free demo quota is full. Please try again tomorrow."}


def test_demo_limit_page_carries_the_price_and_the_way_home(client, app_module, monkeypatch):
    """Every cap lands on the same dark page with one gold action and a way back."""
    app_module.store.record_demo_hit("9.9.9.9")
    monkeypatch.setattr(app_module, "DEMO_DAILY_CAP", 1)
    daily = client.get("/demo-room?mode=chat&dob=1990-05-14", follow_redirects=False)
    assert daily.status_code == 429
    assert '"detail"' not in daily.text
    assert 'class="limit-body"' in daily.text          # the dark stage, not the paper card
    assert 'href="/static/styles.css?v=' in daily.text
    assert "Start my 5-minute reading — $4.99" in daily.text
    assert daily.text.index("Start my 5-minute reading") < daily.text.index("Back to home")
    assert 'href="/#chart"' in daily.text               # the chart stays free

    monkeypatch.setattr(app_module, "DEMO_DAILY_CAP", 0)
    monkeypatch.setattr(app_module, "DEMO_IP_DAILY_CAP", 1)
    client.get("/demo-room?mode=chat&dob=1990-05-14", follow_redirects=False)          # uses this network's one demo
    network = client.get("/demo-room?mode=chat&dob=1990-05-14", follow_redirects=False)
    assert network.status_code == 429
    assert "1 of 1 used from this connection today" in network.text
    assert "Start my 5-minute reading — $4.99" in network.text
    assert 'href="/"' in network.text


def test_demo_limit_page_falls_back_to_pricing_without_a_checkout_link(client, app_module, monkeypatch):
    monkeypatch.setattr(app_module, "GUMROAD_CHECKOUT_URL", "")
    monkeypatch.setattr(app_module, "CHECKOUT_URL", "")
    monkeypatch.setattr(app_module, "DEMO_IP_DAILY_CAP", 1)
    client.get("/demo-room?mode=chat&dob=1990-05-14", follow_redirects=False)
    blocked = client.get("/demo-room?mode=chat&dob=1990-05-14", follow_redirects=False)
    assert blocked.status_code == 429
    assert 'href="/#pricing"' in blocked.text


def test_unknown_token(client):
    assert client.get("/start?token=nope").status_code == 404
    assert client.post("/api/consult/start",
                       json={"token": "nope", "birth": {"year": 1990, "month": 5, "day": 5}}).status_code == 404


def test_expired_token(client, app_module, birth_payload, monkeypatch):
    mock_secret(monkeypatch, app_module)
    session = app_module.store.create_session(kind="paid", ttl=timedelta(seconds=-5))
    assert client.get(f"/start?token={session['token']}").status_code == 410
    assert start_session(client, session["token"], birth_payload).status_code == 410


def test_start_reports_unconfigured_voice(client, app_module, birth_payload, monkeypatch):
    monkeypatch.setattr(app_module.realtime, "configured", lambda: False)
    token = demo_token(client)
    response = start_session(client, token, birth_payload)
    assert response.status_code == 503
    # The token was not burned: once configured, it still works.
    mock_secret(monkeypatch, app_module)
    monkeypatch.setattr(app_module.realtime, "configured", lambda: True)
    assert start_session(client, token, birth_payload).status_code == 200


def test_start_rejects_invalid_birth_and_keeps_token(client, app_module, monkeypatch):
    mock_secret(monkeypatch, app_module)
    token = demo_token(client)
    bad = {"calendar": "solar", "year": 1990, "month": 2, "day": 30}
    assert start_session(client, token, bad).status_code == 400
    good = {"calendar": "solar", "year": 1990, "month": 5, "day": 5, "time_known": True,
            "hour": 9, "minute": 0, "tz_offset": 9}
    assert start_session(client, token, good).status_code == 200


def test_finish_creates_report_and_download(client, app_module, birth_payload, monkeypatch):
    mock_secret(monkeypatch, app_module)
    mock_report(monkeypatch, app_module)
    token = demo_token(client)
    started = start_session(client, token, birth_payload).json()
    turns = [
        {"role": "master", "text": "Welcome, Mina. I'm Haneul, your AI saju master."},
        {"role": "seeker", "text": "Will I find a partner this year?"},
        {"role": "master", "text": "Your Metal is strong; softness is the work."},
    ]
    response = client.post("/api/consult/finish", json={
        "session_id": started["session_id"], "turns": turns, "duration_sec": 152})
    assert response.status_code == 200
    report_id = response.json()["report_id"]
    assert report_id.startswith("rep_")

    page = client.get(f"/report/{report_id}")
    assert page.status_code == 200
    assert "A chart of quiet metal" in page.text
    assert "庚午" in page.text
    assert "Will I find a partner this year?" in page.text

    download = client.get(f"/report/{report_id}.md")
    assert download.status_code == 200
    assert download.headers["content-type"].startswith("text/markdown")
    assert "attachment" in download.headers["content-disposition"]
    assert "## Your Four Pillars" in download.text
    assert "Master Haneul" in download.text

    # Finishing twice returns the same report instead of regenerating.
    again = client.post("/api/consult/finish", json={
        "session_id": started["session_id"], "turns": turns, "duration_sec": 152})
    assert again.json()["report_id"] == report_id
    assert client.get(f"/start?token={token}", follow_redirects=False).status_code == 303


def test_finish_falls_back_when_model_fails(client, app_module, birth_payload, monkeypatch):
    mock_secret(monkeypatch, app_module)

    async def broken(chart, transcript, reader=None):
        return None
    monkeypatch.setattr(app_module.realtime, "generate_report", broken)

    token = demo_token(client)
    started = start_session(client, token, birth_payload).json()
    response = client.post("/api/consult/finish", json={
        "session_id": started["session_id"], "turns": [], "duration_sec": 30})
    assert response.status_code == 200
    session = app_module.store.get(started["session_id"])
    assert session["report"]["generated_by"] == "fallback"
    assert session["report"]["sections"]
    assert client.get(f"/report/{response.json()['report_id']}").status_code == 200


def test_report_email_reports_unconfigured(client, app_module, birth_payload, monkeypatch):
    mock_secret(monkeypatch, app_module)
    mock_report(monkeypatch, app_module)
    token = demo_token(client)
    started = start_session(client, token, birth_payload).json()
    report_id = client.post("/api/consult/finish", json={
        "session_id": started["session_id"], "turns": [], "duration_sec": 10}).json()["report_id"]
    response = client.post(f"/api/report/{report_id}/email", json={"email": "a@example.com"})
    assert response.status_code == 200
    body = response.json()
    assert body["ok"] is False and body["status"] == "not_configured"


def signed(payload: dict, secret: str = "test-secret") -> tuple[bytes, str]:
    raw = json.dumps(payload).encode()
    return raw, hmac.new(secret.encode(), raw, hashlib.sha256).hexdigest()


def order_event(event: str = "order_created", order_id: str = "order_42",
                email: str = "buyer@example.com") -> dict:
    return {
        "meta": {"event_name": event},
        "data": {"id": order_id,
                 "attributes": {"user_email": email, "total": 799, "currency": "USD"}},
    }


def test_webhook_rejects_bad_signature(client):
    raw, _ = signed(order_event())
    response = client.post("/api/webhook/lemonsqueezy", content=raw,
                           headers={"X-Signature": "deadbeef"})
    assert response.status_code == 401


def test_webhook_requires_configured_secret(client, app_module, monkeypatch):
    monkeypatch.setattr(app_module, "WEBHOOK_SECRET", "")
    raw, signature = signed(order_event())
    response = client.post("/api/webhook/lemonsqueezy", content=raw,
                           headers={"X-Signature": signature})
    assert response.status_code == 503


def test_webhook_creates_session_once(client, app_module):
    raw, signature = signed(order_event(order_id="order_777"))
    headers = {"X-Signature": signature, "Content-Type": "application/json"}
    first = client.post("/api/webhook/lemonsqueezy", content=raw, headers=headers)
    assert first.status_code == 200
    assert first.json()["ok"] is True
    assert "token" not in first.json()          # never leak the link in the webhook reply

    session = app_module.store.get_by_order("order_777")
    assert session and session["kind"] == "paid"
    assert session["amount_cents"] == 799 and session["currency"] == "USD"
    assert client.get(f"/start?token={session['token']}").status_code == 200

    second = client.post("/api/webhook/lemonsqueezy", content=raw, headers=headers)
    assert second.status_code == 200 and second.json().get("duplicate") is True


def test_refund_revokes_unused_link(client, app_module):
    raw, signature = signed(order_event(order_id="order_888"))
    headers = {"X-Signature": signature, "Content-Type": "application/json"}
    assert client.post("/api/webhook/lemonsqueezy", content=raw, headers=headers).status_code == 200
    token = app_module.store.get_by_order("order_888")["token"]

    raw, signature = signed(order_event("order_refunded", order_id="order_888"))
    response = client.post("/api/webhook/lemonsqueezy", content=raw,
                           headers={"X-Signature": signature})
    assert response.status_code == 200 and response.json()["revoked"] is True
    assert client.get(f"/start?token={token}").status_code == 409


def test_webhook_ignores_other_events(client):
    raw, signature = signed(order_event("subscription_created", order_id="sub_1"))
    response = client.post("/api/webhook/lemonsqueezy", content=raw,
                           headers={"X-Signature": signature})
    assert response.status_code == 200
    assert response.json()["ignored"] == "subscription_created"


def test_health(client):
    response = client.get("/health")
    assert response.status_code == 200
    data = response.json()
    assert data["status"] == "ok"
    assert data["saju"]["range"] == [1900, 2050]
    assert data["model"] == "gpt-realtime-2.1"
    assert data["gumroad"]["verification"] == "seller_product"
    assert data["gumroad"]["seller_pinned"] is True


def test_health_reports_the_one_minute_demo_and_its_caps(client):
    data = client.get("/health").json()
    assert data["demo_seconds"] == 60
    assert data["demo_daily_cap"] == 20
    assert data["demo_per_ip_daily_cap"] == 2
    assert data["demo"]["seconds"] == 60 and data["demo"]["daily_cap"] == 20
    assert data["session_seconds"] == 300          # the paid session is untouched


def test_landing_offers_the_free_chart_and_one_typed_question_not_a_minute(client):
    page = client.get("/")
    assert page.status_code == 200
    # The free doors are the chart and sixty seconds of typed chat; the paid door is
    # the set. Nothing sells the old counted question any more.
    assert "1-minute demo" not in page.text and "1-min" not in page.text
    assert "free minute" not in page.text
    assert page.text.count('data-demo-door') == 1
    assert 'id="chartChatCta" href="#chart" data-demo-door' in page.text
    assert "See your chart — then chat with it for 60 seconds, free" in page.text
    assert "5-minute reading" in page.text         # the paid session still reads five minutes


# ---------------------------------------------------------------------------
# Search engines: robots.txt and sitemap.xml
# ---------------------------------------------------------------------------

def test_robots_txt_is_plain_text_and_names_the_sitemap(client, app_module):
    response = client.get("/robots.txt")
    assert response.status_code == 200
    assert response.headers["content-type"] == "text/plain; charset=utf-8"
    lines = response.text.splitlines()
    assert lines[0] == "User-agent: *"
    assert "Allow: /" in lines
    assert "Disallow: /admin/" in lines
    assert "Disallow: /api/" in lines
    assert f"Sitemap: {app_module.SITE_URL}/sitemap.xml" in lines


def test_sitemap_lists_the_public_pages_and_no_private_room(client, app_module):
    response = client.get("/sitemap.xml")
    assert response.status_code == 200
    assert response.headers["content-type"] == "application/xml; charset=utf-8"

    root = ElementTree.fromstring(response.text)
    namespace = "{http://www.sitemaps.org/schemas/sitemap/0.9}"
    assert root.tag == f"{namespace}urlset"
    entries = {url.find(f"{namespace}loc").text: url for url in root.findall(f"{namespace}url")}

    home = entries[f"{app_module.SITE_URL}/"]
    assert home.find(f"{namespace}changefreq").text == "daily"
    assert home.find(f"{namespace}priority").text == "1.0"
    assert f"{app_module.SITE_URL}/privacy" in entries
    assert f"{app_module.SITE_URL}/terms" in entries

    # Nothing a crawler may not open: the ops console, the API, the private
    # retrieval form, the token pages and the metered free room.
    for private in ("/admin", "/api", "/retrieve", "/start", "/thanks", "/demo"):
        assert not any(loc.startswith(f"{app_module.SITE_URL}{private}") for loc in entries), private


def test_the_search_engines_are_given_the_shared_address(app_module):
    """With no PUBLIC_BASE_URL set, the files still name the shared host — never
    a Render preview address."""
    assert app_module.CANONICAL_SITE == "https://ksajuvoice.com"
    assert app_module.SITE_URL == (app_module.PUBLIC_BASE_URL or app_module.CANONICAL_SITE)


# ---------------------------------------------------------------------------
# Gumroad Ping webhook
# ---------------------------------------------------------------------------

GUMROAD_PING = "/api/webhook/gumroad"


def gumroad_ping(**overrides) -> dict:
    """A form-encoded Gumroad Ping, the way Gumroad sends a real sale."""
    body = {
        "sale_id": "sale_1",
        "sale_timestamp": "2026-12-05T04:00:00Z",
        "order_number": "12345",
        "seller_id": "seller_test",
        "product_id": "prod_test",
        "product_permalink": "ksaju",
        "product_name": "K-Saju · 5-minute voice reading",
        "email": "buyer@example.com",
        "full_name": "Jane Buyer",
        "price": "799",
        "currency": "usd",
        "quantity": "1",
        "test": "false",
        "refunded": "false",
        "resource_name": "sale",
    }
    body.update(overrides)
    return body


def post_ping(client, **overrides):
    return client.post(GUMROAD_PING, data=gumroad_ping(**overrides))


def test_gumroad_ping_creates_one_time_link(client, app_module):
    response = post_ping(client, sale_id="sale_A1")
    assert response.status_code == 200
    body = response.json()
    assert body["ok"] is True and body["session"].startswith("ses_")
    assert "token" not in response.text          # never leak the link in the ping reply

    session = app_module.store.get_by_order("sale_A1")
    assert session and session["kind"] == "paid"
    assert session["email"] == "buyer@example.com"
    assert session["amount_cents"] == 799 and session["currency"] == "USD"
    assert client.get(f"/start?token={session['token']}").status_code == 200
    # The link was not emailed (no backend in tests) but the attempt is recorded.
    assert session["email_status"] and not session["email_status"].startswith("sent")


def test_gumroad_ping_is_idempotent_on_sale_id(client, app_module):
    first = post_ping(client, sale_id="sale_A2")
    assert first.json()["session"]
    session_id = first.json()["session"]

    again = post_ping(client, sale_id="sale_A2")
    assert again.status_code == 200 and again.json().get("duplicate") is True
    assert app_module.store.get_by_order("sale_A2")["id"] == session_id


def test_gumroad_refund_revokes_the_link(client, app_module):
    post_ping(client, sale_id="sale_A3")
    token = app_module.store.get_by_order("sale_A3")["token"]
    assert client.get(f"/start?token={token}").status_code == 200

    refund = post_ping(client, sale_id="sale_A3", refunded="true", resource_name="refund")
    assert refund.status_code == 200 and refund.json()["revoked"] is True
    assert client.get(f"/start?token={token}").status_code == 409


def test_gumroad_dispute_also_revokes(client, app_module):
    post_ping(client, sale_id="sale_A4")
    assert post_ping(client, sale_id="sale_A4", disputed="true",
                     resource_name="dispute").json()["revoked"] is True
    assert app_module.store.get_by_order("sale_A4")["status"] == "revoked"


def test_gumroad_refund_arriving_before_the_sale_mints_nothing(client, app_module):
    refund = post_ping(client, sale_id="sale_A5", refunded="true", resource_name="refund")
    assert refund.status_code == 200 and refund.json()["revoked"] is False

    late_sale = post_ping(client, sale_id="sale_A5")
    assert late_sale.status_code == 200 and late_sale.json().get("skipped") == "refunded"
    assert app_module.store.get_by_order("sale_A5") is None


def test_gumroad_ping_rejects_other_seller_and_product(client, app_module):
    other_seller = post_ping(client, sale_id="sale_A6", seller_id="someone_else")
    assert other_seller.status_code == 403 and other_seller.json()["ok"] is False

    other_product = post_ping(client, sale_id="sale_A7", product_id="another_product")
    assert other_product.status_code == 403

    assert app_module.store.get_by_order("sale_A6") is None
    assert app_module.store.get_by_order("sale_A7") is None


def test_gumroad_ping_requires_some_verification(client, app_module, monkeypatch):
    for name in ("GUMROAD_SELLER_ID", "GUMROAD_PRODUCT_ID", "GUMROAD_SIGNATURE_SECRET",
                 "GUMROAD_PING_SECRET"):
        monkeypatch.setattr(app_module, name, "")
    response = post_ping(client, sale_id="sale_A8")
    assert response.status_code == 503
    assert app_module.store.get_by_order("sale_A8") is None


def test_gumroad_ping_rejects_missing_sale_id(client):
    response = post_ping(client, sale_id="")
    assert response.status_code == 400


def test_gumroad_test_ping_mints_nothing_by_default(client, app_module):
    response = post_ping(client, sale_id="sale_A9", test="true")
    assert response.status_code == 200 and response.json()["ignored"] == "test"
    assert app_module.store.get_by_order("sale_A9") is None


def test_gumroad_test_ping_can_be_allowed(client, app_module, monkeypatch):
    monkeypatch.setattr(app_module, "GUMROAD_ALLOW_TEST", True)
    response = post_ping(client, sale_id="sale_A10", test="true")
    assert response.status_code == 200 and response.json()["session"]
    assert app_module.store.get_by_order("sale_A10")["kind"] == "paid"


def test_gumroad_json_body_is_accepted(client, app_module):
    payload = gumroad_ping(sale_id="sale_A11")
    response = client.post(GUMROAD_PING, json=payload)
    assert response.status_code == 200 and response.json()["session"]
    assert app_module.store.get_by_order("sale_A11") is not None


def test_gumroad_signature_is_enforced_when_configured(client, app_module, monkeypatch):
    monkeypatch.setattr(app_module, "GUMROAD_SIGNATURE_SECRET", "sig-secret")
    body = urlencode(gumroad_ping(sale_id="sale_B1")).encode()

    missing = client.post(GUMROAD_PING, content=body,
                          headers={"content-type": "application/x-www-form-urlencoded"})
    assert missing.status_code == 401

    stamp = str(int(time.time()))
    digest = hmac.new(b"sig-secret", f"{stamp}.".encode() + body, hashlib.sha256).hexdigest()
    stale = str(int(time.time()) - 4000)
    old_digest = hmac.new(b"sig-secret", f"{stale}.".encode() + body, hashlib.sha256).hexdigest()
    for header, expected in ((f"t={stamp},v1={digest}", 200),
                             (f"t={stamp},v1=deadbeef", 401),
                             (f"t={stale},v1={old_digest}", 401)):
        response = client.post(GUMROAD_PING, content=body,
                               headers={"content-type": "application/x-www-form-urlencoded",
                                        "X-Gumroad-Signature": header})
        assert response.status_code == expected, header
    assert app_module.store.get_by_order("sale_B1") is not None


def test_gumroad_url_secret_is_enforced_when_configured(client, app_module, monkeypatch):
    monkeypatch.setattr(app_module, "GUMROAD_SIGNATURE_SECRET", "")
    monkeypatch.setattr(app_module, "GUMROAD_PING_SECRET", "url-secret")

    assert client.post(GUMROAD_PING, data=gumroad_ping(sale_id="sale_B2")).status_code == 401
    wrong = client.post(f"{GUMROAD_PING}?secret=nope", data=gumroad_ping(sale_id="sale_B2"))
    assert wrong.status_code == 401
    right = client.post(f"{GUMROAD_PING}?secret=url-secret", data=gumroad_ping(sale_id="sale_B2"))
    assert right.status_code == 200 and right.json()["session"]


def test_gumroad_unsigned_subscription_post_can_use_the_url_secret(client, app_module, monkeypatch):
    """Gumroad does not sign resource-subscription posts (refunds), so a URL secret
    must keep working even when ping signing is on."""
    monkeypatch.setattr(app_module, "GUMROAD_SIGNATURE_SECRET", "sig-secret")
    monkeypatch.setattr(app_module, "GUMROAD_PING_SECRET", "url-secret")

    unsigned = client.post(GUMROAD_PING, data=gumroad_ping(sale_id="sale_B3", refunded="true",
                                                           resource_name="refund"))
    assert unsigned.status_code == 401
    with_secret = client.post(f"{GUMROAD_PING}?secret=url-secret",
                              data=gumroad_ping(sale_id="sale_B3", refunded="true",
                                                resource_name="refund"))
    assert with_secret.status_code == 200
    assert app_module.store.is_revoked("sale_B3") is True


def test_landing_points_at_the_gumroad_checkout(client, app_module, monkeypatch):
    monkeypatch.setattr(app_module, "GUMROAD_CHECKOUT_URL",
                        "https://kfortune.gumroad.com/l/ksaju")
    monkeypatch.setattr(app_module, "PAYMENT_PROVIDER", "gumroad")
    page = client.get("/")
    assert page.status_code == 200
    assert "https://kfortune.gumroad.com/l/ksaju" in page.text
    assert "Secure checkout by Gumroad" in page.text
    assert "GUMROAD_CHECKOUT_URL" not in page.text


def test_landing_without_checkout_explains_which_variable(client, app_module, monkeypatch):
    monkeypatch.setattr(app_module, "GUMROAD_CHECKOUT_URL", "")
    monkeypatch.setattr(app_module, "CHECKOUT_URL", "")
    monkeypatch.setattr(app_module, "GENERIC_CHECKOUT_URL", "")
    page = client.get("/")
    assert "Checkout not connected yet" in page.text
    assert "GUMROAD_CHECKOUT_URL" in page.text


def test_thanks_page_hands_over_the_link(client, app_module):
    post_ping(client, sale_id="sale_C1")
    session = app_module.store.get_by_order("sale_C1")
    page = client.get("/thanks?sale_id=sale_C1")
    assert page.status_code == 200
    assert "bu***@example.com" in page.text           # masked, not the full address
    assert f"/start?token={session['token']}" in page.text

    unknown = client.get("/thanks?sale_id=not-a-sale")
    assert unknown.status_code == 200
    assert "/start?token=" not in unknown.text

    assert client.get("/thanks").status_code == 200


# ---------------------------------------------------------------------------
# Lost-link recovery: /retrieve
# ---------------------------------------------------------------------------

RETRIEVE = "/retrieve"


def test_thanks_page_tells_the_buyer_to_save_the_link(client, app_module):
    """The link exists nowhere else while email is off, so the page has to say so."""
    post_ping(client, sale_id="sale_D1")
    page = client.get("/thanks?sale_id=sale_D1")
    text = page.text.lower()
    assert "save" in text
    assert "not emailed" in text
    assert "/retrieve" in text                       # where to come back to

    # Even the “nothing here yet” page points at the recovery page.
    unknown = client.get("/thanks?sale_id=nope")
    assert unknown.status_code == 200 and "/retrieve" in unknown.text


def test_thanks_offers_the_start_button_even_after_the_link_was_emailed(
        client, app_module, monkeypatch):
    """The buyer is standing on the page: the reading is one press away.

    The emailed copy is the backup. The page used to hide the link once the mail
    had gone out and send the buyer to their inbox — which is exactly the moment
    they should not have to leave.
    """
    post_ping(client, sale_id="sale_T1")
    session = app_module.store.get_by_order("sale_T1")
    app_module.store.set_email_status(session["id"], "sent (webhook)")

    page = client.get("/thanks?sale_id=sale_T1")
    assert page.status_code == 200
    assert "Start my reading" in page.text
    assert f"/start?token={session['token']}" in page.text
    # The button is the page's first action, ahead of the copy-the-link box.
    assert page.text.index("Start my reading") < page.text.index("Copy link")
    assert 'class="btn btn-gold" id="startBtn"' in page.text
    # And the email is mentioned only as a copy that is also on its way.
    assert "A copy of this link is also on its way" in page.text
    assert "bu***@example.com" in page.text


def test_thanks_offers_to_resume_a_reading_that_was_already_opened(
        client, app_module, birth_payload, monkeypatch):
    mock_secret(monkeypatch, app_module)
    post_ping(client, sale_id="sale_T2")
    session = app_module.store.get_by_order("sale_T2")
    token = session["token"]
    start_session(client, token, birth_payload)
    app_module.store.record_spent(session["id"], 60)

    page = client.get("/thanks?sale_id=sale_T2")
    assert "Resume my reading" in page.text
    assert f"/start?token={token}" in page.text
    assert "4:00" in page.text                       # what is left of the five minutes

    # With the five minutes spent, the page offers the paid continuation instead.
    app_module.store.record_spent(session["id"], 300)
    spent = client.get("/thanks?sale_id=sale_T2")
    assert "Continue my reading" in spent.text
    assert f"/extend?token={token}" in spent.text


def test_thanks_checks_again_while_the_ping_is_on_its_way(client, app_module):
    """No dead screen: the page asks the server again until the reading exists."""
    page = client.get("/thanks?sale_id=sale_not_yet")
    assert "Preparing your reading" in page.text
    assert "/api/purchase?sale_id=" in page.text      # the page's own re-check
    assert "Check again" in page.text
    assert "/start?token=" not in page.text

    status = client.get("/api/purchase", params={"sale_id": "sale_not_yet"})
    assert status.status_code == 200
    assert status.json()["state"] == "preparing" and status.json()["link"] == ""

    # The ping lands: the same lookup now hands back the start link.
    post_ping(client, sale_id="sale_T3")
    session = app_module.store.get_by_order("sale_T3")
    ready = client.get("/api/purchase", params={"sale_id": "sale_T3"}).json()
    assert ready["state"] == "ready"
    assert ready["label"] == "Start my reading"
    assert f"/start?token={session['token']}" in ready["link"]
    assert ready["masked"] == "bu***@example.com"

    # And a reload of the page lands on the button.
    assert "Start my reading" in client.get("/thanks?sale_id=sale_T3").text


def test_start_invalid_and_expired_links_point_at_retrieve(client, app_module):
    gone = client.get("/start?token=nope")
    assert gone.status_code == 404 and "/retrieve" in gone.text

    expired = app_module.store.create_session(kind="paid", ttl=timedelta(seconds=-5))
    page = client.get(f"/start?token={expired['token']}")
    assert page.status_code == 410 and "/retrieve" in page.text


def test_retrieve_page_is_public_and_asks_for_the_email(client):
    page = client.get(RETRIEVE)
    assert page.status_code == 200
    assert "Find my reading link" in page.text
    assert 'action="/retrieve"' in page.text and 'name="email"' in page.text


def test_retrieve_hands_the_link_back_to_the_paying_address(client, app_module):
    post_ping(client, sale_id="sale_D2", email="Buyer.D2@Example.com")
    session = app_module.store.get_by_order("sale_D2")

    page = client.post(RETRIEVE, data={"email": "  buyer.d2@example.COM "})
    assert page.status_code == 200
    assert f"/start?token={session['token']}" in page.text
    assert "bu***@example.com" in page.text            # masked, never the full address
    assert "Buyer.D2@Example.com" not in page.text


def test_retrieve_finds_nothing_for_a_stranger(client, app_module):
    post_ping(client, sale_id="sale_D3", email="one@example.com")
    page = client.post(RETRIEVE, data={"email": "two@example.com"})
    assert page.status_code == 200
    assert "No purchase found" in page.text
    assert "/start?token=" not in page.text
    assert app_module.store.get_by_order("sale_D3")["status"] == "issued"   # untouched


def test_retrieve_rejects_a_malformed_address(client):
    for bad in ("", "not-an-email", "@example.com", "buyer@"):
        page = client.post(RETRIEVE, data={"email": bad})
        assert page.status_code == 400, bad
        assert "/start?token=" not in page.text


def test_retrieve_does_not_revive_a_refunded_purchase(client, app_module):
    post_ping(client, sale_id="sale_D4", email="refunded@example.com")
    token = app_module.store.get_by_order("sale_D4")["token"]
    post_ping(client, sale_id="sale_D4", refunded="true", resource_name="refund")

    page = client.post(RETRIEVE, data={"email": "refunded@example.com"})
    assert page.status_code == 200
    assert token not in page.text
    assert "Refunded" in page.text


def test_retrieve_does_not_show_an_expired_link(client, app_module):
    expired = app_module.store.create_session(kind="paid", email="late@example.com",
                                             order_id="sale_D5", ttl=timedelta(seconds=-5))
    page = client.post(RETRIEVE, data={"email": "late@example.com"})
    assert expired["token"] not in page.text
    assert "expired" in page.text.lower()


def test_retrieve_offers_the_report_once_the_reading_is_done(client, app_module,
                                                             birth_payload, monkeypatch):
    mock_secret(monkeypatch, app_module)
    mock_report(monkeypatch, app_module)
    post_ping(client, sale_id="sale_D6", email="done@example.com")
    token = app_module.store.get_by_order("sale_D6")["token"]
    started = start_session(client, token, birth_payload).json()
    report_id = client.post("/api/consult/finish", json={
        "session_id": started["session_id"], "turns": [], "duration_sec": 90}).json()["report_id"]

    page = client.post(RETRIEVE, data={"email": "done@example.com"})
    assert page.status_code == 200 and f"/report/{report_id}" in page.text
    assert "/start?token=" not in page.text            # the used link is not offered again


def test_retrieve_is_rate_limited(client, app_module, monkeypatch):
    monkeypatch.setattr(app_module, "RETRIEVE_LIMIT_PER_HOUR", 2)
    assert client.post(RETRIEVE, data={"email": "a@example.com"}).status_code == 200
    assert client.post(RETRIEVE, data={"email": "a@example.com"}).status_code == 200
    blocked = client.post(RETRIEVE, data={"email": "a@example.com"})
    assert blocked.status_code == 429
    assert "/start?token=" not in blocked.text


def test_retrieve_asks_gumroad_when_the_local_record_is_gone(client, app_module, monkeypatch):
    """A redeploy wipes SQLite; with an access token the sale is found at Gumroad."""
    asked = {}

    async def fake_find(email):
        asked["email"] = email
        return "found", {"id": "sale_api_1", "email": email, "price": 799, "currency": "usd"}

    monkeypatch.setattr(app_module, "GUMROAD_ACCESS_TOKEN", "test-token")
    monkeypatch.setattr(app_module, "gumroad_find_sale", fake_find)

    page = client.post(RETRIEVE, data={"email": "Recovered@Example.com"})
    assert asked["email"] == "recovered@example.com"
    assert page.status_code == 200

    session = app_module.store.get_by_order("sale_api_1")
    assert session and session["kind"] == "paid"
    assert session["email"] == "recovered@example.com"
    assert session["amount_cents"] == 799 and session["currency"] == "USD"
    assert f"/start?token={session['token']}" in page.text

    # Asking twice reuses the session instead of minting a second link.
    again = client.post(RETRIEVE, data={"email": "recovered@example.com"})
    assert app_module.store.get_by_order("sale_api_1")["id"] == session["id"]
    assert f"/start?token={session['token']}" in again.text


def test_retrieve_does_not_ask_gumroad_without_a_token(client, app_module, monkeypatch):
    called = {"n": 0}

    async def fake_find(email):              # pragma: no cover - must not run
        called["n"] += 1
        return "found", {"id": "sale_api_2", "email": email}

    monkeypatch.setattr(app_module, "GUMROAD_ACCESS_TOKEN", "")
    monkeypatch.setattr(app_module, "gumroad_find_sale", fake_find)
    page = client.post(RETRIEVE, data={"email": "nobody@example.com"})
    assert called["n"] == 0
    assert page.status_code == 200 and "/start?token=" not in page.text


def test_retrieve_says_so_when_gumroad_cannot_be_checked(client, app_module, monkeypatch):
    async def broken(email):
        return "error", None

    monkeypatch.setattr(app_module, "GUMROAD_ACCESS_TOKEN", "test-token")
    monkeypatch.setattr(app_module, "gumroad_find_sale", broken)
    page = client.post(RETRIEVE, data={"email": "never-seen@example.org"})
    assert page.status_code == 200
    assert "could not be checked" in page.text


def test_retrieve_emails_the_link_instead_of_printing_it(client, app_module, monkeypatch):
    post_ping(client, sale_id="sale_D7", email="mailed@example.com")
    session = app_module.store.get_by_order("sale_D7")
    sent = []

    async def fake_send(to, subject, text, html):
        sent.append((to, subject, text))
        return "sent (webhook)"

    monkeypatch.setattr(app_module.notify, "mode", lambda: "webhook")
    monkeypatch.setattr(app_module.notify, "send", fake_send)
    page = client.post(RETRIEVE, data={"email": "mailed@example.com"})

    assert sent and sent[0][0] == "mailed@example.com"
    assert f"/start?token={session['token']}" in sent[0][2]   # the link went into the mail
    assert "Sent to ma***@example.com" in page.text
    assert session["token"] not in page.text                   # and not onto the screen


def test_retrieve_falls_back_to_the_screen_when_email_fails(client, app_module, monkeypatch):
    post_ping(client, sale_id="sale_D8", email="bounce@example.com")
    session = app_module.store.get_by_order("sale_D8")

    async def failing_send(to, subject, text, html):
        return "failed: connection refused"

    monkeypatch.setattr(app_module.notify, "mode", lambda: "smtp")
    monkeypatch.setattr(app_module.notify, "send", failing_send)
    page = client.post(RETRIEVE, data={"email": "bounce@example.com"})
    assert f"/start?token={session['token']}" in page.text
    assert "could not email" in page.text


def test_retrieve_force_show_keeps_the_link_on_screen(client, app_module, monkeypatch):
    post_ping(client, sale_id="sale_D9", email="both@example.com")
    session = app_module.store.get_by_order("sale_D9")
    monkeypatch.setattr(app_module.notify, "mode", lambda: "webhook")
    monkeypatch.setattr(app_module, "RETRIEVE_SHOW_ON_SCREEN", True)

    async def fake_send(to, subject, text, html):      # pragma: no cover - not reached
        return "sent (webhook)"

    monkeypatch.setattr(app_module.notify, "send", fake_send)
    page = client.post(RETRIEVE, data={"email": "both@example.com"})
    assert f"/start?token={session['token']}" in page.text


def test_health_reports_the_recovery_path(client):
    data = client.get("/health").json()
    assert data["retrieve"]["path"] == "/retrieve"
    assert data["retrieve"]["gumroad_api"] is False
    assert data["email_delivery"]["mode"] == "off"


# ---------------------------------------------------------------------------
# Email backend selection (what the buyer's link is sent through)
# ---------------------------------------------------------------------------

def test_email_backend_env_selects_the_road(monkeypatch):
    import notify

    monkeypatch.setenv("SMTP_HOST", "smtp.example.com")
    monkeypatch.setenv("SMTP_USER", "shop@example.com")
    monkeypatch.setenv("SMTP_PASSWORD", "app-password")
    monkeypatch.setenv("EMAIL_WEBHOOK_URL", "")
    monkeypatch.setenv("EMAIL_WEBHOOK_SECRET", "")
    monkeypatch.setenv("EMAIL_BACKEND", "auto")
    assert notify.mode() == "smtp"                 # SMTP alone

    monkeypatch.setenv("EMAIL_WEBHOOK_URL", "https://script.example/exec")
    monkeypatch.setenv("EMAIL_WEBHOOK_SECRET", "hook-secret")
    assert notify.mode() == "webhook"              # auto prefers the webhook
    monkeypatch.setenv("EMAIL_BACKEND", "smtp")
    assert notify.mode() == "smtp"                 # forced SMTP
    monkeypatch.setenv("EMAIL_BACKEND", "off")
    assert notify.mode() == "off"                  # forced off

    monkeypatch.setenv("EMAIL_BACKEND", "webhook")
    monkeypatch.setenv("EMAIL_WEBHOOK_SECRET", "")
    assert notify.mode() == "off"                  # webhook asked for but not configured

    monkeypatch.setenv("SMTP_PASSWORD", "")
    monkeypatch.setenv("EMAIL_BACKEND", "auto")
    assert notify.mode() == "off"


def test_off_backend_keeps_the_link_out_of_a_disabled_mailer(monkeypatch):
    import notify

    monkeypatch.setenv("EMAIL_BACKEND", "off")
    monkeypatch.setenv("SMTP_HOST", "smtp.example.com")
    monkeypatch.setenv("SMTP_USER", "shop@example.com")
    monkeypatch.setenv("SMTP_PASSWORD", "app-password")
    assert notify.mode() == "off"
    assert "EMAIL_WEBHOOK_URL" in notify.status()["hint"]


def test_access_email_carries_the_retrieve_url():
    import notify

    subject, text, html = notify.access_email("https://example.test/start?token=abc", "K-Saju",
                                              "https://example.test/retrieve")
    assert "Your K-Saju reading is ready" in subject
    assert "https://example.test/start?token=abc" in text
    assert "https://example.test/retrieve" in text and "https://example.test/retrieve" in html


def test_retrieve_email_lists_every_link():
    import notify

    subject, text, html = notify.retrieve_email(
        [("Open your reading", "https://example.test/start?token=abc"),
         ("Your written report", "https://example.test/report/rep_1")],
        "K-Saju", "bu***@example.com")
    assert "K-Saju" in subject
    for url in ("https://example.test/start?token=abc", "https://example.test/report/rep_1"):
        assert url in text and url in html
    assert "bu***@example.com" in text



# ---------------------------------------------------------------------------
# Legal pages: /privacy, /terms, and the links to them on every page
# ---------------------------------------------------------------------------

LEGAL_LINKS = ('href="/privacy"', 'href="/terms"', 'mailto:kfortune.voice@gmail.com')


def test_privacy_page_is_public_and_spells_out_the_data(client):
    response = client.get("/privacy")
    assert response.status_code == 200
    body = response.text
    assert "Privacy Policy" in body
    for phrase in ("birth date", "birth time", "gender",
                   "OpenAI Realtime API", "Gumroad", "up to 3 days",
                   "never receives or stores your card number",
                   "kfortune.voice@gmail.com"):
        assert phrase in body, phrase
    # The page is a public document: nothing of the operator's private life in it.
    assert "ij0307" not in body
    assert "010-" not in body


def test_terms_page_is_public_and_disclaims_professional_advice(client):
    response = client.get("/terms")
    assert response.status_code == 200
    body = response.text
    assert "Terms of Service" in body
    for phrase in ("for personal reflection and cultural\n        entertainment only",
                   "not</b> medical", "$4.99", "18 years old", "Gumroad",
                   "kfortune.voice@gmail.com"):
        assert phrase in body, phrase


def test_terms_page_states_the_seven_day_money_back_guarantee(client):
    """The operator's policy (2026-12-22): every purchase has a 7-day money-back guarantee."""
    body = client.get("/terms").text
    lowered = body.lower()
    assert "7-day money-back guarantee" in lowered
    assert "7 days of purchase" in lowered
    assert "full amount you paid" in lowered
    assert "replacement session link" in lowered
    assert "all sales are final" not in lowered
    assert "non-refundable" not in lowered


def test_landing_page_promises_the_same_seven_day_guarantee(client):
    """The public FAQ and footers must match the terms and the Gumroad checkout."""
    body = client.get("/").text
    lowered = body.lower()
    assert "Can I get a refund?" in body
    assert "7-day money-back guarantee" in lowered
    assert "All sales are final" not in body
    assert "final sale" not in lowered


def test_legal_pages_link_to_each_other(client):
    privacy = client.get("/privacy").text
    terms = client.get("/terms").text
    assert 'href="/terms"' in privacy and 'href="/privacy"' in terms


def test_every_public_page_links_to_privacy_terms_and_contact(client):
    for path in ("/", "/thanks", "/retrieve", "/privacy", "/terms", "/start?token=nope"):
        body = client.get(path).text
        for link in LEGAL_LINKS:
            assert link in body, (path, link)


def test_the_reading_room_and_the_report_carry_the_legal_links(client, app_module,
                                                               birth_payload, monkeypatch):
    mock_secret(monkeypatch, app_module)
    mock_report(monkeypatch, app_module)
    token = demo_token(client)
    room = client.get(f"/start?token={token}")
    assert room.status_code == 200
    for link in LEGAL_LINKS:
        assert link in room.text, link

    started = start_session(client, token, birth_payload).json()
    finished = client.post("/api/consult/finish", json={
        "session_id": started["session_id"],
        "turns": [{"role": "master", "text": "Welcome."}], "duration_sec": 40})
    report = client.get(f"/report/{finished.json()['report_id']}")
    assert report.status_code == 200
    for link in LEGAL_LINKS:
        assert link in report.text, link


# ---------------------------------------------------------------------------
# The ten AI readers: lineup, voices, selection and prompt wiring
# ---------------------------------------------------------------------------

def test_the_lineup_has_ten_readers_with_ten_distinct_voices(client):
    data = client.get("/api/readers").json()
    assert data["count"] == 10
    assert data["default"] == "haneul"
    readers = data["readers"]
    assert len(readers) == 10
    assert len({reader["id"] for reader in readers}) == 10
    voices = [reader["voice"] for reader in readers]
    assert len(set(voices)) == 10                        # no two readers share a voice
    assert set(voices) <= {"alloy", "ash", "ballad", "coral", "echo",
                           "sage", "shimmer", "verse", "marin", "cedar"}
    for reader in readers:
        assert reader["name"] and reader["title"] and reader["specialty"]
        assert reader["tone"] and reader["voice_tone"]
        assert reader["avatar_url"] == f"/static/readers/{reader['id']}.png"
        assert "persona_prompt" not in reader            # the system prompt never leaves the server


def test_the_lineup_covers_the_five_topics_two_by_two(client):
    readers = client.get("/api/readers").json()["readers"]
    topics = [reader["topic"] for reader in readers]
    for topic in ("Overall", "Love", "Career", "Wealth", "2027 New Year"):
        assert topics.count(topic) == 2, topic


def test_landing_shows_all_ten_readers_with_an_ai_badge(client):
    body = client.get("/").text
    assert "Ten Korean readers — ten voices to sit with" in body
    for reader_id in ("haneul", "jiwoo", "yuna", "minho", "chaewon",
                      "doyun", "seoyeon", "taeyang", "areum", "jaeho"):
        assert f'data-reader="{reader_id}"' in body, reader_id
        assert f"/static/readers/{reader_id}.png" in body, reader_id
        assert f"/static/readers/{reader_id}.webp" in body, reader_id
    assert body.count("K-Saju · AI Reader") >= 10       # every card carries the badge
    assert "K-Saju AI readers, not human fortune tellers" in body
    assert "portraits are AI-generated" in body       # no portrait reads as a real person


def test_landing_portraits_are_served(client):
    for reader_id in ("haneul", "jiwoo", "yuna", "minho", "chaewon",
                      "doyun", "seoyeon", "taeyang", "areum", "jaeho"):
        response = client.get(f"/static/readers/{reader_id}.png")
        assert response.status_code == 200, reader_id
        assert response.headers["content-type"].startswith("image/")
        webp = client.get(f"/static/readers/{reader_id}.webp")
        assert webp.status_code == 200, reader_id
        assert webp.headers["content-type"] == "image/webp", reader_id


def test_demo_link_carries_the_chosen_reader(client):
    response = client.get("/demo-room?reader=yuna&mode=chat&dob=1990-05-14", follow_redirects=False)
    assert response.status_code == 303
    location = response.headers["location"]
    assert "token=" in location and "reader=yuna" in location
    page = client.get(location)
    assert page.status_code == 200
    assert 'class="pick" data-reader="yuna"' in page.text
    assert 'aria-pressed="true"' in page.text
    assert "Yuna — K-Saju · The Seoul Romance Reader" in page.text


def test_unknown_reader_on_demo_is_ignored(client):
    response = client.get("/demo-room?reader=not-a-reader&mode=chat&dob=1990-05-14", follow_redirects=False)
    assert response.status_code == 303
    assert "reader=" not in response.headers["location"]


def test_reader_choice_sets_the_realtime_voice_and_prompt(client, app_module,
                                                          birth_payload, monkeypatch):
    captured = {}

    async def fake_create(instructions, max_seconds=300, voice=None, modalities=None, create_response=False):
        captured["instructions"] = instructions
        captured["voice"] = voice
        return {"client_secret": "ek_test_123", "expires_at": 0,
                "model": "gpt-realtime-2.1", "voice": voice,
                "ttl_seconds": max_seconds + 180, "endpoint": "client_secrets"}

    monkeypatch.setattr(app_module.realtime, "configured", lambda: True)
    monkeypatch.setattr(app_module.realtime, "create_client_secret", fake_create)

    token = paid_token(client, app_module)
    response = client.post("/api/consult/start",
                           json={"token": token, "name": "Mina", "email": "mina@example.com",
                                 "reader_id": "yuna", "entry_mode": "voice",
                                 "birth": birth_payload})
    assert response.status_code == 200
    body = response.json()
    assert captured["voice"] == "shimmer"                        # Yuna's own voice
    assert body["voice"] == "shimmer"
    assert body["reader"]["id"] == "yuna" and body["reader"]["name"] == "Yuna"
    instructions = captured["instructions"]
    assert "Yuna" in instructions and "The Seoul Romance Reader" in instructions
    assert "AI K-Saju reader" in instructions
    assert "THE SEEKER'S CHART" in instructions                  # the chart is still injected
    assert body["opening"].startswith("The seeker has just joined")
    assert "Yuna" in body["opening"]

    # The session remembers the reader, so the report can name her.
    session = app_module.store.get(body["session_id"])
    assert session["reader_id"] == "yuna"


def test_every_reader_gets_its_own_voice_and_persona(client, app_module,
                                                     birth_payload, monkeypatch):
    import readers as reader_registry

    captured = []

    async def fake_create(instructions, max_seconds=300, voice=None, modalities=None, create_response=False):
        captured.append((voice, instructions))
        return {"client_secret": "ek_test_123", "expires_at": 0,
                "model": "gpt-realtime-2.1", "voice": voice,
                "ttl_seconds": max_seconds + 180, "endpoint": "client_secrets"}

    monkeypatch.setattr(app_module.realtime, "configured", lambda: True)
    monkeypatch.setattr(app_module.realtime, "create_client_secret", fake_create)

    for reader in reader_registry.READERS:
        # Paid sessions: a voice reading is what carries a Realtime voice and persona
        # now that the free preview is typed.
        token = paid_token(client, app_module, email=f"{reader['id']}@example.com")
        response = client.post("/api/consult/start",
                               json={"token": token, "reader_id": reader["id"],
                                     "birth": birth_payload})
        assert response.status_code == 200, reader["id"]
        voice, instructions = captured[-1]
        assert voice == reader["voice"], reader["id"]
        assert reader["name"] in instructions
        assert reader["persona_prompt"][:40] in instructions


def test_unknown_reader_falls_back_to_haneul_and_coral(client, app_module,
                                                       birth_payload, monkeypatch):
    mock_secret(monkeypatch, app_module)
    body = start_session(client, paid_token(client, app_module), birth_payload).json()
    assert body["voice"] == "coral"
    assert body["reader"]["id"] == "haneul"
    assert "Haneul" in body["opening"]

    token = paid_token(client, app_module, email="nobody@example.com")
    response = client.post("/api/consult/start",
                           json={"token": token, "reader_id": "nobody",
                                 "birth": birth_payload})
    assert response.status_code == 200
    assert response.json()["voice"] == "coral"
    assert response.json()["reader"]["id"] == "haneul"


def test_consult_page_offers_all_ten_readers_to_pick(client):
    token = demo_token(client)
    page = client.get(f"/start?token={token}")
    assert page.status_code == 200
    # The typed preview picks a reader too, without promising ten voices to a room
    # that has no microphone.
    assert "Your K-Saju AI reader" in page.text
    assert "10 voices" not in page.text
    for reader_id in ("haneul", "jiwoo", "yuna", "minho", "chaewon",
                      "doyun", "seoyeon", "taeyang", "areum", "jaeho"):
        assert f'data-reader="{reader_id}"' in page.text, reader_id
    assert "Every reader is a K-Saju AI reader, not a human" in page.text


def test_report_names_the_reader_who_gave_the_reading(client, app_module,
                                                      birth_payload, monkeypatch):
    mock_secret(monkeypatch, app_module)
    mock_report(monkeypatch, app_module)
    started = client.post("/api/consult/start",
                          json={"token": demo_token(client), "reader_id": "seoyeon",
                                "birth": birth_payload}).json()
    finished = client.post("/api/consult/finish", json={
        "session_id": started["session_id"],
        "turns": [{"role": "master", "text": "Money has three doors."},
                  {"role": "seeker", "text": "Which one is mine?"}],
        "duration_sec": 120})
    report_id = finished.json()["report_id"]

    page = client.get(f"/report/{report_id}")
    assert page.status_code == 200
    assert "Seoyeon" in page.text and "The Quiet Alchemist" in page.text
    assert "K-Saju · AI Reader" in page.text
    assert "Master Seoyeon" in page.text
    assert "Master Haneul" not in page.text

    download = client.get(f"/report/{report_id}.md")
    assert "Master Seoyeon" in download.text
    assert "K-Saju AI reader" in download.text


def test_fallback_report_signs_with_the_chosen_reader(birth_payload):
    import prompts
    import readers as reader_registry
    import saju

    chart = saju.build_chart(saju.BirthInput.from_dict(birth_payload))
    reader = reader_registry.get_reader("jiwoo")
    report = prompts.fallback_report(chart, "", reader)
    closing = report["sections"][-1]["body"]
    assert "지우 — Master Jiwoo" in closing
    assert prompts.transcript_text([{"role": "master", "text": "Hello."}], reader) \
        == "Master Jiwoo: Hello."


def test_master_instructions_are_reader_specific(birth_payload):
    import prompts
    import readers as reader_registry
    import saju

    chart = saju.build_chart(saju.BirthInput.from_dict(birth_payload))
    prompts_seen = {}
    for reader in reader_registry.READERS:
        text = prompts.build_master_instructions(chart, reader)
        assert f"Master {reader['name']}" in text
        assert reader["persona_prompt"].split(".")[0] in text
        assert "AI K-Saju reader" in text
        assert "THE SEEKER'S CHART" in text
        prompts_seen[reader["id"]] = text
    assert len(set(prompts_seen.values())) == 10         # ten different characters


def test_every_reader_card_opens_the_free_chart_with_its_name(client):
    """One tap chooses the reader; the free chart is the door under every face."""
    import readers as reader_registry

    body = client.get("/").text
    for reader in reader_registry.READERS:
        assert f'aria-label="Chat free for 60 seconds with {reader["name"]}"' in body, reader["id"]
        assert f'aria-label="Chat free for 60 seconds with {reader["name"]}"' in body, reader["id"]
    # Each card's own door is the free chart; the one typed-question door sits
    # under the chart result, never on a card.
    assert body.count('data-demo-door') == 1
    assert 'id="chartChatCta" href="#chart" data-demo-door' in body
    # Both the reel and the full grid carry the free-chart door on every reader.
    assert body.count('class="roll-enter roll-chart"') == 10
    assert body.count('class="entry-btn entry-chart"') == 10
    # The card itself still selects the reader.
    assert 'class="reader-choose"' in body
    assert "Selected ✓" in body


def test_a_card_door_reaches_that_readers_room_in_the_chosen_mode(client):
    response = client.get("/demo-room?reader=jiwoo&mode=chat&dob=1990-05-14", follow_redirects=False)
    assert response.status_code == 303
    location = response.headers["location"]
    assert "reader=jiwoo" in location and "mode=chat" in location
    page = client.get(location)
    assert page.status_code == 200
    assert 'class="pick" data-reader="jiwoo"' in page.text
    assert 'aria-pressed="true"' in page.text
    assert 'entryMode: "chat"' in page.text


def test_first_screen_rolls_the_ten_faces_in_a_carousel(client):
    """Faces, doors and prices first, in a strip, right under the title."""
    body = client.get("/").text
    assert 'id="readerRoll"' in body and 'id="reelTrack"' in body
    assert body.count('class="roll-card') == 10
    assert body.count('class="roll-enter roll-chart"') == 10  # the free chart on every face
    assert body.count('class="roll-buy"') == 10               # and the price, right there
    for reader_id in ("haneul", "jiwoo", "yuna", "minho", "chaewon",
                      "doyun", "seoyeon", "taeyang", "areum", "jaeho"):
        assert f'data-reader="{reader_id}"' in body, reader_id
    for topic in ("Overall", "Love", "Career", "Wealth", "2027 New Year"):
        assert f'>{topic}</span>' in body, topic
    # The reel comes before every other section, the free chart included.
    assert body.index('id="readerRoll"') < body.index('id="readers"')
    assert body.index('id="readerRoll"') < body.index('id="chartForm"')
    assert "Swipe" in body or "swipe" in body

    css = client.get("/static/styles.css").text
    assert ".reel-viewport" in css and ".roll-card" in css and ".roll-face" in css
    js = client.get("/static/landing.js").text
    assert 'getElementById("readerRoll")' in js and "setupReel" in js
    # The strip can be paused and loops without a seam.
    assert 'id="reelToggle"' in body and "cloneNode" in js


def test_the_quiet_reader_cta_promises_the_same_free_chat(client):
    """The button under the lineup says the free chat question, not a static chart."""
    body = client.get("/").text
    assert "Start a 60-Second Free Chat" in body
    assert 'id="heroFreeChat"' in body
    assert "Calculate my free K-Saju chart" not in body
    assert "for the free 60-second chat and the paid session" in body
    assert "for the free chart and the paid session" not in body
    # The door leads to the same free question room as every face on the page.
    hero = body[body.index('id="heroFreeChat"') - 120:body.index('id="heroFreeChat"')]
    assert 'href="#chart"' in hero
    js = client.get("/static/landing.js").text
    assert 'heroFreeChat' in js and "freeChatHref" in js


def test_hero_keeps_one_line_copy_and_folds_the_long_story(client):
    """The first screen is photos and three doors; the essay sits folded below them."""
    body = client.get("/").text
    assert "10 K-culture AI readers · <b>$4.99 once</b>" in body
    assert "Free 60-second chat" in body
    assert "Book 5-min reading · $4.99" in body
    folded = body.index('<details class="hero-more">')
    folded_block = body[folded:body.index("</details>", folded)]
    assert "Not a static PDF" in folded_block             # the long copy is collapsed
    assert "Not Chinese BaZi" in folded_block
    assert 'id="heroLegal"' in body
    assert "not licensed medical, legal, financial" in body


def test_reader_lineup_comes_first_before_the_free_chart(client):
    """The portraits and the two doors open the page."""
    body = client.get("/").text
    assert body.index('id="readers"') < body.index('id="chartForm"')
    assert body.index('id="readers"') < body.index('class="kstrip"')
    # The free chart is still on the page, unchanged, just below the lineup.
    assert "See My Free 2027 Chart →" in body
    assert 'id="chartResult"' in body


def test_reader_card_photo_cannot_overflow_its_column(client):
    """The mobile bug was a fixed 104px portrait in an 84px column: keep the CSS bounded."""
    css = client.get("/static/styles.css").text
    assert "grid-template-columns: minmax(0, 104px) minmax(0, 1fr)" in css
    assert ".reader-photo { display: block; width: 100%; max-width: 104px; overflow: hidden;" in css
    assert "width: 100%; max-width: 100%; height: auto; aspect-ratio: 1 / 1;" in css
    assert ".reader-body { display: flex; flex-direction: column; gap: 3px; min-width: 0; }" in css
    # The badge is no longer absolutely positioned over the portrait.
    badge = css[css.index(".reader-ai-badge {"):]
    badge = badge[:badge.index("}")]
    assert "position: absolute" not in badge
    assert "display: inline-block" in badge


def test_paid_cta_sits_between_the_lineup_and_the_free_chart(client):
    body = client.get("/").text
    assert 'id="reader-offer"' in body
    assert body.index('id="readers"') < body.index('id="reader-offer"')
    assert body.index('id="reader-offer"') < body.index('id="chartForm"')
    assert "Five minutes with a warm friend who reads charts" in body
    assert 'id="offerReader"' in body and 'id="offerDemo"' not in body
    # The existing pricing section is untouched.
    assert 'id="pricing"' in body and "One reading, one price" in body


def test_paid_cta_uses_the_configured_checkout(client, app_module, monkeypatch):
    monkeypatch.setattr(app_module, "GUMROAD_CHECKOUT_URL",
                        "https://kfortune.gumroad.com/l/ksaju")
    monkeypatch.setattr(app_module, "PAYMENT_PROVIDER", "gumroad")
    body = client.get("/").text
    offer = body[body.index('id="reader-offer"'):body.index('id="chart-section"')]
    assert 'href="https://kfortune.gumroad.com/l/ksaju?wanted=true"' in offer
    assert "$4.99" in offer
    assert "no subscription" in offer.lower()
    assert 'href="/demo' not in offer           # the one-minute demo is gone from the offer


# ---------------------------------------------------------------------------
# One-step checkout: Gumroad's ?wanted=true skips the product page
# ---------------------------------------------------------------------------

def test_gumroad_links_open_the_card_form_in_one_step(client, app_module, monkeypatch):
    monkeypatch.setattr(app_module, "GUMROAD_CHECKOUT_URL",
                        "https://ijaydreamer66.gumroad.com/l/k-saju-voice")
    monkeypatch.setattr(app_module, "PAYMENT_PROVIDER", "gumroad")
    body = client.get("/").text
    links = [chunk.split('"')[0] for chunk in body.split('href="')
             if "gumroad.com/l/k-saju-voice" in chunk]
    assert links, "no Gumroad link on the landing page"
    for link in links:
        assert link.endswith("?wanted=true"), link
    # The offer box under the lineup uses the same direct link.
    offer = body[body.index('id="reader-offer"'):body.index('id="chart-section"')]
    assert 'href="https://ijaydreamer66.gumroad.com/l/k-saju-voice?wanted=true"' in offer


def test_direct_checkout_keeps_an_existing_wanted_flag(app_module):
    direct = app_module.direct_checkout
    assert direct("https://x.gumroad.com/l/abc?wanted=true") == "https://x.gumroad.com/l/abc?wanted=true"
    assert direct("https://x.gumroad.com/l/abc?wanted=false") == "https://x.gumroad.com/l/abc?wanted=true"
    assert direct("https://x.gumroad.com/l/abc?wanted=true&src=promo") == \
        "https://x.gumroad.com/l/abc?wanted=true&src=promo"
    assert direct("https://x.gumroad.com/l/abc") == "https://x.gumroad.com/l/abc?wanted=true"


def test_direct_checkout_leaves_other_providers_alone(app_module):
    lemonsqueezy = "https://store.lemonsqueezy.com/checkout/buy/abc"
    assert app_module.direct_checkout(lemonsqueezy) == lemonsqueezy
    assert app_module.direct_checkout("") == ""
    # A look-alike host is not Gumroad, however its address reads.
    lookalike = "https://pay.ksajuvoice.com.example.net/l/k-saju-extension"
    assert app_module.direct_checkout(lookalike) == lookalike


def test_direct_checkout_opens_the_gumroad_custom_domain_in_one_step(app_module):
    direct = app_module.direct_checkout
    assert direct("https://pay.ksajuvoice.com/l/k-saju-extension") == \
        "https://pay.ksajuvoice.com/l/k-saju-extension?wanted=true"
    assert direct("https://pay.ksajuvoice.com/l/k-saju-extension?ksession=abc") == \
        "https://pay.ksajuvoice.com/l/k-saju-extension?ksession=abc&wanted=true"
    assert direct("https://pay.ksajuvoice.com/l/k-saju-extension?wanted=true") == \
        "https://pay.ksajuvoice.com/l/k-saju-extension?wanted=true"


def test_demo_cap_cta_also_goes_straight_to_checkout(client, app_module, monkeypatch):
    monkeypatch.setattr(app_module, "GUMROAD_CHECKOUT_URL",
                        "https://ijaydreamer66.gumroad.com/l/k-saju-voice")
    monkeypatch.setattr(app_module, "DEMO_DAILY_CAP", 1)
    app_module.store.record_demo_hit("9.9.9.9")
    response = client.get("/demo-room?mode=chat&dob=1990-05-14", follow_redirects=False)
    assert response.status_code == 429
    assert "ijaydreamer66.gumroad.com/l/k-saju-voice?wanted=true" in response.text


# ---------------------------------------------------------------------------
# A short intake: four things, the rest folded away (the paid room)
# ---------------------------------------------------------------------------

def paid_token(client, app_module, email="mina@example.com") -> str:
    """A paid reading that has not been opened yet — the full private intake."""
    import uuid
    return app_module.store.create_session(kind="paid", email=email,
                                           order_id="sale_intake_" + uuid.uuid4().hex[:8])["token"]


def test_consult_intake_asks_the_calendar_and_the_hour_in_the_open(client, app_module):
    """The paid room asks the date and, right under it, solar or lunar and the
    born hour: a lunar birthday read as solar draws the wrong chart. The first
    name, the address and the time zone are answers a buyer can skip, so they
    stay inside one closed <details> block with their ids intact."""
    token = paid_token(client, app_module)
    page = client.get(f"/start?token={token}").text

    head = page.index('<details class="optional-fields">')
    body = page.index('</details>', head)
    folded = page[head:body]
    for essential in ('id="birthDate"', 'id="calendar"', 'data-calendar="solar"',
                      'data-calendar="lunar"', 'id="birthTime"', 'id="timeKnown"',
                      'data-gender="female"', 'data-gender="male"',
                      'data-concern="new_year"'):
        assert essential in page, essential
        assert page.index(essential) < head, essential
    assert page.index('id="beginBtn"') > head          # the button closes the screen
    for field_id in ('id="email"', 'id="tz"', 'id="name"'):
        assert field_id in folded, field_id
    assert "Optional details — birth city, first name, email, time zone" in page
    assert "<details class=\"optional-fields\" open" not in page      # closed by default
    # No hour is invented: the time field opens empty and its "unknown" box off.
    assert 'id="birthTime" value=' not in page
    assert 'id="timeKnown" checked' not in page


def test_consult_intake_still_starts_a_reading_with_defaults(client, app_module,
                                                             birth_payload, monkeypatch):
    """Folding the fields must not change what the session receives."""
    mock_secret(monkeypatch, app_module)
    populated = app_module.store.create_session(kind="demo")["token"]
    page = client.get(f"/start?token={populated}").text
    assert "Solar · 양력" in page and "Lunar · 음력" in page
    assert "<select id=\"tz\">" in page

    token = app_module.store.create_session(kind="demo")["token"]
    response = client.post("/api/consult/start",
                           json={"token": token, "reader_id": "yuna", "birth": birth_payload})
    assert response.status_code == 200
    assert response.json()["reader"]["id"] == "yuna"


# ---------------------------------------------------------------------------
# The free demo: one date, one tap  (demo_starts → demo_plays)
# ---------------------------------------------------------------------------

def test_free_demo_asks_for_a_date_and_an_optional_gender(client):
    """The free room shows the date, one optional gender tap and a start button —
    no name, no email and no chat/voice cards standing between the visitor and the tap."""
    token = demo_token(client)
    page = client.get(f"/start?token={token}&reader=yuna&mode=chat").text

    # The one required field, with both ways of entering it.
    assert 'id="birthDate"' in page and 'id="birthDateNative"' in page
    assert 'inputmode="numeric"' in page

    # One button, one door: the free preview is typed, so there is no voice
    # alternative beside it and no two-card choice screen.
    assert 'id="beginBtn"' in page and "Start my 60-second free chat" in page
    assert 'id="startAlt"' not in page
    assert 'id="entryChoice"' not in page
    assert "Start chatting" not in page

    # The gender is one tap beside the date, and the chart works without it.
    fold = page.index('<details class="optional-fields">')
    assert page.index('data-gender="female"') < fold
    assert page.index('data-gender="male"') < fold
    assert 'class="opt"' in page and "optional" in page
    # The date, the calendar, the gender and the button are the whole first
    # screen: the button closes it, and the hour, the reader rail, the city and
    # the name, focus and time zone wait folded underneath.
    assert page.index('data-calendar="lunar"') < fold
    assert page.index('id="beginBtn"') < fold
    for folded_id in ('id="birthTime"', 'id="timeKnown"', 'id="name"', 'id="concern"', 'id="tz"'):
        assert page.index(folded_id) > fold, folded_id
    assert "<details class=\"optional-fields\" open" not in page
    assert 'id="email"' not in page                      # never asked in the demo
    assert "Optional: reader, birth time, birth city, focus, time zone" in page

    # What was there before is still there: the reader rail, the AI disclosure,
    # the 60-second promise and the full legal notice.
    assert 'class="reader-pick reader-rail"' in page and 'class="pick" data-reader="yuna"' in page
    assert "a K-Saju AI reader" in page and "not a human" in page.lower()
    assert "Free chat preview · 60 seconds · Text only · No mic" in page
    assert "not licensed medical, legal, financial or mental health advice" in page
    assert 'id="demoPanel"' in page and "$4.99" in page
    assert 'id="transcript"' in page


def test_a_voice_link_to_the_free_preview_still_opens_a_typed_room(client):
    """An old `mode=voice` link is answered with the typed room, not a microphone."""
    token = demo_token(client)
    page = client.get(f"/start?token={token}&mode=voice").text
    assert "Start my 60-second free chat" in page
    assert "Start 1-Min Free Voice" not in page
    assert 'entryMode: "chat"' in page


def test_free_demo_start_needs_only_the_birth_date(client, app_module, monkeypatch, birth_payload):
    """No name and no email: the demo still opens, and the visit is counted as
    a demo play plus the chat door it came through."""
    mock_secret(monkeypatch, app_module)
    token = demo_token(client)
    response = client.post("/api/consult/start",
                           json={"token": token, "birth": birth_payload, "entry_mode": "chat"})
    assert response.status_code == 200
    body = response.json()
    assert body["max_seconds"] == 60
    assert body["chart"]["four_pillars"] == "庚午 庚辰 庚午 癸未"

    session = app_module.store.get_by_token(token)
    assert session["status"] == "started"
    assert not (session.get("name") or "").strip()
    assert not (session.get("email") or "").strip()


def test_the_demo_intake_and_the_paid_intake_are_different_screens(client, app_module):
    import uuid
    demo = client.get(f"/start?token={demo_token(client)}").text
    paid = client.get("/start?token={}".format(
        app_module.store.create_session(kind="paid", email="mina@example.com",
                                        order_id="sale_" + uuid.uuid4().hex[:8])["token"])).text
    assert 'class="intake intake-fast"' in demo and 'class="intake intake-fast"' not in paid
    assert 'id="email"' in paid                       # a paid reading keeps the report address
    assert "Optional details — birth city, first name, email, time zone" in paid
    assert 'id="entryChoice"' in paid and 'id="entryChoice"' not in demo


# ---------------------------------------------------------------------------
# Paid continuation: five more minutes, bought each time
# ---------------------------------------------------------------------------

def paid_reading(client, app_module, monkeypatch, birth_payload, email="mina@example.com"):
    """A paid reading that is already open in the voice room."""
    mock_secret(monkeypatch, app_module)
    import uuid
    session = app_module.store.create_session(kind="paid", email=email,
                                              order_id="sale_read_" + uuid.uuid4().hex[:8])
    started = start_session(client, session["token"], birth_payload)
    assert started.status_code == 200
    return started.json()["session_id"]


def extension_ping(client, session_id="", sale_id="ext_1", **overrides):
    body = {
        "sale_id": sale_id,
        "product_id": "prod_ext",
        "product_permalink": "k-saju-extension",
        "product_name": "K-Saju Extension — 5 more minutes",
        "price": "799",
    }
    if session_id:
        body["url_params[ksession]"] = session_id
    body.update(overrides)
    return post_ping(client, **body)


def test_paid_room_carries_the_paid_continuation(client, app_module, monkeypatch, birth_payload):
    mock_secret(monkeypatch, app_module)
    token = app_module.store.create_session(kind="paid", email="mina@example.com")["token"]
    page = client.get(f"/start?token={token}").text
    assert 'id="extendPanel"' in page
    assert "Continue for 5 more minutes — $4.99" in page
    assert "canExtend: true" in page
    assert "3:12" not in page                      # the timer is filled in by the script


def test_free_demo_has_no_continuation(client):
    page = client.get(f"/start?token={demo_token(client)}").text
    assert 'id="extendPanel"' not in page
    assert "Continue for 5 more minutes" not in page
    assert "canExtend: false" in page


def test_the_extension_checkout_carries_the_session(client, app_module, monkeypatch):
    monkeypatch.setattr(app_module, "GUMROAD_EXTENSION_URL",
                        "https://ijaydreamer66.gumroad.com/l/k-saju-extension")
    session = app_module.store.create_session(kind="paid", email="mina@example.com")
    session["chart"] = {"x": 1}
    app_module.store.save_birth(session["id"], {}, {"pillars": {}}, "Mina", "")
    response = client.post("/api/consult/extend/checkout", json={"session_id": session["id"]})
    assert response.status_code == 200
    data = response.json()
    assert data["price"] == "$4.99" and data["seconds"] == 300
    assert data["url"].startswith("https://ijaydreamer66.gumroad.com/l/k-saju-extension?")
    assert f"ksession={session['id']}" in data["url"]
    assert "wanted=true" in data["url"]


def test_the_extension_on_the_custom_domain_still_opens_in_one_step(client, app_module,
                                                                   monkeypatch):
    """The room's own link is served from pay.ksajuvoice.com now; both the
    session and the one-step flag have to survive that host."""
    monkeypatch.setattr(app_module, "GUMROAD_EXTENSION_URL",
                        "https://pay.ksajuvoice.com/l/k-saju-extension")
    session = app_module.store.create_session(kind="paid", email="mina@example.com")
    session["chart"] = {"x": 1}
    app_module.store.save_birth(session["id"], {}, {"pillars": {}}, "Mina", "")
    response = client.post("/api/consult/extend/checkout", json={"session_id": session["id"]})
    assert response.status_code == 200
    url = response.json()["url"]
    assert url.startswith("https://pay.ksajuvoice.com/l/k-saju-extension?")
    assert f"ksession={session['id']}" in url
    assert "wanted=true" in url


def test_time_is_not_added_before_the_payment_lands(client, app_module, monkeypatch, birth_payload):
    calls = []

    async def spy(instructions, max_seconds=300, voice=None, create_response=False):
        calls.append(max_seconds)
        return {"client_secret": "ek_spy", "expires_at": 0, "model": "gpt-realtime-2.1",
                "voice": voice or "marin", "ttl_seconds": 480, "endpoint": "client_secrets"}
    monkeypatch.setattr(app_module.realtime, "configured", lambda: True)
    monkeypatch.setattr(app_module.realtime, "create_client_secret", spy)

    session_id = paid_reading(client, app_module, monkeypatch, birth_payload)
    calls.clear()
    response = client.post("/api/consult/extend/claim", json={"session_id": session_id})
    assert response.status_code == 200
    assert response.json()["status"] == "pending"
    assert calls == []                             # no voice session, no cost, no time


def test_a_reading_without_a_chart_cannot_be_extended(client, app_module):
    session = app_module.store.create_session(kind="paid", email="mina@example.com")
    response = client.post("/api/consult/extend/claim", json={"session_id": session["id"]})
    assert response.status_code == 409


def test_demo_cannot_be_extended(client):
    token = demo_token(client)
    response = client.post("/api/consult/extend/checkout", json={"token": token})
    assert response.status_code == 403
    assert "free demo" in response.json()["detail"].lower()


def test_gumroad_extension_ping_adds_five_minutes(client, app_module, monkeypatch, birth_payload):
    monkeypatch.setattr(app_module, "GUMROAD_EXTENSION_PRODUCT_ID", "prod_ext")
    session_id = paid_reading(client, app_module, monkeypatch, birth_payload)
    before = app_module.store.stats().get("total", 0)

    response = extension_ping(client, session_id)
    assert response.status_code == 200
    body = response.json()
    assert body["extension"] is True and body["matched"] is True and body["session"] == session_id
    assert app_module.store.stats().get("total", 0) == before       # no new reading link minted
    assert app_module.store.get_by_order("ext_1") is None

    status = client.get(f"/api/consult/extend/status?session_id={session_id}").json()
    assert status["pending"] == 1 and status["used"] == 0


def test_extension_claim_gives_five_minutes_and_the_thread(client, app_module, monkeypatch, birth_payload):
    monkeypatch.setattr(app_module, "GUMROAD_EXTENSION_PRODUCT_ID", "prod_ext")
    seen = {}

    async def capture(instructions, max_seconds=300, voice=None, modalities=None, create_response=False):
        seen["instructions"] = instructions
        seen["max_seconds"] = max_seconds
        return {"client_secret": "ek_ext", "expires_at": 0, "model": "gpt-realtime-2.1",
                "voice": voice or "marin", "ttl_seconds": 480, "endpoint": "client_secrets"}
    session_id = paid_reading(client, app_module, monkeypatch, birth_payload)
    monkeypatch.setattr(app_module.realtime, "configured", lambda: True)
    monkeypatch.setattr(app_module.realtime, "create_client_secret", capture)
    extension_ping(client, session_id, sale_id="ext_2")
    turns = [{"role": "seeker", "text": "Will I move house this year?"},
             {"role": "master", "text": "Your month pillar points south — the move is already forming."}]

    response = client.post("/api/consult/extend/claim", json={"session_id": session_id, "turns": turns})
    assert response.status_code == 200
    data = response.json()
    assert data["status"] == "active"
    assert data["max_seconds"] == 300 and seen["max_seconds"] == 300
    assert "Will I move house this year?" in seen["instructions"]
    assert "continuation" in seen["instructions"].lower()
    assert "Do not greet them again" in seen["instructions"]
    assert "do not greet" in data["opening"].lower()

    # The block was spent by the claim, so a second claim waits for another payment.
    again = client.post("/api/consult/extend/claim", json={"session_id": session_id}).json()
    assert again["status"] == "pending" and again["used"] == 1


def test_one_payment_extends_one_time(client, app_module, monkeypatch, birth_payload):
    monkeypatch.setattr(app_module, "GUMROAD_EXTENSION_PRODUCT_ID", "prod_ext")
    session_id = paid_reading(client, app_module, monkeypatch, birth_payload)
    assert extension_ping(client, session_id, sale_id="ext_3").status_code == 200
    duplicate = extension_ping(client, session_id, sale_id="ext_3")
    assert duplicate.status_code == 200 and duplicate.json()["duplicate"] is True
    assert client.get(f"/api/consult/extend/status?session_id={session_id}").json()["pending"] == 1


def test_a_buyer_can_keep_buying_five_minutes(client, app_module, monkeypatch, birth_payload):
    monkeypatch.setattr(app_module, "GUMROAD_EXTENSION_PRODUCT_ID", "prod_ext")
    session_id = paid_reading(client, app_module, monkeypatch, birth_payload)
    for index in (1, 2):
        extension_ping(client, session_id, sale_id=f"ext_loop_{index}")
        data = client.post("/api/consult/extend/claim", json={"session_id": session_id}).json()
        assert data["status"] == "active", index
        assert data["extension_no"] == index
    status = client.get(f"/api/consult/extend/status?session_id={session_id}").json()
    assert status["used"] == 2 and status["pending"] == 0


def test_refunded_extension_is_taken_back(client, app_module, monkeypatch, birth_payload):
    monkeypatch.setattr(app_module, "GUMROAD_EXTENSION_PRODUCT_ID", "prod_ext")
    session_id = paid_reading(client, app_module, monkeypatch, birth_payload)
    extension_ping(client, session_id, sale_id="ext_refund")
    refund = extension_ping(client, session_id, sale_id="ext_refund",
                            refunded="true", resource_name="refund")
    assert refund.status_code == 200 and refund.json()["extension_revoked"] is True
    assert client.get(f"/api/consult/extend/status?session_id={session_id}").json()["pending"] == 0


def test_extension_ping_without_a_handle_finds_the_reading_by_email(client, app_module,
                                                                   monkeypatch, birth_payload):
    monkeypatch.setattr(app_module, "GUMROAD_EXTENSION_PRODUCT_ID", "prod_ext")
    session_id = paid_reading(client, app_module, monkeypatch, birth_payload, email="buyer@example.com")
    response = extension_ping(client, "", sale_id="ext_by_mail", email="Buyer@Example.com")
    assert response.status_code == 200
    assert response.json()["matched"] is True and response.json()["session"] == session_id


def test_report_and_extend_page_offer_the_continuation(client, app_module, monkeypatch, birth_payload):
    mock_report(monkeypatch, app_module)
    session_id = paid_reading(client, app_module, monkeypatch, birth_payload)
    token = app_module.store.get(session_id)["token"]
    finished = client.post("/api/consult/finish", json={
        "session_id": session_id,
        "turns": [{"role": "seeker", "text": "What about my career?"}],
        "duration_sec": 300,
    }).json()

    report_page = client.get(finished["url"]).text
    assert "Continue for 5 more minutes — $4.99" in report_page
    # One press from the report too: the card form for this reading opens in a
    # second tab, and the report stays behind it watching for the payment.
    assert "https://ijaydreamer66.gumroad.com/l/k-saju-extension" in report_page
    assert f"ksession={session_id}" in report_page
    assert 'target="_blank"' in report_page
    assert "/static/extend-watch.js" in report_page
    assert f'room: "/extend?token={token}"' in report_page

    extend_page = client.get(f"/extend?report={finished['report_id']}").text
    assert 'mode: "extend"' in extend_page
    assert "What about my career?" in extend_page          # the thread comes back with it
    assert "Continue for 5 more minutes — $4.99" in extend_page


def test_the_report_falls_back_to_the_room_without_a_product(client, app_module, monkeypatch,
                                                             birth_payload):
    """No extension product on sale means nothing to watch: the room is the door."""
    monkeypatch.setattr(app_module, "GUMROAD_EXTENSION_URL", "")
    mock_report(monkeypatch, app_module)
    session_id = paid_reading(client, app_module, monkeypatch, birth_payload)
    finished = client.post("/api/consult/finish", json={
        "session_id": session_id, "turns": [], "duration_sec": 300}).json()

    report_page = client.get(finished["url"]).text
    assert f"href=\"/extend?report={finished['report_id']}\"" in report_page
    assert "/static/extend-watch.js" not in report_page
    assert "ksession=" not in report_page


def test_finishing_after_an_extension_rewrites_the_same_report(client, app_module,
                                                              monkeypatch, birth_payload):
    monkeypatch.setattr(app_module, "GUMROAD_EXTENSION_PRODUCT_ID", "prod_ext")
    mock_report(monkeypatch, app_module)
    session_id = paid_reading(client, app_module, monkeypatch, birth_payload)
    first = client.post("/api/consult/finish", json={
        "session_id": session_id,
        "turns": [{"role": "seeker", "text": "First question."}],
        "duration_sec": 300,
    }).json()

    extension_ping(client, session_id, sale_id="ext_rewrite")
    client.post("/api/consult/extend/claim", json={"session_id": session_id})
    turns = [{"role": "seeker", "text": "First question."},
             {"role": "seeker", "text": "And the follow-up I paid for."}]
    second = client.post("/api/consult/finish", json={
        "session_id": session_id, "turns": turns, "duration_sec": 300,
    }).json()
    assert second["report_id"] == first["report_id"]        # the link the buyer has keeps working

    page = client.get(second["url"]).text
    assert "And the follow-up I paid for." in page
    session = app_module.store.get(session_id)
    assert session["duration_sec"] == 600
    assert session["extensions"] == 1


# ---------------------------------------------------------------------------
# The page that waits: the payment is noticed while the buyer is on Gumroad
# ---------------------------------------------------------------------------

def test_the_watch_endpoint_answers_with_the_counts_and_spends_nothing(
        client, app_module, monkeypatch, birth_payload):
    """The page behind the card form asks this every three seconds."""
    monkeypatch.setattr(app_module, "GUMROAD_EXTENSION_PRODUCT_ID", "prod_ext")
    session_id = paid_reading(client, app_module, monkeypatch, birth_payload)
    token = app_module.store.get(session_id)["token"]

    before = client.get(f"/api/consult/extend/watch?token={token}")
    assert before.status_code == 200
    state = before.json()
    assert state["pending"] == 0 and state["ready"] is False
    assert state["used"] == 0 and state["extensions"] == 0
    assert state["poll_seconds"] == 3 and state["seconds"] == 300

    extension_ping(client, session_id, sale_id="ext_watch_1")
    after = client.get(f"/api/consult/extend/watch?token={token}").json()
    assert after["pending"] == 1 and after["ready"] is True

    # Looking is not claiming: the five minutes are still there to open.
    claim = client.post("/api/consult/extend/claim", json={"session_id": session_id}).json()
    assert claim["status"] == "active"
    settled = client.get(f"/api/consult/extend/watch?token={token}").json()
    assert settled["pending"] == 0 and settled["used"] == 1 and settled["ready"] is False


def test_the_watch_endpoint_finds_the_reading_by_its_report(client, app_module, monkeypatch,
                                                             birth_payload):
    """The report page holds the report id as readily as the token."""
    mock_report(monkeypatch, app_module)
    session_id = paid_reading(client, app_module, monkeypatch, birth_payload)
    finished = client.post("/api/consult/finish", json={
        "session_id": session_id, "turns": [], "duration_sec": 300}).json()

    response = client.get(f"/api/consult/extend/watch?report={finished['report_id']}")
    assert response.status_code == 200 and response.json()["pending"] == 0


def test_the_watch_endpoint_refuses_what_cannot_be_extended(client, app_module):
    assert client.get(f"/api/consult/extend/watch?token={demo_token(client)}").status_code == 403
    assert client.get("/api/consult/extend/watch?token=not-a-link").status_code == 404
    chartless = app_module.store.create_session(kind="paid", email="mina@example.com")
    assert client.get(f"/api/consult/extend/watch?token={chartless['token']}").status_code == 409


def test_a_twenty_minute_wait_is_not_cut_off_by_the_limiter(client, app_module, monkeypatch,
                                                            birth_payload):
    """A patient buyer asks about 400 times; the checkout's small bucket is not spent."""
    session_id = paid_reading(client, app_module, monkeypatch, birth_payload)
    token = app_module.store.get(session_id)["token"]
    app_module._LIMITS.clear()

    for _ in range(250):
        assert client.get(f"/api/consult/extend/watch?token={token}").status_code == 200
    # Nothing of the checkout/claim allowance (180 an hour) was used up by it.
    assert not app_module._LIMITS.get("extend:testclient")


def test_the_end_screen_watches_for_the_payment(client, app_module, monkeypatch, birth_payload):
    """The screen that opened Gumroad stays, and notices the money itself."""
    session_id = paid_reading(client, app_module, monkeypatch, birth_payload)
    token = app_module.store.get(session_id)["token"]
    client.post("/api/consult/beat", json={"session_id": session_id, "segment_sec": 300})

    page = client.get(f"/start?token={token}")
    assert page.status_code == 409
    body = page.text
    assert 'id="continueBuy"' in body and 'target="_blank"' in body   # the card form, one press
    assert 'id="payWatch"' in body                                      # where the line appears
    assert "/static/extend-watch.js" in body
    # The watch is configured with this reading and the room it should open.
    assert f'token: "{token}"' in body
    assert f'room: "/extend?token={token}"' in body
    assert 'param: "token"' in body


def test_the_watch_script_polls_only_once_the_buy_button_is_pressed(client):
    """Served to both waiting pages: the pass it follows, and the guard against leaving twice."""
    script = client.get("/static/extend-watch.js")
    assert script.status_code == 200
    js = script.text
    assert "/api/consult/extend/watch?" in js          # one question, the cheap one
    assert "addEventListener(\"click\"" in js          # nothing is asked before the press
    assert "POLL_MS = 3000" in js                       # every three seconds
    assert "visibilityState !== \"hidden\"" in js       # a hidden tab asks nothing
    assert "window.location.href = cfg.room" in js      # the room opens by itself
    assert js.count("if (leaving) return") >= 2         # and only once
    assert "20 * 60 * 1000" in js                       # the wait has an end


def test_the_home_page_leads_with_the_paid_minutes_even_over_a_finished_report(
        client, app_module, monkeypatch, birth_payload):
    """Entering the site after paying: the five paid minutes come first, not the report."""
    monkeypatch.setattr(app_module, "GUMROAD_EXTENSION_PRODUCT_ID", "prod_ext")
    mock_report(monkeypatch, app_module)
    session_id = paid_reading(client, app_module, monkeypatch, birth_payload)
    token = app_module.store.get(session_id)["token"]
    client.get(f"/start?token={token}")                       # this browser's cookie
    client.post("/api/consult/finish", json={"session_id": session_id, "turns": [],
                                             "duration_sec": 300})
    assert "Your written report is ready" in client.get("/").text

    extension_ping(client, session_id, sale_id="ext_home_1")
    home = client.get("/").text
    assert 'id="resumeBar"' in home
    assert "Your 5 extra minutes are ready" in home
    assert "Continue my reading" in home
    assert f"/extend?token={token}" in home
    assert "resume-bar-ready" in home
    # The report is still a link away on the report page, but it does not win the slot.
    assert "Your written report is ready" not in home
    assert "Open my report" not in home


def test_the_home_page_leads_with_the_paid_minutes_mid_reading(client, app_module, monkeypatch,
                                                               birth_payload):
    """Minutes left in the room and a block already paid: the block is the errand."""
    monkeypatch.setattr(app_module, "GUMROAD_EXTENSION_PRODUCT_ID", "prod_ext")
    session_id = paid_reading(client, app_module, monkeypatch, birth_payload)
    token = app_module.store.get(session_id)["token"]
    client.get(f"/start?token={token}")
    client.post("/api/consult/beat", json={"session_id": session_id, "segment_sec": 120})
    assert "Resume my reading" in client.get("/").text

    extension_ping(client, session_id, sale_id="ext_home_2")
    home = client.get("/").text
    assert "Your 5 extra minutes are ready" in home
    assert f"/extend?token={token}" in home
    assert "Resume my reading" not in home


def test_the_home_page_drops_the_banner_once_the_block_is_opened(client, app_module, monkeypatch,
                                                                 birth_payload):
    monkeypatch.setattr(app_module, "GUMROAD_EXTENSION_PRODUCT_ID", "prod_ext")
    mock_report(monkeypatch, app_module)
    session_id = paid_reading(client, app_module, monkeypatch, birth_payload)
    token = app_module.store.get(session_id)["token"]
    client.get(f"/start?token={token}")
    finished = client.post("/api/consult/finish", json={"session_id": session_id, "turns": [],
                                                       "duration_sec": 300}).json()
    extension_ping(client, session_id, sale_id="ext_home_3")
    client.post("/api/consult/extend/claim", json={"session_id": session_id})

    home = client.get("/").text
    assert "Your 5 extra minutes are ready" not in home
    assert "Your written report is ready" in home
    assert f"/report/{finished['report_id']}" in home


def test_the_report_offers_the_paid_minutes_instead_of_asking_again(client, app_module, monkeypatch,
                                                                   birth_payload):
    """A block is already paid for: the report must not sell it a second time."""
    monkeypatch.setattr(app_module, "GUMROAD_EXTENSION_PRODUCT_ID", "prod_ext")
    mock_report(monkeypatch, app_module)
    session_id = paid_reading(client, app_module, monkeypatch, birth_payload)
    token = app_module.store.get(session_id)["token"]
    finished = client.post("/api/consult/finish", json={"session_id": session_id, "turns": [],
                                                       "duration_sec": 300}).json()
    extension_ping(client, session_id, sale_id="ext_report_1")

    page = client.get(finished["url"]).text
    assert "Your 5 extra minutes are ready" in page
    assert f'href="/extend?token={token}"' in page
    assert "Continue for 5 more minutes — $4.99" not in page      # nothing more to buy
    assert "/static/extend-watch.js" not in page                   # nothing to watch for


def test_health_reports_the_continuation(client):
    data = client.get("/health").json()
    assert data["extension"]["price"] == "$4.99"
    assert data["extension"]["seconds"] == 300
    assert data["extension"]["link_param"] == "ksession"
    # The waiting page's own, larger bucket is visible from the health check.
    assert data["extension"]["watch"]["path"] == "/api/consult/extend/watch"
    assert data["extension"]["watch"]["poll_seconds"] == 3
    assert data["extension"]["watch"]["asks_per_hour"] >= 400


def test_birth_date_can_be_typed_or_picked_from_a_calendar(client, app_module):
    """Typing the digits must be as valid as the calendar, on both entry points."""
    token = app_module.store.create_session(kind="demo")["token"]
    pages = {"landing": client.get("/").text, "consult": client.get(f"/start?token={token}").text}
    for name, page in pages.items():
        assert 'class="date-input"' in page, name
        assert 'id="birthDate"' in page, name
        assert 'inputmode="numeric"' in page, name
        assert 'placeholder="YYYY-MM-DD (e.g. 1988-05-14)"' in page, name
        assert 'id="birthDateNative"' in page, name
        assert 'min="1900-01-01"' in page and 'max="2050-12-31"' in page, name
        # The visible field is a text box now; the calendar lives beside it.
        assert '<input type="date" id="birthDate"' not in page, name
        assert page.index('id="birthDate"') < page.index('id="birthDateNative"'), name


def test_gender_is_visible_before_folding(client, app_module):
    """The gender chips are on the first screen; the first name is not asked for."""
    token = paid_token(client, app_module)
    pages = {"landing": client.get("/").text, "consult": client.get(f"/start?token={token}").text}
    for name, page in pages.items():
        assert 'data-gender="female"' in page, name
        assert 'data-gender="male"' in page, name
        fold = page.find('<details class="optional-fields">')
        assert fold == -1 or page.index('data-gender="female"') < fold, name
        assert fold == -1 or page.index('data-gender="male"') < fold, name
        # The name survives for a prefill, behind the fold.
        assert fold == -1 or page.index('id="name"') > fold, name
    # The landing page still keeps a name when one was given, so the room can prefill it.
    assert 'saved.name' in client.get("/static/landing.js").text


def test_an_extension_sale_is_recognised_without_the_url_parameter(app_module):
    """A ping that names the extension product must never mint a reading link."""
    identify = app_module.is_extension_ping
    assert identify("", "", {}, short_id="xjdsrh") is True
    assert identify("", "https://ijaydreamer66.gumroad.com/l/k-saju-extension", {}) is True
    assert identify("", "", {}, product_name="K-Saju Extension — 5 more minutes") is True
    assert identify("", "", {"ksession": "ses_x"}) is True
    # The reading product is still a reading.
    assert identify("", "k-saju-voice", {}, product_name="K-Saju Live Voice Reading") is False
    assert identify("", "", {}) is False


# ---------------------------------------------------------------------------
# Chat / Voice doors and the conversation-first room
# ---------------------------------------------------------------------------

def test_every_reader_card_carries_factual_specialty_tags(client):
    """Tags say what the AI reader reads — never a made-up popularity figure."""
    import readers as reader_registry

    body = client.get("/").text
    for reader in reader_registry.READERS:
        assert len(reader["tags"]) >= 2, reader["id"]
        for tag in reader["tags"]:
            assert tag.replace("&", "&amp;") in body, (reader["id"], tag)
    assert 'class="reader-tag"' in body and 'class="roll-tag"' in body
    joined = " ".join(tag.lower() for r in reader_registry.READERS for tag in r["tags"])
    for fake in ("5-star", "review", "order", "rated", "customer", "★"):
        assert fake not in joined


def test_no_invented_ratings_orders_or_reviews_anywhere(client):
    body = client.get("/").text
    for fake in ("4.9★", "4.9 / 5", "12k", "★★★★★", "verified reviews", "customers served",
                 "orders completed", "top rated", "best selling"):
        assert fake not in body, fake
    assert "K-Saju AI reader" in body          # every face is labelled as an AI


def test_consult_room_leads_with_the_bubble_conversation(client, app_module):
    token = paid_token(client, app_module)
    page = client.get(f"/start?token={token}").text
    assert 'class="chat" id="transcript"' in page
    assert 'class="room-bar"' in page                        # the compact reader bar
    assert 'id="stageTitle"' in page and 'id="stageSub"' in page
    assert 'class="wave" id="orb"' in page                   # state waveform in the bar
    assert 'id="chartStrip"' in page
    assert '<div class="typebox" id="typeBox">' in page      # input fixed at the bottom
    assert 'data-mode="chat"' in page and 'data-mode="voice"' in page
    assert 'class="chat-sys"' in page
    assert 'class="reader-line"' not in page                 # the old stage layout is gone
    css = client.get("/static/styles.css").text
    assert ".chat .turn.seeker .txt" in css and ".turn-face" in css and ".room-bar" in css
    js = client.get("/static/consult.js").text
    assert "switchMode" in js and "replaceTrack" in js and "sayTime" in js


def test_intake_offers_chat_or_voice_and_starts_in_the_chosen_mode(client, app_module):
    token = paid_token(client, app_module)
    chat = client.get(f"/start?token={token}&mode=chat").text
    assert 'id="entryChoice"' in chat
    assert 'data-entry-mode="chat"' in chat and 'data-entry-mode="voice"' in chat
    assert "Start chatting" in chat
    assert 'entryMode: "chat"' in chat
    voice = client.get(f"/start?token={token}").text
    assert "Begin the reading" in voice
    assert 'entryMode: "voice"' in voice


def test_the_price_is_one_configured_label_on_every_screen(client, app_module):
    assert app_module.PRICE_LABEL == "$4.99"
    # The single reading has only ever been sold at $4.99, so there is no honest
    # higher price to strike through: no fabricated anchor, no "Launch Special".
    assert app_module.LIST_PRICE_LABEL == ""
    assert app_module.price_context()["launch_offer"] is False
    body = client.get("/").text
    assert body.count("$4.99") >= 10
    assert "Launch Special" not in body
    assert "price-was" not in body
    assert "<s>$7.99</s>" not in body
    token = demo_token(client)
    room = client.get(f"/start?token={token}").text
    assert 'price: "$4.99"' in room and 'extendPrice: "$4.99"' in room
    assert "Launch Special" not in room and "price-was" not in room
    flat = " ".join(room.split())
    assert "One-time $4.99" in flat and "No subscription" in flat and "Instant access" in flat


def test_a_real_regular_price_only_shows_when_the_operator_sets_one(client, app_module,
                                                                     monkeypatch):
    """The launch badge stays available for a true discount — never on by default."""
    monkeypatch.setattr(app_module, "LIST_PRICE_LABEL", "$7.99")
    body = client.get("/").text
    assert '<s class="price-was">$7.99</s>' in body
    assert "Launch Special" in body
    assert "Launch Special" in body[body.index('id="pricing"'):]
    token = demo_token(client)
    room = client.get(f"/start?token={token}").text
    assert "Launch Special" in room and '<s class="price-was">$7.99</s>' in room


def test_no_launch_badge_when_the_price_is_not_discounted(client, app_module, monkeypatch):
    monkeypatch.setattr(app_module, "PRICE_LABEL", "$7.99")
    body = client.get("/").text
    assert "Launch Special" not in body
    assert "price-was" not in body


# --- the social share card (og:image / twitter:card) -------------------------

def test_landing_declares_the_social_share_card(client):
    body = client.get("/").text
    assert '<meta name="twitter:card" content="summary_large_image">' in body
    assert '<meta property="og:url" content="https://ksajuvoice.com/">' in body
    assert ('<meta property="og:image" content="https://ksajuvoice.com/static/og-card.png">'
            in body)
    assert ('<meta name="twitter:image" content="https://ksajuvoice.com/static/og-card.png">'
            in body)
    assert '<meta property="og:image:width" content="1200">' in body
    assert '<meta property="og:image:height" content="630">' in body


def test_share_description_leads_with_the_free_chart_and_the_one_price(client):
    body = client.get("/").text
    for key in ("og:description", "twitter:description"):
        lines = [line for line in body.splitlines()
                 if f'property="{key}"' in line or f'name="{key}"' in line]
        assert len(lines) == 1, key
        line = lines[0]
        assert "$4.99 one-time" in line, key
        assert "Free Korean Saju (BaZi / Four Pillars) chart in 10 seconds" in line, key
        assert "no signup" in line, key
        # No invented strikethrough in the share card either.
        assert "Launch Special" not in line and "(was" not in line, key


def test_share_description_shows_a_real_regular_price_when_one_is_set(client, app_module, monkeypatch):
    monkeypatch.setattr(app_module, "LIST_PRICE_LABEL", "$7.99")
    body = client.get("/").text
    line = next(line for line in body.splitlines() if 'property="og:description"' in line)
    assert "$4.99 Launch Special (was $7.99)" in line


def test_share_card_image_is_served_at_1200_by_630(client):
    import struct
    response = client.get("/static/og-card.png")
    assert response.status_code == 200
    assert response.headers["content-type"].startswith("image/")
    data = response.content
    assert data[:8] == b"\x89PNG\r\n\x1a\n"
    width, height = struct.unpack(">II", data[16:24])
    assert (width, height) == (1200, 630)


# ---------------------------------------------------------------------------
# The card form is Gumroad's own page, in its own tab
#
# An iframe was tried and taken out on 2026-12-09: Gumroad's checkout refuses
# Apple Pay / Google Pay inside a frame (only the card fields show), and the
# frame sat white for ~18 seconds on a phone. The buy buttons are now plain
# links to the one-step Gumroad checkout with target="_blank", so the visitor
# gets the wallet buttons the phone offers and the room stays behind the tab.
# ---------------------------------------------------------------------------

def _tags(body: str, marker: str) -> list[str]:
    import re
    return re.findall(r"<a[^>]*" + marker + r"[^>]*>", body)


def test_every_checkout_button_opens_gumroad_in_its_own_tab(client, app_module, monkeypatch):
    monkeypatch.setattr(app_module, "GUMROAD_CHECKOUT_URL",
                        "https://ijaydreamer66.gumroad.com/l/k-saju-voice")
    monkeypatch.setattr(app_module, "PAYMENT_PROVIDER", "gumroad")
    body = client.get("/").text
    tags = _tags(body, 'data-track="checkout"')
    assert len(tags) >= 8, len(tags)          # hero, reel, chart, offer, bar, ...
    for tag in tags:
        assert 'target="_blank"' in tag, tag
        assert 'rel="noopener"' in tag, tag
        assert "ijaydreamer66.gumroad.com/l/k-saju-voice?wanted=true" in tag, tag
    # Nothing stands between the tap and Gumroad: no frame, no modal, no script.
    assert "checkout-modal.js" not in body
    assert "kfCheckoutModal" not in body
    assert "<iframe" not in body


def test_the_room_sends_the_card_form_to_its_own_tab(client, app_module, monkeypatch):
    monkeypatch.setattr(app_module, "GUMROAD_CHECKOUT_URL",
                        "https://ijaydreamer66.gumroad.com/l/k-saju-voice")
    monkeypatch.setattr(app_module, "GUMROAD_EXTENSION_URL",
                        "https://ijaydreamer66.gumroad.com/l/k-saju-extension")
    monkeypatch.setattr(app_module, "PAYMENT_PROVIDER", "gumroad")
    body = client.get(f"/start?token={demo_token(client)}").text
    assert "checkout-modal.js" not in body and "kfCheckoutModal" not in body
    upsell = next(tag for tag in _tags(body, 'id="upsellBuy"'))
    assert 'target="_blank"' in upsell and 'rel="noopener"' in upsell
    assert "ijaydreamer66.gumroad.com/l/k-saju-voice?wanted=true" in upsell
    # The copy says where the payment happens, so nobody waits for a pop-up.
    assert "The card form opens in a new tab" in body


def test_the_iframe_checkout_is_gone(client):
    assert client.get("/static/checkout-modal.js").status_code == 404
    css = client.get("/static/styles.css").text
    assert "kf-co" not in css


def test_the_gumroad_link_is_still_one_step(client, app_module, monkeypatch):
    monkeypatch.setattr(app_module, "GUMROAD_CHECKOUT_URL",
                        "https://ijaydreamer66.gumroad.com/l/k-saju-voice")
    monkeypatch.setattr(app_module, "PAYMENT_PROVIDER", "gumroad")
    body = client.get("/").text
    for tag in _tags(body, 'data-track="checkout"'):
        href = tag.split('href="')[1].split('"')[0]
        assert href.endswith("?wanted=true"), href


def test_every_buy_press_is_still_counted(client, app_module):
    """The counter is the reason the buttons carry data-track: without it,
    "nobody bought" cannot be told apart from "nobody pressed buy"."""
    track = client.get("/static/track.js").text
    assert "checkout_click" in track and "extend_checkout_click" in track
    client.post("/api/track", json={"event": "checkout_click"})
    client.post("/api/track", json={"event": "extend_checkout_click"})
    counts = app_module.store.event_counts()
    assert counts.get("checkout_click", 0) == 1
    assert counts.get("extend_checkout_click", 0) == 1


def test_an_unknown_tracking_name_is_not_written(client, app_module):
    response = client.post("/api/track", json={"event": "made_up"})
    assert response.status_code == 204
    assert "made_up" not in app_module.store.event_counts()


# ---------------------------------------------------------------------------
# Looking at a paid room spends nothing
#
# A buyer lands on /start or /extend from a link, a receipt, the cookie or the
# back button. Until Voice or Chat is pressed, nothing may be claimed, opened
# or spent: a reading that is only being looked at must stay exactly as bought.
# ---------------------------------------------------------------------------

def test_opening_a_paid_reading_does_not_start_it(client, app_module):
    token = paid_token(client, app_module)
    before = app_module.store.get_by_token(token)
    response = client.get(f"/start?token={token}")
    assert response.status_code == 200
    after = app_module.store.get_by_token(token)
    assert after["status"] == "issued"          # not started by the page view
    assert not after.get("used_at")
    assert int(after.get("spent_sec") or 0) == 0
    assert int(after.get("extensions") or 0) == 0
    assert before["id"] == after["id"]


def test_reopening_a_live_reading_spends_no_second(client, app_module, monkeypatch, birth_payload):
    session_id = paid_reading(client, app_module, monkeypatch, birth_payload)
    assert app_module.store.record_spent(session_id, 95) == 95
    before = app_module.store.get(session_id)
    token = before["token"]
    for _ in range(2):                          # a reload, then the back button
        assert client.get(f"/start?token={token}").status_code == 200
    after = app_module.store.get(session_id)
    assert after["status"] == "started"
    assert int(after["spent_sec"]) == 95        # not a second more
    assert int(after.get("segment_base") or 0) == int(before.get("segment_base") or 0)
    assert not after.get("report_id")


def test_opening_the_extend_page_does_not_spend_the_paid_block(client, app_module,
                                                              monkeypatch, birth_payload):
    monkeypatch.setattr(app_module, "GUMROAD_EXTENSION_URL",
                        "https://ijaydreamer66.gumroad.com/l/k-saju-extension")
    session_id = paid_reading(client, app_module, monkeypatch, birth_payload)
    assert app_module.store.grant_extension("sale_ext_view", session_id,
                                            "mina@example.com", 300) == "granted"
    session = app_module.store.get(session_id)
    page = client.get(f"/extend?token={session['token']}")
    assert page.status_code == 200
    # The paid five minutes are still waiting, untouched by the visit.
    assert app_module.store.extension_counts(session_id) == (1, 0)
    assert int(app_module.store.get(session_id).get("extensions") or 0) == 0
    assert app_module.store.get_extension_sale("sale_ext_view")["status"] == "granted"
    # The gold button is already Gumroad's own address: the page asks the
    # server for no checkout link of its own and the browser can open it.
    tag = _tags(page.text, 'id="extendBuy"')[0]
    assert 'data-ready="1"' in tag
    assert "k-saju-extension?" in tag and "wanted=true" in tag
    assert f"ksession={session_id}" in tag
    assert 'data-track="extend-checkout"' in tag
    assert 'target="_blank"' in tag and 'rel="noopener"' in tag


def test_watching_and_checking_spend_nothing(client, app_module, monkeypatch, birth_payload):
    session_id = paid_reading(client, app_module, monkeypatch, birth_payload)
    app_module.store.grant_extension("sale_ext_watch", session_id, "mina@example.com", 300)
    for path in (f"/api/consult/extend/status?session_id={session_id}",
                 f"/api/consult/extend/watch?session_id={session_id}",
                 f"/api/consult/extend/watch?session_id={session_id}"):
        assert client.get(path).status_code == 200
    assert app_module.store.extension_counts(session_id) == (1, 0)


def test_only_pressing_start_spends_the_paid_block(client, app_module, monkeypatch, birth_payload):
    session_id = paid_reading(client, app_module, monkeypatch, birth_payload)
    app_module.store.grant_extension("sale_ext_press", session_id, "mina@example.com", 300)
    claim = client.post("/api/consult/extend/claim", json={"session_id": session_id})
    assert claim.status_code == 200 and claim.json()["status"] == "active"
    assert app_module.store.extension_counts(session_id) == (0, 1)
    assert app_module.store.get_extension_sale("sale_ext_press")["status"] == "used"


def test_the_room_starts_by_itself_only_for_the_free_minute(client):
    """The one automatic start left in the room is the free trailer a visitor
    asked for by typing a date on the landing page; a paid room waits for a
    press. Both facts live in two lines of static/consult.js."""
    js = client.get("/static/consult.js").text
    assert 'if (state.kind !== "demo" && !state.testMode) return;' in js
    assert "if (KS.token) setupModeSheet();" in js


# ---------------------------------------------------------------------------
# The first screen: the 2027 question, one field, and the free minute behind it
# ---------------------------------------------------------------------------

def test_the_first_screen_asks_for_the_birth_date_before_anything_else(client):
    """Above the fold: the 2027 question, a date, a topic, one button."""
    body = client.get("/").text
    hook = body.index('id="hookForm"')
    assert hook < body.index('id="readerReel"')        # the ask comes before the faces
    assert hook < body.index('id="chartForm"')         # and before the free chart
    assert hook < body.index('id="readers"')
    assert 'id="hookDob"' in body                      # the one field
    assert 'id="hookCta"' in body
    assert "See My Free 2027 Chart →" in body
    assert "Four Pillars · Five Elements · your 2027 month · free, no signup, no card" in body
    assert "Your 2027 has one turning-point month" in body
    assert "the element your" in body and "chart is missing" in body


def test_the_first_screen_offers_the_three_2027_topics(client):
    """The three 2027 topics sit one tap away, folded under the gold button.

    The first phone screen is the date and the button; the topic answer waits in
    the optional answers right under it and travels into the free minute.
    """
    body = client.get("/").text
    mark = 'aria-label="What should the reader open first?"'
    topics = body[body.index(mark):]
    topics = topics[:topics.index("</div>")]
    assert '>The year ahead</button>' in topics
    assert '>Work &amp; money</button>' in topics
    assert '>Love &amp; people</button>' in topics
    for concern in ("new_year", "career", "love"):
        assert f'data-concern="{concern}"' in topics
    # The button closes the first screen; the optional answers are folded below it.
    assert body.index('id="hookCta"') < body.index('class="hook-more"')
    assert body.index('class="hook-more"') < body.index(mark)


def test_the_first_screen_prices_the_minute_and_the_reading(client):
    body = client.get("/").text
    hook = body[body.index('class="hook"'):body.index('id="readerReel"')]
    flat = " ".join(hook.split())
    # One real price, said honestly: no struck-through anchor that never existed.
    # The value anchor sits under the gold button, never above the date.
    assert "No $30–$60 report walls · no forced signup · no subscription — $4.99 one-time (7-day money-back guarantee)" in flat
    assert "Launch Special" not in hook and "price-was" not in hook
    assert "no subscription" in hook
    assert "AI saju, not medical/legal/financial advice." in hook
    assert "no card" in hook.lower()


def test_the_birth_date_typed_first_travels_into_the_demo(client):
    """dob and the topic ride the free-minute link and reach the room's page."""
    response = client.get("/demo-room?mode=chat&dob=2001-02-03&concern=career",
                          follow_redirects=False)
    assert response.status_code == 303
    location = response.headers["location"]
    assert "mode=chat" in location
    assert "dob=2001-02-03" in location
    assert "concern=career" in location
    token = location.split("token=")[1].split("&")[0]
    room = client.get(f"/start?token={token}&mode=chat&dob=2001-02-03&concern=career").text
    assert '"dob": "2001-02-03"' in room and '"concern": "career"' in room


def test_a_birth_date_that_is_not_a_date_is_dropped(client):
    response = client.get("/demo-room?dob=2001-02-30&concern=dragon", follow_redirects=False)
    location = response.headers["location"]
    assert "dob=" not in location
    assert "concern=" not in location


def test_an_unknown_topic_is_dropped_but_the_date_stays(client):
    response = client.get("/demo-room?dob=1988-05-14&concern=health", follow_redirects=False)
    assert "concern=health" in response.headers["location"]
    unknown = client.get("/demo-room?dob=1988-05-14&concern=lottery", follow_redirects=False)
    assert "dob=1988-05-14" in unknown.headers["location"]
    assert "concern=" not in unknown.headers["location"]


def test_the_room_starts_itself_when_the_date_came_in_the_link(client):
    """No second form for a visitor who already gave the date on the first screen."""
    script = client.get("/static/consult.js").text
    assert "prefillRoom();" in script
    assert "window.KSAJU.prefill" in script
    assert "Opening your free 60-second chat" in script


def test_the_landing_hands_every_demo_door_the_typed_date(client):
    script = client.get("/static/landing.js").text
    assert "carriedBirth" in script
    assert 'url.searchParams.set("dob", date)' in script
    assert 'id="hookForm"' in client.get("/").text or "hookForm" in script


# ---------------------------------------------------------------------------
# The 2027 stage: a strong first screen, an instant hook, a report you can see
# ---------------------------------------------------------------------------

def test_the_first_screen_is_a_dark_stage_with_the_five_elements(client):
    """Obsidian and champagne gold, not a folk fortune-teller's parlour."""
    body = client.get("/").text
    assert 'class="hero-band"' in body
    assert 'class="hook-elements"' in body
    for element in ("木", "火", "土", "金", "水"):
        assert f"</i>{element}" in body, element
    css = client.get("/static/styles.css").text
    assert ".hero-band" in css
    assert "#0d1526" in css                      # the obsidian/navy ground
    assert "#f6e4bb" in css or "#f3e0b6" in css  # the champagne gold
    assert "#ff6a3d" in css or "#ff7a45" in css  # the Fire Goat's ember
    assert "linear-gradient" in css


def test_the_free_minute_opens_on_the_two_2027_months(birth_payload):
    """The hook the room shows at once: day pillar, one month to pace, one that opens."""
    import prompts
    import saju

    chart = saju.build_chart(saju.BirthInput.from_dict(dict(birth_payload, concern="career")))
    hook = prompts.demo_hook(chart)
    day = chart["pillars"]["day"]
    assert day["hanja"] in hook["text"] and "day pillar" in hook["text"]
    assert "2027 丁未" in hook["text"]
    pace, opens = hook["caution"], hook["opening"]
    assert pace and opens and pace["hanja"] != opens["hanja"]
    # One month paces (clash/harm/punishment), one opens (combination or trine).
    assert any(word in rel for rel in pace["day_relations"]
               for word in ("clash", "harm", "punishment", "same branch"))
    assert any(word in rel for rel in opens["day_relations"]
               for word in ("six-combination", "trine"))
    # The screen card keeps the ISO window; the spoken line says the date a person would.
    assert prompts.human_date(pace["starts"]) in hook["text"]
    assert prompts.human_date(opens["starts"]) in hook["text"]
    # Months come from the calculated windows, never invented.
    windows = {m["hanja"]: m["starts"] for m in saju.sewoon_months(2027, chart)}
    assert windows[pace["hanja"]] == pace["starts"] and windows[opens["hanja"]] == opens["starts"]


def test_the_room_shows_the_hook_before_the_voice_can_speak(client):
    """No empty stage: the card is on screen in the first moment of the room."""
    token = demo_token(client)
    body = client.get(f"/start?token={token}").text
    assert 'id="roomHook"' in body
    assert "is opening your 2027" in body
    assert 'id="rhPace"' in body and 'id="rhOpen"' in body
    assert "Asks the most" in body and "Opens a door" in body
    script = client.get("/static/consult.js").text
    assert "showHookLoading()" in script
    assert "renderHook(state.startData.hook)" in script
    assert "is opening your four pillars" in script


def test_the_report_sample_shows_what_the_reading_leaves_behind(client):
    """The $4.99 is justified with a page from the report, not with a review."""
    body = client.get("/").text
    assert 'id="report-sample"' in body
    assert "See what $4.99 actually gets you" in body
    assert "The complete set, written for your chart" in body
    assert "Your Full Saju Summary Report" in body
    assert "all three in one $4.99 set" in body
    # The sample is the engine-built 1992-05-18 London chart, labelled as one.
    assert "Sample reading · 1992-05-18 London · Wood Day Master" in body
    assert "Sample chart · not a customer" in body
    assert "Tiger month · 壬寅" in body and "Horse month · 丙午" in body
    assert body.index('id="report-sample"') < body.index('id="readers"')
    # A sample chart, never a made-up rating or testimonial.
    for word in ("★", "5/5", "testimonial", "reviews"):
        assert word not in body


# ---------------------------------------------------------------------------
# A reading that can be picked up again (the minutes are the buyer's)
# ---------------------------------------------------------------------------

def test_a_closed_tab_comes_back_with_the_minutes_left(client, app_module, monkeypatch, birth_payload):
    """Close the tab after 100 seconds: the same link opens the room for the 200 left."""
    session_id = paid_reading(client, app_module, monkeypatch, birth_payload)
    token = app_module.store.get(session_id)["token"]
    beat = client.post("/api/consult/beat", json={"session_id": session_id, "segment_sec": 100})
    assert beat.status_code == 200
    assert beat.json()["remaining"] == 200

    page = client.get(f"/start?token={token}")
    assert page.status_code == 200
    assert 'mode: "resume"' in page.text
    assert "maxSeconds: 200" in page.text
    assert "resumeBirth" in page.text and '"year"' in page.text
    # The link was not claimed again and no second session was minted.
    assert app_module.store.get(session_id)["status"] == "started"

    resumed = client.post("/api/consult/start", json={"token": token})
    assert resumed.status_code == 200
    data = resumed.json()
    assert data["resumed"] is True
    assert data["max_seconds"] == 200
    assert data["chart"]["four_pillars"]                        # the stored chart, not a new one
    assert data["reader"]["id"]                                  # the same reader speaks


def test_a_reading_whose_minutes_are_gone_offers_the_continuation(client, app_module, monkeypatch, birth_payload):
    """One press to pay: the card form for this reading, not the /extend stop first."""
    monkeypatch.setattr(app_module, "GUMROAD_EXTENSION_URL",
                        "https://ijaydreamer66.gumroad.com/l/k-saju-extension")
    session_id = paid_reading(client, app_module, monkeypatch, birth_payload)
    token = app_module.store.get(session_id)["token"]
    client.post("/api/consult/beat", json={"session_id": session_id, "segment_sec": 300})

    page = client.get(f"/start?token={token}")
    assert page.status_code == 409
    assert "Your five minutes are complete" in page.text
    assert f"Continue — 5 more minutes · $4.99" in page.text
    # The button is the Gumroad checkout itself, carrying this reading's id.
    assert "https://ijaydreamer66.gumroad.com/l/k-saju-extension" in page.text
    assert f"ksession={session_id}" in page.text
    assert "wanted=true" in page.text
    assert f"href=\"/extend?token={token}\"" not in page.text      # no second stop
    assert 'target="_blank"' in page.text                            # the page stays behind it
    assert "Or start a new 5-minute reading · $4.99" in page.text
    blocked = client.post("/api/consult/start", json={"token": token})
    assert blocked.status_code == 409


def test_a_paid_but_unopened_block_goes_into_the_room(client, app_module, monkeypatch,
                                                      birth_payload):
    """Already paid: there is nothing to buy, so the button is the room's door."""
    session_id = paid_reading(client, app_module, monkeypatch, birth_payload)
    token = app_module.store.get(session_id)["token"]
    client.post("/api/consult/beat", json={"session_id": session_id, "segment_sec": 300})
    extension_ping(client, session_id, sale_id="ext_waiting")

    page = client.get(f"/start?token={token}")
    assert page.status_code == 409
    assert "Your five more minutes are waiting" in page.text
    assert f"href=\"/extend?token={token}\"" in page.text
    assert "ksession=" not in page.text                     # nothing more to buy


def test_the_continuation_falls_back_to_the_room_without_a_product(
        client, app_module, monkeypatch, birth_payload):
    """No extension product configured means no checkout — the room still opens."""
    monkeypatch.setattr(app_module, "GUMROAD_EXTENSION_URL", "")
    session_id = paid_reading(client, app_module, monkeypatch, birth_payload)
    token = app_module.store.get(session_id)["token"]
    client.post("/api/consult/beat", json={"session_id": session_id, "segment_sec": 300})
    page = client.get(f"/start?token={token}")
    assert page.status_code == 409
    assert f"href=\"/extend?token={token}\"" in page.text


def test_a_new_reading_from_the_end_screen_opens_the_card_form(
        client, app_module, monkeypatch, birth_payload):
    """“Start a new reading” is the same one-press checkout as the landing page."""
    monkeypatch.setattr(app_module, "GUMROAD_CHECKOUT_URL",
                        "https://ijaydreamer66.gumroad.com/l/k-saju-voice")
    session_id = paid_reading(client, app_module, monkeypatch, birth_payload)
    token = app_module.store.get(session_id)["token"]
    client.post("/api/consult/beat", json={"session_id": session_id, "segment_sec": 300})
    page = client.get(f"/start?token={token}")
    assert "https://ijaydreamer66.gumroad.com/l/k-saju-voice?wanted=true" in page.text


def test_a_reading_with_its_report_is_finished_for_good(client, app_module, monkeypatch, birth_payload):
    mock_report(monkeypatch, app_module)
    session_id = paid_reading(client, app_module, monkeypatch, birth_payload)
    token = app_module.store.get(session_id)["token"]
    done = client.post("/api/consult/finish", json={"session_id": session_id, "turns": [],
                                                    "duration_sec": 300}).json()
    page = client.get(f"/start?token={token}", follow_redirects=False)
    assert page.status_code == 303
    assert page.headers["location"] == f"/report/{done['report_id']}"
    again = client.post("/api/consult/start", json={"token": token})
    assert again.status_code == 409


def test_a_bought_extension_reopens_the_room_with_five_more(client, app_module, monkeypatch, birth_payload):
    monkeypatch.setattr(app_module, "GUMROAD_EXTENSION_PRODUCT_ID", "prod_ext")
    session_id = paid_reading(client, app_module, monkeypatch, birth_payload)
    token = app_module.store.get(session_id)["token"]
    client.post("/api/consult/beat", json={"session_id": session_id, "segment_sec": 300})
    assert client.get(f"/start?token={token}").status_code == 409

    extension_ping(client, session_id, sale_id="ext_resume")
    assert client.post("/api/consult/extend/claim", json={"session_id": session_id}).status_code == 200
    page = client.get(f"/start?token={token}")
    assert page.status_code == 200
    assert 'mode: "resume"' in page.text
    assert "maxSeconds: 300" in page.text          # 300 spoken of 300, 300 more bought


def test_the_beat_never_adds_time_past_the_budget(client, app_module, monkeypatch, birth_payload):
    session_id = paid_reading(client, app_module, monkeypatch, birth_payload)
    first = client.post("/api/consult/beat", json={"session_id": session_id, "segment_sec": 120}).json()
    assert first == {"spent": 120, "remaining": 180}
    # A late or replayed beat can only move the total forward, never past it.
    again = client.post("/api/consult/beat", json={"session_id": session_id, "segment_sec": 40}).json()
    assert again == {"spent": 120, "remaining": 180}
    absurd = client.post("/api/consult/beat", json={"session_id": session_id,
                                                   "segment_sec": 99999}).json()
    assert absurd == {"spent": 300, "remaining": 0}
    assert client.post("/api/consult/beat", json={"session_id": "ses_nope"}).status_code == 404


# ---------------------------------------------------------------------------
# The home page remembers this browser's reading (no email to find)
# ---------------------------------------------------------------------------

def test_the_home_page_offers_the_unopened_reading_of_this_browser(client, app_module):
    import uuid
    session = app_module.store.create_session(kind="paid", email="mina@example.com",
                                              order_id="sale_cookie_" + uuid.uuid4().hex[:8])
    assert client.get(f"/start?token={session['token']}").status_code == 200
    assert client.cookies.get("kf_reading") == session["token"]
    home = client.get("/").text
    assert 'id="resumeBar"' in home
    assert "You have a paid reading waiting" in home
    assert f"/start?token={session['token']}" in home


def test_the_home_page_offers_a_resume_mid_reading(client, app_module, monkeypatch, birth_payload):
    session_id = paid_reading(client, app_module, monkeypatch, birth_payload)
    session = app_module.store.get(session_id)
    token = session["token"]
    client.get(f"/start?token={token}")                       # the room page sets the cookie
    client.post("/api/consult/beat", json={"session_id": session_id, "segment_sec": 180})
    home = client.get("/").text
    assert "Your reading is waiting — 2:00 left" in home
    assert "Resume my reading" in home


def test_the_home_page_offers_the_report_once_it_exists(client, app_module, monkeypatch, birth_payload):
    mock_report(monkeypatch, app_module)
    session_id = paid_reading(client, app_module, monkeypatch, birth_payload)
    token = app_module.store.get(session_id)["token"]
    client.get(f"/start?token={token}")
    done = client.post("/api/consult/finish", json={"session_id": session_id, "turns": [],
                                                    "duration_sec": 300}).json()
    home = client.get("/").text
    assert "Your written report is ready" in home
    assert f"/report/{done['report_id']}" in home


def test_a_demo_never_puts_a_reading_in_the_cookie(client, app_module):
    demo = app_module.store.create_session(kind="demo")
    client.get(f"/start?token={demo['token']}")
    assert client.cookies.get("kf_reading") is None
    assert 'id="resumeBar"' not in client.get("/").text


def test_the_thanks_page_remembers_the_purchase_on_this_browser(client, app_module):
    import uuid
    session = app_module.store.create_session(kind="paid", email="mina@example.com",
                                              order_id="sale_thanks_" + uuid.uuid4().hex[:8])
    page = client.get(f"/thanks?sale_id={session['order_id']}")
    assert page.status_code == 200
    cookie = client.cookies.get("kf_reading")
    assert cookie == session["token"]
    assert 'id="resumeBar"' in client.get("/").text


def test_the_live_room_warns_before_it_is_left(client):
    """A misplaced thumb should not end a paid reading: the room asks first."""
    script = client.get("/static/consult.js").text
    guard = script[script.index('addEventListener("beforeunload"'):]
    assert "state.connected" in guard and "state.finished" in guard
    assert "state.turns.length" not in guard                   # not only after something was said
    assert "pagehide" in script and "visibilitychange" in script


# ---------------------------------------------------------------------------
# Coming back in: voice or chat first, and a chat room that is really silent
# ---------------------------------------------------------------------------

def capture_secret(monkeypatch, app_module, box):
    """A Realtime fake that remembers the modalities the session was made with."""
    async def fake_create(instructions, max_seconds=300, voice=None, modalities=None, create_response=False):
        box["modalities"] = modalities
        return {"client_secret": "ek_test_123", "expires_at": 0,
                "model": "gpt-realtime-2.1", "voice": voice or "marin",
                "ttl_seconds": max_seconds + 180, "endpoint": "client_secrets"}
    monkeypatch.setattr(app_module.realtime, "configured", lambda: True)
    monkeypatch.setattr(app_module.realtime, "create_client_secret", fake_create)


def interrupted_reading(client, app_module, monkeypatch, birth_payload, spent=100):
    session_id = paid_reading(client, app_module, monkeypatch, birth_payload)
    token = app_module.store.get(session_id)["token"]
    client.post("/api/consult/beat", json={"session_id": session_id, "segment_sec": spent})
    return session_id, token


def test_a_resumed_reading_asks_voice_or_chat_before_it_connects(
        client, app_module, monkeypatch, birth_payload):
    """The room opens quietly: the reader, the chart, the clock — and one choice."""
    session_id, token = interrupted_reading(client, app_module, monkeypatch, birth_payload)
    page = client.get(f"/start?token={token}")
    assert page.status_code == 200
    assert 'id="modeSheet"' in page.text
    assert 'data-continue-mode="voice"' in page.text
    assert 'data-continue-mode="chat"' in page.text
    assert "Continue with" in page.text
    assert "3:20 left" in page.text                       # 200 of 300 seconds left
    assert "nothing is used while you decide" in page.text
    day = app_module.store.get(session_id)["chart"]["pillars"]["day"]["hanja"]
    assert day in page.text                               # the four pillars are on the sheet
    assert 'class="ms-pillar' in page.text

    script = client.get("/static/consult.js").text
    boot = script[script.rindex('if (state.mode === "resume")'):]
    boot = boot[:boot.index('window.addEventListener("beforeunload"')]
    assert "setupModeSheet()" in boot
    assert "startReading(" not in boot                    # nothing connects by itself


def test_a_chat_choice_on_the_sheet_starts_a_quiet_resume(client):
    script = client.get("/static/consult.js").text
    assert 'data-continue-mode' in script or 'continueMode' in script
    chooser = script[script.index("function setupModeSheet()"):]
    chooser = chooser[:chooser.index("/* ---------- boot ---------- */")]
    assert "state.entryMode" in chooser and "continueResume" in chooser
    assert "continueExtension" in chooser                 # the same sheet serves /extend


def test_a_chat_resume_is_created_without_audio(client, app_module, monkeypatch, birth_payload):
    session_id, token = interrupted_reading(client, app_module, monkeypatch, birth_payload)
    box = {}
    capture_secret(monkeypatch, app_module, box)

    resumed = client.post("/api/consult/start", json={"token": token, "entry_mode": "chat"})
    assert resumed.status_code == 200
    assert resumed.json()["entry_mode"] == "chat"
    # A typed reading reopens with no channel at all: nothing is created, so
    # nothing can speak, and the text model keeps answering over HTTP.
    assert resumed.json()["chat"] is True
    assert resumed.json()["client_secret"] == ""
    assert "modalities" not in box


def test_a_voice_resume_keeps_audio_and_its_transcript(
        client, app_module, monkeypatch, birth_payload):
    session_id, token = interrupted_reading(client, app_module, monkeypatch, birth_payload)
    box = {}
    capture_secret(monkeypatch, app_module, box)
    resumed = client.post("/api/consult/start", json={"token": token, "entry_mode": "voice"})
    assert resumed.status_code == 200
    assert resumed.json()["entry_mode"] == "voice"
    assert box["modalities"] == ["audio"]


def test_a_chat_start_opens_no_realtime_channel_and_a_voice_start_does(
        client, app_module, monkeypatch, birth_payload):
    """Chat is its own room: the text model answers over HTTP, so no Realtime
    session is created, no ephemeral key is minted — and no low-latency model
    stands between the chart and the answer."""
    box = {}
    capture_secret(monkeypatch, app_module, box)
    token = paid_token(client, app_module)
    chat = client.post(
        "/api/consult/start",
        json={"token": token, "name": "Mina", "email": "mina@example.com",
              "entry_mode": "chat", "birth": birth_payload})
    assert chat.status_code == 200
    body = chat.json()
    assert body["chat"] is True
    assert body["client_secret"] == ""
    assert body["model"] == app_module.realtime.CHAT_MODEL == "gpt-4.1"
    # The first line a buyer reads is a plain picture and who is reading, no hanja.
    assert body["chat_opening"].startswith("Hi, I'm Haneul, your AI K-Saju reader")
    assert "your day reads like" in body["chat_opening"]
    assert "庚" not in body["chat_opening"]
    assert "modalities" not in box                      # nothing was created
    assert body["max_seconds"] == app_module.SESSION_SECONDS

    token = paid_token(client, app_module)
    voice = client.post("/api/consult/start",
                        json={"token": token, "name": "Mina", "email": "mina@example.com",
                              "entry_mode": "voice", "birth": birth_payload})
    assert voice.status_code == 200
    assert voice.json()["chat"] is False
    assert voice.json()["client_secret"] == "ek_test_123"
    assert box["modalities"] == ["audio"]


def test_a_chat_extension_is_text_only_too(client, app_module, monkeypatch, birth_payload):
    monkeypatch.setattr(app_module, "GUMROAD_EXTENSION_PRODUCT_ID", "prod_ext")
    session_id = paid_reading(client, app_module, monkeypatch, birth_payload)
    box = {}
    capture_secret(monkeypatch, app_module, box)
    extension_ping(client, session_id, sale_id="ext_chat")
    claimed = client.post("/api/consult/extend/claim",
                          json={"session_id": session_id, "entry_mode": "chat", "turns": []})
    assert claimed.status_code == 200
    assert claimed.json()["entry_mode"] == "chat"
    assert claimed.json()["chat"] is True
    assert "modalities" not in box                        # no channel was created


def test_the_extension_room_asks_voice_or_chat_too(client, app_module, monkeypatch, birth_payload):
    session_id = paid_reading(client, app_module, monkeypatch, birth_payload)
    token = app_module.store.get(session_id)["token"]
    page = client.get(f"/extend?token={token}")
    assert page.status_code == 200
    assert 'id="modeSheet"' in page.text
    assert 'data-continue-mode="voice"' in page.text and 'data-continue-mode="chat"' in page.text
    assert "Your reading is paused" in page.text
    assert 'mode: "extend"' in page.text
    script = client.get("/static/consult.js").text
    assert "beginExtension(state.entryMode)" in script
    assert "entry_mode: state.entryMode" in script        # the claim says which way to answer


def test_chat_never_reaches_the_speaker(client):
    """Two locks: the player is muted, and the session is told to answer in text."""
    script = client.get("/static/consult.js").text
    assert "audio.muted = quiet" in script
    assert "audio.volume = quiet ? 0 : 1" in script
    assert 'type: "session.update"' in script
    assert 'chatMode() ? ["text"] : ["audio"]' in script              # session modalities
    assert 'session: { type: "realtime", output_modalities: sessionModalities() }' in script
    assert "output_modalities: answerModalities()" in script          # every response
    # A text answer arrives as text parts, not as a spoken transcript.
    assert "response.output_text.delta" in script
    assert "response.output_text.done" in script
    # Over to voice: unmuted, and the session answers in audio again.
    switch = script[script.index("async function switchMode(mode)"):]
    switch = switch[:switch.index("function setupModeSwitch()")]
    assert 'state.entryMode = mode === "chat" ? "chat" : "voice"' in switch
    assert "applySilence()" in switch


def test_the_session_config_can_be_made_text_only(app_module):
    audio = app_module.realtime.session_config("hi", "marin")
    assert audio["output_modalities"] == ["audio"]
    quiet = app_module.realtime.session_config("hi", "marin", ["text"])
    assert quiet["output_modalities"] == ["text"]
    assert quiet["audio"]["output"]["voice"] == "marin"
    assert app_module.session_modalities("chat") == ["text"]
    assert app_module.session_modalities("voice") == ["audio"]
    assert app_module.session_modalities("") == ["audio"]


def test_the_reader_speaks_briskly_and_waits_for_a_breath(app_module):
    """0.92× pace and 1.1 s of silence: brisk and young without rushing a visitor
    thinking in English. Both are GA Realtime fields —
    `audio.output.speed` (0.25–1.5) and `turn_detection.silence_duration_ms`."""
    config = app_module.realtime.session_config("hi", "marin")
    assert config["audio"]["output"]["speed"] == 0.92
    assert config["audio"]["output"]["voice"] == "marin"
    assert config["audio"]["input"]["turn_detection"]["silence_duration_ms"] == 950
    assert config["audio"]["input"]["turn_detection"]["prefix_padding_ms"] == 300
    quiet = app_module.realtime.session_config("hi", "marin", ["text"])
    assert quiet["audio"]["output"]["speed"] == 0.92


def test_the_legacy_endpoint_sounds_the_same(app_module):
    body = app_module.realtime.legacy_session_body("hi", "cedar")
    assert body["speed"] == 0.92
    assert body["turn_detection"]["silence_duration_ms"] == 950
    assert body["voice"] == "cedar" and body["modalities"] == ["audio"]


def test_the_ear_waits_for_a_voice_and_filters_the_room(app_module):
    """A turn starts at 0.72 of the way to speech, not 0.5: the API's own default
    heard a breath, a chair or the room's speaker as the start of a turn, paused
    the reader mid-answer and spent a model call on "아". The ear is also the full
    speech model, and the noise filter knows the mouth is a hand from the phone."""
    inp = app_module.realtime.session_config("hi", "marin")["audio"]["input"]
    assert inp["turn_detection"]["threshold"] == 0.55
    assert inp["turn_detection"]["silence_duration_ms"] == 950
    assert inp["turn_detection"]["prefix_padding_ms"] == 300
    assert inp["noise_reduction"] == {"type": "near_field"}
    assert inp["transcription"]["model"] == "gpt-4o-transcribe"
    assert app_module.realtime.TRANSCRIBE_MODEL == "gpt-4o-transcribe"


def test_the_health_room_publishes_the_ear_s_tuning(client, app_module):
    data = client.get("/health").json()
    vad = data["voice_brain"]["vad"]
    assert vad["threshold"] == 0.55
    assert vad["silence_duration_ms"] == 950
    assert vad["prefix_padding_ms"] == 300
    assert vad["noise_reduction"] == "near_field"
    assert vad["transcription_model"] == "gpt-4o-transcribe"
    assert data["voice_brain"]["stt_model"] == "gpt-4o-transcribe"


def test_a_legacy_session_keeps_the_threshold_not_the_filter(app_module):
    """The pre-GA shape has no ``audio.input`` nest and no noise filter: it would
    refuse the field, so it carries the threshold and the windows only."""
    body = app_module.realtime.legacy_session_body("hi", "cedar")
    assert body["turn_detection"]["threshold"] == 0.55
    assert body["turn_detection"]["prefix_padding_ms"] == 300
    assert "noise_reduction" not in body
    assert "input_audio_noise_reduction" not in body


def test_what_openai_says_it_stored_is_reported(app_module):
    """The GA endpoint echoes the session it accepted: that echo is the proof from
    outside that the tuning landed instead of being quietly dropped."""
    echo = app_module.realtime._session_echo({"session": {"audio": {"input": {
        "turn_detection": {"threshold": 0.55, "silence_duration_ms": 950,
                           "prefix_padding_ms": 300},
        "noise_reduction": {"type": "near_field"},
        "transcription": {"model": "gpt-4o-transcribe"},
    }}}})
    assert echo["threshold"] == 0.55
    assert echo["noise_reduction"] == "near_field"
    assert echo["transcription_model"] == "gpt-4o-transcribe"
    assert app_module.realtime._session_echo({}) == {}


def test_every_answer_is_the_long_reading(app_module, birth_payload):
    """A buyer's turn is the long reading: 180 to 350 English words, or 700 to 1,300
    Korean characters, in paragraphs — room for the natal structure, the principle
    under it and the reasoning earned, mark by mark (the owner read the three-to-five
    -sentence turn as a customer on 2026-12-15 and called it thin). The sentences
    still have to be whole ones: the owner could not follow the compressed shorthand
    that came before this."""
    chart = app_module.saju.build_chart(app_module.saju.BirthInput.from_dict(birth_payload))
    instructions = app_module.prompts.build_master_instructions(chart)
    flat = " ".join(instructions.split())
    # The length is a number, not a mood — and the answer is prose, not a report.
    assert "180 to 350 English words" in flat and "700 to 1,300 Korean characters" in flat
    assert "three to six paragraphs of flowing prose" in flat
    assert "70 to 140 English words" not in flat
    # The old ten-word clip and the fixed two-piece turn are gone from the paid reading.
    assert "ten to fifteen words" not in flat
    assert "The turn has exactly two pieces" not in flat
    assert "only for the warm reassurance" not in flat
    # No tour of the chart, and the floor comes back after the answer.
    assert "The chart is the evidence, not the itinerary" in flat
    assert "one to two short spoken sentences" in app_module.prompts.build_continuation_opening()
    assert "one to two short spoken sentences" in app_module.prompts.build_resume_opening(None, 120)


# ---------------------------------------------------------------------------
# The first screen asks for two things — a birth date and, if they wish, gender
# ---------------------------------------------------------------------------

MINIMAL_BIRTH = {"year": 1990, "month": 5, "day": 5}


def slice_between(body, start_marker, end_marker):
    start = body.index(start_marker)
    return body[start:body.index(end_marker, start)]


def test_the_free_chart_asks_for_the_date_calendar_and_hour_in_the_open(client):
    """The date, solar or lunar, and the born hour sit in the open; the name,
    the zone and the focus are behind the fold."""
    form = slice_between(client.get("/").text, 'id="chartForm"', "</form>")
    head = form[:form.index('<details class="optional-fields">')]
    assert 'id="birthDate"' in head
    assert 'data-calendar="solar"' in head and 'data-calendar="lunar"' in head
    assert 'id="birthTime"' in head and 'id="timeKnown"' in head
    assert 'data-gender="female"' in head and 'data-gender="male"' in head
    assert 'id="chartBtn"' in head
    for folded in ('id="name"', 'id="tz"', 'data-concern="love"'):
        assert folded in form, folded
        assert folded not in head, folded


def test_the_first_screen_carries_the_gender_with_the_date(client):
    form = slice_between(client.get("/").text, 'id="hookForm"', "</form>")
    assert 'id="hookDob"' in form
    assert 'data-gender="female"' in form and 'data-gender="male"' in form
    assert 'id="birthTime"' not in form and 'id="name"' not in form


def test_no_hour_is_invented_when_the_time_is_left_empty(client):
    body = client.get("/").text
    # The hour is asked in the open, but it opens empty and the "I don't know"
    # box opens off, so an untouched form still draws three pillars.
    assert 'id="birthTime"' in body
    assert 'id="timeKnown" checked' not in body
    assert 'value="12:00" disabled' not in body
    script = client.get("/static/landing.js").text
    assert 'timeKnown ? timeValue.split(":").map(Number) : [null, 0]' in script


def test_the_free_room_asks_for_the_date_and_calendar_in_the_open(client):
    token = demo_token(client)
    body = client.get(f"/start?token={token}").text
    intake = slice_between(body, 'id="intake"', 'id="room"')
    head = intake[:intake.index('<details class="optional-fields">')]
    assert 'id="birthDate"' in head
    assert 'data-calendar="lunar"' in head
    assert 'data-gender="female"' in head and 'data-gender="male"' in head
    assert "Start my 60-second free chat" in head
    for folded in ('id="birthTime"', 'id="timeKnown"', 'id="name"', 'id="tz"', 'id="concern"',
                   'class="reader-pick reader-rail"'):
        assert folded in intake and folded not in head, folded


def test_a_chart_from_the_date_alone_leaves_the_hour_out(client):
    data = client.post("/api/chart-preview", json={"birth": MINIMAL_BIRTH}).json()
    chart = data["chart"]
    assert chart["unknown_time"] is True
    assert "hour" not in chart["pillars"]
    assert chart["input"]["concern"] == "general"      # answered nothing, read overall
    assert chart["day_master"]["roman"]
    assert data["concern_label"] == "Life reading (overall)"


def test_a_gender_reaches_the_chart(client):
    data = client.post("/api/chart-preview",
                       json={"birth": dict(MINIMAL_BIRTH, gender="male")}).json()
    assert data["chart"]["input"]["gender"] == "male"


def test_a_reading_starts_from_the_date_alone(client, app_module, monkeypatch):
    """No name, no focus, no hour: the room opens and the chart is drawn."""
    mock_secret(monkeypatch, app_module)
    token = demo_token(client)
    response = client.post("/api/consult/start", json={"token": token, "birth": MINIMAL_BIRTH})
    assert response.status_code == 200
    data = response.json()
    assert data["chart"]["unknown_time"] is True
    assert data["chart"]["input"]["concern"] == "general"
    session = app_module.store.get(data["session_id"])
    assert not (session.get("name") or "").strip()    # no name invented for them


def test_the_report_is_written_for_a_nameless_reading(client, app_module, monkeypatch):
    mock_secret(monkeypatch, app_module)
    mock_report(monkeypatch, app_module)
    token = demo_token(client)
    started = client.post("/api/consult/start",
                          json={"token": token, "birth": MINIMAL_BIRTH}).json()
    response = client.post("/api/consult/finish", json={
        "session_id": started["session_id"], "turns": [], "duration_sec": 20})
    assert response.status_code == 200
    page = client.get(f"/report/{response.json()['report_id']}")
    assert page.status_code == 200
    assert "A chart of quiet metal" in page.text


def test_the_gender_travels_from_the_first_screen_into_the_free_room(client):
    first = client.get("/demo-room?dob=1990-05-05&concern=love&gender=female", follow_redirects=False)
    location = first.headers["location"]
    assert "gender=female" in location
    body = client.get(location).text
    assert '"gender": "female"' in body               # the room's prefill
    assert '"concern": "love"' in body


def test_an_unknown_gender_is_dropped_from_the_link(client):
    first = client.get("/demo-room?dob=1990-05-05&gender=robot", follow_redirects=False)
    assert "gender=" not in first.headers["location"]


def test_the_fallback_report_is_written_for_a_chart_without_an_hour(birth_payload):
    """If the model is down, the chart alone has to make a report — hour or no hour."""
    import prompts
    import saju

    chart = saju.build_chart(saju.BirthInput.from_dict(MINIMAL_BIRTH))
    assert "hour" not in chart["pillars"]
    report = prompts.fallback_report(chart, "", None)
    assert report["headline"] and len(report["sections"]) >= 4
    assert all(section["body"].strip() for section in report["sections"])
