"""The free minute that opens by itself — the page a phone sees first.

The landing page's gold button carries the date into `/demo-room?dob=…`, which
answers 303 to `/start?token=…&dob=…`. The room is drawn by consult.js, which
costs a couple of seconds on a phone: while it loads, the served HTML used to
show the empty "Your date of birth" form again — the very question the visitor
had just answered. These tests pin the opening card that stands there instead,
and the fallback back to the form (with the date filled in) if the room has not
opened after seven seconds.
"""

from __future__ import annotations

import pytest

OWNER_TOKEN = "owner-test-token-123"


def _room_page(client, **params):
    issued = client.get("/demo-room", params={"mode": "chat", **params}, follow_redirects=False)
    assert issued.status_code == 303
    location = issued.headers["location"]
    return location, client.get(location).text


def _input_tag(page: str, input_id: str) -> str:
    start = page.index(f'id="{input_id}"')
    return page[start:page.index(">", start)]


def test_the_free_room_with_a_date_shows_the_opening_card_instead_of_the_empty_form(client):
    location, page = _room_page(client, dob="1988-05-14")
    assert "dob=1988-05-14" in location

    # The card: the reader, the minute and the date already being drawn.
    assert 'id="roomBoot"' in page
    assert "Opening your free 60-second chat with" in page
    assert "1988-05-14" in page
    # It is the server's hold, not a script: the card is visible and the empty
    # intake form is hidden from the first paint (html.ks-autostart).
    assert "ks-autostart" in page
    assert 'classList.add("ks-autostart")' in page
    # The hold has a way out: seven seconds without the room brings the form back.
    assert "if (!window.__ksRoomShown) document.documentElement.classList.remove(\"ks-autostart\")" in page
    assert "7000" in page

    # If the form does come back, the date is already in it (never the blank one).
    assert 'value="1988-05-14"' in _input_tag(page, "birthDate")
    assert 'value="1988-05-14"' in _input_tag(page, "birthDateNative")
    # What the link carried is also pressed on the form: calendar and gender.
    assert 'data-calendar="solar" aria-pressed="true"' in page
    assert 'data-gender="female" aria-pressed="false"' in page

    # The room script starts downloading while the HTML is parsed.
    assert '<link rel="preload" as="script" href="/static/consult.js?v=' in page


def test_the_prefill_carried_by_the_link_is_pressed_on_the_form(client):
    _, page = _room_page(client, dob="1988-05-14", calendar="lunar", gender="female")
    assert 'data-calendar="lunar" aria-pressed="true"' in page
    assert 'data-calendar="solar" aria-pressed="false"' in page
    assert 'data-gender="female" aria-pressed="true"' in page
    assert 'id="calendar" value="lunar"' in page


def test_a_couple_link_says_both_charts_are_being_drawn(client):
    _, page = _room_page(client, dob="1988-05-14", partner_dob="1990-02-03")
    assert 'id="roomBoot"' in page
    assert "Both charts —" in page
    assert "1990-02-03" in page


def test_the_free_room_without_a_date_keeps_the_form_and_no_card(client):
    issued = client.get("/demo-room", params={"mode": "chat"}, follow_redirects=False)
    assert issued.status_code == 303
    page = client.get(issued.headers["location"]).text
    assert "dob=" not in issued.headers["location"]
    assert 'id="roomBoot"' not in page
    assert "ks-autostart" not in page
    # The blank form stays for a visitor who has not given a date yet.
    assert 'id="birthDate"' in page
    assert 'value="' not in _input_tag(page, "birthDate")


def test_the_owner_test_reading_never_gets_the_card(client, app_module, monkeypatch):
    monkeypatch.setattr(app_module, "ADMIN_TOKEN", OWNER_TOKEN)
    minted = client.get("/admin/free-test",
                        params={"token": OWNER_TOKEN, "kind": "demo", "dob": "1988-05-14"},
                        follow_redirects=False)
    assert minted.status_code == 303
    page = client.get(minted.headers["location"]).text
    assert "testMode: true" in page
    assert 'id="roomBoot"' not in page
    assert "ks-autostart" not in page


def test_the_room_script_retires_the_card_when_the_room_opens_and_when_it_fails(client):
    script = client.get("/static/consult.js").text
    assert 'document.documentElement.classList.remove("ks-autostart");' in script
    assert "window.__ksRoomShown = true;" in script
    # Every way out of prefillRoom lets the form through again.
    assert script.count('document.documentElement.classList.remove("ks-autostart");') >= 3


def test_the_opening_card_holds_the_form_only_while_autostart_is_set(client):
    css = client.get("/static/styles.css").text
    assert "html.ks-autostart #intake { display: none; }" in css
    assert "html.ks-autostart #roomBoot { display: block; }" in css
    assert ".room-boot { display: none; }" in css
