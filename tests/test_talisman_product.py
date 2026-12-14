"""The $3.99 talisman, bought on its own.

The whole point of this product is that it is *not* the reading: a sale of
`k-saju-talisman` must never mint a five-minute session, and a reading or an
extension sale must never be mistaken for it. These tests pin that separation on
the webhook, the page the buyer gets instead (/talisman-claim), the /thanks page,
the link recovery and the health probe — plus the chart the charm is drawn from
and the wish the buyer typed, which the picture itself must never carry.
"""

from __future__ import annotations

import json
from pathlib import Path

import pytest

import saju

from test_api import gumroad_ping, post_ping

REPO = Path(__file__).resolve().parent.parent

TALISMAN_PERMALINK = "k-saju-talisman"
TALISMAN_NAME = "Custom Korean Saju Talisman Wallpaper (2027)"
TALISMAN_PRODUCT_ID = "prod_talisman_test"


def talisman_ping(client, **overrides):
    body = dict(product_id=TALISMAN_PRODUCT_ID, product_permalink=TALISMAN_PERMALINK,
                product_name=TALISMAN_NAME, price="399", currency="usd",
                email="buyer@example.com")
    body.update(overrides)
    return client.post("/api/webhook/gumroad", data=gumroad_ping(**body))


def order_token(app_module, sale_id: str) -> str:
    order = app_module.store.get_talisman_by_order(sale_id)
    assert order, "the talisman sale should have created its own row"
    return order["token"]


# ---------------------------------------------------------------------------
# The webhook: a talisman sale is kept apart from every other sale
# ---------------------------------------------------------------------------

def test_a_talisman_ping_creates_a_page_and_never_a_reading(client, app_module):
    response = talisman_ping(client, sale_id="sale_T1")
    assert response.status_code == 200
    body = response.json()
    assert body["ok"] is True and body["talisman"] is True and body["status"] == "issued"
    assert "token" not in response.text          # the link never comes back in the ping reply

    order = app_module.store.get_talisman_by_order("sale_T1")
    assert order and order["amount_cents"] == 399 and order["currency"] == "USD"
    assert order["email"] == "buyer@example.com" and order["status"] == "issued"
    # The reading side is untouched: no session, no start link, nothing to spend.
    assert app_module.store.get_by_order("sale_T1") is None
    page = client.get(f"/talisman-claim?token={order['token']}")
    assert page.status_code == 200 and "Make my talisman" in page.text


def test_a_talisman_sale_is_idempotent_on_the_sale_id(client, app_module):
    first = talisman_ping(client, sale_id="sale_T2")
    assert first.json()["talisman"] is True
    order_id = first.json()["order"]

    again = talisman_ping(client, sale_id="sale_T2")
    assert again.status_code == 200
    assert again.json().get("duplicate") is True and again.json()["order"] == order_id
    same = [order for order in app_module.store.talisman_orders_for_email("buyer@example.com")
            if order["sale_id"] == "sale_T2"]
    assert len(same) == 1


def test_the_short_product_id_alone_identifies_a_talisman_sale(client, app_module):
    # No permalink, no product name — only the dashboard short id Gumroad sends.
    body = gumroad_ping(sale_id="sale_T3", product_id="", product_permalink="",
                        product_name="", short_product_id="dqsmfy", price="399")
    response = client.post("/api/webhook/gumroad", data=body)
    assert response.status_code == 200 and response.json().get("talisman") is True
    assert app_module.store.get_talisman_by_order("sale_T3") is not None


def test_a_reading_sale_named_like_a_talisman_is_still_a_reading(client, app_module):
    # The reading's own product id wins over the word "talisman" in a name.
    response = post_ping(client, sale_id="sale_T4", product_id="prod_test",
                         product_permalink="k-saju-voice",
                         product_name="Talisman? no — the 5-minute reading", price="499")
    assert response.status_code == 200 and response.json().get("session")
    assert app_module.store.get_talisman_by_order("sale_T4") is None


def test_an_extension_sale_is_not_a_talisman(client, app_module):
    response = post_ping(client, sale_id="sale_T5", product_id="",
                         product_permalink="k-saju-extension",
                         product_name="K-Saju Extension — 5 more minutes", price="499")
    assert response.status_code == 200
    assert response.json().get("extension") is True
    assert app_module.store.get_talisman_by_order("sale_T5") is None


def test_a_refund_closes_the_talisman_page(client, app_module):
    talisman_ping(client, sale_id="sale_T6")
    token = order_token(app_module, "sale_T6")
    assert client.get(f"/talisman-claim?token={token}").status_code == 200

    refund = talisman_ping(client, sale_id="sale_T6", refunded="true", resource_name="refund")
    assert refund.status_code == 200 and refund.json()["talisman_revoked"] is True
    assert client.get(f"/talisman-claim?token={token}").status_code == 410
    # A late sale after its refund mints nothing at all.
    late = talisman_ping(client, sale_id="sale_T6")
    assert late.json().get("skipped") == "refunded"


# ---------------------------------------------------------------------------
# The page: the chart, the charm and the one page of 2027
# ---------------------------------------------------------------------------

CLAIM = {"birth_date": "1990-05-05", "birth_time": "14:30", "gender": "female",
         "calendar": "solar", "wish": "A quieter year, and my son landing well."}


