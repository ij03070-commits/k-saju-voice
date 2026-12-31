"""2026-12-31 round: the anchored Quora arrival starts at the question, and a
counted door for the offer links written outside the site.

1. Every Quora answer links to the tool as ``...?concern=love#guideTool``.
   The browser's jump to that anchor left the page's own question above the
   screen (measured live 12-31: h1 top -346px at 390x844, -257 at 375x667,
   -393 at 1440x900), so the visitor who came from "will my ex come back in
   2027?" landed on a bare date field with no headline and no brand in view.
   The first screen fits the heading, the question shelf and the date field
   with its button (button bottom 485px at 375x667, 628px at 390x844, 756px at
   1440x900), so guide_chart.js now starts an anchored arrival at the top.

2. An offer sent in a DM carried the Gumroad address itself
   (pay.ksajuvoice.com/l/...?wanted=true). Gumroad tells us nothing until a
   payment lands, and the page beacon (track.js) only runs on our own pages,
   so a tap on one of those links never reached the counters: the offer read
   as "0 checkout_clicks" whether nobody tapped it or many did. /go/voice,
   /go/couple and /go/talisman count the tap as the same checkout_click under
   /go/<slug>, keep the utm_* the message carried, and redirect to the same
   one-step Gumroad checkout.
"""

from __future__ import annotations

import sqlite3
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
GUIDE_JS = (ROOT / "static" / "guide_chart.js").read_text(encoding="utf-8")

HUMAN = {"user-agent": ("Mozilla/5.0 (Linux; Android 14; Pixel 8) AppleWebKit/537.36 "
                        "(KHTML, like Gecko) Chrome/131.0.0.0 Mobile Safari/537.36")}
BOT = {"user-agent": "Mozilla/5.0 (compatible; Googlebot/2.1; +http://www.google.com/bot.html)"}
PROBE = dict(HUMAN, **{"x-ksaju-test": "1"})


def counters(app_module) -> dict[tuple[str, str], int]:
    with sqlite3.connect(app_module.store.DB_PATH) as conn:
        rows = conn.execute("SELECT name, path, count FROM events").fetchall()
    return {(row[0], row[1]): row[2] for row in rows}


def skipped(app_module) -> dict[tuple[str, str, str], int]:
    with sqlite3.connect(app_module.store.DB_PATH) as conn:
        rows = conn.execute("SELECT kind, name, path, count FROM skipped_events").fetchall()
    return {(row[0], row[1], row[2]): row[3] for row in rows}


# ---------------------------------------------------------------------------
# 1) the anchored arrival shows the question
# ---------------------------------------------------------------------------

def test_an_anchored_arrival_scrolls_back_to_the_top():
    assert "function startAnchoredArrivalAtTop()" in GUIDE_JS
    block = GUIDE_JS[GUIDE_JS.index("function startAnchoredArrivalAtTop()"):]
    block = block[:block.index("/* ---------- boot ---------- */")]
    # Only the tool anchor: a plain arrival is already at the top and must not
    # be moved by the script.
    assert 'if (window.location.hash !== "#guideTool") return;' in block
    assert "window.scrollTo(0, 0);" in block
    # Nothing else is scrolled: the sample card's jump and the own-date scroll
    # keep their own code.
    assert "behavior" not in block


def test_the_anchor_fix_runs_when_the_tool_is_booted():
    init = GUIDE_JS[GUIDE_JS.index("function init()"):]
    assert "keepTopAfterTheAnchorJump();" in init
    # After the concern/card copy has been applied, so the headline the visitor
    # sees is the question they clicked.
    assert init.index("applyQueryCard();") < init.index("keepTopAfterTheAnchorJump();")
    # The browser makes its own jump to the anchor when the page finishes
    # loading, after this script has booted: the top is put back once more
    # after that jump.
    assert 'window.addEventListener("load", () => {' in GUIDE_JS
    assert "window.requestAnimationFrame(startAnchoredArrivalAtTop);" in GUIDE_JS
    assert "window.setTimeout(startAnchoredArrivalAtTop, 60);" in GUIDE_JS


