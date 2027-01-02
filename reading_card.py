"""The free chart's reader card — the short, popular reading a visitor meets first.

The instant chart (``POST /api/chart-preview``) used to open straight onto the
2027 teaser: a calculated but textbook line ("Fire is the element your chart
holds least, and the year leads with Fire"). The owner's note (2026-12-22 15:58)
was to write the reading the way the ones people share are written —

1. the verdict in the first breath, about *them*, never a chart tour;
2. the concrete 2027 month with a do and a don't;
3. one line short enough to screenshot and send to a friend.

Everything here is pure arithmetic on the chart ``saju.build_chart`` already drew:
the Day Master's stem and element, the Day branch (the spouse palace), the element
the chart lacks, the temperature it was born into, and the two 2027 months that
meet the Day branch. No model call, no cost, no invented fact — and the month's
dates stay sealed exactly as everywhere else on the free page: the card names the
month by its animal and season, never a calendar day.
"""

from __future__ import annotations

from typing import Any

import saju
import teaser2027

# ---------------------------------------------------------------------------
# The Day Master as an archetype — ten stems, ten ways a person stands
# ---------------------------------------------------------------------------
ARCHETYPE: dict[str, tuple[str, str]] = {
    "甲": ("THE TALL TREE", "grows straight up, and everyone shelters under it"),
    "乙": ("THE CLIMBING VINE", "finds the gap in the wall and gets through"),
    "丙": ("THE MIDDAY SUN", "warm, open, impossible to miss"),
    "丁": ("THE CANDLE FLAME", "a small steady light that warms whoever sits close"),
    "戊": ("THE MOUNTAIN", "unhurried, hard to move, and keeps every promise"),
    "己": ("THE GARDEN BED", "patient, practical, quietly making things grow"),
    "庚": ("COLD STEEL", "decisive, honest, blunter than it means to be"),
    "辛": ("THE CUT JEWEL", "precise, refined, quick to spot the one small flaw"),
    "壬": ("THE WIDE RIVER", "restless, resourceful, always somewhere downstream"),
    "癸": ("DEEP WATER", "quiet, absorbing, much deeper than it looks"),
}

# The verdict: one blunt, warm sentence about the Day Master, second person.
VERDICT: dict[str, str] = {
    "甲": "You're the one everyone leans on — and you learned early that asking for help costs more than carrying it.",
    "乙": "You get where you're going by going around — and the people who only saw the climb call it luck.",
    "丙": "You light up the room the moment you walk in — and spend the walk home wondering who actually saw you.",
    "丁": "You're a small steady flame that keeps one or two people warm — and you've been told your whole life that you're too quiet.",
    "戊": "You're the wall people hide behind in a storm — and nobody has ever asked who shields you.",
    "己": "You're the one who keeps everyone else growing — and you've been calling your own tiredness \u2018being responsible\u2019.",
    "庚": "You say the true thing a half-second before you soften it — and people remember your honesty like a bruise.",
    "辛": "You spot the one small flaw nobody else caught — usually in your own work, at 2 a.m.",
    "壬": "You're three moves ahead of everyone in the room — and bored the moment the plan is set.",
    "癸": "Everyone hands you their secrets — and not one of them has ever asked what you keep.",
}

# The chart's own twist on the verdict: the element it lacks, or one that fills
# it, or the temperature it was born into. One of them, never a list.
MISSING_TWIST: dict[str, str] = {
    "Fire": "Fire is 0 of your {n} characters: nobody ever taught you to ask to be seen, so you don't.",
    "Water": "Water is 0 of your {n}: you decide fast and feel it later, on your own.",
    "Wood": "Wood is 0 of your {n}: starting has always cost you more than everyone else in the room.",
    "Metal": "Metal is 0 of your {n}: you've never had a clean way to cut things off, so goodbyes drag.",
    "Earth": "Earth is 0 of your {n}: you can land anywhere and settle nowhere.",
}

DOMINANT_TWIST: dict[str, str] = {
    "Wood": "Wood fills {p}% of your chart: you're always starting something, and finishing is the part nobody sees.",
    "Fire": "Fire fills {p}% of your chart: you give off more heat than you know what to do with, and you've singed a few people on the way.",
    "Earth": "Earth fills {p}% of your chart: you carry other people's weight like furniture in your own house.",
    "Metal": "Metal fills {p}% of your chart: you hold yourself to a standard nobody else in the room can even see.",
    "Water": "Water fills {p}% of your chart: you absorb everyone's mood before you notice your own.",
}

CLIMATE_TWIST: dict[str, str] = {
    "cool": "Born in the cold half of the year with almost no Fire: you run on willpower, warm up slowly, and outlast people who started faster.",
    "dry": "Born into heat with almost no Water: you dry out under pressure, and you're the last to notice you need to stop.",
    "hot": "Born into summer with Fire everywhere: your answer to everything is \u2018more\u2019 — more speed, more heat.",
    "cold": "Born into winter with Water everywhere: you take everything in and give it back slowly.",
    "temperate": "Heat and water sit roughly in balance in your chart: you read a room quickly and rarely need carrying.",
}

