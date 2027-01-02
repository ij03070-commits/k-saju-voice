"""The 2027 month-by-month calendar the report page, the mail and the .ics share.

Everything here is calculated from the chart by :mod:`saju` — no model call — so the same
birth details always give the same twelve rows, the same 0–100 energy index, the same
verdicts and the same calendar file.  The report's ten-second card, the twelve-month
table, the printed PDF, the .ics download and the calculation receipt all read this one
object, so a page, a mail and a downloaded file can never disagree.

The energy index (0–100) is a documented, deterministic rule over facts the engine
already computed for each solar month of the 2027 saju year (Ipchun to Ipchun):

    50
    + the month branch's meeting with the Day branch:
        six-combination +22 · trine affinity +18 · clash −24 · punishment −14
        · the same branch again (伏吟) −10 · harm −12
    + the month supplies (one of) the element(s) the chart is thin in: +12
    − the month heaps the chart's dominant element: −6
    + the month stem's ten god to the Day Master (Friend +1, Rob Wealth −2,
      Eating God +4, Hurting Officer +2, Indirect Wealth +2, Direct Wealth +4,
      Indirect Resource +2, Direct Resource +4, Seven Killings +1, Direct Officer +3)
    + the month's elements meet the chart's 용신·희신 (primary, secondary, climate): +6
      — or meet none of them: −6
    clamped to 0–100.

Verdict: Go ≥ 66, Hold ≤ 44, Watch between.  A month that meets the Day branch as a
clash, harm or punishment is never Go; a month that meets it as a combination or trine
is never Hold.  No fear is attached to Hold: it is a stretch to pace, with its own
"Do" line and the door on the other side.
"""

from __future__ import annotations

import hashlib
from datetime import date, datetime, timedelta, timezone
from typing import Any, Optional

import saju

YEAR = 2027

GO_MIN = 66
HOLD_MAX = 44

VERDICT_LABEL = {"go": "Go", "watch": "Watch", "hold": "Hold"}

# How the index is built — printed in the calculation receipt so a reader can check it.
ENERGY_RULE_EN = (
    "50 + day-branch meeting (six-combination +22 · trine +18 · clash −24 · punishment −14 "
    "· same branch −10 · harm −12) + thin element supplied +12 − dominant element heaped −6 "
    "+ month-stem ten god (−2…+4) + 용신·희신 met +6 / missed −6; clamped 0–100. "
    "Go ≥ 66 · Hold ≤ 44 · Watch between. A clash, harm or punishment month is never Go; "
    "a combination or trine month is never Hold."
)

_RELATION_POINTS = {
    "six-combination": 22,
    "trine": 18,
    "clash": -24,
    "punishment": -14,
    "same branch": -10,
    "harm": -12,
}
_PACING_KINDS = ("clash", "punishment", "harm", "same branch")
_OPENING_KINDS = ("six-combination", "trine")

_TEN_GOD_POINTS = {
    "Friend": 1, "Rob Wealth": -2,
    "Eating God": 4, "Hurting Officer": 2,
    "Indirect Wealth": 2, "Direct Wealth": 4,
    "Indirect Resource": 2, "Direct Resource": 4,
    "Seven Killings": 1, "Direct Officer": 3,
}

_MONTH_ABBR = ("Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec")

# Everyday ways to borrow each element — the 90-day move and the "Do" line use them.
_BORROW = {
    "Wood": "a morning walk outside and a plan written on paper",
    "Fire": "one warm conversation a day and a little daylight",
    "Earth": "regular meals, a tidier desk and both feet on the ground",
    "Metal": "finishing one thing cleanly and saying no once",
    "Water": "ten quiet minutes before the phone and a glass of water",
}
# Three variants per element, rotated by month: three months that supply the same element
# never repeat one sentence.
_BORROW_WAYS = {
    "Wood": (
        (_BORROW["Wood"], "waiting to feel ready before you let Wood in; it arrives in small things, not in a mood."),
        ("one new thing learned for twenty minutes a day", "telling yourself you will start once the busy week ends."),
        ("writing tomorrow's three tasks before you close the laptop", "letting the day start you instead of you starting the day."),
    ),
    "Fire": (
        (_BORROW["Fire"], "waiting to feel motivated before you pick up the phone."),
        ("a small thing finished and shown to someone", "hiding the good thing until it is perfect."),
        ("twenty minutes outside at noon", "working through lunch again and calling it discipline."),
    ),
    "Earth": (
        (_BORROW["Earth"], "waiting to feel ready before you let Earth in; it arrives in small things, not in a mood."),
        ("the same breakfast and the same bedtime for a week", "changing the plan every two days and calling it flexibility."),
        ("one drawer, one folder, one unfinished thing closed", "starting a fourth project before the first three are put down."),
    ),
    "Metal": (
        (_BORROW["Metal"], "putting off the one 'no' that would give you the whole afternoon."),
        ("clearing one commitment from the calendar", "calling overwork commitment and hoarding every yes."),
        ("making the decision on paper with a deadline", "keeping options open past the date they were useful."),
    ),
    "Water": (
        (_BORROW["Water"], "waiting to feel ready before you let Water in; it arrives in small things, not in a mood."),
        ("walking around the block before answering a hard message", "sending the reply at the peak of the feeling."),
        ("writing the worry on paper and closing the notebook", "carrying the same thought around the house all day."),
    ),
}


def _long_date(iso: str) -> str:
    try:
        year, month, day = (int(part) for part in str(iso).split("-"))
    except (ValueError, AttributeError):
        return str(iso or "")
    return f"{day} {_MONTH_ABBR[month - 1]} {year}"


def _short_date(iso: str) -> str:
    try:
        year, month, day = (int(part) for part in str(iso).split("-"))
    except (ValueError, AttributeError):
        return str(iso or "")
    return f"{day} {_MONTH_ABBR[month - 1]}"


def span_label(starts: str, ends: str) -> str:
    """'4 Feb – 6 Mar 2027' (or '7 Dec 2027 – 6 Jan 2028' across a year)."""
    if not starts or not ends:
        return ""
    if str(starts)[:4] == str(ends)[:4]:
        return f"{_short_date(starts)} – {_long_date(ends)}"
    return f"{_long_date(starts)} – {_long_date(ends)}"


def _kst_instant_label(moment: datetime) -> str:
    return moment.astimezone(saju.KST).strftime("%Y-%m-%d %H:%M KST")


def _favored_elements(chart: dict[str, Any]) -> set[str]:
    balance = saju.yongsin(chart)
    favored = {balance.get("primary"), balance.get("secondary"), balance.get("climate")}
    return {name for name in favored if name in saju.ELEMENTS}


