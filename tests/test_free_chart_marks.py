"""The two marks a reader expects on any chart, open on the free one.

Someone arriving from a BaZi calculator will look for the ten gods over the
pillars and the ten-year cycles under them. Both are ordinary jeongmyeong
arithmetic that ``saju.py`` already owns, so they cost nothing to serve — and
both stop exactly where the paid reading starts: the cycles are named, the
months inside them are not.
"""

from __future__ import annotations

import json
import re
from datetime import date

MINA = {
    "calendar": "solar", "year": 1990, "month": 5, "day": 5, "leap": False,
    "time_known": True, "hour": 14, "minute": 30, "gender": "female",
    "tz_offset": 9, "concern": "new_year", "name": "Mina",
}
NO_TIME = dict(MINA, time_known=False, hour=None, minute=None)
NO_GENDER = dict(MINA, gender="unspecified")

ISO_DATE = re.compile(r"20\d{2}-\d{2}-\d{2}")


def chart_of(payload: dict):
    import saju
    return saju.build_chart(saju.BirthInput.from_dict(payload))


# ---------------------------------------------------------------------------
# Ten gods: one over each pillar, the day named for itself
# ---------------------------------------------------------------------------

def test_every_pillar_names_the_ten_god_of_its_stem(client):
    import saju

    data = client.post("/api/chart-preview", json={"birth": MINA}).json()
    chart = data["chart"]
    gods = data["ten_gods"]
    day_stem = chart["day_master"]["stem"]

    assert set(gods) == {"year", "month", "day", "hour"}
    for key in ("year", "month", "day", "hour"):
        pillar = chart["pillars"][key]
        mark = gods[key]["stem_god"]
        assert gods[key]["hanja"] == pillar["hanja"]
        assert mark["hanja"], key                      # a Chinese chart's mark
        if key == "day":
            assert mark["english"] == "Day Master"
            assert mark["hanja"] == "日主"
        else:
            english, korean = saju.ten_god(day_stem, pillar["stem"])
            assert mark["english"] == english
            assert mark["korean"] == korean
            assert mark["hanja"] == saju.TEN_GOD_HANJA[korean]


def test_the_day_pillar_is_not_given_a_relation_to_itself(client):
    data = client.post("/api/chart-preview", json={"birth": MINA}).json()
    day = data["ten_gods"]["day"]["stem_god"]
    assert day["korean"] == "일간"
    # It is the day master, so it never borrows the "Friend" a peer would get.
    assert day["english"] != "Friend"


def test_the_branch_carries_the_god_of_its_main_hidden_stem(client):
    import saju

    data = client.post("/api/chart-preview", json={"birth": MINA}).json()
    hidden = saju.branch_ten_gods(data["chart"])
    for key, mark in data["ten_gods"].items():
        assert mark["branch_god"]["stem"] == hidden[key]["stem"]
        assert mark["branch_god"]["english"] == hidden[key]["english"]
        assert mark["branch_god"]["hanja"] == saju.TEN_GOD_HANJA[hidden[key]["korean"]]


def test_an_unknown_hour_is_left_out_not_guessed(client):
    data = client.post("/api/chart-preview", json={"birth": NO_TIME}).json()
    assert "hour" not in data["ten_gods"]
    assert set(data["ten_gods"]) == {"year", "month", "day"}


def test_every_ten_god_that_exists_is_written_in_hanja():
    import saju

    assert len(saju.TEN_GOD_HANJA) == len({korean for _, korean in saju.TEN_GODS.values()})
    for _, korean in saju.TEN_GODS.values():
        assert saju.TEN_GOD_HANJA[korean]
    assert saju.TEN_GOD_HANJA["정관"] == "正官"
    assert saju.TEN_GOD_HANJA["편관"] == "七殺"


# ---------------------------------------------------------------------------
# 10-year luck pillars: eight cycles, the one being lived marked
# ---------------------------------------------------------------------------

def test_the_luck_pillars_are_eight_and_run_the_engine_direction(client):
    import saju

    data = client.post("/api/chart-preview", json={"birth": MINA}).json()
    luck = data["luck_pillars"]
    chart = data["chart"]
    engine = saju.daewoon(chart, 8)

    assert luck["direction"] == engine["direction"] == saju.daewoon_direction(chart)
    assert luck["gate"] == luck["direction"]
    assert len(luck["cycles"]) == 8
    assert [cycle["hanja"] for cycle in luck["cycles"]] == [c["hanja"] for c in engine["cycles"]]
    assert luck["start"]["years"] == engine["start"]["years"]
    assert luck["start"]["months"] == engine["start"]["months"]


def test_each_cycle_carries_its_ages_and_the_years_they_fall_in(client):
    data = client.post("/api/chart-preview", json={"birth": MINA}).json()
    luck = data["luck_pillars"]
    for cycle in luck["cycles"]:
        assert cycle["to_age"] - cycle["from_age"] == 9      # ten years, inclusive
        assert cycle["ages"] == f"{cycle['from_age']}–{cycle['to_age']}"
        assert cycle["from_year"] == 1990 + cycle["from_age"]
        assert cycle["to_year"] == 1990 + cycle["to_age"]
    ages = [cycle["from_age"] for cycle in luck["cycles"]]
    assert ages == sorted(ages)
    assert [b - a for a, b in zip(ages, ages[1:])] == [10] * 7


