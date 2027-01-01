"""SQLite persistence for consultation sessions, one-time tokens and reports."""

from __future__ import annotations

import json
import os
import secrets
import sqlite3
import time
import uuid
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any, Optional

KST = timezone(timedelta(hours=9))
BASE_DIR = Path(__file__).resolve().parent
DB_PATH = Path(os.getenv("DB_PATH") or (BASE_DIR / "data" / "saju.db"))

PAID_TOKEN_DAYS = int(os.getenv("PAID_TOKEN_DAYS", "14"))
DEMO_TOKEN_HOURS = int(os.getenv("DEMO_TOKEN_HOURS", "24"))

SCHEMA = """
CREATE TABLE IF NOT EXISTS sessions (
    id            TEXT PRIMARY KEY,
    token         TEXT UNIQUE NOT NULL,
    kind          TEXT NOT NULL DEFAULT 'paid',
    status        TEXT NOT NULL DEFAULT 'issued',
    created_at    TEXT NOT NULL,
    expires_at    TEXT NOT NULL,
    used_at       TEXT,
    order_id      TEXT UNIQUE,
    amount_cents  INTEGER,
    currency      TEXT,
    email         TEXT,
    name          TEXT,
    reader_id     TEXT,
    birth_json    TEXT,
    chart_json    TEXT,
    started_at    TEXT,
    ended_at      TEXT,
    duration_sec  INTEGER,
    transcript_json TEXT,
    report_json   TEXT,
    report_id     TEXT UNIQUE,
    email_status  TEXT,
    -- When the finished report was handed to the mailer. One write, one email:
    -- the sweeper and the finish request race for this stamp, and only the
    -- caller that sets it sends.
    report_emailed_at TEXT,
    report_email_attempts INTEGER NOT NULL DEFAULT 0,
    extensions    INTEGER NOT NULL DEFAULT 0
);
CREATE INDEX IF NOT EXISTS idx_sessions_token ON sessions(token);
CREATE INDEX IF NOT EXISTS idx_sessions_order ON sessions(order_id);
CREATE INDEX IF NOT EXISTS idx_sessions_report ON sessions(report_id);

-- Payment pings can arrive out of order (a refund may land before the sale it
-- reverses), so revocations are remembered on their own, not only as a session
-- status change.
CREATE TABLE IF NOT EXISTS revocations (
    order_id      TEXT PRIMARY KEY,
    reason        TEXT,
    created_at    TEXT NOT NULL
);

-- Every free demo handed out, so the daily cap and the per-network cap hold even
-- when the process restarts (an in-memory counter would forget on every deploy).
CREATE TABLE IF NOT EXISTS demo_hits (
    ip            TEXT NOT NULL,
    day           TEXT NOT NULL,
    created_at    TEXT NOT NULL
);
CREATE INDEX IF NOT EXISTS idx_demo_hits_day ON demo_hits(day);
CREATE INDEX IF NOT EXISTS idx_demo_hits_day_ip ON demo_hits(day, ip);

-- Paid five-minute continuations. One row per Gumroad sale, keyed on the sale id
-- so the same payment can never add two blocks of time: a granted row is spent by
-- exactly one claim (status granted -> used) and a refund revokes an unspent one.
CREATE TABLE IF NOT EXISTS extension_sales (
    sale_id       TEXT PRIMARY KEY,
    session_id    TEXT,
    email         TEXT,
    seconds       INTEGER NOT NULL,
    amount_cents  INTEGER,
    currency      TEXT,
    status        TEXT NOT NULL DEFAULT 'granted',   -- granted | used | revoked | unmatched
    granted_at    TEXT NOT NULL,
    used_at       TEXT
);
CREATE INDEX IF NOT EXISTS idx_extension_sales_session ON extension_sales(session_id, status);
CREATE INDEX IF NOT EXISTS idx_extension_sales_email ON extension_sales(email, status);

-- The $3.99 talisman, bought on its own: one custom 2027 부적 and a one-page
-- summary, with no reading at all. A row is keyed on the Gumroad sale id so a
-- repeated ping can never hand out a second charm, and it lives apart from
-- `sessions` on purpose — a talisman sale must never mint a reading link.
-- The token is the buyer's own door to /talisman-claim; it stays valid (there is
-- nothing to spend) until a refund revokes it.
CREATE TABLE IF NOT EXISTS talisman_orders (
    id            TEXT PRIMARY KEY,
    sale_id       TEXT UNIQUE,
    token         TEXT UNIQUE NOT NULL,
    email         TEXT,
    amount_cents  INTEGER,
    currency      TEXT,
    status        TEXT NOT NULL DEFAULT 'issued',   -- issued | claimed | revoked
    kind          TEXT NOT NULL DEFAULT 'single',   -- single | couple (two charms)
    talisman_type TEXT,                             -- love | wealth | success | protection
    created_at    TEXT NOT NULL,
    claimed_at    TEXT,
    birth_json    TEXT,
    chart_json    TEXT,
    partner_birth_json TEXT,
    partner_chart_json TEXT,
    compat_json   TEXT,
    wish          TEXT,
    email_status  TEXT
);
CREATE INDEX IF NOT EXISTS idx_talisman_orders_token ON talisman_orders(token);
CREATE INDEX IF NOT EXISTS idx_talisman_orders_email ON talisman_orders(email, status);

-- Visit metering: one counter per (day, event, path). Deliberately anonymous —
-- no address, no user agent, no visitor id, no email, nothing typed by anyone;
-- only how many times a step happened on a day. A new table, so every existing
-- table and flow is untouched.
CREATE TABLE IF NOT EXISTS events (
    day           TEXT NOT NULL,                 -- YYYY-MM-DD, KST
    name          TEXT NOT NULL,                 -- view | demo_start | paid_start | …
    path          TEXT NOT NULL DEFAULT '',      -- the route it happened on, or ''
    count         INTEGER NOT NULL DEFAULT 0,
    updated_at    TEXT NOT NULL,
    PRIMARY KEY (day, name, path)
);
CREATE INDEX IF NOT EXISTS idx_events_day ON events(day);

-- What the human counters left out: a crawler's page fetch (`bot`), or one of
-- our own verification probes (`test`). Same anonymous shape — day, event,
-- route and a count, nothing about who asked — filed apart so the funnel stays
-- readable while the machine traffic is still visible as a number.
CREATE TABLE IF NOT EXISTS skipped_events (
    day           TEXT NOT NULL,                 -- YYYY-MM-DD, KST
    kind          TEXT NOT NULL,                 -- bot | test
    name          TEXT NOT NULL,
    path          TEXT NOT NULL DEFAULT '',
    count         INTEGER NOT NULL DEFAULT 0,
    updated_at    TEXT NOT NULL,
    PRIMARY KEY (day, kind, name, path)
);
CREATE INDEX IF NOT EXISTS idx_skipped_events_day ON skipped_events(day);

-- A key/value shelf for facts about the deployment itself. `report_watch_since`
-- is the moment this version first booted: readings that began before it are
-- never written up or mailed by the sweeper, so an upgrade cannot post a pile of
-- old test readings to their addresses.
CREATE TABLE IF NOT EXISTS meta (
    key    TEXT PRIMARY KEY,
    value  TEXT NOT NULL
);
"""

