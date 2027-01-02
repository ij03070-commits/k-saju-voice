"""The 2026-12-30 18:00 round: first-screen copy that ends whole on a phone,
and a question-shelf tap that sets the focus in place instead of unloading the
page.

1. On 375x667 and 360x640 the two chart tools cut their lead mid-sentence
   (\"…the four pillars, the T…\" / \"…and the 2027…\") and the one-line \"In your
   language\" sentence mid-word, and the optional fold's summary ended in an
   ellipsis inside the word \"birth\". The tool pages now carry a lead that
   completes inside the two-line clamp, the home and tool pages carry a short
   complete \"In your language\" line for the compact phone (the full list stays
   in the HTML and on every larger screen), and the fold's summary carries the
   same short line. Measured on the live CSS: every one of them fits whole at
   375x667, 360x640 and 390x844.
2. The four question cards under the hero and on the calculator pointed at a
   URL, so a tap reloaded the page and landed half-way down it (?concern=…#guideTool).
   The two solo cards now set the focus where the visitor already is — the home
   form's focus chips and the calculator's own focus chip — mark the card, and
   put the cursor in the date field. The two couple cards still open the
   compatibility page, which is a different page by design.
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


def flat(markup: str) -> str:
    import html

    text = re.sub(r"<[^>]+>", " ", markup)
    return re.sub(r"\s+", " ", html.unescape(text)).strip()


# ---------------------------------------------------------------------------
# 1) the first-screen copy ends whole on a phone
# ---------------------------------------------------------------------------

def test_the_calculator_lead_ends_whole_inside_the_phone_clamp(client):
    body = client.get("/bazi-calculator").text
    lead = flat(body[body.index('class="seo-lead"'):body.index('class="seo-hookline"')])
    assert "One birth date: your four pillars, five elements, Ten Gods and the 2027 year ahead" in lead
    # The old 96-word sentence was clamped mid-sentence above the date field.
    assert "ten-year luck pillars and the 2027 year ahead" not in lead
    assert "true solar time correction by birth city" not in lead


def test_the_compatibility_lead_ends_whole_inside_the_phone_clamp(client):
    body = client.get("/bazi-compatibility").text
    lead = flat(body[body.index('class="seo-lead"'):body.index('class="seo-hookline"')])
    assert "Two birth dates: your day masters, the spouse palaces, and the 2027 months you share. Free." in lead


def test_the_arrival_copy_for_one_date_reads_as_a_whole_sentence():
    block = GUIDE_JS[GUIDE_JS.index("  const CARD_ARRIVAL = {"):GUIDE_JS.index("  function applyQueryCard()")]
    ex = block[block.index("ex: {"):block.index("marriage: {")]
    marriage = block[block.index("marriage: {"):]
    assert "Your date of birth is enough; add theirs if you have it." in ex
    assert "the one 2027 month you share." in ex
    assert "Two birth dates: your day masters, the spouse palaces, and the one 2027 month you share." in marriage
    assert "how your two charts meet for marriage, and the one 2027 month you share." in marriage
    # No copy in the arrival block runs past what two clamped lines hold.
    for line in re.findall(r'(?:lead|hookline): "([^"]+)"', block):
        assert len(line) <= 105, line


@pytest.mark.parametrize("path", ("/",) + TOOL_PAGES)
def test_home_and_tool_pages_carry_a_short_complete_language_line(client, path):
    body = client.get(path).text
    assert 'class="lang-full"' in body, path
    assert 'class="lang-compact"' in body, path
    # The full list is still there for search and larger screens.
    assert "English, Español, Português, Français, Türkçe, Bahasa Indonesia, 日本語, 繁體中文 &amp; more." in body
    # The compact phone line keeps the three big reading languages and now
    # names 日本語 too, in the same 303px (fits 360x640 and 375x667 on one line).
    assert ">Español, Português, 日本語 &amp; more.<" in body


def test_the_compact_phone_swaps_in_the_short_lines():
    # The short spans are hidden by default (so a wide screen never shows both)...
    assert ".lang-compact, .opt-compact { display: none; }" in CSS
    # ...and the compact query swaps them, without un-hiding the whole list.
    i = CSS.index("@media (max-width: 400px) and (max-height: 720px)")
    block = CSS[i:]
    assert ".hook .hook-lang .lang-full, .seo-lang .lang-full { display: none; }" in block
    assert ".hook .hook-lang .lang-compact, .seo-lang .lang-compact { display: inline; }" in block
    assert ".seo-tool-page .optional-fields summary .opt-full { display: none; }" in block
    assert ".seo-tool-page .optional-fields summary .opt-compact { display: inline; font-size: 11px; }" in block


@pytest.mark.parametrize("path", TOOL_PAGES)
def test_the_optional_summary_has_a_full_and_a_short_line(client, path):
    body = client.get(path).text
    assert 'class="opt-full">Optional — birth time, calendar, gender, birth city, focus</span>' in body
    assert 'class="opt-compact">Optional — time, city, focus</span>' in body
    # The focus chip's label is written into both spans.
    assert "function setSummaryFocus(label)" in GUIDE_JS
    assert '"Optional — birth time, calendar, gender, birth city · focus: " + label' in GUIDE_JS
    assert '"Optional — time, city · focus: " + label' in GUIDE_JS


# ---------------------------------------------------------------------------
# 2) the question shelf sets the focus where the visitor already is
# ---------------------------------------------------------------------------

def test_the_calculator_shelf_sets_the_focus_in_place():
    assert "function wireShelfInPlace()" in GUIDE_JS
    body = GUIDE_JS[GUIDE_JS.index("  function wireShelfInPlace()"):]
    body = body[:body.index("\n  function ", 10)]
    assert 'tool.dataset.tool !== "calculator"' in body
    assert 'concern !== "new_year" && concern !== "wealth"' in body
    assert "event.preventDefault();" in body
    assert 'chip.setAttribute("aria-pressed", String(chip.dataset.concern === concern)))' in body
    assert "syncConcernShelf(concern);" in body
    assert 'const field = $("#birthDate");' in body


def test_the_calculator_init_wires_the_shelf_after_the_chips():
    init = GUIDE_JS[GUIDE_JS.index("function init()"):GUIDE_JS.index("if (document.readyState")]
    assert init.index("setupChips();") < init.index("wireShelfInPlace();") < init.index("restore();")


def test_the_home_chips_set_the_hero_focus_in_place():
    """2027-01-02 UX funnel P1: the four focus chips under the sample row are
    buttons; a tap sets the hidden focus chip (hookConcern) and marks the chip."""
    assert 'document.querySelectorAll(".hook-chip[data-hook-concern]")' in LANDING_JS
    block = LANDING_JS[LANDING_JS.index('document.querySelectorAll(".hook-chip[data-hook-concern]")'):]
    block = block[:block.index("document.querySelectorAll(\".hook-topic[data-gender]\")")]
    assert 'other.setAttribute("aria-pressed", String(other === chip))' in block
    assert "const concern = chip.dataset.hookConcern;" in block
    assert 'button.setAttribute("aria-pressed", String(button.dataset.concern === concern))' in block
    assert "saveBirth(date, concern, hookGender(), carriedPartner());" in block
    assert "window.location" not in block and "event.preventDefault" not in block


@pytest.mark.parametrize("path", TOOL_PAGES)
def test_the_couple_cards_still_open_the_compatibility_page(client, path):
    """The two tool pages keep their question cards; the love cards there open
    the compatibility page with their own question (?card=ex / ?card=marriage)."""
    body = client.get(path).text
    assert 'href="/bazi-compatibility?concern=love&amp;card=ex#guideTool"' in body
    assert 'href="/bazi-compatibility?concern=love&amp;card=marriage#guideTool"' in body
