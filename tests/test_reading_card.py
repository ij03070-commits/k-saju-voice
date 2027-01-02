"""The reader card the free instant chart opens on — the short, popular reading.

The owner's note (2026-12-22 15:58): "인기있는 해설로" — the verdict first about the
person, the concrete 2027 month with a do and a don't, and one line short enough
to screenshot. The card is built by ``reading_card.build_reading`` from the same
chart arithmetic as the rest of the free page: no model call, no cost, and the
month's calendar dates stay sealed for the five minutes.
"""

from __future__ import annotations

import re

import pytest

import reading_card
import saju

MINA = {"calendar": "solar", "year": 1990, "month": 5, "day": 5, "leap": False,
        "time_known": True, "hour": 14, "minute": 30, "gender": "female",
        "tz_offset": 9, "concern": "new_year", "name": "Mina"}
NO_TIME = dict(MINA, time_known=False, hour=None, minute=None)
OWNER = {"calendar": "solar", "year": 1973, "month": 3, "day": 15, "leap": False,
         "time_known": True, "hour": 7, "minute": 30, "gender": "male",
         "tz_offset": 9, "concern": "general"}

ISO_DATE = re.compile(r"20\d{2}-\d{2}-\d{2}")
FEAR_WORDS = ("disaster", "accident", "death", "illness", "bad luck", "danger",
              "guarantee", "will bring", "curse", "100%")

SAMPLE_KEYS = {"eyebrow", "archetype", "archetype_tag", "badge", "verdict", "hits",
               "one_liner", "one_liner_label", "year", "moves", "moves_label",
               "moves_note"}


def chart_of(payload):
    return saju.build_chart(saju.BirthInput.from_dict(payload))


def all_text(reading: dict) -> str:
    parts = [reading.get("eyebrow"), reading.get("archetype"), reading.get("archetype_tag"),
             reading.get("verdict"), reading.get("one_liner")]
    parts += [f"{hit['label']} {hit['text']}" for hit in reading.get("hits") or []]
    parts += [reading["year"].get("label"), reading["year"].get("take")]
    for move in reading.get("moves") or []:
        parts += [move.get("tag"), move.get("when"), move.get("do"), move.get("dont"),
                  move.get("brings")]
    return " ".join(str(part) for part in parts if part)


# ---------------------------------------------------------------------------
# The engine: what the card says
# ---------------------------------------------------------------------------

def test_the_free_chart_reply_carries_the_free_reveal(client):
    """The 12-29 free cut: the free chart reply carries the core line (Day
    Master + strongest / missing element) and one decisive 2027 month — not the
    three hits, the screenshot line, the year take or the two moves."""
    data = client.post("/api/chart-preview", json={"birth": MINA}).json()
    reveal = data["reading"]
    chart = data["chart"]
    master = chart["day_master"]
    for key in ("eyebrow", "archetype", "archetype_tag", "badge", "core_line",
                "element_line", "strongest", "elements", "month"):
        assert key in reveal, key
    # Everything the older full card gave away is no longer in the free reply.
    for gone in ("hits", "one_liner", "one_liner_label", "year", "moves",
                 "moves_label", "moves_note", "verdict"):
        assert gone not in reveal, gone
    assert reveal["archetype"].isupper()
    assert reveal["badge"].startswith(master["hanja"])
    assert reveal["core_line"] == reading_card.VERDICT[master["stem"]]
    # Day Master + the strongest and the missing element, in one line.
    strong = reveal["strongest"]
    assert strong["name"] == chart["dominant_element"]
    assert str(strong["percent"]) in reveal["element_line"]
    assert strong["name"] in reveal["element_line"]
    if chart["missing_elements"]:
        missing = reveal["missing"]
        assert missing["name"] == chart["missing_elements"][0]
        assert "Missing" in reveal["element_line"] and missing["name"] in reveal["element_line"]
        assert missing["count"] == 0
    else:
        assert reveal["missing"] is None
        assert "Thinnest" in reveal["element_line"]
    # The one 2027 month: a label and a one-line why, no calendar date.
    month = reveal["month"]
    assert month["label"] and month["line"]
    assert "2027" in month["label"]
    assert not ISO_DATE.search(month["label"] + " " + month["line"])
    # The five-element band and the seal are the chart's own arithmetic.
    assert reveal["seal"] == master["hanja"]
    assert reveal["element"] == master["element"]
    assert [row["name"] for row in reveal["elements"]] == list(saju.ELEMENTS)
    assert sum(row["count"] for row in reveal["elements"]) == reveal["characters"]