# Columns added after the first release; init_db() adds whichever the deployed
# database is still missing, so a redeploy never needs the file to be dropped.
MIGRATIONS = {
    "reader_id": "ALTER TABLE sessions ADD COLUMN reader_id TEXT",
    "extensions": "ALTER TABLE sessions ADD COLUMN extensions INTEGER NOT NULL DEFAULT 0",
    # Minutes actually spoken in this reading, kept across re-entries: a buyer
    # who closes the tab and comes back keeps only what they have not used.
    "spent_sec": "ALTER TABLE sessions ADD COLUMN spent_sec INTEGER NOT NULL DEFAULT 0",
    "segment_base": "ALTER TABLE sessions ADD COLUMN segment_base INTEGER NOT NULL DEFAULT 0",
    "last_seen_at": "ALTER TABLE sessions ADD COLUMN last_seen_at TEXT",
    "report_emailed_at": "ALTER TABLE sessions ADD COLUMN report_emailed_at TEXT",
    "report_email_attempts":
        "ALTER TABLE sessions ADD COLUMN report_email_attempts INTEGER NOT NULL DEFAULT 0",
    # Owner-only test readings (`/admin/free-test`): real sessions the operator
    # mints for themselves, free and repeatable. They are kept out of the visit
    # and sales numbers and the report sweeper leaves them alone.
    "is_test": "ALTER TABLE sessions ADD COLUMN is_test INTEGER NOT NULL DEFAULT 0",
    # The long reading (see prompts.DEEP_NOTE) — the house reading since 2026-12-15:
    # every session is written long, and the column holds 0 only for the owner's
    # short comparison room (`/admin/free-test?...&deep=0`). Readings already open
    # when the switch shipped were moved onto it once, in init_db().
    "deep_mode": "ALTER TABLE sessions ADD COLUMN deep_mode INTEGER NOT NULL DEFAULT 0",
    # A two-person compatibility reading: the partner's birth details and the
    # partner's chart, kept beside the seeker's own so the room, the report and
    # the mail all read the same pair. Both stay NULL for a one-person reading.
    "partner_birth_json": "ALTER TABLE sessions ADD COLUMN partner_birth_json TEXT",
    "partner_chart_json": "ALTER TABLE sessions ADD COLUMN partner_chart_json TEXT",
    # The free chat preview's clock (2026-12-16): the moment the visitor's first
    # typed question reached the room. Until then the whole minute is theirs, and
    # once it is written nothing can restart it — a reload, a second tab or a
    # resent request all read this one stamp.
    "demo_started_at": "ALTER TABLE sessions ADD COLUMN demo_started_at TEXT",
    # Seconds of the free minute given back while the reader was writing its
    # answer: the visitor's 60 seconds are spent reading and typing, never
    # waiting on the model, so the wait is added back to the clock they see.
    "demo_bonus_sec": "ALTER TABLE sessions ADD COLUMN demo_bonus_sec REAL NOT NULL DEFAULT 0",
}

# The talisman table grew a purpose and a second person after it first shipped:
# the couple set (`kind='couple'`) is the same page with two charts, one shared
# wish and the compatibility read between them. Existing rows stay single.
TALISMAN_MIGRATIONS = {
    "kind": "ALTER TABLE talisman_orders ADD COLUMN kind TEXT NOT NULL DEFAULT 'single'",
    "talisman_type": "ALTER TABLE talisman_orders ADD COLUMN talisman_type TEXT",
    "partner_birth_json": "ALTER TABLE talisman_orders ADD COLUMN partner_birth_json TEXT",
    "partner_chart_json": "ALTER TABLE talisman_orders ADD COLUMN partner_chart_json TEXT",
    "compat_json": "ALTER TABLE talisman_orders ADD COLUMN compat_json TEXT",
}

# The sweeper's floor, written once by the first boot that has the sweeper.
REPORT_WATCH_KEY = "report_watch_since"

# The switch to the long reading as the house reading, written once by the first
# boot that carries it: the sessions already in the database were minted short,
# and a buyer's link is PAID_TOKEN_DAYS long, so they are moved onto it then.
DEEP_DEFAULT_KEY = "deep_default_since"


def now() -> datetime:
    return datetime.now(KST)


def iso(dt: datetime) -> str:
    return dt.astimezone(KST).isoformat(timespec="seconds")


def _connect() -> sqlite3.Connection:
    DB_PATH.parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(DB_PATH, timeout=15)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA journal_mode=WAL")
    conn.execute("PRAGMA busy_timeout=5000")
    return conn


