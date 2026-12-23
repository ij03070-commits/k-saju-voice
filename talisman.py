"""The 2027 talisman — the gift the paid five minutes end on.

A 부적 (bujeok) is the Korean paper charm a person carries: cinnabar (朱砂)
brushed on golden paper (괴황지), a seal pressed into it, one wish written out by
hand. This service makes one from the chart instead of from a temple, and only
after a full paid reading: the free minute shows what is waiting, the five
minutes earn it.

What it says, and nothing else: the painted charm — the seven stars of the Big
Dipper, the charm's own seals and the brushwork — with the buyer's Day Master cut
into a red seal at its foot, and the chart's reading kept to the English small
print: the Day Master's picture, the 2027 month the chart opens in, one warm
sentence, the five elements, the brand line and the address. What it never says:
the birth date, the birth hour, the four pillars or the name. A talisman someone
photographs and sends to a friend has to be safe for a stranger to see.

It is a gift, not a product: no price appears on it, and the same chart always
makes the same talisman.
"""

from __future__ import annotations

from typing import Any, Optional

import saju

# The four wishes a charm can be cut for. A Korean 부적 is bought for a purpose —
# a bond, money, an exam, a quiet year — and the sheet says which one it was cut
# for: the wish's own character pressed into a second seal, and its name written
# in English at the foot of the painting. The chart still decides everything else
# (the day master's seal, the month it breathes in, the sheet it is printed on),
# so two people who choose the same wish still keep two different charms.
#
# Written as a gift, never as a promise: no outcome is claimed, no fear is sold.
WISH_TYPES = {
    "love": {
        "key": "love", "emoji": "💖", "title": "Eternal Love & Bond",
        "hanja": "緣", "korean": "인연",
        "intent": "For a bond that stays warm through every season.",
    },
    "wealth": {
        "key": "wealth", "emoji": "💰", "title": "Wealth & Opportunity",
        "hanja": "財", "korean": "재물",
        "intent": "For doors to open where the work is honest.",
    },
    "success": {
        "key": "success", "emoji": "🎯", "title": "Exam & Career Triumph",
        "hanja": "成", "korean": "성취",
        "intent": "For the effort to land where it is aimed.",
    },
    "protection": {
        "key": "protection", "emoji": "🛡️", "title": "Protection & Peace",
        "hanja": "安", "korean": "평안",
        "intent": "For a year that passes quietly at your door.",
    },
    "blessing": {
        "key": "blessing", "emoji": "✨", "title": "Overall Peace & Blessing",
        "hanja": "福", "korean": "만사형통",
        "intent": "For a gentle, steady year across all of life.",
    },
}
WISH_TYPE_ORDER = ("love", "wealth", "success", "protection", "blessing")
DEFAULT_WISH_TYPE = "love"


def wish_type(raw: Optional[str]) -> str:
    """The chosen purpose, or the bond — the one the couple set is cut for first."""
    key = str(raw or "").strip().lower()
    return key if key in WISH_TYPES else DEFAULT_WISH_TYPE


def wish_type_list() -> list[dict[str, str]]:
    """The four purposes, in the order a buyer is offered them."""
    return [dict(WISH_TYPES[key]) for key in WISH_TYPE_ORDER]


# The line the whole service signs off on.
BRAND_LINE = "Your warm friend, looking ahead to a brighter future."

# What the talisman is, said small at the bottom: the difference, and the limit.
KIND_LINE = "선한 사주 · kind saju"
LEGAL_LINE = "AI K-Saju · for reflection, not advice"

# The service's own address, when the request does not carry one.
DEFAULT_SITE = "k-saju-voice.onrender.com"

# The four paintings a charm can be: one per wish, not one per element. A
# Korean 부적 is cut for a purpose before it is cut for a person, and the sheet
# shows it — a love charm's two ribbons knotted into a tassel, a wealth charm's
# treasure vase, a success charm's blade of peaks, a protection charm's Dipper
# over a thunder-gate. tools/make_talisman_wishes.py paints and ships them.
WISH_ART = {
    "love": "/static/talisman-wish-love.webp",
    "wealth": "/static/talisman-wish-wealth.webp",
    "success": "/static/talisman-wish-success.webp",
    "protection": "/static/talisman-wish-protection.webp",
    "blessing": "/static/talisman-wish-blessing.webp",
}
DEFAULT_ART = WISH_ART[DEFAULT_WISH_TYPE]


def wish_art(wish_for: Optional[str]) -> str:
    """The painting for a wish, and the bond's painting if the wish is unknown."""
    return WISH_ART.get(wish_type(wish_for), DEFAULT_ART)


MONTH_NAMES = ("January", "February", "March", "April", "May", "June",
               "July", "August", "September", "October", "November", "December")

# The person on the sample report the landing page shows, so that the charm
# previewed there is the charm that sample chart actually makes.
#
# 18 May 1992, London, no birth hour given: a three-pillar chart with a Yang Wood
# day master and no Earth at all. It was chosen because it is the hard case a
# stranger actually has — a birth date outside Korea on a different time zone, and
# no idea of the hour — and the engine still reads it without inventing an hour.
# Every number the sample showcase prints (pillars, element balance, the twelve
# 2027 month windows) is calculated from this one date by ``saju``.
SAMPLE_BIRTH = {"calendar": "solar", "year": 1992, "month": 5, "day": 18,
                "time_known": False, "gender": "unspecified", "concern": "new_year",
                "birth_place": "London"}