def test_the_engineering_full_card_is_still_built_from_the_same_chart(client):
    data = client.post("/api/chart-preview", json={"birth": MINA}).json()
    full = reading_card.build_reading(data["chart"])
    assert SAMPLE_KEYS <= set(full)
    assert full["archetype"] == data["reading"]["archetype"]
    assert full["badge"] == data["reading"]["badge"]
    assert [hit["label"] for hit in full["hits"]] == [
        "How you think", "How you love", "Your blind spot"]
    assert len(full["hits"]) == 3
    assert full["one_liner"].endswith(".")
    assert "2027" in full["year"]["label"] and full["year"]["take"]
    assert [move["tone"] for move in full["moves"]][0] == "pace"
    for move in full["moves"]:
        assert move["tag"] in ("Pace", "Move")
        assert "2027" in move["when"] and "month" in move["when"]
        assert move["do"] and move["dont"]


def test_every_day_stem_gets_its_own_archetype_verdict_and_line():
    seen = {"archetype": set(), "verdict": set(), "one_liner": set(), "think": set()}
    for stem in saju.STEMS:
        chart = {"pillars": {"day": {"stem": stem, "branch": "子", "hanja": stem + "子"}},
                 "day_master": {"stem": stem, "hanja": stem, "roman": "X",
                                "korean": "x", "element": saju.STEM_ELEMENT[stem],
                                "yin_yang": "Yin"},
                 "elements": {"Wood": 1, "Fire": 1, "Earth": 1, "Metal": 2, "Water": 0},
                 "element_percent": {"Wood": 16.7, "Fire": 16.7, "Earth": 16.7,
                                     "Metal": 33.3, "Water": 0.0},
                 "dominant_element": "Metal", "weakest_element": "Water",
                 "missing_elements": ["Water"], "season": "Winter"}
        reading = reading_card.build_reading(chart)
        seen["archetype"].add(reading["archetype"])
        seen["verdict"].add(reading["verdict"])
        seen["one_liner"].add(reading["one_liner"])
        seen["think"].add(reading["hits"][0]["text"])
    for key, values in seen.items():
        assert len(values) == 10, key


def test_every_day_branch_gets_its_own_love_line():
    lines = set()
    for branch in saju.BRANCHES:
        heart = reading_card.LOVE[branch]
        assert len(heart) > 30
        lines.add(heart)
    assert len(lines) == 12


def test_the_blind_spot_is_about_the_element_the_chart_lacks(client):
    data = client.post("/api/chart-preview", json={"birth": MINA}).json()
    chart = data["chart"]
    full = reading_card.build_reading(chart)
    blind = full["hits"][2]["text"]
    # The verdict's twist names the missing element; the blind spot answers the
    # thinnest of the rest, so one card never says the same thing twice.
    assert blind in reading_card.BLIND.values()
    assert blind == reading_card.BLIND[full["thin_element"]]
    if chart["missing_elements"]:
        assert full["thin_element"] != chart["missing_elements"][0]
        # The free reveal names the missing element itself, never the blind spot.
        assert data["reading"]["missing"]["name"] == chart["missing_elements"][0]
    # The verdict's twist is the chart's own figure — the count it was read from.
    assert any(word in full["verdict"] for word in ("0 of your", "fills", "chart"))


def test_the_moves_name_the_months_the_engine_found_and_seal_their_dates(client):
    data = client.post("/api/chart-preview", json={"birth": MINA}).json()
    chart = data["chart"]
    notes = saju.pattern_notes(chart, 2027)
    full = reading_card.build_reading(chart)
    moves = {move["tone"]: move for move in full["moves"]}
    if notes["pacing"]:
        assert notes["pacing"]["animal"] in moves["pace"]["when"]
    if notes["opening"]:
        assert notes["opening"]["animal"] in moves["go"]["when"]
    for move in full["moves"]:
        assert not ISO_DATE.search(move["when"] + " " + move["do"] + " " + move["dont"])
        assert "\u2192" not in move["when"]