def month_energy(month: dict[str, Any], chart: dict[str, Any]) -> int:
    """The deterministic 0–100 index for one 2027 month against this chart."""
    kinds = saju._relation_kinds(month.get("day_relations") or [])  # noqa: SLF001
    score = 50
    for kind in kinds:
        score += _RELATION_POINTS.get(kind, 0)
    if month.get("supplies"):
        score += 12
    if month.get("heaps"):
        score -= 6
    god = (month.get("ten_god") or {}).get("english") or ""
    score += _TEN_GOD_POINTS.get(god, 0)
    favored = _favored_elements(chart)
    month_elements = {saju.STEM_ELEMENT.get(month.get("stem", ""), ""),
                      saju.BRANCH_ELEMENT.get(month.get("branch", ""), "")} - {""}
    score += 6 if (month_elements & favored) else -6
    return max(0, min(100, score))


def month_verdict(energy: int, kinds: tuple[str, ...] | list[str]) -> str:
    """Go / Watch / Hold from the index, with the day-branch guard rails."""
    verdict = "go" if energy >= GO_MIN else ("hold" if energy <= HOLD_MAX else "watch")
    if any(kind in _PACING_KINDS for kind in kinds) and verdict == "go":
        verdict = "watch"
    if any(kind in _OPENING_KINDS for kind in kinds) and verdict == "hold":
        verdict = "watch"
    return verdict


def _do_and_easy(month: dict[str, Any], chart: dict[str, Any], kinds: list[str],
                 index: int = 1) -> tuple[str, str]:
    """One concrete 'Do' line and one 'Go easy on' line, written from this month's facts."""
    animal = str(month.get("animal") or "").lower()
    thin = _thin_element(chart)
    if "six-combination" in kinds:
        do = ("Say the warm thing first — the introduction, the ask, the offer that has been "
              "circling — and put the yes in writing while it is warm.")
        easy = "testing the bond by going quiet; let it be warm without a test."
    elif "trine" in kinds:
        do = ("Start the thing that needs other people — a shared plan, a room worth joining, "
              "the collaboration you have been circling.")
        easy = "waiting for every piece to fall into place before you make the first call."
    elif "clash" in kinds:
        do = ("Keep the calendar lighter, write the big decision twice, and carry the receipts "
              "home in your own bag.")
        easy = "signing in a hurry or pushing one argument past the point where it was won."
    elif "punishment" in kinds:
        do = ("Name the old knot once, out loud, to the person who is in it — then stop "
              "rehearsing it at night.")
        easy = "answering the same argument in its new costume a second time."
    elif "same branch" in kinds:
        do = ("Tend what is already yours — the routine, the sleep, the people you already "
              "love — and let it be ordinary.")
        easy = "running the same loop louder; repetition is not momentum."
    elif "harm" in kinds:
        do = ("Say the small irritation early, in plain words, before it hardens into a "
              "grudge you cannot name.")
        easy = "letting a quiet rub go unnamed for another month."
    elif month.get("supplies"):
        ways = _BORROW_WAYS.get(thin) or (
            (_BORROW.get(thin, "one small daily habit that feeds it"),
             "waiting to feel ready before you let it in; it arrives in small things, not in a mood."),)
        habit, ease = ways[(max(1, int(index)) - 1) % len(ways)]
        do = f"Borrow {thin} on purpose — {habit} — while the month is already handing it to you."
        easy = ease
    elif month.get("heaps"):
        heavy = str(chart.get("dominant_element") or "")
        do = "Give the week one empty block and guard it like an appointment."
        easy = f"one more yes — {heavy or 'the same element'} is already full this month, and it spills as temper."
    else:
        do = (f"Keep the rhythm the previous month set; nothing in the {animal} month asks for a "
              "push, and steady work keeps its compound interest.")
        easy = "starting a quarrel or a spending spree just to make a quiet month feel bigger."
    # A month that both opens and presses gets its pacing spoken in the same breath.
    if ("six-combination" in kinds or "trine" in kinds) and any(k in _PACING_KINDS for k in kinds):
        easy = ("leaning on the opening to skip the pacing — take the meeting, then rest; "
                "do not sign in the same week.")
    return do, easy


def _thin_element(chart: dict[str, Any]) -> str:
    missing = chart.get("missing_elements") or []
    if missing:
        return missing[0]
    balance = saju.yongsin(chart)
    if balance.get("primary") in saju.ELEMENTS:
        return balance["primary"]
    return chart.get("weakest_element") or "Water"


def _first_move(chart: dict[str, Any]) -> dict[str, str]:
    """The one practice, in one line: the element to borrow and how, for ninety days."""
    element = _thin_element(chart)
    habit = _BORROW.get(element, "one small daily habit that feeds it")
    return {
        "element": element,
        "hanja": saju.ELEMENT_HANJA.get(element, ""),
        "line": (f"Borrow {element} for 90 days: {habit}. Do it first thing — small enough to "
                 "do on your worst day."),
    }


def _month_start_instants(year: int) -> dict[str, datetime]:
    """Each 2027 month's opening instant in KST, keyed by its date (YYYY-MM-DD)."""
    found: dict[str, datetime] = {}
    for _, moment in saju.jeol_instants(year) + saju.jeol_instants(year + 1):
        local = moment.astimezone(saju.KST)
        found[local.strftime("%Y-%m-%d")] = local
    return found


def _date_short_span(month: dict[str, Any]) -> str:
    return span_label(month.get("starts") or "", month.get("ends") or "")


def turning_points(months: list[dict[str, Any]], ipchun: dict[str, str]) -> list[dict[str, str]]:
    """The three dates that matter most in 2027: the year's turn, the widest door, the pace.

    Always three distinct dates, in calendar order: (1) Ipchun, when the 丁未 year begins —
    if the year's highest-energy month opens on that same day, the Ipchun entry says so
    and the next opening is named in its place; (2) the first day of the widest-open month
    on another date ("Widest opening", or "Next opening" when the widest month was the one
    that opened with Ipchun); (3) the first day of the hardest month on another date.
    """
    by_best = sorted(months, key=lambda m: (-m["energy"], m["starts"]))
    by_hard = sorted(months, key=lambda m: (m["energy"], m["starts"]))
    best = by_best[0] if by_best else None
    opens_with_ipchun = bool(best and best["starts"] == ipchun["date"])
    detail = f"{ipchun['label']} — the saju year turns here, not on 1 January"
    if opens_with_ipchun:
        detail = (f"{ipchun['label']} — the saju year turns here, and the {best['animal']} month "
                  f"opens with it ({best['verdict_label']} {best['energy']}/100)")
    picked: list[dict[str, str]] = [{
        "kind": "ipchun",
        "date": ipchun["date"],
        "label": "Year turns",
        "title": "2027 丁未 begins at Ipchun",
        "detail": detail,
        "score": str(best["energy"]) if opens_with_ipchun else "",
        "verdict": best["verdict"] if opens_with_ipchun else "",
    }]
    used = {ipchun["date"]}

    def add(kind: str, label: str, ordered: list[dict[str, Any]], *, alt_label: str = "") -> None:
        for month in ordered:
            if month["starts"] in used:
                continue
            used.add(month["starts"])
            shown = alt_label if (alt_label and month is not best) else label
            picked.append({
                "kind": kind,
                "date": month["starts"],
                "label": shown,
                "title": f"{month['animal']} month opens ({month['hanja']})",
                "detail": f"{month['span']} · {month['verdict_label']} {month['energy']}/100",
                "score": str(month["energy"]),
                "verdict": month["verdict"],
                "animal": month["animal"],
            })
            return

    add("go", "Widest opening", by_best, alt_label="Next opening")
    add("hold", "Pace this", by_hard)
    if len(picked) < 3:
        add("go", "Next opening", by_best)
    picked[1:] = sorted(picked[1:], key=lambda item: item["date"])
    return picked


