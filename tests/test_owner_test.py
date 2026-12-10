"""The owner's own free test readings (`/admin/free-test`).

The operator has to be able to try the paid five minutes and the free minute as
often as they like, free — and the visitors' numbers have to stay clean while
they do. These tests pin both halves: the way in is the admin token (and then a
cookie, so the token does not have to be typed again), a test session is a real
session with `is_test` set, and nothing it does lands in the counters, the demo
caps or the report sweeper.
"""

from __future__ import annotations

import sqlite3
from datetime import timedelta
from urllib.parse import parse_qs, urlsplit

import pytest

OWNER_TOKEN = "owner-test-token-123"


@pytest.fixture()
def owner(app_module, monkeypatch):
    monkeypatch.setattr(app_module, "ADMIN_TOKEN", OWNER_TOKEN)
    return OWNER_TOKEN


def mint(client, token=OWNER_TOKEN, **params):
    query = {"token": token, **params}
    return client.get("/admin/free-test", params=query, follow_redirects=False)


def token_from(response) -> str:
    location = response.headers["location"]
    return parse_qs(urlsplit(location).query)["token"][0]


def events(app_module) -> int:
    with sqlite3.connect(app_module.store.DB_PATH) as conn:
        return conn.execute("SELECT COUNT(*) FROM events").fetchone()[0]


def demo_hits(app_module) -> int:
    with sqlite3.connect(app_module.store.DB_PATH) as conn:
        return conn.execute("SELECT COUNT(*) FROM demo_hits").fetchone()[0]


# ---------------------------------------------------------------------------
# The way in
# ---------------------------------------------------------------------------

def test_the_path_is_closed_until_the_deployment_has_a_token(client, app_module, monkeypatch):
    monkeypatch.setattr(app_module, "ADMIN_TOKEN", "")
    assert client.get("/admin/free-test").status_code == 404
    assert client.get("/admin/free-test", params={"token": ""}).status_code == 404


def test_a_wrong_token_is_a_plain_404(client, owner):
    """Nothing says the path exists to someone who does not have the token."""
    assert mint(client, token="not-the-token").status_code == 404
    assert mint(client, token="").status_code == 404


def test_the_right_token_mints_a_paid_test_and_sends_them_into_the_room(client, app_module, owner):
    response = mint(client, kind="paid")
    assert response.status_code == 303
    location = response.headers["location"]
    assert location.startswith("/start?")
    session = app_module.store.get_by_token(token_from(response))
    assert session["kind"] == "paid"
    assert session["is_test"] == 1
    assert session["status"] == "issued"
    # Long enough to come back to, and no payment behind it.
    assert app_module.store.is_expired(session) is False
    assert not session.get("order_id")
    assert app_module.remaining_seconds(session) == 300


def test_the_minute_kind_mints_the_free_minute(client, app_module, owner):
    response = mint(client, kind="demo")
    session = app_module.store.get_by_token(token_from(response))
    assert session["kind"] == "demo"
    assert session["is_test"] == 1
    assert app_module.remaining_seconds(session) == 60


def test_the_cookie_is_the_pass_for_the_next_test(client, app_module, owner):
    first = mint(client)
    assert first.status_code == 303
    cookie = client.cookies.get(app_module.OWNER_COOKIE)
    assert cookie and cookie != owner                     # never the token itself
    # No token in the link, and this browser is still let in.
    again = client.get("/admin/free-test", follow_redirects=False)
    assert again.status_code == 303
    assert again.headers["location"] != first.headers["location"]
    # A different browser, without the cookie, is not.
    client.cookies.clear()
    assert client.get("/admin/free-test", follow_redirects=False).status_code == 404


def test_the_short_link_opens_the_same_room(client, app_module, owner):
    session = app_module.store.create_session(kind="paid", is_test=True)
    response = client.get(f"/r/{session['token']}", follow_redirects=False)
    assert response.status_code == 303
    assert response.headers["location"] == f"/start?token={session['token']}"


# ---------------------------------------------------------------------------
# The room the owner lands in
# ---------------------------------------------------------------------------

def test_the_test_room_opens_with_its_sample_date_already_filled(client, app_module, owner):
    response = mint(client, kind="paid")
    page = client.get(response.headers["location"]).text
    assert "testMode: true" in page
    assert '"dob": "1990-05-05"' in page
    # A paid test room waits for its button: no clock starts while they read.
    js = client.get("/static/consult.js").text
    assert "if (state.testMode) return;" in js


def test_the_test_ip_cap_is_bypassed_by_minting_again(client, app_module, owner):
    """The per-network demo cap is for strangers; the owner tests as often as they like."""
    for _ in range(4):
        assert mint(client, kind="demo").status_code == 303
    # And the ordinary demo door still counts nothing from these.
    assert demo_hits(app_module) == 0


# ---------------------------------------------------------------------------
# The numbers stay clean
# ---------------------------------------------------------------------------

def test_a_test_reading_is_not_counted_as_a_visitor(client, app_module, owner, monkeypatch,
                                                    birth_payload):
    async def fake_create(instructions, max_seconds=300, voice=None, modalities=None):
        return {"client_secret": "ek_test_123", "expires_at": 0, "model": "gpt-realtime-2.1",
                "voice": voice or "marin", "ttl_seconds": max_seconds + 180}
    monkeypatch.setattr(app_module.realtime, "configured", lambda: True)
    monkeypatch.setattr(app_module.realtime, "create_client_secret", fake_create)

    response = mint(client, kind="demo")
    token = token_from(response)
    client.get(response.headers["location"])           # opens the room
    started = client.post("/api/consult/start", json={"token": token, "birth": birth_payload})
    assert started.status_code == 200

    assert events(app_module) == 0                     # no view, no demo_start, no voice_start
    assert demo_hits(app_module) == 0                  # the day's demo supply untouched
    session = app_module.store.get_by_token(token)
    assert session["status"] == "started" and session["is_test"] == 1


def test_the_report_sweeper_leaves_a_test_reading_alone(app_module):
    """An owner test that goes quiet is not written up and not mailed."""
    watch_since = (app_module.store.now() - timedelta(days=30)).isoformat()
    abandoned = []
    for is_test in (False, True):
        session = app_module.store.create_session(kind="paid", is_test=is_test)
        app_module.store.claim_token(session["token"])
        app_module.store.save_birth(session["id"],
                                    {"year": 1990, "month": 5, "day": 5},
                                    {"four_pillars": "庚午 庚辰 庚午 癸未"}, "Owner", "")
        abandoned.append(session["id"])
    found = {row["id"] for row in app_module.store.abandoned_paid_sessions(
        idle_seconds=0, watch_since=watch_since, max_age_hours=72, limit=500)}
    assert abandoned[0] in found                       # a real buyer is picked up
    assert abandoned[1] not in found                   # the owner's test is not


def test_health_says_whether_the_owner_path_is_open(client, app_module, owner):
    payload = client.get("/health").json()
    assert payload["owner_test"]["configured"] is True
    assert payload["owner_test"]["path"] == "/admin/free-test"
