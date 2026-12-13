"""True Solar Time (眞太陽時): the clock corrected to the sun at the birthplace.

A birth time is written on a clock, but the hour pillar is about the sun. West
of a zone's meridian the sun runs behind the clock — Singapore, 16° west of
120°E, is nearly 65 minutes behind — and a birth on the 巳/辰 boundary belongs
to the previous hour branch once corrected. These tests pin three things:

* the correction itself (longitude + equation of time, with the real offset a
  zone had on that date, summer time included);
* that a chart without a birthplace is the chart it always was, to the bit;
* that the visitor sees the correction rather than being handed it.
"""

from __future__ import annotations

from datetime import date, datetime

import pytest


def chart_of(**fields):
    import saju
    birth = saju.BirthInput.from_dict(fields)
    return birth, saju.build_chart(birth)


SINGAPORE = {"calendar": "solar", "year": 1995, "month": 6, "day": 15,
             "time_known": True, "hour": 9, "minute": 36, "gender": "female",
             "tz_offset": 9, "birth_place": "Singapore"}

SEOUL = {"calendar": "solar", "year": 1973, "month": 3, "day": 15,
         "time_known": True, "hour": 7, "minute": 30, "gender": "male",
         "birth_place": "Seoul"}


# ---------------------------------------------------------------------------
# The correction, on the example the brief fixes
# ---------------------------------------------------------------------------

def test_singapore_0936_becomes_0831_and_the_hour_pillar_moves_one_place(app_module):
    _, chart = chart_of(**SINGAPORE)
    solar = chart["true_solar_time"]
    assert solar["to"] == "08:31"
    assert solar["from"] == "09:36"
    assert solar["shift_minutes"] == -65
    assert solar["longitude"] == 103.82
    assert solar["meridian"] == 120.0
    # 09:36 is 巳 (Si); 08:31 is 辰 (Chen) — the same day, one branch earlier.
    assert chart["pillars"]["hour"]["roman"] == "Jia Chen"
    _, uncorrected = chart_of(**{**SINGAPORE, "birth_place": ""})
    assert uncorrected["pillars"]["hour"]["roman"] == "Yi Si"
    assert uncorrected["pillars"]["day"] == chart["pillars"]["day"]


def test_the_line_reads_as_the_brief_asked(app_module):
    _, chart = chart_of(**SINGAPORE)
    assert chart["true_solar_time"]["line"] == (
        "True Solar Time: 08:31 (from 09:36, Singapore 103.8°E)")


def test_a_birth_city_sets_the_clock_to_that_city_not_the_form_default(app_module):
    birth, chart = chart_of(**SINGAPORE)
    assert birth.utc_offset_for(datetime(1995, 6, 15, 9, 36)) == 8.0
    assert chart["input"]["tz_offset"] == 8.0
    assert chart["input"]["tz_label"] == "UTC+08:00"


def test_korea_is_corrected_from_135e_to_seouls_own_meridian(app_module):
    _, chart = chart_of(**SEOUL)
    # 4 min per degree: Seoul, 127.0°E against the 135°E meridian = -32 min,
    # and mid-March's equation of time takes about ten more.
    assert chart["true_solar_time"]["shift_minutes"] == pytest.approx(-42, abs=2)
    assert chart["true_solar_time"]["meridian"] == 135.0
    # 07:30 is 辰 on the clock; 06:48 is 卯 on the sun.
    assert chart["true_solar_time"]["to"].startswith("06:4")
    assert chart["pillars"]["hour"]["branch"] == "卯"


# ---------------------------------------------------------------------------
# Longitude, the equation of time, and the zone actually in force
# ---------------------------------------------------------------------------

def test_the_equation_of_time_stays_inside_its_real_bounds(app_module):
    import saju
    values = {date(1995, 1, 15): None, date(1995, 6, 15): None,
              date(1995, 11, 3): None, date(1995, 12, 25): None}
    for day in values:
        values[day] = saju.equation_of_time_minutes(day)
    assert all(-17.0 < value < 17.0 for value in values.values())
    assert abs(values[date(1995, 6, 15)]) < 2.0          # the June minimum
    assert values[date(1995, 11, 3)] > 15.0              # the November peak
    assert abs(values[date(1995, 12, 25)]) < 1.5         # the December zeroing
    # The half-hour zone is honoured: India's standard meridian is 82.5°E.
    india = saju.BirthInput.from_dict({**SINGAPORE, "birth_place": "Mumbai"})
    _, chart = chart_of(**{**SINGAPORE, "birth_place": "Mumbai"})
    assert india.place_tz == "Asia/Kolkata"
    assert chart["true_solar_time"]["meridian"] == 82.5


def test_a_longitude_alone_corrects_against_the_zone_it_was_given(app_module):
    _, chart = chart_of(**{**SINGAPORE, "birth_place": "", "longitude": 103.82,
                           "tz_offset": 8})
    assert chart["true_solar_time"]["to"] == "08:31"
    assert chart["true_solar_time"]["line"] == (
        "True Solar Time: 08:31 (from 09:36, longitude 103.8°E)")


