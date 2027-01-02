"""The hook that sells one thing: a question first, the charm as the reward.

A visitor who never pays leaves with nothing, so the first screen has to open a
question they want answered — one thing in their 2027, or the two of them read
together — and then name the reward at the end of it, the personal 2027 부적 with
the full reading and the written report, not a list of three services.

These tests hold the shape of that hook in the two places it decides a sale: the
first screen of the landing page, and the moment the free minute ends.
"""

from __future__ import annotations

REPO = __import__("pathlib").Path(__file__).resolve().parents[1]


def slice_between(body: str, start: str, end: str) -> str:
    i = body.index(start)
    return body[i:body.index(end, i)]


def flat(text: str) -> str:
    return " ".join(text.split())


# ---------------------------------------------------------------------------
# The first screen
# ---------------------------------------------------------------------------

def test_the_first_screen_opens_on_curiosity_and_offers_the_pair(client):
    """The date field and gold button come first; the pair stays one tap away.

    2027-01-02 UX funnel P1: the four questions are now focus chips under the
    sample row (in place, no page change), and the home form keeps its own
    solo/couple choice in the optional fold so the date and gold button stay
    on the first phone screen.
    """
    body = client.get("/").text
    form = slice_between(body, 'id="hookForm"', "</form>")
    assert 'data-hookfor="pair"' in form and "💘 Couple Compatibility" in form
    assert 'data-hookfor="solo"' in form and "For Me (Solo)" in form
    # The pair still opens its own second date inside the same form, in the fold.
    assert form.index('id="hookDob"') < form.index('class="hook-more"')
    assert form.index('class="hook-more"') < form.index('class="hook-for"')
    assert form.index('class="hook-for"') < form.index('id="hookPartnerDob"')
    assert 'id="hookPartner"' in form
    assert 'hidden' in form[form.index('id="hookPartner"'):form.index('id="hookPartner"') + 60]
    sub = flat(slice_between(body, 'class="lead hook-sub"', "</p>"))
    # 2027-01-02 UX funnel P1: two lines on a phone — the promise only.
    assert "Four Pillars" in sub
    assert "missing element" in sub
    assert "turning-point month" in sub
    assert "Free, no signup" in sub
    # the KASI / True Solar Time proof moved to its own quiet line under the CTA
    assert "KASI-verified Korean Saju · True Solar Time (359 cities) · 9 languages" in flat(body)
    # The couple is one line of its own, beside the chip that opens it.
    pair = flat(slice_between(body, 'class="hook-pair-line"', "</p>"))
    assert "Add a second birth date" in pair and "clash in 2027" in pair


def test_the_button_says_couple_when_the_couple_is_chosen(client):
    """The promise under the thumb follows the chips: a pair is told so."""
    body = client.get("/").text
    cta = slice_between(body, 'id="hookCta"', "</button>")
    assert 'data-pair-main="See Our 2027 Compatibility Chart →"' in cta
    assert 'data-solo-main="See My Free 2027 Chart →"' in cta
    # Even before the tap, the first screen says the couple is possible.
    assert "Two charts" in flat(cta)
    assert "Four Pillars · Five Elements · your 2027 month" in flat(cta)
    js = (REPO / "static/landing.js").read_text(encoding="utf-8")
    assert "function syncHookCta(pair)" in js
    assert "syncHookCta(pair);" in js          # on the chip tap
    assert "syncHookCta(true);" in js           # and when a pair is remembered


def test_the_reward_is_the_charm_at_the_end_not_a_list_of_three(client):
    body = client.get("/").text
    hook = slice_between(body, 'class="hook" id="hook"', 'class="hook-aside"')
    text = flat(hook)
    # The charm is the decided reward, named with the reading it comes with...
    assert "Free 60-second chat first, then" in text and "the answer, and a charm to keep" in text
    assert "$4.99" in text
    assert "the 2027 Korean talisman (bujeok)" in text or "talisman (bujeok) beside them" in text
    assert "Full Saju Summary" in text
    # ...and the first screen no longer prices "all three parts" as a bundle.
    assert "all three parts" not in body
    assert "No $30–$60 report walls · no forced signup · no subscription" in flat(body)
    # The three-item tower under the phone line is gone; the gift block below
    # the button names the reading and the charm, two items and no third.
    reward = flat(slice_between(hook, 'class="hook-gift-copy"', "</form>"))
    assert "the 5 full minutes" in reward and "talisman (bujeok)" in reward


def test_the_price_is_not_asked_for_before_the_date(client):
    """The first screen asks for a date before it names a price: $4.99 sits
    under the free-chart button, never between the visitor and the field."""
    body = client.get("/").text
    hook = slice_between(body, 'class="hook" id="hook"', 'class="hook-aside"')
    assert hook.index('id="hookDob"') < hook.index('id="hookCta"')
    assert hook.index('id="hookCta"') < hook.index('class="hook-price hook-value-anchor"')
    # Above the form, the promise carries no price at all.
    before_form = slice_between(hook, 'class="lead hook-sub"', 'id="hookForm"')
    assert "$4.99" not in before_form
    # The banner that used to sit above the birth-date field is gone.
    assert 'class="hook-set-inline"' not in body


def test_the_pair_answer_travels_into_the_free_minute(client):
    js = (REPO / "static/landing.js").read_text(encoding="utf-8")
    # The hook form sends the second chart under the room's own prefix...
    assert 'url.searchParams.set("partner_dob"' in js or 'params.set("partner_dob"' in js
    assert 'params.set("partner_dob", partner.dob)' in js
    # ...every card below carries it too...
    assert "carriedPartner" in js
    # ...and a pair without their date is refused in words, never guessed.
    assert "Add their date of birth as YYYY-MM-DD — or tap For Me (Solo)." in js


def test_a_pair_typed_in_the_link_opens_the_room_with_both(client):
    first = client.get("/demo-room?mode=chat&dob=1990-05-05&partner_dob=1988-11-02",
                       follow_redirects=False)
    assert first.status_code == 303
    page = client.get(first.headers["location"]).text
    block = page[page.index("prefillPartner"):page.index("prefillPartner") + 400]
    assert "1988-11-02" in block


# ---------------------------------------------------------------------------
# The end of the free minute
# ---------------------------------------------------------------------------

def test_the_minute_ends_one_line_before_the_answer(client):
    body = flat(client.get("/start?token=" +
                           client.get("/demo-room?mode=chat&dob=1990-05-14", follow_redirects=False)
                           .headers["location"].split("token=")[1].split("&")[0]).text)
    # The typed preview ends on what the free minute left open, and it says the
    # minute is what ended — never a single answer.
    assert "Your 60 seconds of free chat are done" in body
    assert "answered what you asked in your free 60 seconds" in body
    # The finish is named as one set: the sentence, the report and the charm.
    assert "The next five minutes finish it — and you keep all three" in body
    assert "your written 2027 report and your own 2027 talisman" in body


def test_the_offer_is_written_for_the_concern_and_ends_on_the_charm(client):
    js = client.get("/static/consult.js").text
    for phrase in ("the month your love line turns is named",
                   "the month your career line turns is named",
                   "the month your money line turns is named",
                   "the month your 2027 flow turns is named"):
        assert phrase in js.lower()
    assert "the talisman cut for this chart are five warm minutes away" in js
    # A two-person minute ends on the pair and the charm cut from the chart.
    assert "your 2027 talisman is already cut and waiting" in js
