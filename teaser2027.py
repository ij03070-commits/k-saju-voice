"""The 2027 teaser: one sharp line about this chart, and the plan that answers it.

The brief (2026-12-17): the free chart throws one personal 2027 line first, and the
monthly timing and remedy under it stay locked under blur until the $4.99 reading
opens them. The arithmetic lives here rather than in ``saju.py`` so the module that
owns the calendar keeps its size; everything below is read from ``saju`` — the same
``sewoon`` and ``sewoon_months`` the paid reading explains — with no model call and
no date: the seal stands where the calendar would be.
"""

from __future__ import annotations

from typing import Any, Optional

from saju import (FRICTION_SAY, SEAL_BADGE, STEM_ELEMENT, BRANCH_ELEMENT,
                  _relation_kinds, _sealed_month, pattern_notes, sewoon,
                  sewoon_months)

# ---------------------------------------------------------------------------
# The first thing the free chart says is the year itself, read against this
# chart: the Day Master, the element the chart holds least, the element 2027
# leads with, and the season whose month meets the Day branch. Two sentences,
# built only from ``sewoon`` and ``sewoon_months`` \u2014 no model call, no invented
# month. The four-part plan under it is written the same way, with every date
# replaced by the seal: the blur is the lock the page shows, the calendar is what
# the five minutes sell.

TEASER_SECTIONS = (
    ("turning", "1. Exact Turning-Point Months in 2027"),
    ("money", "2. Wealth & Career Move"),
    ("love", "3. Love & Relationship Timing"),
    ("charm", "4. Personal 2027 Talisman Prescription"),
)

# The twelve month seasons read as the four a visitor says out loud.
SEASON_WORD = {
    "Spring": "Spring", "Late spring": "Spring",
    "Summer": "Summer", "Late summer": "Summer",
    "Autumn": "Autumn", "Late autumn": "Autumn",
    "Winter": "Winter", "Late winter": "Winter",
}

# How a 2027 month or year branch meets the Day branch, as a verb phrase.
RELATION_VERB = {
    "clash": "clashes with",
    "six-combination": "combines with",
    "trine": "aligns with",
    "harm": "rubs against",
    "punishment": "repeats a knot with",
    "same branch": "doubles",
}


def _teaser_thin(chart: dict[str, Any]) -> str:
    """The element this chart holds least \u2014 missing first, then the thinnest."""
    return ((chart.get("missing_elements") or [chart.get("weakest_element") or ""]) or [""])[0]


def _teaser_window(months: list[dict[str, Any]], opening: Optional[dict[str, Any]],
                   pacing: Optional[dict[str, Any]], carry: Optional[dict[str, Any]],
                   year: int) -> Optional[dict[str, Any]]:
    """The one month the headline calls the window: open first, then pace, then supply.

    An opening month is the door the year leaves unlocked; a pacing month is where
    the year asks for care. Either is a turning point a visitor can point at, and
    the month that carries the element the chart lacks is the third honest choice.
    """
    chosen = opening or pacing or carry
    if chosen:
        return chosen
    return next((month for month in months if month.get("doubles_the_year")),
                months[0] if months else None)


# The concern the visitor chose (shelf card / focus chip) leads the one free
# month line in its own words. The month itself is the same engine window.
CONCERN_MONTH_LEAD = {
    "new_year": "Money and relationships move here",
    "general": "Money and relationships move here",
    "love": "Relationships move here",
    "career": "Work moves here",
    "wealth": "Money moves here",
    "health": "Your energy moves here",
}


def free_month(chart: dict[str, Any], year: int = 2027) -> dict[str, Any]:
    """The one 2027 month the free reveal gives away — its name and a one-line why.

    The 12-29 free cut: the free chart now says only the core line (Day Master and
    the strongest / missing element, from ``reading_card.build_free_reveal``) and
    THIS month — the single window the year opens or asks to pace for this chart,
    the same month ``teaser_hook`` calls ``window``. No calendar date is in it, and
    the other eleven months, love, money and the charm stay behind the $4.99 door.
    """
    dm = chart["day_master"]
    s = sewoon(year, chart)
    god = s["ten_god"]
    thin = _teaser_thin(chart)
    day_branch = (chart["pillars"].get("day") or {}).get("branch") or ""
    months = sewoon_months(year, chart) if day_branch else []
    notes = pattern_notes(chart, year)
    opening, pacing = notes["opening"], notes["pacing"]
    carry = next((month for month in months
                  if thin and thin in (STEM_ELEMENT[month["stem"]],
                                       BRANCH_ELEMENT[month["branch"]])), None)
    window = _teaser_window(months, opening, pacing, carry, year)
    season = SEASON_WORD.get((window or {}).get("season") or "", "")
    if window and season:
        label = f"{season} {year} · the {window['animal']} ({window['hanja']}) month"
    elif window:
        label = f"{year} · the {window['animal']} ({window['hanja']}) month"
    else:
        label = f"{year} · read by element"
    # The monthly reminder opens in the words of the question the visitor came
    # with (the shelf card sets ?concern=love / wealth / career / health before
    # the first date is typed). Same one month, same one line — only the lead
    # clause speaks to the focus that was chosen.
    lead = CONCERN_MONTH_LEAD.get((chart.get("input") or {}).get("concern") or "",
                                  CONCERN_MONTH_LEAD["general"])
    if window:
        line = (f"{lead} — {s['stem']} {s['stem_element']} "
                f"reaches your {dm['roman']} as {god['english']} ({god['korean']}).")
    else:
        line = (f"{s['stem']} reaches your {dm['roman']} as {god['english']} ({god['korean']}), "
                "and the year is read by balance rather than by a month.")
    return {
        "label": label,
        "line": line,
        "season": season,
        "animal": (window or {}).get("animal") or "",
        "hanja": (window or {}).get("hanja") or "",
    }


