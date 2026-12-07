"""A paid reading is written up and mailed whether or not the buyer stays.

Three roads lead to the same place — the finish button, the five minutes running
out, and the tab simply closing — and each one ends with the report in the
buyer's inbox, exactly once.
"""

from __future__ import annotations

import asyncio
import json
import sqlite3
import time
import uuid
from datetime import timedelta

import pytest
from fastapi.testclient import TestClient


@pytest.fixture(autouse=True)
def empty_sessions(app_module):
    """Every test here owns the sessions table; nothing from another test survives."""
    with sqlite3.connect(app_module.store.DB_PATH) as conn:
        conn.execute("DELETE FROM sessions")
    yield


@pytest.fixture()
def watch(app_module):
    """Treat every reading in this test as newer than the sweeper's floor."""
    app_module.store.set_meta(app_module.store.REPORT_WATCH_KEY,
                              app_module.store.iso(app_module.store.now() - timedelta(days=1)))
    return app_module.store.report_watch_since()


def paid_reading(app_module, birth_payload, *, email="buyer@example.com",
                 minutes_quiet=0.0, reader="haneul", kind="paid"):
    """A paid link the buyer opened, then left `minutes_quiet` minutes ago."""
    session = app_module.store.create_session(
        kind=kind, email=email, order_id=f"order_{uuid.uuid4().hex[:10]}",
        amount_cents=499, currency="USD")
    birth = app_module.saju.BirthInput.from_dict(birth_payload)
    chart = app_module.saju.build_chart(birth)
    app_module.store.save_birth(session["id"], birth.__dict__, chart, "Mina", "", reader_id=reader)
    app_module.store.claim_token(session["token"])
    if minutes_quiet:
        quieten(app_module, session["id"], minutes=minutes_quiet)
    return app_module.store.get(session["id"])


def quieten(app_module, session_id, *, minutes=11.0, started_minutes=None):
    """Backdate the last thing heard from a reading (its beat)."""
    stamp = app_module.store.iso(app_module.store.now() - timedelta(minutes=minutes))
    started = (app_module.store.iso(app_module.store.now() - timedelta(minutes=started_minutes))
               if started_minutes is not None else stamp)
    with sqlite3.connect(app_module.store.DB_PATH) as conn:
        conn.execute("UPDATE sessions SET last_seen_at=?, started_at=? WHERE id=?",
                     (stamp, started, session_id))


@pytest.fixture()
def mailer(monkeypatch, app_module):
    """A working mail backend that records every message instead of sending it."""
    sent: list[tuple[str, str]] = []

    async def fake_send(to, subject, text, html):
        sent.append((to, subject))
        return "sent (webhook)"

    monkeypatch.setattr(app_module.notify, "mode", lambda: "webhook")
    monkeypatch.setattr(app_module.notify, "send", fake_send)
    return sent


def sweep(app_module):
    return asyncio.run(app_module.sweep_readings())


# ---------------------------------------------------------------------------
# The finish button
# ---------------------------------------------------------------------------

def test_finish_mails_the_report_to_the_buyer_once(client, app_module, birth_payload, mailer):
    reading = paid_reading(app_module, birth_payload)
    response = client.post("/api/consult/finish", json={
        "session_id": reading["id"],
        "turns": [{"role": "seeker", "text": "Will I find a partner this year?"},
                  {"role": "master", "text": "Your Metal is strong; softness is the work."}],
        "duration_sec": 152})
    assert response.status_code == 200
    body = response.json()
    assert body["email"].startswith("sent")
    assert [to for to, _ in mailer] == ["buyer@example.com"]

    session = app_module.store.get(reading["id"])
    assert session["report_id"] == body["report_id"]
    assert session["report_emailed_at"]
    assert session["email_status"].startswith("sent")

    # The client retries a finish that timed out; the same report must not be
    # mailed a second time.
    again = client.post("/api/consult/finish", json={
        "session_id": reading["id"], "turns": [], "duration_sec": 152})
    assert again.json()["report_id"] == body["report_id"]
    assert len(mailer) == 1