# The one sentence the talisman is really for. Each is built from a calculated
# fact (the opening month, the Day Master's own picture) and ends on the same
# relief the reading ends on: it was the season, and it was not their fault.
COMFORT_LINES = (
    "The {animal} month is where your chart finally exhales — you have carried a lot "
    "on your own for a long time, and you were never meant to.",
    "You have been the steady one for so long that nobody thinks to ask — the {animal} "
    "month is where some of that weight sets itself down.",
    "For {article} {image} heart, most of the year is spent holding the line — the {animal} "
    "month is where you get to hold nothing at all for a while.",
    "Nothing in you needs fixing to reach the {animal} month — it opens on {starts}, and the "
    "only thing it asks of you is that you breathe in it.",
)


def _title(image: str) -> str:
    """'cold steel' → 'Cold Steel' — the Day Master's own picture, as a title."""
    words = [word for word in image.split() if word not in ("a", "an", "the")]
    return " ".join(word[:1].upper() + word[1:] for word in words)


def _article(word: str) -> str:
    return "an" if word[:1].lower() in "aeiou" else "a"


def _long_date(iso: str) -> str:
    """'2027-07-07' → '7 July 2027' — the only dates a talisman is allowed to show."""
    try:
        year, month, day = (int(part) for part in iso.split("-"))
    except (ValueError, AttributeError):
        return iso
    return f"{day} {MONTH_NAMES[month - 1]} {year}"


def _window(month: dict[str, Any]) -> str:
    """'4 February – 6 March 2027' — the month's own window, the year written once."""
    first, second = _long_date(month.get("starts") or ""), _long_date(month.get("ends") or "")
    if first.endswith(second[-4:]) and len(second) > 5:  # same year: say it once
        first = first[:-5]
    return f"{first} – {second}"


def breathing_month(chart: dict[str, Any], year: int = 2027) -> Optional[dict[str, Any]]:
    """The 2027 month this chart breathes in.

    First the calculated opening — a month whose branch meets the Day branch as a
    combination or a trine. Where the chart has no such meeting, the month that
    supplies the element the chart is thin in; where there is none of that either,
    the month that doubles the year, and finally the one the year itself turns on.
    Every one of these is read off the engine; none is chosen for effect.
    """
    try:
        notes = saju.pattern_notes(chart, year)
    except (KeyError, saju.SajuError):
        notes = {}
    if notes.get("opening"):
        return notes["opening"]
    months = saju.sewoon_months(year, chart) or []
    for month in months:
        if month.get("supplies"):
            return month
    for month in months:
        if month.get("doubles_the_year"):
            return month
    return months[3] if len(months) > 3 else (months[0] if months else None)


def comfort_line(chart: dict[str, Any], month: dict[str, Any]) -> str:
    """One warm sentence for this chart, always the same one for the same person."""
    stem = (chart.get("day_master") or {}).get("stem") or "甲"
    branch = ((chart.get("pillars") or {}).get("day") or {}).get("branch") or "子"
    image = saju.STEM_PLAIN.get(stem, ("a person", ""))[0]
    article, noun = _article(image), image
    if image.startswith(("a ", "an ")):
        article, noun = image.split(" ", 1)
    animal = (month or {}).get("animal") or ""
    index = (ord(stem) + ord(branch)) % len(COMFORT_LINES)
    line = COMFORT_LINES[index]
    return (line.replace("{animal}", animal.lower())
                .replace("{article}", article)
                .replace("{image}", noun)
                .replace("{starts}", _long_date((month or {}).get("starts") or "")))


def build_talisman(chart: Optional[dict[str, Any]], site: str = DEFAULT_SITE,
                   year: int = 2027, wish_for: str = DEFAULT_WISH_TYPE) -> Optional[dict[str, Any]]:
    """Everything the talisman draws, or None when there is no chart to draw from.

    Deliberately narrow: the charm's script is built from the chart (the Day Master
    picks which knots its heart is made of), and the reading itself is kept to the
    English small print — the Day Master's picture, the month the person breathes
    again, one sentence, the brand line and the address. No birth date, no birth
    hour, no four pillars, no name — nothing that identifies the person if the
    image is passed on.
    """
    if not chart or not chart.get("day_master"):
        return None
    master = chart["day_master"]
    stem = master.get("stem") or ""
    image, trait = saju.STEM_PLAIN.get(stem, ("a person", ""))
    month = breathing_month(chart, year) or {}
    purpose = WISH_TYPES[wish_type(wish_for)]

    sewoon = saju.sewoon(year) if year in saju.SEWOON_YEARS else {}
    return {
        "brand": BRAND_LINE,
        "eyebrow": "K·SAJU",
        "year": str(year),
        "year_hanja": sewoon.get("hanja") or "",
        # The Day Master, as the picture rather than the technicality — the
        # character the browser cuts into the seal.
        "glyph": master.get("hanja") or stem,
        "roman": master.get("roman") or "",
        "element": f"{master.get('yin_yang') or ''} {master.get('element') or ''}".strip(),
        # The painting this wish is: one of four. The day master's element is
        # not a different sheet any more — it is the aura the browser washes
        # over this painting, so the same love charm reads green for Wood and
        # night-blue for Water.
        "wish_art": wish_art(purpose["key"]),
        "element_key": str(master.get("element") or "").strip().lower(),
        "title": _title(image),
        "trait": trait,
        # The month the chart opens in.
        "breath_label": "The month you breathe again",
        "breath": (f"{month.get('animal')} month · {month.get('hanja')}"
                   if month.get("animal") and month.get("hanja") else ""),
        "breath_dates": _window(month) if month.get("starts") else "",
        "line": comfort_line(chart, month),
        # The purpose the charm was bought for: its character in a second seal at
        # the foot of the left column, its name written under the painting.
        "wish_type": purpose["key"],
        "wish_hanja": purpose["hanja"],
        "wish_title": purpose["title"],
        "wish_intent": purpose["intent"],
        "kind": KIND_LINE,
        "legal": LEGAL_LINE,
        "site": site,
    }


