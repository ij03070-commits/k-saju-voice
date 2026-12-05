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
    email_status  TEXT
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
"""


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
        # Older databases predate the ten-reader lineup: add the column in place.
        columns = {row["name"] for row in conn.execute("PRAGMA table_info(sessions)")}
        if "reader_id" not in columns:
            conn.execute("ALTER TABLE sessions ADD COLUMN reader_id TEXT")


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
            "UPDATE sessions SET status='started', used_at=?, started_at=? "
            "WHERE token=? AND status='issued'",
            (stamp, stamp, token),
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


def finish_session(session_id: str, turns: list[dict[str, Any]], duration_sec: int) -> None:
    stamp = iso(now())
    with _connect() as conn:
        conn.execute(
            "UPDATE sessions SET status='completed', ended_at=?, duration_sec=?, transcript_json=? "
            "WHERE id=?",
            (stamp, int(duration_sec), json.dumps(turns, ensure_ascii=False), session_id),
        )


def save_report(session_id: str, report: dict[str, Any]) -> str:
    report_id = new_id("rep")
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
