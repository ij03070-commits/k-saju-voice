"""The guide pages' own birth-date field (2027-01-01 22:30 round).

The ten day-master guides, the day-master hub and the 2027 Fire Goat guide
carried only a link to /bazi-calculator: a reader who already had a birth date
typed it nowhere on the page they were reading, clicked through, and typed it
again on the calculator. Each of those twelve guide pages now opens its top
row with the date field itself plus the gold button; the form submits the date
as /bazi-calculator?dob=YYYY-MM-DD and guide_chart.js fills the calculator's
own field and draws the free chart at once (core line + one decisive 2027
month + the $4.99 locked rows) — one date, typed once.

These tests pin the markup, the two scripts and the house rules:

* all twelve guide pages carry the quick form, above the article body, with the
  label, the dob field, the submit button and a status line; the two tool pages
  do not (they draw the chart in place already);
* the guide pages stay guides: no guideTool / chartReading / guide_chart.js /
  buy-bar / teaser.css appear on them;
* guide_chart.js reads ?dob= on the calculator page (not the couple page),
  fills the date, takes dob out of the address, and submits;
* guide_quick.js normalises 19900315 / 03/15/1990 like the tool page, refuses
  an impossible date on the page with a plain message, and pre-fills the
  browser's own saved date;
* price, free cut and refund copy are unchanged.
"""

from __future__ import annotations

from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
TOOL_PAGES = ("/bazi-calculator", "/bazi-compatibility")
STEPS = ("jia-wood", "yi-wood", "bing-fire", "ding-fire", "wu-earth", "ji-earth",
         "geng-metal", "xin-metal", "ren-water", "gui-water")
GUIDE_PAGES = ("/2027-fire-goat-bazi", "/day-master") + tuple(f"/day-master/{s}" for s in STEPS)
GUIDE_JS = (ROOT / "static" / "guide_chart.js").read_text(encoding="utf-8")
QUICK_JS = (ROOT / "static" / "guide_quick.js").read_text(encoding="utf-8")
CSS = (ROOT / "static" / "styles.css").read_text(encoding="utf-8")


# ---------------------------------------------------------------------------
# 1) The form on every guide page, above the article
# ---------------------------------------------------------------------------

@pytest.mark.parametrize("path", GUIDE_PAGES)
def test_every_guide_page_carries_the_quick_birth_date_form(client, path):
    body = client.get(path).text
    for token in ('id="seoQuickForm"', 'action="/bazi-calculator"', 'method="get"',
                  'novalidate', 'for="seoQuickDob"', "Your birth date",
                  'id="seoQuickDob"', 'name="dob"', 'inputmode="numeric"',
                  'placeholder="YYYY-MM-DD"', 'maxlength="10"', 'autocomplete="bday"',
                  'id="seoQuickBtn"', 'type="submit"', "See my free chart →",
                  'id="seoQuickMsg"', 'aria-live="polite"'):
        assert token in body, (path, token)
    # The form sits above the article, right where the gold link used to be.
    assert body.index('id="seoQuickForm"') < body.index('class="seo-body"'), path
    assert body.index('class="seo-cta-row seo-quick-row"') < body.index('id="seoQuickForm"'), path
    # Its script is loaded (and it is the only new script on a guide page).
    assert '/static/guide_quick.js' in body, path
    # The paid door stays under the field, unchanged.
    row = body[body.index('class="seo-cta-row seo-quick-row"'):]
    row = row[:row.index('class="seo-fine"')]
    assert "5-minute chat or voice reading" in row and "$4.99" in row, path
    assert 'href="/#pricing"' in row, path


@pytest.mark.parametrize("path", GUIDE_PAGES)
def test_the_guide_pages_stay_guides_without_the_in_place_tool(client, path):
    body = client.get(path).text
    for absent in ('id="guideTool"', 'id="chartReading"', 'id="guideBuybar"',
                   "/static/guide_chart.js", "/static/teaser.css"):
        assert absent not in body, (path, absent)
    # The old gold link copy is gone from the top row; the offer block's own
    # link to the calculator stays.
    assert ">See my free BaZi chart</a>" not in body, path


@pytest.mark.parametrize("path", TOOL_PAGES)
def test_the_tool_pages_do_not_get_the_quick_form(client, path):
    body = client.get(path).text
    assert 'id="seoQuickForm"' not in body, path
    assert "guide_quick.js" not in body, path
    assert 'id="guideTool"' in body, path


