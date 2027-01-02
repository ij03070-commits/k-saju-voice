"""The four 2026-12-30 follow-ups, pinned:

1. 375x667 small-phone first screen: a short-and-narrow media query sets the
   home hero and the two chart tools tighter so the date field and the gold
   button (and, after a chart is drawn, the $4.99 door above the phone buy-bar)
   sit inside the first 667px — nothing removed, the 390x844 layout untouched.
2. The home h1, meta, OG/Twitter description and hero subtitle now promise the
   one turning-point month the free cut actually shows (it used to say "two
   turning-point months" while the free reveal names one 2027 month).
3. Eight-digit dates: year-first is certain; when both month-first and
   day-first are real dates (06072003) the browser language decides, and an
   impossible date (21st month, 29 Feb 1993, 31 Feb) is never returned.
4. ?card=marriage speaks marriage on arrival: its own lead, partner label,
   hookline and button — not the couple-page defaults.
"""

from __future__ import annotations

import re
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
SCRIPTS = ("static/landing.js", "static/guide_chart.js", "static/consult.js")
SHELF = (ROOT / "templates/_concern_shelf.html").read_text(encoding="utf-8")
GUIDE_JS = (ROOT / "static/guide_chart.js").read_text(encoding="utf-8")
CSS = (ROOT / "static/styles.css").read_text(encoding="utf-8")


# ---------------------------------------------------------------------------
# 1) 375x667 fold
# ---------------------------------------------------------------------------

def test_the_short_phone_media_query_sets_the_first_screen_tighter():
    i = CSS.index("@media (max-width: 400px) and (max-height: 720px)")
    block = CSS[i:]
    # It lives at the end of the sheet, so it wins over the 640px rules above.
    assert i > CSS.index(".seo-tool-page .guide-value-anchor { font-size: 10.5px")
    for token in (
        ".hero-active .hook-h1 { font-size: 27px;",
        ".hero-active .hook-sub, .hero-active .hook p.hook-sub { font-size: 12.5px;",
        ".hook-cta { padding: 9px 14px; }",
        ".seo-tool-page .seo-doc h1 { font-size: 23px;",
        ".seo-tool-page .guide-tool .calc-btn { min-height: 46px;",
        ".chart-reading { padding: 12px 14px 14px; }",
        ".guide-topcta { margin: 8px 0 5px; padding: 10px 12px; }",
    ):
        assert token in block, token
    # Nothing is removed from the short screen's copy: the only display:none
    # rules are the two duplicated lines (the full "In your language" sentence
    # and the full optional summary), swapped for their short whole-sentence
    # spans so the one-line clamp no longer cuts a word — plus, since
    # 2027-01-02, the decorative closing kicker on phones and the “often
    # non-refundable” clause on the 360px phone (the $19–$25 anchor itself stays).
    block_rules = re.sub(r"/\*.*?\*/", "", block, flags=re.S)
    hidden = re.findall(r"([^{}]+)\{[^{}]*display:\s*none", block_rules)
    assert [h.strip() for h in hidden] == [
        ".hook .hook-lang .lang-full, .seo-lang .lang-full",
        ".seo-tool-page .optional-fields summary .opt-full",
        ".cr-elbar, .cr-tag, .cr-badge",
        ".cr-closing-kicker",
        ".cr-elbar, .cr-tag, .cr-badge",
        ".cr-topfree",
        ".guide-anchor-nr",
    ], hidden
    # The 390x844 layout is not touched by this query.
    assert "max-height: 720px" in block


def test_the_reading_card_cta_sits_above_the_phone_buy_bar():
    # The compact rule pulls the top door up by ~110px so the $4.99 button and
    # the free chat end above the fixed 61px buy-bar at 375x667.
    i = CSS.index("@media (max-width: 400px) and (max-height: 720px)")
    block = CSS[i:]
    assert ".cr-archetype { font-size: 23px; margin: 8px 0 2px; }" in block
    assert ".cr-verdict { font-size: 16.5px; line-height: 1.36; margin: 9px 0 10px; }" in block
    assert ".guide-topfree { min-height: 40px; padding: 8px 12px; }" in block
    # Touch targets: the gold buttons keep at least 40px of height.
    assert ".guide-topcta { margin: 8px 0 5px; padding: 10px 12px; }" in block


# ---------------------------------------------------------------------------
# 2) the home says one turning-point month, as the free cut shows
# ---------------------------------------------------------------------------

def test_the_home_first_screen_promises_one_month_not_two(client):
    body = client.get("/").text
    assert "Your 2027 has one turning-point month." in body
    assert "your one decisive 2027 month" in body
    assert "the two 2027 months that are yours" not in body
    assert "two turning-point months" not in body
    assert "Four Pillars, Day Master, Five Elements and your one decisive 2027 month" in body
    # CTA sub-line: "your 2027 month", not the old plural.
    assert "Four Pillars · Five Elements · your 2027 month · free, no signup, no card" in body
    assert "Four Pillars · Five Elements · 2027 months" not in body