def build(chart: dict[str, Any], year: int = YEAR) -> dict[str, Any]:
    """The full 2027 calendar for one chart: twelve months, verdicts, turns, first move."""
    raw = saju.sewoon_months(year, chart) or []
    instant_by_date = _month_start_instants(year)
    notes = saju.pattern_notes(chart, year) or {}
    opening = notes.get("opening") or {}
    pacing = notes.get("pacing") or {}
    decisive = saju.decisive_month(chart, year) or {}
    favored = sorted(_favored_elements(chart))
    months: list[dict[str, Any]] = []
    for index, month in enumerate(raw, start=1):
        kinds = saju._relation_kinds(month.get("day_relations") or [])  # noqa: SLF001
        energy = month_energy(month, chart)
        verdict = month_verdict(energy, kinds)
        do, easy = _do_and_easy(month, chart, kinds, index)
        start_instant = instant_by_date.get(month.get("starts") or "")
        god = (month.get("ten_god") or {}).get("english") or ""
        entry = {
            "index": index,
            "animal": month.get("animal") or "",
            "hanja": month.get("hanja") or "",
            "korean": month.get("korean") or "",
            "roman": month.get("roman") or "",
            "jeol": month.get("jeol") or "",
            "jeol_english": month.get("jeol_english") or "",
            "starts": month.get("starts") or "",
            "ends": month.get("ends") or "",
            "starts_at": _kst_instant_label(start_instant) if start_instant else "",
            "start_label": _long_date(month.get("starts") or ""),
            "end_label": _long_date(month.get("ends") or ""),
            "span": _date_short_span(month),
            "ten_god": god,
            "ten_god_ko": (month.get("ten_god") or {}).get("korean") or "",
            "relations": kinds,
            "supplies": list(month.get("supplies") or []),
            "heaps": list(month.get("heaps") or []),
            "energy": energy,
            "verdict": verdict,
            "verdict_label": VERDICT_LABEL[verdict],
            "do": do,
            "easy_on": easy,
            "is_opening": bool(opening and month.get("hanja") == opening.get("hanja")),
            "is_pacing": bool(pacing and month.get("hanja") == pacing.get("hanja")),
            "is_decisive": bool(decisive and month.get("hanja") == decisive.get("hanja")),
        }
        months.append(entry)

    s = saju.sewoon(year, chart)
    ipchun_dt = saju._ipchun_utc(year).astimezone(saju.KST)  # noqa: SLF001
    ipchun = {
        "date": ipchun_dt.strftime("%Y-%m-%d"),
        "time": ipchun_dt.strftime("%H:%M"),
        "label": f"{ipchun_dt.day} {_MONTH_ABBR[ipchun_dt.month - 1]} {ipchun_dt.year}, {ipchun_dt.strftime('%H:%M')} KST",
        "iso": _kst_instant_label(ipchun_dt),
    }
    energies = [m["energy"] for m in months] or [50]
    year_score = int(round(sum(energies) / len(energies)))
    year_kinds: list[str] = []
    year_verdict = month_verdict(year_score, year_kinds)
    best = max(months, key=lambda m: (m["energy"], -m["index"]), default=None)
    hardest = min(months, key=lambda m: (m["energy"], m["index"]), default=None)
    counts = {key: sum(1 for m in months if m["verdict"] == key) for key in ("go", "watch", "hold")}
    go_months = [m for m in months if m["verdict"] == "go"]
    hold_months = [m for m in months if m["verdict"] == "hold"]
    conclusion = ""
    if best and hardest:
        conclusion = (
            f"2027 {s['hanja']} is a {VERDICT_LABEL[year_verdict]} year for you ({year_score}/100): "
            f"it opens widest in the {best['animal']} month ({best['span']}, "
            f"{best['verdict_label']} · {best['energy']}) and asks you to pace the "
            f"{hardest['animal']} month ({hardest['span']}, "
            f"{hardest['verdict_label']} · {hardest['energy']}).")
    return {
        "year": year,
        "year_hanja": s["hanja"],
        "year_korean": s["korean"],
        "year_animal": s["animal"],
        "year_theme": s["theme"],
        "ipchun": ipchun,
        "months": months,
        "counts": counts,
        "go_months": [{"animal": m["animal"], "hanja": m["hanja"], "span": m["span"],
                       "starts": m["starts"], "energy": m["energy"]} for m in go_months],
        "hold_months": [{"animal": m["animal"], "hanja": m["hanja"], "span": m["span"],
                         "starts": m["starts"], "energy": m["energy"]} for m in hold_months],
        "best": {"animal": best["animal"], "hanja": best["hanja"], "span": best["span"],
                 "starts": best["starts"], "energy": best["energy"],
                 "verdict": best["verdict"], "verdict_label": best["verdict_label"]} if best else None,
        "hardest": {"animal": hardest["animal"], "hanja": hardest["hanja"], "span": hardest["span"],
                    "starts": hardest["starts"], "energy": hardest["energy"],
                    "verdict": hardest["verdict"], "verdict_label": hardest["verdict_label"]} if hardest else None,
        "opening": {"animal": opening.get("animal") or "", "hanja": opening.get("hanja") or ""} if opening else None,
        "pacing": {"animal": pacing.get("animal") or "", "hanja": pacing.get("hanja") or ""} if pacing else None,
        "decisive": {"animal": decisive.get("animal") or "", "hanja": decisive.get("hanja") or "",
                     "starts": decisive.get("starts") or "", "ends": decisive.get("ends") or ""} if decisive else None,
        "year_score": year_score,
        "year_verdict": year_verdict,
        "year_verdict_label": VERDICT_LABEL[year_verdict],
        "conclusion": conclusion,
        "turning_points": turning_points(months, ipchun),
        "first_move": _first_move(chart),
        "favored_elements": favored,
        "energy_rule": ENERGY_RULE_EN,
    }


def attach(report: dict[str, Any], chart: dict[str, Any], year: int = YEAR) -> dict[str, Any]:
    """Freeze the calendar onto a report once, and return it (lazy for older reports)."""
    if not isinstance(report.get("calendar"), dict) or not report["calendar"].get("months"):
        report["calendar"] = build(chart, year) if chart else {}
    return report.get("calendar") or {}


