"""The guide pages' mid-article birth-date field and price anchor (2027-01-02 12:30 round).

Measured on the live guide pages at 390x844 before this round: the top row
takes a birth date, but from that row down to the first link (the sibling day
masters, or the offer block at the end) there were 2,700–7,000px with no
interactive element — including the paragraphs that tell the reader to open
their own chart ("Find your own chart", "Find yours in ten seconds", "The
months in words"). A reader who decides to look at that moment had to scroll
back to the top or retype the date on /bazi-calculator.

This round adds:

* a second quick date form (``#seoMidForm``) under that paragraph on all twelve
  guide pages — same one field, gold button, GET to /bazi-calculator?dob= —
  and guide_quick.js wires every ``form.seo-quick-form`` on the page with the
  same date rules, its own status line and the same saved-date pre-fill;
* the same market line the drawn card carries above its one $4.99 door
  (``$19–$25 elsewhere, often non-refundable → here $4.99 once: chat or voice reading,
  month-by-month 2027 report, custom talisman``) in the guide's top row and
  offer block, and a checkout-facts line in the offer (one-time, no signup or
  subscription, local VAT may apply at checkout, ways to pay, 7-day refund);
* the fine print under the guide row names the VAT at checkout as well.

The two tool pages keep their own layout: no mid form, no guide anchor.
"""

from __future__ import annotations

import html
import re
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
TOOL_PAGES = ("/bazi-calculator", "/bazi-compatibility")
STEPS = ("jia-wood", "yi-wood", "bing-fire", "ding-fire", "wu-earth", "ji-earth",
         "geng-metal", "xin-metal", "ren-water", "gui-water")
GUIDE_PAGES = ("/2027-fire-goat-bazi", "/day-master") + tuple(f"/day-master/{s}" for s in STEPS)
CSS = (ROOT / "static" / "styles.css").read_text(encoding="utf-8")
QUICK_JS = (ROOT / "static" / "guide_quick.js").read_text(encoding="utf-8")
TEMPLATE = (ROOT / "templates" / "seo_page.html").read_text(encoding="utf-8")
CHART_TMPL = (ROOT / "templates" / "_chart_reading.html").read_text(encoding="utf-8")

COMPETITORS = ("daily oracle", "bazisun", "multifate", "tenmiki", "guanxiang",
               "ba-zi.ai", "trybazi", "bazicalc", "용용사주", "themyeong")

# Where the mid form sits on each guide: right after the paragraph that names it.
MID_AFTER = {
    "/day-master": "Find yours in ten seconds",
    "/2027-fire-goat-bazi": "The months in words",
}
for _s in STEPS:
    MID_AFTER[f"/day-master/{_s}"] = "Find your own chart"


def flat(markup: str) -> str:
    text = re.sub(r"<[^>]+>", " ", markup)
    return re.sub(r"\s+", " ", html.unescape(text)).strip()


# ---------------------------------------------------------------------------
# 1) The mid-article form on every guide page
# ---------------------------------------------------------------------------

@pytest.mark.parametrize("path", GUIDE_PAGES)
def test_every_guide_page_carries_the_mid_quick_form(client, path):
    body = client.get(path).text
    for token in ('id="seoMidForm"', 'action="/bazi-calculator"', 'method="get"',
                  'class="seo-quick-form seo-quick-mid"', 'novalidate',
                  'for="seoMidDob"', "Your birth date",
                  'id="seoMidDob"', 'name="dob"', 'inputmode="numeric"',
                  'placeholder="YYYY-MM-DD"', 'maxlength="10"', 'autocomplete="bday"',
                  'id="seoMidBtn"', 'type="submit"', "See my free chart →",
                  'id="seoMidMsg"', 'role="status"', 'aria-live="polite"'):
        assert token in body, (path, token)
    # The mid form lives inside the article body, not above it, and the top
    # form keeps its own ids.
    assert body.index('class="seo-body"') < body.index('id="seoMidForm"'), path
    assert body.index('id="seoQuickForm"') < body.index('id="seoMidForm"'), path
    assert body.count('id="seoQuickForm"') == 1 and body.count('id="seoMidForm"') == 1, path
    # The form is one field and one button, with no link or price in it.
    block = body[body.index('id="seoMidForm"') - 80:]
    block = block[:block.index("</form>") + len("</form>")]
    assert "<a " not in block and "$4.99" not in block and "Unlock" not in block, path
    assert block.count("<input") == 1 and block.count("<button") == 1, path