def init_db() -> None:
    with _connect() as conn:
        conn.executescript(SCHEMA)
        # Older databases predate some columns: add them in place.
        columns = {row["name"] for row in conn.execute("PRAGMA table_info(sessions)")}
        for name, statement in MIGRATIONS.items():
            if name not in columns:
                conn.execute(statement)
        talisman_columns = {row["name"] for row in conn.execute("PRAGMA table_info(talisman_orders)")}
        for name, statement in TALISMAN_MIGRATIONS.items():
            if name not in talisman_columns:
                conn.execute(statement)
        # The readings already open when the long reading became the house reading
        # are moved onto it once: a link already in a buyer's hands runs for
        # PAID_TOKEN_DAYS, and the thin reading is the one this switch was made
        # against, so it should not outlive the deploy. Written once, so an owner's
        # `&deep=0` comparison row minted afterwards stays short.
        if conn.execute("SELECT 1 FROM meta WHERE key=?", (DEEP_DEFAULT_KEY,)).fetchone() is None:
            conn.execute("UPDATE sessions SET deep_mode=1")
            conn.execute("INSERT OR IGNORE INTO meta (key, value) VALUES (?,?)",
                         (DEEP_DEFAULT_KEY, iso(now())))


# --- facts about this deployment ------------------------------------------

def get_meta(key: str) -> Optional[str]:
    with _connect() as conn:
        row = conn.execute("SELECT value FROM meta WHERE key=?", (key,)).fetchone()
    return str(row["value"]) if row else None


def set_meta(key: str, value: str) -> str:
    with _connect() as conn:
        conn.execute("INSERT INTO meta (key, value) VALUES (?,?) "
                     "ON CONFLICT(key) DO UPDATE SET value=excluded.value", (key, value))
    return value


def set_meta_if_absent(key: str, value: str) -> str:
    """Write once, keep whatever is already there (a redeploy must not move it)."""
    with _connect() as conn:
        conn.execute("INSERT OR IGNORE INTO meta (key, value) VALUES (?,?)", (key, value))
    return get_meta(key) or value


def begin_report_watch(at: Optional[datetime] = None) -> str:
    """The moment this deployment started writing up readings that were left.

    Recorded on the first boot of the release that carries the sweeper and kept
    afterwards, so a redeploy neither forgets a reading it should finish nor
    picks up the old test readings that began before the feature existed.
    """
    return set_meta_if_absent(REPORT_WATCH_KEY, iso(at or now()))


def report_watch_since() -> Optional[str]:
    return get_meta(REPORT_WATCH_KEY)


def _row(row: Optional[sqlite3.Row]) -> Optional[dict[str, Any]]:
    if row is None:
        return None
    data = dict(row)
    for key in ("birth_json", "chart_json", "transcript_json", "report_json",
                "partner_birth_json", "partner_chart_json", "compat_json"):
        if data.get(key):
            try:
                data[key.replace("_json", "")] = json.loads(data[key])
            except (TypeError, ValueError):
                data[key.replace("_json", "")] = None
    return data


def new_token() -> str:
    return secrets.token_urlsafe(24)


def normalize_email(email: str) -> str:
    """One canonical form for comparing buyer addresses (stored verbatim otherwise)."""
    return " ".join((email or "").split()).strip().lower()


def new_id(prefix: str) -> str:
    return f"{prefix}_{uuid.uuid4().hex[:20]}"


def create_session(
    *,
    kind: str = "paid",
    email: str = "",
    order_id: Optional[str] = None,
    amount_cents: Optional[int] = None,
    currency: str = "",
    token: Optional[str] = None,
    ttl: Optional[timedelta] = None,
    is_test: bool = False,
    deep_mode: bool = True,
) -> dict[str, Any]:
    """Mint one reading.

    ``deep_mode`` is True unless a caller says otherwise: the long reading is what
    every room is sold with now (2026-12-15). The only caller that passes False is
    the owner's comparison link — `/admin/free-test?...&deep=0` — which mints the
    short room the reading had before that date, so the two can be read side by
    side on the same chart.
    """
    session_id = new_id("ses")
    token = token or new_token()
    created = now()
    if ttl is None:
        ttl = timedelta(days=PAID_TOKEN_DAYS) if kind == "paid" else timedelta(hours=DEMO_TOKEN_HOURS)
    expires = created + ttl
    with _connect() as conn:
        conn.execute(
            """INSERT INTO sessions (id, token, kind, status, created_at, expires_at,
                                     order_id, amount_cents, currency, email, is_test, deep_mode)
               VALUES (?,?,?,?,?,?,?,?,?,?,?,?)""",
            (session_id, token, kind, "issued", iso(created), iso(expires),
             order_id, amount_cents, currency, email, 1 if is_test else 0,
             1 if deep_mode else 0),
        )
    return get(session_id) or {}


def get(session_id: str) -> Optional[dict[str, Any]]:
    with _connect() as conn:
        return _row(conn.execute("SELECT * FROM sessions WHERE id=?", (session_id,)).fetchone())


def get_by_token(token: str) -> Optional[dict[str, Any]]:
    with _connect() as conn:
        return _row(conn.execute("SELECT * FROM sessions WHERE token=?", (token,)).fetchone())


def get_by_order(order_id: str) -> Optional[dict[str, Any]]:
    with _connect() as conn:
        return _row(conn.execute("SELECT * FROM sessions WHERE order_id=?", (order_id,)).fetchone())


def get_by_report(report_id: str) -> Optional[dict[str, Any]]:
    with _connect() as conn:
        return _row(conn.execute("SELECT * FROM sessions WHERE report_id=?", (report_id,)).fetchone())


