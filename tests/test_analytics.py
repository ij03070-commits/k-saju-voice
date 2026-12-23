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

    async def fake_create(instructions, max_seconds=300, voice=None, modalities=None, create_response=False):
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
    client.get("/demo-room?mode=chat&dob=1990-05-14", headers=HUMAN, follow_redirects=True)
    found = counters(app_module)
    assert found[("view", "/")] == 1
    assert found[("view", "/start")] == 1
    assert found[("demo_start", "/demo-room")] == 1


def test_the_demo_link_is_counted_as_a_demo_start(client, app_module):
    """The free typed preview's door is on the funnel: one demo_start, one view.

    Nothing is issued for a crawler that stops at the redirect, and the room it
    points at is counted separately from the landing page.
    """
    first = client.get("/demo?mode=chat&dob=1990-05-14", headers=HUMAN, follow_redirects=False)
    assert first.status_code == 303
    client.get("/demo?mode=chat&dob=1990-05-14", headers=HUMAN, follow_redirects=True)
    found = counters(app_module)
    assert found[("demo_start", "/demo-room")] == 2
    assert found[("view", "/start")] == 1
    assert ("view", "/") not in found
    assert app_module.store.demo_hits_today("0.0.0.0")[0] == 2   # two doors, two sessions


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
    token = client.get("/demo-room?mode=chat&dob=1990-05-14", headers=HUMAN, follow_redirects=False).headers["location"]
    token = token.split("token=")[1].split("&")[0]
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
    assert "K·SAJU" in response.text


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


# --- arrival sources (referrer / utm_source) --------------------------------
# What a row keeps is one short name — never the URL, its path or its query.

def refs(app_module) -> dict[str, int]:
    return {name.split("ref:", 1)[1]: count
            for (name, _path), count in counters(app_module).items() if name.startswith("ref:")}


def test_a_visit_from_quora_is_counted_under_the_quora_name(client, app_module):
    headers = dict(HUMAN, referer="https://www.quora.com/What-is-Korean-saju/answer/1?share=1")
    client.get("/", headers=headers)
    assert refs(app_module) == {"quora.com": 1}


def test_short_links_and_subdomains_fold_into_one_name(client, app_module):
    for referer, expected in (
        ("https://t.co/abc123", "t.co"),
        ("https://m.youtube.com/watch?v=1", "youtube.com"),
        ("https://youtu.be/abc", "youtube.com"),
        ("https://l.facebook.com/l.php?u=1", "facebook.com"),
        ("https://old.reddit.com/r/saju/", "reddit.com"),
        ("https://www.google.co.kr/search?q=k-fortune", "google.com"),
        ("https://news.ycombinator.com/item?id=1", "news.ycombinator.com"),
        ("https://blog.example.co.uk/post", "example.co.uk"),
        ("https://fazier.com/launches/k-fortune", "fazier.com"),
        ("https://neeed.directory/item/1", "neeed.directory"),
    ):
        client.get("/", headers=dict(HUMAN, referer=referer))
    found = refs(app_module)
    assert found["t.co"] == 1 and found["youtube.com"] == 2 and found["facebook.com"] == 1
    assert found["reddit.com"] == 1 and found["google.com"] == 1
    assert found["news.ycombinator.com"] == 1 and found["example.co.uk"] == 1
    assert found["fazier.com"] == 1 and found["neeed.directory"] == 1
    assert len(found) == 9               # youtu.be and m.youtube.com are one source


def test_a_utm_source_wins_over_the_referrer_and_uses_the_same_names(client, app_module):
    client.get("/", headers=HUMAN)                                   # no referrer at all
    client.get("/?utm_source=Reddit", headers=dict(HUMAN, referer="https://www.google.com/"))
    client.get("/?utm_source=quora.com", headers=HUMAN)
    found = refs(app_module)
    assert found == {"direct": 1, "reddit.com": 1, "quora.com": 1}


def test_a_utm_source_is_shortened_to_safe_characters(client, app_module):
    client.get("/?utm_source=" + "A" * 60, headers=HUMAN)
    client.get("/?utm_source=News%20Letter%21%3Cscript%3E", headers=HUMAN)
    client.get("/?utm_source=%ED%95%9C%EA%B5%AD", headers=HUMAN)   # no usable utm
    found = refs(app_module)
    assert "a" * 32 in found
    assert "newsletterscript" in found
    assert all(len(name) <= 32 for name in found)
    assert all(set(name) <= set("abcdefghijklmnopqrstuvwxyz0123456789.-") for name in found)


def test_a_visit_with_no_referrer_is_direct(client, app_module):
    client.get("/", headers=HUMAN)
    assert refs(app_module) == {"direct": 1}


