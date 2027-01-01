"""The first screen's sample chart, the ES / FR / PT checkout line, and the guide top CTA.

Three conversion changes landed together on 2026-12-24:

1. A real sample chart is in the hero, before any birth date is typed — the same
   1992-05-18 London engine chart the showcase reads, cut down to four pillars,
   Day Master, five-element bars and the one 2027 turning-month line — with a
   one-tap ``Try a sample chart`` button beside the date field (inside the 390px
   fold). The tap draws the sample with ``sample: true`` and scrolls to it; the
   banner carries the way back to the visitor's own date.
2. Every checkout leaf carries a quiet ES · FR · PT switch with one plain line
   per language (a buyer stopped at Gumroad's "año" box), and the browser
   language es / fr / pt opens on its own line. The English two-step leaf is
   untouched.
3. On /bazi-calculator and /bazi-compatibility a compact one-line CTA —
   ``Unlock the rest of 2027 · $4.99 →`` (couple card: ``Unlock the two of
   you · $4.99 →``) — sits right under the Day Master badge of the reading
   card (and under the couple's closing on the pair page), on the first screen
   once the chart is drawn. The home chart answer
   carries the same door since 2026-12-24 22:30 (solo card and pair card). The
   phone bar and the lower #crUnlock / #compatUnlock stay as they were.
"""

from __future__ import annotations

import html
import re
from pathlib import Path

import saju
import showcase

ROOT = Path(__file__).resolve().parents[1]

ES = ("En Gumroad solo pones tu correo y el pago (año = año de vencimiento de la tarjeta, "
      "no tu nacimiento). Tu fecha de nacimiento la ingresas al volver a ksajuvoice.com "
      "(30 s). Garantía de devolución de 7 días.")
FR = ("Sur Gumroad, entrez seulement votre e-mail et le paiement (l'année = expiration de "
      "la carte, pas votre naissance). Vous entrez votre date de naissance au retour sur "
      "ksajuvoice.com (30 s). Garantie satisfait ou remboursé 7 jours.")
PT = ("No Gumroad você coloca apenas e-mail e pagamento (ano = validade do cartão, não seu "
      "nascimento). Sua data de nascimento entra ao voltar para ksajuvoice.com (30 s). "
      "Garantia de reembolso de 7 dias.")
TOP_CTA = "Unlock the two of you · $4.99 →"
SOLO_CTA = "Unlock the rest of 2027 · $4.99 →"


def flat(markup: str) -> str:
    text = re.sub(r"<[^>]+>", " ", markup)
    return re.sub(r"\s+", " ", html.unescape(text)).strip()


def _checkout(monkeypatch, app_module):
    monkeypatch.setattr(app_module, "GUMROAD_CHECKOUT_URL",
                        "https://pay.ksajuvoice.com/l/k-saju-voice")
    monkeypatch.setattr(app_module, "PAYMENT_PROVIDER", "gumroad")


def _paid_token(app_module):
    import uuid
    return app_module.store.create_session(
        kind="paid", email="mina@example.com",
        order_id="sale_hero_" + uuid.uuid4().hex[:8])["token"]


def _guide_under(body: str, anchor: str) -> str:
    at = body.index(anchor)
    end = body.index("</a>", at) + len("</a>")
    start = body.index('<div class="checkout-guide"', end)
    stop = body.index("</div>", start)
    return body[start:stop]


# ---------------------------------------------------------------------------
# 1) The hero sample card, before any date is typed
# ---------------------------------------------------------------------------

def test_the_hero_carries_a_real_sample_card_before_the_form_is_submitted(client):
    body = client.get("/").text
    hero = body[body.index('class="hero'):body.index('id="report-sample"')]
    sample = showcase.sample_showcase()
    # Two copies of the same card: right column on desktop, under the CTA row on a phone.
    assert hero.count('class="smp-card"') == 2
    assert 'class="hero-smp hero-smp-aside"' in hero
    assert 'class="hero-smp hero-smp-inline"' in hero
    text = flat(hero)
    assert "Sample · 1992-05-18 London" in text
    # The engine's own pillars, Day Master, element counts and 2027 line.
    for p in sample["pillars"]:
        if p["hanja"]:
            assert p["hanja"] in text, p
    assert "no hour" in text
    assert "Jia · Yang Wood Day Master" in text
    assert sample["day_master"]["image"] in text
    for e in sample["elements"]:
        assert f"{e['hanja']} {e['count']}" in text, e
    assert "Earth is 0 of 6 characters" in text
    assert "Tiger month (4 Feb to 6 Mar) opens a door" in text
    assert "Horse month (6 Jun to 7 Jul) asks the most" in text
    # A sample is never dressed as a review or a star rating.
    for word in ("★", "5/5", "testimonial", "reviews"):
        assert word not in hero