# ---------------------------------------------------------------------------
# The three quick hits: how you think, how you love, your blind spot
# ---------------------------------------------------------------------------
THINK: dict[str, str] = {
    "甲": "Long-game brain. You decide once, plan in straight lines, and hate being rushed.",
    "乙": "You read the room before you read the memo. You win by the side door, not the head-on.",
    "丙": "You think out loud and in pictures — get someone talking and the answer arrives mid-sentence.",
    "丁": "You think in private, notice everything, and say only the ten per cent that matters.",
    "戊": "Slow to decide, impossible to move after. You'd rather sit with the doubt than promise too early.",
    "己": "Practical, patient, step by step — you're already planning around the obstacle while others argue with it.",
    "庚": "Straight lines only. You cut to the answer, skip the small talk, and then wonder why they look hurt.",
    "辛": "You think in fine print — details, taste, what is off by a hair. Your first draft beats most people's final.",
    "壬": "Ideas arrive faster than you can finish them; you're on the next thing before the last one lands.",
    "癸": "You think quietly, overnight. You understand a thing fully before you say a word about it.",
}

# The Day branch is the spouse palace — how you love, read from the ground you
# stand on (the same twelve pictures ``saju.BRANCH_PLAIN`` draws).
LOVE: dict[str, str] = {
    "子": "You love quietly and ask for almost nothing — and you vanish if someone comes on too loud.",
    "丑": "Slow to let anyone in, and then you never leave. You'd rather wait than be wrong about someone.",
    "寅": "You love with momentum — all in, first to say it — and you need someone who can keep up.",
    "卯": "Soft, quick, bending to keep the peace. You say yes with your whole heart and then quietly resent it.",
    "辰": "Adaptable and generous, holding back more than anyone guesses. You look after people first and tell them after.",
    "巳": "Cool outside, burning inside. People read you as aloof until you finally say it out loud.",
    "午": "Loud, open, warm — and you need to be looked at the way you look at them.",
    "未": "Soft on top, unmovable underneath. You'll put up with a great deal in silence, then end it in one sentence.",
    "申": "You flirt in puzzles and fall for competence. Someone has to out-think you to hold you.",
    "酉": "You love exactly — high standards, a long memory for small slights, and total loyalty once you have chosen.",
    "戌": "You're the loyal one: watchful, quiet, slow to forgive anyone who makes you look foolish.",
    "亥": "You give everything away and carry everyone's weather — and you need someone who lets you be the one looked after.",
}

BLIND: dict[str, str] = {
    "Fire": "You wait to be invited. Nobody is coming to hand you the spotlight — borrow someone else's nerve and ask.",
    "Water": "You don't sit with feelings. You solve, move on, and the feeling catches up with you two weeks later.",
    "Wood": "Starting is the hard part. You wait for the mood; the mood only comes after you start.",
    "Metal": "You don't know how to cut things off. Say no once, early, instead of yes and then silence.",
    "Earth": "You drift. Roots — a routine, a place, one person — are something you have to choose on purpose.",
}

# The screenshot line: eight to sixteen words, the place the stem presses.
ONE_LINER: dict[str, str] = {
    "甲": "You've been the shade everyone stands under, and nobody has asked who shades the tree.",
    "乙": "You don't break on the way up — you go around, and nobody counts the walls.",
    "丙": "Everyone finds their way home by you. You're the last to notice you went out.",
    "丁": "They call you quiet. You're just the only light that stays on.",
    "戊": "You keep every promise you make — except the ones to yourself.",
    "己": "You grew everyone around you. Nobody ever asked what you were planting for.",
    "庚": "You've been told you're too much by people who meant you were too honest.",
    "辛": "You see the flaw everyone missed — and it's usually the one nobody else sees in you.",
    "壬": "You're always three steps downstream — nobody has caught up to ask how you feel.",
    "癸": "Everyone tells you their secrets. Not one of them has heard yours.",
}

# 2027 in one sentence, by the year stem's ten god against the Day Master.
YEAR_TAKE: dict[str, str] = {
    "비견": "2027 puts your own name on things — go in with your own people, on your own terms.",
    "겁재": "2027 is shared money and shared credit — split it in writing before you start, not after.",
    "식신": "2027 pays for the thing you make without trying — the skill that has always felt too easy to charge for.",
    "상관": "2027 makes you say the thing nobody else will. Great for the work; louder than you planned in the meeting.",
    "편재": "2027 moves money through people and motion — answer the message you've been leaving on read.",
    "정재": "2027 rewards the boring thing done steadily: salary, saving, the same good habit.",
    "편인": "2027 is an odd-idea year — a side door, a strange study, a plan you'd be embarrassed to say out loud. Follow it quietly.",
    "정인": "2027 backs you with a document, a mentor, a credential — get the paperwork in early.",
    "편관": "2027 puts the pressure on — a deadline, a test of nerve. You are at your best when someone turns up the heat.",
    "정관": "2027 asks you to do it properly — a title, a rule, a name you'd be proud to sign. Say yes to the role.",
}