def test_the_quora_links_still_point_at_the_tool_anchor(client):
    calc = client.get("/bazi-calculator").text
    compat = client.get("/bazi-compatibility").text
    assert "concern=new_year#guideTool" in calc
    assert "concern=love&amp;card=ex#guideTool" in compat
    assert 'id="guideTool"' in calc and 'id="guideTool"' in compat


# ---------------------------------------------------------------------------
# 2) a counted door for offer links written outside the site
# ---------------------------------------------------------------------------

def test_the_voice_door_redirects_to_the_one_step_gumroad_checkout(client, app_module, monkeypatch):
    monkeypatch.setattr(app_module, "GUMROAD_CHECKOUT_URL", "https://pay.ksajuvoice.com/l/k-saju-voice")
    response = client.get("/go/voice?utm_source=substack&utm_medium=dm&utm_campaign=b192",
                          headers=HUMAN, follow_redirects=False)
    assert response.status_code == 302
    location = response.headers["location"]
    assert location.startswith("https://pay.ksajuvoice.com/l/k-saju-voice?")
    assert "wanted=true" in location
    assert "utm_source=substack" in location
    assert "utm_medium=dm" in location
    assert "utm_campaign=b192" in location
    assert counters(app_module) == {("checkout_click", "/go/voice"): 1}
    # It is the same funnel step the page button sends, not a new kind of event.
    block = client.get("/health").json()["analytics"]["today"]
    assert block["checkout_clicks"] == 1


def test_the_couple_and_talisman_doors_open_their_own_products(client, app_module):
    couple = client.get("/go/couple", headers=HUMAN, follow_redirects=False)
    assert couple.status_code == 302
    assert "/l/k-saju-couple-talisman" in couple.headers["location"]
    assert "wanted=true" in couple.headers["location"]
    talisman = client.get("/go/talisman", headers=HUMAN, follow_redirects=False)
    assert talisman.status_code == 302
    assert "/l/k-saju-talisman" in talisman.headers["location"]
    assert "wanted=true" in talisman.headers["location"]
    assert counters(app_module) == {("checkout_click", "/go/couple"): 1,
                                    ("checkout_click", "/go/talisman"): 1}


def test_an_unknown_door_is_not_found_and_counts_nothing(client, app_module):
    assert client.get("/go/nope", headers=HUMAN, follow_redirects=False).status_code == 404
    assert counters(app_module) == {}


def test_the_door_only_carries_the_utm_names_and_keeps_wanted_true(client, app_module, monkeypatch):
    monkeypatch.setattr(app_module, "GUMROAD_CHECKOUT_URL", "https://pay.ksajuvoice.com/l/k-saju-voice")
    response = client.get("/go/voice?wanted=false&price=0&email=x%40y.z&utm_source=quora",
                          headers=HUMAN, follow_redirects=False)
    location = response.headers["location"]
    assert "price=" not in location and "email" not in location
    assert "wanted=true" in location and "wanted=false" not in location
    assert "utm_source=quora" in location


def test_a_crawler_at_the_door_is_counted_apart_not_in_the_funnel(client, app_module, monkeypatch):
    monkeypatch.setattr(app_module, "GUMROAD_CHECKOUT_URL", "https://pay.ksajuvoice.com/l/k-saju-voice")
    response = client.get("/go/voice", headers=BOT, follow_redirects=False)
    assert response.status_code == 302
    assert counters(app_module) == {}
    assert skipped(app_module)[("bot", "checkout_click", "/go/voice")] == 1


def test_a_probe_at_the_door_lands_in_the_test_bucket(client, app_module, monkeypatch):
    monkeypatch.setattr(app_module, "GUMROAD_CHECKOUT_URL", "https://pay.ksajuvoice.com/l/k-saju-voice")
    response = client.get("/go/voice?internal=1", headers=HUMAN, follow_redirects=False)
    assert response.status_code == 302
    assert counters(app_module) == {}
    assert skipped(app_module)[("test", "checkout_click", "/go/voice")] == 1