def test_our_own_pages_are_not_an_arrival_source(client, app_module):
    client.get("/", headers=dict(HUMAN, referer="https://example.test/start?token=abc"))
    client.get("/", headers=dict(HUMAN, referer="http://testserver/report/rep_1"))
    assert refs(app_module) == {}            # the page view itself is still counted
    assert counters(app_module) == {("view", "/"): 2}


def test_a_crawler_adds_no_arrival_source(client, app_module):
    client.get("/", headers=dict(BOT, referer="https://www.quora.com/x"))
    client.get("/", headers={"user-agent": "curl/8.5.0", "referer": "https://t.co/x"})
    assert counters(app_module) == {}


def test_only_the_short_name_survives_never_the_url(client, app_module):
    client.get("/", headers=dict(HUMAN,
                                 referer="https://www.quora.com/Who-is-Master-Haneul?uid=secret123"))
    with sqlite3.connect(app_module.store.DB_PATH) as conn:
        dump = " ".join(str(row) for row in conn.execute("SELECT * FROM events").fetchall())
    assert "quora.com" in dump
    assert "secret123" not in dump and "Master-Haneul" not in dump and "https" not in dump


def test_health_shows_the_top_arrival_sources(client, app_module):
    client.get("/", headers=dict(HUMAN, referer="https://www.quora.com/a"))
    client.get("/", headers=dict(HUMAN, referer="https://t.co/b"))
    client.get("/", headers=HUMAN)
    block = client.get("/health").json()["analytics"]
    assert block["today"]["referrers"] == {"direct": 1, "quora.com": 1, "t.co": 1}
    assert block["last_days"]["referrers"]["quora.com"] == 1
    assert block["today"]["home_views"] == 3          # the funnel is still there


def test_a_broken_counter_never_breaks_the_page(client, app_module, monkeypatch):
    def explode(*args, **kwargs):
        raise RuntimeError("disk full")

    monkeypatch.setattr(app_module.store, "record_event", explode)
    response = client.get("/", headers=dict(HUMAN, referer="https://www.quora.com/a"))
    assert response.status_code == 200
    assert "K·SAJU" in response.text


# --- chat vs voice ----------------------------------------------------------
# Which door a reading was opened through, and how much of it was typed. The
# same rule holds: one count per step, no text, no identity.

def test_a_reading_is_counted_as_chat_or_voice_by_how_it_was_opened(client, app_module,
                                                                    monkeypatch, birth_payload):
    mock_voice(monkeypatch, app_module)
    for mode in ("chat", "voice"):
        token = app_module.store.create_session(kind="paid", email="mina@example.com")["token"]
        response = client.post("/api/consult/start",
                               json={"token": token, "birth": birth_payload, "entry_mode": mode},
                               headers=HUMAN)
        assert response.status_code == 200
    found = counters(app_module)
    assert found[("chat_start", "/start")] == 1
    assert found[("voice_start", "/start")] == 1
    assert found[("paid_start", "/start")] == 2      # the old funnel step is untouched


def test_a_start_with_no_mode_reads_as_the_rooms_default_voice(client, app_module, monkeypatch,
                                                               birth_payload):
    mock_voice(monkeypatch, app_module)
    token = app_module.store.create_session(kind="paid", email="mina@example.com")["token"]
    client.post("/api/consult/start", json={"token": token, "birth": birth_payload}, headers=HUMAN)
    token = app_module.store.create_session(kind="paid", email="mina@example.com")["token"]
    client.post("/api/consult/start",
                json={"token": token, "birth": birth_payload, "entry_mode": "nonsense"},
                headers=HUMAN)
    found = counters(app_module)
    assert found[("voice_start", "/start")] == 2
    assert ("chat_start", "/start") not in found


def test_a_start_that_fails_counts_no_door(client, app_module, birth_payload):
    response = client.post("/api/consult/start",
                           json={"token": "not-a-token", "birth": birth_payload, "entry_mode": "chat"},
                           headers=HUMAN)
    assert response.status_code == 404
    assert counters(app_module) == {}


def test_a_crawler_opening_the_room_adds_no_door(client, app_module, monkeypatch, birth_payload):
    mock_voice(monkeypatch, app_module)
    token = app_module.store.create_session(kind="paid", email="mina@example.com")["token"]
    client.post("/api/consult/start",
                json={"token": token, "birth": birth_payload, "entry_mode": "chat"}, headers=BOT)
    assert counters(app_module) == {}


def test_a_typed_message_is_counted_on_the_beacon(client, app_module):
    for _ in range(3):
        response = client.post("/api/track", json={"event": "chat_messages"}, headers=HUMAN)
        assert response.status_code == 204
    assert counters(app_module) == {("chat_messages", "/start"): 3}