# The two 2027 moves: the month that presses, and the month that opens.
# Each is a do and a don't, named by the way the month meets the Day branch.
PACE_ADVICE: dict[str, tuple[str, str]] = {
    "clash": ("Go slow, keep plans loose, and choose each word on purpose.",
              "Sign, send or reply in the heat — anything with money or a name on it can wait three days."),
    "punishment": ("Name the knot the moment you feel it, once, calmly.",
                   "Referee the same argument twice — it will arrive again in a new costume."),
    "harm": ("Say the small thing early, before it wears a groove.",
             "Let the little rubbing go unspoken until it becomes the whole mood."),
    "same branch": ("Once, slowly, and then leave it alone.",
                    "Repeat it to make it louder — the same note struck again only rings harder."),
}
OPEN_ADVICE: dict[str, tuple[str, str]] = {
    "six-combination": ("Make the ask: send the message, book the flight, say the true sentence.",
                        "Hold off for a better moment — this door closes with the month."),
    "trine": ("Ask for the introduction — the third piece that completes this is a person.",
              "Try to do it alone; this door only opens with a third."),
}

PACE_ORDER = ("clash", "punishment", "harm", "same branch")
OPEN_ORDER = ("six-combination", "trine")

MOVES_NOTE = ("Exact dates stay sealed \u2014 they open in the 5-minute reading with the rest of your 2027.")


def _kinds(relations: list[str] | None) -> list[str]:
    """Which branch meetings a month's relation strings carry (clash, trine, ...)."""
    found: list[str] = []
    for needle, kind in (("same branch", "same branch"), ("clash", "clash"),
                         ("six-combination", "six-combination"), ("harm", "harm"),
                         ("punishment", "punishment"), ("trine", "trine")):
        if any(needle in item for item in (relations or [])):
            found.append(kind)
    return found


def _twist(chart: dict[str, Any]) -> str:
    """One chart-specific second sentence: what is missing, what fills it, or the climate."""
    counts = chart.get("elements") or {}
    total = sum(counts.values()) or 1
    missing = chart.get("missing_elements") or []
    if missing and missing[0] in MISSING_TWIST:
        return MISSING_TWIST[missing[0]].format(n=total)
    dominant = chart.get("dominant_element") or ""
    percent = (chart.get("element_percent") or {}).get(dominant, 0)
    if dominant in DOMINANT_TWIST and percent >= 35:
        return DOMINANT_TWIST[dominant].format(p=round(percent))
    try:
        bias = saju.climate(chart).get("bias") or "temperate"
    except Exception:  # a chart too short to read a season: the balanced line still stands
        bias = "temperate"
    return CLIMATE_TWIST.get(bias, CLIMATE_TWIST["temperate"])


def _move(tone: str, month: dict[str, Any], advice: dict[str, tuple[str, str]],
          order: tuple[str, ...], supplies: list[str] | None = None) -> dict[str, str]:
    kinds = [kind for kind in order if kind in _kinds(month.get("day_relations") or [])]
    do, dont = advice[kinds[0]] if kinds else ("Go gently and keep the door open.",
                                                 "Force the pace of the month.")
    when = f"{month.get('animal', '')} month \u00b7 {(month.get('season') or '2027').strip()} 2027"
    item = {"tone": tone, "tag": "Pace" if tone == "pace" else "Move",
            "when": when, "do": do, "dont": dont}
    if supplies:
        item["brings"] = ", ".join(supplies)
    return item


