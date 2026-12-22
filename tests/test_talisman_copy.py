"""The 2027 K-부적 said so that a guest wants one — and wants to give one away.

The charm is the one part of a K-Saju set that is a keepsake: cut from one chart
and no other, sealed with the old wish that the year's heavy weather turns aside
and clear luck finds its way in, small enough to sit on a lock screen and to be
passed on to someone you love. These tests hold that voice where a buyer reads
it — the landing page, the end of the free minute, the paid report, the $3.99
page and its thank-you — and hold the line the law draws: the charm is offered
as a cultural keepsake, never as a promise, a cure, or a reason to be afraid.
"""

from __future__ import annotations

import html
import re
import uuid
from pathlib import Path

import pytest

from test_api import gumroad_ping

REPO = Path(__file__).resolve().parent.parent

TALISMAN_PERMALINK = "k-saju-talisman"
TALISMAN_NAME = "Custom Korean Saju Talisman Wallpaper (2027)"

# Words the charm's copy must never carry. The legal footers are allowed to say
# they are *not* advice and that no outcome is guaranteed; those sentences are
# dropped before the scan, so what is left is what the page is selling.
FORBIDDEN = ("guaranteed", "100%", "cure", "medical", "bad luck", "misfortune",
             "disaster", "curse", "beware", "will bring")
LEGAL = ("no outcome is guaranteed", "not medical", "not legal", "advice",
         "final sale", "refund", "no refunds",
         # The brand's own anti-fear line: it names the trick in order to refuse it.
         "sells you the cure", "sell fear here", "never a warning")


def flat(markup: str) -> str:
    text = re.sub(r"<[^>]+>", " ", markup)
    return re.sub(r"\s+", " ", html.unescape(text)).strip()


def assert_no_forbidden(text: str) -> None:
    low = text.lower()
    for word in FORBIDDEN:
        if word == "100%":
            assert word not in low, word
        else:
            assert not re.search(r"\b" + re.escape(word) + r"\b", low), word


def copy_sentences(page: str) -> str:
    """The page's saleable sentences, with the legal disclaimers taken out."""
    text = flat(page)
    kept = []
    for sentence in re.split(r"(?<=[.!?])\s+", text):
        low = sentence.lower()
        if any(phrase in low for phrase in LEGAL):
            continue
        kept.append(sentence)
    return " ".join(kept)


def slice_between(body: str, start: str, end: str) -> str:
    at = body.index(start)
    return body[at:body.index(end, at)]


def talisman_order(app_module, client, **overrides):
    body = dict(product_id="prod_talisman_copy", product_permalink=TALISMAN_PERMALINK,
                product_name=TALISMAN_NAME, price="399", currency="usd",
                email="gift@example.com", sale_id="sale_copy_" + uuid.uuid4().hex[:8])
    body.update(overrides)
    response = client.post("/api/webhook/gumroad", data=gumroad_ping(**body))
    assert response.status_code == 200 and response.json().get("talisman") is True
    return app_module.store.get_talisman_by_order(body["sale_id"])


# ---------------------------------------------------------------------------
# The landing page: only yours, and it turns the year's weight aside
# ---------------------------------------------------------------------------

def test_the_landing_says_the_charm_is_only_mine(client):
    page = client.get("/").text
    preview = flat(slice_between(page, 'class="talisman-preview"', "</section>"))
    assert "Only yours" in preview
    assert "cut from your chart and from no other" in preview
    assert "ancient energy" in preview
    # The old wish the charm carries, said without a promise attached to it.
    assert "heavy weather" in preview and "clear luck" in preview
    assert "no two are the same" in preview


def test_the_landing_offers_the_charm_as_a_gift(client):
    page = client.get("/").text
    preview = flat(slice_between(page, 'class="talisman-preview"', "</section>"))
    assert "the old kind of gift" in preview
    assert "Don't keep it only for yourself" in preview
    assert "pass it on to your partner or to someone you love" in preview


def test_the_hook_reward_carries_the_same_wish(client):
    body = client.get("/").text
    hook = flat(slice_between(body, 'class="hook" id="hook"', '</form>'))
    assert "cut for your chart alone" in hook or "cut from your chart alone" in hook
    assert "2027's heavy weather aside" in hook and "clear luck" in hook


# ---------------------------------------------------------------------------
# The end of the free minute and the paid report
# ---------------------------------------------------------------------------

def test_the_free_minute_ends_on_the_same_voice(client):
    token = client.get("/demo-room?mode=chat&dob=1990-05-14", follow_redirects=False).headers["location"].split("token=")[1].split("&")[0]
    page = client.get("/start?token=" + token).text
    room = flat(page)
    assert "the old wish" in room and "heavy weather" in room
    assert "the old kind of gift" in room
    assert "someone you love" in room


def _open_paid_room(client, app_module, monkeypatch, birth_payload):
    monkeypatch.setattr(app_module.realtime, "configured", lambda: True)

    async def fake_create(instructions, max_seconds=300, voice=None, modalities=None,
                          create_response=False):
        return {"client_secret": "ek_test_copy", "expires_at": 0,
                "model": "gpt-realtime-2.1", "voice": voice or "marin",
                "ttl_seconds": max_seconds + 180, "endpoint": "client_secrets"}
    monkeypatch.setattr(app_module.realtime, "create_client_secret", fake_create)

    async def fake_report(chart, transcript, reader=None):
        return {"headline": "quiet metal", "summary": "A chart of quiet metal",
                "sections": [{"heading": "Your Four Pillars", "body": "MODEL-PILLARS"}],
                "generated_by": "model"}
    monkeypatch.setattr(app_module.realtime, "generate_report", fake_report)

    session = app_module.store.create_session(kind="paid", email="copy@example.com",
                                              order_id="sale_copy_" + uuid.uuid4().hex[:8])
    started = client.post("/api/consult/start",
                          json={"token": session["token"], "name": "Mina", "birth": birth_payload})
    assert started.status_code == 200
    return started.json()["session_id"]


