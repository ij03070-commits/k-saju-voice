"""2026-12-31 18:00 round: the home sample tap stops leaving the first screen,
and the four locked rows say plainly what the $4.99 opens.

1. On the home page ``Try a sample chart →`` (#trySampleBtn) drew the
   1992-05-18 London sample and then jumped 18,959px down the page to the chart
   section — the same jump the hero's own chart used to make until 12-30 23:05.
   The hero's own answer now opens beside the hero (placeResultBesideHero); the
   sample button on that same first screen now opens the same way, so the
   sample banner and its "Enter your own birth date ↑" sit right under the
   button that asked for them.

2. The four locked preview rows under the free cut carried a title and a
   blurred shape only; rows 2 and 3 named nothing concrete (only rows 1 and 4
   had a tag). Each row now carries a visible .cr-lock-get line saying what the
   row holds, and the note under the rows carries the one-time price and the
   $30–$60 market anchor. The free cut itself is untouched: core line + one
   decisive 2027 month, then the lock.

3. The Hangul word 부적 left over on English pages (the SEO tool guides' answers,
   the talisman claim pages' eyebrows) is now talisman (bujeok), the name the
   rest of the site uses. The landing page's design .hanja-inline word and its
   "what is a 부적" explainer stay as designed.
"""

from __future__ import annotations

import html
import re
from pathlib import Path

import pytest

from test_talisman_product import order_token, talisman_ping

ROOT = Path(__file__).resolve().parents[1]


def flat(markup: str) -> str:
    text = re.sub(r"<[^>]+>", " ", markup)
    return re.sub(r"\s+", " ", html.unescape(text)).strip()


def _checkout(monkeypatch, app_module):
    monkeypatch.setattr(app_module, "GUMROAD_CHECKOUT_URL",
                        "https://pay.ksajuvoice.com/l/k-saju-voice")
    monkeypatch.setattr(app_module, "PAYMENT_PROVIDER", "gumroad")


# ---------------------------------------------------------------------------
# 1) the home sample tap opens beside the hero
# ---------------------------------------------------------------------------

def test_the_home_sample_tap_places_the_result_beside_the_hero_first(client):
    script = client.get("/static/landing.js").text
    start = script.index("async function openSample()")
    end = script.index("function setupSampleTry()", start)
    block = script[start:end]
    assert "placeResultBesideHero();" in block
    assert "render(data, { sample: true })" in block
    assert "jumpToResult();" in block
    # placed before the draw, so the card is drawn where the visitor already is
    assert block.index("placeResultBesideHero();") < block.index("render(data, { sample: true })")
    assert block.index("render(data, { sample: true })") < block.index("jumpToResult();")
    # the same helper the hero's own answer uses (12-30 23:05), not a copy
    assert script.count("function placeResultBesideHero()") == 1
    assert script.count("function rememberResultHome()") == 1
    # the hero submit still calls it for the visitor's own chart
    own = script[script.index("async function showOwnChart("):script.index("const SAMPLE_BIRTH")]
    assert "if (nearHero) placeResultBesideHero();" in own


def test_the_sample_banner_still_names_the_sample_and_points_at_the_date_field(client):
    body = client.get("/").text
    banner = body[body.index('id="sampleBanner"'):body.index("</div>", body.index('id="sampleBanner"'))]
    assert "A sample, drawn on load" in banner
    assert 'id="sampleOwn" href="#hookDob"' in banner
    assert 'id="sampleFreeChat"' in banner


# ---------------------------------------------------------------------------
# 2) the four locked rows say what the $4.99 opens
# ---------------------------------------------------------------------------

SOLO_GET = (
    ("months", "Your 2027 calendar — 12 months marked Go, Watch or Hold, with dates."),
    ("love", "Love in 2027 — the month a conversation lands, and the month to wait out."),
    ("wealth", "Money and work in 2027 — the month a document, a move or a first meeting lands."),
    ("talisman", "Your own 9:16 lock-screen charm — 1080 × 1920, drawn from this chart."),
)
PAIR_GET = (
    ("months", "Both 2027 calendars — 12 months each, Go, Watch or Hold, with dates."),
    ("love", "Marriage and reunion in 2027 — the month a conversation lands."),
    ("clash", "The 2027 dynamic — the nerve you both land on, and what each of you carries."),
    ("talisman", "Your own 9:16 lock-screen charm — 1080 × 1920, drawn from this chart."),
)