def build_reading(chart: dict[str, Any], year: int = 2027) -> dict[str, Any]:
    """The reader card for the free instant chart. Pure arithmetic, no model call.

    Returns the verdict, three quick hits, the screenshot line, the year in one
    sentence, and the two calculated 2027 moves (the month that presses and the
    month that opens) with a do and a don't for each. Never a calendar date.
    """
    dm = chart.get("day_master") or {}
    stem = dm.get("stem") or ""
    element = dm.get("element") or ""
    day = (chart.get("pillars") or {}).get("day") or {}
    branch = day.get("branch") or ""
    counts = chart.get("elements") or {}
    total = sum(counts.values()) or 1

    name, tag = ARCHETYPE.get(stem, ("THE DAY MASTER", "carries their own weather"))
    verdict = " ".join(part for part in (VERDICT.get(stem, ""), _twist(chart)) if part).strip()

    # What the blind-spot hit is about: the element with the least presence that the
    # verdict's twist did not already spend — the missing element speaks in the
    # verdict, and the thinnest of the rest answers the blind spot, so the card
    # never says the same thing twice.
    missing = chart.get("missing_elements") or []
    thin = missing[0] if missing else (chart.get("weakest_element") or "Fire")
    if missing:
        left = {e: counts.get(e, 0) for e in saju.ELEMENTS if e not in missing}
        if left:
            thin = min(saju.ELEMENTS, key=lambda e: (left.get(e, 1), saju.ELEMENTS.index(e))
                       if e in left else (99, 99))
    hits = [
        {"label": "How you think", "text": THINK.get(stem, "You think in your own order, and it works for you.")},
        {"label": "How you love", "text": LOVE.get(branch, "You love on your own terms, and slowly.")},
        {"label": "Your blind spot", "text": BLIND.get(thin, "You overlook what comes easily to you.")},
    ]

    try:
        s = saju.sewoon(year, chart)
        god_ko = (s.get("ten_god") or {}).get("korean") or ""
        theme = (s.get('theme') or '').replace('the ', '').replace(' year', '')
        year_label = f"{year} \u00b7 {s.get('hanja', '')} {theme}".strip()
        year_take = YEAR_TAKE.get(god_ko, "")
    except Exception:  # a chart the year cannot be read against keeps the year card empty
        year_label, year_take = "", ""

    moves: list[dict[str, str]] = []
    try:
        notes = saju.pattern_notes(chart, year)
    except Exception:
        notes = {}
    pacing = notes.get("pacing")
    opening = notes.get("opening")
    if pacing:
        moves.append(_move("pace", pacing, PACE_ADVICE, PACE_ORDER))
    if opening:
        moves.append(_move("go", opening, OPEN_ADVICE, OPEN_ORDER,
                           supplies=opening.get("supplies") or None))

    # The card is drawn as a printed leaf: its accent, seal and five-element
    # band all come from the Day Master the reading was opened on. Pure chart
    # arithmetic again — the same counts the chart below already shows.
    percents = chart.get("element_percent") or {}
    elements = [
        {
            "name": element_name,
            "hanja": saju.ELEMENT_HANJA.get(element_name, ""),
            "count": int(counts.get(element_name, 0) or 0),
            "percent": float(percents.get(element_name, 0.0) or 0.0),
        }
        for element_name in saju.ELEMENTS
    ]

    return {
        "eyebrow": "Your reading \u00b7 the short version",
        "archetype": name,
        "archetype_tag": tag,
        "badge": f"{dm.get('hanja', '')} {dm.get('roman', '')} \u00b7 {dm.get('yin_yang', '')} {element}".strip(),
        "verdict": verdict,
        "hits": hits,
        "one_liner": ONE_LINER.get(stem, ""),
        "one_liner_label": "The line worth screenshotting",
        "year": {"label": year_label, "take": year_take},
        "moves": moves,
        "moves_label": f"{year} \u00b7 what to do with it",
        "moves_note": MOVES_NOTE,
        "characters": total,
        "thin_element": thin,
        "element": element,
        "seal": dm.get("hanja") or "",
        "elements": elements,
    }


# The focus a visitor chose (shelf card / focus chip) prefixes the free-reveal
# eyebrow: "Your free 2027 love reveal". Other concerns keep the plain eyebrow.
CONCERN_REVEAL_WORD: dict[str, str] = {
    "love": "love ",
    "career": "career ",
    "wealth": "wealth ",
    "health": "health ",
}


def build_free_reveal(chart: dict[str, Any], year: int = 2027) -> dict[str, Any]:
    """The free cut (2026-12-29): one core line and the elements, nothing more.

    The owner's call — free shows only (1) the core temperament in one line (the
    Day Master and the strongest / missing element) and (2) the one decisive 2027
    month the page fills from ``teaser2027.free_month``. The three hits, the
    screenshot line, the two moves and the year sentence are no longer sent: the
    12-month Go / Watch / Hold, love timing, the career turn and the charm sit
    behind the $4.99 door. Pure arithmetic on the chart, no model call, no date.
    """
    dm = chart.get("day_master") or {}
    stem = dm.get("stem") or ""
    element = dm.get("element") or ""
    counts = chart.get("elements") or {}
    total = sum(counts.values()) or 1
    percents = chart.get("element_percent") or {}
    name, tag = ARCHETYPE.get(stem, ("THE DAY MASTER", "carries their own weather"))
    dominant = chart.get("dominant_element") or ""
    missing = chart.get("missing_elements") or []
    thin = missing[0] if missing else (chart.get("weakest_element") or "")
    strong_pct = round(float(percents.get(dominant, 0) or 0))
    strong_count = int(counts.get(dominant, 0) or 0)
    thin_count = int(counts.get(thin, 0) or 0)
    strong_hanja = saju.ELEMENT_HANJA.get(dominant, "")
    thin_hanja = saju.ELEMENT_HANJA.get(thin, "")
    if missing:
        tail = f"Missing: {thin_hanja} {thin} (0 of {total})".strip()
    else:
        tail = f"Thinnest: {thin_hanja} {thin} ({thin_count} of {total})".strip()
    element_line = f"Strongest: {strong_hanja} {dominant} ({strong_pct}%) \u00b7 {tail}".strip()
    elements = [
        {
            "name": element_name,
            "hanja": saju.ELEMENT_HANJA.get(element_name, ""),
            "count": int(counts.get(element_name, 0) or 0),
            "percent": float(percents.get(element_name, 0.0) or 0.0),
        }
        for element_name in saju.ELEMENTS
    ]
    # The eyebrow speaks the focus the visitor chose (the question shelf card
    # sets concern=love / wealth / career / health before the first date is
    # typed); the rest of the free reveal is the same one line + one month.
    concern = (chart.get("input") or {}).get("concern") or "general"
    eyebrow = f"Your free {year} {CONCERN_REVEAL_WORD.get(concern, '')}reveal".replace("  ", " ")
    return {
        "eyebrow": eyebrow,
        "archetype": name,
        "archetype_tag": tag,
        "badge": f"{dm.get('hanja', '')} {dm.get('roman', '')} \u00b7 {dm.get('yin_yang', '')} {element}".strip(),
        "core_line": VERDICT.get(stem, "You carry your own weather, and it has kept you upright."),
        "element_line": element_line,
        "strongest": {"name": dominant, "hanja": strong_hanja, "percent": strong_pct,
                      "count": strong_count},
        "missing": ({"name": thin, "hanja": thin_hanja, "count": thin_count,
                     "total": total} if missing else None),
        "thin_element": thin,
        "characters": total,
        "element": element,
        "seal": dm.get("hanja") or "",
        "elements": elements,
        "month": None,
        "marks": build_marks(chart),
    }


