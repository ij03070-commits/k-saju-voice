"""Test bootstrap: a throwaway database, no real network calls by default."""

from __future__ import annotations

import os
import tempfile

# Must be set before importing the app (store reads DB_PATH at import time).
_TMP = tempfile.mkdtemp(prefix="ksaju-test-")
os.environ.setdefault("DB_PATH", os.path.join(_TMP, "saju.db"))
os.environ.setdefault("OPENAI_API_KEY", "")
os.environ["LEMONSQUEEZY_WEBHOOK_SECRET"] = "test-secret"
os.environ["GUMROAD_SELLER_ID"] = "seller_test"
os.environ["GUMROAD_PRODUCT_ID"] = "prod_test"
os.environ["GUMROAD_SIGNATURE_SECRET"] = ""
os.environ["GUMROAD_PING_SECRET"] = ""
os.environ["GUMROAD_CHECKOUT_URL"] = ""
os.environ["GUMROAD_ALLOW_TEST"] = "0"
os.environ["PAYMENT_PROVIDER"] = ""
os.environ["PUBLIC_BASE_URL"] = "https://example.test"
os.environ["EMAIL_BACKEND"] = "off"
os.environ["SMTP_HOST"] = ""
os.environ["EMAIL_WEBHOOK_URL"] = ""
os.environ["DEMO_SECONDS"] = "60"
os.environ["SESSION_SECONDS"] = "300"
os.environ["DEMO_DAILY_CAP"] = "20"
os.environ["DEMO_IP_DAILY_CAP"] = "2"
# The report sweeper has its own tests that call the pass directly; on a timer it
# would run underneath unrelated tests that share this database.
os.environ["REPORT_SWEEP_SECONDS"] = "0"

import pytest  # noqa: E402
from fastapi.testclient import TestClient  # noqa: E402


@pytest.fixture()
def app_module():
    import app as module
    import sqlite3
    module._LIMITS.clear()
    module.store.init_db()
    # The same-question table lives in the process, so one test's answer must not
    # be handed to the next one: each test starts with an empty table.
    module.chatcache.clear()
    # Demo usage is recorded per day in the database; each test starts empty.
    with sqlite3.connect(module.store.DB_PATH) as conn:
        conn.execute("DELETE FROM demo_hits")
        conn.execute("DELETE FROM events")
        conn.execute("DELETE FROM skipped_events")
    yield module
    module.chatcache.clear()
    with sqlite3.connect(module.store.DB_PATH) as conn:
        conn.execute("DELETE FROM demo_hits")
        conn.execute("DELETE FROM events")
        conn.execute("DELETE FROM skipped_events")


@pytest.fixture()
def client(app_module):
    with TestClient(app_module.app) as test_client:
        yield test_client


@pytest.fixture()
def birth_payload():
    return {
        "calendar": "solar",
        "year": 1990,
        "month": 5,
        "day": 5,
        "leap": False,
        "time_known": True,
        "hour": 14,
        "minute": 30,
        "gender": "female",
        "tz_offset": 9,
        "concern": "love",
        "name": "Mina",
    }
