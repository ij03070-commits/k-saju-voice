"""The price anchor right above the one $4.99 door (2027-01-02 round).

A market comparison read on the same morning put the 2027 annual BaZi reports
around the world at $19–$25, most of them non-refundable and several on a
subscription, next to this service's one-time $4.99 that adds a live five-minute
reading, the month-by-month 2027 report and a custom talisman. The user asked
for that comparison to sit in the funnel without naming any other service and
without a fake was-price or a timed "special".

So the solo card (`_chart_reading.html`, shared by the home page and
/bazi-calculator) carries one small line directly above `#guideTopCta`:

    2027 BaZi reports: $19–$25, often non-refundable → here $4.99 once:
    5-min chat or voice reading, month-by-month 2027 report, custom talisman

and the one line of checkout facts under the door and the couple card's line
say the VAT the way the buyer will meet it: "local VAT may apply at checkout".

The couple card's first screen at 390x844 already ends 11px above the fold once
the closing kicker gives up its line, so the anchor lives on the solo door
(home + calculator) only; the couple door keeps its single paid button and its
own line of facts.
"""

from __future__ import annotations

import html
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
CSS = (ROOT / "static" / "styles.css").read_text(encoding="utf-8")
CHART_TMPL = (ROOT / "templates" / "_chart_reading.html").read_text(encoding="utf-8")
COMPAT_TMPL = (ROOT / "templates" / "_compat_card.html").read_text(encoding="utf-8")

FORBIDDEN = ("was $7.99", "launch special", "limited time", "guaranteed",
             "final sale", "no refunds")
COMPETITORS = ("daily oracle", "bazisun", "multifate", "tenmiki", "guanxiang",
               "ba-zi.ai", "trybazi", "bazicalc", "용용사주", "themyeong")


def flat(markup: str) -> str:
    text = re.sub(r"<[^>]+>", " ", markup)
    return re.sub(r"\s+", " ", html.unescape(text)).strip()


def _card(body: str) -> str:
    return body[body.index('id="chartReading"'):body.index('id="chartKicker"')]


def test_the_anchor_sits_right_above_the_one_door_on_the_solo_card():
    i = CHART_TMPL.index('id="crAnchor"')
    wrap = CHART_TMPL.index('id="crTopCta"')
    assert wrap < i < CHART_TMPL.index('id="guideTopCta"')
    # Above the door and inside the one door block the phone bar measures.
    assert CHART_TMPL.index('id="crTopCta"') < i < CHART_TMPL.index('class="guide-topcta"', i)
    # The anchor is a quiet paragraph, not a button or a second link.
    block = CHART_TMPL[i - 60:i + 700]
    assert "<p class=\"guide-anchor\" id=\"crAnchor\">" in block
    assert "<a " not in block[:block.index("</p>")]


def test_the_anchor_says_the_three_things_and_prices_from_the_one_variable():
    i = CHART_TMPL.index('id="crAnchor"')
    anchor = CHART_TMPL[i:CHART_TMPL.index("</p>", i)]
    text = flat(anchor)
    assert "2027 BaZi reports" in text
    assert "$19–$25" in text
    assert "often non-refundable" in text
    assert "here" in text and "{{ price }} once" in text
    assert "chat or voice reading" in text
    assert "month-by-month 2027 report" in text
    assert "custom talisman" in text
    # The price comes from the one price variable; no hard-coded $4.99 in the anchor.
    assert "$4.99" not in anchor
    # The comparison is a market statement, not a claim about any named service.
    assert not any(name in text.lower() for name in COMPETITORS)


def test_the_anchor_carries_no_fake_was_price_or_urgency():
    i = CHART_TMPL.index('id="crAnchor"')
    anchor = flat(CHART_TMPL[i:CHART_TMPL.index("</p>", i)]).lower()
    for bad in FORBIDDEN:
        if bad == "guaranteed":
            # "7-day money-back guarantee" is elsewhere; the anchor itself promises nothing.
            continue
        assert bad not in anchor, bad
    assert "guaranteed" not in anchor
    assert "%" not in anchor