# ---------------------------------------------------------------------------
# The twelve months as the report prompt's fact block (2027-01-02, 도사급 9점 마감)
# ---------------------------------------------------------------------------
# The live report of 2027-01-02 (rep_030fd971150241b2838a) wrote two month windows a day
# off (Goat "6 July – 7 August" for 7 Jul – 8 Aug; the 2028 Ox opened "5 January") and
# told the reader not to take on new burdens in "the Ox month (5 January – 4 February
# 2028)" — the month the page's own table prints as the widest opening of the year (Ox
# 癸丑, 6 Jan – 4 Feb 2028, Go 76). The model had only the four related months in the
# chart block, with no energy index and no verdict. The report prompt now carries the
# same twelve rows the page, the ten-second card and the .ics file show, with a verdict
# lock and a warning that two different Ox months sit on either side of Ipchun.

_PROMPT_VERDICT_WORD = {"go": "GO", "watch": "WATCH", "hold": "HOLD"}


def _prompt_month_line(month: dict[str, Any], closes_at: str) -> str:
    """One row of the twelve as the prompt reads it: dates, pillar, ten god, index, verdict."""
    relations = ", ".join(month.get("relations") or []) or "none"
    extra: list[str] = []
    if month.get("supplies"):
        extra.append("supplies " + ", ".join(month["supplies"]))
    if month.get("heaps"):
        extra.append("heaps " + ", ".join(month["heaps"]))
    trail = (" · " + " · ".join(extra)) if extra else ""
    window = month.get("starts_at") or month.get("starts") or ""
    if closes_at:
        window += " → " + closes_at
    word = _PROMPT_VERDICT_WORD.get(month.get("verdict") or "", "")
    return (f"- {month['index']}. {month['animal']} {month['hanja']} ({month['roman']}) · "
            f"{month['span']} [{window}] · {month['jeol_english']} · {month['ten_god']} · "
            f"energy {month['energy']}/100 · {word} · day-branch meeting: {relations}{trail}")


def prompt_table(chart: dict[str, Any], year: int = YEAR,
                 calendar: Optional[dict[str, Any]] = None) -> str:
    """The twelve-month calendar of ``year`` as the report prompt's fact block.

    Built only from :func:`build`, so the report's prose reads the same dates, the same
    energy index and the same Go / Watch / Hold verdict the page prints.  No model call.
    """
    cal = calendar or build(chart, year)
    months = cal.get("months") or []
    if not months:
        return ""
    instant_by_date = _month_start_instants(year)
    rows: list[str] = []
    for i, month in enumerate(months):
        nxt = months[i + 1]["starts"] if i + 1 < len(months) else month["ends"]
        moment = instant_by_date.get(nxt)
        closes_at = _kst_instant_label(moment) if moment else ""
        rows.append(_prompt_month_line(month, closes_at))
    go = ", ".join(f"{m['animal']} {m['hanja']} {m['span']}"
                   for m in cal.get("go_months") or [])
    hold = ", ".join(f"{m['animal']} {m['hanja']} {m['span']}"
                     for m in cal.get("hold_months") or [])
    watch = ", ".join(f"{m['animal']} {m['hanja']} {m['span']}"
                      for m in months if m["verdict"] == "watch")
    best = cal.get("best") or {}
    hardest = cal.get("hardest") or {}
    ipchun = cal.get("ipchun") or {}
    lines = [
        f"## THE {year} SAJU-YEAR CALENDAR — all twelve months (calculated — treat as fact)",
        "",
        f"The {year} {cal.get('year_hanja', '')} saju year turns at Ipchun, {ipchun.get('label', '')}, and runs to "
        f"the next Ipchun. These twelve rows are the same object the page's month-by-month table, the ten-second "
        "card and the .ics file print. Every 2027 month window in your prose must copy its start and end dates "
        "from this table exactly, day for day — never from memory, never rounded, never one day early or late. "
        "A month opens on its own row's first date and ends on the next row's first date (row 12 ends at Ipchun).",
        "",
        *rows,
        "",
        f"Year verdict: {cal.get('year_verdict_label', '')} {cal.get('year_score', '')}/100. {cal.get('conclusion', '')}",
        f"GO months (energy ≥ 66): {go or 'none'}.",
        f"HOLD months (energy ≤ 44): {hold or 'none'}.",
        f"WATCH months (45–65): {watch or 'none'}.",
        "",
        "VERDICT LOCK — the page prints this table, so your prose must agree with it in every section "
        "(In short, From your chart, In daily life, Try this, followups):",
        f"- A GO month is an opening to use: never tell them to hold back from it, to avoid launching or signing "
        f"in it, or not to take on new burdens in it. {best.get('animal', '')} {best.get('hanja', '')} "
        f"({best.get('span', '')}, GO {best.get('energy', '')}) is the widest opening of the year — never write "
        "it as a month to avoid or to sit out.",
        f"- A HOLD month is a stretch to pace: never place a big launch, signing, a first ask or a new "
        f"collaboration in it as the move. {hardest.get('animal', '')} {hardest.get('hanja', '')} "
        f"({hardest.get('span', '')}, HOLD {hardest.get('energy', '')}) is the hardest month — name it as one to "
        "keep lighter, and say what waits after it.",
        "- A WATCH month is neither: the day-branch meeting on its row decides what it asks.",
    ]
    goat = next((m for m in months if m.get("animal") == "Goat"), None)
    ox = next((m for m in months if m.get("animal") == "Ox"), None)
    if goat and ox:
        lines.append(
            f"- Copy each window from its own row: Goat {goat['hanja']} runs {goat['starts']} → {goat['ends']} "
            f"({goat['start_label']} – {goat['end_label']}), and Ox {ox['hanja']} runs {ox['starts']} → "
            f"{ox['ends']} ({ox['start_label']} – {ox['end_label']}).")
    prev_ox = next((m for m in (saju.sewoon_months(year - 1, chart) or [])
                    if m.get("animal") == "Ox"), None)
    if ox and prev_ox:
        try:
            prev_hanja = saju.sewoon(year - 1, chart).get("hanja", "")
        except Exception:  # pragma: no cover - a stub chart without a previous year
            prev_hanja = ""
        lines.append(
            f"TWO DIFFERENT OX MONTHS — never merge them: the Ox month of this table is {ox['hanja']}, "
            f"{ox['starts']} → {ox['ends']} (row 12, {ox['verdict_label']} {ox['energy']}). The Ox month before "
            f"the {year} saju year turns is {prev_ox['hanja']}, {prev_ox['starts']} → {prev_ox['ends']} — the last "
            f"month of the {year - 1} {prev_hanja} year, NOT a row of this table and NOT covered by its verdict. "
            f"Never write a window that mixes the two (no '{_long_date(prev_ox['starts'])} – {ox['end_label']}' or "
            f"'{ox['starts'][:4]}-{prev_ox['starts'][5:]}'): the January 2028 Ox month opens {ox['starts']} and "
            f"the January 2027 Ox month opens {prev_ox['starts']}.")
    return "\n".join(lines)