def test_no_reading_line_sells_fear_or_carries_a_date(client):
    for payload in (MINA, NO_TIME, OWNER):
        data = client.post("/api/chart-preview", json={"birth": payload}).json()
        reveal = data["reading"]
        text = " ".join(str(reveal.get(k) or "") for k in ("archetype", "archetype_tag",
                                                           "core_line", "element_line"))
        text += " " + " ".join(str((reveal.get("month") or {}).get(k) or "")
                               for k in ("label", "line"))
        assert not ISO_DATE.search(text), payload
        for word in FEAR_WORDS:
            assert word not in text.lower(), (payload, word)
        full = reading_card.build_reading(data["chart"])
        engine_text = all_text(full)
        assert not ISO_DATE.search(engine_text), payload
        for word in FEAR_WORDS:
            assert word not in engine_text.lower(), (payload, word)


def test_the_same_chart_gets_the_same_reading_twice(client):
    first = client.post("/api/chart-preview", json={"birth": MINA}).json()["reading"]
    second = client.post("/api/chart-preview", json={"birth": MINA}).json()["reading"]
    assert first == second


def test_a_chart_without_a_birth_time_still_gets_the_reveal(client):
    data = client.post("/api/chart-preview", json={"birth": NO_TIME}).json()
    reveal = data["reading"]
    assert reveal["core_line"] and reveal["element_line"]
    assert reveal["month"] and reveal["month"]["label"]
    full = reading_card.build_reading(data["chart"])
    assert full["verdict"] and full["one_liner"] and len(full["hits"]) == 3 and full["moves"]


def test_the_samples_reading_is_the_same_shared_arithmetic(client):
    """``sample`` only skips the funnel count — the reveal is the same chart's;
    the sample also keeps the seals and the four-section plan as its shop window."""
    sample = client.post("/api/chart-preview",
                         json={"sample": True, "birth": MINA}).json()
    own = client.post("/api/chart-preview", json={"birth": MINA}).json()
    assert sample["reading"] == own["reading"]
    assert sample["teaser"] and sample["teaser"]["sections"]
    assert [h["key"] for h in sample["lock_hooks"]] == ["watch", "breakthrough", "charm"]


def test_the_landing_page_carries_the_free_reveal_markup(client):
    body = client.get("/").text
    assert 'id="chartReading"' in body
    for node in ("crEyebrow", "crBadge", "crArchetype", "crVerdict", "crElLine",
                 "crElbar", "crMonth", "crMonthLabel", "crMonthLine", "crLocked",
                 "crFreeChat", "crUnlock", "crBridge"):
        assert f'id="{node}"' in body, node
    # The older card's public blocks are gone from the free page.
    for gone in ("crHits", "crLine", "crTools", "crYear", "crMoves"):
        assert f'id="{gone}"' not in body, gone
    # The card sits at the top of the result, before the four pillars.
    assert body.index('id="chartResult"') < body.index('id="chartReading"') < body.index(
        'id="chartPillars"')


def test_the_page_draws_the_card_from_the_reply_and_hides_it_for_a_sample(client):
    script = client.get("/static/landing.js").text
    assert "drawReading" in script and "data.reading" in script
    assert "readingBox.hidden = true" in script
    # A sample chart or a pair never gets the solo reveal.
    assert "const solo = !sample && !(data.compatibility && data.partner_chart)" in script
    assert "if (solo && data.reading && (data.reading.core_line || data.reading.verdict))" in script
    assert 'set("#crVerdict", reading.core_line || reading.verdict || "")' in script
    assert 'set("#crElLine", reading.element_line || "")' in script
    styles = client.get("/static/styles.css").text
    for rule in (".chart-reading", ".cr-verdict", ".cr-elline", ".cr-month",
                 ".cr-locked", ".cr-lock-row", ".cr-lock-blur", ".cr-monthstrip"):
        assert rule in styles, rule


