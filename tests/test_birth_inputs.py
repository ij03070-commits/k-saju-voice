"""Solar/lunar and the born hour: asked in the open, carried, and handed over.

The chart is only as good as its inputs. A lunar birthday typed as solar draws
the wrong year and month pillars, and a missing hour leaves the fourth pillar
blank — so both are asked beside the date rather than folded away, and both ride
the link from the first screen into the room. These tests pin the three places
they have to survive: the landing page's chart form, the room's intake form, and
the POST that starts the reading.
"""

from __future__ import annotations

import pytest


def mock_secret(monkeypatch, app_module):
    monkeypatch.setattr(app_module.realtime, "configured", lambda: True)

    async def fake_create(instructions, max_seconds=300, voice=None, modalities=None, create_response=False):
        return {"client_secret": "ek_test_123", "expires_at": 0,
                "model": "gpt-realtime-2.1", "voice": voice or "marin",
                "ttl_seconds": max_seconds + 180, "endpoint": "client_secrets"}

    monkeypatch.setattr(app_module.realtime, "create_client_secret", fake_create)


def demo_token(client) -> str:
    response = client.get("/demo-room?mode=chat&dob=1990-05-14", follow_redirects=False)
    assert response.status_code == 303
    return response.headers["location"].split("token=")[1].split("&")[0]


def slice_between(body: str, start_marker: str, end_marker: str) -> str:
    start = body.index(start_marker)
    return body[start:body.index(end_marker, start)]


# ---------------------------------------------------------------------------
# The query string: checked, not trusted
# ---------------------------------------------------------------------------

def test_prefill_carries_the_calendar_and_the_hour(app_module):
    carried = app_module.prefill_birth("1973-03-15", "new_year", "male", "lunar", "5:30", "1")
    assert carried == {"dob": "1973-03-15", "concern": "new_year", "gender": "male",
                       "calendar": "lunar", "birth_time": "05:30", "leap": "1"}


def test_prefill_drops_a_made_up_calendar_and_hour(app_module):
    carried = app_module.prefill_birth("1973-03-15", "", "", "martian", "25:99")
    assert carried == {"dob": "1973-03-15"}


def test_the_solar_calendar_is_carried_as_solar(app_module):
    assert app_module.prefill_birth("1973-03-15", "", "", "solar", "")["calendar"] == "solar"


def test_a_leap_month_only_survives_on_a_lunar_birth(app_module):
    solar = app_module.prefill_birth("1973-03-15", "", "", "solar", "", "1")
    assert "leap" not in solar
    lunar = app_module.prefill_birth("1973-03-15", "", "", "lunar", "", "1")
    assert lunar["leap"] == "1"


# ---------------------------------------------------------------------------
# The link: landing → free-minute room
# ---------------------------------------------------------------------------

def test_the_demo_link_carries_the_lunar_birth_and_the_hour(client):
    response = client.get("/demo-room?mode=chat&dob=1973-03-15&calendar=lunar&birth_time=05:30",
                          follow_redirects=False)
    assert response.status_code == 303
    location = response.headers["location"]
    assert "dob=1973-03-15" in location
    assert "calendar=lunar" in location
    assert "birth_time=05%3A30" in location
    token = location.split("token=")[1].split("&")[0].split("&")[0]
    assert token
    room = client.get(location).text
    assert '"dob": "1973-03-15"' in room
    assert '"calendar": "lunar"' in room
    assert '"birth_time": "05:30"' in room


def test_a_junk_calendar_and_hour_never_reach_the_room(client):
    response = client.get("/demo-room?dob=1973-03-15&calendar=mars&birth_time=25:99",
                          follow_redirects=False)
    location = response.headers["location"]
    assert "dob=1973-03-15" in location
    assert "calendar=" not in location
    assert "birth_time=" not in location
    room = client.get(location).text
    assert '"dob": "1973-03-15"' in room
    assert '"calendar": ' not in room
    assert '"birth_time": ' not in room


def test_a_start_link_carries_the_lunar_birth_the_hour_and_the_leap_month(client):
    token = demo_token(client)
    page = client.get(f"/start?token={token}&dob=1973-03-15&calendar=lunar"
                      "&birth_time=05:30&leap=1").text
    assert '"dob": "1973-03-15"' in page
    assert '"calendar": "lunar"' in page
    assert '"birth_time": "05:30"' in page
    assert '"leap": "1"' in page


# ---------------------------------------------------------------------------
# The forms: both fields in the open on every intake screen
# ---------------------------------------------------------------------------