@pytest.mark.parametrize("path", GUIDE_PAGES)
def test_the_mid_form_sits_under_its_own_paragraph(client, path):
    body = client.get(path).text
    heading = MID_AFTER[path]
    h2 = f"<h2>{heading}</h2>"
    assert h2 in body, (path, h2)
    i = body.index(h2)
    j = body.index('id="seoMidForm"')
    assert i < j, path
    # It follows the paragraph it belongs to (no other h2 in between).
    assert "<h2>" not in body[i + len(h2):j], path
    # And the next heading after it comes after the form (the mid field is not
    # dropped at the end of the page).
    if path != "/2027-fire-goat-bazi":
        assert j < body.index("<h2>", i + len(h2)), path
    assert body.count('id="seoMidForm"') == 1, path


@pytest.mark.parametrize("path", GUIDE_PAGES)
def test_the_mid_form_keeps_the_house_copy_rules(client, path):
    body = client.get(path).text
    lower = body.lower()
    for banned in ("final sale", "no refunds", "was $7.99", "launch special",
                   "1-minute free", "free demo", "guaranteed accuracy", "guaranteed future"):
        assert banned not in lower, (path, banned)
    # The free cut stays sealed on the guide (the chart still opens on the
    # calculator); the mid form writes no unlock copy and no personal month.
    assert "Unlock the rest of 2027" not in body, path
    assert 'id="guideTool"' not in body and 'id="chartReading"' not in body, path
    assert "/static/guide_quick.js" in body, path


@pytest.mark.parametrize("path", TOOL_PAGES)
def test_the_tool_pages_keep_their_own_layout(client, path):
    body = client.get(path).text
    assert 'id="seoMidForm"' not in body and 'id="seoMidDob"' not in body, path
    # No guide top row on a tool page: any anchor here lives in the offer
    # block at the end (calculator keeps the solo offer), never above the
    # article, and the couple page (two charts) has none at all.
    if 'class="seo-anchor"' in body:
        assert body.index('class="seo-offer"') < body.index('class="seo-anchor"'), path
        assert path == "/bazi-calculator", path
    assert "guide_quick.js" not in body, path


# ---------------------------------------------------------------------------
# 2) The price anchor + checkout facts on the guide pages
# ---------------------------------------------------------------------------

@pytest.mark.parametrize("path", GUIDE_PAGES)
def test_the_guide_top_row_carries_the_price_anchor_below_the_paid_door(client, path):
    body = client.get(path).text
    row = body[body.index('class="seo-cta-row seo-quick-row"'):]
    row = row[:row.index('class="seo-body"')]
    assert 'class="seo-anchor"' in row, path
    # It sits under the paid door and above the fine print.
    assert row.index('href="/#pricing"') < row.index('class="seo-anchor"') < row.index('class="seo-fine"'), path
    anchor = row[row.index('class="seo-anchor"'):]
    anchor = anchor[:anchor.index("</p>") + len("</p>")]
    text = flat(anchor)
    assert "2027 BaZi reports" in text and "$19–$25" in text, path
    assert "often non-refundable" in text and "here" in text and "$4.99 once" in text, path
    assert "chat or voice reading" in text and "month-by-month 2027 report" in text and "custom talisman" in text, path
    assert "guaranteed" not in text.lower() and "%" not in text, path
    assert "<a " not in anchor, path
    assert not any(name in text.lower() for name in COMPETITORS), path


def _flat_anchor(doc: str, key: str) -> str:
    i = doc.index(key)
    start = doc.index(">", i) + 1
    end = doc.index("</p>", start)
    return flat(doc[start:end])


def test_the_guide_anchor_says_exactly_what_the_card_anchor_says():
    card_text = _flat_anchor(CHART_TMPL, 'id="crAnchor"').replace("$4.99 once", "{{ price }} once")
    tpl_anchor = TEMPLATE[TEMPLATE.index('class="seo-anchor"'):]
    tpl_anchor = tpl_anchor[:tpl_anchor.index("</p>") + len("</p>")]
    assert _flat_anchor("<p " + tpl_anchor, 'class="seo-anchor"') == card_text
    # The template prices from the one variable, never a hard-coded dollar.
    assert "$4.99" not in tpl_anchor and "{{ price }} once" in tpl_anchor