def test_a_long_chat_is_counted_past_the_click_ceiling(client, app_module):
    # A five-minute reading can hold more messages than a visitor presses buy
    # buttons; the click ceiling must not cut the chat short.
    for _ in range(35):
        client.post("/api/track", json={"event": "chat_messages"}, headers=HUMAN)
    assert counters(app_module)[("chat_messages", "/start")] == 35
    # the click bucket still has its own, unchanged ceiling
    for _ in range(31):
        client.post("/api/track", json={"event": "checkout_click"}, headers=HUMAN)
    assert counters(app_module)[("checkout_click", "/")] == 30


def test_a_message_beacon_keeps_the_word_only(client, app_module):
    client.post("/api/track",
                json={"event": "chat_messages", "text": "my birth is 1990-05-05",
                      "email": "buyer@example.com", "path": "/leak"},
                headers=HUMAN)
    assert counters(app_module) == {("chat_messages", "/start"): 1}
    with sqlite3.connect(app_module.store.DB_PATH) as conn:
        dump = " ".join(str(row) for row in conn.execute("SELECT * FROM events").fetchall())
    assert "1990-05-05" not in dump and "buyer@" not in dump


def test_health_carries_the_chat_and_voice_counters(client, app_module, monkeypatch,
                                                    birth_payload):
    mock_voice(monkeypatch, app_module)
    token = app_module.store.create_session(kind="paid", email="mina@example.com")["token"]
    client.post("/api/consult/start",
                json={"token": token, "birth": birth_payload, "entry_mode": "chat"}, headers=HUMAN)
    token = app_module.store.create_session(kind="paid", email="mina@example.com")["token"]
    client.post("/api/consult/start",
                json={"token": token, "birth": birth_payload, "entry_mode": "voice"}, headers=HUMAN)
    client.post("/api/track", json={"event": "chat_messages"}, headers=HUMAN)
    block = client.get("/health").json()["analytics"]
    for where in ("today", "last_days"):
        assert block[where]["chat_starts"] == 1
        assert block[where]["voice_starts"] == 1
        assert block[where]["chat_messages"] == 1
    assert block["anonymous"] is True


def test_the_room_tells_the_counter_which_door_and_which_messages(client):
    # The intake choice is sent with the start call, and one beacon per typed
    # message; neither carries what was typed.
    js = client.get("/static/consult.js").text
    assert 'entry_mode: useMic ? "voice" : "chat"' in js
    assert 'event: "chat_messages"' in js
    assert "/api/track" in js


# --- bots, probes and people, kept apart ------------------------------------
# The human funnel is people only. A crawler or one of our own verification
# probes is counted in its own bucket (`skipped_events`) instead of being
# silently lost — so "nobody came" can be told apart from "only machines came",
# and the old totals stay exactly what they were.

PROBE = dict(HUMAN, **{"x-ksaju-test": "1"})


def skipped(app_module) -> dict[tuple[str, str, str], int]:
    with sqlite3.connect(app_module.store.DB_PATH) as conn:
        rows = conn.execute("SELECT kind, name, path, count FROM skipped_events").fetchall()
    return {(row[0], row[1], row[2]): row[3] for row in rows}


def test_a_crawler_is_counted_apart_and_never_in_the_human_funnel(client, app_module):
    client.get("/", headers=BOT)
    client.get("/", headers={"user-agent": "curl/8.5.0"})
    assert counters(app_module) == {}                       # the human table is untouched
    assert skipped(app_module)[("bot", "view", "/")] == 2
    block = client.get("/health").json()["analytics"]
    assert block["today"]["home_views"] == 0
    assert block["today"]["human_views"] == 0
    assert block["today"]["bot_views"] == 2
    assert block["today"]["bot"]["views"] == 2
    assert block["last_days"]["bot_views"] == 2


def test_a_test_header_keeps_a_probe_out_of_the_human_funnel(client, app_module, birth_payload):
    client.get("/", headers=PROBE)
    client.post("/api/chart-preview", json={"birth": birth_payload}, headers=PROBE)
    assert counters(app_module) == {}
    assert skipped(app_module)[("test", "view", "/")] == 1
    assert skipped(app_module)[("test", "chart_preview", "/")] == 1
    block = client.get("/health").json()["analytics"]
    assert block["today"]["home_views"] == 0
    assert block["today"]["chart_previews"] == 0
    assert block["today"]["test_views"] == 1
    assert block["today"]["test"]["chart_previews"] == 1