def test_finish_still_works_when_the_mailer_is_off(client, app_module, birth_payload, monkeypatch):
    monkeypatch.setattr(app_module.notify, "mode", lambda: "off")
    reading = paid_reading(app_module, birth_payload)
    response = client.post("/api/consult/finish", json={
        "session_id": reading["id"], "turns": [], "duration_sec": 60})
    assert response.status_code == 200
    assert response.json()["email"] == "not configured"
    assert app_module.store.get(reading["id"])["report_id"]
    # Nothing was stamped, so the report is still owed and can go later.
    assert not app_module.store.get(reading["id"])["report_emailed_at"]


def test_a_finished_report_is_mailed_by_the_sweep_when_the_backend_comes_back(
        client, app_module, birth_payload, monkeypatch, mailer):
    reading = paid_reading(app_module, birth_payload)
    monkeypatch.setattr(app_module.notify, "mode", lambda: "off")
    client.post("/api/consult/finish", json={"session_id": reading["id"], "turns": [],
                                             "duration_sec": 60})
    assert mailer == []

    monkeypatch.setattr(app_module.notify, "mode", lambda: "webhook")
    result = sweep(app_module)
    assert result["emailed"] == 1
    assert [to for to, _ in mailer] == ["buyer@example.com"]
    assert sweep(app_module)["emailed"] == 0
    assert len(mailer) == 1


# ---------------------------------------------------------------------------
# The tab that closed
# ---------------------------------------------------------------------------

def test_a_reading_left_for_ten_minutes_is_written_up_and_mailed(
        client, app_module, birth_payload, watch, mailer):
    reading = paid_reading(app_module, birth_payload, minutes_quiet=11)
    result = sweep(app_module)
    assert result["written"] == 1 and result["emailed"] == 1
    assert [to for to, _ in mailer] == ["buyer@example.com"]

    session = app_module.store.get(reading["id"])
    assert session["status"] == "completed"
    assert session["report_id"].startswith("rep_")
    assert session["report"]["sections"]
    assert session["report"]["cut_short"] is True
    # Dated from the last moment the room was heard, not from the sweep.
    assert session["ended_at"] == session["last_seen_at"]

    page = client.get(f"/report/{session['report_id']}")
    assert page.status_code == 200
    assert "ended before its minutes did" in page.text

    # The link cannot start a second reading now — the report is what it opens.
    assert client.post("/api/consult/start", json={"token": reading["token"]}).status_code == 409

    # And a second pass leaves it alone.
    assert sweep(app_module)["written"] == 0
    assert len(mailer) == 1


def test_a_reading_still_inside_the_ten_minutes_is_left_alone(
        client, app_module, birth_payload, watch, mailer):
    reading = paid_reading(app_module, birth_payload, minutes_quiet=9)
    assert sweep(app_module)["written"] == 0
    session = app_module.store.get(reading["id"])
    assert session["status"] == "started" and not session["report_id"]
    assert mailer == []
    # The five minutes are still the buyer's: the home page can offer a resume.
    assert client.get("/").status_code == 200


def test_a_reading_from_before_this_release_is_never_swept(
        client, app_module, birth_payload, mailer):
    """The deploy's first boot is the floor: old test readings are not mailed."""
    app_module.store.set_meta(app_module.store.REPORT_WATCH_KEY,
                              app_module.store.iso(app_module.store.now() - timedelta(minutes=5)))
    reading = paid_reading(app_module, birth_payload, minutes_quiet=30)
    assert sweep(app_module)["written"] == 0
    assert not app_module.store.get(reading["id"])["report_id"]
    assert mailer == []


def test_a_reading_older_than_the_age_limit_is_left_alone(
        client, app_module, birth_payload, watch, mailer):
    reading = paid_reading(app_module, birth_payload)
    quieten(app_module, reading["id"], minutes=60 * 30, started_minutes=60 * 30)
    assert sweep(app_module)["written"] == 0
    assert not app_module.store.get(reading["id"])["report_id"]
    assert mailer == []


