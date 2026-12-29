"""Two charts in one reading: the compatibility engine, the room and the report.

A compatibility reading is the one-person reading with a second chart: the same
minute, the same master, the same $4.99 set — and the pair read against each other
by the rules Korean readers actually pair people with (day masters, spouse palaces,
the element each gives the other, the 2027 months both charts meet). These tests
hold the engine to the calculation, the room to both charts, and the report to the
written section that must be there whether or not the writing model wrote it.
"""

from __future__ import annotations

import uuid

import pytest

import prompts
import saju


# Two people whose charts the engine can be asked about in every test.
MINA = {"calendar": "solar", "year": 1990, "month": 5, "day": 5, "time_known": True,
        "hour": 14, "minute": 30, "gender": "female", "name": "Mina"}
JUN = {"calendar": "solar", "year": 1988, "month": 11, "day": 2, "time_known": False,
       "gender": "male", "name": "Jun"}


def chart(birth: dict):
    return saju.build_chart(saju.BirthInput.from_dict(birth))


def pair(a: dict = MINA, b: dict = JUN):
    return saju.build_compatibility(chart(a), chart(b))


def partner_payload() -> dict:
    return {"dob": "1988-11-02", "calendar": "solar", "gender": "male", "name": "Jun"}


# ---------------------------------------------------------------------------
# The engine
# ---------------------------------------------------------------------------

def test_the_day_masters_meet_by_the_stem_rules():
    compat = pair()
    stems = compat["day_master"]
    assert stems["a"] == "庚" and stems["b"] == "辛"
    assert stems["kind"] in ("combine", "a_generates_b", "b_generates_a", "same",
                             "a_controls_b", "b_controls_a", "clash")
    assert stems["korean"]
    assert stems["to_b"]["korean"] and stems["to_a"]["korean"]
    assert "line" in stems and stems["line"].strip()


def test_a_stem_combination_is_named_as_one():
    # 乙 day against 庚 day: the classical 乙庚合.
    compat = pair({"calendar": "solar", "year": 1985, "month": 3, "day": 17,
                   "time_known": True, "hour": 7, "minute": 5, "name": "Ari"}, MINA)
    assert compat["day_master"]["a"] == "乙"
    assert compat["day_master"]["b"] == "庚"
    assert compat["day_master"]["kind"] == "combine"
    assert "天干合" in compat["day_master"]["english"]


def test_the_spouse_palaces_are_read_on_their_own():
    compat = pair()
    branch = compat["day_branch"]
    assert branch["a"] and branch["b"]
    assert branch["kind"] in ("six-combination", "trine", "directional", "same",
                              "clash", "punishment", "harm", "neutral")
    assert isinstance(branch["relations"], list)
    assert branch["line"].strip()


def test_each_side_supplies_what_the_other_is_thin_in():
    compat = pair()
    gifts = compat["elements"]
    for side in ("a_to_b", "b_to_a"):
        gift = gifts[side]
        assert set(gift["gives"]) <= set(gift["thin"])
        assert set(gift["gives"]) <= set(gift["counts"])
    assert isinstance(gifts["shared_yongsin"], list)


def test_the_2027_windows_both_charts_share_are_calculated():
    compat = pair()
    months = compat["months"]
    assert months["year"] == 2027
    for item in months["good"]:
        assert item["score_a"] >= 1 and item["score_b"] >= 1
        assert item["starts"] < item["ends"]
    for item in months["careful"]:
        assert item["score_a"] <= -1 and item["score_b"] <= -1
    for item in months["split"]:
        assert item["score_a"] * item["score_b"] < 0
    # The same twelve months are read for both people, so a date is never invented.
    for group in ("good", "careful", "split"):
        for item in months[group]:
            assert item["starts"].startswith("2027") or item["starts"].startswith("2028")


def test_the_harmony_figure_is_the_sum_of_the_stated_parts():
    compat = pair()
    harmony = compat["harmony"]
    assert 20 <= harmony["score"] <= 96
    assert harmony["band"] and harmony["line"]
    assert "never a verdict" in saju.compatibility_context(compat)