@pytest.mark.parametrize("path", ["/", "/bazi-calculator", "/bazi-compatibility"])
def test_every_locked_row_names_what_it_holds_before_the_blurred_shape(client, path, app_module, monkeypatch):
    _checkout(monkeypatch, app_module)
    body = client.get(path).text
    locked = body[body.index('id="crLocked"'):body.index('id="crBridge"')]
    assert locked.count('class="cr-lock-get"') == 4, path
    assert locked.count('class="cr-lock-blur"') == 4, path
    text = flat(locked)
    for key, line in SOLO_GET:
        assert f'data-lock="{key}"' in locked, (path, key)
        row = locked[locked.index(f'data-lock="{key}"'):]
        row = row[:row.index("</li>")]
        assert f'<p class="cr-lock-get">{line}</p>' in row, (path, key)
        # the plain line sits above the blurred shape, not inside it
        assert row.index('class="cr-lock-get"') < row.index('class="cr-lock-blur"'), (path, key)
    note = flat(locked[locked.index('class="cr-locked-note"'):])
    assert "One payment of $4.99 opens all four" in note, path
    assert "5-minute reading (chat or voice)" in note, path
    assert "Full Saju Summary Report" in note, path
    assert "No $30–$60 report walls, no subscription." in note, path
    # the free cut did not grow: no chart data, no date, in the plain lines
    plain = " ".join(flat(m) for m in re.findall(r'<p class="cr-lock-get">.*?</p>', locked, re.S))
    assert not re.search(r"\d{4}-\d{2}-\d{2}", plain)
    assert all(word not in plain for word in ("Tiger", "Dragon", "Wood", "Fire", "Earth", "Metal", "Water"))


@pytest.mark.parametrize("path", ["/", "/bazi-compatibility"])
def test_every_pair_locked_row_names_what_it_holds(client, path, app_module, monkeypatch):
    _checkout(monkeypatch, app_module)
    body = client.get(path).text
    locked = body[body.index('id="compatLocked"'):body.index('id="compatBridge"')]
    assert locked.count('class="cr-lock-get"') == 4, path
    assert locked.count('class="cr-lock-blur"') == 4, path
    for key, line in PAIR_GET:
        row = locked[locked.index(f'data-lock="{key}"'):]
        row = row[:row.index("</li>")]
        assert f'<p class="cr-lock-get">{line}</p>' in row, (path, key)
        assert row.index('class="cr-lock-get"') < row.index('class="cr-lock-blur"'), (path, key)
    note = flat(locked[locked.index('class="cr-locked-note"'):])
    assert "One payment of $4.99 opens all four" in note, path
    assert "the 5-minute reading for two (chat or voice)" in note, path
    assert "No $30–$60 report walls, no subscription." in note, path


def test_the_lock_get_line_is_its_own_accent_style(client):
    css = client.get("/static/styles.css").text
    rule = css[css.index(".cr-lock-get {"):css.index(".cr-lock-get {") + 260]
    assert "color: var(--cr-accent);" in rule
    assert "font-size: 12.5px;" in rule
    media = css[css.index("@media (max-width: 720px) {\n  .cr-elline"):]
    assert ".cr-lock-get { font-size: 12px; }" in media[:900]
    # the blurred shape keeps the same 4.2px blur (the lock did not soften)
    blur = css[css.index(".cr-lock-blur {"):css.index(".cr-lock-blur {") + 500]
    assert "filter: blur(4.2px)" in blur


# ---------------------------------------------------------------------------
# 3) the English guides and talisman pages say talisman (bujeok)
# ---------------------------------------------------------------------------

@pytest.mark.parametrize("path", ["/bazi-calculator", "/bazi-compatibility",
                                  "/2027-fire-goat-bazi", "/day-master/jia-wood"])
def test_the_english_guides_no_longer_drop_hangul_bujeok(client, path):
    body = client.get(path).text
    assert "부적" not in body, path
    assert "talisman (bujeok)" in body, path


def test_the_talisman_claim_page_says_talisman_bujeok(client, app_module):
    talisman_ping(client, sale_id="sale_T_BJ1")
    token = order_token(app_module, "sale_T_BJ1")
    page = client.get(f"/talisman-claim?token={token}").text
    assert page.count("Your 2027 talisman (bujeok)") >= 1
    assert "부적" not in page


def test_the_couple_talisman_template_says_talisman_bujeok_too():
    couple = (ROOT / "templates" / "talisman-couple.html").read_text(encoding="utf-8")
    assert "부적" not in couple
    assert "Two charts, two charms · talisman (bujeok)" in couple
    single = (ROOT / "templates" / "talisman.html").read_text(encoding="utf-8")
    assert "부적" not in single
    assert "Your 2027 talisman (bujeok)" in single
