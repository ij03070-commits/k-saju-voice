"""The two tool pages' phone first screen reads like home (2027-01-02 night).

Quora traffic fell straight onto /bazi-calculator and /bazi-compatibility, yet
on a 390x844 phone the date field sat at y=483 and the gold button ended at
y=644 / 715 (home: field 220, button 344). On a phone only, the tool pages now
order the same column as the home first screen:

    eyebrow -> h1 -> lead (13px, 2 lines) -> the form (date field, optional
    fold, gold button, one-line trust, sample tap) -> language -> hookline ->
    the four question cards -> the rest

Nothing leaves the DOM (the source order is unchanged, so search and desktop
keep the page they had); the phone order is set with flex `order`. The trust
line under the button swaps to its one-line short form ("$4.99 one-time · No
signup · 7-day refund"), the optional fold shows its compact summary, the
empty form message takes no height, and a phone tap on a date field opens the
same one-tap sheet (#ksDateSheet) the home first screen uses.
"""

from __future__ import annotations

import html
import re
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
CSS = (ROOT / "static" / "styles.css").read_text(encoding="utf-8")
GUIDE_JS = (ROOT / "static" / "guide_chart.js").read_text(encoding="utf-8")
TOOL_TMPL = (ROOT / "templates" / "_guide_tool.html").read_text(encoding="utf-8")
TOOL_PAGES = ("/bazi-calculator", "/bazi-compatibility")
SHORT_TRUST = "$4.99 one-time · No signup · 7-day refund"
FULL_TRUST = ("No $30–$60 report walls · no forced signup · no subscription — "
              "$4.99 one-time (7-day money-back guarantee)")


def flat(markup: str) -> str:
    text = re.sub(r"<[^>]+>", " ", markup)
    return re.sub(r"\s+", " ", html.unescape(text)).strip()


# ---------------------------------------------------------------------------
# 1) the phone order: form first, the rest after it (DOM order unchanged)
# ---------------------------------------------------------------------------

def test_the_tool_pages_render_the_same_dom_order_as_before(client):
    for path in TOOL_PAGES:
        body = client.get(path).text
        # The source order is kept: search and desktop keep the page they had.
        assert body.index('class="seo-lead"') < body.index('class="seo-lang"') < body.index('class="seo-hookline"')
        assert body.index('class="seo-hookline"') < body.index('class="concern-shelf') < body.index('id="guideTool"')
        assert body.index('id="birthDate"') < body.index('id="chartBtn"')


def test_the_phone_flex_order_puts_the_form_right_under_the_lead():
    i = CSS.index("/* ---------- 2027-01-02 night: the two tool pages' first screen reads like home")
    block = CSS[i:CSS.index("@media (max-width: 400px) and (max-height: 720px)", i)]
    assert "@media (max-width: 640px)" in block
    for rule in (
        ".seo-tool-page .seo-doc { display: flex; flex-direction: column; }",
        ".seo-tool-page .seo-doc > .guide-tool { order: 1;",
        ".seo-tool-page .seo-doc > .seo-lang { order: 2;",
        ".seo-tool-page .seo-doc > .seo-hookline { order: 3;",
        ".seo-tool-page .seo-doc > .concern-shelf-paper { order: 4;",
        ".seo-tool-page .seo-doc > .seo-body { order: 7;",
        ".seo-tool-page .seo-doc > .seo-related { order: 10;",
        ".seo-tool-page .seo-doc > .seo-lead {",
        "-webkit-line-clamp: 2;",
        "font-size: 13px;",
    ):
        assert rule in block, rule
    # Phone only: the rule lives inside the 640px query and nothing above it changed.
    media = block.index("@media (max-width: 640px)")
    assert block.index(".seo-tool-page .seo-doc > .guide-tool") > media
    assert ".seo-tool-page .seo-doc > .guide-tool" not in CSS[:i]


# ---------------------------------------------------------------------------
# 2) the one-line trust, the compact fold summary, no empty message height
# ---------------------------------------------------------------------------

def test_the_trust_line_carries_the_short_phone_form_and_the_full_sentence():
    assert '<span class="gva-full">' in TOOL_TMPL and '<span class="gva-short">' in TOOL_TMPL
    assert "{{ price }} one-time · No signup · 7-day refund" in flat(TOOL_TMPL)
    assert FULL_TRUST.replace("$4.99", "{{ price }}") in flat(TOOL_TMPL)
    assert ".gva-short { display: none; }" in CSS
    assert ".seo-tool-page .guide-value-anchor .gva-full { display: none; }" in CSS
    assert ".seo-tool-page .guide-value-anchor .gva-short { display: inline; }" in CSS
    assert ".seo-tool-page .guide-value-anchor { margin-top: 6px; white-space: nowrap; text-align: center; }" in CSS


