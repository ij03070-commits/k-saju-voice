"""Visit metering: the funnel is counted, crawlers are not, and nothing private is kept."""

from __future__ import annotations

import sqlite3

import pytest

HUMAN = {"user-agent": ("Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 "
                        "(KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36")}
BOT = {"user-agent": "Mozilla/5.0 (compatible; Googlebot/2.1; +http://www.google.com/bot.html)"}
GUMROAD_PING = "/api/webhook/gumroad"


def counters(app_module) -> dict[tuple[str, str], int]:
    """(event, route) -> count, read straight from the table."""
    with sqlite3.connect(app_module.store.DB_PATH) as conn:
        rows = conn.execute("SELECT name, path, count FROM events").fetchall()
    return {(row[0], row[1]): row[2] for row in rows}


def ping(**overrides) -> dict:
    body = {
        "sale_id": "sale_1", "seller_id": "seller_test", "product_id": "prod_test",
        "product_permalink": "ksaju", "product_name": "K-Saju · 5-minute voice reading",
        "email": "buyer@example.com", "price": "799", "currency": "usd",
        "test": "false", "refunded": "false", "resource_name": "sale",
    }
    body.update(overrides)
    return body


def mock_voice(monkeypatch, app_module):
    monkeypatch.setattr(app_module.realtime, "configured", lambda: True)

    async def fake_create(instructions, max_seconds=300, voice=None):
        return {"client_secret": "ek_test", "expires_at": 0, "model": "gpt-realtime-2.1",
                "voice": voice or "marin", "ttl_seconds": max_seconds + 180,
                "endpoint": "client_secrets"}

    monkeypatch.setattr(app_module.realtime, "create_client_secret", fake_create)


def test_the_landing_page_is_counted_once_per_visit(client, app_module):
    client.get("/", headers=HUMAN)
    client.get("/", headers=HUMAN)
    assert counters(app_module)[("view", "/")] == 2


def test_a_crawler_is_not_counted(client, app_module):
    client.get("/", headers=BOT)
    client.get("/", headers={"user-agent": "curl/8.5.0"})
    client.get("/", headers={"user-agent": ""})
    assert counters(app_module) == {}


def test_the_consultation_room_is_counted_separately_from_the_landing_page(client, app_module):
    client.get("/", headers=HUMAN)
    client.get("/demo", headers=HUMAN, follow_redirects=True)
    found = counters(app_module)
    assert found[("view", "/")] == 1
    assert found[("view", "/start")] == 1
    assert found[("demo_start", "/demo")] == 1


def test_the_free_chart_and_the_paid_room_are_on_the_funnel(client, app_module, monkeypatch,
                                                            birth_payload):
    client.post("/api/chart-preview", json={"birth": birth_payload}, headers=HUMAN)
    mock_voice(monkeypatch, app_module)
    token = app_module.store.create_session(kind="paid", email="mina@example.com")["token"]
    response = client.post("/api/consult/start",
                           json={"token": token, "birth": birth_payload}, headers=HUMAN)
    assert response.status_code == 200
    found = counters(app_module)
    assert found[("chart_preview", "/")] == 1
    assert found[("paid_start", "/start")] == 1


def test_a_free_demo_that_actually_plays_is_counted_as_a_demo_not_a_purchase(client, app_module,
                                                                            monkeypatch,
                                                                            birth_payload):
    mock_voice(monkeypatch, app_module)
    token = client.get("/demo", headers=HUMAN, follow_redirects=False).headers["location"]
    token = token.split("token=")[1]
    response = client.post("/api/consult/start", json={"token": token, "birth": birth_payload},
                           headers=HUMAN)
    assert response.status_code == 200
    found = counters(app_module)
    assert found[("demo_play", "/start")] == 1
    assert ("paid_start", "/start") not in found


def test_a_checkout_click_beacon_is_counted(client, app_module):
    response = client.post("/api/track", json={"event": "checkout_click"}, headers=HUMAN)
    assert response.status_code == 204
    assert counters(app_module)[("checkout_click", "/")] == 1


def test_the_beacon_refuses_anything_that_is_not_a_known_event(client, app_module):
    for name in ("", "purchase", "view", "../../etc/passwd", "checkout_clicks"):
        response = client.post("/api/track", json={"event": name}, headers=HUMAN)
        assert response.status_code == 204
    assert counters(app_module) == {}