def test_every_chart_page_renders_the_anchor_above_the_door(client, app_module, monkeypatch):
    monkeypatch.setattr(app_module, "GUMROAD_CHECKOUT_URL",
                        "https://pay.ksajuvoice.com/l/k-saju-voice")
    monkeypatch.setattr(app_module, "PAYMENT_PROVIDER", "gumroad")
    for path in ("/", "/bazi-calculator", "/bazi-compatibility"):
        body = client.get(path).text
        card = _card(body)
        assert 'id="crAnchor"' in card, path
        assert (card.index('id="crClosing"') < card.index('id="crAnchor"')
                < card.index('id="guideTopCta"') < card.index('<p class="guide-topcta-terms')
                < card.index('id="guideTopFreeChat"') < card.index('id="crLocked"')), path
        text = flat(card[card.index('id="crAnchor"'):card.index("</p>", card.index('id="crAnchor"'))])
        assert "$19–$25" in text and "$4.99 once" in text, path
        for bad in FORBIDDEN:
            if bad == "guaranteed":
                continue
            assert bad not in flat(card).lower(), (path, bad)
        for name in COMPETITORS:
            assert name not in flat(card).lower(), (path, name)


def test_the_terms_below_the_door_name_the_vat_where_the_buyer_meets_it(client, app_module, monkeypatch):
    monkeypatch.setattr(app_module, "GUMROAD_CHECKOUT_URL",
                        "https://pay.ksajuvoice.com/l/k-saju-voice")
    monkeypatch.setattr(app_module, "PAYMENT_PROVIDER", "gumroad")
    for path in ("/", "/bazi-calculator"):
        terms = _card(client.get(path).text)
        terms = terms[terms.index('<p class="guide-topcta-terms'):terms.index('id="guideTopFreeChat"')]
        text = flat(terms)
        for fact in ("$4.99 once", "no signup, no subscription",
                     "local VAT may apply at checkout", "7-day money-back guarantee",
                     "card, PayPal, Apple/Google Pay", "no birth date"):
            assert fact in text, (path, fact)
    body = client.get("/bazi-compatibility").text
    pair = body[body.index('id="chartCompat"'):body.index('id="chartReading"')]
    pterms = pair[pair.index('<p class="guide-topcta-terms'):pair.index('id="compatTopFreeChat"')]
    ptext = flat(pterms)
    for fact in ("$4.99 once", "no signup, no subscription",
                 "local VAT may apply at checkout", "7-day money-back guarantee",
                 "card, PayPal, Apple/Google Pay", "reflection, not medical advice",
                 "no birth date"):
        assert fact in ptext, fact
    # The couple card keeps its one paid button and carries no second anchor.
    assert 'id="compatAnchor"' not in body
    assert pair.count('id="compatTopCta"') == 1
    assert "VAT may apply by region" not in CHART_TMPL and "VAT may apply by region" not in COMPAT_TMPL


def test_the_anchor_styles_live_in_the_sheet_and_the_decorative_lines_step_back():
    assert ".guide-anchor {" in CSS
    rule = CSS[CSS.index(".guide-anchor {"):CSS.index(".guide-anchor {") + 500]
    assert "font-size: 11px" in rule
    assert "border-left: 2px solid var(--cr-accent)" in rule
    assert ".guide-anchor b { color: var(--text); font-weight: 700; }" in CSS
    # On phones the closing kicker gives up its line to the anchor.
    i = CSS.index("@media (max-width: 430px) {\n  .cr-elbar, .cr-tag, .cr-badge { display: none; }")
    block = CSS[i:CSS.index("\n}\n", i)]
    assert ".cr-closing-kicker { display: none; }" in block
    assert ".cr-closing-line { font-size: 12px; line-height: 1.38; margin-bottom: 3px; }" in block
    # On the 360px phone the same line is set smaller and drops the middle clause.
    j = CSS.rindex("@media (max-width: 370px) and (max-height: 720px)")
    short = CSS[j:CSS.index("\n}\n", j)]
    assert ".guide-anchor { padding: 3px 8px 3px 9px; font-size: 10px; line-height: 1.26; }" in short
    assert ".guide-anchor-nr { display: none; }" in short
    # The anchor itself is never hidden anywhere; only the middle clause steps
    # back on the 360px phone.
    base = CSS[CSS.index(".guide-anchor {"):CSS.index("}", CSS.index(".guide-anchor {"))]
    assert "display: none" not in base