@pytest.mark.parametrize("path", GUIDE_PAGES)
def test_the_guide_offer_carries_the_anchor_and_the_checkout_facts(client, path):
    body = client.get(path).text
    offer = body[body.index('class="seo-offer"'):]
    offer = offer[:offer.index('class="seo-faq"')] if 'class="seo-faq"' in offer else offer
    # Order: bullets → anchor → the two buttons → checkout facts → disclaimer.
    assert (offer.index('class="seo-offer-list"') < offer.index('class="seo-anchor"')
            < offer.index('class="seo-cta-row"') < offer.index('class="seo-offer-terms"')
            < offer.index('class="seo-fine"')), path
    anchor = offer[offer.index('class="seo-anchor"'):]
    anchor = anchor[:anchor.index("</p>") + len("</p>")]
    atext = flat(anchor)
    assert "2027 BaZi reports" in atext and "$19–$25" in atext and "$4.99 once" in atext, path
    assert "often non-refundable" in atext, path
    terms = offer[offer.index('class="seo-offer-terms"'):]
    terms = terms[:terms.index("</p>") + len("</p>")]
    ttext = flat(terms)
    for fact in ("$4.99 once", "no signup, no subscription", "local VAT may apply at checkout",
                 "card, PayPal, Apple/Google Pay", "7-day money-back guarantee"):
        assert fact in ttext, (path, fact)
    # The offer's own doors are untouched: free chart first, the paid block.
    assert offer.count('href="/bazi-calculator"') >= 1 and "See my free chart first" in offer, path
    assert 'href="/#pricing"' in offer and "Book the 5 minutes · $4.99" in offer, path
    # The written report bullet now names the 12-month calendar the card locks.
    assert "the 12-month Go / Watch / Hold calendar" in offer, path


@pytest.mark.parametrize("path", GUIDE_PAGES)
def test_the_guide_fine_print_names_the_vat_at_checkout(client, path):
    body = client.get(path).text
    fine = body[body.index('class="seo-fine"'):]
    fine = fine[:fine.index("</p>") + len("</p>")]
    text = flat(fine)
    assert "Free chart, no email" in text, path
    assert "7-day money-back guarantee" in text, path
    assert "local VAT may apply at checkout" in text, path
    assert "Reviewed 13 December 2026" in text, path


def test_the_couple_offer_stays_without_the_solo_anchor(client):
    body = client.get("/bazi-compatibility").text
    assert 'class="seo-anchor"' not in body
    assert 'class="seo-offer-terms"' not in body
    # The couple offer keeps its own two-chart copy and its free-chart button.
    offer = body[body.index('class="seo-offer"'):]
    assert "Both charts are free and stay free" in offer
    assert "Open our free couple chart" in offer


# ---------------------------------------------------------------------------
# 3) guide_quick.js wires every quick form with the same rules
# ---------------------------------------------------------------------------

def test_the_quick_script_binds_every_quick_form():
    for token in ("function bindForm(form, field, msg)",
                  'document.querySelectorAll("form.seo-quick-form")',
                  'other.querySelector(\'input[name="dob"]\')',
                  'other.querySelector(".seo-quick-msg")',
                  "bindForm(form, field, msg);",
                  "if (other === form) continue;",
                  "function prefillSaved()"):
        assert token in QUICK_JS, token
    # One shared rule set: the date parser and the two messages appear once.
    assert QUICK_JS.count("function parseDate(raw)") == 1
    assert QUICK_JS.count("Enter your birth date as YYYY-MM-DD — for example 1990-03-15.") == 1
    assert QUICK_JS.count("Opening your free chart…") == 1
    # Still no network, no external host, no demo room minted in the script.
    assert "fetch(" not in QUICK_JS
    assert "http://" not in QUICK_JS and "https://" not in QUICK_JS
    assert "/demo" not in QUICK_JS


# ---------------------------------------------------------------------------
# 4) The styles
# ---------------------------------------------------------------------------

def test_the_mid_form_and_anchor_styles_are_served():
    for rule in (".seo-mid-quick {", ".seo-mid-quick .seo-quick-form {",
                 ".seo-mid-quick .seo-quick-btn {", ".seo-mid-quick .seo-quick-line {",
                 ".seo-anchor {", ".seo-anchor b {", ".seo-offer .seo-anchor {",
                 ".seo-offer-terms {"):
        assert rule in CSS, rule
    # Neither block hides anything: the mid form and the anchor are whole copy.
    for sel in (".seo-mid-quick {", ".seo-anchor {", ".seo-offer-terms {"):
        i = CSS.index(sel)
        block = CSS[i:CSS.index("}", i)]
        assert "display: none" not in block, sel
    # The anchor is outside .chart-reading, so it names the gold itself rather
    # than the card's per-element --cr-accent.
    i = CSS.index(".seo-anchor {")
    block = CSS[i:CSS.index("}", i)]
    assert "border-left: 2px solid var(--gold)" in block
    assert "--cr-accent" not in block
    # The mid form rides on the same quick-form rules (one row, 16px field).
    assert ".seo-mid-quick .seo-quick-form { flex: 0 1 auto; }" in CSS