def test_the_hero_sample_card_is_the_same_chart_the_showcase_reads(client):
    sample = showcase.sample_showcase()
    chart = saju.build_chart(saju.BirthInput.from_dict(dict(
        calendar="solar", year=1992, month=5, day=18, time_known=False,
        gender="unspecified", concern="new_year", birth_place="London")))
    assert [p["hanja"] for p in sample["pillars"][:3]] == ["壬申", "乙巳", "甲午"]
    assert chart["day_master"]["hanja"] == "甲" and chart["day_master"]["element"] == "Wood"
    assert chart["elements"] == {e["name"]: e["count"] for e in sample["elements"]}


def test_the_one_tap_sample_button_sits_with_the_date_field_and_the_cta(client):
    body = client.get("/").text
    hook = body[body.index('class="hook" id="hook"'):body.index('class="hook-aside"')]
    assert hook.index('id="hookDob"') < hook.index('id="trySampleBtn"')
    assert hook.index('id="hookCta"') < hook.index('id="trySampleBtn"')
    assert hook.index('id="trySampleBtn"') < hook.index('class="hook-more"')
    button = hook[hook.index('id="trySampleBtn"') - 80:hook.index('</button>', hook.index('id="trySampleBtn"'))]
    assert 'type="button"' in button and "data-try-sample" in button
    assert "Try a sample chart →" in button
    # The proof link to the showcase stays, after the button and before the section.
    assert 'class="hook-sample-link" href="#report-sample"' in hook
    assert body.index('href="#report-sample"') < body.index('id="report-sample"')
    # The card's own button is the same door: the inline card, the CTA-row button,
    # and the desktop card in the aside.
    assert hook.count("data-try-sample") == 2
    assert body.count("data-try-sample") == 3


def test_the_sample_tap_draws_the_sample_with_sample_true_and_never_counts(client, app_module):
    script = client.get("/static/landing.js").text
    assert "function openSample()" in script
    assert "function setupSampleTry()" in script
    assert '"[data-try-sample]"' in script
    assert "render(data, { sample: true })" in script
    assert "jumpToResult();" in script
    # The preloaded sample is the 1992-05-18 London chart the hero card shows.
    block = script[script.index("const SAMPLE_BIRTH"):script.index("let chartAsked")]
    for token in ("year: 1992", "month: 5", "day: 18", 'birth_place: "London"'):
        assert token in block, token
    assert "sample: true" in script
    # The way back: the sample banner names the visitor's own date field.
    body = client.get("/").text
    banner = body[body.index('id="sampleBanner"'):body.index("</div>", body.index('id="sampleBanner"'))]
    assert "A sample, drawn on load" in banner
    assert 'id="sampleOwn" href="#hookDob"' in banner
    assert "Enter your own birth date" in banner
    assert "sampleOwn" in script

    # The API reply the button asks for is the engine's 1992-05-18 London chart,
    # and a sample draw is not a visitor's chart on the funnel.
    reply = client.post("/api/chart-preview",
                        json={"sample": True, "birth": {
                            "calendar": "solar", "year": 1992, "month": 5, "day": 18,
                            "time_known": False, "gender": "unspecified",
                            "concern": "new_year", "birth_place": "London"}})
    assert reply.status_code == 200
    data = reply.json()
    assert [data["chart"]["pillars"][k]["hanja"] for k in ("year", "month", "day")] == ["壬申", "乙巳", "甲午"]
    assert data["chart"]["elements"]["Earth"] == 0
    import sqlite3
    with sqlite3.connect(app_module.store.DB_PATH) as conn:
        rows = conn.execute("SELECT path, count FROM events WHERE name = 'chart_preview'").fetchall()
    assert rows == []


def test_the_hero_sample_styles_are_served(client):
    css = client.get("/static/styles.css").text
    for rule in (".smp-card", ".smp-pillars", ".smp-elements", ".smp-2027", ".smp-try",
                 ".hook-sample-row", ".hook-try", ".hero-smp-aside", ".hero-smp-inline",
                 ".sample-own", "@media (min-width: 901px)"):
        assert rule in css, rule


# ---------------------------------------------------------------------------
# 2) ES · FR · PT — one line per language under the English checkout leaf
# ---------------------------------------------------------------------------