def test_the_decade_being_lived_is_marked_once_and_correctly(client):
    data = client.post("/api/chart-preview", json={"birth": MINA}).json()
    luck = data["luck_pillars"]
    marked = [cycle for cycle in luck["cycles"] if cycle["now"]]
    assert len(marked) == 1
    today = date.today()
    age = today.year - 1990 - ((today.month, today.day) < (5, 5))
    assert marked[0]["from_age"] <= age <= marked[0]["to_age"]
    assert luck["current"] == marked[0]["hanja"]


def test_an_old_seeker_still_sees_the_decade_they_are_in(client):
    old = dict(MINA, year=1930, month=3, day=3)
    data = client.post("/api/chart-preview", json={"birth": old}).json()
    luck = data["luck_pillars"]
    assert len(luck["cycles"]) == 8
    marked = [cycle for cycle in luck["cycles"] if cycle["now"]]
    assert len(marked) == 1
    assert marked[0]["from_age"] <= (date.today().year - 1930) <= marked[0]["to_age"]


def test_a_chart_without_gender_draws_one_gate_and_says_which(client):
    data = client.post("/api/chart-preview", json={"birth": NO_GENDER}).json()
    luck = data["luck_pillars"]
    assert luck["direction"] == "undetermined"
    assert luck["gate"] == "forward"
    assert len(luck["cycles"]) == 8
    assert "gender" in luck["note"].lower()


def test_each_cycle_carries_the_ten_god_of_its_stem(client):
    import saju

    data = client.post("/api/chart-preview", json={"birth": MINA}).json()
    day_stem = data["chart"]["day_master"]["stem"]
    for cycle in data["luck_pillars"]["cycles"]:
        english, korean = saju.ten_god(day_stem, cycle["stem"])
        assert cycle["ten_god"]["english"] == english
        assert cycle["ten_god"]["hanja"] == saju.TEN_GOD_HANJA[korean]


def test_the_same_chart_draws_the_same_daewoon_twice(client):
    first = client.post("/api/chart-preview", json={"birth": MINA}).json()
    second = client.post("/api/chart-preview", json={"birth": MINA}).json()
    assert first["ten_gods"] == second["ten_gods"]
    assert first["luck_pillars"] == second["luck_pillars"]


# ---------------------------------------------------------------------------
# The seal stays: the decade is named, the months inside it are not
# ---------------------------------------------------------------------------

def test_the_new_marks_carry_no_calendar_date(client):
    for payload in (MINA, NO_TIME, NO_GENDER, dict(MINA, year=1973, month=2, day=14, hour=3, minute=50)):
        data = client.post("/api/chart-preview", json={"birth": payload}).json()
        blob = json.dumps({"ten_gods": data["ten_gods"], "luck_pillars": data["luck_pillars"]},
                          ensure_ascii=False)
        assert not ISO_DATE.search(blob), payload
        assert "→" not in blob


def test_the_three_seals_are_still_the_three_seals(client):
    """The open marks did not pay for themselves with the lock — the sample chart
    keeps the three seals; the visitor's own free cut (12-29) sends none."""
    data = client.post("/api/chart-preview", json={"sample": True, "birth": MINA}).json()
    assert [hook["key"] for hook in data["lock_hooks"]] == ["watch", "breakthrough", "charm"]
    assert all(hook["badge"] == "████ 2027" for hook in data["lock_hooks"])
    assert data["chart"]["plain"]["curiosity"]["sealed"] is True
    own = client.post("/api/chart-preview", json={"birth": MINA}).json()
    assert own["lock_hooks"] == []


# ---------------------------------------------------------------------------
# The page draws both
# ---------------------------------------------------------------------------

def test_the_landing_page_carries_the_luck_block(client):
    body = client.get("/").text
    assert 'id="chartLuck"' in body
    assert 'id="luckRow"' in body and 'id="luckSub"' in body and 'id="luckNote"' in body
    assert "10-Year Luck Pillars" in body and "大運" in body
    # Under the chart it belongs to.
    assert body.index('id="chartPillars"') < body.index('id="chartLuck"')
    assert body.index('id="chartLuck"') < body.index('id="chartNote"')


def test_the_script_draws_the_gods_in_the_cards_and_the_cycles_below(client):
    script = client.get("/static/landing.js").text
    assert "ten_gods" in script and "stem_god" in script and "god-hz" in script
    assert "renderLuck" in script and "luck_pillars" in script
    assert "luck-cell" in script and "now" in script
    assert "chartLuck" in script


def test_the_styles_hold_the_mark_and_the_strip(client):
    styles = client.get("/static/styles.css").text
    for rule in (".pillar-card .god", ".luck-block", ".luck-head", ".luck-title",
                 ".luck-row", ".luck-cell", ".luck-cell.now", ".luck-now"):
        assert rule in styles, rule
    # Eight cycles in two rows of four on a phone: no sideways overflow.
    assert "repeat(4, 1fr)" in styles
