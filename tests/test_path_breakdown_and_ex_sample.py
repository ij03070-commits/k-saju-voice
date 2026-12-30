"""Per-landing anonymous counts on /health, and the Love & Ex Timing sample.

1) /health used to show only the total `landing_views`. A visitor who lands on
   /bazi-compatibility from a Quora answer and one who lands on the home page
   looked the same. `analytics.path_breakdown` now adds, for today and the
   last 7 days, one small anonymous row per whitelisted landing route:
   `views` (the same human view rows `landing_views` adds up) and
   `chart_previews` (filed under the page that drew the chart). Only route
   names can appear — the home page, the two tool pages, the 2027 guide, the
   day-master hub, the ten day-master guides folded into `/day-master/*`, and
   `other` for anything else. No query string, token or visitor input.

2) The bare `?concern=love` (and `?card=ex`) arrival is the Love & Ex Timing
   question, answered from one date. Its sample button still said "Try a
   sample couple →" and drew a two-person chart. Now the script relabels it
   "Try a sample love chart →" and one tap draws the solo love sample ("Your
   free 2027 love reveal") — the same reveal a one-date submit draws. The
   marriage card and the plain couple page keep the couple sample. The server
   HTML is unchanged.
"""

from __future__ import annotations

import sqlite3
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]

HUMAN = {"user-agent": ("Mozilla/5.0 (Linux; Android 14; Pixel 8) AppleWebKit/537.36 "
                        "(KHTML, like Gecko) Chrome/131.0.0.0 Mobile Safari/537.36")}
BOT = {"user-agent": "Mozilla/5.0 (compatible; Googlebot/2.1; +http://www.google.com/bot.html)"}

SAMPLE_LOVE = {"calendar": "solar", "year": 1992, "month": 5, "day": 18, "leap": False,
               "time_known": False, "hour": None, "minute": 0, "gender": "unspecified",
               "tz_offset": 1, "concern": "love", "birth_place": "London"}


def rows(app_module) -> dict[tuple[str, str], int]:
    with sqlite3.connect(app_module.store.DB_PATH) as conn:
        found = conn.execute("SELECT name, path, count FROM events").fetchall()
    return {(row[0], row[1]): row[2] for row in found}


# ---------------------------------------------------------------------------
# 1) path_bucket: a whitelist of route names only
# ---------------------------------------------------------------------------

@pytest.mark.parametrize("path,bucket", [
    ("/", "/"),
    ("", "/"),
    ("/bazi-calculator", "/bazi-calculator"),
    ("/bazi-calculator/", "/bazi-calculator"),
    ("/bazi-compatibility", "/bazi-compatibility"),
    ("/2027-fire-goat-bazi", "/2027-fire-goat-bazi"),
    ("/day-master", "/day-master"),
    ("/day-master/", "/day-master"),
    ("/day-master/jia-wood", "/day-master/*"),
    ("/day-master/gui-water", "/day-master/*"),
    ("/start", "other"),
    ("/extend", "other"),
    ("/thanks", "other"),
    ("/some/other/page", "other"),
    ("/bazi-calculator?utm_source=quora", "other"),
    ("/day-master/../../etc/passwd", "/day-master/*"),
])
def test_path_bucket_is_a_whitelist_of_route_names(app_module, path, bucket):
    assert app_module.analytics.path_bucket(path) == bucket


def test_the_whitelist_names_only_the_six_buckets(app_module):
    names = app_module.analytics.PATH_BUCKETS
    assert names == ("/", "/bazi-calculator", "/bazi-compatibility",
                     "/2027-fire-goat-bazi", "/day-master", "/day-master/*", "other")


# ---------------------------------------------------------------------------
# 2) path_breakdown: views + chart_previews per landing
# ---------------------------------------------------------------------------

def test_path_breakdown_counts_views_and_charts_per_landing(client, app_module, birth_payload):
    client.get("/", headers=HUMAN)
    client.get("/", headers=HUMAN)
    client.get("/bazi-calculator", headers=HUMAN)
    client.get("/bazi-compatibility?concern=love&utm_source=quora", headers=HUMAN)
    client.get("/bazi-compatibility", headers=HUMAN)
    client.get("/2027-fire-goat-bazi", headers=HUMAN)
    client.get("/day-master", headers=HUMAN)
    client.get("/day-master/jia-wood", headers=HUMAN)
    client.get("/day-master/gui-water", headers=HUMAN)
    client.get("/bazi-calculator", headers=BOT)                 # crawler: never counted
    client.post("/api/chart-preview", json={"birth": birth_payload},
                headers={**HUMAN, "referer": "https://ksajuvoice.com/bazi-compatibility?concern=love"})
    client.post("/api/chart-preview", json={"birth": birth_payload}, headers=HUMAN)
    paths = app_module.analytics.path_breakdown(app_module.store.event_rows("2000-01-01"))
    assert paths["/"]["views"] == 2
    assert paths["/"]["chart_previews"] == 1
    assert paths["/bazi-calculator"]["views"] == 1
    assert paths["/bazi-compatibility"]["views"] == 2
    assert paths["/bazi-compatibility"]["chart_previews"] == 1
    assert paths["/2027-fire-goat-bazi"]["views"] == 1
    assert paths["/day-master"]["views"] == 1
    assert paths["/day-master/*"]["views"] == 2
    assert paths["other"] == {"views": 0, "chart_previews": 0}


