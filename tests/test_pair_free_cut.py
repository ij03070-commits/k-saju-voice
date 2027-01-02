"""The 12-29 evening free cut for two: the couple's free reveal.

The afternoon cut gave the solo card its rule — free shows ONLY the core line
and the one decisive 2027 month, everything else behind the $4.99 door, drawn
as four locked preview rows. The pair card (#chartCompat) had been outside that
cut: it still showed two paragraphs of chemistry and a 1,417px lockbox. This
round brings the couple card to the same shape:

  * free = the pair's core line (the two Day Masters and how they meet) + ONE
    decisive 2027 month (the window both charts share, named, never a date);
  * the one-line insight, the spouse-palace knot, the facts, the harmony figure
    and the pair seal no longer travel in the free reply;
  * the page draws four locked preview rows (both calendars, marriage & reunion
    timing, the knot the two of you keep repeating, the 2027 부적) under the
    same blur as the solo card, then the bridge with ONE checkout guide, the
    $7.99 couple charm row, and their four pillars at the foot of the card.
"""

from __future__ import annotations

import html
import re
from pathlib import Path

import pytest

import reading_card
import saju
import teaser2027

ROOT = Path(__file__).resolve().parents[1]

MINA = {"calendar": "solar", "year": 1990, "month": 5, "day": 5, "leap": False,
        "time_known": True, "hour": 14, "minute": 30, "gender": "female",
        "tz_offset": 9, "concern": "new_year", "name": "Mina"}
JUN = {"calendar": "solar", "year": 1988, "month": 11, "day": 2, "time_known": False,
       "gender": "male", "tz_offset": 9, "concern": "new_year", "name": "Jun"}
ISO_DATE = re.compile(r"20\d{2}-\d{2}-\d{2}")
FORBIDDEN = ("final sale", "no refunds", "was $7.99", "launch special",
             "1분 무료 체험", "1-minute free", "guaranteed accuracy", "guaranteed future")
COMPETITORS = ("용용사주", "themyeong", "k-mudang", "kmudang")


def flat(markup: str) -> str:
    text = re.sub(r"<[^>]+>", " ", markup)
    return re.sub(r"\s+", " ", html.unescape(text)).strip()


def card_of(body: str) -> str:
    """The pair card only: from #chartCompat to the next block after it
    (#chartReading on the guide page, #chartKicker on the landing page)."""
    start = body.index('id="chartCompat"')
    ends = [i for i in (body.find('id="chartReading"', start),
                        body.find('id="chartKicker"', start)) if i != -1]
    return body[start:min(ends)]


def pair_reply(client, a: dict = MINA, b: dict = JUN) -> dict:
    response = client.post("/api/chart-preview", json={"birth": a, "partner": b})
    assert response.status_code == 200
    return response.json()


# ---------------------------------------------------------------------------
# 1) The free reply: the pair's core line and ONE decisive month
# ---------------------------------------------------------------------------

def test_the_pair_reply_carries_only_the_core_line_and_one_month(client):
    data = pair_reply(client)
    pair = data["pair_reading"]
    compat = data["compatibility"]
    assert pair["core_line"] == compat["day_line"] and pair["core_line"].startswith("Your ")
    # The two archetypes and the two Day Masters, from the same reading_card table.
    assert pair["archetype"] == f"{reading_card.ARCHETYPE['庚'][0]} \u00d7 {reading_card.ARCHETYPE['辛'][0]}"
    assert pair["badge"].startswith("庚 Geng \u00d7 辛 Xin")
    assert pair["element"] == "Metal" and pair["seal"] == "庚"
    assert pair["eyebrow"] and "2027" in pair["eyebrow"]
    # The one-line insight, the facts, the harmony figure and the pair seal do not travel.
    assert data["lock_hooks"] == []
    assert set(compat) == {"year", "day_line", "months"}
    for gone in ("one_line", "facts", "line", "harmony", "people", "day_master",
                 "day_branch", "spouse_star", "elements"):
        assert gone not in compat, gone
    blob = str(pair)
    assert not ISO_DATE.search(blob)
    for word in ("disaster", "accident", "death", "guarantee", "curse"):
        assert word not in blob.lower(), word


