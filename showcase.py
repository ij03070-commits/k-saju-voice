"""The sample reading a visitor can inspect before paying.

One chart, built by the same engine as a paid reading: 18 May 1992, London, no
birth hour given (three pillars, never guessed). It is the hard case a stranger
actually has — a birth date outside Korea and no idea of the hour — and the
engine still reads it.

Nothing here is invented for show: the pillars, the element balance and the
twelve 2027 month windows, with the solar-term dates the engine places, all
come from ``saju``. Only the short English sentences are written for this
sample, each one anchored to the relation the engine actually calculated for
that month (a six-combination, a clash, a missing element supplied).
"""

from __future__ import annotations

from typing import Any, Optional

import saju
import talisman

WISH_ORDER = talisman.WISH_TYPE_ORDER

ELEMENT_HANJA = {"Wood": "木", "Fire": "火", "Earth": "土", "Metal": "金", "Water": "水"}
_ELEMENT_ORDER = ("Wood", "Fire", "Earth", "Metal", "Water")
_MONTH_ABBR = ("Jan", "Feb", "Mar", "Apr", "May", "Jun",
               "Jul", "Aug", "Sep", "Oct", "Nov", "Dec")

# One sentence per 2027 month of the sample chart, written to the relation the
# engine found for that month (see ``saju.sewoon_months`` and ``_month_favour``).
# Never a promise and never a threat: a month that presses is named together
# with what carries the person through it.
SAMPLE_MONTH_LINES = {
    "Tiger": "A Fire trine opens between this month and your 午 day branch, completed only "
             "by a Dog month. Say yes to the room you have been circling.",
    "Rabbit": "No meeting with your day branch, and the Wood your chart already carries is "
              "piled higher. Travel light and take on less.",
    "Dragon": "Earth arrives to supply the element your chart is missing, with a little extra "
              "Wood on top. Good for putting down roots, not for rushing.",
    "Snake": "A quiet month that heaps Wood again. Keep decisions small and let other people "
             "chase.",
    "Horse": "Your 午 day branch meets itself: the same branch again and a 午午 punishment. "
             "The same argument returns in a new costume, so name the knot once and do not "
             "sign in a hurry.",
    "Goat": "A six-combination with your day branch, and the Earth your chart is missing. "
            "Bonds and offers land warm this month.",
    "Monkey": "Earth is supplied again with no clash on your day branch. A steady month for "
              "quiet building.",
    "Rooster": "Another Earth-supplying month. Good for finishing what the summer started.",
    "Dog": "The Dog month completes the Fire trine that waited on 戌 since February, and brings "
           "Earth. The one to use.",
    "Pig": "A plain month: no meeting with your day branch. Quiet, and yours to spend as you "
           "like.",
    "Rat": "子 clashes your 午 day branch. The loudest month of the year: pace, do not push, "
           "and keep your receipts.",
    "Ox": "A small harm on your day branch, softened by the Earth it brings. Tidy up before "
          "the next year starts.",
}

TONE_TAG = {"open": "Opens", "steady": "Steady", "pace": "Pace"}


def _long_date(iso: str) -> str:
    try:
        year, month, day = (int(part) for part in iso.split("-"))
    except (ValueError, AttributeError):
        return iso
    return f"{day} {_MONTH_ABBR[month - 1]} {year}"


def _short_date(iso: str) -> str:
    try:
        year, month, day = (int(part) for part in iso.split("-"))
    except (ValueError, AttributeError):
        return iso
    return f"{day} {_MONTH_ABBR[month - 1]}"


def _window(starts: str, ends: str) -> str:
    """'4 Feb to 6 Mar 2027' (or '7 Dec 2027 to 6 Jan 2028' across a year)."""
    first, second = _long_date(starts), _long_date(ends)
    if first[-4:] == second[-4:]:
        return f"{_short_date(starts)} to {second}"
    return f"{first} to {second}"


