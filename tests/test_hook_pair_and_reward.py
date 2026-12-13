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
    """One date, one question — and the second person is one tap away, in place."""
    body = client.get("/").text
    form = slice_between(body, 'id="hookForm"', "</form>")
    assert 'data-hookfor="pair"' in form and "💘 Me &amp; my partner" in form
    assert 'data-hookfor="solo"' in form
    # Their date opens under the choice, so the minute that starts here is a pair.
    assert 'id="hookPartnerDob"' in form and 'id="hookPartner"' in form
    assert 'hidden' in form[form.index('id="hookPartner"'):form.index('id="hookPartner"') + 60]
    sub = flat(slice_between(body, 'class="lead hook-sub"', "</p>"))
    assert "the one thing your 2027 turns on" in sub
    assert "reads the two of you together" in sub
    assert "Your free chart comes first" in sub


def test_the_reward_is_the_charm_at_the_end_not_a_list_of_three(client):
    body = client.get("/").text
    hook = slice_between(body, 'class="hook" id="hook"', 'class="hook-aside"')
    text = flat(hook)
    # The charm is the decided reward, named with the reading it comes with...
    assert "Free chart first, then" in text and "the answer, and a charm to keep" in text
    assert "$4.99" in text
    assert "the 2027 부적" in text or "부적 beside them" in text
    assert "Full Saju Summary" in text
    # ...and the first screen no longer prices "all three parts" as a bundle.
    assert "all three parts" not in body
    assert "the whole set · no subscription" in flat(body)
    # The three-item tower under the phone line is gone; two items remain.
    reward = slice_between(hook, 'class="hook-set-inline"', "</p>")
    assert "the full 5 minutes" in reward and "the 2027 부적" in reward


def test_the_pair_answer_travels_into_the_free_minute(client):
    js = (REPO / "static/landing.js").read_text(encoding="utf-8")
    # The hook form sends the second chart under the room's own prefix...
    assert 'url.searchParams.set("partner_dob"' in js or 'params.set("partner_dob"' in js
    assert 'params.set("partner_dob", partner.dob)' in js
    # ...every card below carries it too...
    assert "carriedPartner" in js
    # ...and a pair without their date is refused in words, never guessed.
    assert "Add their date of birth as YYYY-MM-DD — or tap Just me." in js


def test_a_pair_typed_in_the_link_opens_the_room_with_both(client):
    first = client.get("/demo?mode=chat&dob=1990-05-05&partner_dob=1988-11-02",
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
                           client.get("/demo", follow_redirects=False)
                           .headers["location"].split("token=")[1]).text)
    assert "one line before the answer" in body
    assert "the month, not yet the move" in body
    # The finish is named as one set: the sentence, the report and the charm.
    assert "The next five minutes finish it — and you keep all three" in body
    assert "your written 2027 report and your own 2027 부적" in body


def test_the_offer_is_written_for_the_concern_and_ends_on_the_charm(client):
    js = client.get("/static/consult.js").text
    for phrase in ("the month your love line turns is named",
                   "the month your career line turns is named",
                   "the month your money line turns is named",
                   "the month your 2027 flow turns is named"):
        assert phrase in js.lower()
    assert "the 부적 cut for this chart are five warm minutes away" in js
    # A two-person minute ends on the pair and the charm cut from the chart.
    assert "your 2027 부적 is already cut and waiting" in js
