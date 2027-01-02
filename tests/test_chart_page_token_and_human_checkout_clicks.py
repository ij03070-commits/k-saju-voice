"""2027-01-01 19:xx round: the chart remembers its own page, and a checkout click
says how it was made.

Two questions this round had to answer before changing anything:

1) `/bazi-calculator` and `/bazi-compatibility` showed hundreds of views over
   seven days and `chart_previews 0`. The counting was not missing: a chart
   drawn on a tool page was already filed under that page from the Referer
   path. But the page's own route was never sent with the chart request, so a
   browser that strips the Referer (a privacy setting or extension) filed a
   calculator or couple chart under the home page. The chart POST now carries
   the same short page token the checkout beacon uses (`calculator`,
   `compatibility`, `home`); the server prefers that token, falls back to the
   Referer path, and only then to `/`.

2) `checkout_clicks` counted 69 on 2027-01-01, but 64 of them were GETs on
   `/go/couple` right after Quora answers carrying that link were posted, and
   none was a press on a button of our own pages. A `/go/` door hit can be
   made by any follower of a link (a reader or a link preview); a press on an
   in-page button is a POST beacon the loaded page sends, which a link
   fetcher cannot produce. `/health` now shows those apart, without changing
   `checkout_clicks` (still page + door, the old total):
     human_checkout_clicks  the in-page button press (beacon)
     door_checkout_clicks   the /go/ link follows (sum of `doors`)
"""

from __future__ import annotations

import sqlite3
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
GUIDE_JS = (ROOT / "static" / "guide_chart.js").read_text(encoding="utf-8")
LANDING_JS = (ROOT / "static" / "landing.js").read_text(encoding="utf-8")
CSS = (ROOT / "static" / "styles.css").read_text(encoding="utf-8")

HUMAN = {"user-agent": ("Mozilla/5.0 (Linux; Android 14; Pixel 8) AppleWebKit/537.36 "
                        "(KHTML, like Gecko) Chrome/131.0.0.0 Mobile Safari/537.36")}
NAV = dict(HUMAN, **{"sec-fetch-mode": "navigate", "sec-fetch-dest": "document",
                     "sec-fetch-site": "cross-site", "sec-fetch-user": "?1"})
BEACON = dict(HUMAN, **{"sec-fetch-mode": "cors", "sec-fetch-dest": "empty",
                        "sec-fetch-site": "same-origin"})
FETCH_CORS = dict(HUMAN, **{"sec-fetch-mode": "cors", "sec-fetch-dest": "empty",
                            "sec-fetch-site": "same-origin"})

BIRTH = {"calendar": "solar", "year": 1990, "month": 5, "day": 5, "leap": False,
         "time_known": False, "hour": None, "minute": 0, "gender": "unspecified",
         "tz_offset": 9, "concern": "new_year", "birth_place": ""}


def rows(app_module) -> dict[tuple[str, str], int]:
    with sqlite3.connect(app_module.store.DB_PATH) as conn:
        found = conn.execute("SELECT name, path, count FROM events").fetchall()
    return {(row[0], row[1]): row[2] for row in found}


def skipped(app_module) -> dict[tuple[str, str, str], int]:
    with sqlite3.connect(app_module.store.DB_PATH) as conn:
        found = conn.execute("SELECT kind, name, path, count FROM skipped_events").fetchall()
    return {(row[0], row[1], row[2]): row[3] for row in found}


# ---------------------------------------------------------------------------
# 1) the chart's own page token
# ---------------------------------------------------------------------------

@pytest.mark.parametrize("page,route", [
    ("calculator", "/bazi-calculator"),
    ("compatibility", "/bazi-compatibility"),
    ("home", "/"),
    ("Calculator", "/bazi-calculator"),
    (" calculator ", "/bazi-calculator"),
])
def test_chart_route_reads_the_page_token_without_any_referer(app_module, page, route):
    assert app_module.analytics.chart_route("", page) == route


