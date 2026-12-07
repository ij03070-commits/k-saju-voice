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
}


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


def _row(row: Optional[sqlite3.Row]) -> Optional[dict[str, Any]]:
    if row is None:
        return None
    data = dict(row)
    for key in ("birth_json", "chart_json", "transcript_json", "report_json"):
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
) -> dict[str, Any]:
    session_id = new_id("ses")
    token = token or new_token()
    created = now()
    if ttl is None:
        ttl = timedelta(days=PAID_TOKEN_DAYS) if kind == "paid" else timedelta(hours=DEMO_TOKEN_HOURS)
    expires = created + ttl
    with _connect() as conn:
        conn.execute(
            """INSERT INTO sessions (id, token, kind, status, created_at, expires_at,
                                     order_id, amount_cents, currency, email)
               VALUES (?,?,?,?,?,?,?,?,?,?)""",
            (session_id, token, kind, "issued", iso(created), iso(expires),
             order_id, amount_cents, currency, email),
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
                report_id: Optional[str] = None) -> str:
    """Store the written report; an existing report_id is kept so its link survives
    a rewrite after a paid extension adds more of the reading."""
    report_id = report_id or new_id("rep")
    with _connect() as conn:
        conn.execute(
            "UPDATE sessions SET report_json=?, report_id=?, status='completed' WHERE id=?",
            (json.dumps(report, ensure_ascii=False), report_id, session_id),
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


def latest_session_for_email(email: str) -> Optional[dict[str, Any]]:
    """The buyer's most recently started paid reading, used when a ping carries no
    session handle. Only a payment actually made with this address can find one."""
    key = normalize_email(email)
    if not key:
        return None
    with _connect() as conn:
        row = conn.execute(
            "SELECT * FROM sessions WHERE kind='paid' AND lower(trim(email))=? "
            "AND status IN ('started','completed') ORDER BY COALESCE(started_at, created_at) DESC "
            "LIMIT 1", (key,)).fetchone()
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