def test_the_landing_chart_form_asks_calendar_and_hour_before_the_fold(client):
    form = slice_between(client.get("/").text, 'id="chartForm"', "</form>")
    head = form[:form.index('<details class="optional-fields">')]
    assert 'data-calendar="solar"' in head and 'data-calendar="lunar"' in head
    assert 'id="calendar"' in head                       # the value the script reads
    assert 'id="leapHint"' in head                       # leap month for a lunar date
    assert 'id="birthTime"' in head and 'id="timeKnown"' in head
    assert head.index('id="birthDate"') < head.index('data-calendar="lunar"')
    assert head.index('id="birthDate"') < head.index('id="birthTime"')


def test_the_paid_intake_asks_calendar_and_hour_before_the_fold(client, app_module):
    import uuid
    token = app_module.store.create_session(
        kind="paid", email="mina@example.com",
        order_id="sale_" + uuid.uuid4().hex[:8])["token"]
    page = client.get(f"/start?token={token}").text
    head = page[:page.index('<details class="optional-fields">')]
    for marker in ('data-calendar="lunar"', 'id="birthTime"', 'id="timeKnown"'):
        assert marker in head, marker


def test_the_demo_intake_asks_the_calendar_before_the_fold_and_keeps_the_hour_under_it(client):
    """The free room's first screen is the date, solar or lunar, and one button.

    The born hour is optional and lives inside the fold under that button: the
    chart is drawn without it, and the visitor who knows their hour can still
    add it before the first question."""
    page = client.get(f"/start?token={demo_token(client)}").text
    intake = slice_between(page, 'id="intake"', 'id="room"')
    head = intake[:intake.index('<details class="optional-fields">')]
    assert 'data-calendar="lunar"' in head
    fold = intake[intake.index('<details class="optional-fields">'):]
    for marker in ('id="birthTime"', 'id="timeKnown"'):
        assert marker in fold, marker


# ---------------------------------------------------------------------------
# The script: what the form hands to the POST
# ---------------------------------------------------------------------------

def test_the_room_script_reads_the_hour_only_when_one_is_given(client):
    script = client.get("/static/consult.js").text
    assert 'const timeKnown = !checkedOf("#timeKnown") && timeValue !== "";' in script
    assert 'timeValue.split(":").map(Number) : [null, 0]' in script
    # The prefill applies the calendar (and its leap month) and the hour.
    assert 'prefill.calendar' in script and 'prefill.birth_time' in script
    assert '$("#calendar").dispatchEvent(new Event("change"))' in script


def test_the_landing_script_reads_the_hour_only_when_one_is_given(client):
    script = client.get("/static/landing.js").text
    assert 'timeKnown ? timeValue.split(":").map(Number) : [null, 0]' in script
    assert 'data-calendar' in script
    assert 'calendar.dispatchEvent(new Event("change"))' in script
    # The free minute is opened on the same chart: a lunar date and a given hour
    # ride every demo link from the calculator.
    assert "carriedExtras" in script
    assert 'extras.calendar = "lunar"' in script
    assert "extras.birth_time" in script


# ---------------------------------------------------------------------------
# The POST: a lunar date with an hour reaches the chart as both
# ---------------------------------------------------------------------------

def test_a_lunar_birth_with_an_hour_is_the_chart_the_reader_gets(client, app_module,
                                                                 monkeypatch):
    mock_secret(monkeypatch, app_module)
    token = demo_token(client)
    birth = {"calendar": "lunar", "year": 1973, "month": 3, "day": 15, "leap": False,
             "time_known": True, "hour": 5, "minute": 30, "gender": "male",
             "tz_offset": 9, "concern": "new_year"}
    response = client.post("/api/consult/start",
                           json={"token": token, "birth": birth, "entry_mode": "chat"})
    assert response.status_code == 200
    chart = response.json()["chart"]
    assert chart["input"]["calendar"] == "lunar"
    assert chart["input"]["time_known"] is True and chart["input"]["hour"] == 5
    assert "hour" in chart["pillars"]                    # the fourth pillar is drawn
    assert chart["solar_date"] == "1973-04-17"           # the Korean lunar conversion
    assert chart["four_pillars"] == "癸丑 丙辰 癸未 乙卯"

    session = app_module.store.get_by_token(token)
    assert session["birth"]["calendar"] == "lunar"


def test_an_empty_hour_leaves_the_fourth_pillar_out(client, app_module, monkeypatch):
    mock_secret(monkeypatch, app_module)
    token = demo_token(client)
    birth = {"calendar": "solar", "year": 1973, "month": 3, "day": 15,
             "time_known": False, "hour": None, "minute": 0, "tz_offset": 9}
    response = client.post("/api/consult/start",
                           json={"token": token, "birth": birth, "entry_mode": "chat"})
    assert response.status_code == 200
    chart = response.json()["chart"]
    assert chart["unknown_time"] is True
    assert "hour" not in chart["pillars"]