def paid_sessions_for_email(email: str, limit: int = 10) -> list[dict[str, Any]]:
    """Paid sessions bought with this address, newest first.

    This is what `/retrieve` shows a buyer who lost the link: only rows created from
    a real payment record carry an `order_id`, so a guessed address shows nothing
    unless a payment was actually made with it.
    """
    key = normalize_email(email)
    if not key:
        return []
    with _connect() as conn:
        rows = conn.execute(
            "SELECT * FROM sessions WHERE kind='paid' AND order_id IS NOT NULL "
            "AND lower(trim(email))=? ORDER BY created_at DESC, rowid DESC LIMIT ?",
            (key, limit),
        ).fetchall()
    return [session for session in (_row(row) for row in rows) if session]


def is_expired(session: dict[str, Any], at: Optional[datetime] = None) -> bool:
    try:
        expires = datetime.fromisoformat(session["expires_at"])
    except (KeyError, TypeError, ValueError):
        return True
    return expires <= (at or now())


def claim_token(token: str) -> Optional[dict[str, Any]]:
    """Atomically move an issued token to 'started'. Returns the session or None."""
    stamp = iso(now())
    with _connect() as conn:
        cur = conn.execute(
            "UPDATE sessions SET status='started', used_at=?, started_at=?, last_seen_at=? "
            "WHERE token=? AND status='issued'",
            (stamp, stamp, stamp, token),
        )
        if cur.rowcount != 1:
            return None
    return get_by_token(token)


def release_token(session_id: str) -> None:
    """Undo a claim when the voice session could not be created (e.g. OpenAI down)."""
    with _connect() as conn:
        conn.execute(
            "UPDATE sessions SET status='issued', used_at=NULL, started_at=NULL WHERE id=? AND status='started'",
            (session_id,),
        )


def save_birth(session_id: str, birth: dict[str, Any], chart: dict[str, Any],
               name: str = "", email: str = "", reader_id: str = "") -> None:
    """Store the intake details.

    The address a paid session was bought with is the key `/retrieve` finds the
    purchase by, so an address typed at intake only fills an empty one — it never
    replaces the payer's address. `reader_id` remembers which of the ten AI
    readers gave the reading, so the report can name her.
    """
    with _connect() as conn:
        conn.execute(
            "UPDATE sessions SET birth_json=?, chart_json=?, name=COALESCE(NULLIF(?,''), name), "
            "email=CASE WHEN email IS NULL OR trim(email)='' THEN ? ELSE email END, "
            "reader_id=COALESCE(NULLIF(?,''), reader_id) WHERE id=?",
            (json.dumps(birth, ensure_ascii=False), json.dumps(chart, ensure_ascii=False),
             name, email, reader_id, session_id),
        )


def save_partner(session_id: str, birth: dict[str, Any], chart: dict[str, Any]) -> None:
    """Store the second person of a compatibility reading, beside the first.

    Kept apart from ``birth_json``/``chart_json`` on purpose: the seeker's chart is
    what every one-person path already reads, so a two-person session carries both
    without any of those paths having to know about the partner.
    """
    with _connect() as conn:
        conn.execute(
            "UPDATE sessions SET partner_birth_json=?, partner_chart_json=? WHERE id=?",
            (json.dumps(birth, ensure_ascii=False), json.dumps(chart, ensure_ascii=False), session_id),
        )


def save_turns(session_id: str, turns: list[dict[str, Any]]) -> None:
    """Keep what has been said so far without closing the reading.

    A typed reading has no live channel keeping its own copy: each turn is
    answered over HTTP, so the transcript is written back as it grows. The
    written report is then built from the same turns a spoken reading would
    have left behind.
    """
    stamp = iso(now())
    with _connect() as conn:
        conn.execute(
            "UPDATE sessions SET transcript_json=?, last_seen_at=? WHERE id=?",
            (json.dumps(turns, ensure_ascii=False), stamp, session_id),
        )


def finish_session(session_id: str, turns: list[dict[str, Any]], duration_sec: int,
                   segment_sec: Optional[int] = None) -> None:
    """Close a reading and keep everything said in it.

    `duration_sec` is the reading's total as far as the caller counts it (an
    extension report carries the previous block forward); `segment_sec` is what
    this tab actually spoke, added on top of the minutes spoken before a
    re-entry. The larger of the two is the reading's total, so neither a resumed
    visit nor an extension can make the report lose time.
    """
    stamp = iso(now())
    segment = max(0, int(segment_sec if segment_sec is not None else duration_sec))
    with _connect() as conn:
        row = conn.execute("SELECT segment_base, spent_sec FROM sessions WHERE id=?",
                           (session_id,)).fetchone()
        base = int((row["segment_base"] if row else 0) or 0)
        spent = max(int((row["spent_sec"] if row else 0) or 0), base + segment,
                    max(0, int(duration_sec)))
        conn.execute(
            "UPDATE sessions SET status='completed', ended_at=?, duration_sec=?, "
            "spent_sec=?, last_seen_at=?, transcript_json=? WHERE id=?",
            (stamp, int(spent), int(spent), stamp, json.dumps(turns, ensure_ascii=False), session_id),
        )


def start_demo_chat(session_id: str, at: Optional[datetime] = None) -> str:
    """Stamp the moment the free chat's minute began — the first typed question.

    ``COALESCE`` keeps the first stamp: the minute is started once, so a reload,
    a second tab or a resent question cannot buy another one. Returns the stamp
    that is now on the session.
    """
    stamp = iso(at or now())
    with _connect() as conn:
        conn.execute("UPDATE sessions SET demo_started_at=COALESCE(demo_started_at, ?) WHERE id=?",
                     (stamp, session_id))
        row = conn.execute("SELECT demo_started_at FROM sessions WHERE id=?", (session_id,)).fetchone()
    return str(row["demo_started_at"]) if row and row["demo_started_at"] else stamp


