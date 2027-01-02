"""Two conversion fixes on 2026-12-31 22:30 (live e81179e -> next):

1. Under the top $4.99 door, the terms now say what happens after the tap:
   "Next: Gumroad asks email + payment (no birth date). Then your
   date back here, 30 seconds." A real buyer stalled at the Gumroad screen
   because it never asks for a birth date, and that answer only lived in the
   checkout guide ~1,300px below the door.

2. On the home page, while a chart is open beside the hero (the sample or the
   visitor's own), the two sample prompts under it stand down: the static
   1992-05-18 card was buried behind a 5,000px sample (or sat under the
   visitor's own chart) and the Try-a-sample button swapped the visitor's own
   reading for the sample. The proof link to the $4.99 sample stays, and the
   lower chart form's submit (restoreResultHome) brings the prompts back.

The checkout guide's first item also carries the value anchor (no $30-$60
report walls) the rest of the page already uses.
"""

from __future__ import annotations

import html
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]

SOLO_FINE = ("$4.99 once · 7-day money-back · no signup, no subscription · "
             "card, PayPal, Apple/Google Pay")
PAIR_FINE = ("$4.99 once · no signup, no subscription · local VAT may apply at checkout · "
             "card, PayPal, Apple/Google Pay · reflection, not medical advice")
PAIR_NEXT = ("Gumroad asks email + payment (no birth date), then both dates back here "
             "within 30s · 7-day money-back guarantee")
EMAIL = "email + payment"
NO_DOB_THERE = "no birth date"


def flat(markup: str) -> str:
    text = re.sub(r"<[^>]+>", " ", markup)
    return re.sub(r"\s+", " ", html.unescape(text)).strip()


def _checkout(monkeypatch, app_module):
    monkeypatch.setattr(app_module, "GUMROAD_CHECKOUT_URL",
                        "https://pay.ksajuvoice.com/l/k-saju-voice")
    monkeypatch.setattr(app_module, "PAYMENT_PROVIDER", "gumroad")


def _fn(js: str, name: str) -> str:
    start = js.index(f"  function {name}(")
    end = js.index("\n  }\n", start) + len("\n  }\n")
    return js[start:end]


# ---------------------------------------------------------------------------
# 1) the top door says what happens at Gumroad and right after
# ---------------------------------------------------------------------------

def test_the_solo_top_door_terms_carry_the_next_line(client, app_module, monkeypatch):
    """2027-01-02 UX funnel P3: under the one $4.99 door the solo card carries
    one compressed line of checkout facts — one-time $4.99, 7-day money-back,
    no signup or subscription, card / PayPal / Apple / Google Pay. The checkout
    steps (Gumroad asks email + payment only, no birth date, local VAT, about
    30 seconds back here) fold into the "How checkout works" block right under
    the line, and no unexplained /start stays on the web page."""
    _checkout(monkeypatch, app_module)
    for path in ("/", "/bazi-calculator", "/bazi-compatibility"):
        body = client.get(path).text
        card = body[body.index('id="chartReading"'):body.index('id="chartKicker"')]
        block = card[card.index('<p class="guide-topcta-terms'):card.index('id="crLocked"')]
        terms = block[:block.index("</p>") + 4]
        assert terms.count('class="guide-terms-fine"') == 1, path
        assert 'class="guide-terms-next"' not in terms, path
        text = flat(terms)
        assert SOLO_FINE in text, path
        for fact in ("$4.99 once", "7-day money-back", "no signup", "no subscription",
                     "card, PayPal, Apple/Google Pay"):
            assert fact in text, (path, fact)
        assert "/start" not in flat(block), path
        # the folded steps carry the facts that used to sit on the first screen
        assert '<details class="guide-terms-more"' in block, path
        more = flat(block)
        for fact in ("How checkout works (2 steps · ~10s)", "email + payment only", "no birth date",
                     "local VAT may apply at checkout", "about 30 seconds",
                     "7-day money-back guarantee"):
            assert fact in more, (path, fact)
        # the one door block still sits between the month and the locked rows
        assert (card.index('id="guideTopCta"') < card.index('<p class="guide-topcta-terms')
                < card.index('id="crLocked"')), path