def test_the_internal_query_flag_marks_a_probe_too(client, app_module):
    client.get("/?internal=1", headers=HUMAN)
    assert counters(app_module) == {}
    assert skipped(app_module)[("test", "view", "/")] == 1
    block = client.get("/health").json()["analytics"]["today"]
    assert block["home_views"] == 0 and block["human_views"] == 0
    assert block["test_views"] == 1


def test_a_probe_or_a_crawler_adds_no_arrival_source(client, app_module):
    client.get("/?internal=1", headers=dict(HUMAN, referer="https://www.quora.com/x"))
    client.get("/", headers=dict(PROBE, referer="https://www.quora.com/x"))
    client.get("/", headers=dict(BOT, referer="https://www.quora.com/x"))
    assert counters(app_module) == {}


def test_a_person_and_the_machines_around_them_are_counted_separately(client, app_module):
    client.get("/", headers=HUMAN)
    client.get("/", headers=PROBE)
    client.get("/", headers=BOT)
    block = client.get("/health").json()["analytics"]["today"]
    assert block["home_views"] == 1 == block["human_views"]
    assert block["bot_views"] == 1 and block["test_views"] == 1
    assert block["referrers"] == {"direct": 1}


def test_an_owner_test_session_is_filed_as_a_test_not_a_visitor(client, app_module):
    session = app_module.store.create_session(kind="demo", is_test=True)
    response = client.get(f"/start?token={session['token']}", headers=HUMAN)
    assert response.status_code == 200
    assert ("view", "/start") not in counters(app_module)
    assert skipped(app_module)[("test", "view", "/start")] == 1


def test_the_newer_script_clients_read_as_bots():
    import analytics
    for ua in ("python-httpx/0.27.0", "DuckDuckBot/1.1",
               "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 HeadlessChrome/120.0",
               "Mozilla/5.0 (compatible; bingbot/2.0; +http://www.bing.com/bingbot.htm)",
               "Mozilla/5.0 (compatible; GPTBot/1.0)",
               "Mozilla/5.0 (compatible; ClaudeBot/1.0; +claude.ai)",
               "Mozilla/5.0 (compatible; YandexBot/3.0)",
               "Mozilla/5.0 (compatible; Baiduspider/2.0)",
               "Mozilla/5.0 (compatible; PetalBot; +https://webmaster.petalsearch.com)",
               "curl/8.5.0", "Wget/1.21", "Go-http-client/1.1", "UptimeRobot/2.0",
               "Mozilla/5.0 (compatible; SemrushBot/7~bl)"):
        assert analytics.is_bot(ua) is True, ua
    assert analytics.is_bot(HUMAN["user-agent"]) is False


def test_a_checkout_click_keeps_the_page_it_came_from(client, app_module):
    client.post("/api/track", json={"event": "checkout_click", "page": "calculator"}, headers=HUMAN)
    client.post("/api/track", json={"event": "checkout_click", "page": "compatibility"}, headers=HUMAN)
    client.post("/api/track", json={"event": "checkout_click", "page": "not-a-page"}, headers=HUMAN)
    client.post("/api/track", json={"event": "checkout_click"}, headers=HUMAN)
    found = counters(app_module)
    assert found[("checkout_click", "/bazi-calculator")] == 1
    assert found[("checkout_click", "/bazi-compatibility")] == 1
    assert found[("checkout_click", "/other")] == 1
    assert found[("checkout_click", "/")] == 1                # no page: the old route
    block = client.get("/health").json()["analytics"]["today"]
    assert block["checkout_clicks"] == 4                      # the total is unchanged


def test_the_stats_page_reports_people_and_skipped_traffic_apart(client, app_module, monkeypatch):
    monkeypatch.setattr(app_module, "ADMIN_TOKEN", "s3cret")
    client.get("/", headers=HUMAN)
    client.get("/", headers=BOT)
    client.get("/", headers=PROBE)
    client.post("/api/track", json={"event": "checkout_click", "page": "home"}, headers=HUMAN)
    payload = client.get("/stats?token=s3cret&days=7").json()
    assert payload["human_today"]["home_views"] == 1
    assert payload["human_last_days"]["home_views"] == 1
    assert payload["human_last_days"]["checkout_clicks"] == 1
    assert payload["bot"]["last_days"]["views"] == 1
    assert payload["test"]["last_days"]["views"] == 1
    assert payload["skipped_by_day"][payload["today"]]["bot|view|/"] == 1
    assert payload["checkout_by_page"] == {"/": 1}
    assert payload["funnel"]["home_views"] == 1               # the old key is still there


def test_the_track_script_names_its_page_and_never_the_address(client):
    js = client.get("/static/track.js").text
    assert "pageToken" in js and '"calculator"' in js and "location.pathname" in js
    assert "location.search" not in js