def add_demo_bonus(session_id: str, seconds: float) -> float:
    """Give back to the free minute the seconds the reader spent writing.

    Added, never set: every answer written inside the free room returns its own
    wait to the visitor's clock, and the sum is capped by the caller. Returns
    the new total for the session.
    """
    try:
        bonus = max(0.0, float(seconds))
    except (TypeError, ValueError):
        bonus = 0.0
    if not bonus:
        return 0.0
    with _connect() as conn:
        conn.execute("UPDATE sessions SET demo_bonus_sec = COALESCE(demo_bonus_sec, 0) + ? WHERE id=?",
                     (bonus, session_id))
        row = conn.execute("SELECT demo_bonus_sec FROM sessions WHERE id=?", (session_id,)).fetchone()
    return float(row["demo_bonus_sec"] or 0) if row else 0.0


def begin_segment(session_id: str) -> None:
    """Open a fresh stretch of time for a reading.

    Called when a paid reading is (re)entered and when a bought extension starts:
    the minutes already spoken become the base the room's own clock is added to.
    """
    stamp = iso(now())
    with _connect() as conn:
        conn.execute(
            "UPDATE sessions SET segment_base=COALESCE(spent_sec,0), last_seen_at=?, "
            "started_at=COALESCE(started_at, ?) WHERE id=?",
            (stamp, stamp, session_id),
        )


def record_spent(session_id: str, segment_sec: int, cap: int = 7200) -> int:
    """Remember how much of the open stretch has been spoken (the room's beat).

    The room reports its own elapsed seconds, so a beat that arrives twice, late
    or out of order can never add time: the total is the segment base plus that
    one number, held under the cap. Returns the session's new spent seconds.
    """
    stamp = iso(now())
    used = max(0, min(int(segment_sec), int(cap)))
    with _connect() as conn:
        row = conn.execute("SELECT segment_base, spent_sec FROM sessions WHERE id=?",
                           (session_id,)).fetchone()
        if not row:
            return 0
        base = int(row["segment_base"] or 0)
        total = max(int(row["spent_sec"] or 0), min(base + used, int(cap)))
        conn.execute("UPDATE sessions SET spent_sec=?, last_seen_at=? WHERE id=?",
                     (total, stamp, session_id))
    return total


def save_report(session_id: str, report: dict[str, Any],
                report_id: Optional[str] = None, ended_at: Optional[str] = None) -> str:
    """Store the written report; an existing report_id is kept so its link survives
    a rewrite after a paid extension adds more of the reading.

    `ended_at` is for a reading that was written up after the buyer left: the
    report is dated from the last moment the room was heard from, not from when
    the sweeper got to it.
    """
    report_id = report_id or new_id("rep")
    with _connect() as conn:
        conn.execute(
            "UPDATE sessions SET report_json=?, report_id=?, status='completed', "
            "ended_at=COALESCE(ended_at, ?) WHERE id=?",
            (json.dumps(report, ensure_ascii=False), report_id, ended_at, session_id),
        )
    return report_id


def revoke_order(order_id: str) -> bool:
    """Refund/cancel: an unused link from that order can no longer start a reading."""
    with _connect() as conn:
        cur = conn.execute(
            "UPDATE sessions SET status='revoked' WHERE order_id=? AND status='issued'",
            (order_id,),
        )
        return cur.rowcount > 0


def remember_revocation(order_id: str, reason: str = "") -> None:
    """Record a refund/dispute so a sale ping that arrives later mints nothing."""
    if not order_id:
        return
    with _connect() as conn:
        conn.execute(
            "INSERT OR IGNORE INTO revocations (order_id, reason, created_at) VALUES (?,?,?)",
            (order_id, reason[:80], iso(now())),
        )


def is_revoked(order_id: str) -> bool:
    if not order_id:
        return False
    with _connect() as conn:
        row = conn.execute("SELECT 1 FROM revocations WHERE order_id=?", (order_id,)).fetchone()
    return row is not None


def set_email_status(session_id: str, status: str) -> None:
    with _connect() as conn:
        conn.execute("UPDATE sessions SET email_status=? WHERE id=?", (status, session_id))


def claim_report_email(session_id: str) -> bool:
    """Take the one chance to email this report.

    The stamp is written in the same statement that checks it is empty, so of the
    finish request and the sweeper only one caller gets True and only that one
    sends. A repeated finish, a restart between writing and sending, or two
    sweeps in a row cannot produce a second mail for the same reading.
    """
    with _connect() as conn:
        cur = conn.execute(
            "UPDATE sessions SET report_emailed_at=? WHERE id=? "
            "AND (report_emailed_at IS NULL OR trim(report_emailed_at)='')",
            (iso(now()), session_id),
        )
        return cur.rowcount == 1


def mark_report_emailed(session_id: str, status: str) -> None:
    """The mail left the building: keep the stamp, record what the mailer said."""
    with _connect() as conn:
        conn.execute("UPDATE sessions SET report_emailed_at=?, email_status=? WHERE id=?",
                     (iso(now()), status[:200], session_id))


def release_report_email(session_id: str, status: str) -> int:
    """A failed attempt frees the stamp so a later sweep can try again.

    The attempt is counted anyway, which is what caps the retries: a webhook
    that keeps failing must not loop on the same address forever. Returns the
    number of attempts made so far.
    """
    with _connect() as conn:
        conn.execute(
            "UPDATE sessions SET report_emailed_at=NULL, email_status=?, "
            "report_email_attempts=COALESCE(report_email_attempts,0)+1 WHERE id=?",
            (status[:200], session_id),
        )
        row = conn.execute("SELECT report_email_attempts FROM sessions WHERE id=?",
                           (session_id,)).fetchone()
    return int((row["report_email_attempts"] if row else 0) or 0)


