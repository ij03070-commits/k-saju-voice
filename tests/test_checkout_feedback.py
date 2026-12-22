"""A checkout press answers at once — and the link still goes straight to Gumroad.

No overlay, no frame: the buy links keep the one-step Gumroad href (?wanted=true,
option / kwish, ksession, kcouple...) and open in their own tab. The feedback
script only changes what the button says while Gumroad loads, and the main
cards name the ways a phone can pay.
"""

from __future__ import annotations

from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
METHODS = "Apple Pay · Google Pay · Card · PayPal"


def _demo_token(client) -> str:
    response = client.get("/demo-room?mode=chat&dob=1990-05-14", follow_redirects=False)
    assert response.status_code == 303
    return response.headers["location"].split("token=")[1].split("&")[0]


def _patch_checkout(monkeypatch, app_module):
    monkeypatch.setattr(app_module, "GUMROAD_CHECKOUT_URL",
                        "https://pay.ksajuvoice.com/l/k-saju-voice")
    monkeypatch.setattr(app_module, "PAYMENT_PROVIDER", "gumroad")


def test_the_feedback_script_is_served_and_never_blocks_the_link(client):
    response = client.get("/static/checkout-feedback.js")
    assert response.status_code == 200
    js = response.text
    assert "Opening secure checkout" in js
    assert METHODS in js
    # It only shows a message: the navigation is never cancelled or delayed.
    assert "preventDefault" not in js
    assert "stopPropagation" not in js
    assert "iframe" not in js.lower()
    assert "modal" not in js.lower()
    # The message returns to the normal button after a few seconds.
    assert "RESTORE_MS" in js and "setTimeout(restore" in js
    assert "pageshow" in js


def test_landing_loads_feedback_and_shows_the_wallet_line(client, app_module, monkeypatch):
    _patch_checkout(monkeypatch, app_module)
    body = client.get("/").text
    assert "/static/checkout-feedback.js" in body
    assert body.count('class="pay-methods"') >= 4
    assert METHODS in body
    assert "checkout-overlay" not in body and "gumroad.js" not in body


def test_the_free_room_demo_card_carries_the_wallet_line(client, app_module, monkeypatch):
    _patch_checkout(monkeypatch, app_module)
    token = _demo_token(client)
    body = client.get(f"/start?token={token}").text
    assert "/static/checkout-feedback.js" in body
    card = body[body.index('id="demoChatCard"'):]
    card = card[:card.index("</div>\n      </div>") if "</div>\n      </div>" in card else 4000]
    flat = " ".join(card.split())
    assert "Apple Pay · Google Pay · Card · PayPal" in flat
    assert 'href="https://pay.ksajuvoice.com/l/k-saju-voice?wanted=true"' in card


def test_every_template_with_a_checkout_link_loads_the_feedback():
    for name in ("landing.html", "consult.html", "report.html", "reading_over.html",
                 "demo_limited.html", "message.html", "talisman.html",
                 "talisman-couple.html"):
        text = (ROOT / "templates" / name).read_text(encoding="utf-8")
        assert "/static/checkout-feedback.js" in text, name


def test_the_css_has_the_wallet_line_and_the_toast_but_no_overlay_sheet(client):
    css = client.get("/static/styles.css").text
    assert ".pay-methods" in css and ".pay-open-toast" in css
    assert ".ks-co" not in css


def test_pages_with_checkout_warm_gumroad_connections_in_the_head(client, app_module, monkeypatch):
    _patch_checkout(monkeypatch, app_module)
    token = _demo_token(client)
    for path in ("/", "/bazi-calculator", f"/start?token={token}"):
        body = client.get(path).text
        head = body.split("</head>", 1)[0]
        for origin in ("https://pay.ksajuvoice.com", "https://gumroad.com",
                       "https://assets.gumroad.com"):
            assert f'<link rel="dns-prefetch" href="{origin}">' in head, (path, origin)
            assert f'<link rel="preconnect" href="{origin}">' in head, (path, origin)


def test_paid_cards_say_one_item_per_checkout(client, app_module, monkeypatch):
    _patch_checkout(monkeypatch, app_module)
    landing = client.get("/").text
    assert landing.count("one item per checkout") >= 4
    assert "One item per checkout" in landing
    token = _demo_token(client)
    room = " ".join(client.get(f"/start?token={token}").text.split())
    assert "one item per checkout" in room
    assert "One item per checkout" in room


def test_thanks_without_a_sale_id_points_to_lost_link_recovery(client):
    page = client.get("/thanks")
    assert page.status_code == 200
    assert "Your reading link is on its way" in page.text
    assert 'href="/retrieve"' in page.text or "https://" in page.text.split('id="retrieveBtn"')[1][:200]
    # A screen with no order id cannot poll a sale, so it never promises to update by itself.
    assert "this page updates by itself" not in page.text
    assert 'href="/thanks?sale_id="' not in page.text