def test_the_page_token_wins_over_a_stale_or_missing_referer(app_module):
    route = app_module.analytics.chart_route
    # A calculator chart is never filed under the home page even if the
    # Referer was stripped or still names the home page.
    assert route("", "calculator") == "/bazi-calculator"
    assert route("https://ksajuvoice.com/", "calculator") == "/bazi-calculator"
    assert route("https://ksajuvoice.com/bazi-calculator", "home") == "/"
    # An unknown token (or one that is not a chart page) falls back to Referer.
    assert route("https://ksajuvoice.com/bazi-compatibility", "other") == "/bazi-compatibility"
    assert route("https://ksajuvoice.com/bazi-compatibility", "nonsense") == "/bazi-compatibility"
    assert route("", "other") == "/"
    assert route("", "") == "/"


def test_a_calculator_chart_with_no_referer_is_filed_under_the_calculator(client, app_module):
    response = client.post("/api/chart-preview", json={**BIRTH, "page": "calculator"},
                           headers=FETCH_CORS)
    assert response.status_code == 200
    assert rows(app_module) == {("chart_preview", "/bazi-calculator"): 1}
    today = client.get("/health").json()["analytics"]["today"]
    assert today["chart_previews"] == 1
    assert today["paths"]["/bazi-calculator"]["chart_previews"] == 1
    assert today["paths"]["/"]["chart_previews"] == 0


def test_a_couple_chart_with_a_referer_and_a_token_is_filed_under_the_couple_page(client, app_module):
    response = client.post("/api/chart-preview",
                           json={"birth": {**BIRTH, "concern": "love"}, "page": "compatibility"},
                           headers=dict(FETCH_CORS, referer="https://ksajuvoice.com/bazi-compatibility"))
    assert response.status_code == 200
    assert rows(app_module) == {("chart_preview", "/bazi-compatibility"): 1}


def test_the_sample_request_is_not_counted_even_with_a_page_token(client, app_module):
    response = client.post("/api/chart-preview",
                           json={"sample": True, "birth": BIRTH, "page": "calculator"},
                           headers=FETCH_CORS)
    assert response.status_code == 200
    assert rows(app_module) == {}


def test_both_scripts_send_their_own_page_token_with_the_chart():
    guide = GUIDE_JS[GUIDE_JS.index("  function chartPayload(birth, partner)"):]
    guide = guide[:guide.index("\n  }")]
    assert 'page: isCompatPage() ? "compatibility" : "calculator",' in guide
    landing = LANDING_JS[LANDING_JS.index("  function chartPayload(birth, partner)"):]
    landing = landing[:landing.index("\n  }")]
    assert 'page: "home",' in landing
    # The sample chart keeps its own flag and never claims to be a person's chart.
    assert 'body: JSON.stringify({ sample: true, birth: SAMPLE_BIRTH })' in LANDING_JS


# ---------------------------------------------------------------------------
# 2) a checkout click says how it was made
# ---------------------------------------------------------------------------

def test_a_page_button_press_is_the_human_checkout_click(client, app_module):
    client.post("/api/track", json={"event": "checkout_click", "page": "home"}, headers=BEACON)
    today = client.get("/health").json()["analytics"]["today"]
    assert today["checkout_clicks"] == 1
    assert today["human_checkout_clicks"] == 1
    assert today["door_checkout_clicks"] == 0
    assert today["doors"] == {"voice": 0, "couple": 0, "talisman": 0, "other": 0}


def test_a_go_door_follow_is_counted_apart_from_the_page_press(client, app_module):
    client.post("/api/track", json={"event": "checkout_click", "page": "calculator"}, headers=BEACON)
    client.get("/go/couple?utm_source=quora&utm_medium=answer&utm_campaign=b212",
               headers=NAV, follow_redirects=False)
    client.get("/go/couple?utm_source=quora&utm_medium=answer&utm_campaign=b212",
               headers=NAV, follow_redirects=False)
    client.get("/go/talisman?utm_source=substack", headers=NAV, follow_redirects=False)
    today = client.get("/health").json()["analytics"]["today"]
    # The old total still adds both kinds, so nothing that read it before breaks.
    assert today["checkout_clicks"] == 4
    assert today["human_checkout_clicks"] == 1
    assert today["door_checkout_clicks"] == 3
    assert today["doors"] == {"voice": 0, "couple": 2, "talisman": 1, "other": 0}
    last = client.get("/health").json()["analytics"]["last_days"]
    assert last["human_checkout_clicks"] == 1
    assert last["door_checkout_clicks"] == 3
    # The page press is filed under the page it was pressed on.
    assert rows(app_module)[("checkout_click", "/bazi-calculator")] == 1