def test_claiming_draws_the_chart_and_keeps_the_wish(client, app_module):
    talisman_ping(client, sale_id="sale_T7")
    token = order_token(app_module, "sale_T7")

    posted = client.post("/talisman-claim", data=dict(CLAIM, token=token),
                         follow_redirects=False)
    assert posted.status_code == 303 and "token=" in posted.headers["location"]

    page = client.get(posted.headers["location"])
    assert page.status_code == 200
    assert "Your talisman is made" in page.text
    assert "A quieter year" in page.text                 # the wish, repeated back

    order = app_module.store.get_talisman_by_token(token)
    assert order["status"] == "claimed" and order["wish"].startswith("A quieter year")
    chart = order["chart"]
    assert chart["day_master"]["stem"]                  # a real chart was drawn
    assert chart["pillars"]["day"]["branch"]

    # The charm is drawn from that chart, and carries nothing that identifies them.
    payload = page.text.split('id="talismanJson">', 1)[1].split("</script>", 1)[0]
    made = json.loads(payload)
    assert made["glyph"] == chart["day_master"]["hanja"]
    assert made.get("locked") is not True
    assert "1990" not in payload and "05-05" not in payload
    assert chart["four_pillars"] not in payload


def test_the_page_keeps_working_and_can_be_corrected(client, app_module):
    talisman_ping(client, sale_id="sale_T8")
    token = order_token(app_module, "sale_T8")
    client.post("/talisman-claim", data=dict(CLAIM, token=token), follow_redirects=False)

    again = client.get(f"/talisman-claim?token={token}")
    assert again.status_code == 200 and "Your talisman is made" in again.text

    # A corrected birth time is accepted for the same page.
    fixed = client.post("/talisman-claim",
                        data=dict(CLAIM, token=token, birth_time="03:10", wish="Stillness."),
                        follow_redirects=False)
    assert fixed.status_code == 303
    order = app_module.store.get_talisman_by_token(token)
    assert order["birth"]["hour"] == 3 and order["wish"] == "Stillness."


def test_a_bad_date_is_answered_with_a_message_not_a_chart(client, app_module):
    talisman_ping(client, sale_id="sale_T9")
    token = order_token(app_module, "sale_T9")
    bad = client.post("/talisman-claim", data=dict(CLAIM, token=token, birth_date="May 5"))
    assert bad.status_code == 400 and "YYYY-MM-DD" in bad.text
    assert app_module.store.get_talisman_by_token(token)["status"] == "issued"


def test_a_missing_token_opens_nothing(client):
    # An address that arrives without its token is not a dead page: a mail app that
    # wraps links, a preview card or someone typing the address from memory all end
    # here. It says where to find the page again, and it answers 200 so a mail
    # scanner or a preview does not file the short address as broken. Nothing opens.
    page = client.get("/talisman-claim")
    assert page.status_code == 200
    assert "does not open a page" in page.text

    # The trailing-slash form is the same page, reached by a redirect.
    slashed = client.get("/talisman-claim/", follow_redirects=False)
    assert slashed.status_code in (301, 307, 308)
    assert "/talisman-claim" in (slashed.headers.get("location") or "")

    # A token that is present and unknown is still a 404: there is nothing there.
    unknown = client.get("/talisman-claim?token=not-a-real-token")
    assert unknown.status_code == 404


# ---------------------------------------------------------------------------
# The doors around it: /thanks, /retrieve, /health
# ---------------------------------------------------------------------------

def test_thanks_hands_over_the_talisman_page(client):
    talisman_ping(client, sale_id="sale_TA")
    page = client.get("/thanks?sale_id=sale_TA")
    assert page.status_code == 200
    assert "Make my talisman" in page.text and "/talisman-claim?token=" in page.text
    assert "five minutes" not in page.text.lower()      # nothing about a reading is promised


def test_retrieve_finds_a_talisman_purchase(client):
    talisman_ping(client, sale_id="sale_TB")
    page = client.post("/retrieve", data={"email": "buyer@example.com"})
    assert page.status_code == 200
    assert "Open your 2027 talisman" in page.text and "/talisman-claim?token=" in page.text


def test_health_reports_the_talisman_product(client):
    data = client.get("/health").json()
    talisman_block = data["talisman"]
    assert talisman_block["price"] == "$3.99"
    assert talisman_block["slug"] == "k-saju-talisman"
    assert talisman_block["short_id"] == "dqsmfy"
    assert talisman_block["claim_path"] == "/talisman-claim"


# ---------------------------------------------------------------------------
# The classifier itself
# ---------------------------------------------------------------------------

def test_the_classifier_reads_the_talisman_and_only_the_talisman(app_module):
    is_talisman = app_module.is_talisman_ping
    assert is_talisman("", TALISMAN_PERMALINK, {}) is True
    assert is_talisman("", "", {}, short_id="dqsmfy") is True
    assert is_talisman("", "", {}, product_name=TALISMAN_NAME) is True
    assert is_talisman("", "", {"ktalisman": "1"}) is True
    # The reading and the extension stay theirs, whatever else a ping says.
    assert is_talisman("prod_test", TALISMAN_PERMALINK, {}) is False
    assert is_talisman("", "k-saju-extension", {}, product_name="K-Saju Extension") is False
    assert is_talisman("", "k-saju-voice", {}) is False