@pytest.mark.parametrize("path", GUIDE_PAGES)
def test_the_quick_form_keeps_the_house_copy_rules(client, path):
    body = client.get(path).text
    lower = body.lower()
    for banned in ("final sale", "no refunds", "was $7.99", "launch special",
                   "1-minute free", "free demo", "guaranteed accuracy", "guaranteed future"):
        assert banned not in lower, (path, banned)
    for claim in ("is guaranteed", "guaranteed to"):
        assert claim not in lower.replace("no outcome is guaranteed", ""), (path, claim)
    assert "7-day money-back guarantee" in body, path
    assert "$4.99" in body, path
    # The free cut is not touched by the field: the chart still opens on the
    # calculator, not here (so no paywall or price is written into the form).
    assert "Unlock the rest of 2027" not in body, path


# ---------------------------------------------------------------------------
# 2) The calculator reads ?dob=, fills the date and draws at once
# ---------------------------------------------------------------------------

def test_the_guide_chart_reads_dob_and_submits_once():
    assert "function applyQueryDob()" in GUIDE_JS
    block = GUIDE_JS[GUIDE_JS.index("function applyQueryDob()"):GUIDE_JS.index("/* ---------- boot ---------- */")]
    assert 'new URLSearchParams(window.location.search).get("dob")' in block
    assert "isoFromDateText(raw)" in block
    assert "const parts = dateParts(iso);" in block
    assert "field.value = iso;" in block
    assert 'const native = $("#birthDateNative");' in block
    assert 'url.searchParams.delete("dob");' in block
    assert 'window.history.replaceState(null, "", url.pathname + url.search + url.hash);' in block
    # Only the one-date calculator draws from the query; the couple page has
    # its own arrival rules and leaves the partner field alone.
    assert "if (isCompatPage()) return;" in block
    assert "if (parts.year < 1900 || parts.year > 2050) return;" in block
    assert "submit();" in block
    assert "preventDefault" not in block


def test_the_boot_calls_apply_query_dob_after_the_form_is_wired():
    init = GUIDE_JS[GUIDE_JS.index("function init() {"):]
    assert 'if (form) form.addEventListener("submit", submit);' in init
    assert init.index('form.addEventListener("submit", submit)') < init.index("applyQueryDob();")
    # Exactly one call site inside init (the definition is above boot).
    assert init.count("applyQueryDob();") == 1


# ---------------------------------------------------------------------------
# 3) The quick script on the guide pages
# ---------------------------------------------------------------------------

def test_the_quick_script_reads_the_date_like_the_tool_page():
    for token in ('document.getElementById("seoQuickForm")', 'document.getElementById("seoQuickDob")',
                  'document.getElementById("seoQuickMsg")', "function parseDate(raw)",
                  "function isoFromDigits(digits)", "function isoFromShortDigits(digits)",
                  "function dateParts(iso)", "function prefersDayFirst()",
                  "MONTH_FIRST_LANGS = [\"zh\", \"ja\", \"ko\"]", "MONTH_FIRST_EN = [\"us\", \"ca\", \"ph\"]",
                  "snapTypedDate", "19900315", "prefillSaved", 'localStorage.getItem("ksaju.birth")',
                  "/bazi-calculator?dob=", "encodeURIComponent(iso)",
                  'field.setAttribute("aria-invalid", "true")', "field.removeAttribute(\"aria-invalid\")",
                  "Enter your birth date as YYYY-MM-DD — for example 1990-03-15.",
                  "Please use a birth year between 1900 and 2050.",
                  "Opening your free chart…"):
        assert token in QUICK_JS, token
    # No page-built demo room, no external host, no personal data.
    assert "/demo" not in QUICK_JS
    assert "http://" not in QUICK_JS and "https://" not in QUICK_JS
    assert "fetch(" not in QUICK_JS


# ---------------------------------------------------------------------------
# 4) The styles
# ---------------------------------------------------------------------------

def test_the_quick_form_styles_are_served():
    for rule in (".seo-quick-form {", ".seo-quick-lbl {", ".seo-quick-line {",
                 '.seo-quick-line input[type="text"] {', ".seo-quick-btn {",
                 ".seo-quick-msg {", ".seo-quick-msg:empty { display: none; }",
                 '.seo-quick-line input[aria-invalid="true"]'):
        assert rule in CSS, rule
    block = CSS[CSS.index(".seo-quick-form {"):]
    block = block[:block.index("@media (max-width: 640px) {\n  /* the guide pages' quick date row")]
    # One row: the date field flexes, the gold button keeps its whole label.
    assert "display: flex; gap: 8px; align-items: stretch;" in block
    assert "font-size: 16px;" in block
    assert "white-space: nowrap;" in block
    # The 360px phone keeps a slightly smaller button so the placeholder and
    # the label both fit on the row.
    assert "@media (max-width: 370px)" in block and ".seo-quick-btn { padding: 10px 12px; font-size: 13px; }" in block
    # No display:none of the field, its label or the button.
    assert "display: none" in block and ".seo-quick-msg:empty { display: none; }" in block
    assert block.count("display: none") == 1