# ---------------------------------------------------------------------------
# .ics — the same twelve months as a calendar file (RFC 5545)
# ---------------------------------------------------------------------------

def _ics_escape(text: str) -> str:
    return (str(text or "").replace("\\", "\\\\").replace(";", "\\;")
            .replace(",", "\\,").replace("\r\n", "\\n").replace("\n", "\\n"))


def _ics_fold(line: str) -> str:
    """Fold a content line at 75 octets (RFC 5545 §3.1), never splitting a UTF-8 character."""
    raw = line.encode("utf-8")
    if len(raw) <= 75:
        return line
    parts: list[str] = []
    current = b""
    limit = 75
    for char in line:
        chunk = char.encode("utf-8")
        if len(current) + len(chunk) > limit:
            parts.append(current.decode("utf-8"))
            current = chunk
            limit = 74  # continuation lines start with a single space
        else:
            current += chunk
    if current:
        parts.append(current.decode("utf-8"))
    return "\r\n ".join(parts)


def ics(report_id: str, calendar: dict[str, Any], *, dtstamp: str = "",
        site: str = "ksajuvoice.com") -> str:
    """The 2027 calendar as an RFC 5545 text: Ipchun + twelve month-start events.

    Same report, same calendar, same file: every timestamp is derived from the report's
    own creation stamp (``dtstamp`` as ``YYYYMMDDTHHMMSSZ``) and the engine's fixed terms.
    """
    stamp = dtstamp or "20270101T000000Z"
    rid = "".join(ch for ch in str(report_id) if ch.isalnum() or ch in "-_")[:40] or "report"
    lines: list[str] = [
        "BEGIN:VCALENDAR",
        "VERSION:2.0",
        "PRODID:-//K-Saju//2027 Month Calendar//EN",
        "CALSCALE:GREGORIAN",
        "METHOD:PUBLISH",
        f"X-WR-CALNAME:{_ics_escape('K-Saju 2027 — Go, Watch, Hold')}",
        "X-WR-TIMEZONE:Asia/Seoul",
        "BEGIN:VTIMEZONE",
        "TZID:Asia/Seoul",
        "BEGIN:STANDARD",
        "DTSTART:19700101T000000",
        "TZOFFSETFROM:+0900",
        "TZOFFSETTO:+0900",
        "TZNAME:KST",
        "END:STANDARD",
        "END:VTIMEZONE",
    ]
    ipchun = calendar.get("ipchun") or {}
    if ipchun.get("date") and ipchun.get("time"):
        hhmm = ipchun["time"].replace(":", "") + "00"
        ymd = ipchun["date"].replace("-", "")
        end_dt = datetime.strptime(f"{ipchun['date']} {ipchun['time']}", "%Y-%m-%d %H:%M") + timedelta(minutes=10)
        summary = f"2027 {calendar.get('year_hanja', '')} year turns at Ipchun (立春)"
        desc = (f"The 2027 saju year {calendar.get('year_hanja', '')} ({calendar.get('year_animal', '')}) "
                f"begins at Ipchun: {ipchun.get('label', '')}. The year's turn, not 1 January.")
        lines += [
            "BEGIN:VEVENT",
            f"UID:ksaju-2027-{rid}-ipchun@{site}",
            f"DTSTAMP:{stamp}",
            f"DTSTART;TZID=Asia/Seoul:{ymd}T{hhmm}",
            f"DTEND;TZID=Asia/Seoul:{end_dt.strftime('%Y%m%dT%H%M00')}",
            f"SUMMARY:{_ics_escape(summary)}",
            f"DESCRIPTION:{_ics_escape(desc)}",
            "TRANSP:TRANSPARENT",
            "END:VEVENT",
        ]
    for month in calendar.get("months") or []:
        try:
            start = date.fromisoformat(month["starts"])
        except (KeyError, ValueError):
            continue
        next_day = start + timedelta(days=1)
        verdict = month.get("verdict_label", "")
        summary = (f"2027 {month['animal']} month ({month['hanja']}) opens — "
                   f"{verdict} {month['energy']}/100")
        desc_lines = [
            f"{month['animal']} month {month['hanja']} · {month['span']} · {month['ten_god']}",
            f"Verdict: {verdict} {month['energy']}/100",
            f"Do: {month['do']}",
            f"Go easy on: {month['easy_on']}",
        ]
        lines += [
            "BEGIN:VEVENT",
            f"UID:ksaju-2027-{rid}-m{int(month['index']):02d}@{site}",
            f"DTSTAMP:{stamp}",
            f"DTSTART;VALUE=DATE:{start.strftime('%Y%m%d')}",
            f"DTEND;VALUE=DATE:{next_day.strftime('%Y%m%d')}",
            f"SUMMARY:{_ics_escape(summary)}",
            f"DESCRIPTION:{_ics_escape(chr(10).join(desc_lines))}",
            f"CATEGORIES:{_ics_escape(verdict)}",
            "TRANSP:TRANSPARENT",
            "END:VEVENT",
        ]
    lines.append("END:VCALENDAR")
    return "\r\n".join(_ics_fold(line) for line in lines) + "\r\n"


# ---------------------------------------------------------------------------
# Calculation receipt (P3)
# ---------------------------------------------------------------------------

ENGINE_VERSION = getattr(saju, "ENGINE_VERSION", "ksaju-engine-1.0.0")
RULES_VERSION = getattr(saju, "RULES_VERSION", "2027.01")


def receipt_id(chart: dict[str, Any], report_id: str = "") -> str:
    """A deterministic receipt code: same birth details (and report) → same code."""
    inp = chart.get("input") or {}
    pillars = chart.get("pillars") or {}
    facts = [
        str(report_id),
        str(chart.get("solar_date") or ""),
        str(inp.get("hour") if inp.get("time_known") else "unknown"),
        str(inp.get("minute") if inp.get("time_known") else ""),
        str(inp.get("tz_offset") or ""),
        str(inp.get("calendar") or ""),
        "".join(str(pillars.get(k, {}).get("hanja", "")) for k in ("year", "month", "day", "hour")),
        str(inp.get("place") or inp.get("place_name") or ""),
    ]
    digest = hashlib.sha256("|".join(facts).encode("utf-8")).hexdigest()[:8].upper()
    return f"KS27-{digest}"


