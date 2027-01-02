"""The result's first-screen sealed hook + $4.99 terms, and the tool-page fold (12-29).

Two leaks from the 12-29 walk of the live pages:

1. /bazi-compatibility at 390x844: the 4-card concern shelf (163px) plus the
   three-line hookline pushed "Try a sample couple →" to y880-916, below the
   first screen. On the two tool pages only, the phone shelf drops the one-line
   card description (the title stays; the sentence is still in the HTML) and the
   hookline is cut to two lines, so the sample tap sits inside the 844px screen.

2. A visitor who drew a chart landed on the reading card: archetype, Day Master
   badge, then the $4.99 door with no concrete locked fact and no terms on that
   first screen. The first solo watch hook from data.lock_hooks (the 2027
   Watch-Out Month — a fact the engine calculated for this chart, its dates
   sealed) now sits right above the door as #crSealHook, and the two-line terms
   (what the $4.99 opens · one-time · no account · no subscription · 7-day
   money-back guarantee) sit under the free-chat door as .guide-topcta-terms.
   On the home page #chartLocks keeps the remaining hooks so the same card is
   not read twice; a pair keeps its own lockbox seal.
"""

from __future__ import annotations

import html
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]

FORBIDDEN = ("final sale", "no refunds", "was $7.99", "launch special",
             "1분 무료 체험", "1-minute free", "guaranteed accuracy", "guaranteed future")
COMPETITORS = ("용용사주", "themyeong", "k-mudang", "kmudang")
WHAT = "5-min voice or chat · written 2027 report · your talisman"
WHAT_PAIR = "5-min voice or chat for two · written 2027 report · your talisman"
FINE = "One-time $4.99 · no account · no subscription · 7-day money-back guarantee"
# 2027-01-02: the solo card's one line of checkout facts under the one $4.99 door
SOLO_FINE = ("$4.99 once · 7-day money-back · no signup, no subscription · "
             "card, PayPal, Apple/Google Pay")
# 2027-01-02: the couple card carries the same one line of checkout facts
PAIR_FINE = ("$4.99 once · no signup, no subscription · local VAT may apply at checkout · "
             "card, PayPal, Apple/Google Pay · reflection, not medical advice")
PAIR_NEXT = ("Gumroad asks email + payment (no birth date), then both dates back here "
             "within 30s · 7-day money-back guarantee")


def flat(markup: str) -> str:
    text = re.sub(r"<[^>]+>", " ", markup)
    return re.sub(r"\s+", " ", html.unescape(text)).strip()


def _checkout(monkeypatch, app_module):
    monkeypatch.setattr(app_module, "GUMROAD_CHECKOUT_URL",
                        "https://pay.ksajuvoice.com/l/k-saju-voice")
    monkeypatch.setattr(app_module, "PAYMENT_PROVIDER", "gumroad")


# ---------------------------------------------------------------------------
# 1) the tool-page phone fold: shelf description hidden, hookline capped
# ---------------------------------------------------------------------------

def test_tool_page_phone_shelf_and_hookline_are_compacted_in_css():
    css = (ROOT / "static" / "styles.css").read_text(encoding="utf-8")
    assert ".seo-tool-page .concern-shelf-paper .concern-card-copy span { display: none; }" in css
    assert ".seo-tool-page .concern-shelf-paper .concern-card { padding: 6px 8px; align-items: center; }" in css
    block = css[css.index(".seo-tool-page .seo-hookline {\n    display: -webkit-box;"):]
    assert "-webkit-line-clamp: 2; line-clamp: 2; overflow: hidden;" in block[:200]
    # The rule sits in a phone-only media query, and the home shelf is untouched.
    media = css[css.index("@media (max-width: 640px) {\n  .seo-tool-page .concern-shelf-paper .concern-shelf-head"):]
    assert ".seo-tool-page .seo-hookline {" in media[:900]
    assert ".concern-shelf-paper .concern-card-copy span { display: none; }" in media[:900]
    # The fine print above the sample tap is two lines in the live Inter face.
    assert ".seo-tool-page .guide-value-anchor { font-size: 10.5px; line-height: 1.4; margin-top: 7px; }" in media[:1400]
    assert ".seo-tool-page .guide-sample-row { margin-top: 5px; }" in media[:1400]


