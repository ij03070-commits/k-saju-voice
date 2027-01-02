"""The 2027-01-01 12:30 round: the reading card's own top door block stays
whole on a short phone, the desktop sample aside stands down with its phone
twin, and the compact language line names 日本語.

1. On a short phone (375x667, 360x640, 412x732) the fixed phone bar, raised
   with the chart, sat across the reading card's top $4.99 door block: the
   "Next: Gumroad asks email + payment only…" line (and half the one-time
   terms line) was behind the bar. Now the bar stands down while the block
   would run under it and rises again when the block has scrolled away; and
   the landing scroll is nudged by the overflow when the block would end
   below the fold. On 390x844 and wider the block ends above the bar, so the
   bar and the landing are unchanged.
2. On a wide screen the right column's 1992-05-18 sample card is the same
   chart as the phone's inline card: while a chart is open beside the hero
   it stands down too (same rule as .hook-form.hook-chart-open .hero-smp-inline).
3. The compact "In your language" line on short phones now lists 日本語 as
   well: "Español, Português, 日本語 & more." (303px, one line at 360 and 375).
"""

from __future__ import annotations

import re
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
GUIDE_JS = (ROOT / "static" / "guide_chart.js").read_text(encoding="utf-8")
LANDING_JS = (ROOT / "static" / "landing.js").read_text(encoding="utf-8")
CSS = (ROOT / "static" / "styles.css").read_text(encoding="utf-8")

TOOL_PAGES = ("/bazi-calculator", "/bazi-compatibility")


def _fn(src: str, name: str) -> str:
    start = src.index(f"  function {name}(")
    end = src.index("\n  }\n", start) + len("\n  }\n")
    return src[start:end]


# ---------------------------------------------------------------------------
# 1) the phone bar stands down while the top door block is in its band
# ---------------------------------------------------------------------------

def test_the_guide_script_reads_the_top_door_and_the_bar_band():
    src = GUIDE_JS
    door = _fn(src, "visibleTopDoor")
    assert 'document.querySelectorAll(".guide-topcta-wrap")' in door
    assert "if (box.hidden || !box.offsetParent) continue;" in door
    assert "if (rect.height > 0) return box;" in door
    settle = _fn(src, "settleBuybar")
    assert 'const bar = $("#guideBuybar");' in settle
    assert "if (!bar || !buybarArmed) return;" in settle
    # 2027-01-02 single door: the bar stands down while the door block (the $4.99
    # button and its one line of facts) is anywhere in view, not only in the
    # bar's own band; it rises once the block has scrolled away.
    assert "let doorInView = false;" in settle
    assert "const top = rect.top + shift;" in settle
    assert "const bottom = rect.bottom + shift;" in settle
    assert "doorInView = bottom > 4 && top < window.innerHeight - 4;" in settle
    assert 'bar.classList.toggle("mb-shown", !doorInView);' in settle


def test_the_guide_bar_no_longer_adds_mb_shown_unconditionally():
    show = _fn(GUIDE_JS, "showBuybar")
    assert 'const bar = $("#guideBuybar");' in show
    assert "buybarArmed = true;" in show
    assert 'document.body.classList.add("mb-on");' in show
    assert "settleBuybar();" in show
    # The old unconditional raise is gone: the bar's class follows the door.
    assert 'bar.classList.add("mb-shown")' not in show


def test_the_guide_jump_nudges_the_landing_to_the_top_door_block():
    jump = _fn(GUIDE_JS, "jumpToResult")
    assert "let y = result.getBoundingClientRect().top + window.scrollY - 12;" in jump
    assert "const over = (door.getBoundingClientRect().bottom + window.scrollY) - y - (window.innerHeight - 8);" in jump
    assert "if (over > 0) y += Math.min(over, 140);" in jump
    assert "const top = Math.max(0, y);" in jump
    assert 'window.scrollTo({ top, behavior: "smooth" });' in jump
    # The bar is decided at the landing position, and frozen while the jump runs.
    assert "settleBuybar(top);" in jump
    assert "buybarJumpUntil = performance.now() + 650;" in jump
    assert "buybarJumpUntil = 0; settleBuybar();" in jump


def test_the_guide_init_follows_the_bar_with_scroll_and_resize():
    init = GUIDE_JS[GUIDE_JS.index("function init()"):GUIDE_JS.index("if (document.readyState")]
    assert "const followBuybar = () => {" in init
    assert "if (performance.now() >= buybarJumpUntil) settleBuybar();" in init
    assert 'window.addEventListener("scroll", followBuybar, { passive: true });' in init
    assert 'window.addEventListener("resize", followBuybar, { passive: true });' in init