def receipt(chart: dict[str, Any], report_id: str = "", calendar: Optional[dict[str, Any]] = None) -> dict[str, Any]:
    """The receipt block: every input and engine decision behind this report, in the open."""
    chart = chart or {}
    inp = chart.get("input") or {}
    pillars = chart.get("pillars") or {}
    solar_date = chart.get("solar_date") or ""
    lunar = chart.get("lunar_date")
    lunar_line = ""
    if lunar:
        leap = " (leap month)" if lunar.get("leap") else ""
        lunar_line = (f"Korean lunar {lunar.get('year')}-{int(lunar.get('month', 0)):02d}-"
                      f"{int(lunar.get('day', 0)):02d}{leap} ↔ solar {solar_date} "
                      "(korean-lunar-calendar)")
        if inp.get("calendar") == "lunar":
            lunar_line = (f"Entered as Korean lunar {inp.get('year')}-{int(inp.get('month', 0)):02d}-"
                          f"{int(inp.get('day', 0)):02d}{' (leap)' if inp.get('leap') else ''} → solar "
                          f"{solar_date} (korean-lunar-calendar)")
    elif solar_date:
        lunar_line = f"Solar {solar_date} — lunar conversion unavailable for this date"

    tst = chart.get("true_solar_time") or {}
    if tst:
        direction = "E" if float(tst.get("longitude") or 0) >= 0 else "W"
        place = tst.get("place") or "birthplace"
        shift = int(tst.get("shift_minutes") or 0)
        tst_lines = [
            f"Place {place} · longitude {abs(float(tst.get('longitude') or 0)):.1f}°{direction} "
            f"· zone UTC{'+' if float(tst.get('utc_offset') or 0) >= 0 else ''}{float(tst.get('utc_offset') or 0):g} "
            f"(meridian {float(tst.get('meridian') or 0):g}°E)",
            f"Equation of time {float(tst.get('equation_of_time') or 0):+.1f} min · "
            f"longitude correction {4.0 * (float(tst.get('longitude') or 0) - float(tst.get('meridian') or 0)):+.1f} min "
            f"→ true solar time {tst.get('to')} (from {tst.get('from')}, {shift:+d} min)",
        ]
        if tst.get("day_changed"):
            tst_lines.append(f"True solar date falls on {tst.get('solar_date')} (day pillar follows the sun)")
        tst_line = " · ".join(tst_lines[:1]) + " — " + tst_lines[1] + ((" · " + tst_lines[2]) if len(tst_lines) > 2 else "")
    else:
        tst_line = (f"No birthplace given — civil time {chart.get('local_datetime', '')} "
                    f"{inp.get('tz_label', '')} used as entered; true solar time not applied "
                    "(no longitude to correct from).")

    terms = []
    for month in (calendar or {}).get("months") or (saju.sewoon_months(YEAR, chart) if chart else []):
        if isinstance(month, dict) and month.get("starts_at"):
            terms.append(f"{month['animal']} {month['starts_at']}")
        elif isinstance(month, dict) and month.get("starts"):
            terms.append(f"{month['animal']} {month['starts']}")
    ipchun = (calendar or {}).get("ipchun") or {}
    if not ipchun and chart:
        ip = saju._ipchun_utc(YEAR).astimezone(saju.KST)  # noqa: SLF001
        ipchun = {"label": f"{ip.day} {_MONTH_ABBR[ip.month - 1]} {ip.year}, {ip.strftime('%H:%M')} KST"}
    pillar_line = " · ".join(
        f"{label} {pillars[key]['hanja']} ({pillars[key]['roman']})"
        for key, label in (("year", "Year"), ("month", "Month"), ("day", "Day"), ("hour", "Hour"))
        if pillars.get(key))
    if "hour" not in pillars:
        pillar_line += " · Hour not given — three pillars (the hour is never guessed)"
    jeol = chart.get("month_jeol") or {}
    boundary = chart.get("boundary_note") or ""
    return {
        "id": receipt_id(chart, report_id),
        "report_id": report_id,
        "engine": f"K-Saju saju engine {ENGINE_VERSION} · rules {RULES_VERSION}",
        "terms_source": "Solar terms: lunar-python astronomical tables, KASI almanac to the minute",
        "ipchun": ipchun.get("label", ""),
        "year_pillar": ("2027 丁未 (Fire Goat)" if chart else ""),
        "month_terms": terms,
        "pillars": pillar_line,
        "day_master": (f"{chart.get('day_master', {}).get('hanja', '')} "
                       f"{chart.get('day_master', {}).get('roman', '')} "
                       f"({chart.get('day_master', {}).get('yin_yang', '')} "
                       f"{chart.get('day_master', {}).get('element', '')}) — "
                       f"{chart.get('season', '')} season, {jeol.get('english', '') or 'month term'}"),
        "lunar": lunar_line,
        "true_solar_time": tst_line,
        "boundary_note": boundary,
        "energy_rule": ENERGY_RULE_EN,
        "determinism": ("Same birth details → the same chart, the same twelve-month table, the same "
                        "verdicts and the same .ics file. No lottery, no re-roll."),
        "ai_line": ("Prose written by an AI reader from this calculated chart. For guidance and "
                    "reflection only — not medical, legal, financial or professional advice."),
        "changed_on_recalc": "Report ID + birth details hash → receipt code",
    }


# ---------------------------------------------------------------------------
# UI labels (English default; Korean + partial translations for the other
# report languages; any missing key falls back to English)
# ---------------------------------------------------------------------------

_UI_EN = {
    "ten_sec": "Your 2027 in ten seconds",
    "year_verdict": "2027 at a glance",
    "turns_at": "Year turns",
    "widest": "Widest opening",
    "pace": "Pace this",
    "first_move": "Do this first",
    "verdict_go": "Go",
    "verdict_watch": "Watch",
    "verdict_hold": "Hold",
    "months_title": "2027, month by month — Go · Watch · Hold",
    "months_sub": "Every solar month of 2027 (Ipchun to Ipchun): dates, month pillar, ten god, a calculated 0–100 energy index, and one line to do and one to go easy on.",
    "col_month": "Month",
    "col_dates": "Dates",
    "col_god": "Month stem",
    "col_energy": "Energy",
    "col_verdict": "Verdict",
    "col_do": "Do",
    "col_easy": "Go easy on",
    "opening_badge": "Opens",
    "pacing_badge": "Pace",
    "decisive_badge": "Decisive",
    "ics_download": "Add to calendar (.ics)",
    "print_pdf": "Print / Save as PDF",
    "follow_title": "Three questions to bring to your next five minutes",
    "follow_sub": "Written from your chart and the month windows above — ask them in your live five minutes, or come back for five more.",
    "receipt_title": "Calculation Receipt (계산 영수증)",
    "receipt_sub": "Every number behind this report is shown so you can check it. Same birth details → the same chart and the same dates.",
    "r_ipchun": "Ipchun (立春)",
    "r_terms": "Month terms (KST, to the minute)",
    "r_pillars": "Four pillars",
    "r_day_master": "Day master · season",
    "r_lunar": "Korean lunar date",
    "r_tst": "True solar time",
    "r_boundary": "Boundary note",
    "r_engine": "Engine",
    "r_terms_source": "Term source",
    "r_rule": "Energy index rule",
    "r_det": "Determinism",
    "r_ai": "AI notice",
    "r_code": "Receipt code",
    "how_link": "How the chart is calculated",
    "calendar_energy": "Energy 0–100",
}