def test_the_beacon_cannot_write_anything_a_visitor_typed(client, app_module):
    client.post("/api/track", json={"event": "checkout_click", "email": "buyer@example.com",
                                    "path": "/leak", "count": 9999}, headers=HUMAN)
    rows = counters(app_module)
    assert rows == {("checkout_click", "/"): 1}


def test_an_extension_checkout_click_is_counted(client, app_module, monkeypatch):
    monkeypatch.setattr(app_module, "GUMROAD_EXTENSION_URL",
                        "https://ijaydreamer66.gumroad.com/l/k-saju-extension")
    session = app_module.store.create_session(kind="paid", email="mina@example.com")
    app_module.store.save_birth(session["id"], {}, {"pillars": {}}, "Mina", "")
    response = client.post("/api/consult/extend/checkout", json={"session_id": session["id"]},
                           headers=HUMAN)
    assert response.status_code == 200
    assert counters(app_module)[("extend_checkout_click", "/start")] == 1


def test_a_payment_ping_is_counted_once_and_a_duplicate_does_not_add(client, app_module):
    client.post(GUMROAD_PING, data=ping(), headers=HUMAN)
    client.post(GUMROAD_PING, data=ping(), headers=HUMAN)
    assert counters(app_module).get(("pay_ping", "/checkout")) == 1


def test_an_extension_payment_ping_is_counted_apart_from_a_reading(client, app_module):
    session = app_module.store.create_session(kind="paid", email="buyer@example.com")
    body = ping(sale_id="sale_ext_1", product_id="", product_permalink="k-saju-extension",
                product_name="K-Saju extension", url_params={"ksession": session["id"]})
    client.post(GUMROAD_PING, data=body, headers=HUMAN)
    client.post(GUMROAD_PING, data=body, headers=HUMAN)      # at-least-once delivery
    found = counters(app_module)
    assert found[("extend_ping", "/start")] == 1
    assert ("pay_ping", "/checkout") not in found


def test_a_broken_counter_never_breaks_the_page(client, app_module, monkeypatch):
    def explode(*args, **kwargs):
        raise RuntimeError("disk full")

    monkeypatch.setattr(app_module.store, "record_event", explode)
    response = client.get("/", headers=HUMAN)
    assert response.status_code == 200
    assert "K·FORTUNE" in response.text


def test_only_a_counter_is_stored_about_a_visitor(app_module):
    import app
    client_headers = {"user-agent": "Mozilla/5.0 Chrome/131.0", "x-forwarded-for": "203.0.113.9"}
    from fastapi.testclient import TestClient
    with TestClient(app.app) as test_client:
        test_client.get("/", headers=client_headers)
    with sqlite3.connect(app_module.store.DB_PATH) as conn:
        columns = [row[1] for row in conn.execute("PRAGMA table_info(events)")]
    assert columns == ["day", "name", "path", "count", "updated_at"]
    with sqlite3.connect(app_module.store.DB_PATH) as conn:
        dump = " ".join(str(row) for row in conn.execute("SELECT * FROM events").fetchall())
    assert "203.0.113.9" not in dump and "Mozilla" not in dump and "buyer@" not in dump


def test_health_carries_the_anonymous_funnel(client, app_module):
    client.get("/", headers=HUMAN)
    client.post("/api/track", json={"event": "checkout_click"}, headers=HUMAN)
    data = client.get("/health").json()
    block = data["analytics"]
    assert block["anonymous"] is True
    assert block["today"]["home_views"] == 1
    assert block["today"]["checkout_clicks"] == 1
    assert block["last_days"]["paid_pings"] == 0
    # the counters are not the only thing /health reports; the old fields stay
    assert data["status"] == "ok" and "sessions" in data


def test_stats_needs_the_admin_token(client, app_module, monkeypatch):
    assert client.get("/stats").status_code == 503      # ADMIN_TOKEN unset here
    monkeypatch.setattr(app_module, "ADMIN_TOKEN", "s3cret")
    assert client.get("/stats").status_code == 403
    assert client.get("/stats?token=wrong").status_code == 403
    ok = client.get("/stats?token=s3cret&days=7")
    assert ok.status_code == 200
    payload = ok.json()
    assert payload["since"] and "funnel" in payload and "rows" in payload