def test_a_prefetch_or_crawler_at_a_door_moves_neither_checkout_field(client, app_module):
    prefetch = dict(NAV, **{"sec-purpose": "prefetch"})
    crawler = {"user-agent": "Quora Link Preview/1.0 (http://www.quora.com/linkpreview)",
               "sec-fetch-mode": "navigate", "sec-fetch-dest": "document"}
    client.get("/go/couple", headers=prefetch, follow_redirects=False)
    client.get("/go/couple", headers=crawler, follow_redirects=False)
    today = client.get("/health").json()["analytics"]["today"]
    assert today["checkout_clicks"] == 0
    assert today["human_checkout_clicks"] == 0
    assert today["door_checkout_clicks"] == 0
    assert today["bot"]["checkout_clicks"] == 2
    assert skipped(app_module)[("bot", "checkout_click", "/go/couple")] == 2


def test_a_probe_is_in_the_test_bucket_and_not_in_either_checkout_field(client, app_module):
    client.get("/go/couple", headers=dict(NAV, **{"x-ksaju-test": "1"}), follow_redirects=False)
    client.post("/api/track", json={"event": "checkout_click", "page": "home"},
                headers=dict(BEACON, **{"x-ksaju-test": "1"}))
    today = client.get("/health").json()["analytics"]["today"]
    assert today["checkout_clicks"] == 0
    assert today["human_checkout_clicks"] == 0
    assert today["door_checkout_clicks"] == 0
    assert today["test"]["checkout_clicks"] == 2


def test_checkout_sources_splits_page_presses_from_door_follows(app_module):
    split = app_module.analytics.checkout_sources([
        {"name": "checkout_click", "path": "/", "count": 2},
        {"name": "checkout_click", "path": "/bazi-calculator", "count": 1},
        {"name": "checkout_click", "path": "/go/couple", "count": 5},
        {"name": "checkout_click", "path": "/go/talisman", "count": 1},
        {"name": "view", "path": "/go/couple", "count": 9},
        {"name": "talisman_checkout_click", "path": "/", "count": 4},
    ])
    assert split == {"page": 3, "door": 6}


# ---------------------------------------------------------------------------
# 3) 360x640 home: the price line sits above the fold
# ---------------------------------------------------------------------------

BLOCK_370 = "@media (max-width: 370px) and (max-height: 720px)"


def _last_block(header: str) -> str:
    start = CSS.rindex(header)
    body = CSS[start:]
    end = body.index("\n}\n")
    return body[:end + 3]


def test_the_360_home_hero_tightening_lives_in_the_one_short_narrow_block():
    block = _last_block(BLOCK_370)
    assert CSS.count(BLOCK_370) == 1
    for rule in (
        ".hero-active .hook-sub, .hero-active .hook p.hook-sub { font-size: 12px; line-height: 1.38; margin-bottom: 5px; }",
        ".hero-active .concern-card { min-height: 30px; padding: 4px 7px; }",
        ".hero-active .hook-dob input[type=\"text\"] { padding: 7px 12px; }",
        ".hero-active .hook-form { gap: 4px; }",
        ".hero-active .hook-cta { padding: 7px 14px; }",
    ):
        assert rule in block
    # Scoped to the home hero: the two tool pages (.seo-tool-page) have no
    # .hero-active ancestor and keep their measured first screens.
    for line in block.splitlines():
        if "hook-sub" in line or "concern-card" in line or "hook-dob" in line or "hook-cta" in line:
            assert line.strip().startswith(".hero-active")
    # 2027-01-02: on 360x640 the quiet free-chat text line under the one line of
    # checkout facts would be cut in half by the fold, so it alone steps back
    # (the bridge's free-chat door and the phone bar's Free 60s stay). The
    # 2027-01-02 $19–$25 anchor also drops its “often non-refundable” clause
    # here, so the line sets on two lines above the $4.99 door.
    assert block.count("display: none") == 2
    assert ".cr-topfree { display: none; }" in block
    assert ".guide-anchor-nr { display: none; }" in block
    assert "min-height: 0" not in block
    # The price line's own copy is untouched.
    landing = (ROOT / "templates" / "landing.html").read_text(encoding="utf-8")
    assert "No $30–$60 report walls · no forced signup ·" in landing
    assert "{{ price }} one-time (7-day money-back guarantee)" in landing
