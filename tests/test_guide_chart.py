"""The two guide pages draw the free chart in place.

``/bazi-calculator`` and ``/bazi-compatibility`` used to be static guides whose
every CTA sent the visitor on to the home page (``/#chart``, ``/?mode=couple#chart``).
A visitor arriving from a search or a Quora answer — where the link is one of
these two pages — now types a birth date and gets the same ``#chartReading``
Hanji leaf the home page draws: the card, the four pillars, the 60-second typed
chat bridge and the $4.99 door, without leaving the page.

These tests pin the markup, the doors and the house rules:

* both tool pages carry the form and the shared leaf, in that order, with the
  same ids as the home page's card;
* the couple page adds the partner's date, the pair's chemistry block and the
  $7.99 couple-charm link;
* the card's free room is never written into the HTML as a link — the script
  builds it from the birth details at the press;
* the other twelve guides stay guides (no chart tool), and nothing on the two
  tool pages names a free minute, a date-less demo room, or the owner.
"""

from __future__ import annotations

import pytest

TOOL_PAGES = ["/bazi-calculator", "/bazi-compatibility"]
OTHER_GUIDES = ["/2027-fire-goat-bazi", "/day-master", "/day-master/jia-wood"]

CARD_IDS = ("chartReading", "crSeal", "crElbar", "crElLine", "crMonth", "crMonthLabel",
            "crMonthLine", "crLocked", "crBridge", "crFreeChat", "crUnlock",
            "crArchetype", "crVerdict", "guideTopCta", "guideTopFreeChat")


def body_of(client, path: str) -> str:
    response = client.get(path)
    assert response.status_code == 200, path
    return response.text


# ---------------------------------------------------------------------------
# The form and the leaf, in place
# ---------------------------------------------------------------------------

@pytest.mark.parametrize("path", TOOL_PAGES)
def test_both_tool_pages_carry_the_chart_form_and_the_reading_card(client, path):
    body = body_of(client, path)
    for node in ("guideTool", "chartForm", "birthDate", "birthDateNative", "birthTime",
                 "birthPlace", "calendar", "leap", "calendarLbl",
                 "chartBtn", "chartMsg", "chartResult", "chartPillars", "chartDayMaster",
                 "chartJeol", "chartElements", "chartKicker"):
        assert f'id="{node}"' in body, (path, node)
    for node in CARD_IDS:
        assert f'id="{node}"' in body, (path, node)
    # The form sits above the result, and the card opens the result.
    assert body.index('id="chartForm"') < body.index('id="chartResult"')
    assert body.index('id="chartResult"') < body.index('id="chartReading"')
    # The free reveal's two doors, its locked rows and the terms are on the page.
    for token in ("Ask about your 2027 turning point — 60s free",
                  "Unlock the full reading", "7-day money-back guarantee",
                  "Your one decisive 2027 month",
                  "2027 month by month — Go / Watch / Hold",
                  "Love · reunion · marriage timing",
                  "Wealth &amp; career transition",
                  "lock screen"):
        assert token in body, (path, token)
    # The older card's public tools are gone from the guide pages too.
    for gone in ('id="crHits"', 'id="crTools"', 'id="crLine"', 'id="crYear"', 'id="crMoves"'):
        assert gone not in body, (path, gone)


@pytest.mark.parametrize("path", TOOL_PAGES)
def test_the_card_on_the_guide_pages_is_the_home_pages_leaf(client, path):
    """Same DOM ids on the home page and on the guide pages — one leaf, not two copies."""
    home = body_of(client, "/")
    guide = body_of(client, path)
    for node in CARD_IDS:
        assert f'id="{node}"' in home, node
        assert f'id="{node}"' in guide, (path, node)
    for cls in ("cr-corner-tl", "cr-corner-tr", "cr-corner-bl", "cr-corner-br"):
        assert cls in guide, (path, cls)


