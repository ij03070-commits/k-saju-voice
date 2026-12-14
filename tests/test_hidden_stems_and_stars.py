"""The older layers a BaZi reader checks first, open on the free chart.

The hidden stems inside each branch (藏干), the chart's own combinations and
clashes (合·沖·刑), and the symbolic stars (神煞) are table arithmetic on the
pillars the free chart already draws. None of it touches the 2027 calendar, so
the seal on the dates stays where it was. The landing page's sample chart is
also pinned here: one chart drawn on load, never counted as a visitor's.
"""

from __future__ import annotations

import json
import re
import sqlite3

MINA = {
    "calendar": "solar", "year": 1990, "month": 5, "day": 5, "leap": False,
    "time_known": True, "hour": 14, "minute": 30, "gender": "female",
    "tz_offset": 9, "concern": "new_year", "name": "Mina",
}
ISO_DATE = re.compile(r"20\d{2}-\d{2}-\d{2}")


def fake_chart(pillars: dict[str, tuple[str, str]], day_stem: str) -> dict:
    """A chart shaped like build_chart's output, for the pure table functions."""
    return {
        "day_master": {"stem": day_stem},
        "pillars": {
            key: {"stem": stem, "branch": branch}
            for key, (stem, branch) in pillars.items()
        },
    }


def chart_of(payload: dict):
    import saju
    return saju.build_chart(saju.BirthInput.from_dict(payload))


# ---------------------------------------------------------------------------
# 지장간: every branch carries its main, middle and residual stem
# ---------------------------------------------------------------------------

def test_every_branch_lists_its_hidden_stems_main_first():
    import saju

    chart = chart_of(MINA)
    table = saju.hidden_stem_table(chart)
    assert set(table) == {"year", "month", "day", "hour"}
    for key, rows in table.items():
        branch = chart["pillars"][key]["branch"]
        expected = saju.HIDDEN_STEMS[branch]
        assert [row["stem"] for row in rows] == list(expected), key
        assert rows[0]["role"] == "main"
        for index, row in enumerate(rows):
            assert row["role"] == saju.HIDDEN_STEM_ROLES[index][0]
            assert row["role_korean"] == saju.HIDDEN_STEM_ROLES[index][1]
            assert row["hanja"] == row["stem"]
            assert row["element"] == saju.STEM_ELEMENT[row["stem"]]
            english, korean = saju.ten_god(chart["day_master"]["stem"], row["stem"])
            assert row["god"]["english"] == english
            assert row["god"]["korean"] == korean
            assert row["god"]["hanja"] == saju.TEN_GOD_HANJA[korean]


def test_a_single_stem_branch_has_exactly_one_row():
    import saju

    table = saju.hidden_stem_table(fake_chart(
        {"year": ("甲", "子"), "month": ("丙", "卯"), "day": ("戊", "酉")}, "戊"))
    for rows in table.values():
        assert len(rows) == 1
        assert rows[0]["role"] == "main"


# ---------------------------------------------------------------------------
# 합충: the chart's own pairs, named by pillar
# ---------------------------------------------------------------------------

def test_stem_combinations_and_branch_relations_are_found_pair_by_pair():
    import saju

    chart = fake_chart({
        "year": ("甲", "子"), "month": ("己", "丑"),
        "day": ("庚", "午"), "hour": ("乙", "酉"),
    }, "庚")
    found = saju.natal_interactions(chart)
    kinds = {item["kind"] for item in found["items"]}

    assert "stem-combine" in kinds          # 甲 + 己 → Earth
    assert "branch-combine" in kinds        # 子 + 丑 (六合)
    assert "branch-clash" in kinds          # 子 + 午 (沖)
    assert "branch-harm" in kinds           # 丑 + 午 (害)
    assert "half-trine" in kinds            # 酉 + 丑, waiting for 巳
    earth = [item for item in found["items"] if item["kind"] == "stem-combine"][0]
    assert earth["element"] == "Earth"
    assert earth["pillars"] == ["year", "month"]
    assert "天干合" in earth["text"]


def test_a_complete_trine_is_one_frame_not_three_pairs():
    import saju

    chart = fake_chart({
        "year": ("甲", "申"), "month": ("丙", "子"),
        "day": ("戊", "辰"), "hour": ("庚", "午"),
    }, "戊")
    found = saju.natal_interactions(chart)
    trines = [item for item in found["items"] if item["kind"] == "trine"]
    assert len(trines) == 1
    assert trines[0]["element"] == "Water"
    assert set(trines[0]["pillars"]) == {"year", "month", "day"}
    assert "三合" in trines[0]["text"]


def test_a_chart_with_no_relation_says_so_with_an_empty_list():
    import saju

    chart = fake_chart({
        "year": ("甲", "子"), "month": ("丙", "寅"), "day": ("戊", "酉"),
    }, "戊")
    found = saju.natal_interactions(chart)
    assert found["items"] == []
    assert found["lines"] == []
    assert found["count"] == 0


# ---------------------------------------------------------------------------
# 신살: 桃花 · 驛馬 · 華蓋 · 空亡
# ---------------------------------------------------------------------------

