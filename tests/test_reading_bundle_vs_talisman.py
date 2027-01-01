"""The $4.99 reading is not a $3.99 charm — even when its name says "Talisman".

On 2026-12-31 the Gumroad reading product was renamed to
"5-Min Reading + 2027 Report + Custom K-Talisman". The ping classifier ended with
`if "talisman" in product_name: return True`, and with no product ids pinned in
production that last line caught every reading sale: it minted a talisman page
instead of a paid reading session. The second paying customer (2027-01-01 23:00
KST, $4.99) was sent to /talisman-claim and never got a room.

These tests pin the whole split — the classifier, the webhook, and the way back
for a sale that was already filed as a charm: /retrieve asks Gumroad again with
the fixed classifier, mints the paid reading session, and closes the stray charm
page. A real charm (single or couple) or an extension still mints nothing.
"""

from __future__ import annotations

import asyncio
import json

import pytest

from test_api import gumroad_ping, post_ping

BUNDLE_NAME = "5-Min Reading + 2027 Report + Custom K-Talisman"
TALISMAN_NAME = "Custom Korean Saju Talisman Wallpaper (2027)"
COUPLE_NAME = "K-Saju Couple Talisman Set (2 charms)"
EXTENSION_NAME = "K-Saju Extension — 5 more minutes"
RETRIEVE = "/retrieve"


@pytest.fixture()
def live_like(app_module, monkeypatch):
    """The production env: no Gumroad product id is pinned (only slugs/short ids)."""
    monkeypatch.setattr(app_module, "GUMROAD_PRODUCT_ID", "")
    monkeypatch.setattr(app_module, "GUMROAD_TALISMAN_PRODUCT_ID", "")
    monkeypatch.setattr(app_module, "GUMROAD_COUPLE_PRODUCT_ID", "")
    monkeypatch.setattr(app_module, "GUMROAD_EXTENSION_PRODUCT_ID", "")
    return app_module


def reading_ping(client, **overrides):
    body = dict(sale_id="sale_hf_R1", product_id="prod_reading_live",
                product_permalink="k-saju-voice", short_product_id="rdng01",
                product_name=BUNDLE_NAME, price="499", currency="usd",
                email="reader@example.com")
    body.update(overrides)
    return client.post("/api/webhook/gumroad", data=gumroad_ping(**body))


def talisman_ping(client, **overrides):
    body = dict(sale_id="sale_hf_T1", product_id="prod_talisman_live",
                product_permalink="k-saju-talisman", short_product_id="dqsmfy",
                product_name=TALISMAN_NAME, price="399", currency="usd",
                email="charm@example.com")
    body.update(overrides)
    return client.post("/api/webhook/gumroad", data=gumroad_ping(**body))


def couple_ping(client, **overrides):
    body = dict(sale_id="sale_hf_C1", product_id="prod_couple_live",
                product_permalink="k-saju-couple-talisman", short_product_id="cpl01",
                product_name=COUPLE_NAME, price="799", currency="usd",
                email="couple@example.com")
    body.update(overrides)
    return client.post("/api/webhook/gumroad", data=gumroad_ping(**body))


def extension_ping(client, **overrides):
    body = dict(sale_id="sale_hf_E1", product_id="prod_ext_live",
                product_permalink="k-saju-extension", short_product_id="xjdsrh",
                product_name=EXTENSION_NAME, price="499", currency="usd",
                email="ext@example.com")
    body.update(overrides)
    return client.post("/api/webhook/gumroad", data=gumroad_ping(**body))


# ---------------------------------------------------------------------------
# The classifier: the bundle's name never makes it a single charm
# ---------------------------------------------------------------------------

def test_the_reading_bundle_name_is_never_a_talisman(live_like):
    is_talisman = live_like.is_talisman_ping
    # As Gumroad sends it in production: unknown product id, slug permalink.
    assert is_talisman("prod_reading_live", "k-saju-voice", {}, short_id="rdng01",
                       product_name=BUNDLE_NAME) is False
    # No permalink, no short id — the name alone still says "reading".
    assert is_talisman("", "", {}, product_name=BUNDLE_NAME) is False
    # A full URL permalink is read to its slug too.
    assert is_talisman("", "https://pay.ksajuvoice.com/l/k-saju-2027-bundle", {},
                       product_name=BUNDLE_NAME) is False
    # A name in other case and spacing is the same bundle.
    assert is_talisman("", "", {}, product_name="5-min reading + 2027 report") is False
    assert is_talisman("", "k-saju-voice", {}, short_id="", product_name="") is False


