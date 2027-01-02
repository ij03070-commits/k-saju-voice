"""The couple card's 1:1 closing and single door (2027-01-02 06:00 round).

The solo card's three-line closing (``reading_card.build_closing``) is what both
sales that ever landed answered to: the Day Master and how strong it stands,
the one decisive 2027 month, and what the $4.99 reading opens. The couple card
(``#chartCompat`` on ``/`` and ``/bazi-compatibility``; the page is the second
busiest in the last 7 days) was still the old card, so this round gives it the
same shape:

  * ``reading_card.build_pair_closing`` writes three lines from the two
    calculated charts only — each Day Master's ``saju.strength`` bias, the stem
    relation and the Day-branch (spouse palace) relation from
    ``saju.build_compatibility``, then the one 2027 month both charts share
    (``teaser2027.pair_free_month``, the same month the block above names) with
    how each chart meets it (``saju.sewoon_months``: a trine, a six-combination,
    or the element the chart is thin in). Never a date, never a second month,
    never a promise; the same two dates always give the same three lines.
  * ``#compatClosing`` sits right after ``#compatMonth`` and above the one
    $4.99 door (``#compatTopCta``, ``data-track="checkout"`` →
    ``human_checkout_clicks``), with the same one line of checkout facts under
    it (no signup, no subscription, local VAT may apply at checkout, card / PayPal /
    Apple / Google Pay, reflection and not medical advice, Gumroad asks email +
    payment only, both dates back here within 30s, 7-day money-back guarantee).
  * the free 60-second couple chat is a quiet text line (``.cr-topfree``) under
    the door, and the $7.99 couple charm set is a quiet text link instead of a
    second paid button. Prices ($4.99 / $3.99 / $7.99) are unchanged.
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
CSS = (ROOT / "static" / "styles.css").read_text(encoding="utf-8")
COMPAT_TMPL = (ROOT / "templates" / "_compat_card.html").read_text(encoding="utf-8")
GUIDE_JS = (ROOT / "static" / "guide_chart.js").read_text(encoding="utf-8")
LANDING_JS = (ROOT / "static" / "landing.js").read_text(encoding="utf-8")

# 1990-05-05 14:30 (Mina, 庚) × 1988-11-02 (Jun, 辛): best shared month = Tiger
MINA = {"calendar": "solar", "year": 1990, "month": 5, "day": 5, "leap": False,
        "time_known": True, "hour": 14, "minute": 30, "gender": "female",
        "tz_offset": 9, "concern": "new_year", "name": "Mina"}
JUN = {"calendar": "solar", "year": 1988, "month": 11, "day": 2, "time_known": False,
       "gender": "male", "tz_offset": 9, "concern": "new_year", "name": "Jun"}
# 1985-08-10: no month opens for both, one presses on both (Pig month, pacing)
PACING_PARTNER = {"calendar": "solar", "year": 1985, "month": 8, "day": 10,
                  "time_known": False, "gender": "male", "tz_offset": 9}
# 1987-03-20: no 2027 month meets both charts at all
NEITHER_PARTNER = {"calendar": "solar", "year": 1987, "month": 3, "day": 20,
                   "time_known": False, "gender": "male", "tz_offset": 9}

ISO_DATE = re.compile(r"20\d{2}-\d{2}-\d{2}")
ANIMALS = ("Tiger", "Rabbit", "Dragon", "Snake", "Horse", "Goat",
           "Monkey", "Rooster", "Dog", "Pig", "Rat", "Ox")


def flat(markup: str) -> str:
    text = re.sub(r"<[^>]+>", " ", markup)
    return re.sub(r"\s+", " ", html.unescape(text)).strip()


def pair_reply(client, a: dict = MINA, b: dict = JUN) -> dict:
    response = client.post("/api/chart-preview", json={"birth": a, "partner": b})
    assert response.status_code == 200
    return response.json()


def _checkout(monkeypatch, app_module):
    monkeypatch.setattr(app_module, "GUMROAD_CHECKOUT_URL",
                        "https://pay.ksajuvoice.com/l/k-saju-voice")
    monkeypatch.setattr(app_module, "PAYMENT_PROVIDER", "gumroad")


# ---------------------------------------------------------------------------
# 1) the closing: three lines from the two calculated charts, nothing invented
# ---------------------------------------------------------------------------

def test_the_pair_closing_is_three_lines_from_the_calculated_pair(client):
    data = pair_reply(client)
    pair = data["pair_reading"]
    chart_a, chart_b = data["chart"], data["partner_chart"]
    compat = saju.build_compatibility(chart_a, chart_b)
    lines = pair["closing"]["lines"]
    assert len(lines) == 3
    line1, line2, line3 = lines

    # ① the two Day Masters, each one's saju.strength bias, the stem relation
    #    and the Day-branch (spouse palace) relation — all from the engine
    dm_a, dm_b = chart_a["day_master"], chart_b["day_master"]
    assert f"{dm_a['hanja']} {dm_a['roman']}" in line1
    assert f"{dm_b['hanja']} {dm_b['roman']}" in line1
    bias_a = saju.strength(chart_a)["bias"]
    bias_b = saju.strength(chart_b)["bias"]
    if bias_a == bias_b:
        assert f"both {bias_a} Day Masters" in line1
    else:
        assert f"a {bias_a} Day Master and a {bias_b} one" in line1
    stems, branches = compat["day_master"], compat["day_branch"]
    if stems["kind"] == "a_generates_b":
        assert "your stem feeds theirs" in line1
    if branches["kind"] == "six-combination":
        assert "six-combination (六合)" in line1
    assert f"Day branches {branches['a']} and {branches['b']}" in line1

    # ② the one 2027 month both charts share — the engine's window, no other month
    month = pair["month"]
    assert month["animal"] in line2 and month["hanja"] in line2
    assert month["season"] in line2 and "2027" in line2
    assert teaser2027.pair_free_month(compat)["animal"] == month["animal"]
    blob = " ".join(lines)
    assert not [a for a in ANIMALS if a != month["animal"] and a in blob]

    # ③ what the reading for two opens
    assert "five minutes for two" in line3 and "talisman" in line3

    # never a date, never a promise, never a fear word
    assert not ISO_DATE.search(blob)
    for word in ("guaranteed", "guarantee", "100%", "will bring", "curse"):
        assert word not in blob.lower(), word


def test_the_pair_closing_says_each_strength_where_the_engine_says_it(client):
    data = pair_reply(client, MINA, PACING_PARTNER)
    lines = data["pair_reading"]["closing"]["lines"]
    bias_a = saju.strength(data["chart"])["bias"]
    bias_b = saju.strength(data["partner_chart"])["bias"]
    if bias_a == bias_b:
        assert f"both {bias_a} Day Masters" in lines[0]
    else:
        assert f"a {bias_a} Day Master and a {bias_b} one" in lines[0]


def test_the_pair_closing_is_the_same_twice_and_names_the_shown_month(client):
    first = pair_reply(client)["pair_reading"]
    second = pair_reply(client)["pair_reading"]
    assert first["closing"] == second["closing"]
    month = first["month"]
    assert month["animal"] in first["closing"]["lines"][1]
    assert month["hanja"] in first["closing"]["lines"][1]


def test_the_pair_closing_month_detail_lists_how_each_chart_meets_it():
    a = saju.build_chart(saju.BirthInput.from_dict(MINA))
    b = saju.build_chart(saju.BirthInput.from_dict(JUN))
    compat = saju.build_compatibility(a, b)
    closing = reading_card.build_pair_closing(compat, a, b)
    month = teaser2027.pair_free_month(compat)
    assert month["kind"] == "opening"
    line2 = closing["lines"][1]
    assert "the door both charts open at once" in line2
    # each side's clause comes from that chart's own sewoon month (relations or supplies)
    for chart, possessive in ((a, "your"), (b, "their")):
        item = reading_card._pair_month_item(chart, 2027, month["hanja"])
        assert item is not None
        side = reading_card._pair_month_side(item, possessive)
        assert side and side in line2, (possessive, side, line2)
        assert not ISO_DATE.search(side)


def test_the_pair_closing_handles_a_pacing_window_and_no_shared_month(client):
    pacing = pair_reply(client, MINA, PACING_PARTNER)["pair_reading"]
    month = pacing["month"]
    assert month["kind"] == "pacing"
    line2 = pacing["closing"]["lines"][1]
    assert month["animal"] in line2 and month["hanja"] in line2
    assert "asks the most of both of you" in line2 and "pace it" in line2
    assert not ISO_DATE.search(" ".join(pacing["closing"]["lines"]))

    neither = pair_reply(client, MINA, NEITHER_PARTNER)["pair_reading"]
    assert neither["month"]["kind"] == ""
    line2 = neither["closing"]["lines"][1]
    assert "No single 2027 month meets both charts at once" in line2
    assert not [a for a in ANIMALS if a in line2]


def test_the_helpers_cover_every_stem_and_branch_meeting():
    for kind in ("combine", "clash", "same", "a_generates_b", "b_generates_a",
                 "a_controls_b", "b_controls_a"):
        phrase = reading_card.PAIR_STEM_MEETING[kind].format(
            hanja="甲己", element="Earth", a="Wood", b="Earth")
        assert phrase and "{" not in phrase and "}" not in phrase
    for kind in ("six-combination", "trine", "directional", "same", "clash",
                 "punishment", "harm", "neutral"):
        phrase = reading_card.PAIR_BRANCH_MEETING[kind].format(a="午", b="未")
        assert phrase and "{" not in phrase and "}" not in phrase
    assert reading_card._pair_month_side(None, "your") == ""
    assert reading_card._pair_month_side(
        {"day_relations": ["six-combination (六合) — 未午"]}, "your") == "a six-combination (六合) on your Day branch"
    assert reading_card._pair_month_side(
        {"day_relations": ["Fire trine affinity (三合 Fire局) — complete only with 戌"]}, "their") == "a Fire trine on their Day branch"
    assert reading_card._pair_month_side(
        {"day_relations": ["clash (沖) — 子午"]}, "their") == "a clash on their Day branch"
    assert reading_card._pair_month_side(
        {"day_relations": [], "supplies": ["Wood"]}, "your") == "the Wood your chart is thin in"
    assert reading_card._pair_strength_clause(None, None) == ""


def test_a_solo_chart_still_gets_no_pair_closing(client):
    data = client.post("/api/chart-preview", json={"birth": MINA}).json()
    assert data.get("pair_reading") is None
    assert data["reading"]["closing"] is not None


# ---------------------------------------------------------------------------
# 2) the card: closing right after the month block, then the one $4.99 door
# ---------------------------------------------------------------------------

@pytest.mark.parametrize("path", ["/", "/bazi-compatibility"])
def test_the_pair_card_draws_the_closing_between_the_month_and_the_door(client, path):
    body = client.get(path).text
    block = body[body.index('id="chartCompat"'):body.index('id="chartPillars"')]
    assert block.count('id="compatClosing"') == 1
    assert 'id="compatClosingKicker"' in block
    pos = [block.index(t) for t in ('id="compatMonth"', 'id="compatClosing"',
                                    'id="compatTopWrap"', 'id="compatTopCta"',
                                    'id="compatLocked"')]
    assert pos == sorted(pos), path
    # filled by the page script only: the visitor's chart is never in the markup
    closing = block[block.index('id="compatClosing"'):block.index('id="compatTopWrap"')]
    for n in (1, 2, 3):
        assert f'id="compatClosing{n}"></p>' in closing
    assert "Your reader&#39;s note" in closing or "Your reader's note" in closing


@pytest.mark.parametrize("path", ["/", "/bazi-compatibility"])
def test_the_pair_first_screen_holds_one_paid_button_and_one_line_of_facts(
        client, app_module, monkeypatch, path):
    _checkout(monkeypatch, app_module)
    body = client.get(path).text
    block = body[body.index('id="chartCompat"'):body.index('id="chartPillars"')]
    top = block[block.index('id="compatClosing"'):block.index('id="compatLocked"')]
    # one paid door: the $4.99 button with the checkout beacon, same product as solo
    assert top.count('data-track="checkout"') == 1
    anchor = top[top.index('id="compatTopCta"') - 160:top.index("</a>", top.index('id="compatTopCta"'))]
    assert "Unlock the two of you · $4.99 →" in anchor
    assert 'data-track="checkout"' in anchor and 'id="compatTopCta"' in anchor
    assert "https://pay.ksajuvoice.com/l/k-saju-voice?wanted=true" in anchor
    assert 'target="_blank"' in anchor and 'rel="noopener"' in anchor
    # the free 60-second couple chat is a quiet text line under the terms, not a button
    assert 'class="guide-topfree' not in top
    assert 'class="cr-topfree" id="compatTopFreeChat"' in top
    # the one line of checkout facts sits directly under the door
    terms = top[top.index('<p class="guide-topcta-terms'):top.index('</p>', top.index('<p class="guide-topcta-terms'))]
    assert top.index('id="compatTopCta"') < top.index('<p class="guide-topcta-terms') < top.index('id="compatTopFreeChat"')
    assert 'class="guide-terms-what"' not in terms
    assert 'class="guide-topcta-terms guide-terms-oneline guide-topcta-terms-compat"' in terms
    text = flat(terms)
    for fact in ("$4.99 once", "no signup", "no subscription", "local VAT may apply at checkout",
                 "card, PayPal, Apple/Google Pay", "not medical advice", "no birth date",
                 "30s", "7-day money-back guarantee"):
        assert fact in text, (path, fact)


@pytest.mark.parametrize("path", ["/", "/bazi-compatibility"])
def test_the_799_couple_charms_are_a_quiet_link_not_a_second_paid_button(client, path):
    body = client.get(path).text
    block = body[body.index('id="chartCompat"'):body.index('id="chartPillars"')]
    # the bridge keeps its own reading door below the locked rows, like the solo card
    assert block.index('id="compatLocked"') < block.index('id="compatFreeChat"') < block.index('id="compatUnlock"')
    at = block.index('id="compatTalisman"')
    start = block.rindex("<a ", 0, at)
    anchor = block[start:block.index("</a>", at)]
    assert 'class="compat-talisman-link"' in anchor
    assert 'class="btn' not in anchor.split(">")[0]
    assert 'data-track="talisman-checkout"' in anchor and "$7.99" in anchor
    assert "Couple talisman set (2 charms)" in anchor
    assert "$7.99" in flat(block)


def test_the_pair_card_keeps_every_price_and_no_forbidden_copy(client):
    for path in ("/", "/bazi-compatibility"):
        page = flat(client.get(path).text).lower()
        assert "$4.99" in page and "$7.99" in page and "7-day money-back guarantee" in page
        for bad in ("final sale", "no refunds", "was $7.99", "launch special", "1분 무료 체험",
                    "guaranteed accuracy", "guaranteed future"):
            assert bad not in page, (path, bad)


# ---------------------------------------------------------------------------
# 3) the scripts fill and reveal the closing; the styles carry it
# ---------------------------------------------------------------------------

@pytest.mark.parametrize("js", [GUIDE_JS, LANDING_JS])
def test_both_page_scripts_fill_the_pair_closing_from_the_reply(js):
    assert 'const closingBox = $("#compatClosing");' in js
    assert 'const lines = (pair.closing && pair.closing.lines) || [];' in js
    assert 'const node = $("#compatClosing" + n);' in js
    assert "node.textContent = text;" in js
    assert "closingBox.hidden = filled === 0;" in js
    # the closing block joins the staggered reveal of the card
    assert ".cr-month, .cr-closing, .guide-topcta-wrap, .cr-locked, .cr-bridge" in js
    # the couple card's closing sits inside drawPairReading (not the solo one)
    pair_fn = js[js.index("function drawPairReading(pair)"):]
    assert 'const closingBox = $("#compatClosing");' in pair_fn[:4000]


def test_the_styles_carry_the_pair_closing_link_and_short_phone_rules():
    assert ".cr-closing {" in CSS and ".cr-closing-line {" in CSS
    assert ".compat-talisman-link {" in CSS
    assert ".guide-topcta-terms.guide-terms-oneline span { display: inline; }" in CSS
    assert ".cr-topfree {" in CSS
    # the couple card's one line of facts is left-aligned like the rest of its block
    assert ".guide-topcta-terms-compat { text-align: left;" in CSS
    # no dead rule from the removed outline button
    assert "guide-topfree-compat" not in CSS
    # the closing block is the shared one, so the couple card inherits its phone type
    assert ".cr-closing-line { font-size: 12px; line-height: 1.38; margin-bottom: 3px; }" in CSS
    assert ".cr-closing-line { font-size: 11.5px; line-height: 1.34; margin-bottom: 3px; }" in CSS


def test_the_pair_card_markup_and_copy_constants_are_what_the_tests_pin():
    assert "Or ask the two of you free — 60 seconds →" in COMPAT_TMPL
    assert 'class="cr-topfree" id="compatTopFreeChat"' in COMPAT_TMPL
    assert "Unlock the two of you · {{ price }} →" in COMPAT_TMPL
    assert "reflection, not medical advice" in COMPAT_TMPL
    assert "then both dates back here within 30s" in COMPAT_TMPL
    assert 'id="compatClosing"' in COMPAT_TMPL and 'id="compatClosing3"' in COMPAT_TMPL
    assert 'class="compat-talisman-link"' in COMPAT_TMPL


# ---------------------------------------------------------------------------
# 4) the phone bar and the card's own bridge door: one paid door per screen
# ---------------------------------------------------------------------------

@pytest.mark.parametrize("js", [GUIDE_JS, LANDING_JS])
def test_the_phone_bar_stands_down_while_the_bridge_door_is_on_screen(js):
    start = js.index("function settleBuybar(")
    settle = js[start:js.index("\n  }\n", start) + len("\n  }\n")]
    # the top door block rule (from the solo round) is still the first check ...
    assert "let doorInView = false;" in settle
    assert "doorInView = bottom > 4 && top < window.innerHeight - 4;" in settle
    # ... and the card's lower door (#crUnlock solo, #compatUnlock couple) now
    # counts the same way, so the bar's own Unlock stands down beside it.
    assert '["#crUnlock", "#compatUnlock"].forEach((sel) => {' in settle
    assert "if (!anchor || !anchor.offsetParent) return;" in settle
    assert "if (bottom > 4 && top < window.innerHeight - 4) doorInView = true;" in settle