@pytest.mark.parametrize("path", TOOL_PAGES)
def test_the_tool_page_sets_the_tool_name_and_the_card_promise(client, path):
    body = body_of(client, path)
    expected = "calculator" if path == "/bazi-calculator" else "compatibility"
    assert f'data-tool="{expected}"' in body
    # The 96th-round Quora hook names the card, the seal and the 2027 guide.
    assert "Your Hanji reading card + Day Master seal + 2027 guide — free in seconds." in body
    assert "seo-hookline" in body


def test_the_calculator_page_keeps_its_guide_sections(client):
    body = body_of(client, "/bazi-calculator")
    # The guide writing stays below the tool: still the long-form calculator guide.
    assert 'class="seo-body"' in body and 'id="guideTool"' in body
    assert body.index('id="guideTool"') < body.index('class="seo-body"')
    assert "true solar time" in body.lower() and "birth city" in body.lower()


# ---------------------------------------------------------------------------
# The couple page: partner date, pair block, $7.99 set, couple chat
# ---------------------------------------------------------------------------

def test_the_compatibility_page_carries_the_partner_date_and_the_couple_block(client):
    body = body_of(client, "/bazi-compatibility")
    for node in ("partnerDate", "partnerDateNative", "partnerTime", "partnerField",
                 "chartCompat", "compatSeal", "compatEyebrow", "compatArchetype", "compatTag",
                 "compatBadge", "compatDay", "compatMonth", "compatMonthLabel", "compatMonthLine",
                 "compatTopCta", "compatTopFreeChat", "compatLocked", "compatBridge",
                 "compatFreeChat", "compatUnlock", "compatPillars", "compatPillarsSub",
                 "compatDayMaster", "compatTalisman"):
        assert f'id="{node}"' in body, node
    # The 12-29 evening free cut: the pair card is the same Hanji reveal card as
    # the solo one — no one-line insight, no old lockbox or pair seal body.
    for gone in ("compatOne", "compatLockbox", "compatLockBadge", "compatSealBody",
                 "compatSealNote"):
        assert f'id="{gone}"' not in body, gone
    # The couple's own door at $7.99 sits under the couple block, tracked as a charm.
    block = body[body.index('id="chartCompat"'):body.index('id="chartReading"')]
    assert "Unlock the two of you — $4.99 →" in block
    assert "Couple" in block and "$7.99" in block
    assert 'id="compatTalisman"' in block and 'data-track="talisman-checkout"' in block
    assert "k-saju-couple-talisman" in block
    # The couple page still offers the full couple chart on the home page (one quiet link).
    assert 'href="/?mode=couple#chart"' in body


def test_the_calculator_page_does_not_carry_the_couple_fields(client):
    body = body_of(client, "/bazi-calculator")
    for node in ("partnerDate", "chartCompat", "compatUnlock", "compatTalisman"):
        assert f'id="{node}"' not in body, node


def test_the_couple_checkout_when_configured_is_the_tracked_gold_door(client, app_module,
                                                                       monkeypatch):
    monkeypatch.setattr(app_module, "GUMROAD_CHECKOUT_URL",
                        "https://pay.ksajuvoice.com/l/k-saju-voice")
    monkeypatch.setattr(app_module, "PAYMENT_PROVIDER", "gumroad")
    for path in TOOL_PAGES:
        body = body_of(client, path)
        card = body[body.index('id="chartReading"'):]
        card = card[:card.index("</section>") if "</section>" in card else 5000]
        assert 'id="crUnlock" href="https://pay.ksajuvoice.com/l/k-saju-voice' in card, path
        assert 'data-track="checkout"' in card, path
        assert "7-day money-back guarantee" in card, path
    compat = body_of(client, "/bazi-compatibility")
    compat_block = compat[compat.index('id="chartCompat"'):compat.index('id="chartReading"')]
    assert 'id="compatUnlock"' in compat_block
    assert 'href="https://pay.ksajuvoice.com/l/k-saju-voice' in compat_block
    assert 'data-track="checkout"' in compat_block


# ---------------------------------------------------------------------------
# Doors: no demo room in the HTML; the script builds it from the birth details
# ---------------------------------------------------------------------------