def test_the_reading_bundle_is_not_a_couple_set_or_an_extension(live_like):
    assert live_like.is_couple_talisman_ping("prod_reading_live", "k-saju-voice", {},
                                             short_id="rdng01", product_name=BUNDLE_NAME) is False
    assert live_like.is_extension_ping("prod_reading_live", "k-saju-voice", {},
                                       short_id="rdng01", product_name=BUNDLE_NAME) is False


def test_the_single_charm_still_identifies_itself(live_like):
    is_talisman = live_like.is_talisman_ping
    assert is_talisman("prod_talisman_live", "k-saju-talisman", {}, short_id="dqsmfy",
                       product_name=TALISMAN_NAME) is True
    assert is_talisman("", "", {}, short_id="dqsmfy") is True
    assert is_talisman("", "k-saju-talisman", {}) is True
    assert is_talisman("", "", {}, product_name=TALISMAN_NAME) is True
    assert is_talisman("", "https://ijaydreamer66.gumroad.com/l/k-saju-talisman", {},
                       product_name="") is True


def test_the_couple_set_and_extension_keep_their_own_branch(live_like):
    assert live_like.is_couple_talisman_ping("prod_couple_live", "k-saju-couple-talisman", {},
                                             short_id="cpl01", product_name=COUPLE_NAME) is True
    assert live_like.is_talisman_ping("prod_couple_live", "k-saju-couple-talisman", {},
                                      short_id="cpl01", product_name=COUPLE_NAME) is False
    assert live_like.is_extension_ping("prod_ext_live", "k-saju-extension", {},
                                       short_id="xjdsrh", product_name=EXTENSION_NAME) is True
    assert live_like.is_talisman_ping("prod_ext_live", "k-saju-extension", {},
                                      short_id="xjdsrh", product_name=EXTENSION_NAME) is False


# ---------------------------------------------------------------------------
# The webhook: four products, four branches, with no product id pinned
# ---------------------------------------------------------------------------

def test_reading_bundle_mints_a_paid_reading_session(client, live_like):
    response = reading_ping(client, sale_id="sale_hf_R2")
    assert response.status_code == 200
    body = response.json()
    assert body["ok"] is True and body.get("session", "").startswith("ses_")
    session = live_like.store.get_by_order("sale_hf_R2")
    assert session and session["kind"] == "paid"
    assert session["amount_cents"] == 499 and session["currency"] == "USD"
    assert session["email"] == "reader@example.com"
    # No charm page was opened for it.
    assert live_like.store.get_talisman_by_order("sale_hf_R2") is None


def test_reading_bundle_with_no_permalink_or_short_id_is_still_the_reading(client, live_like):
    response = reading_ping(client, sale_id="sale_hf_R3", product_id="",
                            product_permalink="", short_product_id="")
    assert response.status_code == 200 and response.json().get("session")
    assert live_like.store.get_by_order("sale_hf_R3")["kind"] == "paid"
    assert live_like.store.get_talisman_by_order("sale_hf_R3") is None


def test_single_charm_still_opens_only_its_own_page(client, live_like):
    response = talisman_ping(client, sale_id="sale_hf_T2")
    assert response.status_code == 200 and response.json().get("talisman") is True
    order = live_like.store.get_talisman_by_order("sale_hf_T2")
    assert order and order["amount_cents"] == 399 and order["kind"] == "single"
    assert live_like.store.get_by_order("sale_hf_T2") is None


def test_couple_set_still_opens_only_its_two_charm_page(client, live_like):
    response = couple_ping(client, sale_id="sale_hf_C2")
    assert response.status_code == 200 and response.json().get("couple") is True
    order = live_like.store.get_talisman_by_order("sale_hf_C2")
    assert order and order["kind"] == "couple" and order["amount_cents"] == 799
    assert live_like.store.get_by_order("sale_hf_C2") is None


def test_extension_still_adds_minutes_and_never_a_new_reading(client, live_like):
    response = extension_ping(client, sale_id="sale_hf_E2")
    assert response.status_code == 200 and response.json().get("extension") is True
    assert live_like.store.get_by_order("sale_hf_E2") is None
    assert live_like.store.get_talisman_by_order("sale_hf_E2") is None


# ---------------------------------------------------------------------------
# The sale that was already filed as a charm (2027-01-01 23:00 KST, $4.99)
# ---------------------------------------------------------------------------

