"""Two mobile conversion frictions from the d0f487a report (2026-12-24):

1. On /bazi-compatibility the 390x844 first screen ended at the submit button's
   top edge (vTop 844, under a phone's address bar it was out of view). The
   guide tool pages now carry a body class and a phone-only tightening of the
   top spacing and type, and the compatibility lead says the same thing in
   fewer words, so the submit button sits well inside the first screen (local
   render: vTop 591, bottom 641 at 390x844; desktop unchanged).
2. The home bottom bar's subtitle stayed "Free 2027 chart first ..." even after
   the visitor drew their own chart. Once a real chart (solo or couple) is
   drawn, the subtitle now switches to the chart-ready line; before a chart and
   on the sample it stays the promise. On a phone the ready line is shown under
   the price (the bar grows from 61px to 75px and the page keeps 88px of room
   below it); the sample keeps the compact bar.
"""

from __future__ import annotations

import html
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]

READY_SOLO = "Your 2027 chart is ready · $4.99 one-time · 7-day refund"
READY_PAIR = "Your couple chart is ready · $4.99 one-time · 7-day refund"
PROMISE = "Free 2027 chart first · AI guide · once · 7-day money-back"
FORBIDDEN = ("final sale", "no refunds", "was $7.99", "Launch Special", "1분 무료 체험")


def flat(markup: str) -> str:
    text = re.sub(r"<[^>]+>", " ", markup)
    return re.sub(r"\s+", " ", html.unescape(text)).strip()


# ---------------------------------------------------------------------------
# 1) /bazi-compatibility: the submit button inside the first phone screen
# ---------------------------------------------------------------------------

def test_the_guide_tool_pages_mark_their_tool_on_the_body(client):
    compat = client.get("/bazi-compatibility").text
    assert '<body class="seo-tool-page seo-tool-compatibility">' in compat
    calc = client.get("/bazi-calculator").text
    assert '<body class="seo-tool-page seo-tool-calculator">' in calc
    # Pages without a tool keep the plain body (nothing else changed).
    other = client.get("/2027-fire-goat-bazi").text
    assert '<body class="seo-tool-page' not in other


def test_the_compatibility_lead_is_the_short_version(client):
    body = client.get("/bazi-compatibility").text
    lead = flat(body[body.index('class="seo-lead"'):body.index('class="seo-hookline"')])
    # Short enough to end whole inside the two-line phone clamp (375x667 and
    # 360x640) and the three-line 390x844 clamp: the old 200-character lead was
    # cut mid-sentence right above the date fields.
    assert ("Two birth dates: your day masters, the spouse palaces, and the 2027 months "
            "you share. Free.") in lead
    # The hookline the guide-chart test pins is unchanged.
    assert "Your Hanji reading card + Day Master seal + 2027 guide — free in seconds." in body


def test_the_phone_tightening_rules_exist_for_the_guide_tools():
    css = (ROOT / "static" / "styles.css").read_text(encoding="utf-8")
    block = css[css.index("/* ---------- Guide tool pages: the submit button inside the first phone screen"):]
    for token in (
        "@media (max-width: 640px)",
        ".seo-tool-page .topbar",
        ".seo-tool-page .seo-crumbs",
        ".seo-tool-page .seo-doc .eyebrow",
        ".seo-tool-page .seo-doc h1",
        ".seo-tool-page .seo-lead",
        ".seo-tool-page .seo-hookline",
        ".seo-tool-page .guide-tool",
        ".seo-tool-page .guide-tool .guide-calc-form .field",
        ".seo-tool-page .guide-tool .guide-calc-form .optional-fields",
        ".seo-tool-page .optional-fields summary",
    ):
        assert token in block, token
    # Phone-only: nothing in the block applies above 640px.
    first_media = block.index("@media (max-width: 640px)")
    assert block.index(".seo-tool-page .seo-doc h1") > first_media


# ---------------------------------------------------------------------------
# 2) The home bottom bar subtitle switches to the chart-ready line
# ---------------------------------------------------------------------------

def test_the_home_bottom_bar_carries_both_ready_lines_and_the_promise(client):
    body = client.get("/").text
    bar = body[body.index('class="mobile-buybar"'):body.index("</div>", body.index('class="mobile-buybar"'))]
    assert f'data-ready-solo="{READY_SOLO}"' in bar
    assert f'data-ready-pair="{READY_PAIR}"' in bar
    # The server-rendered default (before any chart, and the sample) is unchanged.
    assert f"<span>{PROMISE}</span>" in bar
    assert "Free 2027 chart first" in bar


def test_the_bar_script_switches_on_a_real_chart_and_keeps_the_promise_for_the_sample():
    src = (ROOT / "static" / "landing.js").read_text(encoding="utf-8")
    assert "function setBuyBarChartState(state)" in src
    assert 'bar.dataset.readySolo || BUY_BAR_PROMISE' in src
    assert 'bar.dataset.readyPair || BUY_BAR_PROMISE' in src
    assert 'span.dataset.chartReady = state' in src
    assert 'document.body.classList.toggle("mb-ready", ready)' in src
    # The sample branch sets the promise; a real chart sets solo or pair.
    render = src[src.index("function render(data, options)"):src.index("function freeChatHref(")]
    assert 'setBuyBarChartState("sample");' in render
    assert 'setBuyBarChartState(compat && partnerChart ? "pair" : "solo");' in render
    assert render.index('setBuyBarChartState("sample");') < render.index('setBuyBarChartState(compat && partnerChart')


def test_the_ready_subtitle_shows_on_a_phone_and_the_room_is_kept_below_it():
    css = (ROOT / "static" / "styles.css").read_text(encoding="utf-8")
    assert ".mobile-buybar .mb-copy span[data-chart-ready] { display: block;" in css
    assert "body.mb-on.mb-ready:not(.room) .wrap { padding-bottom: 88px; }" in css
    # Before a chart and on the sample the phone bar stays compact (span hidden).
    assert ".mobile-buybar .mb-copy span { display: none; }" in css


# ---------------------------------------------------------------------------
# Price, refund policy and forbidden copy
# ---------------------------------------------------------------------------

def test_price_refund_policy_and_no_forbidden_copy(client):
    for path in ("/", "/bazi-compatibility", "/bazi-calculator"):
        body = client.get(path).text
        flat_body = flat(body)
        assert "$4.99" in body, path
        assert "7-day money-back guarantee" in flat_body, path
        lowered = flat_body.lower()
        for bad in FORBIDDEN:
            assert bad.lower() not in lowered, (path, bad)