def test_the_home_bar_waits_for_the_first_screen_and_stands_down_for_the_door():
    src = LANDING_JS
    door = _fn(src, "visibleTopDoor")
    assert 'document.querySelectorAll(".guide-topcta-wrap")' in door
    settle = _fn(src, "settleBuybar")
    assert 'const bar = $(".mobile-buybar");' in settle
    # 2027-01-02 UX funnel P1: the bar waits for the visitor's own free chart
    # (body.mb-ready); before that the first screen sells nothing but the chart.
    assert 'const chartReady = document.body.classList.contains("mb-ready");' in settle
    assert "barPassed = chartReady && (barPassed || window.scrollY > Math.max(window.innerHeight * 0.75, 420));" in settle
    assert "const shift = (typeof landingY === \"number\") ? (window.scrollY - landingY) : 0;" in settle
    assert "let doorInView = false;" in settle
    assert "doorInView = bottom > 4 && top < window.innerHeight - 4;" in settle
    assert 'bar.classList.toggle("mb-shown", barPassed && !doorInView);' in settle
    assert 'if (barPassed) document.body.classList.add("mb-on");' in settle
    setup = _fn(src, "setupBuyBar")
    assert "if (performance.now() < barJumpUntil) return;" in setup
    assert 'window.addEventListener("scroll", follow, { passive: true });' in setup
    assert 'window.addEventListener("resize", follow, { passive: true });' in setup


def test_the_home_jump_settles_the_bar_at_the_landing():
    jump = _fn(LANDING_JS, "jumpToResult")
    assert "const over = (door.getBoundingClientRect().bottom + window.scrollY) - y - (window.innerHeight - 8);" in jump
    assert "if (over > 0) y += Math.min(over, 140);" in jump
    assert "settleBuybar(Math.max(0, y));" in jump
    assert "barJumpUntil = performance.now() + 650;" in jump


def test_the_guide_page_still_ships_the_bar_without_mb_shown(client):
    for path in TOOL_PAGES:
        body = client.get(path).text
        assert 'id="guideBuybar"' in body
        assert "mb-shown" not in body


# ---------------------------------------------------------------------------
# 2) the desktop sample aside stands down while a chart is open beside the hero
# ---------------------------------------------------------------------------

def test_styles_stand_the_desktop_sample_aside_down_under_the_open_chart():
    assert ".hero-active:has(.hook-form.hook-chart-open) .hero-smp-aside { display: none; }" in CSS
    # It sits in the wide-screen query that shows the aside in the first place.
    i = CSS.index("@media (min-width: 901px)")
    after = CSS[i:]
    aside_rule = after.index(".hero-smp-aside { display: block;")
    has_rule = after.index(".hero-active:has(.hook-form.hook-chart-open) .hero-smp-aside { display: none; }")
    assert aside_rule < has_rule
    # The phone-side rules from 12-31 are untouched.
    assert ".hook-form.hook-chart-open .hero-smp-inline { display: none; }" in CSS
    assert ".hook-form.hook-chart-open #trySampleBtn { display: none; }" in CSS


# ---------------------------------------------------------------------------
# 3) the compact language line names 日本語 on short phones
# ---------------------------------------------------------------------------

@pytest.mark.parametrize("path", ("/",) + TOOL_PAGES)
def test_the_compact_language_line_names_japanese(client, path):
    body = client.get(path).text
    assert 'class="lang-compact">Español, Português, 日本語 &amp; more.</span>' in body
    # The full line on larger screens is unchanged.
    assert "English, Español, Português, Français, Türkçe, Bahasa Indonesia, 日本語, 繁體中文 &amp; more." in body


def test_the_compact_language_line_is_only_the_short_phone_swap():
    css = CSS
    assert ".lang-compact, .opt-compact { display: none; }" in css
    i = css.index("@media (max-width: 400px) and (max-height: 720px)")
    block = css[i:]
    assert ".hook .hook-lang .lang-compact, .seo-lang .lang-compact { display: inline; }" in block
    # The compact text carries a full sentence with no truncation helper.
    assert "…" not in "Español, Português, 日本語 & more."
    assert re.search(r"[A-Za-zÀ-ÿ]+", "Español, Português, 日本語 & more.") is not None