_UI_KO = {
    "ten_sec": "10초 결론 — 2027년 한눈에",
    "year_verdict": "2027 총평",
    "turns_at": "한 해가 바뀌는 날",
    "widest": "가장 넓게 열리는 달",
    "pace": "호흡을 늦출 달",
    "first_move": "당장 시작할 한 가지",
    "verdict_go": "Go",
    "verdict_watch": "Watch",
    "verdict_hold": "Hold",
    "months_title": "2027년 12개월 한눈에 — Go · Watch · Hold",
    "months_sub": "입춘부터 다음 입춘까지 2027년 12개 절기월: 날짜·월간지·십성·결정론 0~100 지수, 그리고 해볼 일 한 줄과 조심할 일 한 줄.",
    "col_month": "달",
    "col_dates": "기간",
    "col_god": "월간 십성",
    "col_energy": "지수",
    "col_verdict": "판정",
    "col_do": "해볼 일",
    "col_easy": "조심할 일",
    "opening_badge": "열림",
    "pacing_badge": "호흡",
    "decisive_badge": "결정",
    "ics_download": "캘린더에 추가 (.ics)",
    "print_pdf": "인쇄 / PDF 저장",
    "follow_title": "다음 5분 상담에서 바로 물어볼 질문 3개",
    "follow_sub": "위 차트와 월별 창에서 뽑았습니다. 라이브 5분에서 물어보거나, 5분을 더 열어 이어서 물어보세요.",
    "receipt_title": "계산 영수증 (Calculation Receipt)",
    "receipt_sub": "이 리포트의 모든 숫자는 검산할 수 있게 열어 둡니다. 같은 생년월일시 → 같은 사주표, 같은 날짜.",
    "r_ipchun": "입춘 (立春)",
    "r_terms": "월 절입 시각 (KST, 분 단위)",
    "r_pillars": "사주 네 기둥",
    "r_day_master": "일간 · 계절",
    "r_lunar": "한국 음력 변환",
    "r_tst": "진태양시 보정",
    "r_boundary": "경계 주의",
    "r_engine": "엔진",
    "r_terms_source": "절기 출처",
    "r_rule": "지수 산식",
    "r_det": "결정론",
    "r_ai": "AI 고지",
    "r_code": "영수증 코드",
    "how_link": "사주표 계산 방법",
    "calendar_energy": "에너지 0–100",
}

_UI_ES = {
    "ten_sec": "Tu 2027 en diez segundos",
    "turns_at": "El año cambia",
    "widest": "La apertura más amplia",
    "pace": "Baja el ritmo aquí",
    "first_move": "Haz esto primero",
    "months_title": "2027, mes a mes — Go · Watch · Hold",
    "col_month": "Mes", "col_dates": "Fechas", "col_god": "Tallo del mes",
    "col_energy": "Energía", "col_verdict": "Veredicto", "col_do": "Haz", "col_easy": "Ve con calma en",
    "ics_download": "Añadir al calendario (.ics)",
    "print_pdf": "Imprimir / Guardar en PDF",
    "follow_title": "Tres preguntas para tus próximos cinco minutos",
    "receipt_title": "Recibo de cálculo (Calculation Receipt)",
    "r_ipchun": "Ipchun (立春)", "r_terms": "Términos mensuales (KST)", "r_pillars": "Cuatro pilares",
    "r_day_master": "Amo del día · estación", "r_lunar": "Fecha lunar coreana",
    "r_tst": "Tiempo solar verdadero", "r_engine": "Motor", "r_code": "Código del recibo",
}

_UI_PT = {
    "ten_sec": "Seu 2027 em dez segundos",
    "turns_at": "O ano vira",
    "widest": "A maior abertura",
    "pace": "Diminua o ritmo aqui",
    "first_move": "Faça isto primeiro",
    "months_title": "2027, mês a mês — Go · Watch · Hold",
    "col_month": "Mês", "col_dates": "Datas", "col_god": "Tronco do mês",
    "col_energy": "Energia", "col_verdict": "Veredito", "col_do": "Faça", "col_easy": "Pegue leve em",
    "ics_download": "Adicionar à agenda (.ics)",
    "print_pdf": "Imprimir / Salvar em PDF",
    "follow_title": "Três perguntas para os seus próximos cinco minutos",
    "receipt_title": "Recibo de cálculo (Calculation Receipt)",
    "r_ipchun": "Ipchun (立春)", "r_terms": "Termos mensais (KST)", "r_pillars": "Quatro pilares",
    "r_day_master": "Mestre do dia · estação", "r_lunar": "Data lunar coreana",
    "r_tst": "Tempo solar verdadeiro", "r_engine": "Motor", "r_code": "Código do recibo",
}

_UI_FR = {
    "ten_sec": "Votre 2027 en dix secondes",
    "turns_at": "L'année bascule",
    "widest": "La plus large ouverture",
    "pace": "Levez le pied ici",
    "first_move": "À faire d'abord",
    "months_title": "2027, mois par mois — Go · Watch · Hold",
    "col_month": "Mois", "col_dates": "Dates", "col_god": "Tige du mois",
    "col_energy": "Énergie", "col_verdict": "Verdict", "col_do": "À faire", "col_easy": "Soyez doux sur",
    "ics_download": "Ajouter au calendrier (.ics)",
    "print_pdf": "Imprimer / Enregistrer en PDF",
    "follow_title": "Trois questions à poser lors de vos cinq prochaines minutes",
    "receipt_title": "Reçu de calcul (Calculation Receipt)",
    "r_ipchun": "Ipchun (立春)", "r_terms": "Termes mensuels (KST)", "r_pillars": "Quatre piliers",
    "r_day_master": "Maître du jour · saison", "r_lunar": "Date lunaire coréenne",
    "r_tst": "Temps solaire vrai", "r_engine": "Moteur", "r_code": "Code du reçu",
}

_UI_TR = {
    "ten_sec": "2027'niz on saniyede",
    "turns_at": "Yıl döner",
    "widest": "En geniş açılım",
    "pace": "Burada yavaşla",
    "first_move": "İlk yapılacak",
    "months_title": "2027, ay ay — Go · Watch · Hold",
    "col_month": "Ay", "col_dates": "Tarihler", "col_god": "Ay gövdesi",
    "col_energy": "Enerji", "col_verdict": "Karar", "col_do": "Yap", "col_easy": "Zorlama",
    "ics_download": "Takvime ekle (.ics)",
    "print_pdf": "Yazdır / PDF olarak kaydet",
    "follow_title": "Sonraki beş dakikanıza getireceğiniz üç soru",
    "receipt_title": "Hesaplama makbuzu (Calculation Receipt)",
    "r_ipchun": "Ipchun (立春)", "r_terms": "Aylık terimler (KST)", "r_pillars": "Dört sütun",
    "r_day_master": "Gün ustası · mevsim", "r_lunar": "Kore ay takvimi",
    "r_tst": "Gerçek güneş zamanı", "r_engine": "Motor", "r_code": "Makbuz kodu",
}