def test_the_checkout_guide_macro_carries_the_three_language_lines():
    src = (ROOT / "templates" / "_checkout_guide.html").read_text(encoding="utf-8")
    assert "{% macro checkout_langs()" in src
    for text in (ES, FR, PT):
        assert text in src, text[:40]
    for lang in ("es", "fr", "pt"):
        assert f'data-cg-lang="{lang}"' in src
        assert f'data-cg-line="{lang}"' in src
    assert "{{ checkout_langs() }}" in src
    # The English two-step leaf is still there, unchanged in order.
    macro = src[src.index("{% macro checkout_guide"):]
    assert macro.index("Step 1, on Gumroad") < macro.index("Step 2, right after paying")
    assert "7-day money-back guarantee" in macro
    for banned in ("final sale", "no refunds", "was $7.99", "launch special",
                   "1-minute", "free minute", "guaranteed"):
        assert banned not in macro.lower(), banned
    assert "—" not in macro and "–" not in macro


def test_every_checkout_leaf_on_home_and_the_guide_pages_has_the_three_lines(client):
    body = client.get("/").text
    for anchor in ("id=\"crUnlock\"",):
        guide = _guide_under(body, anchor)
        for text in (ES, FR, PT):
            assert text in guide, (anchor, text[:30])
        assert 'data-cg-langs' in guide
    assert body.count("data-cg-langs") == body.count('class="checkout-guide"')
    for path in ("/bazi-calculator", "/bazi-compatibility"):
        page = client.get(path).text
        assert page.count("data-cg-langs") == page.count('class="checkout-guide"'), path
        for text in (ES, FR, PT):
            assert text in page, (path, text[:30])
    calc = client.get("/bazi-calculator").text
    guide = _guide_under(calc, 'id="crUnlock"')
    assert ES in guide and FR in guide and PT in guide


def test_the_after_payment_screens_carry_the_same_three_lines(client, app_module):
    token = _paid_token(app_module)
    page = client.get(f"/start?token={token}").text
    banner = page[page.index('id="intakeStep"'):page.index("</div>", page.index('id="intakeStep"'))]
    assert 'data-cg-langs' in banner
    for text in (ES, FR, PT):
        assert text in banner
    assert "checkout-lang.js" in page
    # A paid room opens on the Step 2 banner; the free room's paywall card carries
    # the same three lines in its checkout leaf.
    assert page.count("data-cg-langs") == 1
    demo = client.get("/demo-room?mode=chat&dob=1990-05-14", follow_redirects=False)
    assert demo.status_code == 303
    demo_token = demo.headers["location"].split("token=")[1].split("&")[0]
    demo_page = client.get(f"/start?token={demo_token}").text
    card = demo_page[demo_page.index('id="demoChatCard"'):]
    for text in (ES, FR, PT):
        assert text in card
    assert "checkout-lang.js" in demo_page

    import uuid
    order = "sale_hero_thanks_" + uuid.uuid4().hex[:8]
    app_module.store.create_session(kind="paid", email="buyer@example.com", order_id=order)
    thanks = client.get(f"/thanks?sale_id={order}").text
    at = thanks.index('id="thanksNext"')
    ends = [thanks.index(mark, at) for mark in ('class="thanks-note"', 'class="thanks-link"',
                                                 'class="prep"', 'class="notice"') if mark in thanks[at:]]
    box = thanks[at:min(ends) if ends else at + 2000]
    assert 'data-cg-langs' in box
    for text in (ES, FR, PT):
        assert text in box
    assert "checkout-lang.js" in thanks


def test_the_language_script_picks_the_browser_language_and_switches_on_tap(client):
    resp = client.get("/static/checkout-lang.js")
    assert resp.status_code == 200
    js = resp.text
    for token in ("navigator.languages", '["es", "fr", "pt"]', "data-cg-lang", "data-cg-line",
                  "aria-pressed", "is-on", "[data-cg-langs]"):
        assert token in js, token
    for path in ("/", "/bazi-calculator", "/bazi-compatibility"):
        assert "checkout-lang.js" in client.get(path).text, path
    css = client.get("/static/styles.css").text
    for rule in (".cg-langs", ".cg-lang-tab", ".cg-lang-line", ".cg-lang-line[hidden]"):
        assert rule in css, rule


# ---------------------------------------------------------------------------
# 3) The guide results' compact top CTA under the Day Master
# ---------------------------------------------------------------------------