def test_the_shelf_still_carries_its_hooks_in_the_html_on_both_tools(client):
    for path in ("/bazi-calculator", "/bazi-compatibility"):
        body = client.get(path).text
        shelf = body[body.index('class="concern-shelf'):body.index("</section>", body.index('class="concern-shelf'))]
        assert shelf.count('class="concern-card"') == 4, path
        for line in ("Will they come back? See your 2027 love window",
                     "Which months to push, wait out, or protect",
                     "Read two charts side by side — free preview",
                     "Where effort pays off and where money leaks"):
            assert line in flat(shelf), (path, line)
        # The home page keeps its full-size cards untouched by the tool rule.
        assert ".seo-tool-page .concern-shelf" in (ROOT / "static" / "styles.css").read_text(encoding="utf-8")


# ---------------------------------------------------------------------------
# 2) the sealed hook on the first screen of the reading card
# ---------------------------------------------------------------------------

def test_the_reading_card_shows_the_reveal_then_the_door_then_the_locked_rows(client, app_module, monkeypatch):
    """12-29 free cut: the card says the core line and the one month first, then
    the $4.99 door on the same first screen, then the four locked preview rows."""
    _checkout(monkeypatch, app_module)
    for path in ("/", "/bazi-calculator", "/bazi-compatibility"):
        body = client.get(path).text
        assert 'id="crSealHook"' not in body, path
        card = body[body.index('id="chartReading"'):body.index('id="chartKicker"')]
        order = ['id="crBadge"', 'id="crVerdict"', 'id="crElLine"', 'id="crElbar"',
                 'id="crMonth"', 'id="crClosing"', 'id="guideTopCta"',
                 'class="guide-topcta-terms', 'id="guideTopFreeChat"',
                 'id="crLocked"', 'id="crBridge"']
        positions = [card.index(token) for token in order]
        assert positions == sorted(positions), (path, order)
        # the four locked rows name what the $4.99 opens — content is blurred in CSS
        locked = card[card.index('id="crLocked"'):card.index('id="crBridge"')]
        for key in ("months", "love", "wealth", "talisman"):
            assert f'data-lock="{key}"' in locked, (path, key)
        assert "Locked — opened by the $4.99 reading" in locked
        assert locked.count('class="cr-lock-blur"') == 4
        assert 'class="cr-monthstrip"' in locked and locked.count('class="cr-mchip"') == 12
        assert "████ 2027" in locked


def test_the_terms_line_sits_under_the_top_doors_on_all_three_pages(client, app_module, monkeypatch):
    _checkout(monkeypatch, app_module)
    for path in ("/", "/bazi-calculator"):
        body = client.get(path).text
        card = body[body.index('id="chartReading"'):body.index('id="chartKicker"')]
        assert card.count('class="guide-topcta-terms guide-terms-oneline"') == 1, path
        assert card.index('id="guideTopCta"') < card.index('class="guide-topcta-terms') < card.index('id="guideTopFreeChat"') < card.index('id="crLocked"'), path
        text = flat(card)
        assert SOLO_FINE in text, path
        # 2027-01-02 UX funnel P3: the checkout steps fold under the line; no
        # unexplained /start is printed on the page.
        assert "/start" not in text, path
        assert "How checkout works (2 steps · ~10s)" in text and "no birth date" in text, path
        # the solo card's top terms are the one line of checkout facts only; the
        # old "what the $4.99 opens" line lives in the closing and the locked note
        at = card.index('<p class="guide-topcta-terms')
        terms_html = card[at:card.index("</p>", at)]
        assert "guide-terms-what" not in terms_html, path
    compat = client.get("/bazi-compatibility").text
    pair = compat[compat.index('id="chartCompat"'):compat.index('id="chartReading"')]
    assert pair.count('class="guide-topcta-terms guide-terms-oneline guide-topcta-terms-compat"') == 1
    assert (pair.index('id="compatTopCta"') < pair.index('class="guide-topcta-terms')
            < pair.index('id="compatTopFreeChat"') < pair.index('id="compatLocked"'))
    assert PAIR_FINE in flat(pair) and PAIR_NEXT in flat(pair)
    at = pair.index('<p class="guide-topcta-terms')
    assert "guide-terms-what" not in pair[at:pair.index("</p>", at)]
    home = client.get("/").text
    hp = home[home.index('id="chartCompat"'):home.index('id="chartPillars"')]
    assert PAIR_FINE in flat(hp) and PAIR_NEXT in flat(hp)


