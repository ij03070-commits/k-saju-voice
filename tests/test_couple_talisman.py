"""The $7.99 couple set, and the four wishes a charm can be cut for.

Two products now stand beside the reading: one charm at $3.99 and two charms at
$7.99, one for each chart, sealed with one shared wish. These tests pin what has
to stay true for both:

* a couple sale never mints a reading and never a single charm, and a single
  charm, a reading or an extension sale is never taken for the pair;
* the couple page asks for two people's details, draws two charms from the two
  charts, reads the pair with the engine's own compatibility, and prints neither
  birth date nor four pillars;
* the purpose chosen (bond, wealth, exam, peace) is the only thing a buyer picks
  and it is pressed into the second seal, never a promise of an outcome.
"""

from __future__ import annotations

import html
import json
import re
import uuid

import pytest

import saju
import talisman

from test_api import gumroad_ping, post_ping

COUPLE_PERMALINK = "k-saju-couple-talisman"
COUPLE_NAME = "Custom Korean Couple Talisman Set (2027)"
COUPLE_PRODUCT_ID = "prod_couple_test"
TALISMAN_PERMALINK = "k-saju-talisman"
TALISMAN_NAME = "Custom Korean Saju Talisman Wallpaper (2027)"

CLAIM_A = {"date_a": "1990-05-05", "time_a": "14:30", "gender_a": "female", "calendar_a": "solar"}
CLAIM_B = {"date_b": "1988-11-02", "time_b": "07:10", "gender_b": "male", "calendar_b": "solar"}


def couple_ping(client, **overrides):
    body = dict(product_id=COUPLE_PRODUCT_ID, product_permalink=COUPLE_PERMALINK,
                product_name=COUPLE_NAME, price="799", currency="usd",
                email="couple@example.com", sale_id="sale_C_" + uuid.uuid4().hex[:8])
    body.update(overrides)
    return client.post("/api/webhook/gumroad", data=gumroad_ping(**body))


def single_ping(client, **overrides):
    body = dict(product_id="prod_talisman_test", product_permalink=TALISMAN_PERMALINK,
                product_name=TALISMAN_NAME, price="399", currency="usd",
                email="one@example.com", sale_id="sale_S_" + uuid.uuid4().hex[:8])
    body.update(overrides)
    return client.post("/api/webhook/gumroad", data=gumroad_ping(**body))


def couple_order(app_module, client, **overrides):
    sale_id = overrides.get("sale_id") or "sale_couple_" + uuid.uuid4().hex[:8]
    response = couple_ping(client, sale_id=sale_id, **{k: v for k, v in overrides.items()
                                                      if k != "sale_id"})
    assert response.status_code == 200 and response.json().get("couple") is True
    order = app_module.store.get_talisman_by_order(sale_id)
    assert order, "the couple sale should have created its own row"
    return order


def claim(client, order, **overrides):
    data = {"token": order["token"], **CLAIM_A, **CLAIM_B,
            "wish": "A steady year, and the two of us still laughing."}
    data.update(overrides)
    return client.post("/talisman-claim", data=data, follow_redirects=False)


# ---------------------------------------------------------------------------
# The webhook: two charms are their own sale
# ---------------------------------------------------------------------------

def test_a_couple_sale_opens_two_charms_and_never_a_reading(client, app_module):
    order = couple_order(app_module, client, sale_id="sale_cpl1")
    assert order["kind"] == "couple" and order["amount_cents"] == 799
    assert order["status"] == "issued"
    # Nothing of the reading side was touched, and no single charm was minted.
    assert app_module.store.get_by_order("sale_cpl1") is None
    singles = [row for row in app_module.store.talisman_orders_for_email("couple@example.com")
               if row["sale_id"] == "sale_cpl1"]
    assert len(singles) == 1 and singles[0]["kind"] == "couple"

    page = client.get(f"/talisman-claim?token={order['token']}")
    assert page.status_code == 200
    assert "Two charts, two charms, one wish" in page.text
    assert 'name="date_a"' in page.text and 'name="date_b"' in page.text