# ---------------------------------------------------------------------------
# Your chart in the old Korean words (2027-01-02 18:00)
# ---------------------------------------------------------------------------
# The owner's note (01-02 16:30): an unfamiliar term in hanja is itself the
# curiosity — it reads as the real old Korean saju — as long as the plain
# meaning sits right beside it. So the free card names at most two marks the
# chart actually carries, each from the engine's own tables, each with a
# one-line meaning: a symbolic star (桃花 · 驛馬 · 華蓋, saju.symbolic_stars)
# when one falls on the chart, else the Day Master 日主, and 用神 (yongsin,
# saju.yongsin) always. No star is invented for a chart that carries none, no
# month or date is named, and nothing here goes past the free cut.
PALACE_WORD = {"year": "Year", "month": "Month", "day": "Day", "hour": "Hour"}


def _palace_words(pillars: list[str]) -> str:
    """"Day" · "Month and Day" · "Year, Month and Day" — the pillars a star sits on."""
    words = [PALACE_WORD[key] for key in pillars if key in PALACE_WORD]
    if len(words) <= 1:
        return "".join(words)
    if len(words) == 2:
        return f"{words[0]} and {words[1]}"
    return ", ".join(words[:-1]) + f" and {words[-1]}"


# The phone line of each star: the same meaning said in half the words, so the
# whole old-Korean-words note sits inside the 390x844 first screen under the
# $4.99 door (2027-01-02 22:30). Desktop keeps the fuller sentence in `line`.
STAR_SHORT = {
    "peach": "social ease, magnetism",
    "horse": "travel, moves, a changing address",
    "canopy": "craft, study, an inner life",
    "void": "what sits there is felt less directly",
}


def _short_palaces(pillars: list[str]) -> str:
    """"Day" · "Month & Day" · "Year, Month & Day" — compact, for the phone line."""
    words = [PALACE_WORD[key] for key in pillars if key in PALACE_WORD]
    if not words:
        return ""
    if len(words) == 1:
        return words[0]
    return ", ".join(words[:-1]) + f" & {words[-1]}"


def build_marks(chart: dict[str, Any]) -> list[dict[str, str]]:
    """The chart's old Korean terms — one star and 用神, or 日主 and 用神.

    Every mark comes from the calculated chart: ``saju.symbolic_stars`` for a
    桃花 / 驛馬 / 華蓋 star that really falls on a pillar, ``saju.yongsin`` for
    the balancing element, the Day Master for 日主. Two at most, and never a
    term the chart does not carry.
    """
    marks: list[dict[str, str]] = []
    try:
        stars = saju.symbolic_stars(chart).get("stars") or []
    except Exception:  # a chart too short to read the stars: no star mark
        stars = []
    if stars:
        star = stars[0]
        copy = saju.STAR_COPY.get(star.get("key") or "", {})
        pillars = [key for key in (star.get("pillars") or []) if key in PALACE_WORD]
        word = "branch" if len(pillars) <= 1 else "branches"
        english = star.get("english") or copy.get("english", "")
        korean = star.get("korean") or copy.get("korean", "")
        meaning = copy.get('meaning') or star.get('meaning', '')
        short = STAR_SHORT.get(star.get("key") or "") or meaning
        short_where = _short_palaces(pillars)
        marks.append({
            "key": star.get("key") or "",
            "hanja": star.get("hanja") or copy.get("hanja", ""),
            "korean": korean,
            "name": f"{english} · {korean}".strip(),
            "line": (f"In your {_palace_words(pillars)} {word} ({star.get('branch', '')}) — "
                     f"{meaning}.").strip(),
            "phone": (f"{short_where} ({star.get('branch', '')}) — {short}.").strip() if short_where
                     else f"{short}.".strip(),
        })
    if not marks:
        dm = chart.get("day_master") or {}
        marks.append({
            "key": "ilju",
            "hanja": "日主",
            "korean": "일주",
            "name": "Day Master · 일주",
            "line": (f"{dm.get('hanja', '')} {dm.get('roman', '')} — "
                     "the self every line of this chart is read from.").strip(),
            "phone": (f"{dm.get('hanja', '')} {dm.get('roman', '')} — "
                      "the self the whole chart is read from.").strip(),
        })
    try:
        balance = saju.yongsin(chart) or {}
        element = balance.get("primary") or ""
        if element in saju.ELEMENT_HANJA:
            marks.append({
                "key": "yongsin",
                "hanja": "用神",
                "korean": "용신",
                "name": "Yongsin · 용신",
                "line": f"{saju.ELEMENT_HANJA[element]} {element} — the element that balances your chart.",
                "phone": f"{saju.ELEMENT_HANJA[element]} {element} — the element that balances you.",
            })
    except Exception:  # a chart with no balance to read keeps the one mark it has
        pass
    return marks[:2]


