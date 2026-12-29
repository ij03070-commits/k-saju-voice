"""The seals on the free chart: what it already knows and will not name yet.

A visitor who has just seen their own four pillars is one card away from paying —
if the card is something only their chart could have said, and if the one thing
they now want (the month) is not on the page. Every line here is calculated by
``saju.py``; none of it costs a model call, and none of it is invented for the
effect.
"""

from __future__ import annotations

import json
import re
from datetime import date, timedelta

MINA = {
    "calendar": "solar", "year": 1990, "month": 5, "day": 5, "leap": False,
    "time_known": True, "hour": 14, "minute": 30, "gender": "female",
    "tz_offset": 9, "concern": "new_year", "name": "Mina",
}
PARTNER = {"calendar": "solar", "year": 1992, "month": 11, "day": 3, "time_known": False,
           "gender": "male", "tz_offset": 9, "concern": "new_year"}

# The house rule the site states in public: no fear, no promise.
FEAR_WORDS = ("disaster", "accident", "death", "illness", "bad luck", "danger",
              "guarantee", "will bring", "curse", "100%")


def card_text(card: dict) -> str:
    return " ".join(str(card.get(key) or "") for key in ("title", "badge", "body", "note"))


def chart_of(payload: dict):
    import saju
    return saju.build_chart(saju.BirthInput.from_dict(payload))


# ---------------------------------------------------------------------------
# A one-person chart: three seals
# ---------------------------------------------------------------------------

def test_a_free_chart_ends_on_three_seals(client):
    data = client.post("/api/chart-preview", json={"sample": True, "birth": MINA}).json()
    hooks = data["lock_hooks"]
    assert [hook["key"] for hook in hooks] == ["watch", "breakthrough", "charm"]
    for hook in hooks:
        assert hook["title"] and hook["body"] and hook["note"]
        assert hook["badge"]                      # the sealed month is promised
        assert hook["badge"] == "████ 2027"


def test_the_watch_card_names_the_month_the_engine_calculated(client):
    """The card is checkable: the month it names is the one that clashes."""
    import saju

    data = client.post("/api/chart-preview", json={"sample": True, "birth": MINA}).json()
    chart = data["chart"]
    watch = next(hook for hook in data["lock_hooks"] if hook["key"] == "watch")
    day_branch = chart["pillars"]["day"]["branch"]
    clash_branch = saju.BRANCH_CLASH[day_branch]

    months = saju.sewoon_months(2027, chart)
    assert clash_branch in {month["branch"] for month in months}
    assert day_branch in watch["body"] and clash_branch in watch["body"]
    assert "clash" in watch["body"]


def test_the_breakthrough_card_names_the_element_the_chart_is_thin_in(client):
    data = client.post("/api/chart-preview", json={"sample": True, "birth": MINA}).json()
    chart = data["chart"]
    thin = (chart["missing_elements"] or [chart["weakest_element"]])[0]
    card = next(hook for hook in data["lock_hooks"] if hook["key"] == "breakthrough")
    assert thin in card["body"]
    assert f"of {sum(chart['elements'].values())} characters" in card["body"]


def test_the_charm_card_matches_the_day_master_the_page_already_shows(client):
    data = client.post("/api/chart-preview", json={"sample": True, "birth": MINA}).json()
    master = data["chart"]["day_master"]
    card = next(hook for hook in data["lock_hooks"] if hook["key"] == "charm")
    assert master["element"] in card["body"]
    assert master["hanja"] in card["body"] and master["roman"] in card["body"]
    assert "부적" in card["title"] or "Talisman" in card["title"]


def test_no_seal_carries_a_date_or_a_month_window(client):
    """What is sold is the calendar: the dates must not travel to the free page."""
    data = client.post("/api/chart-preview", json={"birth": MINA}).json()
    for hook in data["lock_hooks"]:
        assert not re.search(r"\d{4}-\d{2}-\d{2}", card_text(hook)), hook["key"]
        assert "→" not in card_text(hook), hook["key"]


def test_no_seal_sells_fear_or_a_promise(client):
    for payload in (MINA, dict(MINA, time_known=False),
                    dict(MINA, year=1973, month=2, day=14, hour=3, minute=50)):
        data = client.post("/api/chart-preview", json={"birth": payload}).json()
        for hook in data["lock_hooks"]:
            text = card_text(hook).lower()
            for word in FEAR_WORDS:
                assert word not in text, (hook["key"], word)