def test_a_couple_sale_is_idempotent_on_the_sale_id(client, app_module):
    first = couple_order(app_module, client, sale_id="sale_cpl2")
    again = couple_ping(client, sale_id="sale_cpl2")
    assert again.status_code == 200
    assert again.json().get("duplicate") is True and again.json().get("order") == first["id"]


def test_the_couple_set_is_read_by_its_own_marks(client, app_module):
    is_couple = app_module.is_couple_talisman_ping
    assert is_couple(COUPLE_PRODUCT_ID, "", {}, product_name=COUPLE_NAME) is True
    assert is_couple("", COUPLE_PERMALINK, {}) is True
    assert is_couple("", "", {}, product_name=COUPLE_NAME) is True
    assert is_couple("", "", {"kcouple": "1"}) is True
    # A single charm, a reading or an extension is never the pair.
    assert is_couple("prod_talisman_test", TALISMAN_PERMALINK, {}) is False
    assert is_couple("prod_test", "", {}) is False
    assert is_couple("", "k-saju-talisman", {}) is False


def test_a_couple_name_is_never_read_as_one_charm(client, app_module):
    # The couple product's name carries the word "talisman" too: the pair is ruled
    # out first, so the single product never claims it.
    assert app_module.is_talisman_ping("", COUPLE_PERMALINK, {}, product_name=COUPLE_NAME) is False
    assert app_module.is_talisman_ping("prod_couple_test", "", {}, product_name=COUPLE_NAME) is False
    response = client.post("/api/webhook/gumroad", data=gumroad_ping(
        sale_id="sale_cpl3", product_id="", product_permalink=COUPLE_PERMALINK,
        product_name=COUPLE_NAME, price="799"))
    assert response.status_code == 200
    assert response.json().get("couple") is True and "talisman" not in response.json()
    order = app_module.store.get_talisman_by_order("sale_cpl3")
    assert order["kind"] == "couple"


def test_a_single_charm_sale_does_not_open_the_couple_page(client, app_module):
    response = single_ping(client, sale_id="sale_cpl4")
    assert response.status_code == 200 and response.json().get("talisman") is True
    order = app_module.store.get_talisman_by_order("sale_cpl4")
    assert order["kind"] == "single"
    page = client.get(f"/talisman-claim?token={order['token']}").text
    assert "Two charts, two charms, one wish" not in page
    assert 'name="date_b"' not in page


def test_a_reading_sale_is_still_a_reading(client, app_module):
    response = client.post("/api/webhook/gumroad", data=gumroad_ping(
        sale_id="sale_cpl5", product_id="prod_test", product_permalink="k-saju-voice",
        product_name="K-Saju · 5-minute voice reading", price="499"))
    assert response.status_code == 200 and response.json().get("session")
    assert app_module.store.get_talisman_by_order("sale_cpl5") is None


def test_a_refund_closes_both_charms(client, app_module):
    order = couple_order(app_module, client, sale_id="sale_cpl6")
    refund = couple_ping(client, sale_id="sale_cpl6", refunded="true", resource_name="refund")
    assert refund.status_code == 200 and refund.json()["talisman_revoked"] is True
    assert client.get(f"/talisman-claim?token={order['token']}").status_code == 410


# ---------------------------------------------------------------------------
# The couple page: two charts, two charms, one read between them
# ---------------------------------------------------------------------------

def payloads(page: str) -> tuple[dict, dict]:
    mine = page.split('id="talismanMineJson">', 1)[1].split("</script>", 1)[0]
    partner = page.split('id="talismanPartnerJson">', 1)[1].split("</script>", 1)[0]
    return json.loads(mine), json.loads(partner)