# ---------------------------------------------------------------------------
# The 1:1 closing (2027-01-02): three lines in a reader's own voice
# ---------------------------------------------------------------------------
# Both sales that ever landed on this service came from the same three lines a
# reader sends after looking at a chart: (1) the Day Master and how strong it
# stands, with the element the chart holds most and the one it holds least,
# (2) the one decisive 2027 month, (3) what the full reading opens. The card
# above already draws the core line, the element line and the month block; this
# closing is the same calculated facts handed over the way a person would say
# them — ``saju.strength`` for the Day Master, ``saju.decisive_month`` for the
# month. No new month, no date, no claim the engine did not make.
CLOSING_MONTH_WHY = {
    "opening": "the door your year leaves unlocked",
    "pacing": "the month that asks the most, so pace it rather than fear it",
    "carry": "it supplies the {thin} your chart is short of",
    "plain": "the month the whole year leans on",
}


def _closing_month_kind(month: dict[str, Any] | None) -> str:
    """How the decisive month meets the chart: a door, a pace, or a supply.

    The same rule ``saju.decisive_month`` picks by — an opening (combination or
    trine), else a pacing (clash, harm, punishment, the same branch), else the
    month that supplies the element the chart holds least.
    """
    if not month:
        return "plain"
    relations = month.get("day_relations") or []
    if any(word in relation for relation in relations for word in saju.OPENING_RELATIONS):
        return "opening"
    if any(word in relation for relation in relations for word in saju.PACING_RELATIONS):
        return "pacing"
    if month.get("supplies"):
        return "carry"
    return "plain"


def build_closing(chart: dict[str, Any], reveal: dict[str, Any] | None = None,
                  year: int = 2027) -> dict[str, Any]:
    """The 1:1 closing (2027-01-02): three lines from the calculated chart.

    Line 1 — the Day Master and how strong it stands (``saju.strength``: the
    support / oppose count), the strongest element and the one the chart lacks
    or holds thinnest.
    Line 2 — the one decisive 2027 month (``saju.decisive_month``, the same
    month ``teaser2027.free_month`` names above it) and how it meets the chart.
    Line 3 — what the $4.99 reading opens, in one sentence (static copy).
    Never a calendar date, never a second month, never a promise.
    """
    reveal = reveal if reveal is not None else build_free_reveal(chart, year)
    dm = chart.get("day_master") or {}
    hanja = dm.get("hanja") or ""
    roman = dm.get("roman") or ""
    element = dm.get("element") or ""
    yinyang = dm.get("yin_yang") or ""
    made = saju.strength(chart)
    bias = made.get("bias") or ""
    support = int(made.get("support") or 0)
    oppose = int(made.get("oppose") or 0)
    strong = reveal.get("strongest") or {}
    strong_name = strong.get("name") or chart.get("dominant_element") or ""
    strong_pct = int(round(float(strong.get("percent") or 0)))
    thin = reveal.get("thin_element") or ""
    if reveal.get("missing"):
        snag = f"{thin} is missing"
    else:
        counts = chart.get("elements") or {}
        thin_count = int(counts.get(thin, 0) or 0)
        total = int(reveal.get("characters") or sum(counts.values()) or 0)
        snag = f"{thin} is thinnest ({thin_count} of {total})"
    lines: list[str] = [
        (f"{hanja} {roman}, {yinyang} {element} — a {bias} Day Master "
         f"({support} for you, {oppose} against). "
         f"{strong_name} at {strong_pct}% is the strongest; {snag}.").strip(),
    ]
    month = saju.decisive_month(chart, year)
    if month:
        why = CLOSING_MONTH_WHY[_closing_month_kind(month)].format(thin=thin)
        season = teaser2027.SEASON_WORD.get(month.get("season") or "", "") or (month.get("season") or "")
        lines.append(
            (f"{year} turns on the {month.get('animal', '')} ({month.get('hanja', '')}) month "
             f"in {season} — {why}.").strip()
        )
    lines.append(
        "The other eleven months, love and money timing, your talisman — "
        "that is what the five minutes are for."
    )
    return {"lines": lines}