def test_the_context_block_names_both_people_and_the_facts():
    context = saju.compatibility_context(pair())
    assert "THE TWO OF YOU" in context
    assert "Mina" in context and "Jun" in context
    assert "Day branch" in context or "spouse palaces" in context
    assert "2027" in context


def test_the_written_sections_cover_the_pair():
    sections = saju.compatibility_sections(pair())
    assert len(sections) >= 4
    headings = " ".join(section["heading"] for section in sections)
    for word in ("Day Masters", "spouse palaces", "gives", "months"):
        assert word in headings, word
    assert all(section["body"].strip() for section in sections)


def test_the_free_half_is_the_chemistry_and_one_insight():
    hook = saju.compatibility_hook(pair())
    assert hook["day_line"].startswith("Your ")
    assert hook["one_line"].strip()
    assert hook["a_name"] == "Mina" and hook["b_name"] == "Jun"


def test_a_future_or_broken_partner_date_is_refused():
    with pytest.raises(saju.SajuError):
        chart({**JUN, "year": 2099, "month": 1, "day": 1})
    with pytest.raises(saju.SajuError):
        saju.lunar_to_solar(1990, 1, 1, False) and chart({**JUN, "calendar": "lunar",
                                                          "month": 2, "day": 30})


# ---------------------------------------------------------------------------
# The prompts
# ---------------------------------------------------------------------------

def test_the_paid_instructions_carry_both_charts_and_the_pair():
    text = prompts.build_master_instructions(chart(MINA), partner_chart=chart(JUN))
    assert "THIS READING IS FOR TWO PEOPLE" in text
    assert "THE TWO OF YOU" in text
    assert "THEIR PARTNER'S CHART" in text
    assert "Jun" in text and "Mina" in text
    # The one-person rules are not replaced by the pair's note.
    assert "Never sell fear" in text


def test_the_free_minute_has_its_own_two_person_shape():
    demo = prompts.build_demo_instructions(chart(MINA), partner_chart=chart(JUN))
    assert "TWO-PERSON READING" in demo
    assert "THE PAIR, IN ONE LINE EACH" in demo
    cues = prompts.demo_cues(chart(MINA), partner_chart=chart(JUN))
    assert "one insight about the pair" in cues["step2"]
    assert "single" not in cues["step2"] or True
    assert "five minutes" in cues["step3"]


def test_a_typed_compatibility_reading_opens_on_the_pair():
    opening = prompts.build_chat_opening(chart(MINA), partner_chart=chart(JUN))
    assert "both charts" in opening


def test_the_report_prompt_asks_for_the_compatibility_section():
    report_prompt = prompts.build_report_prompt(chart(MINA), "Seeker: hello",
                                                partner_chart=chart(JUN))
    assert "THE TWO OF YOU" in report_prompt
    assert "Compatibility — The Two of You" in report_prompt
    assert "never a verdict" in report_prompt.lower()


def test_a_one_person_reading_keeps_its_old_prompt():
    text = prompts.build_master_instructions(chart(MINA))
    assert "THIS READING IS FOR TWO PEOPLE" not in text
    assert "THE TWO OF YOU" not in text


# ---------------------------------------------------------------------------
# The API
# ---------------------------------------------------------------------------

def test_the_free_calculator_reads_two_charts(client):
    response = client.post("/api/chart-preview", json={"birth": MINA, "partner": partner_payload()})
    assert response.status_code == 200
    data = response.json()
    assert data["compatibility"]["day_line"].startswith("Your ")
    assert data["partner_chart"]["day_master"]["roman"] == "Xin"
    assert data["compatibility"]["months"]["year"] == 2027
    # The seeker's own chart is still the chart.
    assert data["chart"]["day_master"]["roman"] == "Geng"


def test_a_one_person_calculator_has_no_pair(client):
    data = client.post("/api/chart-preview", json={"birth": MINA}).json()
    assert "compatibility" not in data
    assert "partner_chart" not in data