def test_the_couple_page_draws_two_charms_from_two_charts(client, app_module):
    order = couple_order(app_module, client, sale_id="sale_cpl7")
    posted = claim(client, order)
    assert posted.status_code == 303 and "token=" in posted.headers["location"]

    page = client.get(posted.headers["location"]).text
    assert "Your two talismans are made" in page
    assert "Save mine" in page and "Save my partner’s" in page
    assert "A steady year, and the two of us still laughing." in page

    mine, partner = payloads(page)
    assert mine["glyph"] != partner["glyph"] or mine["element_key"] != partner["element_key"]
    assert mine["couple"] is True and partner["couple"] is True
    assert mine["wish_title"] == partner["wish_title"] == "Eternal Love & Bond · two charts"
    assert mine["breath_label"] == "The month you both breathe again"
    assert mine["wish_hanja"] == partner["wish_hanja"] == "緣"

    stored = app_module.store.get_talisman_by_token(order["token"])
    assert stored["status"] == "claimed" and stored["kind"] == "couple"
    assert stored["chart"]["day_master"]["stem"] and stored["partner_chart"]["day_master"]["stem"]
    assert stored["compat"]["harmony"]["score"] >= 20
    assert stored["talisman_type"] == "love"


def test_the_shared_month_is_the_one_that_opens_for_both(client, app_module):
    order = couple_order(app_module, client, sale_id="sale_cpl8")
    claim(client, order)
    page = client.get(f"/talisman-claim?token={order['token']}").text
    mine, partner = payloads(page)
    compat = saju.build_compatibility(
        app_module.store.get_talisman_by_token(order["token"])["chart"],
        app_module.store.get_talisman_by_token(order["token"])["partner_chart"])
    best = compat["months"]["best"]
    if best:
        assert mine["breath"] == partner["breath"]
        assert best["animal"] in mine["breath"]
    # The page's own line is the pair's, and no four pillars reach the page.
    assert compat["one_line"][:24] in page
    assert app_module.store.get_talisman_by_token(order["token"])["chart"]["four_pillars"] not in page
    assert "1990" not in mine.__repr__() and "1988" not in partner.__repr__()


def test_neither_birth_date_is_printed_on_either_charm(client, app_module):
    order = couple_order(app_module, client, sale_id="sale_cpl9")
    claim(client, order)
    page = client.get(f"/talisman-claim?token={order['token']}").text
    mine, partner = payloads(page)
    for made in (mine, partner):
        text = json.dumps(made, ensure_ascii=False)
        assert "1990" not in text and "1988" not in text
        assert "05-05" not in text and "11-02" not in text


def test_either_set_of_details_can_be_corrected(client, app_module):
    order = couple_order(app_module, client, sale_id="sale_cplA")
    claim(client, order)
    fixed = claim(client, order, date_b="1989-01-20", time_b="03:00")
    assert fixed.status_code == 303
    stored = app_module.store.get_talisman_by_token(order["token"])
    assert stored["partner_birth"]["year"] == 1989 and stored["partner_birth"]["hour"] == 3


def test_a_bad_second_date_says_which_person(client, app_module):
    order = couple_order(app_module, client, sale_id="sale_cplB")
    bad = claim(client, order, date_b="November 2")
    assert bad.status_code == 400
    assert "Person 2" in bad.text and "YYYY-MM-DD" in bad.text
    assert app_module.store.get_talisman_by_token(order["token"])["status"] == "issued"


def test_the_couple_set_is_cut_for_the_bond_by_default(client, app_module):
    order = couple_order(app_module, client, sale_id="sale_cplC")
    page = client.get(f"/talisman-claim?token={order['token']}").text
    chosen = re.findall(r'name="talisman_type" value="(\w+)"[^>]*checked', page)
    assert chosen == ["love"]


def test_the_couple_set_can_be_cut_for_another_wish(client, app_module):
    order = couple_order(app_module, client, sale_id="sale_cplD")
    assert claim(client, order, talisman_type="wealth").status_code == 303
    page = client.get(f"/talisman-claim?token={order['token']}").text
    mine, partner = payloads(page)
    assert mine["wish_hanja"] == partner["wish_hanja"] == "財"
    assert "Wealth & Opportunity · two charts" == mine["wish_title"]
    assert app_module.store.get_talisman_by_token(order["token"])["talisman_type"] == "wealth"


# ---------------------------------------------------------------------------
# The doors around it: /thanks, /retrieve, /health
# ---------------------------------------------------------------------------