def test_the_couple_top_door_terms_say_both_birth_dates(client, app_module, monkeypatch):
    """2027-01-02: the couple card now carries the same one line of checkout facts
    as the solo card — one-time $4.99, no signup or subscription, VAT by region,
    card / PayPal / Apple / Google Pay, the not-medical boundary, Gumroad asks
    email + payment only (no birth date), then both dates back here within 30s,
    7-day money-back guarantee."""
    _checkout(monkeypatch, app_module)
    body = client.get("/bazi-compatibility").text
    pair = body[body.index('id="chartCompat"'):body.index('id="chartReading"')]
    terms = pair[pair.index('<p class="guide-topcta-terms'):pair.index('id="compatLocked"')]
    assert terms.count('class="guide-terms-next"') == 1
    assert terms.count('class="guide-terms-fine"') == 1
    assert 'class="guide-topcta-terms guide-terms-oneline guide-topcta-terms-compat"' in terms
    assert 'class="guide-terms-what"' not in terms
    text = flat(terms)
    assert PAIR_FINE in text
    assert PAIR_NEXT in text
    for fact in ("$4.99 once", "no signup", "no subscription", "local VAT may apply at checkout",
                 "card, PayPal, Apple/Google Pay", "not medical advice", "no birth date",
                 "30s", "7-day money-back guarantee"):
        assert fact in text, fact
    assert terms.index("guide-terms-fine") < terms.index("guide-terms-next")
    # The home page couple card carries the same line.
    home = client.get("/").text
    hp = home[home.index('id="chartCompat"'):home.index('id="chartPillars"')]
    assert PAIR_FINE in flat(hp) and PAIR_NEXT in flat(hp)


def test_the_next_line_adds_no_banned_claim_and_no_dash_spam(client, app_module, monkeypatch):
    _checkout(monkeypatch, app_module)
    for path in ("/", "/bazi-calculator", "/bazi-compatibility"):
        body = client.get(path).text
        at = body.index('<p class="guide-topcta-terms')
        card = body[at:body.index("</p>", at)]
        low = flat(card).lower()
        for bad in ("guaranteed", "final sale", "no refunds", "launch special", "was $7.99"):
            assert bad not in low, (path, bad)
        assert "—" not in card and "–" not in card, path


# ---------------------------------------------------------------------------
# 2) while a chart is open beside the hero, the sample prompts stand down
# ---------------------------------------------------------------------------

def test_place_result_beside_hero_marks_the_hero_form_chart_open(client):
    js = client.get("/static/landing.js").text
    place = _fn(js, "placeResultBesideHero")
    restore = _fn(js, "restoreResultHome")
    assert 'form.classList.add("hook-chart-open");' in place
    assert 'const form = $("#hookForm");' in place
    assert 'if (form) form.classList.remove("hook-chart-open");' in restore
    # Placing still moves the box right after #hookMsg and marks .cr-near-hero.
    assert 'result.classList.add("cr-near-hero");' in place
    assert "msg.parentNode.insertBefore(result, msg.nextSibling);" in place
    assert 'result.classList.remove("cr-near-hero");' in restore
    # The sample door draws beside the hero through the same helper.
    sample = js[js.index("async function openSample("):js.index("function setupSampleTry()")]
    assert "placeResultBesideHero();" in sample


def test_styles_stand_the_two_sample_prompts_down_only_under_the_open_chart():
    css = (ROOT / "static" / "styles.css").read_text(encoding="utf-8")
    assert ".hook-form.hook-chart-open .hero-smp-inline { display: none; }" in css
    assert ".hook-form.hook-chart-open #trySampleBtn { display: none; }" in css
    # The proof link to the $4.99 report sample is not hidden.
    assert ".hook-chart-open .hook-sample-link" not in css
    assert ".hook-chart-open .hook-sample-row" not in css
    # The hero keeps both prompts for the state before any chart is drawn.
    assert ".hero-smp-inline { display: block; }" in css


def test_the_home_page_still_ships_both_sample_prompts_and_the_proof_link(client):
    body = client.get("/").text
    hook = body[body.index('class="hook" id="hook"'):body.index('class="hook-aside"')]
    assert 'id="trySampleBtn"' in hook
    assert 'class="hero-smp hero-smp-inline"' in hook
    assert 'class="hook-sample-link" href="#report-sample"' in hook
    # The next line for the top door is inside the reading card, not the hero form.
    assert 'class="guide-terms-next"' not in hook
    assert 'class="guide-terms-next"' in body


def test_the_next_line_style_is_served(client):
    css = client.get("/static/styles.css").text
    assert ".guide-topcta-terms .guide-terms-next { color: var(--muted); font-weight: 600; }" in css


# ---------------------------------------------------------------------------
# 3) the checkout guide keeps its facts and gains the value anchor
# ---------------------------------------------------------------------------

def test_the_checkout_guide_value_anchor_sits_on_the_first_item():
    src = (ROOT / "templates" / "_checkout_guide.html").read_text(encoding="utf-8")
    macro = src[src.index("{% macro checkout_guide"):]
    item = macro[macro.index('<li class="cg-item">'):macro.index("</li>", macro.index('<li class="cg-item">'))]
    assert "<b>No account, no subscription.</b>" in item
    assert "One payment of {{ price_label }}, nothing renews, no auto-renewal" in item
    assert "no $30-$60 report walls" in item
    # The guide still speaks without em or en dashes and makes no banned claim.
    assert "—" not in macro and "–" not in macro
    for banned in ("guaranteed", "final sale", "no refunds", "was $7.99", "launch special"):
        assert banned not in macro.lower(), banned