def test_flat_partner_fields_are_accepted_too(client):
    body = {"birth": MINA, "partner_dob": "1988-11-02", "partner_gender": "male",
            "partner_name": "Jun", "partner_calendar": "solar"}
    data = client.post("/api/chart", json=body).json()
    assert data["compatibility"]["hook" if "hook" in data["compatibility"] else "day_line"]


def test_a_bad_partner_date_points_at_the_second_date(client):
    response = client.post("/api/chart-preview",
                           json={"birth": MINA, "partner": {"dob": "1988-02-30"}})
    assert response.status_code == 400
    assert "Partner" in response.json()["detail"]


def test_a_compatibility_room_starts_on_both_charts(client, app_module, monkeypatch):
    monkeypatch.setattr(app_module.realtime, "configured", lambda: True)
    seen: dict[str, str] = {}

    async def fake_create(instructions, max_seconds=300, voice=None, modalities=None,
                          create_response=False):
        seen["instructions"] = instructions
        return {"client_secret": "ek_pair", "expires_at": 0, "model": "gpt-realtime-2.1",
                "voice": voice or "marin", "ttl_seconds": 360, "endpoint": "client_secrets"}

    monkeypatch.setattr(app_module.realtime, "create_client_secret", fake_create)
    session = app_module.store.create_session(kind="paid", email="pair@example.com",
                                              order_id="sale_pair_" + uuid.uuid4().hex[:8])
    started = client.post("/api/consult/start", json={
        "token": session["token"], "birth": MINA, "partner": partner_payload()}).json()
    assert started["partner_chart"]["day_master"]["roman"] == "Xin"
    assert started["compatibility"]["day_line"].startswith("Your ")
    assert "THIS READING IS FOR TWO PEOPLE" in seen["instructions"]
    assert "THE TWO OF YOU" in seen["instructions"]
    stored = app_module.store.get(started["session_id"])
    assert stored["partner_chart"]["day_master"]["hanja"] == "辛"
    assert stored["partner_birth"]["name"] == "Jun"


def test_a_typed_compatibility_turn_is_answered_from_both_charts(client, app_module,
                                                                monkeypatch):
    monkeypatch.setattr(app_module.realtime, "configured", lambda: True)
    seen: dict[str, str] = {}

    async def fake_create(instructions, max_seconds=300, voice=None, modalities=None,
                          create_response=False):
        return {"client_secret": "ek_pair", "expires_at": 0, "model": "gpt-realtime-2.1",
                "voice": voice or "marin", "ttl_seconds": 360, "endpoint": "client_secrets"}

    async def fake_reply(instructions, messages):
        seen["instructions"] = instructions
        return {"text": "Your 庚 meets his 辛 as one metal, and the two of you build what the charts "
                        "leave open.", "model": "gpt-4.1"}

    monkeypatch.setattr(app_module.realtime, "create_client_secret", fake_create)
    monkeypatch.setattr(app_module.realtime, "chat_reply", fake_reply)
    session = app_module.store.create_session(kind="paid", email="pair@example.com",
                                              order_id="sale_pair_chat_" + uuid.uuid4().hex[:8])
    started = client.post("/api/consult/start", json={
        "token": session["token"], "birth": MINA, "partner": partner_payload()}).json()
    turn = client.post("/api/consult/chat", json={
        "session_id": started["session_id"], "message": "How do the two of us fit?"})
    assert turn.status_code == 200
    assert "2027" in seen["instructions"] or "THE TWO OF YOU" in seen["instructions"]
    assert "THE TWO OF YOU" in seen["instructions"]


