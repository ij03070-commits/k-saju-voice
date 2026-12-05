"""Visit metering — how many people arrive, how far they get, and where they stop.

Two questions this answers, and nothing else: is anybody coming, and does the
money leak at the checkout? It counts anonymous steps (a page was served, a demo
started, a checkout button was pressed, a payment ping landed) per day.

What is never written down: no IP address, no hashed IP, no email, no name, no
user agent, no cookie or visitor id. A row in `events` is only "this step
happened N times on this day, on this route" — that is the whole record.

Failure is contained: every call is wrapped, and callers schedule it after the
response, so a broken counter can never change what a visitor gets.
"""

from __future__ import annotations

import logging
from datetime import timedelta
from typing import Any, Optional

import store

log = logging.getLogger("ksaju.analytics")

# Event names. Page views share one name and are told apart by their route.
VIEW = "view"                          # a page was served (path: the route)
CHART_PREVIEW = "chart_preview"        # the free chart was calculated
DEMO_START = "demo_start"              # a free 1-minute demo link was issued
DEMO_PLAY = "demo_play"                # the free room actually opened
PAID_START = "paid_start"              # a paid room actually opened
CHECKOUT_CLICK = "checkout_click"      # the Gumroad buy button was pressed
PAY_PING = "pay_ping"                   # a reading payment was confirmed
EXTEND_CHECKOUT_CLICK = "extend_checkout_click"   # the paid-continuation button
EXTEND_PING = "extend_ping"            # a continuation payment was confirmed

# The only names a browser may report through POST /api/track, and the route each
# one is filed under. A whitelist, so nothing a visitor sends can become a row.
TRACKABLE = {CHECKOUT_CLICK: "/"}

# Click-tracking has to be cheap to serve and impossible to inflate from one
# connection beyond the per-connection ceiling the endpoint applies.
TRACK_LIMIT_PER_HOUR = 30

# Substrings that mean "a machine, not a reader". Deliberately broad: an
# undercount from a stripped user agent is cheaper than counting crawlers and
# chat previews as visitors, and a human browser always sends one of the rest.
_BOT_MARKERS = (
    "bot", "crawl", "spider", "slurp", "scrap", "archiver", "preview", "fetch",
    "monitor", "uptime", "pingdom", "lighthouse", "headless", "phantom",
    "python", "curl", "wget", "httpie", "go-http-client", "java/", "okhttp",
    "axios", "node-fetch", "libwww", "guzzle", "powershell", "winhttp",
    "facebookexternalhit", "whatsapp", "telegram", "discord", "slack", "skype",
    "embedly", "pinterest", "reddit", "quora", "linkedin", "twitter", "xing",
    "ahrefs", "semrush", "mj12", "dotbot", "dataforseo", "zgrab", "masscan",
    "nmap", "nuclei", "censys", "netcraft", "expanse", "shodan",
    "google-inspectiontool", "googleother", "adsbot", "mediapartners",
    "yandex", "baidu", "sogou", "bytespider", "petal", "applebot", "bing",
    "gptbot", "claude", "anthropic", "perplexity", "ccbot", "cohere",
)


def is_bot(user_agent: str) -> bool:
    """True when this request is plausibly not a person reading the page."""
    ua = (user_agent or "").strip().lower()
    if not ua:
        # A browser always identifies itself; no user agent at all is a script.
        return True
    return any(marker in ua for marker in _BOT_MARKERS)


def note(user_agent: str, name: str, path: str = "") -> bool:
    """Count one step. Never raises: a lost count is the only possible outcome."""
    try:
        if is_bot(user_agent):
            return False
        store.record_event(name, path)
        return True
    except Exception as exc:  # noqa: BLE001 — metering must not break a page
        log.warning("Visit counter skipped %s %s: %s", name, path or "-", exc)
        return False


def _today() -> str:
    return store.now().strftime("%Y-%m-%d")


def _sum(rows: list[dict[str, Any]], name: str, path: Optional[str] = None) -> int:
    return sum(int(row["count"]) for row in rows
               if row["name"] == name and (path is None or row["path"] == path))


def funnel(rows: list[dict[str, Any]]) -> dict[str, int]:
    """The funnel in the order a visitor walks it."""
    return {
        "home_views": _sum(rows, VIEW, "/"),
        "room_views": _sum(rows, VIEW, "/start"),
        "chart_previews": _sum(rows, CHART_PREVIEW),
        "demo_starts": _sum(rows, DEMO_START),
        "demo_plays": _sum(rows, DEMO_PLAY),
        "paid_starts": _sum(rows, PAID_START),
        "checkout_clicks": _sum(rows, CHECKOUT_CLICK),
        "paid_pings": _sum(rows, PAY_PING),
        "extend_checkout_clicks": _sum(rows, EXTEND_CHECKOUT_CLICK),
        "extend_pings": _sum(rows, EXTEND_PING),
    }


def summary(days: int = 7) -> dict[str, Any]:
    """Today and the last `days` days, for /health. Totals only, never identities."""
    today = _today()
    since = (store.now() - timedelta(days=max(days, 1) - 1)).strftime("%Y-%m-%d")
    rows = store.event_rows(since)
    return {
        "anonymous": True,
        "stores": "day, event, route and count only — no IP, email, name, user agent or visitor id",
        "today": funnel([row for row in rows if row["day"] == today]),
        "last_days": {"days": days, **funnel(rows)},
    }


def details(days: int = 14) -> dict[str, Any]:
    """Day-by-day counters, for the token-guarded /stats endpoint."""
    days = max(1, min(days, 90))
    since = (store.now() - timedelta(days=days - 1)).strftime("%Y-%m-%d")
    rows = store.event_rows(since)
    by_day: dict[str, dict[str, int]] = {}
    for row in rows:
        # One row per (day, event, route), so the counter is the value itself.
        by_day.setdefault(row["day"], {})[f"{row['name']}|{row['path']}"] = int(row["count"])
    return {
        "since": since,
        "funnel": funnel(rows),
        "rows": rows,
        "by_day": by_day,
        "retention_days": 400,
    }