def test_the_pair_month_is_the_engine_window_with_a_one_line_why(client):
    data = pair_reply(client)
    month = data["pair_reading"]["month"]
    compat = saju.build_compatibility(
        saju.build_chart(saju.BirthInput.from_dict(MINA)),
        saju.build_chart(saju.BirthInput.from_dict(JUN)))
    best, hardest = compat["months"]["best"], compat["months"]["hardest"]
    assert best and month["kind"] == "opening"
    assert month["animal"] == best["animal"] and month["hanja"] in month["label"]
    assert "opens a door for both" in month["line"]
    assert "2027" in month["label"]
    assert not ISO_DATE.search(month["label"] + " " + month["line"])
    # The second window (hardest) is not named anywhere in the free reply.
    assert hardest["hanja"] not in str(data["pair_reading"])
    assert month["season"] == best["season"]


def test_the_pair_month_falls_back_to_the_pacing_window_then_to_none(client):
    # No month opens for both, one presses on both: the pacing window is the month.
    pacing = pair_reply(client, MINA, {"calendar": "solar", "year": 1985, "month": 8,
                                       "day": 10, "time_known": False, "gender": "male"})
    month = pacing["pair_reading"]["month"]
    assert month["kind"] == "pacing" and month["animal"] == "Pig"
    assert "asks the most of both" in month["line"]
    # No month meets both charts at all: the card says so and promises nothing.
    neither = pair_reply(client, MINA, {"calendar": "solar", "year": 1987, "month": 3,
                                        "day": 20, "time_known": False, "gender": "male"})
    month = neither["pair_reading"]["month"]
    assert month["kind"] == "" and "side by side" in month["label"]
    assert month["label"].startswith("2027") and "month by month for each of you" in month["line"]


def test_the_pair_reply_is_the_same_twice(client):
    first = pair_reply(client)["pair_reading"]
    second = pair_reply(client)["pair_reading"]
    assert first == second


def test_the_pair_months_stay_sealed_to_what_never_when(client):
    months = pair_reply(client)["compatibility"]["months"]
    for item in months["good"] + months["careful"] + months["split"]:
        assert "starts" not in item and "ends" not in item and "a" not in item and "b" not in item
        assert not ISO_DATE.search(str(item))
    assert months["best"]["season"] and months["hardest"]["season"]


def test_the_engine_helpers_stay_pure(client):
    compat = saju.build_compatibility(
        saju.build_chart(saju.BirthInput.from_dict(MINA)),
        saju.build_chart(saju.BirthInput.from_dict(JUN)))
    reveal = reading_card.build_pair_reveal(compat)
    assert reveal["month"] is None
    month = teaser2027.pair_free_month(compat)
    assert month["kind"] == "opening" and month["label"] == "Spring 2027 · the Tiger (壬寅) month"


# ---------------------------------------------------------------------------
# 2) The page: one reveal card, four locked preview rows, one checkout guide
# ---------------------------------------------------------------------------