def test_the_three_stars_land_on_the_pillars_that_carry_them():
    import saju

    chart = fake_chart({
        "year": ("甲", "午"), "month": ("辛", "亥"),
        "day": ("丁", "巳"), "hour": ("癸", "丑"),
    }, "丁")
    found = saju.symbolic_stars(chart)
    by_key = {star["key"]: star for star in found["stars"]}

    assert by_key["peach"]["branch"] == "午"       # 巳 base → 午
    assert by_key["peach"]["pillars"] == ["year"]
    assert by_key["horse"]["branch"] == "亥"       # 巳 base → 亥
    assert by_key["horse"]["pillars"] == ["month"]
    assert by_key["canopy"]["branch"] == "丑"      # 巳 base → 丑
    assert by_key["canopy"]["pillars"] == ["hour"]
    for star in found["stars"]:
        assert star["hanja"] and star["korean"] and star["line"]


def test_void_is_read_from_the_day_and_year_pillars_cycle():
    import saju

    chart = fake_chart({
        "year": ("甲", "子"), "month": ("辛", "亥"),
        "day": ("丁", "巳"), "hour": ("癸", "丑"),
    }, "丁")
    found = saju.symbolic_stars(chart)
    void = found["void"]

    assert void["branches"] == ["子", "丑", "戌", "亥"]   # 丁巳 → 子丑, 甲子 → 戌亥
    assert set(void["pillars"]) == {"year", "month", "hour"}
    assert "空亡" in void["line"]


def test_a_star_with_no_branch_to_land_on_is_not_invented():
    import saju

    chart = fake_chart({
        "year": ("甲", "申"), "month": ("丙", "子"),
        "day": ("戊", "辰"), "hour": ("庚", "辰"),
    }, "戊")
    found = saju.symbolic_stars(chart)
    keys = {star["key"] for star in found["stars"]}
    assert "peach" not in keys        # 申子辰's peach is 酉, absent
    assert "canopy" not in keys or all(star["branch"] == "辰" for star in found["stars"]
                                       if star["key"] == "canopy")


# ---------------------------------------------------------------------------
# The API carries all three, without a 2027 date
# ---------------------------------------------------------------------------

def test_the_free_chart_returns_hidden_stems_interactions_and_stars(client):
    data = client.post("/api/chart-preview", json={"birth": MINA}).json()
    assert set(data["hidden_stems"]) == {"year", "month", "day", "hour"}
    assert "items" in data["interactions"]
    assert "stars" in data["symbolic_stars"] and "void" in data["symbolic_stars"]
    blob = json.dumps(data, ensure_ascii=False).replace("1990-05-05", "")
    assert not ISO_DATE.search(blob)


def test_an_unknown_hour_leaves_the_hour_out_of_every_new_table(client):
    payload = dict(MINA, time_known=False, hour=None, minute=None)
    data = client.post("/api/chart-preview", json={"birth": payload}).json()
    assert "hour" not in data["hidden_stems"]
    assert all("hour" not in item["pillars"] for item in data["interactions"]["items"])
    assert all("hour" not in star["pillars"] for star in data["symbolic_stars"]["stars"])


# ---------------------------------------------------------------------------
# The sample chart: drawn on load, never counted as a visitor's chart
# ---------------------------------------------------------------------------

def events(app_module) -> list[tuple[str, int]]:
    with sqlite3.connect(app_module.store.DB_PATH) as conn:
        return conn.execute(
            "SELECT path, count FROM events WHERE name = 'chart_preview'").fetchall()


def test_a_sample_chart_is_not_counted_and_does_not_spend_the_rate_limit(client, app_module):
    assert client.post("/api/chart-preview",
                       json={"sample": True, "birth": MINA}).status_code == 200
    assert events(app_module) == []

    # The bucket for this address stays empty: 61 sample draws are all served,
    # while a visitor's own 61st chart in the hour would be refused.
    for _ in range(60):
        assert client.post("/api/chart-preview",
                           json={"sample": True, "birth": MINA}).status_code == 200
    assert client.post("/api/chart-preview", json={"birth": MINA}).status_code == 200
    assert events(app_module) == [("/", 1)]


def test_the_landing_page_draws_one_sample_and_says_whose_it_is(client):
    body = client.get("/").text
    assert 'id="sampleBanner"' in body
    assert "Sample chart" in body
    assert "Enter your birth date above to replace it with yours." in body
    assert 'id="chartAstro"' in body
    script = client.get("/static/landing.js").text
    assert "sample: true" in script
    assert "preloadSample" in script
    assert "render(data, { sample: true })" in script
    # The sample is a chart, never a demo minute: the only free door below is the
    # typed question, and nothing is sold as a minute.
    assert body.count('href="/demo') == 1
    assert 'href="/demo?mode=chat"' in body
    assert "1 minute" not in body


def test_the_locked_2027_line_sits_under_the_symbolic_stars(client):
    body = client.get("/").text
    flat = re.sub(r"\s+", " ", body)
    assert "2027 Fire Goat Interactions" in flat
    assert "exact clash &amp; opportunity dates unlocked in the full reading." in flat
    assert flat.index('id="symbolicStars"') < flat.index("2027 Fire Goat Interactions")
    script = client.get("/static/landing.js").text
    assert "hiddenBadge" in script
    assert "renderAstro" in script