def test_every_day_branch_finds_its_own_month(client):
    """Twelve charts in a row, twelve day branches: no card is ever empty."""
    import saju

    seen = set()
    for offset in range(12):
        born = date(1990, 1, 1) + timedelta(days=offset)
        payload = dict(MINA, year=born.year, month=born.month, day=born.day)
        data = client.post("/api/chart-preview", json={"sample": True, "birth": payload}).json()
        day_branch = data["chart"]["pillars"]["day"]["branch"]
        seen.add(day_branch)
        watch = next(hook for hook in data["lock_hooks"] if hook["key"] == "watch")
        assert day_branch in watch["body"]
        assert saju.BRANCH_CLASH[day_branch] in watch["body"]
    assert len(seen) == 12


def test_the_free_cut_no_longer_sends_the_solo_lock_hooks(client):
    """12-29: the visitor's own free reply carries no solo watch/window/charm
    hooks — the reveal names one month only; the sample keeps the seals."""
    data = client.post("/api/chart-preview", json={"birth": MINA}).json()
    assert data["lock_hooks"] == []
    assert data.get("teaser") is None
    month = data["reading"]["month"]
    assert month["label"] and month["line"]
    # only one month is named in the free reply (the one decisive month)
    assert "Watch-Out" not in json.dumps(data, ensure_ascii=False)


def test_the_same_chart_gets_the_same_seals_twice(client):
    first = client.post("/api/chart-preview", json={"birth": MINA}).json()["lock_hooks"]
    second = client.post("/api/chart-preview", json={"birth": MINA}).json()["lock_hooks"]
    assert first == second


# ---------------------------------------------------------------------------
# A pair: one seal, and both charts in it
# ---------------------------------------------------------------------------

def test_a_pair_gets_no_seal_and_its_own_reveal(client):
    """The 12-29 evening free cut for two: the pair seal no longer travels (it
    named both Day branches and promised the two windows). The pair's free
    reply carries its own reveal instead — the core line (the two Day Masters
    and how they meet) and ONE decisive 2027 month."""
    data = client.post("/api/chart-preview", json={"birth": MINA, "partner": PARTNER}).json()
    assert data["lock_hooks"] == []
    pair = data["pair_reading"]
    assert pair["core_line"] == data["compatibility"]["day_line"]
    assert pair["archetype"] and pair["badge"] and pair["eyebrow"]
    month = pair["month"]
    assert month["label"] and month["line"]
    assert not re.search(r"\d{4}-\d{2}-\d{2}", month["label"] + " " + month["line"])
    # The second window, the facts and the one-line insight do not travel.
    assert "one_line" not in data["compatibility"]
    assert "facts" not in data["compatibility"]
    assert "line" not in data["compatibility"]


def test_the_pair_month_is_the_engine_window_and_never_a_date(client):
    """Both windows, one window or none: the free month follows the calculation."""
    import saju

    data = client.post("/api/chart-preview", json={"birth": MINA, "partner": PARTNER}).json()
    compat = data["compatibility"]
    best, hardest = compat["months"]["best"], compat["months"]["hardest"]
    month = data["pair_reading"]["month"]
    window = best or hardest
    if window:
        assert month["animal"] == window["animal"]
        assert month["hanja"] in month["label"]
        assert month["kind"] == ("opening" if best else "pacing")
        if best:
            assert "opens a door for both" in month["line"]
        else:
            assert "asks the most of both" in month["line"]
    else:
        assert month["kind"] == "" and "side by side" in month["label"]
    # The months are still in the payload for the paid screens; the reveal never dates them.
    assert saju.compatible_months(data["chart"], data["partner_chart"])["year"] == 2027


# ---------------------------------------------------------------------------
# The page: the seals sit above the door, the value sits under it
# ---------------------------------------------------------------------------

def test_the_landing_page_carries_the_seal_block_and_the_three_value_lines(client):
    body = client.get("/").text
    assert 'id="chartLocks"' in body
    assert body.index('id="chartLocks"') < body.index('id="chartTalisman"')
    assert 'id="chartValue"' in body
    assert "the whole set opens at once" in body
    assert "month by month" in body                       # ② the written year
    assert "lock-screen charm" in body                    # ③ the charm
    # The value box sits under the button it explains.
    assert body.index('id="chartValue"') > body.index("Sit with me for five minutes")