def test_summer_time_is_corrected_from_the_offset_really_in_force(app_module):
    birth, _ = chart_of(calendar="solar", year=1995, month=7, day=1,
                        time_known=True, hour=12, minute=0, birth_place="New York")
    _, january_chart = chart_of(calendar="solar", year=1995, month=1, day=15,
                                time_known=True, hour=12, minute=0, birth_place="New York")
    assert birth.utc_offset_for(datetime(1995, 7, 1, 12, 0)) == -4.0
    assert birth.utc_offset_for(datetime(1995, 1, 15, 12, 0)) == -5.0
    # The meridian follows the offset in force: 60°W in July, 75°W in January.
    july_chart = chart_of(calendar="solar", year=1995, month=7, day=1,
                          time_known=True, hour=12, minute=0, birth_place="New York")[1]
    assert july_chart["true_solar_time"]["meridian"] == -60.0
    assert january_chart["true_solar_time"]["meridian"] == -75.0


def test_a_place_works_for_the_partner_too(client):
    payload = {"birth": {"calendar": "solar", "year": 1990, "month": 5, "day": 5,
                         "time_known": True, "hour": 14, "minute": 30},
               "partner": {"dob": "1995-06-15", "birth_time": "09:36",
                           "birth_place": "Singapore"}}
    data = client.post("/api/chart-preview", json=payload).json()
    assert data["partner_chart"]["true_solar_time"]["to"] == "08:31"
    assert data["partner_chart"]["pillars"]["hour"]["branch"] == "辰"


# ---------------------------------------------------------------------------
# Nothing entered, nothing changed
# ---------------------------------------------------------------------------

def test_without_a_place_the_chart_is_the_chart_it_always_was(app_module):
    plain = {"calendar": "solar", "year": 1988, "month": 5, "day": 14,
             "time_known": True, "hour": 23, "minute": 30, "gender": "male",
             "tz_offset": 9, "concern": "new_year", "name": "Mina"}
    with_key = chart_of(**plain)[1]
    without_key = chart_of(**{**plain, "birth_place": ""})[1]
    assert with_key == without_key
    assert "true_solar_time" not in with_key
    assert "birth_place" not in with_key["input"]


def test_an_unknown_place_is_a_sentence_not_a_silent_guess(app_module):
    import saju
    with pytest.raises(saju.SajuError) as failure:
        saju.BirthInput.from_dict({**SINGAPORE, "birth_place": "Atlantis"})
    assert "Atlantis" in str(failure.value)
    with pytest.raises(saju.SajuError):
        saju.BirthInput.from_dict({**SINGAPORE, "birth_place": "", "longitude": 300})


def test_a_city_needs_an_hour_to_correct(app_module):
    _, chart = chart_of(calendar="solar", year=1995, month=6, day=15,
                        time_known=False, birth_place="Singapore")
    assert "true_solar_time" not in chart
    assert "hour" not in chart["pillars"]
    # The zone is still read from the city, so the year/month instant is right.
    assert chart["input"]["tz_offset"] == 8.0


# ---------------------------------------------------------------------------
# The API and the page
# ---------------------------------------------------------------------------

def test_the_api_returns_the_correction_and_the_line(client):
    response = client.post("/api/chart-preview", json={"birth": SINGAPORE})
    assert response.status_code == 200
    chart = response.json()["chart"]
    assert chart["true_solar_time"]["line"].startswith("True Solar Time: 08:31")
    assert chart["pillars"]["hour"]["branch"] == "辰"


def test_the_api_leaves_the_key_out_when_no_place_was_entered(client):
    response = client.post("/api/chart-preview", json={"birth": {
        "calendar": "solar", "year": 1995, "month": 6, "day": 15,
        "time_known": True, "hour": 9, "minute": 36}})
    assert "true_solar_time" not in response.json()["chart"]


def test_the_api_says_so_when_the_city_is_unknown(client):
    response = client.post("/api/chart-preview", json={"birth": {
        **SINGAPORE, "birth_place": "Narnia"}})
    assert response.status_code == 400
    assert "Narnia" in response.json()["detail"]


def test_the_landing_form_offers_the_city_and_the_result_line(client):
    body = client.get("/").text
    assert 'id="birthPlace"' in body
    assert 'list="birthCities"' in body
    assert 'id="birthCities"' in body
    assert '<option value="Singapore"></option>' in body
    assert 'id="partnerPlace"' in body
    assert 'id="chartTst"' in body
    script = client.get("/static/landing.js").text
    assert "birth_place" in script and "chartTst" in script


def test_the_guide_page_says_the_correction_is_optional(client):
    body = client.get("/bazi-calculator").text
    assert "true solar time" in body.lower()
    assert "birth city" in body.lower()


@pytest.mark.parametrize("query", ["Singapore", "singapore, singapore",
                                   "singap", "Seoul, South Korea", "서울",
                                   "New York City", "São Paulo"])
def test_the_city_table_answers_the_ways_people_type(app_module, query):
    import places
    assert places.find(query) is not None, query


def test_the_city_table_is_broad_enough_and_has_no_duplicates(app_module):
    import places
    names = places.names()
    assert len(names) >= 80
    assert len(names) == len(set(names))
    for required in ("Singapore", "Kuala Lumpur", "London", "New York",
                     "Los Angeles", "Toronto", "Sydney", "Tokyo", "Seoul",
                     "Hong Kong", "Taipei", "Manila", "Jakarta", "Bangkok",
                     "Mumbai", "Dubai", "Paris", "Berlin", "Gapyeong"):
        assert required in names, required