def build_couple_talismans(chart_a: Optional[dict[str, Any]], chart_b: Optional[dict[str, Any]],
                           compat: Optional[dict[str, Any]] = None, site: str = DEFAULT_SITE,
                           year: int = 2027,
                           wish_for: str = "love") -> tuple[Optional[dict[str, Any]],
                                                             Optional[dict[str, Any]]]:
    """Two charms cut from two charts, sealed with one shared wish.

    Each sheet keeps what is that person's own — their day master in the red seal,
    the sheet their element answers, the month their chart opens in, their warm
    line. What the pair adds is the thing a single charm cannot say: the same wish
    character pressed into both, and the one 2027 month that opens for both charts
    at once written where each sheet says *the month you both breathe again*.
    """
    mine = build_talisman(chart_a, site=site, year=year, wish_for=wish_for)
    partner = build_talisman(chart_b, site=site, year=year, wish_for=wish_for)
    best = ((compat or {}).get("months") or {}).get("best") or {}
    purpose = WISH_TYPES[wish_type(wish_for)]
    for made in (mine, partner):
        if not made:
            continue
        made["couple"] = True
        made["wish_title"] = f"{purpose['title']} · two charts"
        made["breath_label"] = "The month you both breathe again"
        if best:
            made["breath"] = (f"{best.get('animal')} month · {best.get('hanja')}"
                              if best.get("animal") and best.get("hanja") else "")
            made["breath_dates"] = _window(best) if best.get("starts") else ""
    return mine, partner


def preview_talisman(chart: Optional[dict[str, Any]], site: str = DEFAULT_SITE,
                     year: int = 2027, wish_for: str = DEFAULT_WISH_TYPE) -> Optional[dict[str, Any]]:
    """The half of the charm a visitor is shown before they pay for the five minutes.

    The same sheet the paid reading makes, minus what the five minutes sell. The
    Day Master's seal, the year at the head and the identity line are drawn: they
    are the part that says *this one is mine*, and the free chart already prints
    them. The month the chart breathes in, its dates and the warm line are **not
    in this payload at all** — not hidden by the page, never sent to it, so no
    devtools and no saved JSON can hand over what is for sale. The renderer
    covers that band with its own frosted lock, which is drawn into the pixels.

    A preview is never a file: it is drawn small, at half size, and the page that
    mounts one wires no keep and no share button.
    """
    made = build_talisman(chart, site=site, year=year, wish_for=wish_for)
    if not made:
        return None
    made["locked"] = True
    made["breath"] = ""
    made["breath_dates"] = ""
    made["line"] = ""
    return made


def sample_talisman(site: str = DEFAULT_SITE) -> Optional[dict[str, Any]]:
    """The charm on the landing page: the sample chart's own talisman, not a mock-up.

    Same person as the sample report beside it, so a visitor comparing the two sees
    one chart, read twice.
    """
    chart = _sample_chart()
    return build_talisman(chart, site=site) if chart else None


def sample_talisman_set(site: str = DEFAULT_SITE) -> list[dict[str, Any]]:
    """The four charms the landing page lays side by side — one per wish.

    One chart, cut four ways: the same day master, the same sheet, the same month,
    and four different charms. A visitor sees what the choice of wish actually
    changes before they pay for it, which is the whole point of offering four.
    """
    chart = _sample_chart()
    if not chart:
        return []
    made = [build_talisman(chart, site=site, wish_for=key) for key in WISH_TYPE_ORDER]
    return [charm for charm in made if charm]


def _sample_chart() -> Optional[dict[str, Any]]:
    """The chart both samples are read from — the one the sample report shows."""
    try:
        return saju.build_chart(saju.BirthInput.from_dict(dict(SAMPLE_BIRTH)))
    except (KeyError, ValueError, saju.SajuError):
        return None


def sample_chart() -> Optional[dict[str, Any]]:
    """The one sample chart the landing page reads, built by the engine."""
    return _sample_chart()