def test_thanks_hands_over_the_couple_page(client, app_module):
    couple_order(app_module, client, sale_id="sale_cplE")
    page = client.get("/thanks?sale_id=sale_cplE").text
    assert "Your two talismans are one step away" in page
    assert "Make our two talismans" in page and "/talisman-claim?token=" in page
    assert "$7.99" in page


def test_retrieve_finds_the_two_charms(client, app_module):
    couple_order(app_module, client, sale_id="sale_cplF", email="pair@example.com")
    page = client.post("/retrieve", data={"email": "pair@example.com"}).text
    assert "Open your two 2027 talismans" in page


def test_health_reports_the_couple_set_and_every_wish(client):
    block = client.get("/health").json()["talisman"]
    assert block["purposes"] == list(talisman.WISH_TYPE_ORDER)
    couple = block["couple"]
    assert couple["price"] == "$7.99" and couple["talismans"] == 2
    assert couple["slug"] == "k-saju-couple-talisman"
    assert couple["claim_path"] == "/talisman-claim"


# ---------------------------------------------------------------------------
# The four wishes
# ---------------------------------------------------------------------------

def test_a_charm_is_cut_for_the_wish_that_was_chosen(birth_payload):
    chart = saju.build_chart(saju.BirthInput.from_dict(dict(birth_payload)))
    default = talisman.build_talisman(chart)
    assert default["wish_type"] == "love" and default["wish_hanja"] == "緣"
    for key, hanja in (("love", "緣"), ("wealth", "財"), ("success", "成"), ("protection", "安"),
                       ("blessing", "福")):
        made = talisman.build_talisman(chart, wish_for=key)
        assert made["wish_type"] == key and made["wish_hanja"] == hanja
        # The chart still decides everything else: same seal, same sheet, same line.
        assert made["glyph"] == default["glyph"] == chart["day_master"]["hanja"]
        assert made["line"] == default["line"]
    assert talisman.build_talisman(chart, wish_for="lottery")["wish_type"] == "love"


def test_every_wish_is_a_gift_and_never_a_promise(client):
    page = html.unescape(client.get("/").text)
    for entry in talisman.wish_type_list():
        assert entry["title"] in page
    assert "Couple Set · $7.99 (2 talismans)" in page
    assert "/l/k-saju-couple-talisman" in page


def test_the_standalone_page_offers_the_four_wishes_and_the_pair(client, app_module):
    order = single_ping(client, sale_id="sale_S1").json()
    stored = app_module.store.get_talisman_by_token(
        app_module.store.get_talisman_by_order("sale_S1")["token"])
    page = html.unescape(client.get(f"/talisman-claim?token={stored['token']}").text)
    for entry in talisman.wish_type_list():
        assert entry["title"] in page
    assert order.get("ok") is True

    # Once the charm is made, the pair is offered beside the single gift.
    client.post("/talisman-claim", data={"token": stored["token"], "birth_date": "1990-05-05",
                                         "calendar": "solar", "time_unknown": "1"},
                follow_redirects=False)
    made_page = html.unescape(client.get(f"/talisman-claim?token={stored['token']}").text)
    assert "Couple Set · $7.99 (2 talismans)" in made_page
    assert "/l/k-saju-couple-talisman" in made_page


def test_the_chosen_wish_is_kept_and_shown_on_the_made_page(client, app_module):
    single_ping(client, sale_id="sale_S2")
    order = app_module.store.get_talisman_by_order("sale_S2")
    client.post("/talisman-claim", data={"token": order["token"], "birth_date": "1990-05-05",
                                         "birth_time": "14:30", "calendar": "solar",
                                         "gender": "female", "talisman_type": "success",
                                         "wish": "For the exam room to feel quiet."},
                follow_redirects=False)
    page = client.get(f"/talisman-claim?token={order['token']}").text
    made = json.loads(page.split('id="talismanJson">', 1)[1].split("</script>", 1)[0])
    assert made["wish_type"] == "success" and made["wish_hanja"] == "成"
    assert "Exam & Career Triumph" in html.unescape(page)
    assert app_module.store.get_talisman_by_token(order["token"])["talisman_type"] == "success"