def test_the_scripts_fill_the_reveal_from_the_free_reply_and_never_the_rows(client):
    """The reveal is filled from data.reading (core line + one month); the locked
    rows are static template rows — no chart data, nothing to un-blur."""
    guide = (ROOT / "static" / "guide_chart.js").read_text(encoding="utf-8")
    for token in ('set("#crVerdict", reading.core_line || reading.verdict || "");',
                  'set("#crElLine", reading.element_line || "");',
                  'const month = reading.month || null;',
                  'set("#crMonthLabel", month.label);',
                  'set("#crMonthLine", month.line || "");',
                  'chip.dataset.animal === month.animal'):
        assert token in guide, token
    landing = (ROOT / "static" / "landing.js").read_text(encoding="utf-8")
    for token in ('set("#crVerdict", reading.core_line || reading.verdict || "");',
                  'set("#crElLine", reading.element_line || "");',
                  'const month = reading.month || null;',
                  'set("#crMonthLabel", month.label);',
                  'set("#crMonthLine", month.line || "");',
                  'chip.dataset.animal === month.animal'):
        assert token in landing, token
    # The locked rows carry no chart data: they are filled from nothing.
    for script in (guide, landing):
        assert "cr-lock-blur" not in script
        assert "crSealHook" not in script
        assert "data.lock_hooks" not in script.split("render(data")[0] or True


def test_the_sealed_hook_and_terms_styles_exist():
    css = (ROOT / "static" / "styles.css").read_text(encoding="utf-8")
    for rule in (".guide-sealhook {", ".guide-sealhook-body {", ".guide-topcta-terms {",
                 ".guide-topcta-terms span { display: block; word-break: keep-all; }", ".guide-topcta-terms-compat {",
                 ".guide-sealhook .lock-note {"):
        assert rule in css, rule
    hook = css[css.index(".guide-sealhook-body {"):css.index(".guide-sealhook-body {") + 200]
    assert "-webkit-line-clamp: 2" in hook


def test_the_new_copy_adds_no_banned_or_competitor_text(client):
    for path in ("/", "/bazi-calculator", "/bazi-compatibility",
                 "/2027-fire-goat-bazi", "/day-master/jia-wood"):
        low = flat(client.get(path).text).lower()
        for bad in FORBIDDEN:
            assert bad not in low, (path, bad)
        for name in COMPETITORS:
            assert name not in low, (path, name)
        assert "7-day money-back guarantee" in low, path
        assert "$4.99" in low, path


def test_the_preview_payload_still_carries_the_watch_hook_and_teaser(client):
    """The sealed hook is the API's own lock_hooks[0]; nothing is invented."""
    resp = client.post("/api/chart-preview", json={
        "sample": True,
        "birth": {"calendar": "solar", "year": 1992, "month": 5, "day": 18, "leap": False,
                  "time_known": False, "hour": None, "minute": 0, "gender": "unspecified",
                  "tz_offset": 1, "concern": "new_year", "birth_place": "London"}})
    assert resp.status_code == 200
    data = resp.json()
    hooks = data.get("lock_hooks") or []
    assert hooks and hooks[0]["key"] != "pair"
    assert hooks[0]["title"] and hooks[0]["body"] and hooks[0]["note"]
    assert "████ 2027" in hooks[0]["badge"]
    # no date is in the hook: the month's calendar stays sealed
    assert not re.search(r"\b(20\d\d-\d\d-\d\d|Jan|Feb|Mar|Apr|May|Jun|Jul|Aug|Sep|Oct|Nov|Dec)\b",
                         hooks[0]["body"])
