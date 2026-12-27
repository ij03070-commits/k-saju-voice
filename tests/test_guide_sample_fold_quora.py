"""Three conversion findings of 2026-12-27, pinned:

1. The two guide tool pages (/bazi-calculator, /bazi-compatibility) are where a
   Quora or search answer lands ("one birth date on this page"), and until now
   their result box stayed empty until a date was typed: 104 tool-page views on
   12-27 opened 0 charts. Both pages now carry the same real 1992-05-18 London
   sample chart the home hero shows, under the form (after the submit button,
   so it never moves the button), marked as a sample.
2. On a 360x640 or 375x667 phone the lead (6-8 lines) pushed the gold submit
   button below the first screen again after the 12-25 "In your language" line.
   The phone-only lead is cut to three lines and the top tightened, so the
   submit button stays inside the first screen at 360x640/375x667/390x844.
   Desktop rules are untouched.
3. A reader who taps a Quora answer inside the Quora app arrives in its in-app
   browser — user agent "Quora 8.4.30 rv:3230 env:prod (iPhone…)" / "Quora 3.2.30
   rv:2609.0 env:prod wv:… (…; Android OS 14)" — and the bare marker "quora"
   filed every one of them as a bot. Quora's own crawlers are Quora-Bot/1.0 and
   Quora Link Preview/1.0; those stay bots.
"""

from __future__ import annotations

import html
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]

QUORA_IOS_INAPP = ("Quora 8.4.30 rv:3230 env:prod (iPhone14,7; iOS 18.0.1; en_IN) AppleWebKit")
QUORA_ANDROID_INAPP = ("Quora 3.2.30 rv:2609.0 env:prod wv:129.0.6668.100 "
                       "(SM-A556E; Android OS 14; en_IN)")


def flat(markup: str) -> str:
    text = re.sub(r"<[^>]+>", " ", markup)
    return re.sub(r"\s+", " ", html.unescape(text)).strip()


# ---------------------------------------------------------------------------
# 1) The guide tool pages show a real sample chart under the form
# ---------------------------------------------------------------------------

def test_both_guide_tool_pages_carry_the_sample_chart_card(client):
    for path in ("/bazi-calculator", "/bazi-compatibility"):
        body = client.get(path).text
        assert 'class="smp-card guide-smp"' in body, path
        assert "Sample chart · not yours" in body, path
        assert "Sample · 1992-05-18 London" in body, path
        # The engine's own numbers: the day master (甲 Jia, Yang Wood) and the
        # missing Earth (0 of 6 characters) — the same sample as the home hero.
        card = body[body.index('class="smp-card guide-smp"'):]
        card = card[:card.index("</figure>")]
        assert "甲" in card and "Jia" in card and "Yang Wood Day Master" in card, path
        assert "is 0 of 6 characters" in card and "Earth" in card, path
        assert "2027" in card and "opens a door" in card and "asks the most" in card, path
        assert "enter your date above and your own chart takes this place" in card, path
        # The sample sits after the submit button (never between the date and it).
        assert body.index('id="chartBtn"') < body.index('class="smp-card guide-smp"'), path
        # It is inside the tool box, before the result box that opens on submit.
        assert body.index('class="smp-card guide-smp"') < body.index('class="chart-result guide-result"'), path


def test_guides_without_the_tool_do_not_get_the_sample_card(client):
    for path in ("/2027-fire-goat-bazi", "/day-master", "/day-master/jia-wood"):
        body = client.get(path).text
        assert 'guide-smp' not in body, path


def test_the_sample_card_never_adds_forbidden_copy(client):
    for path in ("/bazi-calculator", "/bazi-compatibility"):
        lowered = flat(client.get(path).text).lower()
        for bad in ("final sale", "no refunds", "was $7.99", "launch special", "1분 무료 체험", "1-minute free"):
            assert bad.lower() not in lowered, (path, bad)


def test_the_sample_card_has_its_own_styles():
    css = (ROOT / "static" / "styles.css").read_text(encoding="utf-8")
    assert ".guide-smp { margin: 14px 0 0; }" in css
    assert ".guide-smp[hidden] { display: none; }" in css
    assert ".guide-smp-note {" in css


def test_the_sample_card_steps_out_once_their_own_chart_is_drawn():
    src = (ROOT / "static" / "guide_chart.js").read_text(encoding="utf-8")
    render = src[src.index("function render(data, birth, partner)"):src.index("function jumpToResult()")]
    assert 'document.querySelector(".guide-smp")' in render
    assert "sampleCard.hidden = true" in render


# ---------------------------------------------------------------------------
# 2) The phone first screen keeps the submit button inside the fold
# ---------------------------------------------------------------------------

def test_the_phone_lead_is_cut_to_three_lines_on_the_tool_pages():
    css = (ROOT / "static" / "styles.css").read_text(encoding="utf-8")
    block = css[css.index("/* ---------- Guide tool pages: the submit button inside the first phone screen"):]
    block = block[:block.index("@media (max-width: 760px)")]
    assert "@media (max-width: 640px)" in block
    assert "-webkit-line-clamp: 3" in block and "-webkit-box-orient: vertical" in block
    assert ".seo-tool-page .seo-lead" in block
    # Phone only: the clamp lives inside the 640px media block, after it.
    assert block.index("-webkit-line-clamp: 3") > block.index("@media (max-width: 640px)")
    assert block.index(".seo-tool-page .seo-lead") > block.index("@media (max-width: 640px)")
    desktop = css[:css.index("/* ---------- Guide tool pages: the submit button inside the first phone screen")]
    assert ".seo-tool-page .seo-lead" not in desktop


def test_the_tool_page_language_line_is_set_tighter_on_a_phone():
    css = (ROOT / "static" / "styles.css").read_text(encoding="utf-8")
    assert ".seo-tool-page .seo-lang { font-size: 11px; line-height: 1.4; margin: -8px 0 8px; }" in css


# ---------------------------------------------------------------------------
# 3) A Quora in-app reader is a person; Quora's crawlers are still bots
# ---------------------------------------------------------------------------

def test_a_quora_in_app_browser_is_a_person():
    import analytics
    assert analytics.is_bot(QUORA_IOS_INAPP) is False
    assert analytics.is_bot(QUORA_ANDROID_INAPP) is False


def test_quoras_own_crawlers_are_still_bots():
    import analytics
    for ua in ("Quora-Bot/1.0 (http://www.quora.com)",
               "Quora-Bot/1.0 (http://www.quora.com),gzip(gfe)",
               "Quora Link Preview/1.0 (http://www.quora.com)"):
        assert analytics.is_bot(ua) is True, ua


def test_a_quora_in_app_visit_reaches_the_human_funnel(client, app_module):
    import sqlite3
    client.get("/bazi-calculator", headers={"user-agent": QUORA_IOS_INAPP})
    with sqlite3.connect(app_module.store.DB_PATH) as conn:
        rows = conn.execute("SELECT name, path, count FROM events").fetchall()
    events = {(name, path): count for name, path, count in rows}
    assert events.get(("view", "/bazi-calculator")) == 1
    block = client.get("/health").json()["analytics"]["today"]
    assert block["bot_views"] == 0