def grant_extension(sale_id: str, session_id: Optional[str], email: str, seconds: int,
                    amount_cents: Optional[int] = None, currency: str = "") -> str:
    """Record one paid extension. Returns 'granted', 'duplicate' or 'unmatched'.

    The sale id is the primary key: a repeated ping (Gumroad delivers at least
    once) inserts nothing and reports 'duplicate'.
    """
    if not sale_id:
        return "unmatched"
    status = "granted" if session_id else "unmatched"
    with _connect() as conn:
        cur = conn.execute(
            "INSERT OR IGNORE INTO extension_sales (sale_id, session_id, email, seconds, "
            "amount_cents, currency, status, granted_at) VALUES (?,?,?,?,?,?,?,?)",
            (sale_id, session_id, normalize_email(email)[:120], int(seconds), amount_cents,
             (currency or "")[:8], status, iso(now())),
        )
        if cur.rowcount == 1:
            return status
        # A sale whose session could not be found when the ping arrived may be
        # attached later (the buyer asks for help and a person links it).
        if session_id:
            conn.execute(
                "UPDATE extension_sales SET session_id=?, status='granted' "
                "WHERE sale_id=? AND session_id IS NULL AND status='unmatched'",
                (session_id, sale_id),
            )
        return "duplicate"


def get_extension_sale(sale_id: str) -> Optional[dict[str, Any]]:
    with _connect() as conn:
        row = conn.execute("SELECT * FROM extension_sales WHERE sale_id=?", (sale_id,)).fetchone()
    return dict(row) if row else None


def extension_counts(session_id: str) -> tuple[int, int]:
    """(extensions granted and not yet used, extensions already used)."""
    with _connect() as conn:
        pending = conn.execute(
            "SELECT COUNT(*) AS n FROM extension_sales WHERE session_id=? AND status='granted'",
            (session_id,)).fetchone()
        used = conn.execute(
            "SELECT COUNT(*) AS n FROM extension_sales WHERE session_id=? AND status='used'",
            (session_id,)).fetchone()
    return int(pending["n"]) if pending else 0, int(used["n"]) if used else 0


def claim_extension(session_id: str) -> Optional[dict[str, Any]]:
    """Spend one granted extension atomically. None when nothing is waiting."""
    stamp = iso(now())
    with _connect() as conn:
        row = conn.execute(
            "SELECT * FROM extension_sales WHERE session_id=? AND status='granted' "
            "ORDER BY granted_at LIMIT 1", (session_id,)).fetchone()
        if not row:
            return None
        cur = conn.execute(
            "UPDATE extension_sales SET status='used', used_at=? WHERE sale_id=? AND status='granted'",
            (stamp, row["sale_id"]),
        )
        if cur.rowcount != 1:
            return None
        conn.execute("UPDATE sessions SET extensions=COALESCE(extensions,0)+1 WHERE id=?",
                     (session_id,))
    return dict(row)


def revoke_extension(sale_id: str) -> bool:
    """A refunded extension: an unspent one is withdrawn; a spent one cannot be."""
    with _connect() as conn:
        cur = conn.execute(
            "UPDATE extension_sales SET status='revoked' WHERE sale_id=? AND status='granted'",
            (sale_id,),
        )
        return cur.rowcount > 0


# ---------------------------------------------------------------------------
# The talisman, bought on its own
# ---------------------------------------------------------------------------

def create_talisman_order(*, sale_id: str, email: str = "",
                          amount_cents: Optional[int] = None,
                          currency: str = "", token: Optional[str] = None,
                          kind: str = "single",
                          talisman_type: Optional[str] = None) -> dict[str, Any]:
    order_id = new_id("tal")
    token = token or new_token()
    created = now()
    with _connect() as conn:
        conn.execute(
            """INSERT INTO talisman_orders (id, sale_id, token, email, amount_cents, currency,
                                             status, kind, talisman_type, created_at)
               VALUES (?,?,?,?,?,?,?,?,?,?)""",
            (order_id, sale_id, token, email, amount_cents, currency, "issued",
             "couple" if kind == "couple" else "single", talisman_type, iso(created)),
        )
    return get_talisman_order(order_id) or {}


def get_talisman_order(order_id: str) -> Optional[dict[str, Any]]:
    with _connect() as conn:
        return _row(conn.execute("SELECT * FROM talisman_orders WHERE id=?", (order_id,)).fetchone())


def get_talisman_by_order(sale_id: str) -> Optional[dict[str, Any]]:
    if not sale_id:
        return None
    with _connect() as conn:
        return _row(conn.execute("SELECT * FROM talisman_orders WHERE sale_id=?", (sale_id,)).fetchone())


def get_talisman_by_token(token: str) -> Optional[dict[str, Any]]:
    if not token:
        return None
    with _connect() as conn:
        return _row(conn.execute("SELECT * FROM talisman_orders WHERE token=?", (token,)).fetchone())


def talisman_orders_for_email(email: str, limit: int = 10) -> list[dict[str, Any]]:
    """Talisman purchases made with this address, newest first (for /retrieve)."""
    key = normalize_email(email)
    if not key:
        return []
    with _connect() as conn:
        rows = conn.execute(
            "SELECT * FROM talisman_orders WHERE sale_id IS NOT NULL "
            "AND lower(trim(email))=? ORDER BY created_at DESC, rowid DESC LIMIT ?",
            (key, limit),
        ).fetchall()
    return [order for order in (_row(row) for row in rows) if order]


def claim_talisman(token: str, birth: dict[str, Any], chart: dict[str, Any],
                   wish: str = "", talisman_type: str = "") -> Optional[dict[str, Any]]:
    """Remember the birth details and the chart the charm was cut from.

    Re-claiming is allowed and simply replaces them: the buyer may come back and
    correct a birth time, and the same chart always draws the same talisman.
    """
    stamp = iso(now())
    with _connect() as conn:
        cur = conn.execute(
            "UPDATE talisman_orders SET status='claimed', claimed_at=?, birth_json=?, "
            "chart_json=?, wish=?, talisman_type=? WHERE token=? AND status IN ('issued','claimed')",
            (stamp, json.dumps(birth, ensure_ascii=False), json.dumps(chart, ensure_ascii=False),
             (wish or "")[:400], (talisman_type or "")[:24], token),
        )
        if cur.rowcount != 1:
            return None
    return get_talisman_by_token(token)