def test_path_breakdown_leaves_the_room_out_and_sums_to_landing_views(client, app_module):
    client.get("/", headers=HUMAN)
    client.get("/bazi-calculator", headers=HUMAN)
    client.get("/bazi-compatibility", headers=HUMAN)
    client.get("/demo?mode=chat&dob=1990-05-14", headers=HUMAN, follow_redirects=True)
    found = rows(app_module)
    assert ("view", "/start") in found                              # the room was counted
    summary = app_module.analytics.summary(7)["today"]
    assert summary["landing_views"] == 3
    assert sum(bucket["views"] for bucket in summary["paths"].values()) == summary["landing_views"]
    assert summary["paths"]["other"]["views"] == 0


def test_every_bucket_is_always_present_with_zeros(client, app_module):
    summary = app_module.analytics.summary(7)
    for block in (summary["today"], summary["last_days"]):
        assert list(block["paths"]) == list(app_module.analytics.PATH_BUCKETS)
        for bucket in block["paths"].values():
            assert set(bucket) == {"views", "chart_previews"}
            assert bucket == {"views": 0, "chart_previews": 0}


def test_the_health_summary_carries_paths_in_today_and_last_days(client, app_module):
    client.get("/bazi-compatibility?concern=love", headers=HUMAN)
    block = client.get("/health").json()["analytics"]
    assert block["today"]["paths"]["/bazi-compatibility"]["views"] == 1
    assert block["last_days"]["paths"]["/bazi-compatibility"]["views"] == 1
    assert block["today"]["landing_views"] == 1
    # The old totals keep their meaning.
    assert block["today"]["home_views"] == 0
    assert block["today"]["human_views"] == 0


def test_paths_never_carry_a_query_or_a_visitor_string(client, app_module):
    client.get("/bazi-compatibility?concern=love&utm_source=quora&email=me@example.com", headers=HUMAN)
    client.get("/day-master/jia-wood?from=somewhere", headers=HUMAN)
    block = client.get("/health").json()["analytics"]["today"]
    import json
    blob = json.dumps(block["paths"], ensure_ascii=False)
    assert "quora" not in blob and "example.com" not in blob and "somewhere" not in blob
    assert "?" not in blob and "jia-wood" not in blob
    assert set(block["paths"]) == set(app_module.analytics.PATH_BUCKETS)


def test_a_crawler_landing_never_shows_up_in_paths(client, app_module):
    client.get("/bazi-calculator", headers=BOT)
    block = client.get("/health").json()["analytics"]["today"]
    assert block["paths"]["/bazi-calculator"]["views"] == 0
    assert block["paths"]["other"]["views"] == 0


# ---------------------------------------------------------------------------
# 3) The Love & Ex Timing sample: one-date love sample, one-tap label
# ---------------------------------------------------------------------------

def test_the_script_has_a_solo_love_sample_with_the_love_focus():
    js = (ROOT / "static" / "guide_chart.js").read_text(encoding="utf-8")
    assert "const SAMPLE_LOVE_BIRTH = {" in js
    block = js[js.index("const SAMPLE_LOVE_BIRTH ="):js.index("let sampleData")]
    assert 'concern: "love"' in block
    assert 'birth_place: "London"' in block
    assert "let sampleLoveData = null;" in js
    assert "function fetchSampleLove()" in js
    assert "body: JSON.stringify({ sample: true, birth: SAMPLE_LOVE_BIRTH })" in js


def test_the_ex_arrival_relabels_the_sample_button_and_uses_the_solo_love_sample():
    js = (ROOT / "static" / "guide_chart.js").read_text(encoding="utf-8")
    body = js[js.index("  function applyQueryCard()"):]
    body = body[:body.index("\n  function ", 10)]
    assert "arrivalCard = card;" in body
    assert 'if (sampleBtn) sampleBtn.textContent = "Try a sample love chart →";' in body
    open_block = js[js.index("async function openGuideSample()"):js.index("/* ---------- boot ---------- */")]
    assert 'const loveSolo = couple && arrivalCard === "ex";' in open_block
    assert "const pairSample = couple && !loveSolo;" in open_block
    assert "pairSample ? await fetchSampleCouple()" in open_block
    assert "(loveSolo ? await fetchSampleLove() : await fetchSample())" in open_block
    assert "if (pairSample) kicker.textContent" in open_block
    assert "if (pairSample) msg.textContent" in open_block


def test_the_marriage_card_and_plain_couple_page_keep_the_couple_sample(client):
    compat = client.get("/bazi-compatibility").text
    assert 'id="guideSampleOpen"' in compat
    assert "Try a sample couple →" in compat          # server HTML: the plain couple page
    js = (ROOT / "static" / "guide_chart.js").read_text(encoding="utf-8")
    body = js[js.index("  function applyQueryCard()"):]
    body = body[:body.index("\n  function ", 10)]
    # The relabel lives only in the ex branch (card !== "marriage").
    block = body[body.index('if (card !== "marriage") {'):]
    block = block[:block.index("addEventListener")]
    assert 'sampleBtn.textContent = "Try a sample love chart →"' in block
    assert "arrivalCard = card;" in body


def test_a_love_sample_request_returns_the_solo_love_reveal_and_counts_nothing(client, app_module):
    reply = client.post("/api/chart-preview",
                        json={"sample": True, "birth": SAMPLE_LOVE},
                        headers={**HUMAN, "referer": "https://ksajuvoice.com/bazi-compatibility?concern=love"})
    assert reply.status_code == 200
    data = reply.json()
    assert not data.get("partner_chart")
    assert not data.get("pair_reading")
    assert data["reading"]["eyebrow"] == "Your free 2027 love reveal"
    assert data["reading"]["month"] and data["reading"]["month"]["label"]
    assert rows(app_module) == {}                     # a sample is never counted