def test_the_calculator_result_has_the_compact_cta_under_the_day_master(client, app_module,
                                                                      monkeypatch):
    _checkout(monkeypatch, app_module)
    body = client.get("/bazi-calculator").text
    card = body[body.index('id="chartReading"'):body.index('id="chartKicker"')]
    assert 'id="crBadge"' in card and 'id="guideTopCta"' in card
    # Right under the Day Master badge, before the verdict.
    assert card.index('id="crBadge"') < card.index('id="crVerdict"') < card.index('id="crElLine"') < card.index('id="crMonth"') < card.index('id="guideTopCta"') < card.index('id="crLocked"')
    anchor = card[card.index('id="guideTopCta"') - 120:card.index("</a>", card.index('id="guideTopCta"'))]
    assert SOLO_CTA in anchor
    assert 'data-track="checkout"' in anchor
    assert 'target="_blank"' in anchor and 'rel="noopener"' in anchor
    assert "https://pay.ksajuvoice.com/l/k-saju-voice?wanted=true" in anchor
    # The lower doors stay: the card's bridge door and the phone bar.
    assert 'id="crUnlock"' in card
    assert 'id="guideBuybar"' in body
    # No pair CTA on the one-person page.
    assert 'id="compatTopCta"' not in body
    assert body.count('id="guideTopCta"') == 1


def test_the_compatibility_result_has_the_compact_cta_under_the_couple_title(client, app_module,
                                                                             monkeypatch):
    _checkout(monkeypatch, app_module)
    body = client.get("/bazi-compatibility").text
    pair = body[body.index('id="chartCompat"'):body.index('id="chartReading"')]
    assert 'id="compatDay"' in pair and 'id="compatTopCta"' in pair
    assert pair.index('id="compatDay"') < pair.index('id="compatMonth"') < pair.index('id="compatTopCta"')
    assert pair.index('id="compatTopCta"') < pair.index('id="compatLocked"') < pair.index('id="compatBridge"')
    assert pair.index('id="compatBridge"') < pair.index('id="compatPillars"')
    block = pair[pair.index('id="compatTopCta"') - 120:pair.index("</a>", pair.index('id="compatTopCta"'))]
    assert TOP_CTA in block
    assert 'data-track="checkout"' in block
    assert 'target="_blank"' in block and 'rel="noopener"' in block
    assert "https://pay.ksajuvoice.com/l/k-saju-voice?wanted=true" in block
    # The solo result on the same page keeps its own top CTA (hidden by the script for a pair).
    card = body[body.index('id="chartReading"'):body.index('id="chartKicker"')]
    assert 'id="guideTopCta"' in card
    assert 'id="compatUnlock"' in pair and 'id="guideBuybar"' in body
    js = client.get("/static/guide_chart.js").text
    assert 'const cardTopCta = $("#crTopCta");' in js
    assert "cardTopCta.hidden = pair;" in js


def test_the_top_cta_is_on_the_home_answer_and_the_two_guide_pages(client, app_module,
                                                                  monkeypatch):
    """The compact $4.99 door sits under the Day Master on home too (solo and pair)."""
    _checkout(monkeypatch, app_module)
    home = client.get("/").text
    assert home.count('id="guideTopCta"') == 1
    card = home[home.index('id="chartReading"'):home.index('id="chartKicker"')]
    assert card.index('id="crBadge"') < card.index('id="crVerdict"') < card.index('id="crElLine"') < card.index('id="crMonth"') < card.index('id="guideTopCta"') < card.index('id="crLocked"')
    anchor = card[card.index('id="guideTopCta"') - 120:card.index("</a>", card.index('id="guideTopCta"'))]
    assert SOLO_CTA in anchor and 'data-track="checkout"' in anchor
    # The pair card on home gets the same door under the couple's title line.
    pair = home[home.index('id="chartCompat"'):home.index('id="chartPillars"')]
    assert pair.index('id="compatMonth"') < pair.index('id="compatTopCta"') < pair.index('id="compatPillars"')
    assert home.count('id="compatTopCta"') == 1
    other = client.get("/2027-fire-goat-bazi").text
    assert 'id="guideTopCta"' not in other and 'id="chartReading"' not in other
    css = client.get("/static/styles.css").text
    assert ".guide-topcta" in css and ".guide-topcta-compat" in css
    # Paper-ink button, one accent: the ink fill and the seal-red hover.
    rule = css[css.index(".guide-topcta {"):css.index(".guide-topcta {") + 400]
    assert "var(--ink)" in rule and "border-radius: 2px" in rule


def test_the_top_cta_and_langs_add_no_banned_claim_or_fake_social_proof(client):
    for path in ("/", "/bazi-calculator", "/bazi-compatibility"):
        page = client.get(path).text.lower()
        for banned in ("final sale", "no refunds", "was $7.99", "launch special",
                       "1-minute", "free minute", "guaranteed accuracy", "guaranteed future"):
            assert banned not in page, (path, banned)
        for word in ("★", "5/5", "testimonial"):
            assert word not in page, (path, word)
    guide = client.get("/bazi-calculator").text
    assert "7-day money-back guarantee" in guide
    assert "$4.99" in guide
