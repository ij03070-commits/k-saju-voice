"""The 2027-01-02 UX funnel round (competitor walk at 390x844): P1-P3.

The walk of five competitor BaZi sites found the leak before the chart, not in
it: at 390x844 our date field sat at y629 and the gold button ended at y785,
under the phone browser's address bar; the four question cards above the form
were links that unloaded the page; the date field opened a numeric keypad while
a 3-select sheet existed but only for an empty submit; the sample link sat 8px
below the fold; and the free reveal card showed no Four Pillars, no date and a
two-line checkout note with an unexplained "/start".

What this holds, after the round:

P1  home first screen reads H1 -> one-line promise -> date + gold button ->
    sample door (SAMPLE tag) -> four 32-34px focus chips (buttons, set the
    focus in place) -> price anchor. The phone $4.99 bar waits for the
    visitor's own chart (body.mb-ready).
P2  on a phone a tap on #hookDob opens #ksDateSheet at once ("3 taps, no
    typing"), with "Type instead" and "Try a sample chart ->" inside; the
    sample banner carries "Now see yours ->".
P3  the free reveal card shows the Four Pillars mini table (#crPillars), names
    the chart in the $4.99 door ("... THE TALL TREE's 2027 — $4.99 ->"), prints
    the engine's own opening day (#crMonthOpen), keeps one line of checkout
    facts with the steps folded ("How checkout works"), and Go / Watch / Hold
    is the one wording across the site.
    The four funnel events (hook_dob_focus, dob_sheet_open, sample_chart_open,
    top_cta_click) are whitelisted, filed by page, and never touch the human
    funnel counters.
"""

from __future__ import annotations

import html
import re
import sqlite3
from pathlib import Path

import pytest

import saju

ROOT = Path(__file__).resolve().parents[1]
LANDING = (ROOT / "templates" / "landing.html").read_text(encoding="utf-8")
CHART_TMPL = (ROOT / "templates" / "_chart_reading.html").read_text(encoding="utf-8")
SHELF_TMPL = (ROOT / "templates" / "_concern_shelf.html").read_text(encoding="utf-8")
LANDING_JS = (ROOT / "static" / "landing.js").read_text(encoding="utf-8")
GUIDE_JS = (ROOT / "static" / "guide_chart.js").read_text(encoding="utf-8")
TRACK_JS = (ROOT / "static" / "track.js").read_text(encoding="utf-8")
CSS = (ROOT / "static" / "styles.css").read_text(encoding="utf-8")

MINA = {"calendar": "solar", "year": 1990, "month": 5, "day": 5, "leap": False,
        "time_known": True, "hour": 14, "minute": 30, "gender": "female",
        "tz_offset": 9, "concern": "new_year", "name": "Mina"}
OWNER = {"calendar": "solar", "year": 1973, "month": 3, "day": 15, "leap": False,
         "time_known": True, "hour": 7, "minute": 30, "gender": "male",
         "tz_offset": 9, "concern": "general"}

HUMAN = {"user-agent": ("Mozilla/5.0 (Linux; Android 14; Pixel 8) AppleWebKit/537.36 "
                        "(KHTML, like Gecko) Chrome/131.0.0.0 Mobile Safari/537.36")}
MONTHS = ("Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec")

FUNNEL_EVENTS = ("hook_dob_focus", "dob_sheet_open", "sample_chart_open", "top_cta_click")


def flat(markup: str) -> str:
    text = re.sub(r"<[^>]+>", " ", markup)
    return re.sub(r"\s+", " ", html.unescape(text)).strip()


def _hook(body: str) -> str:
    start = body.index('class="hook" id="hook"')
    return body[start:body.index('class="hook-aside"', start)]


def _hero_block() -> str:
    start = CSS.index("/* ---------- 2027-01-02 UX funnel P1–P3")
    return CSS[start:CSS.index(".lang-compact, .opt-compact", start)]


def _rows(app_module, table: str = "events") -> dict[tuple[str, ...], int]:
    with sqlite3.connect(app_module.store.DB_PATH) as conn:
        if table == "skipped_events":
            rows = conn.execute("SELECT kind, name, path, count FROM skipped_events").fetchall()
            return {(row[0], row[1], row[2]): row[3] for row in rows}
        rows = conn.execute("SELECT name, path, count FROM events").fetchall()
    return {(row[0], row[1]): row[2] for row in rows}


# ---------------------------------------------------------------------------
# P1 - first screen fold
# ---------------------------------------------------------------------------

def test_the_home_first_screen_order_is_h1_sub_dob_cta_sample_chips(client):
    hook = _hook(client.get("/").text)
    order = ('class="hook-h1"', 'class="lead hook-sub"', 'id="hookDob"', 'id="hookCta"',
             'class="hook-sample-row"', 'class="hook-chips"', 'class="hook-price hook-value-anchor"')
    positions = [hook.index(token) for token in order]
    assert positions == sorted(positions)
    # the 160px card shelf no longer sits above the form on the home hero
    assert 'class="concern-shelf' not in hook