def _tone(month: dict[str, Any]) -> str:
    score = saju._month_favour(month)
    if score >= 1:
        return "open"
    if score <= -1:
        return "pace"
    return "steady"


def _month_entry(month: dict[str, Any]) -> dict[str, Any]:
    tone = _tone(month)
    animal = month.get("animal") or ""
    return {
        "animal": animal,
        "hanja": month.get("hanja") or "",
        "korean": month.get("korean") or "",
        "roman": month.get("roman") or "",
        "jeol": month.get("jeol") or "",
        "jeol_english": month.get("jeol_english") or "",
        "starts": month.get("starts") or "",
        "ends": month.get("ends") or "",
        "span": _window(month.get("starts") or "", month.get("ends") or ""),
        "tone": tone,
        "tag": TONE_TAG[tone],
        "line": SAMPLE_MONTH_LINES.get(animal, ""),
        "relations": list(month.get("day_relations") or []),
    }


def sample_showcase(year: int = 2027) -> Optional[dict[str, Any]]:
    """Everything the landing page's "See what $4.99 gets you" shows, or None."""
    chart = talisman.sample_chart()
    if not chart:
        return None
    master = chart.get("day_master") or {}
    plain_day = (chart.get("plain") or {}).get("day") or {}
    pillars = chart.get("pillars") or {}

    def pillar(key: str, role: str) -> dict[str, Any]:
        item = pillars.get(key) or {}
        if not item:
            return {"role": role, "hanja": "", "roman": "not given", "element": "", "dm": False}
        return {
            "role": role,
            "hanja": item.get("hanja") or "",
            "roman": item.get("roman") or "",
            "element": item.get("element") or "",
            "dm": key == "day",
        }

    percent = chart.get("element_percent") or {}
    counts = chart.get("elements") or {}
    elements = [
        {"name": name, "hanja": ELEMENT_HANJA[name], "count": counts.get(name, 0),
         "percent": round(float(percent.get(name, 0.0)), 1)}
        for name in _ELEMENT_ORDER
    ]

    months = [_month_entry(m) for m in saju.sewoon_months(year, chart)]
    by_animal = {m["animal"]: m for m in months}
    notes = saju.pattern_notes(chart, year) or {}
    opening = by_animal.get((notes.get("opening") or {}).get("animal") or "")
    pacing = by_animal.get((notes.get("pacing") or {}).get("animal") or "")

    wishes = []
    for key in WISH_ORDER:
        purpose = talisman.WISH_TYPES[key]
        wishes.append({
            "key": key,
            "wish_hanja": purpose["hanja"],
            "wish_title": purpose["title"],
            "wish_intent": purpose["intent"],
            "art": talisman.WISH_ART.get(key, ""),
        })

    birth = talisman.SAMPLE_BIRTH
    missing = chart.get("missing_elements") or []
    return {
        "label": "Sample reading · 1992-05-18 London · Wood Day Master",
        "short_label": "Sample · 1992-05-18 London",
        "birth_line": f"18 May 1992 · London (UTC+01:00) · no birth hour given",
        "day_master": {
            "hanja": master.get("hanja") or "",
            "roman": master.get("roman") or "",
            "element": master.get("element") or "",
            "polarity": master.get("yin_yang") or "",
            "label": f"{master.get('yin_yang') or ''} {master.get('element') or ''}".strip(),
            "image": plain_day.get("short") or "",
        },
        "pillars": [pillar("year", "Year"), pillar("month", "Month"),
                    pillar("day", "Day"), pillar("hour", "Hour")],
        "hour_note": "No birth hour was given, so the chart rests on three pillars. "
                     "The hour is never guessed.",
        "elements": elements,
        "missing": ", ".join(missing),
        "counts_total": sum(counts.values()),
        "months": months,
        "opening": opening,
        "pacing": pacing,
        "wishes": wishes,
        "year": year,
        "birth_year": birth.get("year"),
    }