def test_a_written_up_reading_keeps_what_was_said(client, app_module, birth_payload,
                                                  watch, mailer):
    reading = paid_reading(app_module, birth_payload, minutes_quiet=11)
    turns = [{"role": "seeker", "text": "Should I take the offer?"},
             {"role": "master", "text": "Your month pillar wants stability."}]
    with sqlite3.connect(app_module.store.DB_PATH) as conn:
        conn.execute("UPDATE sessions SET transcript_json=? WHERE id=?",
                     (json.dumps(turns), reading["id"]))
    assert sweep(app_module)["written"] == 1
    session = app_module.store.get(reading["id"])
    assert session["report"]["transcript"] == turns
    page = client.get(f"/report/{session['report_id']}").text
    assert "Should I take the offer?" in page


def test_a_free_demo_is_never_written_up(client, app_module, birth_payload, watch, mailer):
    reading = paid_reading(app_module, birth_payload, minutes_quiet=11, kind="demo")
    assert sweep(app_module)["written"] == 0
    assert not app_module.store.get(reading["id"])["report_id"]
    assert mailer == []


def test_a_free_demo_report_is_not_mailed_on_its_own(client, app_module, birth_payload, mailer):
    """A trailer's report is the visitor's to send from the page, not ours to push."""
    reading = paid_reading(app_module, birth_payload, kind="demo")
    response = client.post("/api/consult/finish", json={
        "session_id": reading["id"], "turns": [], "duration_sec": 45})
    assert response.status_code == 200
    assert response.json()["email"] == "not paid"
    assert app_module.store.get(reading["id"])["report_id"]
    assert mailer == []


# ---------------------------------------------------------------------------
# Mail failures
# ---------------------------------------------------------------------------

def test_a_failed_mail_is_retried_and_then_left_alone(app_module, birth_payload, watch,
                                                      monkeypatch):
    attempts: list[str] = []

    async def broken_send(to, subject, text, html):
        attempts.append(to)
        return "failed: webhook 502"

    monkeypatch.setattr(app_module.notify, "mode", lambda: "webhook")
    monkeypatch.setattr(app_module.notify, "send", broken_send)

    reading = paid_reading(app_module, birth_payload, minutes_quiet=11)
    for _ in range(app_module.REPORT_EMAIL_MAX_ATTEMPTS + 2):
        sweep(app_module)
    assert len(attempts) == app_module.REPORT_EMAIL_MAX_ATTEMPTS
    session = app_module.store.get(reading["id"])
    assert session["report_id"]                               # the report itself stands
    assert not session["report_emailed_at"]
    assert session["report_email_attempts"] == app_module.REPORT_EMAIL_MAX_ATTEMPTS
    assert session["email_status"].startswith("failed")


def test_a_reading_without_an_address_is_not_mailed(app_module, birth_payload, watch, mailer):
    reading = paid_reading(app_module, birth_payload, email="", minutes_quiet=11)
    result = sweep(app_module)
    assert result["written"] == 1 and result["emailed"] == 0
    assert app_module.store.get(reading["id"])["report_id"]
    assert mailer == []


# ---------------------------------------------------------------------------
# The clock
# ---------------------------------------------------------------------------

def test_the_sweeper_runs_on_its_own_clock(app_module, birth_payload, watch, mailer,
                                           monkeypatch):
    """The background task in the app's lifespan reaches an abandoned reading."""
    reading = paid_reading(app_module, birth_payload, minutes_quiet=11)
    monkeypatch.setattr(app_module, "REPORT_SWEEP_SECONDS", 1)
    with TestClient(app_module.app):
        deadline = time.time() + 6
        while time.time() < deadline and not app_module.store.get(reading["id"])["report_id"]:
            time.sleep(0.1)
    session = app_module.store.get(reading["id"])
    assert session["report_id"]
    assert [to for to, _ in mailer] == ["buyer@example.com"]


def test_health_shows_the_sweeper(app_module, client, birth_payload, watch):
    body = client.get("/health").json()
    sweeper = body["report_sweeper"]
    assert sweeper["idle_seconds"] == app_module.REPORT_IDLE_SECONDS
    assert sweeper["interval_seconds"] == app_module.REPORT_SWEEP_SECONDS
    assert sweeper["watched_since"] == watch
    sweep(app_module)
    assert client.get("/health").json()["report_sweeper"]["last_run"]
