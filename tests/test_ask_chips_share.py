"""One tap to ask, one tap to pass it on.

The owner's brief (2026-12-15): a free visitor who does not know what to type is
the bottleneck, so three real questions sit above the type box and send
themselves; and the line that lands can be shared — as the sentence and the
address only, never a birth date, never a chart.
"""

from __future__ import annotations

from datetime import timedelta

import pytest

SHARE_HOST = "https://ksajuvoice.com"


def demo_token(app_module) -> str:
    session = app_module.store.create_session(kind="demo", ttl=timedelta(days=1))
    return session["token"]


def paid_token(app_module) -> str:
    session = app_module.store.create_session(kind="paid", email="chips@example.com",
                                              order_id="sale_chips_1")
    return session["token"]


# ---------------------------------------------------------------------------
# 1. The three questions, in the free room only
# ---------------------------------------------------------------------------

def test_the_free_room_carries_three_question_chips_above_the_box(client, app_module):
    body = client.get(f"/start?token={demo_token(app_module)}").text
    assert 'id="askChips"' in body
    chips = body[body.index('id="askChips"'):]
    chips = chips[:chips.index("</div>")]
    asks = [part.split('"')[0] for part in chips.split('data-ask="')[1:]]
    assert len(asks) == 3
    # The owner's three (2026-12-16): the turning-point month, love & marriage,
    # and the 2027 career-or-money move.
    assert asks[0] == "When is my 2027 turning-point month?"
    assert asks[1] == "What does my chart say about love &amp; marriage?"
    assert asks[2] == "Career or money move in 2027?"
    # Hidden until the room says the visitor has not asked yet.
    assert 'id="askChips" hidden' in body
    # And above the type box, so the tap is where the thumb already is.
    assert body.index('id="askChips"') < body.index('id="typeBox"')


def test_a_paid_room_has_no_chips(client, app_module):
    body = client.get(f"/start?token={paid_token(app_module)}").text
    assert 'id="askChips"' not in body


def test_the_chips_send_themselves_and_disappear_once_asked(client):
    js = client.get("/static/consult.js").text
    assert "function setupAskChips()" in js
    assert "function paintAskChips()" in js
    # Shown only in the free typed room, before the question, while it is free.
    assert "state.demoChat && !state.demoLocked && !state.chatBusy && !askedAlready()" in js
    # A tap fills the box and sends, without a second press.
    assert "chip.getAttribute(\"data-ask\")" in js
    assert "sendTyped();" in js
    # Gone after the seeker's own turn, and back if the turn failed.
    assert "function askedAlready()" in js
    assert "turn.role === \"seeker\"" in js
    assert "paintAskChips();" in js


def test_the_chips_stack_one_to_a_row_so_they_fit_a_phone_without_clipping(client):
    css = client.get("/static/styles.css").text
    assert ".ask-chips" in css and ".ask-chip" in css
    # One question to a row: the longest sentence fits a 390px screen on one line
    # and can still wrap inside the button if a font is wider.
    assert "display: flex; flex-direction: column" in css
    assert ".ask-chip" in css and "width: 100%" in css
    assert "white-space: normal; overflow-wrap: anywhere" in css
    chip_block = css[css.index(".ask-chip {"):css.index(".ask-chip:active")]
    assert "text-overflow: ellipsis" not in chip_block
    assert ".ask-chips[hidden] { display: none !important; }" in css


# ---------------------------------------------------------------------------
# 2. The share button on an answer
# ---------------------------------------------------------------------------

def test_the_answer_bubble_carries_a_share_button(client):
    js = client.get("/static/consult.js").text
    assert "function shareRow(" in js
    assert "Share this reading" in js
    # A finished answer only: the live bubble gets it when it stops typing, and
    # a replayed turn gets it as it is drawn.
    assert "body.appendChild(shareRow(clean))" in js
    assert "if (role === \"master\" && turn.text) body.appendChild(shareRow(turn.text))" in js


def test_the_share_is_the_line_and_the_address_and_nothing_else(client):
    js = client.get("/static/consult.js").text
    assert SHARE_HOST in js
    # The birth details are stripped before anything leaves the phone.
    assert "\\b\\d{4}-\\d{2}-\\d{2}\\b" in js           # a date of birth
    assert "\\b\\d{1,2}:\\d{2}\\b" in js                 # a birth time
    assert "\\(?\\bborn\\b" in js                       # "born 5 May 1990"
    # One sentence, cut short rather than run on.
    assert "first.length > 180" in js
    # The system share sheet first, the clipboard after it.
    assert "navigator.share(" in js
    assert "navigator.clipboard.writeText" in js
    assert "document.execCommand(\"copy\")" in js


def test_the_copy_is_confirmed_on_screen(client):
    js = client.get("/static/consult.js").text
    css = client.get("/static/styles.css").text
    assert "Copied — paste it anywhere." in js
    assert "Shared." in js
    assert "function toast(" in js
    assert ".room-toast" in css and ".room-toast.on" in css
    assert "aria-live" in js                           # the toast is spoken too
