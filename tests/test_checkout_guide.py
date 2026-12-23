"""How checkout works — the four facts right under every buy button.

A cold visitor is one tap from spending $4.99 (or $7.99) when their thumb is
on the primary button. The hesitation there is not price; it is "what happens
if I press this?". Every surface with a primary buy button now carries the
same small scannable leaf directly beneath the button:

    #chartReading  (home, /bazi-calculator, /bazi-compatibility own card)
    the home .chart-offer  ("Sit with me for five minutes")
    the couple card on /bazi-compatibility (and the home ?mode=couple card)
    the $7.99 couple charm row
    the free room's paywall card (#demoChatCard)

These tests pin that placement (directly under the anchor, no gap), the copy
(no overpromise, no banned claim, no em-dash spam), and the three voices:
a $4.99 reading, a $4.99 couple reading and the $7.99 couple charm.
"""

from __future__ import annotations

from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
FACTS = ("No account, no subscription.", "Pay in about 10 seconds.",
         "Right after paying:", "7-day money-back guarantee.")
METHODS = "Apple Pay · Google Pay · Card · PayPal"


def _checkout(monkeypatch, app_module):
    monkeypatch.setattr(app_module, "GUMROAD_CHECKOUT_URL",
                        "https://pay.ksajuvoice.com/l/k-saju-voice")
    monkeypatch.setattr(app_module, "PAYMENT_PROVIDER", "gumroad")


def _demo_token(client) -> str:
    response = client.get("/demo-room?mode=chat&dob=1990-05-14", follow_redirects=False)
    assert response.status_code == 303
    return response.headers["location"].split("token=")[1].split("&")[0]


def _guide_under(body: str, anchor: str) -> str:
    """The first checkout-guide after `anchor`, with only whitespace between
    the anchor's closing tag and the guide: directly beneath the button."""
    at = body.index(anchor)
    end = body.index("</a>", at) + len("</a>")
    start = body.index('<div class="checkout-guide"', end)
    assert body[end:start].strip() == "", body[end:start][:120]
    stop = body.index("</div>", start)
    return body[start:stop]


# ---------------------------------------------------------------------------
# The shared macro and its copy
# ---------------------------------------------------------------------------

def test_the_macro_has_the_three_voices_and_all_four_facts():
    src = (ROOT / "templates" / "_checkout_guide.html").read_text(encoding="utf-8")
    assert "{% macro checkout_guide" in src
    for kind in ("reading", "reading_couple", "couple_talisman"):
        assert f"'{kind}'" in src, kind
    for fact in FACTS:
        assert fact in src, fact
    assert METHODS in src
    assert "{{ price_label }}" in src
    assert "type or talk" in src and "emailed to you" in src


def test_the_guide_copy_makes_no_new_promise_and_no_banned_claim():
    full = (ROOT / "templates" / "_checkout_guide.html").read_text(encoding="utf-8")
    src = full[full.index("{% macro"):]
    lowered = src.lower()
    for banned in ("guaranteed", "final sale", "no refunds", "1-minute", "free minute",
                   "free trial", "free demo", "was $7.99", "launch special"):
        assert banned not in lowered, banned
    # No em-dash spam: the leaf speaks in short warm sentences.
    assert "—" not in src and "–" not in src
    # The guarantee is the real one the product keeps.
    assert "7-day money-back guarantee" in src
    assert "reply to your receipt within 7 days" in src


def test_the_couple_charm_voice_talks_about_the_two_charms_not_a_five_minute_call():
    src = (ROOT / "templates" / "_checkout_guide.html").read_text(encoding="utf-8")
    couple = src[src.index("kind == 'couple_talisman'"):src.index("kind == 'reading_couple'")]
    assert "for both charms" in couple
    assert "both birth dates" in couple
    assert "talismans are drawn on the spot" in couple
    assert "5-minute" not in couple


# ---------------------------------------------------------------------------
# The four surfaces: home, calculator, compatibility, the free room
# ---------------------------------------------------------------------------

def test_the_home_reading_card_has_the_guide_directly_under_crUnlock(client, app_module,
                                                                    monkeypatch):
    _checkout(monkeypatch, app_module)
    body = client.get("/").text
    guide = _guide_under(body, 'id="crUnlock"')
    assert 'data-guide="reading"' in guide
    assert "$4.99" in guide
    for fact in FACTS:
        assert fact in guide, fact
    assert METHODS in guide


def test_the_home_offer_has_the_guide_directly_under_its_gold_button(client, app_module,
                                                                     monkeypatch):
    _checkout(monkeypatch, app_module)
    body = client.get("/").text
    at = body.index("Sit with me for five minutes")
    end = body.index("</a>", at) + len("</a>")
    start = body.index('<div class="checkout-guide"', end)
    assert body[end:start].strip() == ""
    guide = body[start:body.index("</div>", start)]
    assert 'data-guide="reading"' in guide
    for fact in FACTS:
        assert fact in guide, fact
    # The free chat door still stays the quieter second door below it.
    assert body.index('<div class="checkout-guide"', end) < body.index('id="chartChatCta"')


def test_the_home_couple_card_has_the_couple_voice(client, app_module, monkeypatch):
    _checkout(monkeypatch, app_module)
    body = client.get("/").text
    guide = _guide_under(body, 'id="compatUnlock"')
    assert 'data-guide="reading_couple"' in guide
    assert "for the two of you" in guide
    for fact in FACTS:
        assert fact in guide, fact


def test_the_calculator_page_has_the_guide_under_the_card_buy_button(client, app_module,
                                                                     monkeypatch):
    _checkout(monkeypatch, app_module)
    body = client.get("/bazi-calculator").text
    guide = _guide_under(body, 'id="crUnlock"')
    assert 'data-guide="reading"' in guide
    for fact in FACTS:
        assert fact in guide, fact


def test_the_compatibility_page_has_guides_for_the_couple_card_and_the_799_charms(
        client, app_module, monkeypatch):
    _checkout(monkeypatch, app_module)
    body = client.get("/bazi-compatibility").text
    couple = _guide_under(body, 'id="compatUnlock"')
    assert 'data-guide="reading_couple"' in couple
    assert "$4.99" in couple
    charm = _guide_under(body, 'id="compatTalisman"')
    assert 'data-guide="couple_talisman"' in charm
    assert "$7.99" in charm and "for both charms" in charm
    own = _guide_under(body, 'id="crUnlock"')
    assert 'data-guide="reading"' in own


def test_the_free_rooms_paywall_card_has_the_guide_under_demoChatBuy(client, app_module,
                                                                      monkeypatch):
    _checkout(monkeypatch, app_module)
    token = _demo_token(client)
    body = client.get(f"/start?token={token}").text
    card = body[body.index('id="demoChatCard"'):]
    guide = _guide_under(card, 'id="demoChatBuy"')
    assert 'data-guide="reading"' in guide
    for fact in FACTS:
        assert fact in guide, fact
    assert METHODS in guide


# ---------------------------------------------------------------------------
# Styles
# ---------------------------------------------------------------------------

def test_the_guide_styles_are_served(client):
    css = client.get("/static/styles.css").text
    for rule in (".checkout-guide", ".cg-head", ".cg-eyebrow", ".cg-badge",
                 ".cg-list", ".cg-item", ".cg-tick", ".cg-text"):
        assert rule in css, rule
    # Ink follows the card's own Day Master accent, falling back to gold elsewhere.
    rule = css[css.index(".checkout-guide {"):css.index(".checkout-guide {") + 400]
    assert "--cr-accent" in rule
    assert "width: 100%" in rule