def test_the_home_promise_is_the_short_two_line_sentence(client):
    body = client.get("/").text
    at = body.index(">", body.index('class="lead hook-sub"')) + 1
    sub = flat(body[at:body.index("</p>", at)])
    assert "Four Pillars" in sub and "turning-point month" in sub
    assert "Free, no signup" in sub
    assert len(sub) <= 110, len(sub)
    # the proof (KASI, True Solar Time, 9 languages) moved to its own quiet line
    assert "KASI-verified Korean Saju · True Solar Time (359 cities) · 9 languages" in flat(body)


def test_the_focus_chips_are_buttons_that_set_the_focus_in_place(client):
    body = client.get("/").text
    at = body.index('class="hook-chips"')
    chips = body[at:body.index("</div>", at)]
    assert chips.count('class="hook-chip"') == 4
    for concern in ("love", "new_year", "career"):
        assert f'data-hook-concern="{concern}"' in chips
    for label in ("Love &amp; Ex", "2027 Go / Watch / Hold", "Marriage", "Career &amp; Wealth"):
        assert label in chips, label
    assert "<a " not in chips and "href=" not in chips
    assert 'document.querySelectorAll(".hook-chip[data-hook-concern]")' in LANDING_JS
    handler = LANDING_JS[LANDING_JS.index('document.querySelectorAll(".hook-chip[data-hook-concern]")'):]
    handler = handler[:handler.index("});", handler.index("});"))]
    assert "const concern = chip.dataset.hookConcern;" in handler
    assert 'button.setAttribute("aria-pressed", String(button.dataset.concern === concern))' in handler
    assert "saveBirth(date, concern, hookGender(), carriedPartner());" in handler
    assert "window.location" not in handler


def test_the_phone_buy_bar_waits_for_the_visitors_own_chart():
    settle = LANDING_JS[LANDING_JS.index("function settleBuybar("):LANDING_JS.index("function setupBuyBar(")]
    assert 'const chartReady = document.body.classList.contains("mb-ready");' in settle
    assert "barPassed = chartReady && (barPassed || window.scrollY > Math.max(window.innerHeight * 0.75, 420));" in settle
    assert 'bar.classList.toggle("mb-shown", barPassed && !doorInView);' in settle
    assert 'document.body.classList.toggle("mb-ready", ready)' in LANDING_JS


def test_the_phone_hero_css_compacts_the_first_screen():
    block = _hero_block()
    for token in (
        ".hook-chips { display: flex; flex-wrap: wrap; gap: 6px; margin: 0; }",
        ".hook-chip {",
        ".hook-sample-tag {",
        ".hook-meta {",
        "  .hero-active .hook-h1 { font-size: 28px; line-height: 1.04; margin-bottom: 7px; }",
        "  .hero-active .hook-sub, .hero-active .hook p.hook-sub { font-size: 13px; line-height: 1.42; margin-bottom: 9px; }",
        "  .hook-chip { min-height: 32px; padding: 0 9px; font-size: 11.5px; }",
        "  .hook .hook-lang .lang-full { display: none; }",
        "  .hook .hook-lang .lang-compact { display: inline; }",
    ):
        assert token in block, token


def test_the_shelf_macro_on_the_tool_pages_now_says_watch(client):
    assert "2027 Go / Watch / Hold" in SHELF_TMPL
    assert "Wait" not in SHELF_TMPL
    for path in ("/bazi-calculator", "/bazi-compatibility"):
        assert "2027 Go / Watch / Hold" in client.get(path).text, path


# ---------------------------------------------------------------------------
# P2 - three taps, no typing; sample inside the fold
# ---------------------------------------------------------------------------

def test_the_date_sheet_opens_on_a_phone_tap_with_type_instead(client):
    js = client.get("/static/landing.js").text
    assert "function openHookDateSheet()" in js
    fn = js[js.index("function openHookDateSheet()"):js.index("function setupHook()")]
    assert 'mode: "chart"' in fn and "form.requestSubmit()" in fn
    assert 'window.matchMedia("(pointer: coarse)")' in js
    assert '["pointerdown", "mousedown"].forEach((name) => field.addEventListener(name, (event) => {' in js
    assert 'field.addEventListener("click", (event) => {' in js
    assert "openHookDateSheet();" in js
    for script in (LANDING_JS, GUIDE_JS):
        sheet = script[script.index("const dateSheet = (() => {"):]
        assert "3 taps, no typing" in sheet
        assert 'id="ksSheetSub"' in sheet
        assert 'id="ksSheetType"' in sheet and "Type instead" in sheet
        assert 'id="ksSheetSample"' in sheet and "Try a sample chart \\u2192" in sheet
        assert "Year, month, day \\u2014 that\\u2019s all the chart needs." in sheet
    # the guide script's sample link opens the guide sample
    guide_sheet = GUIDE_JS[GUIDE_JS.index("const dateSheet = (() => {"):GUIDE_JS.index("function wireDatePair")]
    assert 'typeof openGuideSample === "function"' in guide_sheet
    landing_sheet = LANDING_JS[LANDING_JS.index("const dateSheet = (() => {"):LANDING_JS.index("function setupDateField")]
    assert 'typeof openSample === "function"' in landing_sheet