_UI_ID = {
    "ten_sec": "2027 Anda dalam sepuluh detik",
    "turns_at": "Tahun berganti",
    "widest": "Pembukaan terlebar",
    "pace": "Pelankan di sini",
    "first_move": "Lakukan ini dulu",
    "months_title": "2027, bulan demi bulan — Go · Watch · Hold",
    "col_month": "Bulan", "col_dates": "Tanggal", "col_god": "Batang bulan",
    "col_energy": "Energi", "col_verdict": "Putusan", "col_do": "Lakukan", "col_easy": "Ringankan",
    "ics_download": "Tambahkan ke kalender (.ics)",
    "print_pdf": "Cetak / Simpan sebagai PDF",
    "follow_title": "Tiga pertanyaan untuk lima menit berikutnya",
    "receipt_title": "Tanda terima perhitungan (Calculation Receipt)",
    "r_ipchun": "Ipchun (立春)", "r_terms": "Istilah bulanan (KST)", "r_pillars": "Empat pilar",
    "r_day_master": "Penguasa hari · musim", "r_lunar": "Tanggal lunar Korea",
    "r_tst": "Waktu matahari sejati", "r_engine": "Mesin", "r_code": "Kode tanda terima",
}

_UI_DE = {
    "ten_sec": "Ihr 2027 in zehn Sekunden",
    "turns_at": "Das Jahr wendet sich",
    "widest": "Weiteste Öffnung",
    "pace": "Hier langsamer treten",
    "first_move": "Zuerst tun",
    "months_title": "2027, Monat für Monat — Go · Watch · Hold",
    "col_month": "Monat", "col_dates": "Daten", "col_god": "Monatsstamm",
    "col_energy": "Energie", "col_verdict": "Urteil", "col_do": "Tun", "col_easy": "Sanft sein mit",
    "ics_download": "Zum Kalender hinzufügen (.ics)",
    "print_pdf": "Drucken / Als PDF speichern",
    "follow_title": "Drei Fragen für Ihre nächsten fünf Minuten",
    "receipt_title": "Berechnungsbeleg (Calculation Receipt)",
    "r_ipchun": "Ipchun (立春)", "r_terms": "Monatsbegriffe (KST)", "r_pillars": "Vier Säulen",
    "r_day_master": "Tagesmeister · Jahreszeit", "r_lunar": "Koreanisches Monddatum",
    "r_tst": "Wahre Sonnenzeit", "r_engine": "Engine", "r_code": "Belegcode",
}

_UI_JA = {
    "ten_sec": "10秒でわかる2027年",
    "turns_at": "年の切り替わり",
    "widest": "最も開く月",
    "pace": "ここは歩調をゆるめる",
    "first_move": "まずやること",
    "months_title": "2027年 月別ガイド — Go · Watch · Hold",
    "col_month": "月", "col_dates": "期間", "col_god": "月干の通変星",
    "col_energy": "エネルギー", "col_verdict": "判定", "col_do": "すること", "col_easy": "控えること",
    "ics_download": "カレンダーに追加 (.ics)",
    "print_pdf": "印刷 / PDFとして保存",
    "follow_title": "次の5分で聞く3つの質問",
    "receipt_title": "計算レシート (Calculation Receipt)",
    "r_ipchun": "立春", "r_terms": "月の節入り（KST）", "r_pillars": "四柱",
    "r_day_master": "日主 · 季節", "r_lunar": "韓国旧暦", "r_tst": "真太陽時",
    "r_engine": "エンジン", "r_code": "レシートコード",
}

_UI_ZH = {
    "ten_sec": "十秒看懂你的2027",
    "turns_at": "年度轉換",
    "widest": "最寬的開門月",
    "pace": "此月放慢節奏",
    "first_move": "先做這件事",
    "months_title": "2027 逐月指南 — Go · Watch · Hold",
    "col_month": "月份", "col_dates": "日期", "col_god": "月干十神",
    "col_energy": "能量", "col_verdict": "判定", "col_do": "要做", "col_easy": "少做",
    "ics_download": "加入行事曆 (.ics)",
    "print_pdf": "列印 / 存成 PDF",
    "follow_title": "下次五分鐘要問的三個問題",
    "receipt_title": "計算收據 (Calculation Receipt)",
    "r_ipchun": "立春", "r_terms": "月節氣時刻（KST）", "r_pillars": "四柱",
    "r_day_master": "日主 · 季節", "r_lunar": "韓國農曆", "r_tst": "真太陽時",
    "r_engine": "引擎", "r_code": "收據代碼",
}

_UI_BY_LANG = {
    "en": _UI_EN, "ko": _UI_KO, "es": _UI_ES, "pt": _UI_PT, "fr": _UI_FR,
    "tr": _UI_TR, "id": _UI_ID, "de": _UI_DE, "ja": _UI_JA,
    "zh": _UI_ZH, "zh-hant": _UI_ZH, "zh-tw": _UI_ZH, "zh-hk": _UI_ZH,
}

_LANG_NAMES = {
    "english": "en", "korean": "ko", "spanish": "es", "português": "pt", "portuguese": "pt",
    "français": "fr", "french": "fr", "türkçe": "tr", "turkish": "tr",
    "indonesian": "id", "bahasa indonesia": "id", "deutsch": "de", "german": "de",
    "japanese": "ja", "日本語": "ja", "中文": "zh-hant", "繁體中文": "zh-hant",
    "traditional chinese": "zh-hant", "한국어": "ko", "español": "es",
}


def normalize_lang(raw: Any) -> str:
    """'English', 'KO', 'zh-Hant' → a short code we can look up; unknown → ''."""
    text = str(raw or "").strip().lower().replace("_", "-")
    if not text:
        return ""
    if text in _UI_BY_LANG:
        return text
    if text in _LANG_NAMES:
        return _LANG_NAMES[text]
    head = text.split("-")[0]
    if head in _UI_BY_LANG:
        return head
    return ""


def detect_lang(report: Optional[dict[str, Any]]) -> str:
    """The report's language code: the model's own 'lang', else Hangul → ko, else en."""
    report = report or {}
    given = normalize_lang(report.get("lang"))
    if given:
        return given
    text = " ".join(str(section.get("body") or "")
                    for section in (report.get("sections") or [])[:3])
    hangul = sum(1 for ch in text if "\uac00" <= ch <= "\ud7a3")
    if text and hangul / max(1, len(text)) > 0.2:
        return "ko"
    return "en"


def ui_labels(lang: Optional[str] = None) -> dict[str, str]:
    """UI labels for a report language, every missing key falling back to English."""
    code = normalize_lang(lang) or "en"
    merged = dict(_UI_EN)
    for key, value in _UI_BY_LANG.get(code, {}).items():
        merged[key] = value
    merged["lang"] = code
    return merged
