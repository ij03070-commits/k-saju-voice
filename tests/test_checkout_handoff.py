"""The hand-off from the landing page to Gumroad's card form, and what it costs a buyer.

Three things are checked here: that every button that leads to a charm lands on the
payment step in one move (no product page, no newsletter box first), that those
presses are counted under their own name and once per session, and that the set a
payment buys is named right over the button it is decided at.
"""

from __future__ import annotations

import html

HUMAN = {"user-agent": "Mozilla/5.0 (iPhone; CPU iPhone OS 17_0 like Mac OS X) "
                       "AppleWebKit/605.1.15 (KHTML, like Gecko) Version/17.0 Mobile/15E148 Safari/604.1"}


def _attr(tag: str, name: str) -> str:
    marker = f'{name}="'
    if marker not in tag:
        return ""
    return tag.split(marker, 1)[1].split('"', 1)[0]


def _charm_tags(body: str) -> list[str]:
    """Every anchor on the page that sells a charm, as its own opening tag."""
    tags = []
    for chunk in body.split("<a ")[1:]:
        tag = chunk.split(">", 1)[0]
        if "k-saju-talisman" in tag or "k-saju-couple-talisman" in tag:
            tags.append(tag)
    return tags


def test_every_charm_button_opens_the_card_form_in_one_step(client):
    body = client.get("/").text
    tags = _charm_tags(body)
    assert tags, "no charm links on the landing page"
    for tag in tags:
        href = html.unescape(_attr(tag, "href"))
        assert "wanted=true" in href, href


def test_the_four_plain_charm_buttons_are_counted_under_their_own_name(client):
    body = client.get("/").text
    for label in ("Order 1 · $3.99 →", "Order 2 · $7.99 →",
                  "Order 1 Talisman · $3.99", "Couple Set · $7.99 (2 talismans)"):
        at = body.index(label)
        tag = body[body.rindex("<a ", 0, at):at + len(label)]
        assert _attr(tag, "data-track") == "talisman-checkout", tag


def test_a_charm_click_is_counted_and_kept_out_of_the_reading_funnel(client, app_module):
    """A charm press is its own step: it must not inflate the reading's clicks."""
    response = client.post("/api/track", json={"event": "talisman_checkout_click"}, headers=HUMAN)
    assert response.status_code == 204
    block = client.get("/health").json()["analytics"]
    assert block["today"]["talisman_checkout_clicks"] == 1
    assert block["today"]["checkout_clicks"] == 0


def test_a_click_name_outside_the_list_is_still_ignored(client):
    """The whitelist holds: a browser cannot turn a word of its own into a row."""
    assert client.post("/api/track", json={"event": "talisman_purchase"},
                       headers=HUMAN).status_code == 204
    assert client.get("/health").json()["analytics"]["today"].get("talisman_purchase") is None


def test_the_counter_sends_a_click_once_per_session(client):
    """Two buttons on one path, a double tap, a re-rendered link: one person, one count."""
    script = client.get("/static/track.js").text
    assert "sessionStorage" in script
    assert "talisman-checkout" in script and "talisman_checkout_click" in script
    # The session guard has to run before the beacon, not after it.
    assert script.index("firstOfItsKind") < script.index("send(name)")


def test_the_set_is_named_right_over_the_chart_button(client):
    body = html.unescape(client.get("/").text)
    for phrase in ("5-min live reading", "Full 2027 report", "Custom 2027"):
        assert phrase in body, phrase
    # The chips sit above the button, inside the block the button lives in.
    block = body[body.index('class="chart-cta"'):body.index('id="chartValue"')]
    assert "pay-chips" in block and "pay-reassure" in block
    assert block.index("pay-chips") < block.index("Sit with me for five minutes")


def test_the_price_card_says_what_is_paid_and_what_may_be_added(client, app_module, monkeypatch):
    monkeypatch.setattr(app_module, "GUMROAD_CHECKOUT_URL",
                        "https://kfortune.gumroad.com/l/ksaju")
    monkeypatch.setattr(app_module, "PAYMENT_PROVIDER", "gumroad")
    body = html.unescape(client.get("/").text)
    card = body[body.index('class="price-card"'):body.index('class="talisman-tier-grid"')]
    assert "pay-chips" in card and "pay-reassure" in card
    assert "Pay securely on Gumroad" in card
    assert "local tax may apply" in card
    # The chips are above the button; the reassurance is under it.
    assert card.index("pay-chips") < card.index("Book my 5-minute reading")
    assert card.index("pay-reassure") > card.index("Book my 5-minute reading")


def test_the_phone_bar_waits_for_the_first_screen(client):
    """The price bar is not the first thing a cold visitor meets."""
    styles = client.get("/static/styles.css").text
    assert ".mobile-buybar.mb-shown" in styles
    assert "translateY(115%)" in styles
    script = client.get("/static/landing.js").text
    assert "setupBuyBar" in script and "mb-shown" in script
