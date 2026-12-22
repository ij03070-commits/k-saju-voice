"""The lunar date, converted on the spot, and the ?v= that gets the new scripts in.

A phone keeps an old landing.js through a deploy: the new HTML shows the Lunar
chip, the old script has no handler behind it, and the button "does not press".
Two things are tested here — the light conversion API the pages now call, and the
version tag on every /static link that stops the old file being used at all.
"""

from __future__ import annotations


def demo_token(client) -> str:
    response = client.get("/demo-room?mode=chat&dob=1990-05-14", follow_redirects=False)
    assert response.status_code == 303
    return response.headers["location"].split("token=")[1].split("&")[0]


def test_lunar_to_solar_converts_the_owners_own_date(client):
    response = client.get("/api/lunar-to-solar?date=1973-01-12&leap=false")
    assert response.status_code == 200
    data = response.json()
    assert data["solar"] == "1973-02-14"
    assert data["lunar"] == "1973-01-12"
    assert data["leap"] is False
    assert data["solar_label"] == "February 14, 1973"


def test_lunar_to_solar_is_the_same_maths_the_chart_uses(client, app_module):
    import saju

    data = client.get("/api/lunar-to-solar?date=1990-05-05").json()
    assert data["solar"] == saju.lunar_to_solar(1990, 5, 5).isoformat()


def test_lunar_to_solar_reads_the_leap_month_flag(client):
    # 1973 has no leap first month, so the same date with leap=true is refused...
    response = client.get("/api/lunar-to-solar?date=1973-01-12&leap=true")
    assert response.status_code == 400
    assert "leap" in response.json()["detail"].lower()
    # ...while a year that does have one converts to a different day than the plain month.
    plain = client.get("/api/lunar-to-solar?date=2023-02-10").json()["solar"]
    leap = client.get("/api/lunar-to-solar?date=2023-02-10&leap=true").json()
    assert leap["leap"] is True
    assert leap["solar"] == "2023-03-31"
    assert leap["solar"] != plain


def test_lunar_to_solar_refuses_a_date_that_does_not_exist(client):
    response = client.get("/api/lunar-to-solar?date=1973-02-30")
    assert response.status_code == 400
    assert "not a valid Korean lunar date" in response.json()["detail"]


def test_lunar_to_solar_refuses_malformed_and_out_of_range_input(client):
    assert client.get("/api/lunar-to-solar").status_code == 400
    assert client.get("/api/lunar-to-solar?date=12-01-1973").status_code == 400
    assert client.get("/api/lunar-to-solar?date=1800-01-01").status_code == 400


def test_asset_version_is_a_stable_string(app_module):
    version = app_module.asset_version()
    assert version
    assert len(version) <= 40
    assert version == app_module.templates.env.globals["asset_v"]


def test_every_static_link_carries_the_version(client):
    version = client.get("/").text.split("/static/landing.js?v=")[1].split('"')[0]
    assert len(version) >= 7

    landing = client.get("/").text
    for asset in ("styles.css", "landing.js", "talisman.js", "track.js"):
        assert f"/static/{asset}?v={version}" in landing, asset
        assert f'src="/static/{asset}"' not in landing
        assert f'href="/static/{asset}"' not in landing

    room = client.get(f"/start?token={demo_token(client)}").text
    for asset in ("styles.css", "consult.js", "talisman.js", "track.js"):
        assert f"/static/{asset}?v={version}" in room, asset
    assert 'src="/static/consult.js"' not in room


def test_the_selected_chip_is_filled_and_ringed(client):
    css = client.get("/static/styles.css").text
    rule = css.split('.chip[aria-pressed="true"]', 1)[1].split("}", 1)[0]
    assert "rgba(154, 107, 47, 0.22)" in rule       # a fill, not a 0.10 whisper
    assert "font-weight: 600" in rule
    assert "box-shadow: inset 0 0 0 1px var(--gold)" in rule


def test_pages_are_revalidated_and_assets_are_not(client):
    page = client.get("/")
    assert page.headers["cache-control"] == "no-cache, must-revalidate"
    asset = client.get("/static/landing.js")
    assert asset.headers.get("cache-control") != "no-cache, must-revalidate"


def test_the_pages_ask_for_the_conversion_while_the_date_is_typed(client):
    for path in ("/static/landing.js", "/static/consult.js"):
        script = client.get(path).text
        assert "/api/lunar-to-solar" in script, path
        assert "→ Solar ${data.solar} · 양력 변환" in script, path
        assert "solarPreview" in script, path


def test_a_new_date_from_the_link_does_not_keep_the_old_calendar(client):
    """The room remembers the last date and its calendar. A link that brings a
    different date gets the conversion for that date, and the calendar that was
    remembered for the old one is not silently applied to it."""
    script = client.get("/static/consult.js").text
    assert "shown !== prefill.dob" in script
    assert "A different date is a different chart" in script
    assert 'dispatchEvent(new Event("input"))' in script


def test_both_forms_show_the_conversion_under_the_date(client):
    landing = client.get("/").text
    assert 'id="solarPreview"' in landing
    assert 'aria-live="polite"' in landing
    room = client.get(f"/start?token={demo_token(client)}").text
    assert 'id="solarPreview"' in room
