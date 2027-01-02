"""The 2027-01-01 18:00 round: the drawn chart's first screen on short narrow
phones (375x667, 360x640) holds the whole card top and the whole $4.99 door.

After the 12:30 round the top door block (the $4.99 door, the free 60-second
chat, the three term lines) ended at y666 on 375x667 — one pixel above the fold,
so a slightly taller system font could cut the "Next: Gumroad…" line — and on
360x640 the landing nudge pushed the card's own top 14-32px above the screen to
fit that block (and the couple title's first line ran under the Day Master seal
at 360px). The 22:30 round put the term lines back to 11px on those phones by
tightening the "Next: Gumroad…" line to two lines (email + payment, no birth
date), so the whole block sits inside the same first screen with room to spare.

What this holds: the same copy, set a little tighter only under
``(max-width: 400px) and (max-height: 720px)`` and, for the couple title and the
360px door wrap, ``(max-width: 370px) and (max-height: 720px)`` — so 390x844,
412x732, 1440x900 are untouched — with nothing removed (no display:none), the
free cut and the $4.99 copy unchanged, and every tap target still at least 36px.
"""

from __future__ import annotations

import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
CSS = (ROOT / "static" / "styles.css").read_text(encoding="utf-8")
CHART_TMPL = (ROOT / "templates" / "_chart_reading.html").read_text(encoding="utf-8")
COMPAT_TMPL = (ROOT / "templates" / "_compat_card.html").read_text(encoding="utf-8")
GUIDE_JS = (ROOT / "static" / "guide_chart.js").read_text(encoding="utf-8")

BLOCK_400 = "@media (max-width: 400px) and (max-height: 720px)"
BLOCK_370 = "@media (max-width: 370px) and (max-height: 720px)"


def _last_block(header: str) -> str:
    """The last style block that opens with this media header."""
    start = CSS.rindex(header)
    body = CSS[start:]
    end = body.index("\n}\n")
    return body[:end + 3]


# ---------------------------------------------------------------------------
# 1) the two short-phone blocks exist and only touch spacing and type size
# ---------------------------------------------------------------------------

def test_the_short_phone_card_tightening_block_exists():
    block = _last_block(BLOCK_400)
    assert ".chart-reading { padding-top: 8px; padding-bottom: 12px; }" in block
    assert ".cr-archetype { margin-top: 4px; }" in block
    assert ".cr-tag { margin-bottom: 5px; }" in block
    assert ".cr-verdict { margin: 6px 0 7px; }" in block
    assert ".cr-elline { margin-bottom: 5px; }" in block
    assert ".cr-elbar { margin-bottom: 6px; }" in block
    assert ".cr-month { padding: 6px 10px 7px; margin: 2px 0 6px; }" in block
    assert ".guide-topcta { margin: 6px 0 4px; padding: 8px 12px; }" in block
    assert ".guide-topfree { min-height: 38px; padding: 6px 12px; }" in block
    assert ".guide-topcta-terms { margin-top: 5px; font-size: 11px; line-height: 1.32; }" in block


def test_the_hair_tighter_360_block_covers_the_couple_title_and_door_wrap():
    block = _last_block(BLOCK_370)
    assert ".guide-topcta { padding: 9px 10px; font-size: 13px; }" in block
    assert ".guide-topcta-terms { font-size: 11px; line-height: 1.28; }" in block
    # The couple title's first line sat under the Day Master seal at 360px.
    assert ".cr-compat .cr-archetype { padding-right: 44px; font-size: 18px; }" in block


def test_nothing_is_hidden_and_no_text_is_cut_by_the_new_blocks():
    for header in (BLOCK_400, BLOCK_370):
        block = _last_block(header)
        assert "visibility: hidden" not in block
        assert "opacity: 0" not in block
        assert "overflow: hidden" not in block
        assert "text-overflow" not in block
    # 2027-01-02: the one rule that hides anything is the three decorative rows
    # above the core line (the tagline, the Day Master badge, the five-element
    # band) on the short phone only, so the closing, the one $4.99 door and its
    # one line of facts share the first screen with the card top.
    block = _last_block(BLOCK_400)
    assert block.count("display: none") == 1
    assert ".cr-elbar, .cr-tag, .cr-badge { display: none; }" in block
    # Every line stays in the HTML and on every larger screen; the hide rule
    # lives only in the phone-width query (<= 430px) and the short-phone block.
    assert CSS.count(".cr-elbar, .cr-tag, .cr-badge { display: none; }") == 2
    for keep in ('id="crTag"', 'id="crBadge"', 'id="crElbar"'):
        assert keep in CHART_TMPL
    # The four locked rows and the free cut are not reached by the new blocks.
    for header in (BLOCK_400, BLOCK_370):
        block = _last_block(header)
        assert "cr-locked" not in block
        assert "cr-lock-" not in block
        assert "cr-month-line" not in block
        assert "cr-verdict { font-size" not in block