def test_the_sample_door_sits_under_the_cta_marked_sample_with_now_see_yours(client):
    body = client.get("/").text
    hook = _hook(body)
    row = hook[hook.index('class="hook-sample-row"'):hook.index('class="hook-chips"')]
    assert '<span class="hook-sample-tag">Sample</span>' in row
    assert 'id="trySampleBtn"' in row and "Try a sample chart →" in row
    assert hook.index('id="hookCta"') < hook.index('class="hook-sample-row"')
    banner = body[body.index('id="sampleBanner"'):body.index('id="sampleFreeChat"', body.index('id="sampleBanner"'))]
    assert 'id="sampleNowSee"' in banner and "Now see yours →" in banner
    # the sample counts as one funnel step, and Now see yours opens the sheet
    assert 'window.ksTrackOnce("sample_chart_open")' in LANDING_JS
    assert 'window.ksTrackOnce("sample_chart_open")' in GUIDE_JS
    block = LANDING_JS[LANDING_JS.index('const nowSee = $("#sampleNowSee");'):]
    assert "openHookDateSheet();" in block[:900]
    assert ".sample-nowsee {" in CSS


# ---------------------------------------------------------------------------
# P3 - free reveal trust + personalised door + one wording
# ---------------------------------------------------------------------------

def test_the_free_reveal_card_shows_the_four_pillars_mini_table(client):
    body = client.get("/").text
    card = body[body.index('id="chartReading"'):body.index('id="chartKicker"')]
    assert 'id="crPillars"' in card and 'aria-label="Your Four Pillars"' in card
    assert card.index('id="crArchetype"') < card.index('id="crPillars"') < card.index('id="crVerdict"')
    for script in (LANDING_JS, GUIDE_JS):
        assert "function drawMiniPillars(chart)" in script
        assert 'const host = $("#crPillars");' in script
        assert '<span class="cr-pillar' in script
        assert "<em>\" + label + \"</em><b>\" + (p.hanja || \"\") + \"</b><i>\" + (p.roman || \"\") + \"</i></span>\"" in script
        assert "host.hidden = !html;" in script
    assert "drawMiniPillars(chart);" in LANDING_JS
    assert "drawMiniPillars(data.chart);" in GUIDE_JS
    assert ".cr-pillars {" in CSS and ".cr-pillar.is-dm {" in CSS


@pytest.mark.parametrize("birth", [MINA, OWNER])
def test_the_free_month_prints_the_engines_own_opening_day(client, birth):
    data = client.post("/api/chart-preview", json={"birth": birth}).json()
    month = data["reading"]["month"]
    chart = data["chart"]
    starts = {m["animal"]: m["starts"] for m in saju.sewoon_months(2027, chart)}
    year, mon, day = (int(part) for part in starts[month["animal"]].split("-"))
    assert month["opens"] == f"{day} {MONTHS[mon - 1]} {year}"
    # a printable day, never an ISO date
    assert not re.search(r"\d{4}-\d{2}-\d{2}", month["opens"])
    assert month["opens"].endswith(" 2027")
    # the sentence the card prints is built from the same two facts
    assert "Your \" + (month.animal || \"\") + \" month opens \" + month.opens" in LANDING_JS
    assert "Your \" + (month.animal || \"\") + \" month opens \" + month.opens" in GUIDE_JS


def test_the_free_reveal_door_names_the_chart_and_keeps_its_price(client):
    body = client.get("/").text
    card = body[body.index('id="chartReading"'):body.index('id="chartKicker"')]
    assert 'id="chartReading" data-element="" data-price="$4.99"' in card
    assert '<span id="guideTopCtaMain">Unlock the rest of 2027 · $4.99 →</span>' in card
    assert 'id="chartReading" data-element="" data-price="{{ price }}"' in CHART_TMPL
    assert '<span id="guideTopCtaMain">Unlock the rest of 2027 · {{ price }} →</span>' in CHART_TMPL
    assert 'data-track-extra="top-cta"' in card
    assert 'id="crMonthOpen"' in card
    for script in (LANDING_JS, GUIDE_JS):
        assert 'const topCtaMain = $("#guideTopCtaMain");' in script
        assert '"Unlock the rest of " + reading.archetype + "\'s 2027 — " + price + " →"' in script
        assert 'set("#crMonthLabel", month.label);' in script  # the old tokens kept