def pair_free_month(compat: dict[str, Any], year: int = 2027) -> dict[str, Any]:
    """The one 2027 month the couple's free reveal gives away — its name and a one-line why.

    The 12-29 evening free cut for two, the same rule as ``free_month`` for one
    chart: the free card gives ONE month — the window both charts meet, the
    month that opens a door for both at once (``best``), or the one that asks
    the most of both (``hardest``) when no month opens for both. Named by its
    animal, hanja and season, never a calendar date. The other window, the other
    eleven months and both date spans stay behind the $4.99 reading.
    """
    months = compat.get("months") or {}
    best, hardest = months.get("best"), months.get("hardest")
    window = best or hardest
    season = SEASON_WORD.get((window or {}).get("season") or "", "")
    if window and season:
        label = f"{season} {year} · the {window['animal']} ({window['hanja']}) month"
    elif window:
        label = f"{year} · the {window['animal']} ({window['hanja']}) month"
    else:
        label = f"{year} · the two calendars side by side"
    if best:
        line = ("The one 2027 month that opens a door for both of you at once — everything "
                "neither of you has said out loud lands in the right order.")
    elif hardest:
        line = ("The one 2027 month that asks the most of both of you — the same nerve gets "
                "touched in both charts at once. Pace it, do not fear it.")
    else:
        line = ("No single 2027 month meets both charts at once — the year is read month by "
                "month for each of you.")
    return {
        "label": label,
        "line": line,
        "season": season,
        "animal": (window or {}).get("animal") or "",
        "hanja": (window or {}).get("hanja") or "",
        "kind": "opening" if best else ("pacing" if hardest else ""),
    }