ANGELA = "tendadiluce@gmail.com"
ANGELA_SALE = "sale_hf_angela_0101"


def angela_sale_record(**overrides):
    sale = {"id": ANGELA_SALE, "email": ANGELA, "price": 499, "currency": "usd",
            "product_id": "prod_reading_live", "product_permalink": "k-saju-voice",
            "short_product_id": "rdng01", "product_name": BUNDLE_NAME,
            "refunded": False, "disputed": False, "test": False}
    sale.update(overrides)
    return sale


def fake_gumroad(seen, sales):
    """Stand-in for httpx.AsyncClient: Gumroad's /v2/sales answers with `sales`."""
    class FakeResponse:
        status_code = 200
        content = b"{}"

        def json(self):
            return {"success": True, "sales": sales}

    class FakeClient:
        def __init__(self, *args, **kwargs):
            pass

        async def __aenter__(self):
            return self

        async def __aexit__(self, *exc):
            return False

        async def get(self, url, params=None, headers=None):
            seen.append((url, dict(params or {})))
            return FakeResponse()

    return FakeClient


def test_angela_case_retrieve_rebuilds_the_reading_and_closes_the_charm_page(client, live_like,
                                                                              monkeypatch):
    # The state the bug left behind: only a talisman order for her $4.99 sale.
    stray = live_like.store.create_talisman_order(sale_id=ANGELA_SALE, email=ANGELA,
                                                  amount_cents=499, currency="USD")
    assert live_like.store.get_by_order(ANGELA_SALE) is None
    assert client.get(f"/talisman-claim?token={stray['token']}").status_code == 200

    seen: list = []
    monkeypatch.setattr(live_like, "GUMROAD_ACCESS_TOKEN", "test-token")
    monkeypatch.setattr(live_like.httpx, "AsyncClient", fake_gumroad(seen, [angela_sale_record()]))

    page = client.post(RETRIEVE, data={"email": ANGELA})
    assert page.status_code == 200

    session = live_like.store.get_by_order(ANGELA_SALE)
    assert session and session["kind"] == "paid"
    assert session["amount_cents"] == 499 and session["email"] == ANGELA
    assert f"/start?token={session['token']}" in page.text
    # She is shown the reading; the charm page no longer appears.
    assert "/talisman-claim?token=" not in page.text
    order = live_like.store.get_talisman_by_order(ANGELA_SALE)
    assert order["status"] == "withdrawn"
    closed = client.get(f"/talisman-claim?token={stray['token']}")
    assert closed.status_code == 410 and "reading" in closed.text.lower()
    # Gumroad was asked for the sale list by address.
    assert seen and seen[0][0].endswith("/v2/sales") and seen[0][1].get("email") == ANGELA

    # A second lookup hands back the same session, never a second one.
    again = client.post(RETRIEVE, data={"email": ANGELA})
    assert f"/start?token={session['token']}" in again.text
    assert len(live_like.store.paid_sessions_for_email(ANGELA)) == 1


def test_a_resent_ping_for_that_sale_mints_the_reading_and_takes_back_the_charm(
        client, live_like):
    sale_id = "sale_hf_angela_resent"
    stray = live_like.store.create_talisman_order(sale_id=sale_id, email=ANGELA,
                                                  amount_cents=499, currency="USD")
    response = reading_ping(client, sale_id=sale_id, email=ANGELA)
    assert response.status_code == 200 and response.json().get("session")
    session = live_like.store.get_by_order(sale_id)
    assert session and session["kind"] == "paid" and session["amount_cents"] == 499
    assert live_like.store.get_talisman_by_order(sale_id)["status"] == "withdrawn"
    assert client.get(f"/talisman-claim?token={stray['token']}").status_code == 410
    # The thanks page for that sale no longer offers the charm page either.
    thanks = client.get(f"/thanks?sale_id={sale_id}")
    assert "/talisman-claim?token=" not in thanks.text


def test_a_real_charm_found_at_gumroad_never_mints_a_reading(client, live_like, monkeypatch):
    """A buyer of the $3.99 charm only: the API lookup must not hand out a reading."""
    seen: list = []
    charm_sale = {"id": "sale_hf_charm_api", "email": "charm@example.com", "price": 399,
                  "currency": "usd", "product_id": "prod_talisman_live",
                  "product_permalink": "k-saju-talisman", "short_product_id": "dqsmfy",
                  "product_name": TALISMAN_NAME, "refunded": False, "disputed": False,
                  "test": False}
    monkeypatch.setattr(live_like, "GUMROAD_ACCESS_TOKEN", "test-token")
    monkeypatch.setattr(live_like.httpx, "AsyncClient", fake_gumroad(seen, [charm_sale]))

    page = client.post(RETRIEVE, data={"email": "charm@example.com"})
    assert page.status_code == 200 and "/start?token=" not in page.text
    assert live_like.store.get_by_order("sale_hf_charm_api") is None
    assert seen, "Gumroad should have been asked"