def test_og_and_twitter_descriptions_say_one_decisive_month(client):
    body = client.get("/").text
    for prop in ('property="og:description"', 'name="twitter:description"'):
        i = body.index(prop)
        tag = body[i:body.index(">", i)]
        assert "your one decisive 2027 month free" in tag, prop
        assert "turning-point months" not in tag, prop
    meta = body[body.index('<meta name="description"'):]
    meta = meta[:meta.index(">")]
    assert "your one decisive 2027 month" in meta
    assert "the two 2027 months" not in meta


def test_the_not_sure_yet_card_speaks_the_same_cut(client):
    body = client.get("/").text
    i = body.index("Not sure yet?")
    card = body[i:i + 600]
    assert "one decisive 2027" in card
    assert "2027 months that press" not in card


# ---------------------------------------------------------------------------
# 3) eight-digit dates: locale decides the ambiguous reading, impossible dates fail
# ---------------------------------------------------------------------------

@pytest.mark.parametrize("asset", SCRIPTS)
def test_every_script_reads_ambiguous_eight_digits_by_browser_language(asset):
    js = (ROOT / asset).read_text(encoding="utf-8")
    assert "function prefersDayFirst()" in js
    assert 'const MONTH_FIRST_LANGS = ["zh", "ja", "ko"];' in js
    assert 'const MONTH_FIRST_EN = ["us", "ca", "ph"];' in js
    # Year-first wins outright when it is a real birth year.
    assert "if (real[0]) return candidates[0];" in js
    # Both month-first and day-first real (06072003): the language decides.
    assert "if (real[1] && real[2]) return prefersDayFirst() ? candidates[2] : candidates[1];" in js
    # Only one real: that one, even when it is day-first (21101993).
    assert "if (real[1]) return candidates[1];" in js
    assert "if (real[2]) return candidates[2];" in js
    # Every candidate passes dateParts (real calendar date, month 1-12) first.
    assert "const parts = dateParts(iso);" in js
    assert "return !!(parts && parts.year >= 1900 && parts.year <= 2050);" in js
    # The named-date path also validates the calendar date (31/02/1993 fails).
    assert "if (dateParts(iso)) return iso;" in js
    assert "if (dateParts(dmy)) return dmy;" in js


def test_the_short_digit_parser_is_unchanged_by_the_eight_digit_work():
    for asset in SCRIPTS:
        js = (ROOT / asset).read_text(encoding="utf-8")
        assert "function isoFromShortDigits(digits)" in js
        assert "function snapTypedDate(field)" in js


# ---------------------------------------------------------------------------
# 4) ?card=marriage arrives speaking marriage
# ---------------------------------------------------------------------------

def test_the_marriage_card_carries_its_own_lead_partner_label_and_button():
    block = GUIDE_JS[GUIDE_JS.index("  const CARD_ARRIVAL = {"):GUIDE_JS.index("  function applyQueryCard()")]
    marriage = block[block.index("marriage: {"):]
    ex = block[:block.index("marriage: {")]
    assert 'h1: "Marriage & Compatibility: two charts, side by side",' in marriage
    assert "lead: \"Two birth dates: your day masters, the spouse palaces, and the one 2027 month you share." in marriage
    assert "the one 2027 month you share" in marriage
    assert 'hookline: "Enter both birth dates — how your two charts meet for marriage,' in marriage
    assert "partner: \"Your partner's date of birth\"," in marriage
    assert 'button: "See our free marriage chart →"' in marriage
    # ex keeps its optional-partner wording.
    assert 'partner: "Their date of birth (optional)",' in ex
    assert "the one 2027 month you share" in ex
    # No plural "2027 months" promise left in the arrival copy.
    assert "2027 months" not in block
    # The script still writes every one of those five spots.
    body = GUIDE_JS[GUIDE_JS.index("  function applyQueryCard()"):]
    body = body[:body.index("\n  function ", 10)]
    for sel in (".seo-doc h1", ".seo-lead", ".seo-hookline", 'label[for="partnerDate"]', "#chartBtn"):
        assert sel in body, sel
    assert "if (lead && copy.lead) lead.textContent = copy.lead;" in body


def test_the_shelf_still_links_marriage_with_concern_and_card():
    assert 'href="/bazi-compatibility?concern=love&amp;card=marriage#guideTool"' in SHELF
    assert 'data-card="marriage"' in SHELF


# ---------------------------------------------------------------------------
# 5) dead compat-lockbox CSS and saju.pair_lock_hook() are gone
# ---------------------------------------------------------------------------

def test_the_unused_compat_lockbox_css_and_pair_lock_hook_are_removed():
    assert "compat-lockbox" not in CSS
    assert "compat-seal" not in CSS
    saju_src = (ROOT / "saju.py").read_text(encoding="utf-8")
    assert "def pair_lock_hook" not in saju_src
    assert "def lock_hooks(chart" in saju_src


def test_public_pages_keep_the_anchor_price_and_bans(client):
    for path in ("/", "/bazi-calculator", "/bazi-compatibility"):
        body = client.get(path).text.lower()
        assert "$4.99" in body and "7-day money-back guarantee" in body, path
        for bad in ("final sale", "no refunds", "was $7.99", "launch special",
                    "1-minute free", "guaranteed accuracy"):
            assert bad not in body, (path, bad)