def claim_couple_talisman(token: str, birth: dict[str, Any], chart: dict[str, Any],
                          partner_birth: dict[str, Any], partner_chart: dict[str, Any],
                          compat: dict[str, Any], wish: str = "",
                          talisman_type: str = "") -> Optional[dict[str, Any]]:
    """The couple page, claimed: both charts, the read between them, one wish.

    Re-claiming replaces all of it, so either birth time can be corrected and the
    same pair always draws the same two charms.
    """
    stamp = iso(now())
    with _connect() as conn:
        cur = conn.execute(
            "UPDATE talisman_orders SET status='claimed', claimed_at=?, birth_json=?, chart_json=?, "
            "partner_birth_json=?, partner_chart_json=?, compat_json=?, wish=?, talisman_type=? "
            "WHERE token=? AND status IN ('issued','claimed')",
            (stamp, json.dumps(birth, ensure_ascii=False), json.dumps(chart, ensure_ascii=False),
             json.dumps(partner_birth, ensure_ascii=False),
             json.dumps(partner_chart, ensure_ascii=False),
             json.dumps(compat, ensure_ascii=False),
             (wish or "")[:400], (talisman_type or "")[:24], token),
        )
        if cur.rowcount != 1:
            return None
    return get_talisman_by_token(token)


def set_talisman_email_status(order_id: str, status: str) -> None:
    with _connect() as conn:
        conn.execute("UPDATE talisman_orders SET email_status=? WHERE id=?", (status[:160], order_id))


def revoke_talisman(sale_id: str) -> bool:
    """A refund takes the claim page away; an unopened charm is simply closed."""
    with _connect() as conn:
        cur = conn.execute(
            "UPDATE talisman_orders SET status='revoked' WHERE sale_id=? AND status!='revoked'",
            (sale_id,),
        )
        return cur.rowcount == 1


def withdraw_talisman(sale_id: str) -> bool:
    """Take back a talisman page that was opened by mistake for another purchase.

    The $4.99 reading bundle has carried "Talisman" in its Gumroad name since
    2026-12-31, and the old name check filed those sales as a single charm. A
    reading is not a talisman and was not paid for as one: the page is closed
    (status ``withdrawn``, its record kept) so the buyer is offered the reading
    they bought and nothing else.
    """
    with _connect() as conn:
        cur = conn.execute(
            "UPDATE talisman_orders SET status='withdrawn' "
            "WHERE sale_id=? AND status IN ('issued','claimed')",
            (sale_id,),
        )
        return cur.rowcount == 1


def talisman_revoked(sale_id: str) -> bool:
    order = get_talisman_by_order(sale_id)
    return bool(order and order.get("status") == "revoked")


def _watch_floor(*, watch_since: Optional[str], max_age_hours: float) -> Optional[str]:
    """The oldest session a sweep may touch: later of the deployment's first boot
    and the age limit, as an ISO stamp that sorts the same way it reads."""
    floors = [stamp for stamp in (watch_since, iso(now() - timedelta(hours=max_age_hours))) if stamp]
    return max(floors) if floors else None


def abandoned_paid_sessions(*, idle_seconds: int = 600, watch_since: Optional[str] = None,
                            max_age_hours: float = 24.0, limit: int = 20) -> list[dict[str, Any]]:
    """Paid readings that started, never got a report, and have gone quiet.

    A reading is quiet when nothing has been heard from it (`last_seen_at`, the
    room's beat) for the idle window. A reading still within the window is left
    alone on purpose: its buyer is probably coming back through the home page's
    "Resume my reading" and should not find their five minutes spent.

    `watch_since` is the release's first boot; nothing that began before it is
    returned, so deploying the sweeper does not write up the old test sessions.
    """
    floor = _watch_floor(watch_since=watch_since, max_age_hours=max_age_hours)
    if not floor:
        return []
    idle_before = iso(now() - timedelta(seconds=idle_seconds))
    with _connect() as conn:
        rows = conn.execute(
            "SELECT * FROM sessions "
            "WHERE kind='paid' AND status='started' "
            "AND COALESCE(is_test,0)=0 "
            "AND (report_id IS NULL OR trim(report_id)='') "
            "AND chart_json IS NOT NULL AND trim(chart_json) != '' "
            "AND COALESCE(last_seen_at, started_at, created_at) <= ? "
            "AND COALESCE(started_at, created_at) >= ? "
            "ORDER BY COALESCE(last_seen_at, started_at, created_at) ASC LIMIT ?",
            (idle_before, floor, max(1, int(limit))),
        ).fetchall()
    return [_row(row) for row in rows if row]


def sessions_waiting_for_report_email(*, watch_since: Optional[str] = None,
                                      max_age_hours: float = 24.0,
                                      max_attempts: int = 3,
                                      limit: int = 20) -> list[dict[str, Any]]:
    """Reports that are written but never left as mail.

    Covers a finish whose send failed and a deploy in the second between saving
    the report and sending it. Rows that have used up their retries stay out.
    """
    floor = _watch_floor(watch_since=watch_since, max_age_hours=max_age_hours)
    if not floor:
        return []
    with _connect() as conn:
        rows = conn.execute(
            "SELECT * FROM sessions "
            "WHERE kind='paid' AND status='completed' "
            "AND COALESCE(is_test,0)=0 "
            "AND report_id IS NOT NULL AND trim(report_id) != '' "
            "AND report_json IS NOT NULL AND trim(report_json) != '' "
            "AND (report_emailed_at IS NULL OR trim(report_emailed_at)='') "
            "AND COALESCE(report_email_attempts,0) < ? "
            "AND COALESCE(ended_at, started_at, created_at) >= ? "
            "ORDER BY COALESCE(ended_at, started_at, created_at) ASC LIMIT ?",
            (max(0, int(max_attempts)), floor, max(1, int(limit))),
        ).fetchall()
    return [_row(row) for row in rows if row]