@pytest.mark.parametrize("path", TOOL_PAGES)
def test_the_guide_pages_never_write_the_demo_room_into_the_html(client, path):
    body = body_of(client, path)
    assert 'href="/demo' not in body
    assert "data-demo-door" not in body
    assert "/demo" not in body
    for phrase in ("1-minute", "one minute", "free minute", "free trial", "free demo"):
        assert phrase not in body.lower(), (path, phrase)


@pytest.mark.parametrize("path", TOOL_PAGES)
def test_the_tool_pages_load_the_guide_chart_script_and_the_counter(client, path):
    body = body_of(client, path)
    for asset in ("/static/guide_chart.js", "/static/track.js", "/static/checkout-feedback.js"):
        assert asset in body, (path, asset)


def test_the_guide_chart_script_draws_the_same_card_and_builds_both_doors(client):
    response = client.get("/static/guide_chart.js")
    assert response.status_code == 200
    js = response.text
    for token in ("/api/chart-preview", "drawReading", "drawElementBalance", "revealReading",
                  "ELEMENT_META", "HIT_ICONS", "readingShareText", "copyToClipboard",
                  "shareReading", "paintReadingCard", "buildReadingCard", "drawReadingCard",
                  "saveReadingCard", "setupReadingTools", "freeChatHref(lastBirth, lastPartner)",
                  "countFreeChat()", 'document.createElement("canvas")', "toBlob",
                  "link.download = filename", '"Copied!"', "navigator.share",
                  "box.dataset.element", "partner_dob", "partner_birth_time", "birth_time",
                  'params.set("mode", "chat")', 'data.reading', "chartReading",
                  "renderPartnerChart", "drawPairReading", "compatDay", "compatMonth",
                  "data.pair_reading", "const dateSheet", "dateSheet.open({"):
        assert token in js, token
    for element in ("Wood", "Fire", "Earth", "Metal", "Water"):
        assert f"{element}: {{ hanja:" in js, element
    # The form is read in the page's own DOM: the two dates of the couple page too.
    for node in ("#birthDate", "#partnerDate", "#birthTime", "#birthPlace", "#calendar",
                 "#partnerTime", "#guideTool", "#chartForm"):
        assert node in js, node


# ---------------------------------------------------------------------------
# Scope and house rules
# ---------------------------------------------------------------------------

@pytest.mark.parametrize("path", OTHER_GUIDES)
def test_the_other_guides_stay_guides_without_the_tool(client, path):
    body = body_of(client, path)
    assert 'id="guideTool"' not in body
    assert 'id="chartReading"' not in body
    assert "guide_chart.js" not in body
    # Their one gold CTA opens the one-field tool page (/bazi-calculator),
    # not the home page's seven-field chart card 17,000px down.
    assert 'href="/bazi-calculator"' in body
    assert 'href="/#chart"' not in body


@pytest.mark.parametrize("path", TOOL_PAGES)
def test_the_tool_pages_keep_the_house_rules(client, path):
    body = body_of(client, path)
    lower = body.lower()
    for banned in ("final sale", "no refunds", "was $7.99", "launch special",
                   "1-minute free", "free demo", "guaranteed accuracy", "guaranteed future"):
        assert banned not in lower, (path, banned)
    # A promise is banned; the footer's own denial of one ("no outcome is guaranteed") is not.
    for claim in ("is guaranteed", "guaranteed to"):
        assert claim not in lower.replace("no outcome is guaranteed", ""), (path, claim)
    assert "7-day money-back guarantee" in body
    assert "$4.99" in body
    if path == "/bazi-compatibility":
        assert "$7.99" in body
    # The free chart is still one press away for a visitor who prefers the home page.
    assert 'href="/#chart"' in body or 'href="/?mode=couple#chart"' in body


def test_the_guide_tool_styles_are_served(client):
    styles = client.get("/static/styles.css").text
    for rule in (".seo-hookline", ".guide-tool", ".guide-tool-fine", ".guide-result",
                 ".compat-talisman-row", ".seo-cta-quiet"):
        assert rule in styles, rule


