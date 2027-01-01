"""The free 60-second chat under the top $4.99 door (2026-12-26).

The 143rd mobile smoke found the first screen after a chart submit showed the
$4.99 door at the top while the free 60-second chat (``#crFreeChat``) sat 1.6
screens below. These tests pin the fix:

* the reading card carries a quiet outline button, ``#guideTopFreeChat`` —
  ``Start my free 60-second chat →`` — right under ``#guideTopCta`` and before
  the verdict, on the home page and both guide pages;
* the pair card carries the same door, ``#compatTopFreeChat``, right under
  ``#compatTopCta`` (the couple face of the same first screen);
* the sample banner carries ``#sampleFreeChat``: a sample is not the visitor's
  chart, so the reading card stays hidden and the free chat still has a door
  on that first screen;
* the page scripts wire every new door to the same ``/demo?mode=chat&dob=…``
  builder and ``demo_chat_click`` count the bridge already uses, and no /demo
  address (and no ``data-demo-door``) is written into the HTML.
"""

from __future__ import annotations

from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
TOP_FREE = "Or ask one free question first — 60 seconds →"
PAIR_FREE = "Or ask the two of you free — 60 seconds →"  # the couple card's quiet text line (2027-01-02)
SAMPLE_FREE = "Start my free 60-second chat →"  # the sample banner keeps its outline button
TOP_CTA = "Unlock the rest of 2027 · $4.99 →"


def _checkout(monkeypatch, app_module):
    monkeypatch.setattr(app_module, "GUMROAD_CHECKOUT_URL",
                        "https://pay.ksajuvoice.com/l/k-saju-voice")
    monkeypatch.setattr(app_module, "PAYMENT_PROVIDER", "gumroad")


def _card(body: str) -> str:
    return body[body.index('id="chartReading"'):body.index('id="sampleBanner"')]


def test_home_reading_card_puts_the_free_chat_right_under_the_top_cta(client, app_module,
                                                                     monkeypatch):
    _checkout(monkeypatch, app_module)
    body = client.get("/").text
    card = _card(body)
    assert card.count('id="guideTopFreeChat"') == 1
    assert body.count('id="guideTopFreeChat"') == 1
    # The paid door first, then its closing tag, then the one line of checkout
    # facts, then the free door (2027-01-02: the free chat is a quiet text line
    # under the terms, not a second button).
    paid_end = card.index("</a>", card.index('id="guideTopCta"')) + len("</a>")
    assert paid_end < card.index('id="guideTopFreeChat"')
    assert card.index('id="guideTopCta"') < card.index('class="guide-topcta-terms') < card.index('id="guideTopFreeChat"') < card.index('id="crLocked"')
    block = card[card.index('id="guideTopFreeChat"') - 140:card.index("</button>",
                                                                     card.index('id="guideTopFreeChat"'))]
    assert '<button type="button" class="cr-topfree" id="guideTopFreeChat"' in block
    assert 'data-track="demo-chat"' in block
    assert TOP_FREE in block
    # No /demo address and no data-demo-door in the HTML: the script builds the link.
    assert "data-demo-door" not in card
    assert 'href="/demo' not in card
    # The bridge door and the other doors stay where they were.
    assert 'id="crFreeChat"' in card and 'id="crUnlock"' in card


def test_both_guide_pages_carry_the_same_top_free_chat(client, app_module, monkeypatch):
    _checkout(monkeypatch, app_module)
    for path in ("/bazi-calculator", "/bazi-compatibility"):
        body = client.get(path).text
        card = body[body.index('id="chartReading"'):]
        assert card.count('id="guideTopFreeChat"') == 1, path
        paid_end = card.index("</a>", card.index('id="guideTopCta"')) + len("</a>")
        assert paid_end < card.index('class="guide-topcta-terms') < card.index('id="guideTopFreeChat"') < card.index('id="crLocked"'), path
        block = card[card.index('id="guideTopFreeChat"') - 140:card.index("</button>",
                                                                         card.index('id="guideTopFreeChat"'))]
        assert TOP_FREE in block and 'data-track="demo-chat"' in block, path
        assert "data-demo-door" not in body and 'href="/demo' not in body, path


def test_the_pair_card_and_the_sample_banner_carry_their_own_free_chat_door(client, app_module,
                                                                          monkeypatch):
    _checkout(monkeypatch, app_module)
    home = client.get("/").text
    pair = home[home.index('id="chartCompat"'):home.index('id="chartPillars"')]
    assert pair.count('id="compatTopFreeChat"') == 1
    paid_end = pair.index("</a>", pair.index('id="compatTopCta"')) + len("</a>")
    assert paid_end < pair.index('id="compatTopFreeChat"') < pair.index('id="compatPillars"')
    block = pair[pair.index('id="compatTopFreeChat"') - 140:pair.index("</button>",
                                                                      pair.index('id="compatTopFreeChat"'))]
    assert PAIR_FREE in block and 'data-track="demo-chat"' in block
    assert 'class="cr-topfree" id="compatTopFreeChat"' in block
    assert "guide-topfree-compat" not in block
    # The sample banner: the reading card is hidden for a sample, so the free
    # chat gets its door inside the banner that is on screen instead.
    banner = home[home.index('id="sampleBanner"'):home.index("</div>", home.index('id="sampleBanner"'))]
    assert banner.count('id="sampleFreeChat"') == 1
    assert SAMPLE_FREE in banner and 'id="sampleOwn"' in banner
    assert "data-demo-door" not in banner and 'href="/demo' not in banner
    # The guide compatibility page carries the pair door too.
    compat = client.get("/bazi-compatibility").text
    pair = compat[compat.index('id="chartCompat"'):compat.index('id="chartReading"')]
    assert pair.count('id="compatTopFreeChat"') == 1
    paid_end = pair.index("</a>", pair.index('id="compatTopCta"')) + len("</a>")
    assert paid_end < pair.index('id="compatTopFreeChat"') < pair.index('id="compatPillars"')


def test_every_top_free_chat_door_is_wired_and_styled(client):
    for path, script in (("/", "/static/landing.js"),
                         ("/bazi-calculator", "/static/guide_chart.js")):
        js = client.get(script).text
        for token in ('"#guideTopFreeChat"', '"#compatTopFreeChat"', "openCardFreeChat",
                      "freeChatHref(lastBirth, lastPartner)", "countFreeChat()"):
            assert token in js, (script, token)
    landing = client.get("/static/landing.js").text
    assert '"#sampleFreeChat"' in landing and "openFreeFromPage" in landing
    assert '"#crFreeChat"' in landing
    css = client.get("/static/styles.css").text
    rule = css[css.index(".guide-topfree {"):css.index(".guide-topfree {") + 400]
    assert "var(--ink)" in rule and "border-radius: 2px" in rule and "transparent" in rule
    assert ".guide-topfree:hover" in css
    assert ".sample-banner .guide-topfree" in css
    # 2027-01-02: the couple card's free chat is the same quiet text line as solo
    assert ".cr-topfree {" in css
    # The paid door's own rule is untouched.
    paid = css[css.index(".guide-topcta {"):css.index(".guide-topcta {") + 400]
    assert "var(--ink)" in paid and "border-radius: 2px" in paid


def test_the_new_door_adds_no_banned_copy(client):
    for path in ("/", "/bazi-calculator", "/bazi-compatibility"):
        page = client.get(path).text.lower()
        for banned in ("final sale", "no refunds", "was $7.99", "launch special",
                       "1-minute", "free minute"):
            assert banned not in page, (path, banned)
