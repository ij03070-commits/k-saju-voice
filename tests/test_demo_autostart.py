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


def test_the_free_room_without_a_date_is_sent_to_the_chart_form(client, app_module):
    """No date, no session: the door sends the hit to the first screen's date field.

    A crawler or a stale bookmark asking for /demo-room without a birth date used
    to mint a real demo session, counted on demo_starts and taken off the day's
    cap. Now it only counts demo_no_date and lands on the landing page's form.
    """
    issued = client.get("/demo-room", params={"mode": "chat"}, follow_redirects=False)
    assert issued.status_code == 302
    assert issued.headers["location"] == "/?from=demo#chart"
    page = client.get(issued.headers["location"]).text
    assert "dob=" not in issued.headers["location"]
    assert 'id="hookDob"' in page
    assert 'id="roomBoot"' not in page
    assert "ks-autostart" not in page
    # Nothing was spent: no demo hit is recorded for the refused door.
    assert app_module.store.demo_hits_today("testclient") == (0, 0)


def test_datelss_demo_hits_cannot_burn_the_daily_cap(client, app_module):
    """Crawlers hitting bare /demo spend nothing: the cap is still there for people.

    Six date-less hits — one more than the five-an-hour burst window — mint no
    session, record no demo hit and do not trip the hourly limiter; the dated
    visit right after them still opens the free preview.
    """
    for _ in range(6):
        hit = client.get("/demo", follow_redirects=False)
        assert hit.status_code == 302
        assert hit.headers["location"] == "/?from=demo#chart"
    assert app_module.store.demo_hits_today("testclient") == (0, 0)
    dated = client.get("/demo?mode=chat&dob=1990-05-14", follow_redirects=False)
    assert dated.status_code == 303
    assert app_module.store.demo_hits_today("testclient") == (1, 1)
    # The network's second free preview (the limit is 2) is still available.
    second = client.get("/demo?mode=chat&dob=1988-02-03", follow_redirects=False)
    assert second.status_code == 303
    assert app_module.store.demo_hits_today("testclient") == (2, 2)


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


def test_the_landing_free_door_holds_no_demo_address_in_the_html(client):
    """The quiet free door is a link the page turns into a dated /demo address.

    A plain href="/demo?mode=chat" in the HTML was followed by crawlers and
    stale readers, and every one of those visits minted a date-less demo
    session that could never autostart — so the page keeps no /demo link in its
    markup and landing.js builds the address from the date the visitor typed.
    """
    body = client.get("/").text
    assert 'href="/demo' not in body
    assert 'id="chartChatCta" href="#chart" data-demo-door' in body
    script = client.get("/static/landing.js").text
    assert 'node.closest("a[data-demo-door]")' in script
    assert 'new URL("/demo?mode=chat", window.location.origin)' in script
    assert 'url.searchParams.set("dob", date)' in script


def test_a_demo_door_opened_without_a_date_is_counted_apart(client, app_module):
    import sqlite3

    human = {"user-agent": ("Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 "
                            "(KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36")}

    def events():
        with sqlite3.connect(app_module.store.DB_PATH) as conn:
            return {(row[0], row[1]): row[2]
                    for row in conn.execute("SELECT name, path, count FROM events").fetchall()}

    client.get("/demo", headers=human, follow_redirects=False)
    found = events()
    assert found.get(("demo_start", "/demo-room")) is None      # no session minted
    assert found.get(("demo_no_date", "/demo-room")) == 1

    client.get("/demo", params={"dob": "1990-05-14"}, headers=human, follow_redirects=False)
    found = events()
    assert found.get(("demo_start", "/demo-room")) == 1
    assert found.get(("demo_no_date", "/demo-room")) == 1   # the dated door is not one


def test_the_free_room_strip_offers_the_full_reading_while_the_minute_runs(
        client, app_module, monkeypatch):
    monkeypatch.setattr(app_module, "GUMROAD_CHECKOUT_URL", "https://kfortune.gumroad.com/l/ksaju")
    monkeypatch.setattr(app_module, "PAYMENT_PROVIDER", "gumroad")
    _, page = _room_page(client, dob="1988-05-14")
    strip = page[page.index('id="demoStrip"'):]
    strip = strip[:strip.index("</div>")]
    assert 'id="demoBuyNow"' in strip
    assert 'href="https://kfortune.gumroad.com/l/ksaju?wanted=true"' in strip
    assert 'data-track="checkout"' in strip
    assert "Full reading · $" in strip
    assert 'target="_blank"' in strip
    css = client.get("/static/styles.css").text
    assert ".demo-strip .ds-buy {" in css