@pytest.mark.parametrize("payload", [MINA, OWNER])
def test_the_reading_speaks_in_second_person_about_them(payload):
    reading = reading_card.build_reading(chart_of(payload))
    assert reading["verdict"].count("you") + reading["verdict"].count("You") >= 1
    assert "Your " in reading["one_liner"] or "you" in reading["one_liner"]


# ---------------------------------------------------------------------------
# The prompts: the same three habits in the paid room, the free chat, the report
# ---------------------------------------------------------------------------

def test_the_popular_reading_habits_reach_every_prompt_that_writes_a_reading():
    import prompts

    chart = chart_of(MINA)
    # The paid five minutes: the one-line version, just above the closing note.
    paid = prompts.build_master_instructions(chart)
    assert prompts.POPULAR_LINE in paid
    assert "scene before trait" in prompts.POPULAR_LINE.lower()
    assert "a month gets a verb" in prompts.POPULAR_LINE.lower()
    assert paid.index(prompts.POPULAR_LINE) < paid.index("# THIS IS THE LONG READING")
    # The free 60-second chat: the full note, inside its word-count ceiling.
    demo = prompts.build_demo_chat_instructions(chart, question="why does my love life stall?")
    assert prompts.POPULAR_READING_NOTE in demo
    assert "Scene before trait" in demo and "A month gets a verb" in demo
    assert "WORTH A SCREENSHOT" in demo.upper()
    # The written report: its short half-line, inside the 29,400-char ceiling
    # (22,600 before the 2027-01-02 P2·P3 rules: No-Vague pinpoint, four scan blocks
    # in ten languages, the 3,200–4,300-word schema and follow-up questions, ~4,400;
    # then the 도사급 9점 마감 per-call word budgets, section-8 labels, quarantined
    # example line and year-is-not-a-decade line, ~2,200 more).
    report = prompts.build_report_system()
    assert prompts.POPULAR_REPORT_NOTE in report
    assert "month with a verb" in report
    assert len(report) <= 29400  # 2027-01-02: 도사급 9점 마감 rules (measured 29,015)


def test_the_popular_note_never_breaks_the_deep_rooms_own_rule():
    """The deep room's 촌철살인-once rule stays its own: the short line is not a second formula."""
    import prompts

    chart = chart_of(MINA)
    deep = prompts.build_master_instructions(chart, question="will I get the job?")
    assert "Once, never twice" not in deep
    assert "At most once in the whole reading" in deep


# ---------------------------------------------------------------------------
# The printed leaf: element accent, seal, five-element band, share tools, bridge
# ---------------------------------------------------------------------------

def test_the_reading_card_carries_the_charts_element_seal_and_five_elements(client):
    """The card's finish is the chart's own arithmetic: Day Master's element, its
    one-character seal, and the five-element counts the chart below already shows."""
    data = client.post("/api/chart-preview", json={"birth": MINA}).json()
    chart, reading = data["chart"], data["reading"]
    master = chart["day_master"]
    assert reading["element"] == master["element"]
    assert reading["element"] in ("Wood", "Fire", "Earth", "Metal", "Water")
    assert reading["seal"] == master["hanja"] and len(reading["seal"]) == 1
    assert [row["name"] for row in reading["elements"]] == list(saju.ELEMENTS)
    for row in reading["elements"]:
        assert row["hanja"] == saju.ELEMENT_HANJA[row["name"]]
        assert row["count"] == chart["elements"][row["name"]]
        assert row["percent"] == pytest.approx(chart["element_percent"][row["name"]])
    assert sum(row["count"] for row in reading["elements"]) == reading["characters"]


def test_every_element_has_a_seal_and_a_band_field(client):
    for payload in (MINA, NO_TIME, OWNER):
        reading = client.post("/api/chart-preview", json={"birth": payload}).json()["reading"]
        assert reading["seal"] and reading["element"]
        assert len(reading["elements"]) == 5
        assert sum(row["count"] for row in reading["elements"]) == reading["characters"]