def test_the_top_door_reassurance_is_one_line_and_the_steps_fold_without_start(client):
    body = client.get("/").text
    card = body[body.index('id="chartReading"'):body.index('id="chartKicker"')]
    block = card[card.index('<p class="guide-topcta-terms'):card.index('id="crLocked"')]
    terms = block[:block.index("</p>") + 4]
    assert flat(terms) == "$4.99 once · 7-day money-back · no signup, no subscription · card, PayPal, Apple/Google Pay"
    assert terms.count("<span") == 1
    assert "/start" not in flat(block)
    assert '<details class="guide-terms-more"' in block
    assert "How checkout works (2 steps · ~10s)" in flat(block)
    for fact in ("email + payment only", "no birth date", "local VAT may apply at checkout",
                 "about 30 seconds", "7-day money-back guarantee"):
        assert fact in flat(block), fact
    # the old visible next-line span is gone from the solo card
    assert "guide-terms-next" not in CHART_TMPL


def test_go_watch_hold_is_one_wording_across_the_site(client):
    for path in ("/", "/bazi-calculator", "/bazi-compatibility",
                 "/2027-fire-goat-bazi", "/day-master", "/day-master/jia-wood"):
        low = flat(client.get(path).text).lower()
        assert "go / wait / hold" not in low, path
        assert "go/wait/hold" not in low, path
        assert "go, wait or hold" not in low, path
    fire = flat(client.get("/2027-fire-goat-bazi").text)
    assert "the 12-month Go / Watch / Hold calendar" in fire
    card = client.get("/").text
    assert "2027 month by month — Go / Watch / Hold" in flat(card)
    assert "12 months marked Go, Watch or Hold, with dates." in flat(card)
    # the report's own wording has been Go / Watch / Hold all along
    assert "Go / Watch / Hold" in (ROOT / "report_calendar.py").read_text(encoding="utf-8")


# ---------------------------------------------------------------------------
# Measurement: the four funnel events, whitelisted and out of the human funnel
# ---------------------------------------------------------------------------

def test_track_js_sends_the_funnel_events_once_per_session():
    assert '"top-cta": "top_cta_click"' in TRACK_JS
    assert "window.ksTrackOnce" in TRACK_JS
    for name in FUNNEL_EVENTS:
        assert f'"{name}"' in TRACK_JS
    assert 'link.getAttribute("data-track-extra")' in TRACK_JS
    assert 'window.ksTrackOnce("hook_dob_focus")' in LANDING_JS
    assert 'window.ksTrackOnce("dob_sheet_open")' in LANDING_JS
    assert 'window.ksTrackOnce("dob_sheet_open")' in GUIDE_JS


def test_the_funnel_events_are_whitelisted_and_filed_by_page(client, app_module):
    steps = (("hook_dob_focus", "home", "/"),
             ("dob_sheet_open", "home", "/"),
             ("sample_chart_open", "calculator", "/bazi-calculator"),
             ("top_cta_click", "calculator", "/bazi-calculator"))
    for event, page, _route in steps:
        response = client.post("/api/track", json={"event": event, "page": page}, headers=HUMAN)
        assert response.status_code == 204
    rows = _rows(app_module)
    for event, _page, route in steps:
        assert rows[(event, route)] == 1, event
    # the new steps are counts beside the funnel, never a funnel step themselves
    funnel = app_module.analytics.funnel(app_module.store.event_rows("2000-01-01"))
    for step in ("home_views", "chart_previews", "checkout_clicks", "demo_starts", "paid_pings"):
        assert funnel[step] == 0, step
    # an unknown name is still dropped
    client.post("/api/track", json={"event": "made_up_step"}, headers=HUMAN)
    assert ("made_up_step", "/") not in _rows(app_module)


def test_a_test_header_probe_never_touches_the_human_funnel(client, app_module):
    probe = dict(HUMAN, **{"x-ksaju-test": "1"})
    for event in FUNNEL_EVENTS:
        response = client.post("/api/track", json={"event": event, "page": "home"}, headers=probe)
        assert response.status_code == 204
    assert _rows(app_module, "events") == {}
    skipped = _rows(app_module, "skipped_events")
    assert skipped.get(("test", "hook_dob_focus", "/")) == 1
    assert skipped.get(("test", "top_cta_click", "/")) == 1
    funnel = app_module.analytics.funnel(app_module.store.event_rows("2000-01-01"))
    assert all(value == 0 for value in funnel.values())