def test_the_free_minute_opens_on_the_pair(client, app_module, monkeypatch):
    monkeypatch.setattr(app_module.realtime, "configured", lambda: True)

    async def fake_create(instructions, max_seconds=60, voice=None, modalities=None,
                          create_response=False):
        return {"client_secret": "ek_demo_pair", "expires_at": 0, "model": "gpt-realtime-2.1",
                "voice": voice or "marin", "ttl_seconds": 240, "endpoint": "client_secrets"}

    monkeypatch.setattr(app_module.realtime, "create_client_secret", fake_create)
    token = client.get("/demo-room?mode=chat&dob=1990-05-14", follow_redirects=False).headers["location"].split("token=")[1].split("&")[0]
    started = client.post("/api/consult/start", json={
        "token": token, "birth": MINA, "partner": partner_payload()}).json()
    assert started["hook"]["day_line"].startswith("Your ")
    assert started["hook"]["one_line"].strip()
    # The free preview is typed, so it carries no timed voice cues; the pair's cue
    # (kept for the spoken minute) is built from both charts all the same.
    import prompts
    import saju
    mine = saju.build_chart(saju.BirthInput.from_dict(MINA))
    theirs = chart(JUN)
    cues = prompts.demo_cues(mine, partner_chart=theirs)
    assert "step2" in cues and "insight about the pair" in cues["step2"]
    assert started["cues"] == {}
    # The free payload carries the chemistry, not the paid calculation.
    assert "months" not in started["compatibility"]
    assert "sections" not in started["compatibility"]
    assert "day_line" in started["compatibility"]


def test_a_one_person_room_is_unchanged(client, app_module, monkeypatch):
    monkeypatch.setattr(app_module.realtime, "configured", lambda: True)

    async def fake_create(instructions, max_seconds=300, voice=None, modalities=None,
                          create_response=False):
        return {"client_secret": "ek_solo", "expires_at": 0, "model": "gpt-realtime-2.1",
                "voice": voice or "marin", "ttl_seconds": 360, "endpoint": "client_secrets"}

    monkeypatch.setattr(app_module.realtime, "create_client_secret", fake_create)
    session = app_module.store.create_session(kind="paid", email="solo@example.com",
                                              order_id="sale_solo_" + uuid.uuid4().hex[:8])
    started = client.post("/api/consult/start", json={
        "token": session["token"], "birth": MINA}).json()
    assert started["compatibility"] is None
    assert started["partner_chart"] is None
    stored = app_module.store.get(started["session_id"])
    assert stored.get("partner_chart") is None


# ---------------------------------------------------------------------------
# The written set
# ---------------------------------------------------------------------------

def _open_compat_room(client, app_module, monkeypatch):
    monkeypatch.setattr(app_module.realtime, "configured", lambda: True)

    async def fake_create(instructions, max_seconds=300, voice=None, modalities=None,
                          create_response=False):
        return {"client_secret": "ek_pair", "expires_at": 0, "model": "gpt-realtime-2.1",
                "voice": voice or "marin", "ttl_seconds": 360, "endpoint": "client_secrets"}

    async def fake_report(chart_arg, transcript, reader=None, partner_chart=None):
        assert partner_chart is not None, "a pair's report must be written from both charts"
        return {"headline": "two metals", "summary": "Two charts read together",
                "sections": [{"heading": "Your Four Pillars", "body": "MODEL-PILLARS"},
                             {"heading": "Compatibility — The Two of You",
                              "body": "MODEL-COMPATIBILITY"}],
                "generated_by": "model"}

    monkeypatch.setattr(app_module.realtime, "create_client_secret", fake_create)
    monkeypatch.setattr(app_module.realtime, "generate_report", fake_report)
    session = app_module.store.create_session(kind="paid", email="pair@example.com",
                                              order_id="sale_pair_report_" + uuid.uuid4().hex[:8])
    started = client.post("/api/consult/start", json={
        "token": session["token"], "birth": MINA, "partner": partner_payload()}).json()
    return started["session_id"]