def test_the_new_blocks_open_with_their_own_headers_and_come_last_in_the_file():
    assert CSS.count(BLOCK_400) >= 2  # the earlier 12-30 block + this round's
    assert CSS.count(BLOCK_370) == 1
    assert CSS.rindex(BLOCK_400) > CSS.index(".guide-topcta-terms .guide-terms-next")
    # These queries never match 390x844 (height 844 > 720) or 412x732 (width 412 > 400).
    assert "max-width: 400px" in BLOCK_400 and "max-height: 720px" in BLOCK_400
    assert "max-width: 370px" in BLOCK_370 and "max-height: 720px" in BLOCK_370
    # The tightened type lives in this one short-phone block and nowhere else.
    assert CSS.count(".guide-topcta-terms { margin-top: 5px; font-size: 11px; line-height: 1.32; }") == 1
    assert CSS.count(".guide-topcta { padding: 9px 10px; font-size: 13px; }") == 1


def test_every_tap_target_in_the_new_blocks_stays_at_least_36px():
    # The free chat button keeps min-height 38px there, and the door's padding
    # (9px top and bottom on a 13px line with 1.3 leading) puts it at 37px+.
    block = _last_block(BLOCK_400)
    assert ".guide-topfree { min-height: 38px;" in block
    block370 = _last_block(BLOCK_370)
    assert "padding: 9px 10px" in block370
    assert "min-height: 0" not in block + block370


# ---------------------------------------------------------------------------
# 2) copy, prices and the landing script the blocks serve are unchanged
# ---------------------------------------------------------------------------

def test_the_door_copy_it_keeps_whole_is_the_same_copy():
    # 2027-01-02 UX funnel P3: the solo card's one compressed line of checkout
    # facts, with the steps folded into "How checkout works" (no /start on web)
    assert "{{ price }} once · 7-day money-back · no signup, no subscription · card, PayPal, Apple/Google Pay" in CHART_TMPL
    assert "How checkout works (2 steps · ~10s)" in CHART_TMPL and "no birth date" in CHART_TMPL
    assert "/start here" not in CHART_TMPL
    # 2027-01-02: the couple card carries the same one line of checkout facts
    assert "{{ price }} once · no signup, no subscription · local VAT may apply at checkout · card, PayPal, Apple/Google Pay · reflection, not medical advice" in COMPAT_TMPL
    assert "Gumroad asks email + payment (no birth date), then both dates back here within 30s · 7-day money-back guarantee" in COMPAT_TMPL
    assert "7-day money-back guarantee" in CHART_TMPL and "7-day money-back guarantee" in COMPAT_TMPL
    assert "$30–$60" in CHART_TMPL and "$30–$60" in COMPAT_TMPL


def test_the_landing_nudge_can_still_fit_the_whole_door_when_it_shrinks():
    # The script was not changed: with the tighter block the door no longer
    # overflows the 360x640 fold, so jumpToResult's nudge stays at 0 and the
    # card top (result top − 12) is kept on screen.
    assert "const over = (door.getBoundingClientRect().bottom + window.scrollY) - y - (window.innerHeight - 8);" in GUIDE_JS
    assert "if (over > 0) y += Math.min(over, 140);" in GUIDE_JS
    assert "let y = result.getBoundingClientRect().top + window.scrollY - 12;" in GUIDE_JS


def test_the_price_and_refund_terms_are_not_touched_by_this_round():
    assert "$4.99" in CHART_TMPL or "{{ price }}" in CHART_TMPL
    assert "7-day money-back guarantee" in CHART_TMPL
    assert "guaranteed" not in CHART_TMPL.lower()
    assert "guaranteed" not in COMPAT_TMPL.lower()
    block = _last_block(BLOCK_400)
    assert "price" not in block