def latest_session_for_email(email: str) -> Optional[dict[str, Any]]:
    """The buyer's most recently started paid reading, used when a ping carries no
    session handle. Only a payment actually made with this address can find one."""
    key = normalize_email(email)
    if not key:
        return None
    with _connect() as conn:
        row = conn.execute(
            "SELECT * FROM sessions WHERE kind='paid' AND lower(trim(email))=? "
            "AND status IN ('started','completed') ORDER BY COALESCE(started_at, created_at) DESC, "
            "rowid DESC LIMIT 1", (key,)).fetchone()
    return _row(row)


def count_today(kind: str) -> int:
    prefix = now().strftime("%Y-%m-%d")
    with _connect() as conn:
        row = conn.execute(
            "SELECT COUNT(*) AS n FROM sessions WHERE kind=? AND created_at LIKE ?",
            (kind, prefix + "%"),
        ).fetchone()
    return int(row["n"]) if row else 0


def demo_hits_today(ip: str) -> tuple[int, int]:
    """(demos handed out today in total, demos handed out today to this IP)."""
    day = now().strftime("%Y-%m-%d")
    with _connect() as conn:
        total = conn.execute("SELECT COUNT(*) AS n FROM demo_hits WHERE day=?", (day,)).fetchone()
        mine = conn.execute("SELECT COUNT(*) AS n FROM demo_hits WHERE day=? AND ip=?",
                            (day, ip)).fetchone()
    return int(total["n"]) if total else 0, int(mine["n"]) if mine else 0


def record_demo_hit(ip: str, keep_days: int = 3) -> None:
    """Remember one free demo for the caps; older days are pruned as we go."""
    stamp = now()
    with _connect() as conn:
        conn.execute("INSERT INTO demo_hits (ip, day, created_at) VALUES (?,?,?)",
                     (ip[:80], stamp.strftime("%Y-%m-%d"), iso(stamp)))
        if keep_days > 0:
            cutoff = (stamp - timedelta(days=keep_days)).strftime("%Y-%m-%d")
            conn.execute("DELETE FROM demo_hits WHERE day < ?", (cutoff,))


def record_event(name: str, path: str = "", day: Optional[str] = None) -> None:
    """Count one anonymous step for the day.

    Only the event name, the route and a per-day counter are written. Nothing
    that identifies a visitor reaches this table, and the caller treats a failure
    here as a lost count, never as a failed request.
    """
    key = " ".join((name or "").split())[:40]
    if not key:
        return
    stamp = now()
    with _connect() as conn:
        conn.execute(
            "INSERT INTO events (day, name, path, count, updated_at) VALUES (?,?,?,1,?) "
            "ON CONFLICT(day, name, path) DO UPDATE SET count=count+1, "
            "updated_at=excluded.updated_at",
            (day or stamp.strftime("%Y-%m-%d"), key, (path or "")[:60], iso(stamp)),
        )


def record_skipped_event(kind: str, name: str, path: str = "",
                         day: Optional[str] = None) -> None:
    """Count one step the human funnel left out, filed by why (`bot` / `test`).

    Same anonymity as `events`: only the day, the kind, the event name, the
    route and a count are written. Never raises for a bad value.
    """
    k = " ".join((kind or "").split())[:12]
    key = " ".join((name or "").split())[:40]
    if not k or not key:
        return
    stamp = now()
    with _connect() as conn:
        conn.execute(
            "INSERT INTO skipped_events (day, kind, name, path, count, updated_at) "
            "VALUES (?,?,?,?,1,?) "
            "ON CONFLICT(day, kind, name, path) DO UPDATE SET count=count+1, "
            "updated_at=excluded.updated_at",
            (day or stamp.strftime("%Y-%m-%d"), k, key, (path or "")[:60], iso(stamp)),
        )


def skipped_event_rows(since: str) -> list[dict[str, Any]]:
    """Every skipped counter from `since` (a YYYY-MM-DD day) on, oldest first."""
    with _connect() as conn:
        rows = conn.execute(
            "SELECT day, kind, name, path, count FROM skipped_events WHERE day>=? "
            "ORDER BY day, kind, name, path",
            (since,),
        ).fetchall()
    return [dict(r) for r in rows]


def event_counts(day: Optional[str] = None) -> dict[str, int]:
    """Today's totals by event name (all routes summed)."""
    day = day or now().strftime("%Y-%m-%d")
    with _connect() as conn:
        rows = conn.execute(
            "SELECT name, SUM(count) AS n FROM events WHERE day=? GROUP BY name", (day,)
        ).fetchall()
    return {str(r["name"]): int(r["n"]) for r in rows}


def event_rows(since: str) -> list[dict[str, Any]]:
    """Every counter from `since` (a YYYY-MM-DD day) on, oldest first."""
    with _connect() as conn:
        rows = conn.execute(
            "SELECT day, name, path, count FROM events WHERE day>=? ORDER BY day, name, path",
            (since,),
        ).fetchall()
    return [dict(r) for r in rows]


def prune_events(keep_days: int = 400) -> int:
    """Drop counters older than the retention window; returns rows deleted."""
    if keep_days <= 0:
        return 0
    cutoff = (now() - timedelta(days=keep_days)).strftime("%Y-%m-%d")
    with _connect() as conn:
        cur = conn.execute("DELETE FROM events WHERE day < ?", (cutoff,))
        conn.execute("DELETE FROM skipped_events WHERE day < ?", (cutoff,))
        return cur.rowcount


def stats() -> dict[str, int]:
    with _connect() as conn:
        rows = conn.execute(
            "SELECT status, COUNT(*) AS n FROM sessions GROUP BY status"
        ).fetchall()
    out = {str(r["status"]): int(r["n"]) for r in rows}
    out["total"] = sum(out.values())
    return out


def recent(limit: int = 5) -> list[dict[str, Any]]:
    with _connect() as conn:
        rows = conn.execute(
            "SELECT id, kind, status, created_at, email, report_id FROM sessions "
            "ORDER BY created_at DESC LIMIT ?", (limit,)
        ).fetchall()
    return [dict(r) for r in rows]
