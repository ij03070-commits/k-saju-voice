"""The tool pages' "Try a sample" card names itself at the top and hands back
the date field (2026-12-30 22:30 cycle).

A tap on "Try a sample chart →" (/bazi-calculator), "Try a sample couple →"
(/bazi-compatibility) or "Try a sample love chart →" (the Love & Ex Timing
arrival) draws the same Hanji reveal card a visitor's own chart draws and
scrolls to it. Until now the card opened with "YOUR FREE 2027 REVEAL" (or
"THE TWO OF YOU · FREE 2027 REVEAL"), and the word "sample" sat only in the
kicker under the whole card and in the form message ~800px above — both off
screen by the time the card is at the top. The card now carries a sample bar
at its head ("Sample chart · not yours" / "Sample couple · not yours") with
the 1992-05-18 London date and one way back to the date field ("Enter your
own birth date ↑" — guide_chart.js backToOwnDate). A real submit hides the
bar again. Price, the free cut and the terms are untouched.
"""

from __future__ import annotations

from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]


def _guide_js() -> str:
    return (ROOT / "static" / "guide_chart.js").read_text(encoding="utf-8")


def _styles() -> str:
    return (ROOT / "static" / "styles.css").read_text(encoding="utf-8")


# ---------------------------------------------------------------------------
# 1) The markup: a hidden sample bar at the head of both reveal cards
# ---------------------------------------------------------------------------

def test_calculator_carries_the_solo_sample_bar_hidden(client):
    body = client.get("/bazi-calculator").text
    assert 'id="crSample" hidden' in body
    assert "Sample chart · not yours" in body
    assert "The 1992-05-18 London chart." in body
    assert 'id="crOwnDate"' in body
    assert "Enter your own birth date ↑" in body
    # The solo bar sits inside the Hanji card, right after its head.
    card = body[body.index('id="chartReading"'):]
    card = card[:card.index('id="crVerdict"')]
    assert 'id="crSample"' in card
    assert card.index('id="crEyebrow"') < card.index('id="crSample"') < card.index('id="crArchetype"')
    # The couple page's pair card is not rendered on the calculator.
    assert 'id="compatSample"' not in body


def test_compatibility_carries_both_sample_bars_hidden(client):
    body = client.get("/bazi-compatibility").text
    assert 'id="crSample" hidden' in body
    assert 'id="compatSample" hidden' in body
    assert "Sample couple · not yours" in body
    assert "1992-05-18 London + 1991-09-14 Seoul." in body
    assert 'id="compatOwnDate"' in body
    assert "Enter your own birth dates ↑" in body
    pair = body[body.index('id="chartCompat"'):]
    pair = pair[:pair.index('id="compatDay"')]
    assert pair.index('id="compatEyebrow"') < pair.index('id="compatSample"') < pair.index('id="compatArchetype"')


def test_the_home_page_gets_the_same_hidden_bar_and_no_sample_reading(client):
    # The home page includes the same partial; its sample never opens the
    # reading card (the sample banner above it does that job), so the bar is
    # present but hidden and the home sample path is unchanged.
    body = client.get("/").text
    assert 'id="crSample" hidden' in body
    assert "sampleOwn" in body
    assert body.count('id="crSample"') == 1


def test_the_sample_bar_promises_nothing_and_sells_nothing(client):
    for path in ("/bazi-calculator", "/bazi-compatibility"):
        body = client.get(path).text
        bar = body[body.index('id="crSample"'):]
        bar = bar[:bar.index("</div>")]
        low = bar.lower()
        for banned in ("guaranteed", "price", "$4.99", "free reading", "unlock"):
            assert banned not in low, (path, banned)
    # The price and the free cut stay what they were.
    calc = client.get("/bazi-calculator").text
    assert "$4.99" in calc and "7-day money-back guarantee" in calc
    assert 'id="guideTopCta"' in calc


# ---------------------------------------------------------------------------
# 2) The script: on for a sample, off for the visitor's own chart
# ---------------------------------------------------------------------------

def test_open_guide_sample_turns_the_right_bar_on():
    js = _guide_js()
    open_block = js[js.index("async function openGuideSample()"):js.index("/* ---------- boot ---------- */")]
    assert "setSampleBar(true, pairSample);" in open_block
    # The sample bar comes on before the page scrolls to the card.
    assert open_block.index("setSampleBar(true, pairSample);") < open_block.index("jumpToResult();")
    # The sample still renders with no birth of the visitor's own.
    assert "render(data, null);" in open_block
    assert "lastBirth = birth;" in js


def test_own_submit_clears_the_sample_bar():
    js = _guide_js()
    submit_block = js[js.index("async function submit(event)"):js.index("/* ---------- a sample reading before any date is typed ---------- */")]
    assert "render(data, birth, partner);" in submit_block
    assert "setSampleBar(false, false);" in submit_block
    assert submit_block.index("setSampleBar(false, false);") < submit_block.index("jumpToResult();")


def test_set_sample_bar_only_ever_shows_one_bar():
    js = _guide_js()
    block = js[js.index("function setSampleBar(on, pair)"):js.index("function backToOwnDate()")]
    assert 'const solo = $("#crSample");' in block
    assert 'const duo = $("#compatSample");' in block
    assert "if (solo) solo.hidden = !(on && !pair);" in block
    assert "if (duo) duo.hidden = !(on && pair);" in block


def test_the_own_date_button_scrolls_back_to_the_field_and_focuses_it():
    js = _guide_js()
    block = js[js.index("function backToOwnDate()"):js.index("/* ---------- boot ---------- */")]
    assert 'const field = $("#birthDate");' in block
    assert "window.scrollTo({ top: Math.max(0, y), behavior: \"smooth\" });" in block
    assert "field.focus({ preventScroll: true })" in block
    # Both sample bars' buttons are wired in init, the same one handler.
    assert '["#crOwnDate", "#compatOwnDate"].forEach((sel) => {' in js
    assert 'if (btn) btn.addEventListener("click", backToOwnDate);' in js


# ---------------------------------------------------------------------------
# 3) The style: the bar reads on a phone and stays inside the card
# ---------------------------------------------------------------------------

def test_the_sample_bar_is_styled_in_the_sheet():
    css = _styles()
    assert ".cr-sample {" in css
    assert ".cr-sample-tag {" in css
    assert ".cr-sample-text {" in css
    assert ".cr-sample-own {" in css
    block = css[css.index(".cr-sample {"):css.index(".cr-sample-own:hover")]
    assert "border: 1px dashed var(--cr-accent-line)" in block
    assert "display: flex; flex-wrap: wrap" in block
    assert "text-decoration: underline" in block
    # [hidden] still wins over the flex display the bar sets for itself.
    assert "[hidden] { display: none !important; }" in css