@pytest.mark.parametrize("path", ["/", "/bazi-compatibility"])
def test_the_pair_card_is_the_same_hanji_reveal_card(client, path):
    body = client.get(path).text
    card = body[body.index('id="chartCompat"') - 120:body.index('id="chartCompat"') + 40]
    assert 'class="chart-reading cr-compat chart-compat"' in card and 'id="chartCompat"' in card
    block = card_of(body)
    order = ['id="compatArchetype"', 'id="compatBadge"', 'id="compatDay"', 'id="compatMonth"',
             'id="compatClosing"', 'id="compatTopCta"', 'class="guide-topcta-terms',
             'id="compatTopFreeChat"', 'id="compatLocked"', 'id="compatBridge"',
             'id="compatUnlock"', 'class="compat-talisman-row"', 'id="compatPillars"']
    pos = [block.index(token) for token in order]
    assert pos == sorted(pos), path
    # The old pair card (two paragraphs of chemistry + the lockbox) is gone.
    for gone in ("compatOne", "compatLockbox", "compatLockBadge", "compatSealBody",
                 "compatSealNote", "Locked in the 5-min reading"):
        assert gone not in body, (path, gone)
    # 2027-01-02: the couple card's 1:1 closing sits right after the month block,
    # then the one $4.99 door with one line of checkout facts under it.
    closing = block[block.index('id="compatClosing"'):block.index('id="compatTopWrap"')]
    for n in (1, 2, 3):
        assert f'id="compatClosing{n}"></p>' in closing
    assert 'Your reader\'s note — three lines' in closing
    terms_html = block[block.index('<p class="guide-topcta-terms'):block.index("</p>", block.index('<p class="guide-topcta-terms'))]
    assert 'class="guide-topcta-terms guide-terms-oneline guide-topcta-terms-compat"' in terms_html
    terms = flat(terms_html)
    assert "$4.99 once · no signup, no subscription · local VAT may apply at checkout · card, PayPal, Apple/Google Pay · reflection, not medical advice" in terms
    assert "Gumroad asks email + payment (no birth date), then both dates back here within 30s · 7-day money-back guarantee" in terms


@pytest.mark.parametrize("path", ["/", "/bazi-compatibility"])
def test_the_pair_locked_rows_carry_no_chart_data(client, path):
    body = client.get(path).text
    locked = body[body.index('id="compatLocked"'):body.index('id="compatBridge"')]
    for key in ("months", "love", "clash", "talisman"):
        assert f'data-lock="{key}"' in locked, (path, key)
    text = flat(locked)
    for title in ("Both 2027 calendars — Go / Watch / Hold", "Marriage & reunion timing",
                  "The knot the two of you keep repeating", "Your 2027 talisman (bujeok) — lock screen"):
        assert title in text, (path, title)
    assert "Locked — opened by the $4.99 reading" in text
    # The 12-month strip is the calendar's own twelve animals, public; no date.
    strip = locked[locked.index('class="cr-monthstrip"'):]
    chips = re.findall(r'data-animal="([A-Za-z]+)"', strip[:strip.index("</div>")])
    assert chips == ["Tiger", "Rabbit", "Dragon", "Snake", "Horse", "Goat",
                     "Monkey", "Rooster", "Dog", "Pig", "Rat", "Ox"], path
    assert not ISO_DATE.search(text), path
    # No chart data in the row text: no Day branch pair, no month name, no element.
    for leak in ("午 and 午", "Tiger (壬寅) month", "punish", "Geng", "Gui"):
        assert leak not in text, (path, leak)
    # Four blurred shapes, the same blur the solo card uses.
    assert locked.count('class="cr-lock-blur"') == 4
    styles = client.get("/static/styles.css").text
    rule = styles[styles.index(".cr-lock-blur {"):styles.index(".cr-lock-blur {") + 420]
    assert "filter: blur(4.2px)" in rule and "pointer-events: none" in rule