def build_pair_reveal(compat: dict[str, Any], year: int = 2027) -> dict[str, Any]:
    """The couple's free reveal (12-29 evening): core line + one month, nothing more.

    The same cut the solo card got in the afternoon, for two charts: free shows
    only (1) the pair's core line — the two Day Masters and how they meet, the
    engine's own couple line (``day_line``) under the two archetypes — and
    (2) the ONE decisive 2027 month the page fills from
    ``teaser2027.pair_free_month``. The one-line insight, the spouse-palace
    knot, the facts and the harmony figure are not sent: what the $4.99 reading
    opens sits behind the four locked preview rows on the page.
    """
    people = compat.get("people") or {}
    a = people.get("a") or {}
    b = people.get("b") or {}
    dm_a, dm_b = a.get("day_master") or {}, b.get("day_master") or {}
    name_a, tag_a = ARCHETYPE.get(dm_a.get("stem") or "", ("THE DAY MASTER", "carries their own weather"))
    name_b, tag_b = ARCHETYPE.get(dm_b.get("stem") or "", ("THE DAY MASTER", "carries their own weather"))
    badge_a = f"{dm_a.get('hanja', '')} {dm_a.get('roman', '')}".strip()
    badge_b = f"{dm_b.get('hanja', '')} {dm_b.get('roman', '')}".strip()
    el_a = f"{dm_a.get('yin_yang', '')} {dm_a.get('element', '')}".strip()
    el_b = f"{dm_b.get('yin_yang', '')} {dm_b.get('element', '')}".strip()
    return {
        "eyebrow": f"The two of you \u00b7 free {year} reveal",
        "archetype": f"{name_a} \u00d7 {name_b}",
        "archetype_tag": f"{tag_a} \u00d7 {tag_b}",
        "badge": f"{badge_a} \u00d7 {badge_b} \u00b7 {el_a} \u00d7 {el_b}".strip(),
        "core_line": compat.get("day_line") or "",
        "element": dm_a.get("element") or "",
        "seal": dm_a.get("hanja") or "",
        "month": None,
    }


# ---------------------------------------------------------------------------
# The couple's 1:1 closing (2027-01-02): the same three lines, said to two
# ---------------------------------------------------------------------------
# The solo card's three lines (build_closing) are what both sales that landed
# answered to: the Day Master and how strong it stands, the one decisive 2027
# month, what the reading opens. The couple card gets the same note about two
# charts — (1) the two Day Masters and how they meet (the stem relation, each
# person's saju.strength, and the Day branches, the spouse palaces), (2) the one
# 2027 month both charts share (teaser2027.pair_free_month, the same month the
# block above names) with how each chart meets it, and (3) what the reading for
# two opens. Pure engine facts: saju.strength, compat.day_master/day_branch and
# the shared month's own day_relations/supplies. Never a date, never a second
# month, and the same two dates always give the same three lines.
PAIR_STEM_MEETING = {
    "combine": "your stems combine (天干合 {hanja}) into {element}",
    "clash": "your stems clash (天干沖 {hanja})",
    "same": "both stems are {element}",
    "a_generates_b": "your stem feeds theirs ({a} → {b})",
    "b_generates_a": "their stem feeds yours ({b} → {a})",
    "a_controls_b": "your stem presses on theirs ({a} → {b})",
    "b_controls_a": "their stem presses on yours ({b} → {a})",
}

PAIR_BRANCH_MEETING = {
    "six-combination": "your Day branches {a} and {b} form a six-combination (六合)",
    "trine": "your Day branches {a} and {b} share a trine (三合)",
    "directional": "your Day branches {a} and {b} share a directional combination (方合)",
    "same": "both Day branches are {a} (伏吟)",
    "clash": "your Day branches {a} and {b} clash (沖)",
    "punishment": "your Day branches {a} and {b} punish (刑)",
    "harm": "your Day branches {a} and {b} rub (害)",
    "neutral": "nothing pulls between your Day branches {a} and {b}",
}

PAIR_CLOSING_OPENS = (
    "Both 2027 calendars, marriage and reunion timing, the knot you repeat, "
    "your talisman — what the five minutes for two are for."
)


def _pair_strength_clause(chart_a: dict[str, Any] | None, chart_b: dict[str, Any] | None) -> str:
    """“both strong Day Masters” / “a strong Day Master and a weak one” — saju.strength only."""
    if not chart_a or not chart_b:
        return ""
    try:
        bias_a = saju.strength(chart_a).get("bias") or ""
        bias_b = saju.strength(chart_b).get("bias") or ""
    except Exception:  # a chart too short to weigh keeps the closing without the strength clause
        return ""
    if not bias_a or not bias_b:
        return ""
    if bias_a == bias_b:
        return f"both {bias_a} Day Masters"
    return f"a {bias_a} Day Master and a {bias_b} one"


def _pair_month_item(chart: dict[str, Any] | None, year: int, hanja: str) -> dict[str, Any] | None:
    """The shared month as this one chart meets it (``saju.sewoon_months``), by its hanja."""
    if not chart or not hanja:
        return None
    try:
        for item in saju.sewoon_months(year, chart):
            if item.get("hanja") == hanja:
                return item
    except Exception:
        return None
    return None


