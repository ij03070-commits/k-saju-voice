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
FACTS = ("No account, no subscription.", "Pay in about 10 seconds",
         "Step 2, right after paying", "7-day money-back guarantee.")
METHODS = "Apple Pay · Google Pay · Card · PayPal"
STEPS = ("Step 1, on Gumroad", "No birth date needed on Gumroad", "año",
         "about 30 seconds", "birthplace country / time zone", "ksajuvoice.com")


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
    for step in STEPS:
        assert step in src, step


def test_the_guide_says_the_two_steps_in_order_and_answers_the_gumroad_stop():
    """A real buyer stopped at Gumroad because it asked no birth date (only a
    card year box some screens call ano). Step 1 tells them Gumroad asks only
    for email and payment; step 2 tells them the birth details come right after."""
    src = (ROOT / "templates" / "_checkout_guide.html").read_text(encoding="utf-8")
    macro = src[src.index("{% macro"):]
    assert macro.index("Step 1, on Gumroad") < macro.index("Step 2, right after paying")
    assert "No birth date needed on Gumroad" in macro
    assert "expiry year, not your birth year" in macro
    assert "birth date, birth time (optional) and birthplace country / time zone" in macro
    # The step list is a real ordered list, numbered 1 then 2.
    assert '<ol class="cg-steps">' in macro
    assert macro.count('class="cg-step"') == 2
    # No em-dash or en-dash in the buyer copy.
    assert "—" not in macro and "–" not in macro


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
    # The 12-29 evening free cut: one checkout guide on the pair card (the
    # couple reading). The $7.99 couple charm row keeps its own one-line fine
    # print instead of a second 500px guide under its button.
    charm = body[body.index('id="compatTalisman"'):]
    charm = charm[:charm.index("</div>")]
    assert "Couple talisman set (2 charms)" in charm and "$7.99" in charm
    assert "for both charms" in charm and "7-day money-back guarantee" in charm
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


# ---------------------------------------------------------------------------
# After payment: the buyer is told exactly where the birth details go
# ---------------------------------------------------------------------------

def _paid_token(client, app_module, email="mina@example.com"):
    import uuid
    return app_module.store.create_session(
        kind="paid", email=email,
        order_id="sale_guide_" + uuid.uuid4().hex[:8])["token"]


def test_the_paid_room_opens_with_a_step_2_banner_for_the_birth_details(client, app_module):
    """Right after paying, the room says where birth date, birth time and
    birthplace time zone go, before the buyer has to hunt for them."""
    token = _paid_token(client, app_module)
    page = client.get(f"/start?token={token}").text
    assert 'id="intakeStep"' in page
    banner = page[page.index('id="intakeStep"'):page.index("</div>", page.index('id="intakeStep"'))]
    assert "Step 2 of 2" in banner and "Payment received" in banner
    assert "birth date" in banner and "birth time" in banner
    assert "birthplace city / time zone" in banner
    assert "Optional details" in banner
    # The banner sits above the form, and the fields it names are really there.
    assert page.index('id="intakeStep"') < page.index('id="birthDate"')
    head = page.index('<details class="optional-fields">')
    folded = page[head:page.index("</details>", head)]
    assert 'id="birthPlace"' in folded and 'id="birthCities"' in folded
    assert 'id="tz"' in folded
    assert "Birth city" in folded and "Time zone at your birthplace" in folded


def test_the_thanks_page_tells_a_new_buyer_the_next_step_is_birth_details(client, app_module):
    import uuid
    order_id = "sale_guide_thanks_" + uuid.uuid4().hex[:8]
    session = app_module.store.create_session(kind="paid", email="buyer@example.com",
                                              order_id=order_id)
    page = client.get(f"/thanks?sale_id={order_id}").text
    assert "Start my reading" in page and f"/start?token={session['token']}" in page
    assert 'id="thanksNext"' in page
    at = page.index('id="thanksNext"')
    box = page[at:page.index("</p>", at)]
    assert "Step 2 of 2" in box
    assert "birth date" in box and "birth time" in box and "birthplace city / time zone" in box
    # The first action is the button, and the old line about a chart already
    # drawn (untrue before any birth date is given) is gone from a new sale.
    assert page.index("Start my reading") < page.index('id="thanksNext"')
    assert "your chart is already drawn" not in page


def test_the_thanks_page_while_preparing_still_names_the_birth_details(client):
    page = client.get("/thanks?sale_id=sale_guide_waiting").text
    assert "Preparing your reading" in page
    assert 'id="thanksNext"' in page
    assert "birthplace city / time zone" in page