@pytest.mark.parametrize("path", ["/", "/bazi-compatibility"])
def test_the_pair_card_keeps_one_checkout_guide_and_the_799_charm_row(client, path,
                                                                    app_module, monkeypatch):
    monkeypatch.setattr(app_module, "GUMROAD_CHECKOUT_URL",
                        "https://pay.ksajuvoice.com/l/k-saju-voice")
    monkeypatch.setattr(app_module, "PAYMENT_PROVIDER", "gumroad")
    body = client.get(path).text
    block = card_of(body)
    # One guide inside the pair card: the couple reading, directly under its door.
    assert block.count('class="checkout-guide"') == 1
    at = block.index('id="compatUnlock"')
    end = block.index("</a>", at) + len("</a>")
    start = block.index('<div class="checkout-guide"', end)
    assert block[end:start].strip() == ""
    guide = block[start:block.index("</div>", start)]
    assert 'data-guide="reading_couple"' in guide and "$4.99" in guide
    assert "for the two of you" in guide
    # The $7.99 couple charm row keeps its own one-line fine print instead.
    charm = block[block.index('id="compatTalisman"'):]
    charm = charm[:charm.index("</div>")]
    assert "Couple talisman set (2 charms)" in charm and "$7.99" in charm
    assert "for both charms" in charm and "7-day money-back guarantee" in charm
    assert "checkout-guide" not in charm
    # Price, refund, anchor and the legal line all stay.
    low = flat(body).lower()
    assert "$4.99" in low and "7-day money-back guarantee" in low
    assert "$30–$60 report walls" in low
    assert "not medical" in low or "not licensed medical" in low
    for bad in FORBIDDEN:
        assert bad not in low, (path, bad)
    for name in COMPETITORS:
        assert name not in low, (path, name)


@pytest.mark.parametrize("path", ["/", "/bazi-compatibility"])
def test_the_pair_chat_doors_are_buttons_wired_to_the_couple_room(client, path):
    body = client.get(path).text
    block = card_of(body)
    assert block.count('id="compatTopFreeChat"') == 1
    assert block.count('id="compatFreeChat"') == 1
    assert 'href="/demo' not in block and "data-demo-door" not in block
    assert block.count('id="compatTopCta"') == 1 and block.count('id="compatUnlock"') == 1
    for script in ("landing.js", "guide_chart.js"):
        js = client.get(f"/static/{script}").text
        assert "\"#compatFreeChat\"" in js, script
        assert "function drawPairReading(pair)" in js, script
        assert "drawPairReading(data.pair_reading);" in js, script
        assert "set(\"#compatDay\", pair.core_line || \"\");" in js, script
        assert "set(\"#compatMonthLabel\", month.label);" in js, script


def test_the_pair_cut_hides_the_solo_leftovers_on_both_scripts(client):
    guide = (ROOT / "static" / "guide_chart.js").read_text(encoding="utf-8")
    # The day-master line, jeol chip, focus line and element bars stand down for
    # a pair too (the same cut the solo card got).
    at = guide.index('["#chartDayMaster", "#chartJeol", "#chartFocus", "#chartElements"]')
    assert "if (!pair)" not in guide[at - 60:at]
    landing = (ROOT / "static" / "landing.js").read_text(encoding="utf-8")
    # The home pair result stands on the pair card + its own four pillars only;
    # the sample chart (the shop window) keeps the full page.
    hide = landing.index('["#chartDayMaster", "#chartJeol", "#chartFocus", "#chartElements", "#chartAstro",')
    assert "if (!sample) {" in landing[hide - 40:hide]
    # The old pair lockbox and insight are gone from both scripts.
    for js in (guide, landing):
        assert "renderCompatLock" not in js and "compatOne" not in js and "compat.one_line" not in js


def test_the_pair_scripts_still_parse(client):
    import esprima
    for script in ("landing.js", "guide_chart.js"):
        esprima.parseScript((ROOT / "static" / script).read_text(encoding="utf-8"))


def test_the_pair_styles_ship(client):
    css = client.get("/static/styles.css").text
    for rule in (".cr-compat .cr-archetype {", ".cr-compat .cr-verdict {",
                 ".cr-compat .cr-badge {", ".compat-talisman-fine {"):
        assert rule in css, rule
    # The pair badge may wrap (two Day Masters), unlike the solo badge's nowrap.
    block = css[css.index(".cr-compat .cr-badge {"):css.index(".cr-compat .cr-badge {") + 160]
    assert "white-space: normal" in block