def _pair_month_side(item: dict[str, Any] | None, possessive: str) -> str:
    """What the shared month hands one chart, as a short noun phrase — no date."""
    if not item:
        return ""
    for relation in item.get("day_relations") or []:
        if "six-combination" in relation:
            return f"a six-combination (六合) on {possessive} Day branch"
        if "trine affinity" in relation:
            element = relation.split(" trine")[0].strip()
            return f"a {element} trine on {possessive} Day branch"
        if "clash" in relation:
            return f"a clash on {possessive} Day branch"
        if "punishment" in relation:
            return f"a punishment (刑) on {possessive} Day branch"
        if "harm" in relation:
            return f"a harm (害) on {possessive} Day branch"
        if "same branch" in relation:
            return f"a doubled {possessive} Day branch"
    supplies = item.get("supplies") or []
    if supplies:
        return f"the {supplies[0]} {possessive} chart is thin in"
    return ""


def build_pair_closing(compat: dict[str, Any], chart_a: dict[str, Any] | None = None,
                       chart_b: dict[str, Any] | None = None,
                       year: int = 2027) -> dict[str, Any]:
    """The couple's 1:1 closing (2027-01-02): three lines from the two calculated charts.

    Line 1 — the two Day Masters and how they meet: each one's ``saju.strength``
    bias, the stem relation (``compat.day_master``: combine, clash, feed, press)
    and the Day-branch relation (``compat.day_branch``: 六合, 三合, 沖, 刑, 害 ...).
    Line 2 — the one 2027 month both charts share (``teaser2027.pair_free_month``,
    the same month the block above names) and how each chart meets it
    (``saju.sewoon_months``: a trine, a six-combination, or the element it is
    thin in).
    Line 3 — what the reading for two opens (static copy).
    Never a calendar date, never a second month, never a promise.
    """
    people = compat.get("people") or {}
    dm_a = (people.get("a") or {}).get("day_master") or {}
    dm_b = (people.get("b") or {}).get("day_master") or {}
    stems = compat.get("day_master") or {}
    branches = compat.get("day_branch") or {}
    who_a = f"{dm_a.get('hanja', '')} {dm_a.get('roman', '')}".strip()
    who_b = f"{dm_b.get('hanja', '')} {dm_b.get('roman', '')}".strip()
    head = f"{who_a} and {who_b}"
    strength = _pair_strength_clause(chart_a, chart_b)
    if strength:
        head = f"{head} — {strength}"

    stem_kind = stems.get("kind") or ""
    stem_line = ""
    if stem_kind in PAIR_STEM_MEETING:
        element_a = saju.STEM_ELEMENT.get(stems.get("a") or dm_a.get("stem") or "", dm_a.get("element", ""))
        element_b = saju.STEM_ELEMENT.get(stems.get("b") or dm_b.get("stem") or "", dm_b.get("element", ""))
        made = (saju.STEM_COMBINE_ELEMENT.get(stems.get("a") or "", "") if stem_kind == "combine"
                else element_a)
        stem_line = PAIR_STEM_MEETING[stem_kind].format(
            hanja=stems.get("hanja") or f"{stems.get('a', '')}{stems.get('b', '')}",
            element=made, a=element_a, b=element_b)
    branch_kind = branches.get("kind") or ""
    branch_line = ""
    if branch_kind in PAIR_BRANCH_MEETING:
        branch_line = PAIR_BRANCH_MEETING[branch_kind].format(
            a=branches.get("a") or "", b=branches.get("b") or "")
    meeting = ", and ".join(part for part in (stem_line, branch_line) if part)
    if meeting:
        meeting = meeting[0].upper() + meeting[1:]
        line1 = f"{head}. {meeting}."
    else:
        line1 = f"{head}."

    month = teaser2027.pair_free_month(compat, year)
    kind = month.get("kind") or ""
    animal = month.get("animal") or ""
    hanja = month.get("hanja") or ""
    season = month.get("season") or ""
    if kind == "opening" and animal:
        side_a = _pair_month_side(_pair_month_item(chart_a, year, hanja), "your")
        side_b = _pair_month_side(_pair_month_item(chart_b, year, hanja), "their")
        detail = ""
        if side_a and side_b:
            detail = f": {side_a}, and {side_b}"
        elif side_a or side_b:
            detail = f": {side_a or side_b}"
        line2 = (f"{year} turns on the {animal} ({hanja}) month in {season} — the door both "
                 f"charts open at once{detail}.")
    elif kind == "pacing" and animal:
        line2 = (f"{year} turns on the {animal} ({hanja}) month in {season} — the month that asks "
                 "the most of both of you: pace it, do not fear it.")
    else:
        line2 = (f"No single {year} month meets both charts at once — the year is read month by "
                 "month for each of you.")

    return {"lines": [line1, line2, PAIR_CLOSING_OPENS]}