# ---------------------------------------------------------------------------
# The 2027 teaser and the phone bar: the guide result converts like the home one
# ---------------------------------------------------------------------------

@pytest.mark.parametrize("path", TOOL_PAGES)
def test_both_tool_pages_carry_the_locked_preview_rows_after_the_reading_card(client, path):
    """12-29: the blurred four-section plan is gone; the card's four locked rows
    name what the $4.99 opens, and the four pillars sit under the card."""
    body = body_of(client, path)
    for node in ("crLocked", "crMonth", "crBridge"):
        assert f'id="{node}"' in body, (path, node)
    for key in ("months", "love", "wealth", "talisman"):
        assert f'data-lock="{key}"' in body, (path, key)
    assert 'id="chartTeaser"' not in body
    assert "Locked 2027 Action Plan &amp; Monthly Timing" not in body
    card = body[body.index('id="chartReading"'):]
    assert card.index('id="crLocked"') < card.index('id="chartKicker"')
    assert 'id="crMonth"' in card and 'id="crLocked"' in card
    # The blur is the lock: blurred sentences, unselectable, no pointer events.
    styles = client.get("/static/styles.css").text
    rule = styles[styles.index(".cr-lock-blur {"):styles.index(".cr-lock-blur {") + 500]
    assert "filter: blur(4.2px)" in rule and "user-select: none" in rule and "pointer-events: none" in rule


@pytest.mark.parametrize("path", TOOL_PAGES)
def test_both_tool_pages_carry_the_phone_bar_with_both_doors(client, app_module, monkeypatch,
                                                            path):
    monkeypatch.setattr(app_module, "GUMROAD_CHECKOUT_URL",
                        "https://pay.ksajuvoice.com/l/k-saju-voice")
    monkeypatch.setattr(app_module, "PAYMENT_PROVIDER", "gumroad")
    body = body_of(client, path)
    assert 'class="mobile-buybar guide-buybar"' in body
    assert 'id="guideBuybar"' in body
    bar = body[body.index('id="guideBuybar"'):]
    bar = bar[:bar.index("</div>") + 600]
    assert 'id="gbFree"' in bar and "Free 60s" in bar
    assert 'id="gbBuy"' in bar and 'data-track="checkout"' in bar
    assert "https://pay.ksajuvoice.com/l/k-saju-voice" in bar
    assert "7-day money-back" in body[body.index('id="guideBuybar"'):body.index('id="guideBuybar"') + 600]
    # The bar is quiet until the chart is drawn: no mb-shown in the HTML.
    assert "mb-shown" not in body


@pytest.mark.parametrize("path", OTHER_GUIDES)
def test_the_other_guides_have_no_teaser_bar_or_teaser_styles(client, path):
    body = body_of(client, path)
    assert 'id="guideBuybar"' not in body
    assert 'id="chartTeaser"' not in body
    assert "/static/teaser.css" not in body


def test_the_guide_script_fills_the_reveal_and_raises_the_phone_bar(client):
    js = client.get("/static/guide_chart.js").text
    for token in ("drawReading", "reading.month", "reading.element_line", "chartTeaser",
                  "guideBuybar", "showBuybar()", '"mb-shown"', '"mb-on"', "#gbFree",
                  "const dateSheet", "dateSheet.open({", 'mode: "chat"', 'mode: "chart"'):
        assert token in js, token
    # The teaser block is hidden for every chart (12-29 free cut) and a pair
    # never draws the solo reveal.
    assert "teaserBox.hidden = true" in js
    assert "if (!pair && data.reading && (data.reading.core_line || data.reading.verdict))" in js


def test_both_scripts_read_month_first_and_day_first_dates(client):
    """05/18/1992 and 18/05/1992 both draw the same chart as 1992-05-18."""
    for asset in ("/static/landing.js", "/static/guide_chart.js"):
        js = client.get(asset).text
        assert "const named = /^(\\d{1,2})[-./ ](\\d{1,2})[-./ ](\\d{4})$/.exec(text);" in js, asset
        assert "if (month > 12 && day <= 12)" in js, asset
