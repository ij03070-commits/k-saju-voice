"""2026-12-31 12:30 round: only a person's tap counts at a /go/ offer door.

The doors (/go/voice, /go/couple, /go/talisman) were added at 09:07 the same
day; by 12:34 the funnel read `checkout_clicks 8`, all on /go/couple, right
after a Quora answer carrying that link was posted — while the same answer's
tool links were fetched exactly 8 times each by a fetcher with a browser-like
user agent (Quora's 16 views per answer, and 0 chart_previews all day). A
browser's prefetch/prerender of a link (Sec-Purpose / Purpose / X-Purpose /
X-Moz) or a fetch that is not a top-level page navigation (Sec-Fetch-Mode
other than `navigate`, Sec-Fetch-Dest other than `document`) is not a tap: it
is now filed in the bot bucket, never in the human funnel. A HEAD probe counts
nothing either (the routes answer 405, and the filter also marks a HEAD as a
machine should any route ever accept one). The redirect itself is unchanged, a
real GET navigation still counts, and a POST beacon (/api/track,
Sec-Fetch-Mode: cors) still counts as before.

/health also names the doors one by one (`doors`: voice, couple, talisman,
other) so an offer link's own human taps can be read apart from the page
buttons without the operator token.
"""

from __future__ import annotations

import sqlite3

import pytest
from starlette.requests import Request

HUMAN = {"user-agent": ("Mozilla/5.0 (Linux; Android 14; Pixel 8) AppleWebKit/537.36 "
                        "(KHTML, like Gecko) Chrome/131.0.0.0 Mobile Safari/537.36")}
NAV = dict(HUMAN, **{"sec-fetch-mode": "navigate", "sec-fetch-dest": "document",
                     "sec-fetch-site": "cross-site", "sec-fetch-user": "?1"})
PROBE = dict(HUMAN, **{"x-ksaju-test": "1"})


@pytest.fixture(autouse=True)
def voice_link(app_module, monkeypatch):
    monkeypatch.setattr(app_module, "GUMROAD_CHECKOUT_URL",
                        "https://pay.ksajuvoice.com/l/k-saju-voice")


def request_with(method: str = "GET", **headers: str) -> Request:
    scope = {
        "type": "http", "method": method, "path": "/go/voice", "query_string": b"",
        "headers": [(key.lower().encode("latin-1"), value.encode("latin-1"))
                    for key, value in headers.items()],
    }
    return Request(scope)


def counters(app_module) -> dict[tuple[str, str], int]:
    with sqlite3.connect(app_module.store.DB_PATH) as conn:
        rows = conn.execute("SELECT name, path, count FROM events").fetchall()
    return {(row[0], row[1]): row[2] for row in rows}


def skipped(app_module) -> dict[tuple[str, str, str], int]:
    with sqlite3.connect(app_module.store.DB_PATH) as conn:
        rows = conn.execute("SELECT kind, name, path, count FROM skipped_events").fetchall()
    return {(row[0], row[1], row[2]): row[3] for row in rows}


def test_a_head_probe_at_a_door_counts_nothing_and_reads_as_a_machine(client, app_module):
    response = client.head("/go/couple?utm_source=quora", headers=NAV, follow_redirects=False)
    assert response.status_code == 405
    assert counters(app_module) == {}
    assert skipped(app_module) == {}
    # The filter itself marks a HEAD request as no person's tap, should any
    # route ever answer one.
    assert app_module._is_machine_request(request_with("HEAD", **NAV)) is True
    assert app_module._is_machine_request(request_with("GET", **NAV)) is False


@pytest.mark.parametrize("hint", [
    {"sec-purpose": "prefetch"},
    {"sec-purpose": "prefetch;prerender"},
    {"purpose": "prefetch"},
    {"x-purpose": "preview"},
    {"x-moz": "prefetch"},
])
def test_a_prefetch_or_prerender_of_a_door_is_not_a_tap(client, app_module, hint):
    response = client.get("/go/voice", headers=dict(NAV, **hint), follow_redirects=False)
    assert response.status_code == 302
    assert counters(app_module) == {}
    assert skipped(app_module)[("bot", "checkout_click", "/go/voice")] == 1
    block = client.get("/health").json()["analytics"]["today"]
    assert block["checkout_clicks"] == 0
    assert block["doors"]["voice"] == 0