@pytest.mark.parametrize("path", TOOL_PAGES)
def test_both_tool_pages_keep_both_trust_forms_and_the_price(client, path):
    body = client.get(path).text
    text = flat(body)
    assert FULL_TRUST in text, path
    assert SHORT_TRUST in text, path
    # The short line sits inside the same anchor, after the CTA.
    assert body.index('id="chartBtn"') < body.index('class="guide-tool-fine guide-value-anchor"'), path
    anchor = body[body.index('class="guide-tool-fine guide-value-anchor"'):]
    anchor = anchor[:anchor.index("</p>")]
    assert anchor.index("gva-full") < anchor.index("gva-short"), path


def test_the_phone_fold_summary_and_the_empty_message_are_compact():
    i = CSS.index("/* ---------- 2027-01-02 night: the two tool pages' first screen reads like home")
    block = CSS[i:CSS.index("@media (max-width: 400px) and (max-height: 720px)", i)]
    assert ".seo-tool-page .optional-fields summary .opt-full { display: none; }" in block
    assert ".seo-tool-page .optional-fields summary .opt-compact { display: inline; font-size: 11px; }" in block
    assert ".seo-tool-page .guide-calc-form .form-msg:empty { min-height: 0; margin-top: 0; }" in block
    assert ".seo-tool-page .guide-sample-row .guide-try { min-height: 40px;" in block
    # The compact summary span still exists in the template (both lines kept).
    assert 'class="opt-full"' in TOOL_TMPL and 'class="opt-compact"' in TOOL_TMPL


# ---------------------------------------------------------------------------
# 3) a phone tap on a date field opens the one-tap sheet
# ---------------------------------------------------------------------------

def test_the_guide_script_opens_the_sheet_on_a_phone_date_tap():
    assert "function wirePhoneDateSheet()" in GUIDE_JS
    assert "function openSheetForDate(field, nativeSel)" in GUIDE_JS
    fn = GUIDE_JS[GUIDE_JS.index("function wirePhoneDateSheet()"):GUIDE_JS.index("function openSheetForDate(")]
    assert 'window.matchMedia("(pointer: coarse)")' in fn
    assert '["pointerdown", "mousedown"].forEach((name) => field.addEventListener(name, (event) => {' in fn
    assert 'field.addEventListener("click", (event) => {' in fn
    assert "openSheetForDate(field, ids[1]);" in fn
    assert '[["#birthDate", "#birthDateNative"], ["#partnerDate", "#partnerDateNative"]]' in fn
    # the sheet keeps its shared copy; title and go label can be named per door
    assert "pending.goText ||" in GUIDE_JS
    assert "pending.title ||" in GUIDE_JS
    after = GUIDE_JS[GUIDE_JS.index("function openSheetForDate("):GUIDE_JS.index("/* A birth date carried in the address")]
    assert 'mode: "chart"' in after
    assert "form.requestSubmit()" in after
    assert "Pick their birth date \\u2014 3 taps, no typing" in after
    assert "See our free couple chart \\u2192" in after
    # A plain two-date page keeps the first date and waits for theirs;
    # the one-date Love & Ex arrival submits at once.
    assert "isCompatPage() && partnerField && partnerField.offsetParent !== null && !partnerSet" in after
    assert "Your date is set — now add theirs (optional), then tap the button below." in after
    # wired once at boot, after the date pairs
    init = GUIDE_JS[GUIDE_JS.index("function init() {"):GUIDE_JS.index("if (document.readyState")]
    assert init.index('wireDatePair("#partnerDate", "#partnerDateNative");') < init.index("wirePhoneDateSheet();")
    assert init.count("wirePhoneDateSheet();") == 1


def test_the_tap_is_counted_in_the_test_bucket_only_like_home():
    fn = GUIDE_JS[GUIDE_JS.index("function wirePhoneDateSheet()"):GUIDE_JS.index("function openSheetForDate(")]
    assert 'window.ksTrackOnce("hook_dob_focus")' in fn
    # dob_sheet_open is sent by the sheet itself (already pinned by the funnel test)
    sheet = GUIDE_JS[GUIDE_JS.index("const dateSheet = (() => {"):GUIDE_JS.index("function wireDatePair")]
    assert 'window.ksTrackOnce("dob_sheet_open")' in sheet


def test_the_guide_script_still_parses():
    esprima = pytest.importorskip("esprima", reason="js syntax check needs esprima")
    esprima.parseScript(GUIDE_JS)
