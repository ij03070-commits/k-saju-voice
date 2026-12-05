"""
Korean Saju (四柱八字, Four Pillars of Destiny) calculation engine.

What this module does
---------------------
* Converts a Korean lunar date to its solar date (``korean-lunar-calendar``).
* Finds the exact instants of the 24 solar terms and uses the 12 *jeol* (節)
  to place the month pillar, and Ipchun (立春) to place the year pillar.
* Computes year / month / day / hour pillars, the day master (日干) and the
  Five Element (五行) balance.

Conventions (documented on purpose — schools differ)
----------------------------------------------------
* Solar-term instants come from the astronomical tables of ``lunar-python``
  (China Standard Time) and are shifted to the birth instant; the values match
  the Korea Astronomy and Space Science Institute (KASI) almanac to the minute
  (e.g. Ipchun 2025-02-03 23:10 KST, 2026-02-04 05:02 KST).
* Day and hour pillars use the *local civil time of the birthplace* — the
  clock the person was born under — while year/month pillars compare the
  birth *instant* (local time + timezone offset) with the solar-term instant.
* Late-night births (23:00–23:59) follow the ``jasi_mode`` setting:
  ``"jo"`` (default, 早子時) rolls the day pillar to the next day,
  ``"ya"`` (夜子時) keeps the same day. Only that one hour is affected.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import date, datetime, timedelta, timezone
from functools import lru_cache
from typing import Any, Optional

from korean_lunar_calendar import KoreanLunarCalendar
from lunar_python import Solar as _LunarSolar

UTC = timezone.utc
KST = timezone(timedelta(hours=9))
CST = timezone(timedelta(hours=8))          # lunar-python's internal timezone
JASI_MODE = "jo"                             # "jo" (early Zi) | "ya" (late Zi)

STEMS = "甲乙丙丁戊己庚辛壬癸"
STEMS_KO = "갑을병정무기경신임계"
STEMS_ROMAN = ["Jia", "Yi", "Bing", "Ding", "Wu", "Ji", "Geng", "Xin", "Ren", "Gui"]

BRANCHES = "子丑寅卯辰巳午未申酉戌亥"
BRANCHES_KO = "자축인묘진사오미신유술해"
BRANCHES_ROMAN = ["Zi", "Chou", "Yin", "Mao", "Chen", "Si",
                  "Wu", "Wei", "Shen", "You", "Xu", "Hai"]
BRANCH_ANIMALS = ["Rat", "Ox", "Tiger", "Rabbit", "Dragon", "Snake",
                  "Horse", "Goat", "Monkey", "Rooster", "Dog", "Pig"]

ELEMENTS = ("Wood", "Fire", "Earth", "Metal", "Water")
ELEMENT_HANJA = {"Wood": "木", "Fire": "火", "Earth": "土", "Metal": "金", "Water": "水"}

STEM_ELEMENT = {
    "甲": "Wood", "乙": "Wood", "丙": "Fire", "丁": "Fire", "戊": "Earth",
    "己": "Earth", "庚": "Metal", "辛": "Metal", "壬": "Water", "癸": "Water",
}
STEM_YINYANG = {
    "甲": "Yang", "乙": "Yin", "丙": "Yang", "丁": "Yin", "戊": "Yang",
    "己": "Yin", "庚": "Yang", "辛": "Yin", "壬": "Yang", "癸": "Yin",
}
BRANCH_ELEMENT = {
    "子": "Water", "丑": "Earth", "寅": "Wood", "卯": "Wood", "辰": "Earth",
    "巳": "Fire", "午": "Fire", "未": "Earth", "申": "Metal", "酉": "Metal",
    "戌": "Earth", "亥": "Water",
}

# The 12 "jeol" (節) that start a saju month, and the branch each opens.
JEOL_TO_BRANCH = {
    "立春": 2, "惊蛰": 3, "清明": 4, "立夏": 5, "芒种": 6, "小暑": 7,
    "立秋": 8, "白露": 9, "寒露": 10, "立冬": 11, "大雪": 0, "小寒": 1,
}
JEOL_HANJA = {
    "立春": "立春", "惊蛰": "驚蟄", "清明": "淸明", "立夏": "立夏",
    "芒种": "芒種", "小暑": "小暑", "立秋": "立秋", "白露": "白露",
    "寒露": "寒露", "立冬": "立冬", "大雪": "大雪", "小寒": "小寒",
}
JEOL_EN = {
    "立春": "Start of Spring", "惊蛰": "Awakening of Insects", "清明": "Clear and Bright",
    "立夏": "Start of Summer", "芒种": "Grain in Ear", "小暑": "Minor Heat",
    "立秋": "Start of Autumn", "白露": "White Dew", "寒露": "Cold Dew",
    "立冬": "Start of Winter", "大雪": "Major Snow", "小寒": "Minor Cold",
}

SEASON_BY_BRANCH = {
    2: "Spring", 3: "Spring", 4: "Late spring", 5: "Summer", 6: "Summer",
    7: "Late summer", 8: "Autumn", 9: "Autumn", 10: "Late autumn",
    11: "Winter", 0: "Winter", 1: "Late winter",
}
# Seasonal strength of the element that rules each month branch.
SEASON_ELEMENT = {
    2: "Wood", 3: "Wood", 4: "Earth", 5: "Fire", 6: "Fire", 7: "Earth",
    8: "Metal", 9: "Metal", 10: "Earth", 11: "Water", 0: "Water", 1: "Earth",
}

MIN_YEAR = 1900
MAX_YEAR = 2050


class SajuError(ValueError):
    """Raised when the input cannot form a chart."""


# ---------------------------------------------------------------------------
# Solar terms
# ---------------------------------------------------------------------------

@lru_cache(maxsize=512)
def _jeol_table_for(year: int) -> tuple[tuple[str, float], ...]:
    """All 12 jeol instants around ``year`` as (name, unix timestamp) pairs.

    ``lunar-python`` reports solar-term clock times in China Standard Time; we
    convert each to an absolute instant so any birth timezone can be compared.
    """
    lunar = _LunarSolar.fromYmdHms(year, 7, 1, 12, 0, 0).getLunar()
    table = lunar.getJieQiTable() or {}
    found: dict[tuple[str, float], None] = {}
    for name, solar in table.items():
        if name not in JEOL_TO_BRANCH:
            continue
        moment = datetime(
            solar.getYear(), solar.getMonth(), solar.getDay(),
            solar.getHour(), solar.getMinute(), solar.getSecond(), tzinfo=CST,
        )
        found[(name, moment.timestamp())] = None
    return tuple(sorted(found, key=lambda item: item[1]))


def jeol_instants(year: int) -> list[tuple[str, datetime]]:
    """The 12 jeol around ``year``, sorted, as (name, UTC datetime)."""
    merged: dict[float, str] = {}
    for y in (year - 1, year, year + 1):
        for name, ts in _jeol_table_for(y):
            merged[ts] = name
    return [(name, datetime.fromtimestamp(ts, UTC)) for ts, name in sorted(merged.items())]


def _ipchun_utc(year: int) -> datetime:
    for name, moment in jeol_instants(year):
        if name == "立春" and moment.astimezone(KST).year == year:
            return moment
    raise SajuError(f"Could not locate Ipchun for {year}")


def _latest_jeol(instant_utc: datetime) -> tuple[str, datetime]:
    terms = [t for t in jeol_instants(instant_utc.astimezone(KST).year) if t[1] <= instant_utc]
    if not terms:
        raise SajuError("No solar term precedes this date")
    return terms[-1]


def next_jeol(instant_utc: datetime) -> tuple[str, datetime]:
    for name, moment in jeol_instants(instant_utc.astimezone(KST).year):
        if moment > instant_utc:
            return name, moment
    raise SajuError("No upcoming solar term found")


# ---------------------------------------------------------------------------
# Date conversion
# ---------------------------------------------------------------------------

def lunar_to_solar(year: int, month: int, day: int, leap: bool = False) -> date:
    """Korean lunar date -> Gregorian date. Raises SajuError if it does not exist."""
    if not (MIN_YEAR <= year <= MAX_YEAR):
        raise SajuError("Lunar dates are supported from 1900 to 2050.")
    cal = KoreanLunarCalendar()
    if not cal.setLunarDate(year, month, day, bool(leap)):
        raise SajuError(
            f"{year}-{month:02d}-{day:02d}"
            + (" (leap month)" if leap else "")
            + " is not a valid Korean lunar date."
        )
    iso = cal.SolarIsoFormat()
    return date.fromisoformat(iso)


def solar_to_lunar(d: date) -> dict[str, Any]:
    cal = KoreanLunarCalendar()
    if not cal.setSolarDate(d.year, d.month, d.day):
        raise SajuError("That solar date has no lunar equivalent in the supported range.")
    return {
        "year": cal.lunarYear,
        "month": cal.lunarMonth,
        "day": cal.lunarDay,
        "leap": bool(cal.isIntercalation),
    }


# ---------------------------------------------------------------------------
# Pillars
# ---------------------------------------------------------------------------

def _jdn(d: date) -> int:
    """Julian Day Number for a Gregorian date (midnight-based ordinal)."""
    return d.toordinal() + 1721425


def day_pillar(local_date: date, local_hour: Optional[int] = None,
               jasi_mode: str = JASI_MODE) -> tuple[int, int]:
    """(stem index, branch index) of the day pillar."""
    day = local_date
    if jasi_mode == "jo" and local_hour is not None and local_hour >= 23:
        day = local_date + timedelta(days=1)
    index = (_jdn(day) + 49) % 60
    return index % 10, index % 12


def year_pillar(instant_utc: datetime) -> tuple[int, int]:
    local_year = instant_utc.astimezone(KST).year
    saju_year = local_year if instant_utc >= _ipchun_utc(local_year) else local_year - 1
    return (saju_year - 4) % 10, (saju_year - 4) % 12


def month_pillar(instant_utc: datetime, year_stem: int) -> tuple[int, int, str]:
    jeol_name, _ = _latest_jeol(instant_utc)
    branch = JEOL_TO_BRANCH[jeol_name]
    order = (branch - 2) % 12                      # 寅 month = 0
    stem = ((year_stem % 5) * 2 + 2 + order) % 10  # 甲己之年丙作首
    return stem, branch, jeol_name


def hour_pillar(day_stem: int, local_hour: int, local_minute: int = 0) -> tuple[int, int]:
    branch = ((local_hour + 1) // 2) % 12
    stem = ((day_stem % 5) * 2 + branch) % 10
    return stem, branch


def _pillar_dict(stem: int, branch: int) -> dict[str, Any]:
    s, b = STEMS[stem], BRANCHES[branch]
    return {
        "stem": s,
        "branch": b,
        "hanja": s + b,
        "korean": STEMS_KO[stem] + BRANCHES_KO[branch],
        "roman": f"{STEMS_ROMAN[stem]} {BRANCHES_ROMAN[branch]}",
        "stem_element": STEM_ELEMENT[s],
        "branch_element": BRANCH_ELEMENT[b],
        "element": f"{STEM_ELEMENT[s]} / {BRANCH_ELEMENT[b]}",
        "animal": BRANCH_ANIMALS[branch],
        "stem_index": stem,
        "branch_index": branch,
    }


# ---------------------------------------------------------------------------
# Chart
# ---------------------------------------------------------------------------

@dataclass
class BirthInput:
    calendar: str = "solar"          # "solar" | "lunar"
    year: int = 1990
    month: int = 1
    day: int = 1
    leap: bool = False               # lunar leap month
    time_known: bool = True
    hour: Optional[int] = None
    minute: int = 0
    gender: str = "unspecified"      # "female" | "male" | "unspecified"
    tz_offset: float = 9.0           # hours from UTC at the birthplace
    name: str = ""
    concern: str = "general"         # love | career | wealth | health | general

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> "BirthInput":
        def as_int(key: str, default: Optional[int] = None) -> Optional[int]:
            value = data.get(key, default)
            if value is None or value == "":
                return default
            try:
                return int(value)
            except (TypeError, ValueError):
                raise SajuError(f"'{key}' must be a whole number.")

        calendar = str(data.get("calendar") or "solar").lower()
        if calendar not in ("solar", "lunar"):
            raise SajuError("Calendar must be 'solar' or 'lunar'.")
        gender = str(data.get("gender") or "unspecified").lower()
        if gender in ("f", "woman", "female"):
            gender = "female"
        elif gender in ("m", "man", "male"):
            gender = "male"
        else:
            gender = "unspecified"
        concern = str(data.get("concern") or "general").lower()
        if concern not in ("love", "career", "wealth", "health", "general"):
            concern = "general"

        time_known = bool(data.get("time_known", True))
        hour = as_int("hour", 12 if time_known else None)
        minute = as_int("minute", 0) or 0
        if time_known:
            if hour is None or not (0 <= hour <= 23):
                raise SajuError("Hour must be between 0 and 23.")
            if not (0 <= minute <= 59):
                raise SajuError("Minute must be between 0 and 59.")

        try:
            tz_offset = float(data.get("tz_offset", 9.0))
        except (TypeError, ValueError):
            raise SajuError("Timezone offset must be a number of hours.")
        if not (-12.0 <= tz_offset <= 14.0):
            raise SajuError("Timezone offset must be between UTC-12 and UTC+14.")

        return cls(
            calendar=calendar,
            year=as_int("year", 0) or 0,
            month=as_int("month", 0) or 0,
            day=as_int("day", 0) or 0,
            leap=bool(data.get("leap", False)),
            time_known=time_known,
            hour=hour if time_known else None,
            minute=minute,
            gender=gender,
            tz_offset=tz_offset,
            name=str(data.get("name") or "").strip()[:60],
            concern=concern,
        )

    def validate(self) -> None:
        if not (MIN_YEAR <= self.year <= MAX_YEAR):
            raise SajuError(f"Birth year must be between {MIN_YEAR} and {MAX_YEAR}.")
        if not (1 <= self.month <= 12):
            raise SajuError("Birth month must be between 1 and 12.")
        if not (1 <= self.day <= 31):
            raise SajuError("Birth day must be between 1 and 31.")


def _tz_label(offset: float) -> str:
    sign = "+" if offset >= 0 else "-"
    hours = int(abs(offset))
    minutes = int(round((abs(offset) - hours) * 60))
    return f"UTC{sign}{hours:02d}:{minutes:02d}"


def build_chart(birth: BirthInput) -> dict[str, Any]:
    """Compute the full chart for a validated birth input."""
    birth.validate()

    if birth.calendar == "lunar":
        solar = lunar_to_solar(birth.year, birth.month, birth.day, birth.leap)
    else:
        try:
            solar = date(birth.year, birth.month, birth.day)
        except ValueError:
            raise SajuError("That date does not exist on the solar calendar.")

    today = date.today()
    if solar > today:
        raise SajuError("The birth date is in the future.")

    hour = birth.hour if birth.time_known else 12
    minute = birth.minute if birth.time_known else 0
    local_dt = datetime(solar.year, solar.month, solar.day, hour, minute)
    tz = timezone(timedelta(hours=birth.tz_offset))
    instant = local_dt.replace(tzinfo=tz).astimezone(UTC)

    y_stem, y_branch = year_pillar(instant)
    m_stem, m_branch, jeol_name = month_pillar(instant, y_stem)
    d_stem, d_branch = day_pillar(solar, hour if birth.time_known else None)

    pillars: dict[str, Any] = {
        "year": _pillar_dict(y_stem, y_branch),
        "month": _pillar_dict(m_stem, m_branch),
        "day": _pillar_dict(d_stem, d_branch),
    }
    if birth.time_known:
        h_stem, h_branch = hour_pillar(d_stem, hour, minute)
        pillars["hour"] = _pillar_dict(h_stem, h_branch)

    # Five element balance over the visible characters.
    counts = {element: 0 for element in ELEMENTS}
    for key in ("year", "month", "day", "hour"):
        pillar = pillars.get(key)
        if not pillar:
            continue
        counts[pillar["stem_element"]] += 1
        counts[pillar["branch_element"]] += 1
    total = sum(counts.values()) or 1
    percent = {element: round(counts[element] * 100.0 / total, 1) for element in ELEMENTS}

    dominant = max(ELEMENTS, key=lambda e: (counts[e], -ELEMENTS.index(e)))
    missing = [e for e in ELEMENTS if counts[e] == 0]
    weakest = min(ELEMENTS, key=lambda e: (counts[e], ELEMENTS.index(e)))

    day_master_char = STEMS[d_stem]
    chart: dict[str, Any] = {
        "input": {
            "calendar": birth.calendar,
            "year": birth.year,
            "month": birth.month,
            "day": birth.day,
            "leap": birth.leap,
            "time_known": birth.time_known,
            "hour": birth.hour,
            "minute": birth.minute,
            "gender": birth.gender,
            "tz_offset": birth.tz_offset,
            "tz_label": _tz_label(birth.tz_offset),
            "name": birth.name,
            "concern": birth.concern,
        },
        "solar_date": solar.isoformat(),
        "solar_weekday": solar.strftime("%A"),
        "lunar_date": _safe_lunar(solar),
        "local_datetime": local_dt.strftime("%Y-%m-%d %H:%M"),
        "instant_utc": instant.strftime("%Y-%m-%d %H:%M UTC"),
        "pillars": pillars,
        "four_pillars": " ".join(pillars[k]["hanja"] for k in ("year", "month", "day", "hour") if k in pillars),
        "day_master": {
            "stem": day_master_char,
            "hanja": day_master_char,
            "korean": STEMS_KO[d_stem],
            "roman": STEMS_ROMAN[d_stem],
            "element": STEM_ELEMENT[day_master_char],
            "yin_yang": STEM_YINYANG[day_master_char],
        },
        "elements": counts,
        "element_percent": percent,
        "dominant_element": dominant,
        "weakest_element": weakest,
        "missing_elements": missing,
        "month_jeol": {
            "name": JEOL_HANJA.get(jeol_name, jeol_name),
            "english": JEOL_EN.get(jeol_name, jeol_name),
        },
        "season": SEASON_BY_BRANCH.get(m_branch, ""),
        "season_element": SEASON_ELEMENT.get(m_branch, ""),
        "jasi_mode": JASI_MODE,
        "unknown_time": not birth.time_known,
    }

    # If the birth falls on a solar-term day (or on the day of a term when the
    # time is unknown) the month/year pillar can be ambiguous — tell the reader.
    chart["boundary_note"] = _boundary_note(solar, instant, birth)
    return chart


def _safe_lunar(d: date) -> Optional[dict[str, Any]]:
    try:
        return solar_to_lunar(d)
    except Exception:
        return None


def _boundary_note(solar: date, instant: datetime, birth: BirthInput) -> str:
    try:
        terms = jeol_instants(solar.year)
    except SajuError:
        return ""
    for name, moment in terms:
        local = moment.astimezone(timezone(timedelta(hours=birth.tz_offset)))
        if local.date() == solar:
            if not birth.time_known:
                return (
                    f"A solar term ({JEOL_EN.get(name, name)}) falls on this birth date, "
                    "and the birth time is unknown, so the month or year pillar could sit "
                    "on either side of it."
                )
            if abs((instant - moment).total_seconds()) <= 3600:
                return (
                    f"This birth is within an hour of {JEOL_EN.get(name, name)}, so the "
                    "month or year pillar is right at a boundary."
                )
    return ""


# ---------------------------------------------------------------------------
# Presentation helpers
# ---------------------------------------------------------------------------

OPENING_LABELS = {
    "year": ("Year Pillar", "Ancestry, childhood, the self people meet first"),
    "month": ("Month Pillar", "Parents, career environment, early adulthood"),
    "day": ("Day Pillar", "The self and the inner world (stem = you)"),
    "hour": ("Hour Pillar", "Later life, children, private hopes"),
}

CONCERN_LABEL = {
    "love": "Love & relationships",
    "career": "Career & purpose",
    "wealth": "Money & wealth",
    "health": "Health & energy",
    "general": "Life reading (overall)",
}


def prompt_context(chart: dict[str, Any]) -> str:
    """The chart written out for the AI master's instructions (English)."""
    p = chart["pillars"]
    dm = chart["day_master"]
    elements = chart["elements"]
    percent = chart["element_percent"]

    def line(key: str) -> str:
        if key not in p:
            return "    (unknown — the seeker does not know their birth time)"
        item = p[key]
        label = OPENING_LABELS[key][0]
        return f"    {label}: {item['hanja']} ({item['roman']}) — {item['stem_element']} / {item['branch_element']}, {item['animal']}"

    element_line = ", ".join(
        f"{name} {elements[name]} ({percent[name]}%)" for name in ELEMENTS
    )
    missing = ", ".join(chart["missing_elements"]) or "none"
    input_info = chart["input"]
    time_text = (
        f"{input_info['hour']:02d}:{input_info['minute']:02d} local"
        if chart["unknown_time"] is False
        else "unknown (hour pillar omitted — do not invent one; speak to the three pillars you have)"
    )

    return f"""
# THE SEEKER'S CHART (calculated — treat these characters as fact)

Name: {input_info['name'] or 'not given'}
Gender: {input_info['gender'] if input_info['gender'] != 'unspecified' else 'not specified'}
Birth: {chart['solar_date']} ({chart['solar_weekday']}) at {time_text}, {input_info['tz_label']}
Calendar given: {input_info['calendar']}
Main concern they chose: {CONCERN_LABEL.get(input_info['concern'], 'Overall')}

Four Pillars: {chart['four_pillars']}
Pillars provided: {sum(1 for k in ('year','month','day','hour') if k in p)} of 4 (hour {'known' if 'hour' in p else 'unknown'})
{line('year')}
{line('month')}
{line('day')}
{line('hour')}

Day Master (the self): {dm['hanja']} ({dm['roman']}) — {dm['yin_yang']} {dm['element']}
Month branch season: {chart['season']} — the {chart['season_element']} element rules this season
Five Elements: {element_line}
Dominant element: {chart['dominant_element']} · Weakest: {chart['weakest_element']} · Missing: {missing}
Solar term that opened this month: {chart['month_jeol']['english']} ({chart['month_jeol']['name']})
{('Boundary note: ' + chart['boundary_note']) if chart['boundary_note'] else ''}

## How to read this chart out loud (keep it human, never read the table)
- Start with the Day Master: what kind of person this is in one warm, vivid sentence.
- Name the strongest element and how it shows up in their life; name the weak or
  missing element gently as a place to give care, never as a defect.
- Connect the month (career/environment) and hour (later life/private hopes) only
  as far as it serves their question.
""".strip()


def chart_summary_lines(chart: dict[str, Any]) -> list[str]:
    """Short human-readable lines used in the HTML report header."""
    p = chart["pillars"]
    dm = chart["day_master"]
    lines = [
        f"Day Master: {dm['hanja']} {dm['roman']} ({dm['yin_yang']} {dm['element']})",
        f"Four Pillars: {chart['four_pillars']}",
        f"Season: {chart['season']} · {chart['dominant_element']} dominant",
    ]
    if chart["missing_elements"]:
        lines.append("Missing element(s): " + ", ".join(chart["missing_elements"]))
    if chart["unknown_time"]:
        lines.append("Birth time unknown — the Hour Pillar is not used")
    return lines