def test_a_link_preview_fetcher_at_a_door_stays_in_the_bot_bucket(client, app_module):
    preview = {"user-agent": "Quora Link Preview/1.0 (http://www.quora.com/linkpreview)",
               "sec-fetch-mode": "navigate", "sec-fetch-dest": "document"}
    client.get("/go/couple", headers=preview, follow_redirects=False)
    assert counters(app_module) == {}
    assert skipped(app_module)[("bot", "checkout_click", "/go/couple")] == 1


@pytest.mark.parametrize("shape", [
    {"sec-fetch-mode": "no-cors", "sec-fetch-dest": "empty"},
    {"sec-fetch-mode": "cors", "sec-fetch-dest": "empty"},
    {"sec-fetch-mode": "navigate", "sec-fetch-dest": "iframe"},
    {"sec-fetch-mode": "same-origin", "sec-fetch-dest": "document"},
])
def test_a_non_navigation_fetch_at_a_door_is_not_a_tap(client, app_module, shape):
    client.get("/go/talisman", headers=dict(HUMAN, **shape), follow_redirects=False)
    assert counters(app_module) == {}
    assert skipped(app_module)[("bot", "checkout_click", "/go/talisman")] == 1


def test_a_persons_get_navigation_at_a_door_still_counts(client, app_module):
    response = client.get("/go/couple?utm_source=quora&utm_medium=answer&utm_campaign=b195",
                          headers=NAV, follow_redirects=False)
    assert response.status_code == 302
    assert "wanted=true" in response.headers["location"]
    assert "utm_campaign=b195" in response.headers["location"]
    assert counters(app_module) == {("checkout_click", "/go/couple"): 1}
    block = client.get("/health").json()["analytics"]["today"]
    assert block["checkout_clicks"] == 1
    assert block["doors"] == {"voice": 0, "couple": 1, "talisman": 0, "other": 0}
    last = client.get("/health").json()["analytics"]["last_days"]
    assert last["doors"]["couple"] == 1


def test_a_browser_old_enough_to_send_no_sec_fetch_header_is_still_a_person(client, app_module):
    client.get("/go/voice", headers=HUMAN, follow_redirects=False)
    assert counters(app_module) == {("checkout_click", "/go/voice"): 1}


def test_a_page_beacon_post_from_the_browser_still_counts(client, app_module):
    beacon = dict(HUMAN, **{"sec-fetch-mode": "cors", "sec-fetch-dest": "empty",
                            "sec-fetch-site": "same-origin"})
    client.post("/api/track", json={"event": "checkout_click", "page": "home"}, headers=beacon)
    assert counters(app_module) == {("checkout_click", "/"): 1}
    block = client.get("/health").json()["analytics"]["today"]
    assert block["checkout_clicks"] == 1
    assert block["doors"] == {"voice": 0, "couple": 0, "talisman": 0, "other": 0}


def test_a_prefetch_of_a_page_and_a_head_probe_are_not_human_views(client, app_module):
    client.get("/bazi-calculator", headers=dict(NAV, **{"sec-purpose": "prefetch"}),
               follow_redirects=False)
    client.get("/", headers=dict(NAV, referer="https://www.quora.com/q"))
    assert counters(app_module) == {("view", "/"): 1, ("ref:quora.com", "/"): 1}
    assert skipped(app_module)[("bot", "view", "/bazi-calculator")] == 1
    block = client.get("/health").json()["analytics"]["today"]
    assert block["home_views"] == 1 and block["landing_views"] == 1
    assert block["paths"]["/bazi-calculator"]["views"] == 0
    assert app_module._is_machine_request(request_with("HEAD", **NAV)) is True


def test_a_probe_header_still_wins_over_the_machine_filter(client, app_module):
    client.get("/go/voice", headers=dict(PROBE, **{"sec-purpose": "prefetch"}),
               follow_redirects=False)
    assert counters(app_module) == {}
    assert skipped(app_module)[("test", "checkout_click", "/go/voice")] == 1


def test_the_health_doors_breakdown_names_only_the_three_doors(client, app_module):
    client.get("/go/voice", headers=NAV, follow_redirects=False)
    client.get("/go/voice", headers=NAV, follow_redirects=False)
    client.get("/go/talisman", headers=NAV, follow_redirects=False)
    block = client.get("/health").json()["analytics"]["today"]
    assert block["doors"] == {"voice": 2, "couple": 0, "talisman": 1, "other": 0}
    # The door counts are the human checkout clicks under /go/, a subset of the total.
    assert block["checkout_clicks"] == 3
    # Only the server's own door names can be keys — never the utm values.
    assert set(block["doors"]) == {"voice", "couple", "talisman", "other"}
    assert "quora" not in str(block["doors"])