def test_a_couple_set_found_at_gumroad_never_mints_a_reading(client, live_like, monkeypatch):
    seen: list = []
    couple_sale = {"id": "sale_hf_couple_api", "email": "couple@example.com", "price": 799,
                   "currency": "usd", "product_id": "prod_couple_live",
                   "product_permalink": "k-saju-couple-talisman", "short_product_id": "cpl01",
                   "product_name": COUPLE_NAME, "refunded": False, "disputed": False,
                   "test": False}
    monkeypatch.setattr(live_like, "GUMROAD_ACCESS_TOKEN", "test-token")
    monkeypatch.setattr(live_like.httpx, "AsyncClient", fake_gumroad(seen, [couple_sale]))
    page = client.post(RETRIEVE, data={"email": "couple@example.com"})
    assert page.status_code == 200 and "/start?token=" not in page.text
    assert live_like.store.get_by_order("sale_hf_couple_api") is None


def test_an_extension_found_at_gumroad_never_mints_a_reading(client, live_like, monkeypatch):
    seen: list = []
    ext_sale = {"id": "sale_hf_ext_api", "email": "ext@example.com", "price": 499,
                "currency": "usd", "product_id": "prod_ext_live",
                "product_permalink": "k-saju-extension", "short_product_id": "xjdsrh",
                "product_name": EXTENSION_NAME, "refunded": False, "disputed": False,
                "test": False}
    monkeypatch.setattr(live_like, "GUMROAD_ACCESS_TOKEN", "test-token")
    monkeypatch.setattr(live_like.httpx, "AsyncClient", fake_gumroad(seen, [ext_sale]))
    page = client.post(RETRIEVE, data={"email": "ext@example.com"})
    assert page.status_code == 200 and "/start?token=" not in page.text
    assert live_like.store.get_by_order("sale_hf_ext_api") is None


def test_a_reading_found_at_gumroad_is_still_recovered_without_any_local_row(client, live_like,
                                                                              monkeypatch):
    seen: list = []
    monkeypatch.setattr(live_like, "GUMROAD_ACCESS_TOKEN", "test-token")
    monkeypatch.setattr(live_like.httpx, "AsyncClient",
                        fake_gumroad(seen, [angela_sale_record(id="sale_hf_api_new", email="new@example.com")]))
    page = client.post(RETRIEVE, data={"email": "new@example.com"})
    session = live_like.store.get_by_order("sale_hf_api_new")
    assert session and session["kind"] == "paid" and session["amount_cents"] == 499
    assert f"/start?token={session['token']}" in page.text


def test_a_refunded_reading_at_gumroad_still_mints_nothing(client, live_like, monkeypatch):
    seen: list = []
    monkeypatch.setattr(live_like, "GUMROAD_ACCESS_TOKEN", "test-token")
    monkeypatch.setattr(live_like.httpx, "AsyncClient",
                        fake_gumroad(seen, [angela_sale_record(id="sale_hf_api_ref", email="ref@example.com",
                                                                refunded=True)]))
    page = client.post(RETRIEVE, data={"email": "ref@example.com"})
    assert page.status_code == 200 and "/start?token=" not in page.text
    assert live_like.store.get_by_order("sale_hf_api_ref") is None


def test_withdrawn_charm_is_not_offered_by_retrieve(live_like, client, monkeypatch):
    order = live_like.store.create_talisman_order(sale_id="sale_hf_w1", email="w@example.com",
                                                  amount_cents=499, currency="USD")
    live_like.store.withdraw_talisman("sale_hf_w1")
    # No Gumroad token: what is on record is all /retrieve has to go on.
    monkeypatch.setattr(live_like, "GUMROAD_ACCESS_TOKEN", "")
    page = client.post(RETRIEVE, data={"email": "w@example.com"})
    assert page.status_code == 200
    assert "/talisman-claim?token=" not in page.text
    assert live_like.store.get_talisman_by_token(order["token"])["status"] == "withdrawn"