def test_the_free_chart_offers_one_typed_question_not_a_free_minute(client):
    body = client.get("/").text
    for banned in ("1-minute free", "one free minute", "free 1-minute", "1 minute free",
                   "Start my free minute"):
        assert banned not in body, banned
    # The quieter second door: a typed question, no microphone, under the gold set.
    assert "Start My 60-Second Free Chat (Text · No Mic)" in body
    assert 'id="chartChatCta" href="#chart" data-demo-door' in body
    assert 'data-track="demo-chat"' in body


def test_the_page_draws_the_seals_from_the_api_and_styles_them(client):
    script = client.get("/static/landing.js").text
    assert "lock_hooks" in script and "lock-card" in script
    assert "lock-badge" in script and "lock-note" in script
    # A drawn padlock: the card keeps its meaning on a system with no emoji font.
    assert "svg" in script and "stroke-linejoin" in script

    styles = client.get("/static/styles.css").text
    for rule in (".chart-locks", ".lock-card", ".lock-badge", ".lock-note",
                 ".chart-value", ".chart-value-list"):
        assert rule in styles, rule


def test_the_couple_line_hands_over_neither_month_nor_date(client):
    """The pair card names no month either: what it holds is one lock, not a list.
    The seal it carries keeps the same promise — what, never when."""
    script = client.get("/static/landing.js").text
    assert "Opens a door for both:" not in script
    assert "both months sealed below" not in script
    assert "compatMonths" not in script
    # The pair's seal is drawn inside the couple card, once, not in the row below.
    assert 'hook.key !== "pair"' in script


# ---------------------------------------------------------------------------
# One more thing: the months are named, both dates are sealed
# ---------------------------------------------------------------------------

ISO_DATE = re.compile(r"20\d{2}-\d{2}-\d{2}")


def test_the_one_more_thing_card_keeps_both_2027_dates_sealed(client):
    data = client.post("/api/chart-preview", json={"birth": MINA}).json()
    curiosity = data["chart"]["plain"]["curiosity"]
    assert curiosity["question"] == "Why does the same pattern keep showing up?"
    assert curiosity["line"] and "2027" in curiosity["line"]
    assert not ISO_DATE.search(curiosity["line"])
    assert not ISO_DATE.search(curiosity["repeat"])
    assert curiosity["sealed"] is True
    assert curiosity["badge"] == "████ 2027"
    assert "five-minute reading" in curiosity["sealed_line"]
    for key in ("pacing", "opening"):
        month = curiosity[key]
        assert month and month["animal"] and month["hanja"]
        assert "starts" not in month and "ends" not in month


def test_the_sealed_card_still_names_the_months_the_engine_found(client):
    import saju

    data = client.post("/api/chart-preview", json={"birth": MINA}).json()
    curiosity = data["chart"]["plain"]["curiosity"]
    months = {month["starts"]: month for month in saju.sewoon_months(2027, data["chart"])}
    named = [curiosity["pacing"], curiosity["opening"]]
    assert any(month for month in named)
    animals = {month["animal"] for month in months.values()}
    for month in named:
        if month:
            assert month["animal"] in animals
            assert month["animal"] in curiosity["line"] or "sealed" in curiosity["line"]


def test_no_2027_calendar_date_reaches_the_free_chart_at_all(client):
    """The calendar is what is sold: not one 2027 or 2028 date in the free response."""
    payloads = (MINA, dict(MINA, time_known=False),
                dict(MINA, year=1973, month=2, day=14, hour=3, minute=50),
                {"birth": MINA, "partner": PARTNER})
    for payload in payloads:
        blob = client.post("/api/chart-preview", json=payload).text
        assert not ISO_DATE.search(blob.replace("1990-05-05", "").replace("1992-11-03", "")
                                   .replace("1973-02-14", "")), payload


def test_the_free_hook_line_carries_no_date_either(client):
    data = client.post("/api/chart-preview", json={"birth": MINA}).json()
    assert not ISO_DATE.search(" ".join(data["hook"]))


def test_the_page_draws_the_seal_under_the_one_more_thing_line(client):
    body = client.get("/").text
    assert 'id="curiosityLock"' in body
    assert body.index('id="curiosityLine"') < body.index('id="curiosityLock"')

    script = client.get("/static/landing.js").text
    assert "renderCuriosityLock" in script and "sealed_line" in script
    assert "lock-badge" in script                 # the same mark the seal cards use

    styles = client.get("/static/styles.css").text
    assert ".curiosity-lock" in styles
    assert ".curiosity-lock .lock-badge" in styles