def test_the_reader_card_markup_is_a_printed_leaf_with_locked_rows_and_bridge(client):
    body = client.get("/").text
    for node in ("crSeal", "crElbar", "crFreeChat", "crUnlock", "crBridge",
                 "crMonth", "crLocked"):
        assert f'id="{node}"' in body, node
    # the leaf itself: corner marks and the seal
    for cls in ("cr-corner-tl", "cr-corner-tr", "cr-corner-bl", "cr-corner-br"):
        assert cls in body, cls
    card = body[body.index('id="chartReading"'):body.index('id="sampleBanner"')]
    # the bridge is under the locked rows: free chat first, the $4.99 set second
    assert card.index('id="crLocked"') < card.index('id="crFreeChat"') < card.index('id="crUnlock"')
    assert "Ask about your 2027 turning point — 60s free" in card
    assert "7-day money-back guarantee" in card
    assert 'id="crUnlock"' in card and 'href="#pricing"' in card
    assert "{{ price }}" not in card
    # a crawler must find no free-room address in the card: landing.js builds it
    assert 'href="/demo' not in card and "data-demo-door" not in card
    # and no fabricated anchor came along with the new copy
    assert "price-was" not in card and "Launch Special" not in card


def test_the_bridge_buy_button_is_the_tracked_checkout_when_one_is_configured(client, app_module, monkeypatch):
    monkeypatch.setattr(app_module, "GUMROAD_CHECKOUT_URL",
                        "https://kfortune.gumroad.com/l/ksaju")
    monkeypatch.setattr(app_module, "PAYMENT_PROVIDER", "gumroad")
    body = client.get("/").text
    card = body[body.index('id="chartReading"'):body.index('id="sampleBanner"')]
    assert 'id="crUnlock" href="https://kfortune.gumroad.com/l/ksaju' in card
    assert 'data-track="checkout"' in card
    assert "7-day money-back guarantee" in card
    assert "— $4.99" in card


def test_the_reader_card_tools_and_bridge_are_wired_in_script_and_style(client):
    script = client.get("/static/landing.js").text
    for token in ("drawElementBalance", "revealReading", "ELEMENT_META", "HIT_ICONS",
                  "readingShareText", "copyToClipboard", "shareReading",
                  "paintReadingCard", "buildReadingCard", "drawReadingCard", "saveReadingCard",
                  "setupReadingTools", "freeChatHref(lastBirth, lastPartner)", "countFreeChat()"):
        assert token in script, token
    # the birth details that drew the chart travel to the free room
    assert "lastBirth = birth;" in script and "lastPartner = partner || null;" in script
    # one accent + one hanja per element, and the card reads the element off the data attribute
    for element in saju.ELEMENTS:
        assert f"    {element}: {{ hanja:" in script, element
    assert "box.dataset.element" in script
    # the share card is drawn here in canvas — nothing fetched from an image host
    assert 'document.createElement("canvas")' in script and "toBlob" in script
    assert 'link.download = filename' in script
    # the Copy button acknowledges, then settles back
    assert '"Copied!"' in script
    # the Web Share sheet is used where the browser has one
    assert "navigator.share" in script

    styles = client.get("/static/styles.css").text
    for rule in ('.chart-reading[data-element="wood"]', '.chart-reading[data-element="fire"]',
                 '.chart-reading[data-element="earth"]', '.chart-reading[data-element="metal"]',
                 '.chart-reading[data-element="water"]', ".cr-seal", ".cr-elbar", ".cr-hit-ic",
                 ".cr-tools", ".cr-fmt-btn", ".cr-bridge-chat", ".cr-bridge-buy",
                 "@keyframes cr-rise", "prefers-reduced-motion"):
        assert rule in styles, rule
    # the five element inks the brief named: teal, cinnabar, ochre, steel, ink-blue
    for color in ("#2b6653", "#9c2f20", "#7f5c22", "#555c64", "#2c4a6b"):
        assert color in styles, color
    # the gold $4.99 label stays centred on a phone, where the flex item spans the button
    main_rule = styles[styles.index(".cr-bridge-buy-main {"):styles.index(".cr-bridge-buy-main {") + 400]
    assert "text-align: center" in main_rule
    # touch targets on the new controls stay at the 44px floor
    assert ".cr-tool {" in styles and "min-height: 44px" in styles
    assert "min-height: 44px" in styles[styles.index(".cr-fmt-btn {"):styles.index(".cr-fmt-btn {") + 400]