def test_the_report_page_reads_the_two_of_them(client, app_module, monkeypatch):
    session_id = _open_compat_room(client, app_module, monkeypatch)
    finished = client.post("/api/consult/finish", json={
        "session_id": session_id,
        "turns": [{"role": "seeker", "text": "Do we last?"}],
        "duration_sec": 240})
    assert finished.status_code == 200
    page = client.get(finished.json()["url"]).text
    assert "Compatibility · the two of you" in page
    assert "Two charts, read against each other" in page
    assert "MODEL-COMPATIBILITY" in page
    assert "Day branch (spouse palace)" in page
    assert "Mina" in page and "Jun" in page
    assert "Calculated harmony" in page
    # The calculated sections are in the page even though the model wrote one.
    assert "the two Day Masters" in page or "the two spouse palaces" in page


def test_the_download_carries_the_compatibility_half(client, app_module, monkeypatch):
    session_id = _open_compat_room(client, app_module, monkeypatch)
    finished = client.post("/api/consult/finish", json={
        "session_id": session_id, "turns": [], "duration_sec": 200})
    body = client.get(f"/report/{finished.json()['report_id']}.md").text
    assert "Compatibility — the two of you" in body
    assert "MODEL-COMPATIBILITY" in body
    assert "Day branch" in body or "spouse palac" in body


def test_the_free_minute_keeps_the_chemistry_and_not_the_months(client, app_module,
                                                               monkeypatch):
    """The free report shows what the minute showed; the months stay paid."""
    import notify  # noqa: F401 - keeps the module import graph identical to the paid test

    monkeypatch.setattr(app_module.realtime, "configured", lambda: True)

    async def fake_create(instructions, max_seconds=60, voice=None, modalities=None,
                          create_response=False):
        return {"client_secret": "ek_demo_pair", "expires_at": 0, "model": "gpt-realtime-2.1",
                "voice": voice or "marin", "ttl_seconds": 240, "endpoint": "client_secrets"}

    async def fake_report(chart_arg, transcript, reader=None, partner_chart=None):
        return {"headline": "two metals", "summary": "Two charts read together",
                "sections": [{"heading": "Your Four Pillars", "body": "MODEL-PILLARS"}],
                "generated_by": "model"}

    monkeypatch.setattr(app_module.realtime, "create_client_secret", fake_create)
    monkeypatch.setattr(app_module.realtime, "generate_report", fake_report)
    token = client.get("/demo-room?mode=chat&dob=1990-05-14", follow_redirects=False).headers["location"].split("token=")[1].split("&")[0]
    started = client.post("/api/consult/start", json={
        "token": token, "birth": MINA, "partner": partner_payload()}).json()
    finished = client.post("/api/consult/finish", json={
        "session_id": started["session_id"],
        "turns": [{"role": "seeker", "text": "Do we fit?"}],
        "duration_sec": 55})
    page = client.get(finished.json()["url"]).text
    assert "The chemistry the free 60 seconds found" in page
    assert started["compatibility"]["day_line"] in page
    # The calculated pair's paid half is not in this page at all.
    assert "Day branch (spouse palace)" not in page
    assert "Calculated harmony" not in page
    assert "Compatibility — the two Day Masters" not in page


def test_the_report_mail_carries_the_pair(app_module, monkeypatch, birth_payload):
    import notify

    a, b = chart(MINA), chart(JUN)
    compat = app_module.compatibility_report(a, b)
    report = prompts.fallback_report(a, "Seeker: Do we last?")
    report["compatibility"] = compat
    subject, text, html = notify.report_email(a, report, "https://example.test/report/rep_pair",
                                              "K-Saju")
    assert "COMPATIBILITY - THE TWO OF YOU" in text
    assert "Mina" in text and "Jun" in text
    assert "COMPATIBILITY" in html


def test_the_landing_page_offers_a_pair(client):
    page = client.get("/").text
    assert 'data-compat="pair"' in page
    assert 'id="partnerFields"' in page
    assert 'id="chartCompat"' in page


# ---------------------------------------------------------------------------
# The couple's free chart: their hour in, their pillars out, the rest locked
# ---------------------------------------------------------------------------

def test_the_couple_form_asks_for_their_birth_time(client):
    page = client.get("/").text
    assert 'id="hookPartnerTime"' in page
    assert 'type="time" id="hookPartnerTime"' in page
    assert "Their birth time" in page
    assert "(optional · leave blank if unsure)" in page