def test_the_paid_report_keeps_the_charm_only_mine_and_offers_a_second_as_a_gift(
        client, app_module, monkeypatch, birth_payload):
    session_id = _open_paid_room(client, app_module, monkeypatch, birth_payload)
    finished = client.post("/api/consult/finish", json={
        "session_id": session_id,
        "turns": [{"role": "seeker", "text": "I keep hitting the same wall at work."}],
        "duration_sec": 240,
    })
    assert finished.status_code == 200
    page = client.get(finished.json()["url"]).text
    charm = flat(slice_between(page, 'id="part-talisman"', 'class="report-actions"'))
    assert "Only yours" in charm
    assert "cut for this chart and for no other" in charm
    assert "heavy weather" in charm and "clear luck" in charm
    # The gift is a door, not just a sentiment: the $3.99 page for one more charm.
    assert "Gift one" in charm and "$3.99" in charm
    assert "/l/k-saju-talisman" in page


def test_the_free_report_promises_the_gift_in_the_same_voice(client, app_module,
                                                             monkeypatch, birth_payload):
    monkeypatch.setattr(app_module.realtime, "configured", lambda: True)

    async def fake_create(instructions, max_seconds=300, voice=None, modalities=None,
                          create_response=False):
        return {"client_secret": "ek_test_copy", "expires_at": 0,
                "model": "gpt-realtime-2.1", "voice": voice or "marin",
                "ttl_seconds": max_seconds + 180, "endpoint": "client_secrets"}
    monkeypatch.setattr(app_module.realtime, "create_client_secret", fake_create)

    token = client.get("/demo-room?mode=chat&dob=1990-05-14", follow_redirects=False).headers["location"].split("token=")[1].split("&")[0]
    started = client.post("/api/consult/start",
                          json={"token": token, "name": "Mina", "birth": birth_payload}).json()
    finished = client.post("/api/consult/finish", json={
        "session_id": started["session_id"],
        "turns": [{"role": "seeker", "text": "Will 2027 be lighter?"}],
        "duration_sec": 60,
    })
    assert finished.status_code == 200
    page = client.get(finished.json()["url"]).text
    promise = flat(slice_between(page, 'class="talisman-promise"', "</section>"))
    assert "heavy weather" in promise and "clear luck" in promise
    assert "the old kind of gift" in promise


# ---------------------------------------------------------------------------
# The $3.99 charm on its own: the page, its thanks and its gift
# ---------------------------------------------------------------------------

def test_the_standalone_page_explains_the_wish_and_how_to_give_it(client, app_module):
    order = talisman_order(app_module, client)
    page = client.get(f"/talisman-claim?token={order['token']}").text
    text = flat(page)
    assert "Only yours" in text
    assert "ancient energy" in text
    assert "heavy weather" in text and "clear luck" in text
    # A gift buyer is told whose chart to enter, and that nothing of theirs is printed.
    assert "Giving it to someone you love" in text
    assert "their" in text and "nothing of theirs is printed on it" in text


def test_the_made_page_hands_over_the_charm_and_a_way_to_gift_one(client, app_module):
    order = talisman_order(app_module, client)
    client.post("/talisman-claim", data={"token": order["token"], "birth_date": "1990-05-05",
                                         "birth_time": "14:30", "gender": "female",
                                         "calendar": "solar", "wish": "A quieter year."},
                follow_redirects=False)
    page = client.get(f"/talisman-claim?token={order['token']}").text
    text = flat(page)
    assert "Your talisman is made" in text
    assert "Only yours" in text and "no second copy of it anywhere" in text
    assert "Gift one" in text and "$3.99" in text
    assert "/l/k-saju-talisman" in page


def test_the_talisman_thank_you_says_what_the_charm_is(client, app_module):
    order = talisman_order(app_module, client, sale_id="sale_copy_thanks")
    page = client.get("/thanks?sale_id=sale_copy_thanks").text
    text = flat(page)
    assert "One sheet, one chart, and no second copy of it anywhere" in text
    assert "heavy weather" in text and "clear luck" in text


# ---------------------------------------------------------------------------
# The line the copy may not cross
# ---------------------------------------------------------------------------

@pytest.mark.parametrize("path", ["/", "/demo-room"])
def test_no_page_sells_a_promise_or_a_fear(client, path):
    page = client.get(path, follow_redirects=True).text
    assert_no_forbidden(copy_sentences(page))


def test_the_talisman_pages_sell_no_promise_or_fear(client, app_module):
    order = talisman_order(app_module, client, sale_id="sale_copy_line")
    form_page = client.get(f"/talisman-claim?token={order['token']}").text
    assert_no_forbidden(copy_sentences(form_page))

    client.post("/talisman-claim", data={"token": order["token"], "birth_date": "1990-05-05",
                                         "calendar": "solar", "wish": "Stillness."},
                follow_redirects=False)
    made_page = client.get(f"/talisman-claim?token={order['token']}").text
    # The footer's legal line is the only place those words may stand.
    body = made_page.split("<footer", 1)[0]
    assert_no_forbidden(copy_sentences(body))