def teaser_hook(chart: dict[str, Any], year: int = 2027) -> dict[str, Any]:
    """The 2027 teaser: one or two calculated lines, and the plan kept under blur.

    ``headline`` names the Day Master and the element the chart holds least against
    the element the year leads with; ``detail`` names the season and the month whose
    branch meets the Day branch, and the ten god the year stem is to this Day
    Master. Both come from the same months the paid reading explains, and neither
    carries a date \u2014 the seal stands where the calendar would be.

    ``sections`` is the locked plan: four short parts, each written from this chart
    (the month to pace, the month that supplies the thin element, the year's
    meeting with the Day branch, the element the charm answers). The page draws
    them under ``filter: blur(5px)``; the words are real, the calendar is sealed.
    """
    dm = chart["day_master"]
    s = sewoon(year, chart)
    god = s["ten_god"]
    thin = _teaser_thin(chart)
    day_branch = (chart["pillars"].get("day") or {}).get("branch") or ""
    months = sewoon_months(year, chart) if day_branch else []
    notes = pattern_notes(chart, year)
    opening, pacing = notes["opening"], notes["pacing"]
    carry = next((month for month in months
                  if thin and thin in (STEM_ELEMENT[month["stem"]],
                                       BRANCH_ELEMENT[month["branch"]])), None)
    window = _teaser_window(months, opening, pacing, carry, year)
    season = SEASON_WORD.get((window or {}).get("season") or "", "")

    headline = (f"{year} ({s['hanja']} {s['animal']}) is your turning year, "
                f"{dm['hanja']} {dm['roman']} {dm['element']} Day Master \u2014 {thin} is the "
                f"element your chart holds least, and the year leads with {s['stem_element']}.")

    if window and season:
        detail = (f"{season} {year} is the window \u2014 the {window['animal']} month "
                  f"({window['hanja']}) \u2014 where money and relationships move; {s['stem']} "
                  f"reaches your {dm['roman']} as {god['english']} ({god['korean']}).")
    elif window:
        detail = (f"The {window['animal']} month ({window['hanja']}) is the window where money "
                  f"and relationships move; {s['stem']} reaches your {dm['roman']} as "
                  f"{god['english']} ({god['korean']}).")
    else:
        detail = (f"{s['stem']} reaches your {dm['roman']} as {god['english']} "
                  f"({god['korean']}), and the year is read by balance rather than by a month.")

    year_kinds = _relation_kinds((s.get("branch_relations") or {}).get("day") or [])
    year_verb = RELATION_VERB.get(year_kinds[0]) if year_kinds else ""

    # 1. The months, named by their animals, their dates sealed.
    turning: list[str] = []
    pace_line = ""
    if pacing:
        kinds = _relation_kinds(pacing.get("day_relations") or [])
        gloss = FRICTION_SAY[kinds[0]][1] if kinds and kinds[0] in FRICTION_SAY else "a stretch to pace"
        pace_line = (f"Pace the {pacing['animal']} month ({pacing['hanja']}, {SEAL_BADGE}): "
                     f"{gloss}.")
        turning.append(pace_line)
    if opening:
        turning.append(f"Move in the {opening['animal']} month ({opening['hanja']}, {SEAL_BADGE}): "
                       "the door this chart holds open for a document, a move or a first meeting.")
    if not turning and carry:
        turning.append(f"The {carry['animal']} month ({carry['hanja']}, {SEAL_BADGE}) is where "
                       f"your {thin} is asked for \u2014 the month to start something.")
    if not turning:
        turning.append(f"No {year} month meets your Day branch {day_branch} as an opening or a "
                       "clash; the year is read by element first, month second.")

    # 2. Money and work: the ten god of the year stem, and the element to work in.
    meaning = (god.get("meaning") or "").split(" \u2014 ")[0].strip()
    supply = (f"the {carry['animal']} month ({SEAL_BADGE}) brings it" if carry
              else "it has to be built, not waited for")
    money = [f"{year}'s {s['stem']} {s['stem_element']} reaches you as {god['english']} "
             f"({god['korean']}) \u2014 {meaning}.",
             f"The work that pays is shaped like {thin}: {supply}."]

    # 3. Love and the people closest: the year branch against the Day branch.
    love: list[str] = []
    if year_verb:
        love.append(f"The year's {s['branch']} {year_verb} your Day branch {day_branch} \u2014 the "
                    "bond Korean readers read as your closest.")
    else:
        love.append(f"The year's {s['branch']} leaves your Day branch {day_branch} alone, so the "
                    "bond is read inside the months rather than in the year.")
    if opening:
        if pacing:
            love.append(f"The {opening['animal']} month ({SEAL_BADGE}) is when a conversation lands "
                        f"\u2014 say the true thing there, not in the {pacing['animal']} month.")
        else:
            love.append(f"The {opening['animal']} month ({SEAL_BADGE}) is when a conversation lands "
                        "\u2014 say the true thing there, while the door is open.")
    else:
        love.append(f"The month that asks for patience with {day_branch} is where an old argument "
                    "finally names itself.")

    # 4. The charm: the element it is washed in, and the element it asks for.
    ask = carry or window
    charm = [f"Your {year} \ubd80\uc801 is washed in {dm['element']}, the aura of your {dm['hanja']} "
             f"{dm['roman']} Day Master.",
             (f"Under its seal: one line asking for {thin} in the {ask['animal']} month "
              f"({SEAL_BADGE})." if ask else
              f"Under its seal: one line asking for {thin} where your chart borrows it.")]

    bodies = {"turning": turning, "money": money, "love": love, "charm": charm}

    # The paywall's three lines: the window the year opens, the wealth and career
    # reading, and love with the month to pace. They are the same engine sentences
    # as the plan above, cut to the three a phone card can hold under blur — no
    # date is in any of them. Each carries a crisp hint (the month or the figure)
    # so the label stays readable while the sentence under it stays locked.
    window_hint = (f"the {window['animal']} month · {season.lower()}" if window and season
                   else (f"the {window['animal']} month" if window else "the year's window"))
    money_hint = f"{s['stem_element']} year · {god['english']} on your {dm['roman']}"
    love_line = love[0] if love else ""
    if pace_line:
        caution = f"{love_line} {pace_line}".strip()
        caution_hint = f"the {pacing['animal']} month · pace"
    elif day_branch:
        caution = (f"{love_line} No {year} month clashes with your Day branch {day_branch} — "
                   "the year is read by element first, month second.").strip()
        caution_hint = "no clash month · read by element"
    else:
        caution = (f"{love_line} No {year} month clashes against your chart — the year is read "
                   "by element first, month second.").strip()
        caution_hint = "no clash month · read by element"
    paywall = [
        {"key": "turning", "tag": "Key 2027 month", "hint": window_hint, "line": detail},
        {"key": "money", "tag": "Wealth & career", "hint": money_hint, "line": " ".join(money)},
        {"key": "caution", "tag": "Love & caution", "hint": caution_hint, "line": caution},
    ]
    return {
        "headline": headline,
        "detail": detail,
        "season": season,
        "badge": SEAL_BADGE,
        "thin": thin,
        "day_branch": day_branch,
        "windows": {"pacing": _sealed_month(pacing), "opening": _sealed_month(opening)},
        "sections": [{"key": key, "title": title, "lines": bodies[key]}
                     for key, title in TEASER_SECTIONS],
        "paywall": paywall,
    }