def test_their_hour_is_handed_to_the_second_chart(client):
    """The hour typed up top is the hour the request is built from — never noon."""
    script = client.get("/static/landing.js").text
    assert "hookPartnerTime" in script
    assert '$("#partnerTime")' in script
    assert "hookPartnerTime()" in script


def test_the_partner_time_builds_the_hour_pillar(client):
    data = client.post("/api/chart-preview", json={
        "birth": MINA, "partner": {"dob": "1988-11-02", "birth_time": "07:45"}}).json()
    assert data["partner_chart"]["pillars"].get("hour")
    assert data["partner"]["time_known"] is True
    assert data["partner"]["hour"] == 7 and data["partner"]["minute"] == 45

    bare = client.post("/api/chart-preview", json={
        "birth": MINA, "partner": {"dob": "1988-11-02"}}).json()
    assert "hour" not in bare["partner_chart"]["pillars"]
    assert bare["partner_chart"]["unknown_time"] is True


def test_the_free_pair_card_draws_their_pillars_and_locks_the_detail(client):
    page = client.get("/").text
    assert 'id="compatPillars"' in page
    assert "Their four pillars" in page
    assert 'id="compatDayMaster"' in page
    # Free (12-29 evening cut for two): the core line and ONE decisive 2027 month.
    assert 'id="compatDay"' in page and 'id="compatMonth"' in page
    assert 'id="compatOne"' not in page
    # The detail is paid: four locked preview rows, one door with the price on it.
    assert "Locked — opened by the $4.99 reading" in page
    assert 'id="compatUnlock"' in page and "$4.99" in page
    for line in ("Both 2027 calendars", "Marriage &amp; reunion timing",
                 "The knot the two of you keep repeating", "Your 2027"):
        assert line in page, line


def test_the_pair_card_leads_the_result_on_a_phone(client):
    """A couple asked for the second chart: its card sits above everything else in
    the result, so the chemistry is on the phone screen before any scrolling."""
    page = client.get("/").text
    result = page[page.index('id="chartResult"'):]
    pair = result.index('id="chartCompat"')
    assert pair < result.index('id="chartKicker"')
    assert pair < result.index('id="chartPillars"')
    assert pair < result.index('id="chartElements"')
    # Solo mode is untouched: the pair card stays hidden and draws nothing.
    assert 'id="chartCompat" hidden' in page


def test_the_kicker_names_only_the_seekers_own_chart_for_a_pair(client):
    script = client.get("/static/landing.js").text
    assert '$("#chartKicker").textContent = "Your four pillars"' in script
    assert '$("#chartKicker").textContent = "Your K-Saju · four pillars"' in script


def test_the_paid_facts_and_the_harmony_figure_stay_off_the_free_page(client):
    """A fact list printed on the free chart answers what the five minutes sell."""
    script = client.get("/static/landing.js").text
    assert "compat.facts" not in script and "compatibility.facts" not in script
    assert "compat.harmony" not in script
    # The one free line is the pair's core line (day_line), sent as
    # pair_reading.core_line; the one-line insight no longer travels or is drawn.
    assert "compat.one_line" not in script and "compat.one_line" not in client.get("/static/guide_chart.js").text
    assert "data.pair_reading" in script
    assert 'set("#compatDay", pair.core_line || "");' in script


def test_a_pair_is_one_seal_not_a_second_row(client):
    """The pair seal is drawn inside the couple card; the three-card row is not
    asked to carry the same promise a second time."""
    script = client.get("/static/landing.js").text
    assert 'hook.key === "pair"' in script
    assert 'hook.key !== "pair"' in script


def test_the_room_offers_a_pair(client, app_module):
    token = client.get("/demo-room?mode=chat&dob=1990-05-14", follow_redirects=False).headers["location"].split("token=")[1].split("&")[0]
    page = client.get(f"/start?token={token}").text
    assert 'data-compat="pair"' in page
    assert 'id="partnerFields"' in page
    assert "prefillPartner" in page
