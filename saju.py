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

import math
import re
from dataclasses import dataclass, field
from datetime import date, datetime, timedelta, timezone
from functools import lru_cache
from typing import Any, Optional
from zoneinfo import ZoneInfo

import places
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

# 十二運星 — the twelve stages a stem's branch passes through, read from the day
# master: 장생(長生) 목욕(沐浴) 관대(冠帶) 건록(臨官) 제왕(帝旺) 쇠(衰) 병(病) 사(死)
# 묘(墓) 절(絶) 태(胎) 양(養). A yang stem runs forward from its 장생 branch, a yin stem
# runs backward from its own — the classical rule, unchanged since the Song tables.
TWELVE_STAGES = ("장생", "목욕", "관대", "건록", "제왕", "쇠",
                 "병", "사", "묘", "절", "태", "양")
TWELVE_STAGES_HANJA = ("長生", "沐浴", "冠帶", "臨官", "帝旺", "衰",
                       "病", "死", "墓", "絶", "胎", "養")
# Where each stem's 장생 falls (0 = 子), and whether the run is forward (yang).
_STAGE_BIRTH = {
    "甲": (11, True), "乙": (6, False), "丙": (2, True), "丁": (9, False),
    "戊": (2, True), "己": (9, False), "庚": (5, True), "辛": (0, False),
    "壬": (8, True), "癸": (3, False),
}

MIN_YEAR = 1900
MAX_YEAR = 2050

# The engine's public version stamps — printed on the report's calculation receipt.
ENGINE_VERSION = "ksaju-engine-1.0.0"
RULES_VERSION = "2027.01"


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
    time_known: bool = False         # an unknown hour is left out, not filled with noon
    hour: Optional[int] = None
    minute: int = 0
    gender: str = "unspecified"      # "female" | "male" | "unspecified"
    tz_offset: float = 9.0           # hours from UTC at the birthplace
    name: str = ""
    concern: str = "general"         # love | career | wealth | health | general
    # True Solar Time: an optional birth city (resolved against places.py) or
    # an explicit longitude. Empty means "use the clock as given" — the chart
    # of every existing caller, unchanged to the bit.
    place: str = ""                  # the city as the visitor typed it
    place_name: str = ""             # the city as the table spells it
    place_country: str = ""
    place_tz: str = ""               # IANA zone, for the offset actually in force
    place_utc: Optional[float] = None  # its standard offset, if the tz file is missing
    longitude: Optional[float] = None  # decimal degrees east (west negative)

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
        concern = str(data.get("concern") or "general").lower().replace("-", "_").replace(" ", "_")
        if concern in ("newyear", "2027", "year_ahead"):
            concern = "new_year"
        if concern not in CONCERNS:
            concern = "general"

        # No hour is invented: unless the caller says the time is known — or
        # hands over an hour, which says it for them — the chart is drawn from
        # three pillars. A date on its own is a complete answer now.
        stated = data.get("time_known")
        if stated is None:
            time_known = data.get("hour") not in (None, "")
        else:
            time_known = bool(stated)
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

        place_text = str(data.get("birth_place") or data.get("place")
                         or data.get("city") or "").strip()[:80]
        place_name = place_country = place_tz = ""
        place_utc: Optional[float] = None
        longitude: Optional[float] = None
        raw_lon = data.get("longitude", data.get("lon"))
        if raw_lon not in (None, ""):
            try:
                longitude = float(raw_lon)
            except (TypeError, ValueError):
                raise SajuError("Longitude must be a number of degrees east.")
            if not (-180.0 <= longitude <= 180.0):
                raise SajuError("Longitude must be between -180 and 180 degrees.")
        if place_text:
            row = places.find(place_text)
            if row is None:
                raise SajuError(
                    f"We don't have the birth city “{place_text}” yet — leave the city empty "
                    f"to use the time zone, or try the nearest large city.")
            place_name = row["name"]
            place_country = row["country"]
            place_tz = row["tz"]
            place_utc = float(row["utc"])
            longitude = float(row["lon"])
            tz_offset = place_utc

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
            place=place_text,
            place_name=place_name,
            place_country=place_country,
            place_tz=place_tz,
            place_utc=place_utc,
            longitude=longitude,
        )

    def validate(self) -> None:
        if not (MIN_YEAR <= self.year <= MAX_YEAR):
            raise SajuError(f"Birth year must be between {MIN_YEAR} and {MAX_YEAR}.")
        if not (1 <= self.month <= 12):
            raise SajuError("Birth month must be between 1 and 12.")
        if not (1 <= self.day <= 31):
            raise SajuError("Birth day must be between 1 and 31.")

    @property
    def solar_ready(self) -> bool:
        """Whether a true solar time can be drawn: a born hour and a place."""
        return bool(self.time_known and (self.place_name or self.longitude is not None))

    def utc_offset_for(self, local_dt: datetime) -> float:
        """The UTC offset actually in force at that clock time and place.

        The tz database carries the history — Korea's UTC+8:30 (1954-1961),
        Singapore's UTC+7:30 (until 1981), every summer time — so a 1960 birth
        is corrected from the clock it was really born under. Without a zone
        (an explicit longitude) the caller's tz_offset stands.
        """
        if not self.place_tz:
            return self.tz_offset
        try:
            offset = local_dt.replace(tzinfo=ZoneInfo(self.place_tz)).utcoffset()
            if offset is not None:
                return offset.total_seconds() / 3600.0
        except Exception:            # no tz file on this host
            pass
        return self.place_utc if self.place_utc is not None else self.tz_offset


def _tz_label(offset: float) -> str:
    sign = "+" if offset >= 0 else "-"
    hours = int(abs(offset))
    minutes = int(round((abs(offset) - hours) * 60))
    return f"UTC{sign}{hours:02d}:{minutes:02d}"


# ---------------------------------------------------------------------------
# True Solar Time (眞太陽時)
# ---------------------------------------------------------------------------

def equation_of_time_minutes(day: date) -> float:
    """Apparent solar time minus mean solar time, in minutes (NOAA/Spencer).

    A Fourier series in the day of the year: within about half a minute of the
    almanac, which is finer than the two-hour hour branches it feeds.
    """
    n = day.timetuple().tm_yday
    gamma = 2.0 * math.pi / 365.0 * (n - 1)
    return 229.18 * (0.000075
                     + 0.001868 * math.cos(gamma)
                     - 0.032077 * math.sin(gamma)
                     - 0.014615 * math.cos(2 * gamma)
                     - 0.040849 * math.sin(2 * gamma))


@dataclass(frozen=True)
class SolarTime:
    """The clock time of a birth and the true solar time of the same instant."""

    civil: datetime                 # the clock on the wall, as entered
    corrected: datetime             # true solar time (local mean solar + EoT)
    longitude: float                # decimal degrees, east positive
    utc_offset: float               # hours from UTC actually in force that day
    equation_of_time: float         # minutes
    place: str = ""

    @property
    def meridian(self) -> float:
        """The standard meridian of the zone in force, in degrees east."""
        return self.utc_offset * 15.0

    @property
    def shift_minutes(self) -> int:
        return int(round((self.corrected - self.civil).total_seconds() / 60.0))


def true_solar_time(civil: datetime, longitude: float, utc_offset: float,
                    place: str = "") -> SolarTime:
    """True solar time for a clock time at a place of known longitude.

    ``TST = clock + 4 min per degree of longitude from the zone's meridian +
    the equation of time``, computed on the UTC instant so that a zone's real
    historical offset — summer time included — is what is corrected from.
    """
    utc = civil.replace(tzinfo=timezone(timedelta(hours=utc_offset))).astimezone(UTC)
    minutes = (utc.hour * 60 + utc.minute + utc.second / 60.0
               + 4.0 * longitude + equation_of_time_minutes(utc.date()))
    corrected = datetime(utc.year, utc.month, utc.day) + timedelta(minutes=minutes)
    return SolarTime(civil=civil, corrected=corrected, longitude=longitude,
                     utc_offset=utc_offset,
                     equation_of_time=equation_of_time_minutes(utc.date()), place=place)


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
    tz_offset = birth.utc_offset_for(local_dt)
    tz = timezone(timedelta(hours=tz_offset))
    instant = local_dt.replace(tzinfo=tz).astimezone(UTC)

    # True Solar Time: with a birthplace the day and hour pillars are read off
    # the sun rather than the zone's clock. Year and month pillars still compare
    # the real instant with the solar term, which is the same instant either way.
    solar_time: Optional[SolarTime] = None
    chart_date, chart_hour, chart_minute = solar, hour, minute
    if birth.solar_ready:
        solar_time = true_solar_time(local_dt, birth.longitude or 0.0, tz_offset,
                                     place=birth.place_name)
        chart_date = solar_time.corrected.date()
        chart_hour = solar_time.corrected.hour
        chart_minute = solar_time.corrected.minute

    y_stem, y_branch = year_pillar(instant)
    m_stem, m_branch, jeol_name = month_pillar(instant, y_stem)
    d_stem, d_branch = day_pillar(chart_date, chart_hour if birth.time_known else None)

    pillars: dict[str, Any] = {
        "year": _pillar_dict(y_stem, y_branch),
        "month": _pillar_dict(m_stem, m_branch),
        "day": _pillar_dict(d_stem, d_branch),
    }
    if birth.time_known:
        h_stem, h_branch = hour_pillar(d_stem, chart_hour, chart_minute)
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
            "tz_offset": tz_offset,
            "tz_label": _tz_label(tz_offset),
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
    if solar_time is not None:
        chart["true_solar_time"] = _solar_time_block(solar_time, birth, solar, chart_date)
    # The same chart in everyday English, for every screen that shows it.
    chart["plain"] = plain_chart(chart)
    return chart


def _solar_time_block(solar_time: SolarTime, birth: BirthInput, solar: date,
                      chart_date: date) -> dict[str, Any]:
    """The one line and the numbers behind it: from 09:36 to 08:31, and why."""
    civil = solar_time.civil
    corrected = solar_time.corrected
    longitude = solar_time.longitude
    direction = "E" if longitude >= 0 else "W"
    where = (f"{birth.place_name} {abs(longitude):.1f}°{direction}" if birth.place_name
             else f"longitude {abs(longitude):.1f}°{direction}")
    line = (f"True Solar Time: {corrected.strftime('%H:%M')} "
            f"(from {civil.strftime('%H:%M')}, {where})")
    return {
        "place": birth.place_name,
        "country": birth.place_country,
        "longitude": round(longitude, 4),
        "meridian": round(solar_time.meridian, 2),
        "utc_offset": solar_time.utc_offset,
        "time_zone": birth.place_tz,
        "equation_of_time": round(solar_time.equation_of_time, 1),
        "shift_minutes": solar_time.shift_minutes,
        "from": civil.strftime("%H:%M"),
        "to": corrected.strftime("%H:%M"),
        "day_changed": chart_date != solar,
        "solar_date": chart_date.isoformat(),
        "line": line,
    }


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

CONCERNS = ("new_year", "general", "love", "career", "wealth", "health")

CONCERN_LABEL = {
    "new_year": "2027 New Year (丁未年)",
    "love": "Love & relationships",
    "career": "Career & purpose",
    "wealth": "Money & wealth",
    "health": "Health & energy",
    "general": "Life reading (overall)",
}


# ---------------------------------------------------------------------------
# Sewoon (歲運): a year's own pillar read against a chart
# ---------------------------------------------------------------------------

GENERATES = {"Wood": "Fire", "Fire": "Earth", "Earth": "Metal",
             "Metal": "Water", "Water": "Wood"}
CONTROLS = {"Wood": "Earth", "Earth": "Water", "Water": "Fire",
            "Fire": "Metal", "Metal": "Wood"}

# (relation of the other stem to the Day Master, same polarity) -> (English, Korean)
TEN_GODS = {
    ("peer", True): ("Friend", "비견"),
    ("peer", False): ("Rob Wealth", "겁재"),
    ("output", True): ("Eating God", "식신"),
    ("output", False): ("Hurting Officer", "상관"),
    ("resource", True): ("Indirect Resource", "편인"),
    ("resource", False): ("Direct Resource", "정인"),
    ("wealth", True): ("Indirect Wealth", "편재"),
    ("wealth", False): ("Direct Wealth", "정재"),
    ("officer", True): ("Seven Killings", "편관"),
    ("officer", False): ("Direct Officer", "정관"),
}

# The hanja each god is written with, so a chart can carry the mark a Chinese
# reader knows beside the English name: 정관 正官, 편관 七殺.
TEN_GOD_HANJA = {
    "비견": "比肩", "겁재": "劫財", "식신": "食神", "상관": "傷官",
    "편재": "偏財", "정재": "正財", "편인": "偏印", "정인": "正印",
    "편관": "七殺", "정관": "正官",
}

TEN_GOD_MEANING = {
    "비견": "equals standing beside them — colleagues, siblings, friends — and what self-reliance earns",
    "겁재": "shared resources and rivalry, money moving through other people's hands",
    "식신": "easy output: craft, food, comfort, the enjoyment of doing a thing well",
    "상관": "saying the unsaid — expression, critique, wanting to change the terms of a role",
    "편재": "opportunity that arrives through movement and contacts, and money that also moves out",
    "정재": "steady work and steady money — salary, saving, keeping promises",
    "편인": "unconventional learning and intuition, paperwork, and the need for rest",
    "정인": "support and protection — mentors, credentials, a season that rewards preparation",
    "편관": "pressure with a purpose — competition, deadlines, tests of nerve",
    "정관": "structure and responsibility — duties, rules, reputation, doing things properly",
}

BRANCH_CLASH = {"子": "午", "丑": "未", "寅": "申", "卯": "酉", "辰": "戌", "巳": "亥",
                "午": "子", "未": "丑", "申": "寅", "酉": "卯", "戌": "辰", "亥": "巳"}
BRANCH_COMBINE = {"子": "丑", "丑": "子", "寅": "亥", "卯": "戌", "辰": "酉", "巳": "申",
                 "午": "未", "未": "午", "申": "巳", "酉": "辰", "戌": "卯", "亥": "寅"}
BRANCH_HARM = {"子": "未", "未": "子", "丑": "午", "午": "丑", "寅": "巳", "巳": "寅",
              "卯": "辰", "辰": "卯", "申": "亥", "亥": "申", "酉": "戌", "戌": "酉"}
BRANCH_PUNISH = {"寅": ("巳",), "巳": ("寅", "申"), "申": ("巳",), "丑": ("未", "戌"),
                "未": ("丑", "戌"), "戌": ("丑", "未"), "子": ("卯",), "卯": ("子",),
                "辰": ("辰",), "午": ("午",), "酉": ("酉",), "亥": ("亥",)}
TRINES = (("申", "子", "辰", "Water"), ("亥", "卯", "未", "Wood"),
          ("寅", "午", "戌", "Fire"), ("巳", "酉", "丑", "Metal"))

# New-year pillars this service reads. Everything said about them below follows
# the ordinary 60-cycle (hanja order), the hidden stems (藏干) and the standard
# branch relations; nothing here is unique to this service.
SEWOON_YEARS = {
    2027: {
        "english_name": "2027 New Year (丁未年)",
        "theme": "the Fire Goat year",
        "elements": ("Fire", "Earth"),
        "hidden_stems": "己 丁 乙 (Earth, Fire, Wood)",
        "notes": (
            "丁 is Yin Fire: the year's ruling element is Fire — warmth, visibility, refinement, "
            "the wish to be seen doing something well.",
            "未 is Yin Earth, the Goat: late summer, storage, the tomb (庫) of Wood. It holds "
            "Earth (己), Fire (丁) and Wood (乙) inside it.",
        ),
    },
}


def ten_god(day_stem: str, other_stem: str) -> tuple[str, str]:
    """(English, Korean) name of the ten-god relation of ``other_stem`` to the Day Master."""
    mine, theirs = STEM_ELEMENT[day_stem], STEM_ELEMENT[other_stem]
    same_polarity = STEM_YINYANG[day_stem] == STEM_YINYANG[other_stem]
    if mine == theirs:
        relation = "peer"
    elif GENERATES[mine] == theirs:
        relation = "output"
    elif GENERATES[theirs] == mine:
        relation = "resource"
    elif CONTROLS[mine] == theirs:
        relation = "wealth"
    else:
        relation = "officer"
    return TEN_GODS[(relation, same_polarity)]


def branch_relations(year_branch: str, branch: str) -> list[str]:
    """Standard relations (合/沖/害/刑/三合) between the year branch and one of the chart's branches."""
    found: list[str] = []
    if branch == year_branch:
        found.append(f"the same branch again (伏吟) — that pillar is doubled")
    if BRANCH_CLASH.get(branch) == year_branch:
        found.append(f"clash (沖) — {branch}{year_branch}")
    if BRANCH_COMBINE.get(branch) == year_branch:
        found.append(f"six-combination (六合) — {branch}{year_branch}")
    if BRANCH_HARM.get(branch) == year_branch:
        found.append(f"harm (害) — {branch}{year_branch}")
    if year_branch in BRANCH_PUNISH.get(branch, ()):
        found.append(f"punishment (刑) — {branch}{year_branch}")
    for first, second, third, element in TRINES:
        members = (first, second, third)
        if year_branch in members and branch in members and branch != year_branch:
            missing = [m for m in members if m not in (year_branch, branch)][0]
            found.append(f"{element} trine affinity (三合 {element}局) — complete only with {missing}")
    return found


# ---------------------------------------------------------------------------
# 지장간 · 천간 합충 · 신강신약 · 격국 · 용신 · 대운
# ---------------------------------------------------------------------------
# A reader who cannot answer "what is my 용신" or "what does my 대운 bring" is not
# a reader. Everything below is the ordinary jajeong myeongri arithmetic: the
# hidden stems (藏干) inside each branch, the stem combinations (天干合), the
# strength of the day master against its month, the structure (格局) the month
# branch sets, the element that balances it (用神), and the ten-year cycles
# (大運) that run forward or backward from the month pillar by gender and the
# year stem's yin/yang.

HIDDEN_STEMS = {
    "子": ("癸",), "丑": ("己", "癸", "辛"), "寅": ("甲", "丙", "戊"),
    "卯": ("乙",), "辰": ("戊", "乙", "癸"), "巳": ("丙", "戊", "庚"),
    "午": ("丁", "己"), "未": ("己", "丁", "乙"), "申": ("庚", "壬", "戊"),
    "酉": ("辛",), "戌": ("戊", "辛", "丁"), "亥": ("壬", "甲"),
}

# 天干合 (甲己 土, 乙庚 金, 丙辛 水, 丁壬 木, 戊癸 火) and the element each pair makes.
STEM_COMBINE = {"甲": "己", "己": "甲", "乙": "庚", "庚": "乙", "丙": "辛",
                "辛": "丙", "丁": "壬", "壬": "丁", "戊": "癸", "癸": "戊"}
STEM_COMBINE_ELEMENT = {"甲": "Earth", "己": "Earth", "乙": "Metal", "庚": "Metal",
                        "丙": "Water", "辛": "Water", "丁": "Wood", "壬": "Wood",
                        "戊": "Fire", "癸": "Fire"}
STEM_CLASH = {"甲": "庚", "庚": "甲", "乙": "辛", "辛": "乙",
              "丙": "壬", "壬": "丙", "丁": "癸", "癸": "丁"}

GENERATED_BY = {value: key for key, value in GENERATES.items()}
CONTROLLED_BY = {value: key for key, value in CONTROLS.items()}


def branch_ten_gods(chart: dict[str, Any]) -> dict[str, dict[str, str]]:
    """The ten god of each branch's main hidden stem (지지 본기 십신)."""
    day_stem = chart["day_master"]["stem"]
    found: dict[str, dict[str, str]] = {}
    for key in ("year", "month", "day", "hour"):
        pillar = chart["pillars"].get(key)
        if not pillar:
            continue
        main = HIDDEN_STEMS.get(pillar["branch"], ())[:1]
        if not main:
            continue
        english, korean = ten_god(day_stem, main[0])
        found[key] = {"stem": main[0], "english": english, "korean": korean}
    return found


def pillar_ten_gods(chart: dict[str, Any]) -> dict[str, dict[str, Any]]:
    """The ten god standing over each pillar, for the chart anyone can read.

    A pillar's visible stem is the character that carries its public role, so
    that is the god named on the card: 正官 a duty, 偏財 opportunity that moves.
    The day pillar is the Day Master itself and is named as such rather than
    given a relation to itself. The branch's main hidden stem rides along as a
    second, quieter mark — the reading a reader makes when the stem is not the
    story — but it never changes the card's headline.
    """
    day_stem = chart["day_master"]["stem"]
    branches = branch_ten_gods(chart)
    labels = {"year": "Year", "month": "Month", "day": "Day", "hour": "Hour"}
    found: dict[str, dict[str, Any]] = {}
    for key in ("year", "month", "day", "hour"):
        pillar = chart["pillars"].get(key)
        if not pillar:
            continue
        if key == "day":
            stem_god = {"english": "Day Master", "korean": "일간", "hanja": "日主"}
        else:
            english, korean = ten_god(day_stem, pillar["stem"])
            stem_god = {"english": english, "korean": korean,
                        "hanja": TEN_GOD_HANJA.get(korean, "")}
        entry: dict[str, Any] = {
            "label": labels[key],
            "hanja": pillar["hanja"],
            "stem": pillar["stem"],
            "branch": pillar["branch"],
            "stem_god": stem_god,
        }
        hidden = branches.get(key)
        if hidden:
            entry["branch_god"] = {
                "stem": hidden["stem"],
                "english": hidden["english"],
                "korean": hidden["korean"],
                "hanja": TEN_GOD_HANJA.get(hidden["korean"], ""),
            }
        found[key] = entry
    return found


def stem_meetings(chart: dict[str, Any]) -> list[str]:
    """천간합 · 천간충 between the chart's own stems, named by pillar."""
    order = ("year", "month", "day", "hour")
    found: list[str] = []
    for index, first in enumerate(order):
        for second in order[index + 1:]:
            a, b = chart["pillars"].get(first), chart["pillars"].get(second)
            if not a or not b:
                continue
            if STEM_COMBINE.get(a["stem"]) == b["stem"]:
                element = STEM_COMBINE_ELEMENT.get(a["stem"], "")
                found.append(f"{first} {a['stem']} & {second} {b['stem']} combine (合) into {element}")
            elif STEM_CLASH.get(a["stem"]) == b["stem"]:
                found.append(f"{first} {a['stem']} & {second} {b['stem']} clash (沖)")
    return found


# ---------------------------------------------------------------------------
# 지장간 (藏干) · 사주 내 합충 (合 · 沖 · 刑) · 신살 (神煞)
# ---------------------------------------------------------------------------
# The three older layers a reader expects under the four pillars: the stems
# hidden inside each branch (main, middle, residual — 본기·중기·여기), the
# combinations and clashes the birth chart carries within itself, and the
# symbolic stars the classical tables put on a branch. All of it is table
# arithmetic on the same pillars; none of it reaches into 2027, so the seal on
# the calendar is untouched.

HIDDEN_STEM_ROLES = (("main", "본기"), ("middle", "중기"), ("residual", "여기"))
HIDDEN_STEM_ROLE_EN = {"main": "Main qi", "middle": "Middle qi", "residual": "Residual qi"}

# 桃花 · 驛馬 · 華蓋, read from a base branch (the day branch and the year branch
# are the two the classical tables use) to the branch that carries the star.
PEACH_BLOSSOM = {
    "寅": "卯", "午": "卯", "戌": "卯", "申": "酉", "子": "酉", "辰": "酉",
    "巳": "午", "酉": "午", "丑": "午", "亥": "子", "卯": "子", "未": "子",
}
TRAVELING_HORSE = {
    "寅": "申", "午": "申", "戌": "申", "申": "寅", "子": "寅", "辰": "寅",
    "巳": "亥", "酉": "亥", "丑": "亥", "亥": "巳", "卯": "巳", "未": "巳",
}
CANOPY_STAR = {
    "寅": "戌", "午": "戌", "戌": "戌", "申": "辰", "子": "辰", "辰": "辰",
    "巳": "丑", "酉": "丑", "丑": "丑", "亥": "未", "卯": "未", "未": "未",
}
STAR_COPY = {
    "peach": {
        "english": "Peach Blossom", "korean": "도화살", "hanja": "桃花",
        "meaning": "social ease, magnetism, a face people remember",
    },
    "horse": {
        "english": "Traveling Horse", "korean": "역마살", "hanja": "驛馬",
        "meaning": "travel, transfers, a life that keeps changing its address",
    },
    "canopy": {
        "english": "Canopy", "korean": "화개살", "hanja": "華蓋",
        "meaning": "craft, study, a spiritual or interior life",
    },
    "void": {
        "english": "Void", "korean": "공망", "hanja": "空亡",
        "meaning": "what sits there is felt less directly",
    },
}


def hidden_stem_table(chart: dict[str, Any]) -> dict[str, list[dict[str, Any]]]:
    """Every 藏干 in each branch — main, middle, residual — with its ten god.

    A branch is not one character: 未 holds 己, 丁 and 乙, and a reader names each
    of them against the Day Master. The order is the classical one (본기 먼저,
    then 중기, then 여기); a single-stem branch (子, 卯, 酉) has one row.
    """
    day_stem = chart["day_master"]["stem"]
    found: dict[str, list[dict[str, Any]]] = {}
    for key in ("year", "month", "day", "hour"):
        pillar = chart["pillars"].get(key)
        if not pillar:
            continue
        rows: list[dict[str, Any]] = []
        for index, stem in enumerate(HIDDEN_STEMS.get(pillar["branch"], ())):
            role, role_korean = HIDDEN_STEM_ROLES[index]
            english, korean = ten_god(day_stem, stem)
            rows.append({
                "stem": stem,
                "hanja": stem,
                "roman": STEMS_ROMAN[STEMS.index(stem)],
                "element": STEM_ELEMENT[stem],
                "yin_yang": STEM_YINYANG[stem],
                "role": role,
                "role_korean": role_korean,
                "role_english": HIDDEN_STEM_ROLE_EN[role],
                "god": {
                    "english": english,
                    "korean": korean,
                    "hanja": TEN_GOD_HANJA.get(korean, ""),
                },
            })
        found[key] = rows
    return found


def natal_interactions(chart: dict[str, Any]) -> dict[str, Any]:
    """사주 안의 합충 — what the four pillars do to each other, pair by pair.

    Heavenly stems: 天干合 (甲己 土, 乙庚 金, 丙辛 水, 丁壬 木, 戊癸 火) and
    天干沖. Earthly branches: 六合, 沖, 害 and 刑 pair by pair, then the complete
    三合 frames and the half frames (半合) that wait for the third branch. Every
    item names the two (or three) pillars it sits on, so a reader can check it
    against the cards above.
    """
    pillars = chart["pillars"]
    order = [key for key in ("year", "month", "day", "hour") if key in pillars]
    items: list[dict[str, Any]] = []

    def add(kind: str, group: str, hanja: str, english: str, keys: list[str],
            text: str, element: Optional[str] = None) -> None:
        item: dict[str, Any] = {
            "kind": kind, "group": group, "hanja": hanja, "english": english,
            "pillars": keys, "text": text,
        }
        if element:
            item["element"] = element
        items.append(item)

    for index, first in enumerate(order):
        for second in order[index + 1:]:
            a, b = pillars[first], pillars[second]
            # 天干合 · 天干沖
            if STEM_COMBINE.get(a["stem"]) == b["stem"]:
                element = STEM_COMBINE_ELEMENT.get(a["stem"], "")
                add("stem-combine", "stems", "天干合", "Heavenly stem combination",
                    [first, second],
                    f"{first} {a['stem']} and {second} {b['stem']} combine (天干合) into {element}",
                    element)
            elif STEM_CLASH.get(a["stem"]) == b["stem"]:
                add("stem-clash", "stems", "天干沖", "Heavenly stem clash",
                    [first, second],
                    f"{first} {a['stem']} and {second} {b['stem']} pull against each other (天干沖)")
            # 六合 · 沖 · 害 · 刑
            if BRANCH_COMBINE.get(a["branch"]) == b["branch"]:
                add("branch-combine", "branches", "六合", "Six combination",
                    [first, second],
                    f"{first} {a['branch']} and {second} {b['branch']} join in a six-combination (六合)")
            if BRANCH_CLASH.get(a["branch"]) == b["branch"]:
                add("branch-clash", "branches", "沖", "Clash",
                    [first, second],
                    f"{first} {a['branch']} and {second} {b['branch']} clash (沖)")
            if BRANCH_HARM.get(a["branch"]) == b["branch"]:
                add("branch-harm", "branches", "害", "Harm",
                    [first, second],
                    f"{first} {a['branch']} and {second} {b['branch']} chafe (害)")
            if (b["branch"] in BRANCH_PUNISH.get(a["branch"], ())
                    or a["branch"] in BRANCH_PUNISH.get(b["branch"], ())):
                add("branch-punishment", "branches", "刑", "Punishment",
                    [first, second],
                    f"{first} {a['branch']} and {second} {b['branch']} form a punishment (刑)")

    # 三合 frames: all three branches present, and the half frame (半合) when two
    # are and one of them is the frame's cardinal branch (子午卯酉).
    for first_branch, cardinal, third_branch, element in TRINES:
        members = (first_branch, cardinal, third_branch)
        held = [(key, pillars[key]["branch"]) for key in order
                if pillars[key]["branch"] in members]
        branches = {branch for _, branch in held}
        if len(branches) == 3:
            keys = [key for key, branch in held if branch in members]
            add("trine", "branches", "三合", "Three harmony", keys,
                f"{first_branch}{cardinal}{third_branch} form the {element} frame (三合 {element}局)",
                element)
        elif len(branches) == 2 and cardinal in branches:
            present = [branch for branch in members if branch in branches]
            missing = [branch for branch in members if branch not in branches][0]
            keys = [key for key, branch in held]
            add("half-trine", "branches", "半合", "Half harmony", keys,
                f"{' and '.join(present)} carry half of the {element} frame (半合); "
                f"it completes only with {missing}",
                element)

    return {
        "items": items,
        "lines": [item["text"] for item in items],
        "count": len(items),
        "stems": [item for item in items if item["group"] == "stems"],
        "branches": [item for item in items if item["group"] == "branches"],
    }


def _xun_void(stem: str, branch: str) -> tuple[str, str]:
    """The two branches a pillar's ten-day cycle (旬) leaves empty — 空亡."""
    index = _cycle_index(STEMS.index(stem), BRANCHES.index(branch))
    start = index - (index % 10)
    return BRANCHES[(start + 10) % 12], BRANCHES[(start + 11) % 12]


def symbolic_stars(chart: dict[str, Any]) -> dict[str, Any]:
    """신살 — 桃花, 驛馬, 華蓋 and 空亡, from the classical tables.

    The three stars are read off the day branch and the year branch (the two
    bases the old tables use) and land on any pillar carrying the star branch.
    A chart with no star simply has none: an empty list, never an invented hit.
    """
    pillars = chart["pillars"]
    order = [key for key in ("year", "month", "day", "hour") if key in pillars]
    stars: list[dict[str, Any]] = []
    for key, table in (("peach", PEACH_BLOSSOM), ("horse", TRAVELING_HORSE),
                       ("canopy", CANOPY_STAR)):
        copy = STAR_COPY[key]
        targets: dict[str, list[str]] = {}
        for base_key in ("day", "year"):
            base = pillars[base_key]["branch"]
            target = table[base]
            targets.setdefault(target, []).append(f"{base_key} {base}")
        for target, bases in targets.items():
            hit = [key_ for key_ in order if pillars[key_]["branch"] == target]
            if not hit:
                continue
            where = ", ".join(hit)
            stars.append({
                "key": key,
                "english": copy["english"],
                "korean": copy["korean"],
                "hanja": copy["hanja"],
                "branch": target,
                "pillars": hit,
                "basis": bases,
                "meaning": copy["meaning"],
                "line": (f"{copy['english']} ({copy['hanja']} {copy['korean']}) in the "
                         f"{where} branch {target} — {copy['meaning']}"),
            })

    # 空亡: the day pillar's cycle (and the year pillar's) leaves two branches
    # empty; a pillar sitting on one of them is the void of that cycle.
    void_branches: list[str] = []
    void_bases: list[str] = []
    for base_key in ("day", "year"):
        base = pillars[base_key]
        empty = _xun_void(base["stem"], base["branch"])
        void_bases.append(f"{base_key} {base['stem']}{base['branch']} → {' '.join(empty)}")
        for branch in empty:
            if branch not in void_branches:
                void_branches.append(branch)
    void_hit = [key for key in order if pillars[key]["branch"] in void_branches]
    void_line = ""
    if void_hit:
        copy = STAR_COPY["void"]
        void_line = (f"{copy['english']} ({copy['hanja']} {copy['korean']}) on the "
                     f"{', '.join(void_hit)} pillar — {copy['meaning']}")

    return {
        "stars": stars,
        "void": {
            "key": "void",
            "english": STAR_COPY["void"]["english"],
            "korean": STAR_COPY["void"]["korean"],
            "hanja": STAR_COPY["void"]["hanja"],
            "branches": void_branches,
            "bases": void_bases,
            "pillars": void_hit,
            "line": void_line,
        },
        "lines": [star["line"] for star in stars] + ([void_line] if void_line else []),
    }


def strength(chart: dict[str, Any]) -> dict[str, Any]:
    """신강·신약 — how much of the chart feeds the Day Master, and why.

    Counted, not guessed: the characters whose element is the day master's own
    (비겁) or the one that makes it (인성) stand on its side; the rest press on
    it. The month branch is the season, so it counts double — 득령 when it feeds
    the day master, 실령 when it does not.
    """
    dm = chart["day_master"]["element"]
    ally_elements = {dm, GENERATED_BY[dm]}
    oppose_elements = set(ELEMENTS) - ally_elements
    month_branch = chart["pillars"]["month"]["branch"]
    month_element = BRANCH_ELEMENT[month_branch]
    deukryeong = month_element in ally_elements
    support = oppose = 0
    span = 0
    for key in ("year", "month", "day", "hour"):
        pillar = chart["pillars"].get(key)
        if not pillar:
            continue
        for element in (pillar["stem_element"], pillar["branch_element"]):
            span += 1
            if element in ally_elements:
                support += 1
            else:
                oppose += 1
    support += 2 if deukryeong else 0
    oppose += 0 if deukryeong else 2
    bias = "strong" if support >= oppose else "weak"
    season = f"month branch {month_branch} ({month_element}) " + ("득령 — the season feeds it"
                                                                   if deukryeong else
                                                                   "실령 — the season does not feed it")
    line = (f"{bias} ({'신강' if bias == 'strong' else '신약'}) — {support} for the {dm} day master, "
            f"{oppose} against; {season}.")
    return {
        "bias": bias, "support": support, "oppose": oppose, "span": span,
        "deukryeong": deukryeong, "month_element": month_element,
        "ally": [name for name in ELEMENTS if name in ally_elements],
        "line": line,
    }


def gyeokguk(chart: dict[str, Any]) -> dict[str, str]:
    """격국 — the structure the month branch sets, from its main hidden stem."""
    month = chart["pillars"]["month"]
    main = HIDDEN_STEMS.get(month["branch"], ("",))[0]
    if not main:
        return {"stem": "", "english": "", "korean": "", "name": "", "line": ""}
    english, korean = ten_god(chart["day_master"]["stem"], main)
    return {
        "stem": main, "english": english, "korean": korean, "name": f"{korean}격",
        "line": f"{korean}격 ({english}) — month branch {month['branch']}'s main stem {main} is {english}.",
    }


def yongsin(chart: dict[str, Any]) -> dict[str, Any]:
    """용신 — the element that balances this chart, with the reason and its helper."""
    dm = chart["day_master"]["element"]
    made = strength(chart)
    resource, peer = GENERATED_BY[dm], dm
    output, wealth, officer = GENERATES[dm], CONTROLS[dm], CONTROLLED_BY[dm]
    if made["bias"] == "weak":
        primary, secondary = resource, peer
        why = f"under-fed, so 인성 {resource} steadies it and 비겁 {peer} stands by"
    else:
        primary, secondary = output, wealth
        why = f"it carries more than it needs, so 식상 {output} lets it flow and 재성 {wealth} gives it use"
    climate_bias = climate(chart)["bias"]
    warmth = "Fire" if climate_bias in ("cool", "cold") else ("Water" if climate_bias in ("dry", "hot") else "")
    return {
        "primary": primary, "secondary": secondary, "climate": warmth,
        "reason": why, "structure": made["bias"],
        "line": (f"{primary} first, {secondary} beside it — {why}"
                 + (f"; it leans {climate_bias}, so {warmth} warms it" if warmth else "")),
    }


def _chart_instant(chart: dict[str, Any]) -> datetime:
    """The birth instant this chart was drawn for (noon when the hour is unknown)."""
    inp = chart["input"]
    year, month, day = (int(part) for part in chart["solar_date"].split("-"))
    hour = inp["hour"] if inp.get("time_known") else 12
    minute = inp.get("minute") if inp.get("time_known") else 0
    local = datetime(year, month, day, hour or 0, minute or 0,
                     tzinfo=timezone(timedelta(hours=float(inp.get("tz_offset", 9.0)))))
    return local.astimezone(UTC)


def _cycle_index(stem_index: int, branch_index: int) -> int:
    for index in range(60):
        if index % 10 == stem_index and index % 12 == branch_index:
            return index
    raise SajuError("That stem and branch do not form one of the sixty pillars.")


def _daewoon_start(chart: dict[str, Any], direction: str) -> tuple[int, int]:
    """대운수 — years and months from birth to the turn the cycle is counted from."""
    instant = _chart_instant(chart)
    terms = jeol_instants(instant.astimezone(KST).year)
    if direction == "forward":
        target = next(moment for _, moment in terms if moment > instant)
    else:
        target = [moment for _, moment in terms if moment <= instant][-1]
    days = abs((target - instant).total_seconds()) / 86400.0
    years = int(days // 3)                      # three days make one year
    months = int(round((days % 3) * 4))         # one day makes four months
    if months >= 12:
        years, months = years + 1, months - 12
    return years, months


def daewoon_direction(chart: dict[str, Any]) -> str:
    """forward / backward / undetermined — 양남음녀 순행, 음남양녀 역행."""
    gender = (chart["input"].get("gender") or "unspecified")
    if gender not in ("male", "female"):
        return "undetermined"
    year_yang = STEM_YINYANG[chart["pillars"]["year"]["stem"]] == "Yang"
    return "forward" if (year_yang == (gender == "male")) else "backward"


def _daewoon_cycles(chart: dict[str, Any], direction: str, start_years: int, count: int) -> list[dict[str, Any]]:
    month = chart["pillars"]["month"]
    index = _cycle_index(month["stem_index"], month["branch_index"])
    step = 1 if direction == "forward" else -1
    birth = date.fromisoformat(chart["solar_date"])
    today = date.today()
    age_now = today.year - birth.year - ((today.month, today.day) < (birth.month, birth.day))
    cycles: list[dict[str, Any]] = []
    for number in range(1, max(count, 10) + 1):
        idx = (index + step * number) % 60
        stem_index, branch_index = idx % 10, idx % 12
        stem, branch = STEMS[stem_index], BRANCHES[branch_index]
        english, korean = ten_god(chart["day_master"]["stem"], stem)
        from_age = start_years + (number - 1) * 10
        to_age = from_age + 9
        cycles.append({
            "index": number, "from_age": from_age, "to_age": to_age,
            "ages": f"{from_age}–{to_age}",
            "hanja": stem + branch, "korean": STEMS_KO[stem_index] + BRANCHES_KO[branch_index],
            "stem": stem, "branch": branch,
            "stem_element": STEM_ELEMENT[stem], "branch_element": BRANCH_ELEMENT[branch],
            "ten_god": {"english": english, "korean": korean},
            "now": from_age <= age_now <= to_age,
        })
    # Five decades are enough for a reading, but the decade they are living in
    # must be one of them: a seeker of fifty is not served by their first four.
    current = next((index for index, cycle in enumerate(cycles) if cycle["now"]), None)
    if current is not None and current >= count:
        start = max(0, current - count + 2)
        kept = cycles[start:start + count]
        if start:
            kept[0]["ellipsis"] = True
        return kept
    return cycles[:count]


def daewoon(chart: dict[str, Any], count: int = 5) -> dict[str, Any]:
    """대운 — the ten-year cycles from the month pillar, with their start age.

    Direction follows the year stem's yin/yang and the seeker's gender; the count
    of years to the next (or previous) solar term, three days to a year, is 대운수.
    With no gender given the chart cannot choose one gate, so both are returned
    rather than a guess: the reading speaks of the day master and the decade it
    is actually in, and names the gate it is speaking from.
    """
    direction = daewoon_direction(chart)
    if direction == "undetermined":
        forward_years, forward_months = _daewoon_start(chart, "forward")
        backward_years, backward_months = _daewoon_start(chart, "backward")
        return {
            "direction": "undetermined",
            "forward": _daewoon_cycles(chart, "forward", forward_years, 5),
            "backward": _daewoon_cycles(chart, "backward", backward_years, 5),
            "start": {"forward": (forward_years, forward_months),
                      "backward": (backward_years, backward_months)},
        }
    years, months = _daewoon_start(chart, direction)
    year_stem = chart["pillars"]["year"]["stem"]
    gender = chart["input"].get("gender")
    reason = (f"{year_stem} is {'Yang' if STEM_YINYANG[year_stem] == 'Yang' else 'Yin'} and the "
              f"seeker is {gender}, so the cycles run {direction}")
    return {
        "direction": direction,
        "reason": reason,
        "start": {"years": years, "months": months, "text": f"{years}년 {months}개월" if months else f"{years}년"},
        "cycles": _daewoon_cycles(chart, direction, years, count),
    }


def luck_pillars(chart: dict[str, Any], count: int = 8) -> dict[str, Any]:
    """The 10-year cycles as a card in a row: pillar, ages, and the year band.

    The same cycles ``daewoon`` calculates — one direction, one 대운수 — written
    for a screen that shows the shape of a life without explaining any single
    cycle. What a cycle *does* in a given year is the paid reading's work, so no
    month and no date is in this block: the decade is named, its weather is not.
    """
    direction = daewoon_direction(chart)
    # With no gender the chart cannot pick a gate; the forward one is drawn and
    # the block says so, instead of leaving the row blank or guessing silently.
    gate = direction if direction in ("forward", "backward") else "forward"
    years, months = _daewoon_start(chart, gate)
    cycles = _daewoon_cycles(chart, gate, years, count)
    birth_year = date.fromisoformat(chart["solar_date"]).year
    row: list[dict[str, Any]] = []
    for cycle in cycles:
        god = cycle["ten_god"]
        row.append({
            "index": cycle["index"],
            "hanja": cycle["hanja"],
            "korean": cycle["korean"],
            "stem": cycle["stem"],
            "branch": cycle["branch"],
            "from_age": cycle["from_age"],
            "to_age": cycle["to_age"],
            "ages": cycle["ages"],
            "from_year": birth_year + cycle["from_age"],
            "to_year": birth_year + cycle["to_age"],
            "ten_god": {**god, "hanja": TEN_GOD_HANJA.get(god["korean"], "")},
            "now": bool(cycle.get("now")),
            "ellipsis": bool(cycle.get("ellipsis")),
        })
    start_text = f"{years}y {months}m" if months else f"{years}y"
    return {
        "direction": direction,
        "gate": gate,
        "start": {
            "years": years,
            "months": months,
            "text": start_text,
            "korean": f"{years}년 {months}개월" if months else f"{years}년",
        },
        "cycles": row,
        "current": next((cycle["hanja"] for cycle in row if cycle["now"]), ""),
        "note": ("" if direction != "undetermined" else
                 "Birth gender was not given, so these cycles are counted forward; "
                 "with it, the direction is fixed by the year stem and the gender."),
    }


def daewoon_context(chart: dict[str, Any], count: int = 5) -> str:
    """The 대운 block for the prompts, compact and quotable."""
    data = daewoon(chart, count)

    def cycle_line(cycle: dict[str, Any]) -> str:
        mark = " ← now" if cycle.get("now") else ""
        lead = "… " if cycle.get("ellipsis") else ""
        return f"{lead}{cycle['ages']} {cycle['hanja']} {cycle['ten_god']['korean']}{mark}"

    if data["direction"] == "undetermined":
        forward_years, forward_months = data["start"]["forward"]
        backward_years, backward_months = data["start"]["backward"]
        forward = " · ".join(cycle_line(c) for c in data["forward"][:count])
        backward = " · ".join(cycle_line(c) for c in data["backward"][:count])
        return (
            "## 대운 (10-year luck cycles, calculated — treat as fact)\n"
            "Gender not given — both gates: forward (woman), backward (man). Name that gate in half a "
            "sentence; never leave it unsaid.\n"
            f"  forward (woman) — 대운수 {forward_years}년 {forward_months}개월: {forward}\n"
            f"  backward (man) — 대운수 {backward_years}년 {backward_months}개월: {backward}"
        )
    start = data["start"]
    cycles = " · ".join(cycle_line(c) for c in data["cycles"])
    return (
        "## 대운 (10-year luck cycles, calculated — treat as fact)\n"
        f"{data['reason']} · 대운수 {start['text']} · each cycle ten years, counted from the month pillar\n"
        f"  {cycles}"
    )


def sewoon(year: int, chart: Optional[dict[str, Any]] = None) -> dict[str, Any]:
    """The pillar of ``year`` (from Ipchun) and its reading against ``chart`` when given.

    ``SEWOON_YEARS`` carries the long description written for the house year (2027).
    Any other year of the 60-cycle — the year a question asks about, or the one just
    behind — is read by the same arithmetic and gets the same fields, with a plain
    label in place of that year's essay (2026-12-18).
    """
    stem_index, branch_index = (year - 4) % 10, (year - 4) % 12
    stem, branch = STEMS[stem_index], BRANCHES[branch_index]
    spec = SEWOON_YEARS.get(year) or {
        "english_name": f"{year} New Year ({stem}{branch}年)",
        "theme": f"the {BRANCH_ANIMALS[branch_index]} year",
        "elements": (STEM_ELEMENT[stem], BRANCH_ELEMENT[branch]),
        "hidden_stems": "",
        "notes": (),
    }
    ipchun = _ipchun_utc(year).astimezone(KST)
    data: dict[str, Any] = {
        "year": year,
        "label": spec["english_name"],
        "theme": spec["theme"],
        "stem": stem,
        "branch": branch,
        "hanja": stem + branch,
        "korean": STEMS_KO[stem_index] + BRANCHES_KO[branch_index],
        "roman": f"{STEMS_ROMAN[stem_index]} {BRANCHES_ROMAN[branch_index]}",
        "stem_element": STEM_ELEMENT[stem],
        "branch_element": BRANCH_ELEMENT[branch],
        "yin_yang": f"{STEM_YINYANG[stem]} {STEM_ELEMENT[stem]}",
        "branch_yin_yang": "Yang" if branch_index % 2 == 0 else "Yin",
        "animal": BRANCH_ANIMALS[branch_index],
        "hidden_stems": spec["hidden_stems"],
        "cycle_number": (year - 4) % 60 + 1,
        "ipchun": ipchun.strftime("%Y-%m-%d %H:%M KST"),
        "notes": list(spec["notes"]),
    }
    if chart:
        day_stem = chart["day_master"]["stem"]
        god_en, god_ko = ten_god(day_stem, stem)
        data["day_master"] = f"{day_stem} ({chart['day_master']['yin_yang']} {chart['day_master']['element']})"
        data["ten_god"] = {
            "english": god_en,
            "korean": god_ko,
            "meaning": TEN_GOD_MEANING[god_ko],
        }
        data["branch_relations"] = {
            key: branch_relations(branch, pillar["branch"])
            for key, pillar in chart["pillars"].items()
        }
        counts = chart["elements"]
        percents = chart["element_percent"]
        support: dict[str, dict[str, Any]] = {}
        for element in spec["elements"]:
            count = counts.get(element, 0)
            if count == 0:
                state = "missing"
            elif percents.get(element, 0) >= 30:
                state = "strong"
            elif count == 1:
                state = "thin"
            else:
                state = "present"
            support[element] = {"count": count, "percent": percents.get(element, 0), "state": state}
        data["element_support"] = support
    return data


def _year_hanja(year: int) -> str:
    """The two characters of a year pillar (2026 → 丙午), without needing its spec."""
    return STEMS[(year - 4) % 10] + BRANCHES[(year - 4) % 12]


def _shared_year_note(year: int) -> str:
    """The one sentence that keeps a month from being called a year of the same name.

    2026 is 丙午 as a year, and 丙午 is also the month inside 2027 from 6 June to
    7 July. Without this line a reader wrote "this year's 丙午" about July 2027.
    """
    year_hanja = _year_hanja(year)
    bits: list[str] = []
    for other in (year - 1, year + 1):
        hanja = _year_hanja(other)
        if hanja == year_hanja:
            continue
        match = next((m for m in sewoon_months(year) if m["hanja"] == hanja), None)
        if match:
            bits.append(f"{other} is {hanja} as a year; {hanja} here is only its month "
                        f"{match['starts']}→{match['ends']}")
    return (" — " + "; ".join(bits)) if bits else ""


def sewoon_months(year: int, chart: Optional[dict[str, Any]] = None) -> list[dict[str, Any]]:
    """The twelve month pillars of a saju year, from its Ipchun to the next.

    Monthly luck (月運) is read by comparing a month's branch with the seeker's
    own branches — most of all the Day branch, the pillar Korean readers treat as
    the closest bond. Each month opens at its solar term (節), given here in KST,
    so a month can be named with the dates it actually covers.
    """
    start, end = _ipchun_utc(year), _ipchun_utc(year + 1)
    year_stem, year_branch = (year - 4) % 10, (year - 4) % 12
    terms = [(name, moment) for name, moment in jeol_instants(year)
             if start <= moment < end]
    day_branch = ((chart or {}).get("pillars", {}).get("day") or {}).get("branch")
    months: list[dict[str, Any]] = []
    for index, (name, moment) in enumerate(terms):
        # One second inside the term, so the month belongs to that term and not
        # to the one that closed a minute earlier.
        stem, branch, _ = month_pillar(moment + timedelta(seconds=1), year_stem)
        closes = terms[index + 1][1] if index + 1 < len(terms) else end
        stem_hanja, branch_hanja = STEMS[stem], BRANCHES[branch]
        item: dict[str, Any] = {
            "jeol": JEOL_HANJA.get(name, name),
            "jeol_english": JEOL_EN.get(name, name),
            "stem": stem_hanja,
            "branch": branch_hanja,
            "hanja": stem_hanja + branch_hanja,
            "korean": STEMS_KO[stem] + BRANCHES_KO[branch],
            "roman": f"{STEMS_ROMAN[stem]} {BRANCHES_ROMAN[branch]}",
            "element": f"{STEM_ELEMENT[stem_hanja]} / {BRANCH_ELEMENT[branch_hanja]}",
            "animal": BRANCH_ANIMALS[branch],
            "season": SEASON_BY_BRANCH[branch],
            "starts": moment.astimezone(KST).strftime("%Y-%m-%d"),
            "ends": closes.astimezone(KST).strftime("%Y-%m-%d"),
            "doubles_the_year": branch == year_branch,
            # A month's two characters can be the same two characters as a nearby
            # year (2026 is 丙午, and 丙午 is also the month inside 2027 from 6 June).
            # The years it shares a name with are carried here so no block can call
            # a month "this year's 丙午".
            "shares_year_name": [other for other in (year - 1, year, year + 1)
                                 if _year_hanja(other) == stem_hanja + branch_hanja],
            "year_hanja": _year_hanja(year),
        }
        if day_branch:
            item["day_relations"] = branch_relations(branch_hanja, day_branch)
        if chart:
            # What the month's own stem is to this Day Master, and whether the
            # month supplies the element the chart is thin in or heaps more of
            # the one it already carries — the honest version of "is this month
            # a help or a weight?". Both are calculated, never chosen.
            god_en, god_ko = ten_god(chart["day_master"]["stem"], stem_hanja)
            thin = set(chart["missing_elements"]) | {chart["weakest_element"]}
            heavy = chart["dominant_element"]
            month_elements = {STEM_ELEMENT[stem_hanja], BRANCH_ELEMENT[branch_hanja]}
            item["ten_god"] = {"english": god_en, "korean": god_ko}
            item["supplies"] = sorted(month_elements & thin)
            item["heaps"] = sorted(month_elements & {heavy}) if heavy not in thin else []
        months.append(item)
    return months


# Ten-god names that sound alarming in English before the meaning arrives.
TEN_GOD_HOOK_NOTE = {
    "편관": "the old name sounds harsher than the meaning",
    "겁재": "nothing is being stolen — it is money moving through other people's hands",
}

HOOK_RELATIONS = (
    ("clash (\u6c96)", "clashes (\u6c96) with",
     "a stretch of friction where old habits get shaken loose, not a disaster"),
    ("six-combination", "combines (\u516d\u5408) with", "the way a key finds its lock"),
    ("harm", "harms (\u5bb3)", "a small constant rubbing, the grain that catches"),
    ("punishment", "punishes (\u5211)", "the same knot tied a second time"),
    ("same branch", "doubles (\u4f0f\u541f)", "the same note struck twice, so it rings louder"),
)


def chart_hook(chart: dict[str, Any], year: int = 2027) -> list[str]:
    """One or two plain lines that tie the year pillar to this chart.

    Built only from what the engine already calculates \u2014 the Day Master, the ten-god
    relation of the year stem to it, how much of the year's stem element the chart
    already holds, and what the year branch does to the day branch. The picture comes
    first and the term second, so a visitor meets the meaning before the vocabulary.
    """
    s = sewoon(year, chart)
    dm = chart["day_master"]
    god = s["ten_god"]
    meaning = (god.get("meaning") or "").split(" \u2014 ")[0].strip()
    head = (f"{year} arrives as {s['hanja']} ({s['roman']}, {s['theme']})")
    head += (f" \u2014 a year of {meaning}." if meaning else ".")
    head += (f" Korean saju reads that as {god['english']} ({god['korean']}) against your "
             f"{dm['hanja']} {dm['roman']} {dm['yin_yang']} {dm['element']} Day Master")
    note = TEN_GOD_HOOK_NOTE.get(god["korean"])
    head += f" — {note}." if note else "."

    bits: list[str] = []
    stem_element = s["stem_element"]
    support = (s.get("element_support") or {}).get(stem_element) or {}
    state = support.get("state")
    span = 8 if "hour" in chart["pillars"] else 6
    if state == "missing":
        bits.append(f"Its {stem_element} has no counterpart anywhere in your chart.")
    elif state == "strong":
        bits.append(f"Its {stem_element} meets a chart that is already {round(support.get('percent') or 0)}% {stem_element}.")
    elif state == "thin":
        bits.append(f"Its {stem_element} finds a single {stem_element} among your {span} characters.")
    elif state:
        bits.append(f"Its {stem_element} finds {support.get('count')} of your {span} characters already in {stem_element}.")

    day_branch = (chart["pillars"].get("day") or {}).get("branch")
    relations = (s.get("branch_relations") or {}).get("day") or []
    for needle, phrase, gloss in HOOK_RELATIONS:
        if day_branch and any(needle in item for item in relations):
            bits.append(f"The {s['animal']} also {phrase} your Day branch {day_branch}. "
                        f"That is {gloss} — and it lands on the bond Korean readers read as "
                        "your closest.")
            break
    return [head, " ".join(bits)]


def _brief(relation: str) -> str:
    """A calculated relation with only its name kept: the gloss lives in the rules."""
    return (relation or "").split(" — ")[0].strip()


def twelve_stage(day_stem: str, branch: str) -> str:
    """The 십이운성 of one branch, seen from the day master.

    辛 day master on 巳 is 사(死); 甲 on 亥 is 장생(長生). A yang stem counts forward
    from its 장생 branch, a yin stem backward from its own, so the same branch reads
    differently under 甲 and 乙 — which is why the stage is a useful second voice on
    a pillar and never a replacement for the ten god.
    """
    table = _STAGE_BIRTH.get(day_stem)
    if not table or branch not in BRANCHES:
        return ""
    start, forward = table
    step = 1 if forward else -1
    return TWELVE_STAGES[((BRANCHES.index(branch) - start) * step) % 12]


def twelve_stages(chart: dict[str, Any]) -> dict[str, str]:
    """Every pillar's stage from this chart's day master, plus the current 대운's.

    The daewoon is the decade the seeker is living in, so it is the one stage that
    is about now rather than about what they were born with. With no gender the
    chart cannot pick a gate; the stage is then left out of that line instead of
    guessed from one gate.
    """
    stem = (chart.get("day_master") or {}).get("stem") or ""
    stages: dict[str, str] = {}
    for key in ("year", "month", "day", "hour"):
        pillar = (chart.get("pillars") or {}).get(key)
        if pillar:
            stages[key] = twelve_stage(stem, pillar["branch"])
    if stem:
        data = daewoon(chart, 5)
        cycles = data.get("cycles") or []
        current = next((cycle for cycle in cycles if cycle.get("now")), None)
        if current:
            stages["daewoon"] = twelve_stage(stem, current["branch"])
            stages["daewoon_pillar"] = current["hanja"]
            stages["daewoon_ages"] = current.get("ages") or ""
    return stages


def stage_line(chart: dict[str, Any]) -> str:
    """The 12운성 line for the prompts: short enough to sit inside the chart block.

    Written the way a Korean reader says it — ``Year 癸丑[쇠] · Month 甲寅[태]`` — so
    the model has the stage as a fact beside each pillar, and the current 대운's
    stage beside the decade it is living in.
    """
    stages = twelve_stages(chart)
    if not stages:
        return ""
    bits = []
    for key, label in (("year", "Year"), ("month", "Month"), ("day", "Day")):
        if stages.get(key):
            pillar = chart["pillars"][key]
            bits.append(f"{label} {pillar['hanja']}[{stages[key]}]")
    line = "12운성 " + " · ".join(bits)
    if stages.get("daewoon"):
        line += f" · 대운 {stages['daewoon_pillar']}[{stages['daewoon']}]"
    return line


def hidden_stem_context(chart: dict[str, Any]) -> str:
    """The 지장간 line for the prompts: every branch with the stems inside it.

    A branch is not one character, and the middle and residual stems (중기·여기)
    are where a chart keeps what it does not say out loud. Each one is read
    against the Day Master, so the line is a fact a reader can quote: "未 holds
    己 丁 乙 — 정인, 정관, 편재".
    """
    table = hidden_stem_table(chart)
    parts: list[str] = []
    for key in ("year", "month", "day", "hour"):
        pillar = chart["pillars"].get(key)
        rows = table.get(key) or []
        if not pillar or not rows:
            continue
        parts.append(f"{key} {pillar['branch']} "
                     + " ".join(f"{row['stem']}({row['god']['korean']})" for row in rows))
    if not parts:
        return ""
    return "Hidden stems (지장간, calculated): " + " · ".join(parts)


def natal_frame_lines(chart: dict[str, Any]) -> list[str]:
    """The 三合 and 半合 frames inside the natal chart, each with its pillars."""
    return [item["text"] for item in natal_interactions(chart)["items"]
            if item.get("kind") in ("trine", "half-trine")]


def symbolic_star_context(chart: dict[str, Any]) -> str:
    """The 신살 line: 桃花·驛馬·華蓋·空亡 where they actually fall, or say none.

    The old tables are arithmetic, not a mood: a chart with no star says so, and
    the reader is told never to fill the gap with an invented one.
    """
    data = symbolic_stars(chart)
    if not data["lines"]:
        return ("Symbolic stars (신살, calculated): none — no 桃花, 驛馬 or 華蓋 falls on "
                "these branches and no pillar sits in the void. Never invent one.")
    return "Symbolic stars (신살, calculated): " + " · ".join(data["lines"])


def current_month_context(chart: dict[str, Any], today: Optional[date] = None) -> str:
    """The solar-term month they stand in now, and the one after it, with dates.

    A seeker asks "will I get it next month", and the 2027 block begins at Ipchun:
    without this line the month they are actually in has no name in the chart at
    all, and a speech model fills the gap with a pillar of its own invention. The
    months come from the same jeol arithmetic as every other date here.
    """
    day = today or datetime.now(KST).date()
    months: list[dict[str, Any]] = []
    for year in (day.year - 1, day.year, day.year + 1):
        months = sewoon_months(year, chart)
        if any(m["starts"] <= day.isoformat() < m["ends"] for m in months):
            break
    index = next((i for i, m in enumerate(months)
                  if m["starts"] <= day.isoformat() < m["ends"]), None)
    if index is None:
        return ""
    this = months[index]
    bits = [f"this month {this['hanja']} {this['animal']}, {this['starts']} to {this['ends']}"]
    if index + 1 < len(months):
        after = months[index + 1]
        bits.append(f"the next one {after['hanja']} {after['animal']}, {after['starts']} to "
                    f"{after['ends']}")
    return ("This month and the next (calculated, from the solar terms — the only months that "
            "cover \"now\" and \"next month\"): " + "; ".join(bits) + ".")


def prompt_context(chart: dict[str, Any], *, demo: bool = False,
                   question: str = "", outlook: bool = True) -> str:
    """The chart written out for the AI master's instructions (English).

    Compact on purpose. The rules are short, so this block is most of what the
    model reads — and every line in it is a fact the master can quote: the
    pillars, the ten gods, the meetings already inside the chart, the
    temperature it was born into, the 2027 year and the months that meet it.

    A paid reading gets the year pillar and the month windows, because that is
    where its answers land. The free minute gets the quick hits instead: it has
    sixty seconds, two months named in its own note, and no time for the year.

    ``question`` is what the seeker typed or said. When it names a year, an age
    or a life stage — "at seven", "in 1979", "when I was a child" — that stretch
    is calculated and carried here; when it asks the reader to guess the past,
    the three turning points of the whole life ride along with it. Both blocks
    are empty for a question that names no time, so the chart keeps its size.
    """
    p = chart["pillars"]
    dm = chart["day_master"]
    elements = chart["elements"]
    percent = chart["element_percent"]
    input_info = chart["input"]
    time_text = (
        f"{input_info['hour']:02d}:{input_info['minute']:02d} local"
        if chart["unknown_time"] is False
        else "time unknown"
    )

    pillars = []
    for key in ("year", "month", "day", "hour"):
        item = p.get(key)
        pillars.append(f"{key} {item['hanja']} {item['stem_element']} / {item['branch_element']}, "
                       f"{item['animal']}" if item
                       else f"{key} unknown")
    gods = []
    for key in ("year", "month", "day", "hour"):
        pillar = p.get(key)
        if not pillar:
            continue
        if key == "day":
            gods.append(f"day {pillar['stem']} the self")
            continue
        english, korean = ten_god(dm["stem"], pillar["stem"])
        gods.append(f"{key} {pillar['stem']} {english} ({korean})")
    # The period the question itself names, and — when the question is a probe —
    # the three years of the whole life that moved it most. Empty strings when the
    # question names nothing, so an ordinary reading is not charged for them.
    asked = asked_years_context(chart, question) if question else ""
    turning = turning_points_context(chart, question) if question else ""
    asked_block = (asked + "\n\n") if asked else ""
    turning_block = (turning + "\n\n") if turning else ""
    # The year this question is read on: the house year needs no extra block, but a
    # question that names its own year gets that year's pillar and months, so the
    # answer is not written from next year's letters (2026-12-18).
    read_year = asked_year(question, chart=chart) if question else VERDICT_YEAR
    asked_year_block = ("" if read_year == VERDICT_YEAR
                        else asked_year_context(chart, read_year) + "\n\n")
    # "언제쯤 좋을까" names no year: instead of one fixed year's block, the years
    # ahead are laid out (this year + four) with the decade and each year's marks,
    # so the reader picks the year the chart actually leans to (2026-12-18).
    timing = (timing_outlook_context(chart, question)
              if question and outlook and asks_which_year(question) else "")
    timing_block = (timing + "\n\n") if timing else ""
    meetings = []
    order = ("year", "month", "day", "hour")
    for index, first in enumerate(order):
        for second in order[index + 1:]:
            a, b = p.get(first), p.get(second)
            if not a or not b:
                continue
            found = branch_relations(a["branch"], b["branch"])
            if found:
                meetings.append(f"{first} {a['branch']} & {second} {b['branch']} "
                                + ", ".join(_brief(item) for item in found))
    # The meetings nearest the self first, and never a wall of them: a chart can
    # carry six, and the reader only needs the ones that touch the Day or Month.
    meetings = sorted(meetings, key=lambda line: 0 if line.startswith(("day", "month")) else 1)[:4]
    warmth = climate(chart)
    plain = chart.get("plain") or plain_chart(chart)
    made = strength(chart)
    structure = gyeokguk(chart)
    balance = yongsin(chart)
    branch_gods = branch_ten_gods(chart)
    stems = stem_meetings(chart)
    stage_text = stage_line(chart)
    gender = input_info['gender'] if input_info['gender'] != 'unspecified' else 'gender not given'

    if demo:
        hits = "\n".join("- (" + hit["kind"] + ") " + hit["line"]
                          for hit in inner_patterns(chart) if hit["kind"] != "climate")
        return f"""
# THE SEEKER'S CHART (calculated — treat as fact)

{input_info['name'] or 'no name given'} · {input_info['gender'] if input_info['gender'] != 'unspecified' else 'gender not given'} · born {chart['solar_date']} {time_text}, {input_info['tz_label']}
Four Pillars: {chart['four_pillars']} ({sum(1 for k in ('year','month','day','hour') if k in p)} of 4) — day master {dm['hanja']} ({dm['roman']}), {dm['yin_yang']} {dm['element']}, season {chart['season']}
Elements: {' · '.join(f'{name} {elements[name]} {percent[name]:.0f}%' for name in ELEMENTS)} · dominant {chart['dominant_element']} · missing {', '.join(chart['missing_elements']) or 'none'}
## THE QUICK HITS (pick one)
{hits}
{current_month_context(chart)}
{past_short_context(chart)}
{asked_block}{turning_block}{asked_year_block}{timing_block}## Day image
{(plain.get('day') or {}).get('line', '')}
""".strip()

    return f"""
# THE SEEKER'S CHART (calculated — treat as fact)

{input_info['name'] or 'no name given'} · {gender} · born {chart['solar_date']} {time_text}, {input_info['tz_label']}
Four Pillars: {chart['four_pillars']} ({sum(1 for k in ('year','month','day','hour') if k in p)} of 4, hour {'known' if 'hour' in p else 'unknown'})
  {' · '.join(pillars)}
Day Master {dm['hanja']} ({dm['roman']}) — {dm['yin_yang']} {dm['element']} · season {chart['season']}, {chart['season_element']} rules · 격국 {structure['name'] or 'n/a'}
Elements: {' · '.join(f'{name} {elements[name]} {percent[name]:.0f}%' for name in ELEMENTS)} · dominant {chart['dominant_element']} · weakest {chart['weakest_element']} · missing {', '.join(chart['missing_elements']) or 'none'}
{('Boundary note: ' + chart['boundary_note']) if chart['boundary_note'] else ''}
Ten gods (十神, calculated): {' · '.join(gods)} · branch main stems (지지 본기): {' · '.join(f"{key} {item['stem']} {item['korean']}" for key, item in branch_gods.items())}
Meetings inside the chart (branch relations): {' · '.join(meetings) if meetings else 'none — no combination, clash, harm or punishment'}
{('Frames in the chart (三合·半合): ' + ' · '.join(natal_frame_lines(chart))) if natal_frame_lines(chart) else ''}
Stems (천간): {' · '.join(stems) if stems else 'none'}
{hidden_stem_context(chart)}
{symbolic_star_context(chart)}
Temperature it was born into (調候, 한난조습): {warmth['bias']} — Fire {warmth['fire']}, Water {warmth['water']}, month branch {warmth['month_branch']} ({warmth['season']}).
Day-master strength (신강·신약, calculated): {made['line']}
Structure (격국, calculated): {structure['line'] or 'not set by the month branch'}
Yongsin (용신, calculated): {balance['line']}.
{stage_text}

{daewoon_context(chart)}

{past_years_context(chart)}

{asked_block}{turning_block}{current_month_context(chart)}

{asked_year_block}{sewoon_context(chart)}

{sewoon_month_context(chart, read_year)}

{timing_block}
## Day image
{(plain.get('day') or {}).get('line', '')}
""".strip()


def chart_summary_lines(chart: dict[str, Any]) -> list[str]:
    """Short human-readable lines used in the HTML report header."""
    p = chart["pillars"]
    dm = chart["day_master"]
    lines = [
        f"Day Master: {dm['hanja']} {dm['roman']} ({dm['yin_yang']} {dm['element']})",
        f"In plain English: {day_pillar_plain(chart)['line']}",
        f"Four Pillars: {chart['four_pillars']}",
        f"Season: {chart['season']} · {chart['dominant_element']} dominant",
    ]
    if chart["missing_elements"]:
        lines.append("Missing element(s): " + ", ".join(chart["missing_elements"]))
    if chart["unknown_time"]:
        lines.append("Birth time unknown — the Hour Pillar is not used")
    return lines


# ---------------------------------------------------------------------------
# Plain English: the same chart said the way a friend would say it
# ---------------------------------------------------------------------------
# 庚, 沖 and "Direct Officer" are exact words, and they mean nothing to someone who
# has never met Korean saju. Every screen that shows a chart — the free result, the
# reading room, the written report — carries one line of everyday English beside the
# term, drawn only from what this engine already calculated and never adding a fact.

# The ten stems as pictures, with the trait each one is read for.
STEM_PLAIN = {
    "甲": ("a tall tree", "grows straight up and wants to be the one others shelter under"),
    "乙": ("a climbing vine", "finds the gap in the wall and gets through it without breaking"),
    "丙": ("the midday sun", "warm, open and impossible to miss"),
    "丁": ("a candle flame", "a small steady light that warms whoever sits close"),
    "戊": ("a mountain", "unhurried, hard to move, and slower to show feeling than to keep a promise"),
    "己": ("a garden bed", "patient, practical, always quietly making something grow"),
    "庚": ("cold steel", "decisive and honest, and blunter than it means to be"),
    "辛": ("a cut jewel", "precise and refined, quick to notice the one small flaw"),
    "壬": ("a wide river", "restless and resourceful, always somewhere downstream"),
    "癸": ("deep water", "quiet and absorbing, much deeper than it looks"),
}

# The twelve branches as the ground the stem is standing on.
BRANCH_PLAIN = {
    "子": ("deep water at night", "calm on the surface and moving quietly underneath"),
    "丑": ("a frozen field in late winter", "slow to start and slower to give up"),
    "寅": ("a tree in its first spring", "bold, forward, and needing room to move"),
    "卯": ("a young grove in spring", "quick and gentle, bending instead of breaking"),
    "辰": ("a riverbank in spring rain", "adaptable, and holding more inside than it shows"),
    "巳": ("fire in a closed stove", "warm on the inside, cool on the outside"),
    "午": ("full sun at noon", "open, fast, and hard to hold still"),
    "未": ("dry summer earth", "soft on top and steady underneath"),
    "申": ("a blade in autumn", "sharp, quick, and fond of a puzzle"),
    "酉": ("a polished mirror", "exacting, clear, and never missing a small detail"),
    "戌": ("dry autumn hills", "loyal, watchful, and slow to forget"),
    "亥": ("deep night water", "generous, absorbs everything, and needs its rest"),
}

# (one-word feel, how it shows up in a life)
ELEMENT_PLAIN = {
    "Wood": ("growth", "the urge to start things and keep them growing"),
    "Fire": ("warmth", "being seen, and the light you give off"),
    "Earth": ("ground", "home, steadiness, holding things together"),
    "Metal": ("edge", "standards, decisions, finishing things properly"),
    "Water": ("flow", "feeling, thinking ahead, moving around an obstacle"),
}

PILLAR_PLAIN = {
    "year": ("the world you were born into", "what people meet first, and the ground your childhood stood on"),
    "month": ("the weather you work in", "your work, your daily environment, the years you built a life in"),
    "day": ("you, at the core", "the self everything else in the chart is read against"),
    "hour": ("later life and private hopes", "the plans you keep to yourself, and the years after the work"),
}

# What a meeting between two branches reads like, in one everyday word.
RELATION_WORDS = {
    "clash": "friction",
    "six-combination": "click",
    "trine": "alignment",
    "harm": "rubbing",
    "punishment": "knot",
    "same branch": "doubled note",
}

# A month that meets the Day branch as a combination is an opening; one that meets it as a
# clash, harm or punishment asks for pacing. The free screens name exactly one of each.
OPENING_RELATIONS = ("six-combination", "trine affinity")
PACING_RELATIONS = ("clash", "harm", "punishment", "same branch")


def day_pillar_plain(chart: dict[str, Any]) -> dict[str, str]:
    """The Day pillar as one image and one sentence anyone can nod at.

    ``short`` is the picture ("cold steel"), ``line`` is the whole sentence the cards
    show, and ``image`` pairs the stem's picture with the branch underneath it.
    """
    pillar = chart["pillars"].get("day") or {}
    stem = pillar.get("stem") or chart["day_master"]["stem"]
    branch = pillar.get("branch") or ""
    stem_image, stem_trait = STEM_PLAIN.get(stem, ("a person", "carries their own weather"))
    branch_image, branch_trait = BRANCH_PLAIN.get(branch, ("open ground", "takes the shape of what is around it"))
    image = f"{stem_image} with {branch_image} underneath"
    line = (f"Like {stem_image} — {stem_trait}, with {branch_image} underneath: "
            f"{branch_trait}.")
    return {
        "pillar": (pillar.get("hanja") or stem),
        "image": image,
        "short": stem_image,
        "branch": branch_image,
        "line": line,
    }


def _relation_kinds(items: list[str]) -> list[str]:
    """Which branch relations a list of relation strings actually contains."""
    found: list[str] = []
    for needle, kind in (("same branch", "same branch"), ("clash", "clash"),
                         ("six-combination", "six-combination"), ("harm", "harm"),
                         ("punishment", "punishment"), ("trine", "trine")):
        if any(needle in item for item in items):
            found.append(kind)
    return found


def _meets(month: dict[str, Any], words: tuple[str, ...]) -> bool:
    return any(word in relation for relation in month["day_relations"] for word in words)


def relation_words(relations: list[str]) -> list[str]:
    """The everyday words for the branch meetings in a list of relation strings."""
    return [RELATION_WORDS[kind] for kind in _relation_kinds(relations or [])]


def with_article(word: str) -> str:
    """'a click', 'an alignment' — so a relation word can sit inside a sentence."""
    return ("an " if word[:1].lower() in "aeiou" else "a ") + word


def pattern_notes(chart: dict[str, Any], year: int = 2027) -> dict[str, Any]:
    """The 2027 months that meet this chart, and the relation it already carries.

    Everything here is calculated: the month windows come from ``sewoon_months`` and the
    repetition is a relation kind that appears both between the chart's own pillars and
    between a 2027 month and the Day branch. That is the honest version of "why the same
    pattern keeps showing up" — the same meeting, said twice — and it never claims that
    anything will happen.
    """
    day_branch = (chart["pillars"].get("day") or {}).get("branch") or ""
    months = sewoon_months(year, chart) if day_branch else []
    related = [month for month in months if month.get("day_relations")]
    pacing = next((m for m in related if _meets(m, PACING_RELATIONS)), None)
    opening = next((m for m in related if _meets(m, OPENING_RELATIONS) and m is not pacing), None)

    # What the chart already does to its own Day branch — the repetition to build on.
    own_against: dict[str, list[str]] = {}
    own_by_kind: dict[str, str] = {}
    for key in ("year", "month", "hour"):
        pillar = chart["pillars"].get(key)
        if not pillar or not day_branch:
            continue
        relations = branch_relations(day_branch, pillar["branch"])
        if not relations:
            continue
        own_against[key] = relations
        for kind in _relation_kinds(relations):
            own_by_kind.setdefault(kind, key)

    repeat = ""
    month_kinds = _relation_kinds((pacing or opening or {}).get("day_relations") or [])
    shared = [kind for kind in month_kinds if kind in own_by_kind]
    if pacing and opening and shared:
        kind = shared[0]
        where = own_by_kind.get(kind, "month")
        first, second = sorted((pacing, opening), key=lambda m: m["starts"])
        repeat = (f"Inside their own chart the Day branch {day_branch} already meets the {where} "
                  f"branch with the same {RELATION_WORDS[kind]}; {year} brings that meeting back twice — "
                  f"the {first['animal']} month from {first['starts']} and the "
                  f"{second['animal']} month from {second['starts']}.")
    elif pacing and opening:
        first, second = sorted((pacing, opening), key=lambda m: m["starts"])
        repeat = (f"In {year} two months meet their Day branch {day_branch}: the {first['animal']} month "
                  f"from {first['starts']} and the {second['animal']} month from {second['starts']}; "
                  "one asks more of them than the other, and the reading says which is which.")
    elif related:
        month = related[0]
        repeat = (f"In {year} the {month['animal']} month from {month['starts']} meets their Day branch "
                  f"{day_branch} — the closest bond Korean readers read.")

    return {
        "pacing": pacing,
        "opening": opening,
        "repeat": repeat,
        "own_relations": own_against,
        "shared_kinds": shared,
    }


def _decisive_thin(chart: dict[str, Any]) -> str:
    """The element this chart holds least — missing first, then the thinnest."""
    return ((chart.get("missing_elements") or [chart.get("weakest_element") or ""]) or [""])[0]


def decisive_month(chart: dict[str, Any], year: int = 2027) -> Optional[dict[str, Any]]:
    """The ONE month of ``year`` this chart calls decisive — the single source of truth.

    Every surface that names a decisive month reads it from here: the free result
    card (``teaser2027.free_month``), the room's paywall teaser
    (``teaser2027.teaser_hook``), the free 60-second chat's closing clause
    (``open_variable`` and ``topic_focus``) and the month-window block every
    prompt carries (``sewoon_month_context``). One chart, one month, everywhere.

    The pick, in order: the month that meets the Day branch as an opening (a
    combination or trine — the door the year leaves unlocked); when the chart
    has none, the month that asks it to pace (clash, harm, punishment); when
    neither, the month that supplies the element the chart holds least; when even
    that is absent, a month that doubles the year's own branch, then the year's
    first month.
    """
    day_branch = (chart.get("pillars", {}).get("day") or {}).get("branch") or ""
    if not day_branch:
        return None
    months = sewoon_months(year, chart)
    if not months:
        return None
    notes = pattern_notes(chart, year)
    thin = _decisive_thin(chart)
    carry = next((month for month in months
                  if thin and thin in (STEM_ELEMENT[month["stem"]],
                                       BRANCH_ELEMENT[month["branch"]])), None)
    chosen = notes.get("opening") or notes.get("pacing") or carry
    if chosen:
        return chosen
    return next((month for month in months if month.get("doubles_the_year")),
                months[0] if months else None)


def decisive_month_context(chart: dict[str, Any], year: int = 2027) -> str:
    """One prompt line for the decisive month, with its dates and its meeting.

    The same month ``decisive_month`` gives the free card and the free chat, so a
    model answering about the year's turning point reads one month and never has
    to choose between the windows below it.
    """
    month = decisive_month(chart, year)
    if not month:
        return ""
    god = month.get("ten_god") or {}
    rel = ", ".join(_brief(item) for item in month.get("day_relations") or []) or "no direct meeting"
    bits = [f"{month['hanja']} ({month['animal']} month) {month['starts']} → {month['ends']}", rel]
    if god:
        bits.append(f"month stem {month['stem']} is {god['english']} ({god['korean']})")
    return " · ".join(bits)


# The free chart may name the two months — that is what makes the card feel read —
# but never their dates. The calendar is the one thing the five minutes add to a
# chart that has already given away everything else, so both dates are replaced
# by this seal wherever the free page can see them. The seal strings live here so
# the one-more-thing card and the three lock cards promise it in the same words.
SEAL_BADGE = "\u2588\u2588\u2588\u2588 2027"
CURIOSITY_SEAL_LINE = "Both exact dates unlock inside your five-minute reading."
CURIOSITY_SEAL_LINE_ONE = "The exact date unlocks inside your five-minute reading."

_DATE_IN_TEXT = re.compile(r"\d{4}-\d{2}-\d{2}")


def seal_dates(text: str) -> str:
    """Any calendar date in a line the free page can see becomes the seal."""
    return _DATE_IN_TEXT.sub(SEAL_BADGE, text or "")


def _sealed_month(month: Optional[dict[str, Any]]) -> Optional[dict[str, Any]]:
    """A 2027 window as the free page may hold it: what meets the Day branch, never when.

    The animal and the branch are what make the card checkable against the chart drawn
    above it; ``starts`` and ``ends`` are the calendar the five minutes sell.
    """
    if not month:
        return None
    return {key: month[key] for key in ("animal", "hanja", "day_relations") if key in month}


def seal_curiosity(card: dict[str, Any]) -> dict[str, Any]:
    """The one-more-thing card as the free page may see it: every date sealed.

    The card is written sealed already; this is the second lock, and it sits on the
    public response so that a future phrasing which slipped a date back into the
    sentence would still reach the page as a seal and not as the calendar.
    """
    sealed = dict(card or {})
    sealed["line"] = seal_dates(sealed.get("line") or "")
    sealed["repeat"] = seal_dates(sealed.get("repeat") or "")
    for key in ("pacing", "opening"):
        sealed[key] = _sealed_month(sealed.get(key))
    return sealed


def curiosity_hook(chart: dict[str, Any], year: int = 2027) -> dict[str, Any]:
    """The one line that leaves a visitor wanting the reading.

    A question they can answer only by staying, and a line built from their own chart:
    the two 2027 windows that meet their Day branch, and — where the chart has one — the
    same relation already sitting inside it. The months are named by their animals and
    both dates stay sealed: the calendar is what the five minutes open. No fear, no
    promise, no invented month.
    """
    question = "Why does the same pattern keep showing up?"
    notes = pattern_notes(chart, year)
    pacing, opening = notes["pacing"], notes["opening"]
    day_branch = (chart["pillars"].get("day") or {}).get("branch") or ""

    if pacing and opening:
        first, second = sorted((pacing, opening), key=lambda m: m["starts"])
        head = (f"Your {day_branch} day branch meets 2027 in two places — the {first['animal']} "
                f"month and the {second['animal']} month, both sealed.")
        if notes["shared_kinds"]:
            kind = notes["shared_kinds"][0]
            line = (f"{head} One of them repeats the {RELATION_WORDS[kind]} your own chart already "
                    "carries. That is the pattern — the five minutes name it, dates and all.")
        else:
            line = (f"{head} One asks more of you than the other. The five minutes say which is "
                    "which, dates and all.")
    elif notes["pacing"] or notes["opening"]:
        month = notes["opening"] or notes["pacing"]
        line = (f"In 2027 the {month['animal']} month meets your {day_branch} day branch — the bond "
                "Korean readers read closest. The five minutes give its dates and say what it asks "
                "of you.")
    else:
        s = sewoon(year, chart)
        support = (s.get("element_support") or {}).get(s["stem_element"]) or {}
        percent = support.get("percent")
        if support.get("state") == "missing":
            line = (f"{year} brings {s['stem_element']}, the one element your chart holds none of. "
                    "The five minutes say what that door opens onto.")
        elif percent:
            line = (f"{s['stem_element']} already fills {round(percent)}% of your chart and {year} adds "
                    "more of it — the same note, struck louder. The five minutes say whether to lean "
                    "on it or pace it.")
        else:
            line = ""

    sealed = bool(pacing or opening)
    return {
        "question": question,
        "line": line,
        # The repetition sentence is written for the paid screens with the dates in
        # it; on the free card it says the same thing with the seal in their place.
        "repeat": seal_dates(notes["repeat"]),
        "sealed": sealed,
        "badge": SEAL_BADGE if sealed else "",
        "sealed_line": ((CURIOSITY_SEAL_LINE if (pacing and opening) else CURIOSITY_SEAL_LINE_ONE)
                        if sealed else ""),
        "pacing": _sealed_month(pacing),
        "opening": _sealed_month(opening),
    }


# ---------------------------------------------------------------------------
# The seals: what this chart already knows and will not name yet
# ---------------------------------------------------------------------------
# The free chart gives a visitor every fact it can check — the pillars, the Day
# Master, the element balance, the year's ten-god relation. What it keeps back is
# the month: the calendar fact that turns a chart into a plan. Each card below is
# one calculated thing (a month that presses on the Day branch, a month that
# supplies the element the chart lacks, the element the charm answers) with the
# dates kept for the five minutes. Nothing is invented, and every term on a card
# can be checked against the chart drawn above it — the visitor who feels seen is
# feeling the arithmetic, not a horoscope.

# SEAL_BADGE, the one seal string, is defined with the curiosity card above so the
# free page and these cards promise the same thing in the same words.

# How a 2027 month can meet the Day branch, said in two parts: the verb phrase
# that names the relation, and the everyday gloss that follows it.
FRICTION_SAY = {
    "clash": ("clash (\u6c96)", "a stretch of friction that shakes old habits loose"),
    "punishment": ("repeat a knot (\u5211)", "the same knot tied a second time, so it is worth "
                                             "noticing which knot it is"),
    "harm": ("rub (\u5bb3)", "a small constant catching, the grain that wears a thing thin"),
    "same branch": ("double (\u4f0f\u541f)", "the same note struck twice, so it rings louder"),
}


def _seal(key: str, title: str, body: str, note: str, badge: str = SEAL_BADGE) -> dict[str, str]:
    return {"key": key, "title": title, "badge": badge, "body": body, "note": note}


def _counts_line(chart: dict[str, Any], element: str) -> str:
    """'0 of 8 characters are Wood' / '1 of 8 characters is Wood'."""
    counts = chart.get("elements") or {}
    count = counts.get(element, 0)
    total = sum(counts.values()) or 1
    verb = "is" if count == 1 else "are"
    return f"{count} of {total} characters {verb} {element}"


def _watch_seal(chart: dict[str, Any], months: list[dict[str, Any]], year: int) -> dict[str, str]:
    """The month that presses hardest on the Day branch — named by its branch only.

    The branch of the month is what makes the card checkable ('your \u5348 day branch,\n    the \u5b50 month'); the dates it runs, which are what a plan needs, stay for the
    five minutes.
    """
    day_branch = (chart["pillars"].get("day") or {}).get("branch") or ""
    scored: list[tuple[int, str, str, dict[str, Any]]] = []
    for month in months:
        for kind in _relation_kinds(month.get("day_relations") or []):
            if kind in KIND_WEIGHT:
                scored.append((KIND_WEIGHT[kind], month["starts"], kind, month))
    if scored:
        # Heaviest friction first; the earlier month wins a tie, so the card is
        # stable for the same chart on every request.
        scored.sort(key=lambda item: (-item[0], item[1]))
        _, _, kind, month = scored[0]
        verb, gloss = FRICTION_SAY[kind]
        body = (f"Your Day branch {day_branch} and 2027's {month['branch']} month "
                f"{verb} — {gloss}. In that stretch a money or a heart decision is "
                f"better slept on than made in the heat of it.")
        note = "Its dates \u2014 and the ten days either side \u2014 are named in your five minutes."
        return _seal("watch", f"{year} Watch-Out Month", body, note)

    # A chart always has a clashing month among the twelve, so this is only a
    # guard: say the true thing about the year instead of inventing a month.
    sewoon_year = sewoon(year, chart)
    kinds = _relation_kinds((sewoon_year.get("branch_relations") or {}).get("day") or [])
    if kinds:
        body = (f"No {year} month meets your Day branch {day_branch} as friction this year; the "
                f"year itself brings a {RELATION_WORDS[kinds[0]]} to it. The card is still the "
                f"question a month would ask — when it lands, and how to pace it.")
    else:
        body = (f"No {year} month meets your Day branch {day_branch} as friction, and the year's "
                f"own branch leaves it be: the weight this year sits in the element rather than "
                f"the calendar.")
    note = "How the year lands on your chart, month by month, is in your five minutes."
    return _seal("watch", f"{year} Watch-Out Month", body, note)


def _breakthrough_seal(chart: dict[str, Any], months: list[dict[str, Any]], year: int) -> dict[str, str]:
    """The month that brings the element this chart is thinnest in.

    ``missing_elements`` first (a chart with no Water at all), then the weakest
    count. A month is preferred when it carries the element in both its stem and
    its branch, and when it also clicks with the Day branch.
    """
    target = (chart.get("missing_elements") or [chart.get("weakest_element") or ""])[0]
    if not target:
        return _seal("breakthrough", f"{year} Breakthrough Window",
                     "Every element is present in this chart, so the year is read by balance "
                     "rather than by absence.",
                     "Which month carries the balance forward is in your five minutes.")
    candidates: list[tuple[int, int, str, dict[str, Any], bool]] = []
    for month in months:
        stem_element = STEM_ELEMENT[month["stem"]]
        branch_element = BRANCH_ELEMENT[month["branch"]]
        if target not in (stem_element, branch_element):
            continue
        both = stem_element == target and branch_element == target
        opening = _meets(month, OPENING_RELATIONS)
        candidates.append(((1 if both else 0), (1 if opening else 0), month["starts"], month, both))
    missing = target in (chart.get("missing_elements") or [])
    if candidates:
        candidates.sort(key=lambda item: (-item[0], -item[1], item[2]))
        _, _, _, month, both = candidates[0]
        where = (f"in both its stem and its branch" if both
                 else f"in its {'stem' if STEM_ELEMENT[month['stem']] == target else 'branch'}")
        opening_note = (" and clicks (\u516d\u5408) with your Day branch"
                        if _meets(month, OPENING_RELATIONS) else "")
        if missing:
            lead = (f"Your chart holds no {target} at all — {_counts_line(chart, target)}. "
                    f"In {year} one month brings {target} {where}{opening_note}: the window "
                    f"when a document, a move or a first meeting goes through instead of "
                    f"sticking.")
        else:
            lead = (f"Your chart holds {target} thin — {_counts_line(chart, target)} — the "
                    f"element you are forever borrowing from other people. In {year} one "
                    f"month brings {target} {where}{opening_note}: the window when a document, "
                    f"a move or a first meeting goes through instead of sticking.")
        note = "The month, and the ten days it runs, open in your five minutes."
        return _seal("breakthrough", f"{year} Breakthrough Window", lead, note)

    return _seal("breakthrough", f"{year} Breakthrough Window",
                 f"No {year} month carries the {target} this chart is thin in. The year asks "
                 f"for it to be built instead — the work, and the people who lend it to you, "
                 f"are what the five minutes are for.",
                 "Where it has to be built, and with whom, is in your five minutes.")


def _charm_seal(chart: dict[str, Any], year: int) -> dict[str, str]:
    """The element the chart is thin in, and the line the charm keeps sealed."""
    master = chart["day_master"]
    target = (chart.get("missing_elements") or [chart.get("weakest_element") or ""])[0]
    if not target:
        target = chart.get("weakest_element") or ""
    body = (f"{target} is what this chart carries least: {_counts_line(chart, target)}. "
            f"Your {year} \ubd80\uc801 is washed in {master['element']}, the aura of your "
            f"{master['hanja']} {master['roman']} Day Master, and the one warm line written "
            f"under its seal says where to borrow {target} this year, and in which month to ask "
            f"for it.")
    note = "The seal is already cut from this chart; the line under it stays sealed until the five minutes."
    return _seal("charm", f"Hidden Weakness & {year} Talisman", body, note)


def lock_hooks(chart: dict[str, Any], year: int = 2027) -> list[dict[str, str]]:
    """The three seals a one-person free chart ends on: watch, window, charm.

    Calculated from the same ``sewoon_months`` the paid reading uses, so the months
    named here are the months the five minutes explain. No model call, no cost.
    """
    day_branch = (chart["pillars"].get("day") or {}).get("branch") or ""
    months = sewoon_months(year, chart) if day_branch else []
    return [_watch_seal(chart, months, year),
            _breakthrough_seal(chart, months, year),
            _charm_seal(chart, year)]



def plain_chart(chart: dict[str, Any], year: int = 2027) -> dict[str, Any]:
    """Everything the screens say beside the chart terms, in one block."""
    day = day_pillar_plain(chart)
    pillars: dict[str, dict[str, str]] = {}
    for key in ("year", "month", "day", "hour"):
        pillar = chart["pillars"].get(key)
        if not pillar:
            continue
        role, detail = PILLAR_PLAIN[key]
        element = pillar["stem_element"]
        pillars[key] = {
            "role": role,
            "detail": detail,
            "element": element,
            "feel": ELEMENT_PLAIN[element][0],
            "line": f"{role[0].upper() + role[1:]} — {ELEMENT_PLAIN[element][1]}.",
        }
    elements = {name: {"short": ELEMENT_PLAIN[name][0], "line": ELEMENT_PLAIN[name][1]}
                for name in ELEMENTS}
    dm_element = chart["day_master"]["element"]
    return {
        "day": day,
        "day_master": (f"{chart['day_master']['yin_yang']} {dm_element} — "
                       f"{ELEMENT_PLAIN[dm_element][1]}"),
        "pillars": pillars,
        "elements": elements,
        "curiosity": curiosity_hook(chart, year),
    }


# ---------------------------------------------------------------------------
# The nerve the free minute hits first — calculated, never improvised
# ---------------------------------------------------------------------------
# A horoscope says what everyone is. A reading says the one thing this chart
# already carries and the person has felt without ever naming. Everything below
# is read off the pillars, the branches and the two year pillars just behind: an
# inner friction (沖刑) between the chart's own branches, the temperature it was
# born into (調候), the element that is either too loud or absent, and what 2025
# and 2026 actually did against this chart. The free minute picks one of them
# and says it plainly; none of it is invented for the moment.

WINTER_BRANCHES = ("亥", "子", "丑")
SUMMER_BRANCHES = ("巳", "午", "未")

# Meetings that cost something. A six-combination or a trine is deliberately not
# in this list: those are the openings, and mixing them in would make every
# chart sound like it is at war with itself.
HARD_KINDS = ("clash", "punishment", "harm", "same branch")
KIND_WEIGHT = {"clash": 3, "punishment": 2, "harm": 1, "same branch": 1}

# How each meeting feels from the inside, for the sentence that names it.
RELATION_GLOSS = {
    "clash": "a stretch of friction where old habits get shaken loose",
    "six-combination": "two pieces clicking together, the way a key finds its lock",
    "trine": "a door that only opens with a third piece",
    "harm": "a small constant rubbing, the grain that catches",
    "punishment": "the same knot tied a second time",
    "same branch": "the same note struck twice, so it rings louder",
}


def climate(chart: dict[str, Any]) -> dict[str, Any]:
    """調候 — the temperature the chart was born into, from its season and its Fire/Water.

    Korean readers call this 한난조습. A chart born in the cold half of the year with
    almost no Fire in it is a cool chart whatever its Day Master; one born into
    summer heat with almost no Water is a dry one. It is the plainest thing a
    stranger recognises about themselves — "I run on willpower", "I dry out under
    pressure" — and it is read here only from the month branch and two element
    counts, so nothing is guessed.
    """
    month_branch = chart["pillars"]["month"]["branch"]
    fire = chart["elements"].get("Fire", 0)
    water = chart["elements"].get("Water", 0)
    season = chart["season"]
    if month_branch in WINTER_BRANCHES and fire <= 1:
        bias = "cool"
        line = ("born in the cold half of the year with almost no Fire in the chart — someone who "
                "runs on willpower where other people run on momentum, warms up slowly, and is "
                "still standing after the weather has beaten everyone else")
        you = ("You were born in the cold half of the year with almost no Fire in your chart — you "
               "run on willpower where other people run on momentum, warm up slowly, and are still "
               "standing after the weather has beaten everyone else.")
    elif month_branch in SUMMER_BRANCHES and water <= 1:
        bias = "dry"
        line = ("born into the hot half of the year with almost no Water in the chart — someone who "
                "dries out under pressure: fast, capable, and the last to notice that they need to "
                "stop and drink")
        you = ("You were born into the hot half of the year with almost no Water in your chart — you "
               "dry out under pressure: fast, capable, and the last to notice that you need to stop "
               "and drink.")
    elif month_branch in SUMMER_BRANCHES and fire >= 3:
        bias = "hot"
        line = ("born into summer with Fire filling the chart — someone whose first answer is always "
                "'more': more speed, more heat, more of whatever is already working")
        you = ("You were born into summer with Fire filling your chart — your first answer is always "
               "'more': more speed, more heat, more of whatever is already working.")
    elif month_branch in WINTER_BRANCHES and water >= 3:
        bias = "cold"
        line = ("born into winter with Water filling the chart — someone who takes in everything "
                "around them and gives it back slowly, and who can sit in a long silence better "
                "than most")
        you = ("You were born into winter with Water filling your chart — you take in everything "
               "around you and give it back slowly, and you can sit in a long silence better than "
               "most.")
    else:
        bias = "temperate"
        line = ("born into a mild season with heat and water roughly in balance — someone who reads "
                "the temperature of a room quickly and rarely needs to be carried")
        you = ("You were born into a mild season with heat and water roughly in balance — you read "
               "the temperature of a room quickly and rarely need to be carried.")
    # The same reading in second person: the free room's first screen says it to
    # the visitor's face, before a question is typed (the third-person ``line``
    # is what the chart blocks hand the model as a quick hit).
    return {"bias": bias, "line": line, "you": you, "season": season,
            "month_branch": month_branch, "fire": fire, "water": water}


def inner_frictions(chart: dict[str, Any]) -> list[dict[str, Any]]:
    """沖刑 between the chart's own pillars, sharpest (closest to the Day) first.

    The same meeting 2027 brings is often already sitting inside the chart — that
    is what makes a reading feel like recognition rather than a forecast. Only
    meetings that cost something are returned here.
    """
    weights = {"day": 3, "month": 2, "year": 1, "hour": 1}
    keys = ("year", "month", "day", "hour")
    found: list[dict[str, Any]] = []
    for index, first in enumerate(keys):
        for second in keys[index + 1:]:
            a, b = chart["pillars"].get(first), chart["pillars"].get(second)
            if not a or not b:
                continue
            relations = branch_relations(a["branch"], b["branch"])
            kinds = [kind for kind in _relation_kinds(relations) if kind in HARD_KINDS]
            if not kinds:
                continue
            found.append({
                "pillars": (first, second),
                "branches": (a["branch"], b["branch"]),
                "relations": relations,
                "kinds": kinds,
                "score": weights.get(first, 0) + weights.get(second, 0),
            })
    found.sort(key=lambda item: item["score"], reverse=True)
    return found


def friction_line(item: dict[str, Any]) -> str:
    """The one sentence for an inner friction, in pictures before terms."""
    first, second = item["pillars"]
    a, b = item["branches"]
    glosses = [RELATION_GLOSS[kind] for kind in item["kinds"]]
    said = " and ".join(glosses[:-1]) + ", and " + glosses[-1] if len(glosses) > 1 else glosses[0]
    meeting = (f"the {a} in their {first} pillar and the {b} in their {second} "
               + ("are the same character twice" if a == b else "sit against each other"))
    return f"{meeting}: {said}"


def recent_year(chart: dict[str, Any], year: int) -> dict[str, Any]:
    """One of the years just behind, measured against this chart.

    2025 乙巳 and 2026 丙午 are ordinary pillars of the 60-cycle, and the engine
    reads them with the very same ten-god and branch-relation rules it uses for
    2027 — so the free minute can say what the last two years have pressed on
    without inventing a fact about the person's life.
    """
    stem_index, branch_index = (year - 4) % 10, (year - 4) % 12
    stem, branch = STEMS[stem_index], BRANCHES[branch_index]
    god_en, god_ko = ten_god(chart["day_master"]["stem"], stem)
    element = STEM_ELEMENT[stem]
    count = chart["elements"].get(element, 0)
    percent = chart["element_percent"].get(element, 0)
    if count == 0:
        state = "missing"
    elif percent >= 30:
        state = "strong"
    elif count == 1:
        state = "thin"
    else:
        state = "present"
    ipchun = _ipchun_utc(year).astimezone(KST)
    return {
        "year": year,
        "stem": stem,
        "branch": branch,
        "hanja": stem + branch,
        "korean": STEMS_KO[stem_index] + BRANCHES_KO[branch_index],
        "roman": f"{STEMS_ROMAN[stem_index]} {BRANCHES_ROMAN[branch_index]}",
        "animal": BRANCH_ANIMALS[branch_index],
        "stem_element": element,
        "branch_element": BRANCH_ELEMENT[branch],
        "ten_god": {"english": god_en, "korean": god_ko, "meaning": TEN_GOD_MEANING[god_ko]},
        "element_state": {"element": element, "count": count, "percent": percent, "state": state},
        "branch_relations": {key: branch_relations(branch, pillar["branch"])
                             for key, pillar in chart["pillars"].items()},
        "starts": ipchun.strftime("%Y-%m-%d"),
        "ipchun": ipchun.strftime("%Y-%m-%d %H:%M KST"),
    }


def recent_pressure(chart: dict[str, Any],
                    years: tuple[int, ...] = (2025, 2026)) -> Optional[dict[str, Any]]:
    """Which of the last two years actually pressed on this chart, and where.

    Ranked by how close the branch it touches is to the self (day, then month)
    and by how hard the meeting is (a clash over a mere repetition). ``None``
    means neither year made a hard meeting — the caller then speaks from the
    year's ten god and its element instead of inventing a clash.
    """
    weights = {"day": 3, "month": 2, "year": 1, "hour": 1}
    best: Optional[dict[str, Any]] = None
    for year in years:
        info = recent_year(chart, year)
        for key in ("day", "month", "year", "hour"):
            if key not in chart["pillars"]:
                continue
            relations = info["branch_relations"].get(key) or []
            kinds = [kind for kind in _relation_kinds(relations) if kind in HARD_KINDS]
            if not kinds:
                continue
            score = weights.get(key, 0) * 10 + max(KIND_WEIGHT.get(kind, 0) for kind in kinds)
            if best is None or score > best["score"]:
                best = {"year": info, "pillar": key, "branch": chart["pillars"][key]["branch"],
                        "relations": relations, "kinds": kinds, "score": score}
    return best


def recent_pressure_line(chart: dict[str, Any]) -> str:
    """One sentence: what the last two years have pressed on, and where.

    Built from the year pillar's ten-god relation to the Day Master and what its
    branch does to one of the chart's own branches. It says what the year brings,
    never what happened to the person.
    """
    hit = recent_pressure(chart)
    if not hit:
        info = recent_year(chart, 2026)
        god = info["ten_god"]
        state = info["element_state"]
        carry = {
            "missing": ("that element has no character anywhere in their chart, so the year keeps "
                        "handing them something they do not hold"),
            "thin": f"only {state['count']} of their characters are already {state['element']}",
            "strong": (f"that element already fills {round(state['percent'])}% of their chart, so the "
                       "year adds more of what is already loudest in them"),
        }.get(state["state"],
              f"{state['count']} of their characters are already {state['element']}")
        return (f"2026 is {info['hanja']} ({info['roman']}, the {info['animal']}): its stem "
                f"{info['stem']} is {god['english']} ({god['korean']}) against their Day Master — "
                f"{god['meaning']} — and {carry}.")
    info = hit["year"]
    god = info["ten_god"]
    said = " and ".join(RELATION_GLOSS[kind] for kind in hit["kinds"])
    relations = "; ".join(hit["relations"])
    return (f"Since Ipchun on {info['starts']} the year has been {info['hanja']} ({info['roman']}, the "
            f"{info['animal']}): its stem {info['stem']} is {god['english']} ({god['korean']}) against "
            f"their Day Master — {god['meaning']} — and its branch {info['branch']} sits on their "
            f"{hit['pillar']} branch {hit['branch']} with {relations}: {said}.")


def inner_patterns(chart: dict[str, Any]) -> list[dict[str, str]]:
    """The plain-English hits the free minute can open on, sharpest first.

    Each one is a thing a person can recognise in themselves in a single breath —
    the friction already inside the chart, the temperature it was born into, the
    note that is too loud or absent. The prompt picks one; the rest stay as
    evidence in case the visitor asks.
    """
    hits: list[dict[str, str]] = []
    frictions = inner_frictions(chart)
    if frictions:
        hits.append({"kind": "friction", "line": friction_line(frictions[0])})
    hits.append({"kind": "climate", "line": climate(chart)["line"]})
    dominant = chart["dominant_element"]
    weakest = chart["weakest_element"]
    missing = chart["missing_elements"]
    percent = chart["element_percent"]
    if missing:
        hits.append({"kind": "element",
                     "line": (f"{missing[0]} has no character at all in this chart — a room with the "
                              "lamp off: not broken, just never lit, and the thing they keep "
                              "borrowing from other people")})
    elif percent.get(dominant, 0) >= 35:
        hits.append({"kind": "element",
                     "line": (f"{dominant} fills {round(percent[dominant])}% of the chart — one note "
                              "played louder than the rest, which is where their gift and their blind "
                              "spot sit in the same place")})
    else:
        hits.append({"kind": "element",
                     "line": (f"{weakest} is the quietest note in the chart — the thing they give away "
                              "first when a week gets hard")})
    return hits


def sewoon_context(chart: dict[str, Any], year: int = 2027) -> str:
    """The year pillar written out for the prompts, measured against this chart."""
    s = sewoon(year, chart)
    support = s["element_support"]
    support_line = " · ".join(
        f"{name} {item['count']} ({item['percent']:.0f}%) {item['state']}"
        for name, item in support.items()
    )
    pillar_branch = {key: chart["pillars"][key]["branch"] for key in chart["pillars"]}
    relations = []
    for key in ("year", "month", "day", "hour"):
        if key not in pillar_branch:
            continue
        rel = s["branch_relations"].get(key) or []
        relations.append(f"  - {key} {pillar_branch[key]}: "
                         + (", ".join(_brief(item) for item in rel) if rel else "nothing"))
    god = s["ten_god"]
    branch_line = " · ".join(line.strip("  - ") for line in relations) if relations else "no branches"
    return f"""
## THE {year} YEAR PILLAR (歲運, calculated — treat as fact)

{year} is {s['hanja']} ({s['korean']}, {s['theme']}) from Ipchun {s['ipchun']}. Stem {s['stem']} = {god['english']} ({god['korean']}); branch {s['branch']} → {branch_line}.""".strip()


def asked_year_context(chart: dict[str, Any], year: int) -> str:
    """The year this question asks about, measured against this chart.

    ``sewoon_context`` writes the house year (2027) in full, because that is the
    year the report sells. A question that names its own year — "올해", "next year",
    "2026" — is answered on that year's pillar, and this block is what the reader is
    given so the answer cannot slide back to the house year. It is the same
    arithmetic the verdict uses (``_year_reading``), written once more as a prompt
    block; nothing here is predicted.
    """
    info = recent_year(chart, year)
    god = info["ten_god"]
    state = info["element_state"]
    spots = []
    for key in ("year", "month", "day", "hour"):
        pillar = chart["pillars"].get(key)
        if not pillar:
            continue
        rel = info["branch_relations"].get(key) or []
        spots.append(f"{key} {pillar['branch']}: "
                     + (", ".join(_brief(item) for item in rel) if rel else "nothing"))
    band = _decade_at(chart, year)
    if band:
        decade_line = (f"The decade in {year}: {band['hanja']} {band['ten_god']['korean']} "
                       f"({band['ages']}; {band['starts']}→{band['ends']}).")
    else:
        decade_line = (f"The decade in {year}: no 대운 cycle has turned yet — read this year "
                       "from the natal chart alone.")
    return (f"## THE {year} YEAR PILLAR — THE YEAR THIS QUESTION ASKS (歲運, calculated — treat as fact)\n\n"
            f"{year} is {info['hanja']} ({info['roman']}, the {info['animal']}) from Ipchun "
            f"{info['starts']}. Stem {info['stem']} = {god['english']} ({god['korean']}) against the "
            f"Day Master; branch {info['branch']} → " + " · ".join(spots) + ".\n"
            f"Its element: {state['element']} {state['count']} in the chart ({state['state']}). "
            f"{decade_line} "
            f"This answer is about {year} — its pillar, its months, its decade, its verdict — and the house-year "
            "block below is context for a later question, never this one.")


def sewoon_month_context(chart: dict[str, Any], year: int = 2027) -> str:
    """The months of the year pillar that actually meet this chart, for the prompts."""
    day_branch = (chart.get("pillars", {}).get("day") or {}).get("branch") or ""
    months = sewoon_months(year, chart)
    related = [month for month in months if month.get("day_relations")]
    if not day_branch or not related:
        return ""
    # The two months that matter most first — the one that opens and the one that
    # asks for pacing — then the calendar, and never more than five: a chart can
    # meet its Day branch in most of a year's months, and the whole list would
    # crowd out the rules the reader needs to hold.
    def _rank(item: dict[str, Any]) -> tuple[int, str]:
        kinds = " ".join(item.get("day_relations") or [])
        key = any(word in kinds for word in PACING_RELATIONS + OPENING_RELATIONS)
        return (0 if key else 1, item["starts"])

    related = sorted(related, key=_rank)[:4]
    def month_line(m: dict[str, Any]) -> str:
        god = m.get("ten_god") or {}
        bits = [f"{m['hanja']} {m['starts']}→{m['ends']} (month pillar)",
                ", ".join(_brief(item) for item in m["day_relations"])]
        if m.get("shares_year_name"):
            same = ", ".join(str(item) for item in m["shares_year_name"])
            bits.append(f"a MONTH, not the {same} {m['hanja']} year")
        if god:
            bits.append(f"{m['stem']} {god['korean']}")
        if m.get("supplies"):
            bits.append("supplies " + ", ".join(m["supplies"]))
        return "  - " + " · ".join(bits)

    lines = "\n".join(month_line(m) for m in related)
    # The one month a "when must I be careful" question hangs on, said once and in
    # full: the month that meets the Day branch as a clash, harm or punishment.
    # A trine or combination month opens a door and is never this month, which is
    # the mistake the reader made when it was left to choose from the list alone.
    pace = next((m for m in related
                 if any(word in " ".join(m.get("day_relations") or [])
                        for word in ("clash", "harm", "punishment"))), None)
    careful = ""
    if pace:
        careful = (f"\nThe month to be careful in (clash, harm or punishment to the Day branch): "
                   f"{month_line(pace).strip('  - ')}")
    else:
        careful = ("\nNo month this year meets the Day branch as a clash, harm or punishment — say "
                   "that plainly rather than inventing one.")
    decisive = decisive_month_context(chart, year)
    decisive_line = (f"\nTHE ONE DECISIVE {year} MONTH (same month as the free card; use it for "
                     f"the {year} turning point, never another):\n  - {decisive}"
                     if decisive else "")
    return f"""
## THE {year} MONTH WINDOWS (calculated — treat as fact)

{year} as a year is {_year_hanja(year)}. A month's two characters are a MONTH pillar, never a year of
the same name{_shared_year_note(year)}. Name one only, with its dates.{decisive_line}
Months meeting the Day branch {day_branch} (combination or trine opens; clash, harm or punishment
paces). Name one only, with its dates.
{lines}{careful}""".strip()


def recent_context(chart: dict[str, Any], years: tuple[int, ...] = (2025, 2026)) -> str:
    """The two years just behind in one line: the pressure this chart has carried."""
    hit = recent_pressure(chart)
    if not hit:
        return "## THE TWO YEARS JUST BEHIND (calculated — treat as fact)\nNo branch meeting in 2025 or 2026."
    info = hit["year"]
    god = info["ten_god"]
    return ("## THE TWO YEARS JUST BEHIND (calculated — treat as fact)\n"
            f"Since Ipchun {info['starts']} the year has been {info['hanja']} ({info['roman']}, "
            f"{info['animal']}); its stem {info['stem']} is {god['english']} ({god['korean']}) "
            f"against their Day Master, and its branch {info['branch']} meets their {hit['pillar']} "
            f"branch {hit['branch']} with "
            + ", ".join(_brief(item) for item in hit["relations"]) + ".")


# ---------------------------------------------------------------------------
# 지난 열 해의 세운 · the ten years behind
# ---------------------------------------------------------------------------
# The reading only ever carried the year ahead and the two years just behind, so
# a seeker who asked "why were 2022 and 2024 so hard" was answered from the
# decade and the weather instead of from the years themselves. A past year is an
# ordinary pillar of the 60-cycle: the same ten-god and branch rules read it, the
# 대운 arithmetic says which decade it fell inside and whether that decade turned
# during it. So the ten years behind are calculated here — one line each, every
# meeting named against this chart — and handed to the reader as fact, which is
# the only way it can place a past stretch without inventing what happened.

PAST_YEARS = 10

# How hard a meeting is, and how close the branch it touches is to the self: a
# clash on the day branch is the loudest thing a year can do to a chart, a trine
# that only waits for its third piece the quietest.
PAST_PILLAR_WEIGHT = {"day": 30, "month": 18, "year": 10, "hour": 8}
PAST_KIND_WEIGHT = {"clash": 10, "punishment": 7, "harm": 5, "same branch": 5,
                    "six-combination": 4, "trine": 3}
# The two characters' elements, in the two letters the block already speaks in.
PAST_ELEMENT_SHORT = {"Wood": "木", "Fire": "火", "Earth": "土", "Metal": "金", "Water": "水"}
PAST_KIND_MARK = {"clash": "沖", "punishment": "刑", "harm": "害",
                  "same branch": "伏吟", "six-combination": "六合", "trine": "三合"}


def _add_months(start: date, months: int) -> date:
    """The same day ``months`` months later, clipped to the month's last day."""
    total = start.month - 1 + months
    year, month = start.year + total // 12, total % 12 + 1
    if month == 12:
        following = date(year + 1, 1, 1)
    else:
        following = date(year, month + 1, 1)
    last_day = (following - timedelta(days=1)).day
    return date(year, month, min(start.day, last_day))


def daewoon_bands(chart: dict[str, Any], count: int = 12) -> list[dict[str, Any]]:
    """Every ten-year cycle with the calendar dates it actually covers.

    ``daewoon`` counts ages; a life is lived in calendar years, and the turn is
    대운수 after the birth — years *and* months — so a December birth with three
    years and four months to the term turns its first cycle in April, not January.
    That is the difference between saying "the decade turned in 2021" and being
    wrong about it, so the bands carry real dates here.
    """
    direction = daewoon_direction(chart)
    gate = direction if direction in ("forward", "backward") else "forward"
    years, months = _daewoon_start(chart, gate)
    birth = date.fromisoformat(chart["solar_date"])
    bands: list[dict[str, Any]] = []
    for cycle in _daewoon_cycles(chart, gate, years, count):
        start = _add_months(birth, (years + (cycle["index"] - 1) * 10) * 12 + months)
        end = _add_months(start, 120) - timedelta(days=1)
        bands.append({
            **cycle,
            "starts": start.isoformat(),
            "ends": end.isoformat(),
            "from_year": start.year,
            "to_year": end.year,
            "undetermined_gate": direction == "undetermined",
            # 교운기: the decade turns in this year, and the two years before it
            # and the two after it are the window in which the ground changes
            # under a life. It is a shift of footing, not an event, so it is
            # carried here as dates the reader can point at.
            "turn_year": start.year,
            "transition_years": [start.year - 2, start.year - 1, start.year,
                                 start.year + 1, start.year + 2],
        })
    return bands


def daewoon_transitions(chart: dict[str, Any],
                        bands: Optional[list[dict[str, Any]]] = None) -> list[dict[str, Any]]:
    """Every 교운기 in the chart's life: when the decade turns, and what it turns into.

    A turn is a date, not a January: 대운수 is counted in years *and* months, so the
    window is given around the real start date. The band that is left is named
    beside the band that arrives — "the decade you left" is half of what a reader
    says about a turning year.
    """
    bands = bands if bands is not None else daewoon_bands(chart)
    birth_year = date.fromisoformat(chart["solar_date"]).year
    found: list[dict[str, Any]] = []
    for index, band in enumerate(bands):
        previous = bands[index - 1] if index else None
        turn = band["from_year"]
        found.append({
            "year": turn,
            "age": turn - birth_year,
            "starts": band["starts"],
            "before": [turn - 2, turn - 1],
            "after": [turn + 1, turn + 2],
            "from_band": ({key: previous[key] for key in
                           ("hanja", "korean", "ages", "ten_god", "from_year", "to_year",
                            "starts", "ends")}
                          if previous else None),
            "to_band": {key: band[key] for key in
                        ("hanja", "korean", "ages", "ten_god", "from_year", "to_year",
                         "starts", "ends")},
        })
    return found


def next_transition(chart: dict[str, Any], today: Optional[date] = None,
                    bands: Optional[list[dict[str, Any]]] = None) -> Optional[dict[str, Any]]:
    """The next 교운기 ahead of today — or the one the life is inside now."""
    day = today or datetime.now(KST).date()
    for item in daewoon_transitions(chart, bands=bands):
        if item["year"] + 2 >= day.year:
            return item
    return None


def _daewoon_band_in(bands: list[dict[str, Any]], year: int) -> Optional[dict[str, Any]]:
    """The cycle that holds the calendar year ``year``, the turning one first.

    A turn lands inside a year — 대운수 is years and months — so that year belongs
    to two cycles at once. The reader speaks it as the year the decade turned, so
    the band that *starts* in it wins; a year wholly inside one band gets that one.
    """
    holding = [band for band in bands if band["from_year"] <= year <= band["to_year"]]
    for band in holding:
        if band["from_year"] == year:
            return band
    return holding[0] if holding else None


def past_year(chart: dict[str, Any], year: int,
              bands: Optional[list[dict[str, Any]]] = None) -> dict[str, Any]:
    """One past year as this chart met it: its pillar, its gods, its meetings.

    Every mark is the ordinary arithmetic the year ahead gets — the year pillar,
    the ten god its stem is to the Day Master, 天干沖·合 with the Day stem, and what
    its branch does to each of the four pillars — plus the 대운 band it fell inside
    and whether that band turned during it. Nothing about the person's life is in
    here; a year is weather, and the person says what it did.
    """
    stem_index, branch_index = (year - 4) % 10, (year - 4) % 12
    stem, branch = STEMS[stem_index], BRANCHES[branch_index]
    day_stem = chart["day_master"]["stem"]
    god_en, god_ko = ten_god(day_stem, stem)
    relations = {key: branch_relations(branch, pillar["branch"])
                 for key, pillar in chart["pillars"].items()}
    kinds = {key: _relation_kinds(items) for key, items in relations.items()}
    # 三刑: a completed three-way punishment is a louder mark than any pair, so it
    # is calculated apart from the 刑 that branch_relations already names.
    triples = triple_punishments(branch, chart)
    stem_meeting = ("clash" if STEM_CLASH.get(stem) == day_stem
                    else "combine" if STEM_COMBINE.get(stem) == day_stem else "")
    if bands is None:
        bands = daewoon_bands(chart)
    band = _daewoon_band_in(bands, year)
    turns = bool(band and band["from_year"] == year)
    # The window around a turn, which is what a person actually feels: the ground
    # already moving before the new decade is officially theirs, and still settling
    # after it. Two years on each side, named with the year it belongs to.
    turn_years = [item["from_year"] for item in bands]
    nearest = min(turn_years, key=lambda item: abs(item - year)) if turn_years else None
    distance = (year - nearest) if nearest is not None else None
    in_transition = distance is not None and -2 <= distance <= 2
    if not in_transition:
        transition = ""
    elif distance == 0:
        transition = "교운기 — the decade turns"
    elif distance < 0:
        years_off = -distance
        transition = (f"교운기 — {years_off} year{'s' if years_off > 1 else ''} before the "
                      f"decade turns in {nearest}")
    else:
        transition = (f"교운기 — the decade turned in {nearest}, "
                      f"{distance} year{'s' if distance > 1 else ''} back")
    # The score is movement, not misfortune: a clash on the day branch and a
    # decade turning are the two things a reader can point at, and a nameable
    # year is what makes a reading feel read rather than guessed.
    score, sharp = 0, []
    for key in ("day", "month", "year", "hour"):
        if not kinds.get(key):
            continue
        weight = PAST_PILLAR_WEIGHT.get(key, 0) + max(PAST_KIND_WEIGHT.get(kind, 0)
                                                      for kind in kinds[key])
        if weight > score:
            score, sharp = weight, [(key, kind) for kind in kinds[key]]
        elif weight == score:
            sharp.extend((key, kind) for kind in kinds[key])
    if stem_meeting == "clash":
        score += 12
    elif stem_meeting == "combine":
        score += 6
    # The two classical triples sit above every pair: 寅巳申 is the year a body is
    # thrown and 丑戌未 the year the ground itself goes, which is exactly what a
    # seeker means when they say the reading "did not catch it".
    score += 18 * len(triples)
    if turns:
        score += 14
    birth_year = date.fromisoformat(chart["solar_date"]).year
    return {
        "year": year,
        "age": year - birth_year,
        "stem": stem,
        "branch": branch,
        "hanja": stem + branch,
        "korean": STEMS_KO[stem_index] + BRANCHES_KO[branch_index],
        "roman": f"{STEMS_ROMAN[stem_index]} {BRANCHES_ROMAN[branch_index]}",
        "animal": BRANCH_ANIMALS[branch_index],
        "stem_element": STEM_ELEMENT[stem],
        "branch_element": BRANCH_ELEMENT[branch],
        "ten_god": {"english": god_en, "korean": god_ko, "meaning": TEN_GOD_MEANING[god_ko]},
        "stem_meeting": stem_meeting,
        "triples": triples,
        "branch_relations": relations,
        "kinds": kinds,
        "pillars": {key: chart["pillars"][key]["branch"] for key in chart["pillars"]},
        "band": band,
        "turns_decade": turns,
        "transition": transition,
        "turns_in": nearest if in_transition else None,
        "turn_distance": distance if in_transition else None,
        "score": score,
        "sharp": [(key, kind) for key, kind in sharp],
    }


def past_years(chart: dict[str, Any], count: int = PAST_YEARS,
               through: Optional[int] = None,
               bands: Optional[list[dict[str, Any]]] = None) -> list[dict[str, Any]]:
    """The ``count`` saju years just behind, oldest first.

    ``through`` is the last year to include and defaults to last year: the year
    they are standing in is still being lived, and the two-year block already
    carries it. ``bands`` lets a caller that already has the cycles hand them in.
    """
    last = through if through is not None else datetime.now(KST).year - 1
    bands = bands if bands is not None else daewoon_bands(chart)
    # A year before the birth is not a year this person lived: the block starts
    # at the birth year, and a young chart simply has a shorter decade behind it.
    first = max(last - count + 1, date.fromisoformat(chart["solar_date"]).year)
    return [past_year(chart, year, bands) for year in range(first, last + 1)]


def past_movements(chart: dict[str, Any], count: int = PAST_YEARS,
                   top: int = 3, through: Optional[int] = None) -> list[dict[str, Any]]:
    """The years behind that moved this chart most, sharpest first.

    A year with no meeting and no turning decade scores zero and is left out: a
    reader who invents drama for a quiet year is not reading the chart.
    """
    scored = [info for info in past_years(chart, count, through) if info["score"] > 0]
    scored.sort(key=lambda info: (-info["score"], info["year"]))
    return scored[:top]


def _past_meetings(info: dict[str, Any]) -> str:
    """'刑·六合 day 巳 · 沖 month 寅' — the meetings of one past year, compact."""
    bits: list[str] = []
    for triple in info.get("triples") or []:
        bits.append(f"三刑 {triple['triple']} ({triple['branches']})")
    for key in ("day", "month", "year", "hour"):
        kinds = info["kinds"].get(key) or []
        if not kinds:
            continue
        pillar = (info.get("pillars") or {}).get(key, "")
        marks = "·".join(PAST_KIND_MARK.get(kind, kind) for kind in kinds)
        bits.append(f"{marks} {key} {pillar}".strip())
    if info["stem_meeting"] == "clash":
        bits.append(f"{info['stem']} 沖 day stem")
    elif info["stem_meeting"] == "combine":
        bits.append(f"{info['stem']} 合 day stem")
    return " · ".join(bits)


def _past_line(info: dict[str, Any]) -> str:
    """One past year as the prompt reads it: year, hanja, age, god, meetings."""
    tail = (" · " + info["transition"]) if info.get("transition") else ""
    element = f"{PAST_ELEMENT_SHORT.get(info['stem_element'], info['stem_element'])}/" \
              f"{PAST_ELEMENT_SHORT.get(info['branch_element'], info['branch_element'])}"
    return (f"{info['year']} {info['hanja']} ({element}), age {info['age']}: "
            f"{info['stem']} {info['ten_god']['korean']} · "
            f"{_past_meetings(info) or 'no meeting'}{tail}")


def _past_sharp_mark(info: dict[str, Any]) -> str:
    """The one mark that made a past year matter, in four or five words."""
    best: tuple[int, str] = (0, "")
    if info.get("triples"):
        triple = info["triples"][0]
        return f"三刑 {triple['triple']} ({triple['branches']})"
    if info.get("transition") and not info.get("sharp"):
        return info["transition"]
    for key in ("day", "month", "year", "hour"):
        for kind in info["kinds"].get(key) or []:
            weight = PAST_PILLAR_WEIGHT.get(key, 0) + PAST_KIND_WEIGHT.get(kind, 0)
            if weight > best[0]:
                best = (weight, f"{PAST_KIND_MARK.get(kind, kind)} {key} "
                                f"{(info.get('pillars') or {}).get(key, '')}".strip())
    if info["stem_meeting"] == "clash":
        weight = 12
        if weight > best[0]:
            best = (weight, f"{info['stem']} 沖 day stem")
    if info["turns_decade"] and best[0] < 14:
        best = (14, "the decade turns")
    return best[1] or "quiet"


def past_years_context(chart: dict[str, Any], count: int = PAST_YEARS) -> str:
    """The ten years behind, written out for the prompts, one line a year.

    This is the block that lets the reader place a past stretch: the year, its
    hanja, the god it carried, the branches it met and the decade it fell in —
    enough to say "2022, 壬寅: 寅 against your 巳" and stop, and never enough to
    tell the person what happened to them.
    """
    bands = daewoon_bands(chart)
    years = past_years(chart, count, bands=bands)
    if not years:
        return ""
    lines = ["  - " + _past_line(info) for info in years]
    # The year they are standing in is mostly spent by December, and it is the
    # one they ask about ("why has this year been like this"): its pillar is read
    # with the same rules and labelled for what it is, not folded into the ten.
    this_year = datetime.now(KST).year
    listed = list(years)
    if this_year > years[-1]["year"]:
        now = past_year(chart, this_year, bands)
        listed.append(now)
        lines.append("  - " + _past_line(now) + " (this year so far)")
    shown: list[dict[str, Any]] = []
    for info in listed:
        if info["band"] and info["band"] not in shown:
            shown.append(info["band"])
    # If the first of these years is the one the decade turned in, the decade
    # that just ended is named beside the new one: "the decade you left" is half
    # of what a reader says about a turning year.
    if shown and shown[0]["from_year"] == years[0]["year"]:
        index = bands.index(shown[0])
        if index > 0:
            shown.insert(0, bands[index - 1])
    band_lines = " · ".join(
        f"{band['hanja']} {band['ten_god']['korean']} {band['ages']} "
        f"({band['starts']} → {band['ends']})"
        for band in sorted(shown, key=lambda band: band["starts"])
    )
    if not band_lines:
        direction = daewoon_direction(chart)
        gate = direction if direction in ("forward", "backward") else "forward"
        start_years, start_months = _daewoon_start(chart, gate)
        start_text = f"{start_years}년 {start_months}개월" if start_months else f"{start_years}년"
        band_lines = (f"no cycle has turned yet — the first turns at 대운수 {start_text}, "
                      "so these years are read from the natal chart alone")
    elif any(not info["band"] for info in years):
        band_lines += " (the earliest of these years falls before the first cycle turns)"
    gate = ""
    if any(band.get("undetermined_gate") for band in shown):
        gate = ("\nBirth gender was not given, so the decades are counted forward; say so in half "
                "a sentence if the decade is spoken of.")
    sharp = past_movements(chart, count)
    sharp_text = " · ".join(
        f"{info['year']} {info['hanja']} ({_past_sharp_mark(info)})" for info in sharp
    ) or "none — no year in the ten made a hard meeting with this chart, so do not invent one"
    # 교운기 — every turn of the decade that touches these years, and the next one
    # ahead: the two years before a turn and the two after it are one stretch, and
    # a reader who says "the decade under you changed" is reading the date, not a life.
    transitions = daewoon_transitions(chart, bands=bands)
    span_from, span_to = years[0]["year"] - 2, years[-1]["year"] + 2
    recent = [item for item in transitions
              if item["year"] + 2 >= span_from and item["year"] - 2 <= span_to]
    turn_lines = []
    for item in recent:
        leaving = item.get("from_band") or {}
        arriving = item["to_band"]
        was = (f"from {leaving.get('hanja', '')} {leaving.get('ten_god', {}).get('korean', '')}"
               if leaving else "the first cycle")
        turn_lines.append(
            f"{item['year']} (age {item['age']}, {item['starts']}): {was} into "
            f"{arriving['hanja']} {arriving['ten_god']['korean']} — {item['year'] - 2} and "
            f"{item['year'] - 1} lead into it, {item['year'] + 1} and {item['year'] + 2} come out of it")
    upcoming = next_transition(chart, bands=bands)
    if upcoming and all(upcoming["year"] != item["year"] for item in recent):
        arriving = upcoming["to_band"]
        turn_lines.append(
            f"next: {upcoming['year']} (age {upcoming['age']}, {upcoming['starts']}) into "
            f"{arriving['hanja']} {arriving['ten_god']['korean']} — {upcoming['year'] - 2} and "
            f"{upcoming['year'] - 1} are already its approach")
    transition_text = (" · ".join(turn_lines) if turn_lines
                       else "no turn of the decade inside or beside these years")
    return f"""
## THE TEN YEARS BEHIND, {years[0]['year']}–{years[-1]['year']} (past 歲運, calculated — treat as fact)
The decades they lived through: {band_lines}{gate}
Year by year (沖 clash · 刑 punishment · 害 harm · 伏吟 doubled · 六合 combination · 三合 trine):
{chr(10).join(lines)}
Sharpest movements, ranked: {sharp_text}.
Major luck transitions, 교운기 (a turn is the ground changing, never an event): {transition_text}.
Place ONE of these when a past stretch matters — year, hanja, the branch it met — say it in one short line what it would have felt like inside, and let them tell you what it was. Never say what happened, never list three, never read a past year from the 대운 alone: this block is the calendar. A year marked 교운기 is spoken as the footing moving ("the decade under you changed"), with the year it turns in; never as a thing that happened to them, and never as a reason for one.""".strip()


def past_short_context(chart: dict[str, Any], top: int = 2) -> str:
    """The two sharpest years of the decade behind, for a sixty-second answer."""
    sharp = past_movements(chart, top=top)
    if not sharp:
        return ""
    lines = "\n".join("  - " + _past_line(info) for info in sharp)
    return ("## PAST YEARS THAT MOVED THIS CHART (calculated — treat as fact)\n"
            "Name one only, if they ask about the past or the answer needs proof that this chart "
            "is theirs: the year and its hanja, what it met, and what that feels like — never what "
            "happened to them.\n" + lines)


# ---------------------------------------------------------------------------
# 삼형 · a completed three-way punishment
# ---------------------------------------------------------------------------
# A 刑 between two branches is a chafe, and branch_relations already names it.
# The two classical triples are a different mark: when a year brings the third
# branch into a chart that already holds the other two, the ground itself moves.
# That is the sentence a seeker remembers, and its absence is what they mean when
# they say the reading "did not catch it".
PUNISHMENT_TRIPLES = (("寅", "巳", "申"), ("丑", "戌", "未"))
PUNISHMENT_TRIPLE_NOTE = {
    "寅巳申": ("the travelling set (驛馬) — movement that is not chosen: a body thrown, "
               "a road, a move, being taken somewhere"),
    "丑戌未": ("the earth set — the ground itself shifting: land, a house, the slow weight "
               "the body carries"),
}


def triple_punishments(year_branch: str, chart: dict[str, Any]) -> list[dict[str, Any]]:
    """Every three-way punishment (三刑) the year branch completes inside this chart.

    Two triples only — 寅巳申 and 丑戌未 — and nothing invented for a chart that
    does not hold the other two branches: the absence is a fact the reader may
    use too, because a year that carries no triple must not be spoken as one.
    """
    pillars = chart["pillars"]
    found: list[dict[str, Any]] = []
    for triple in PUNISHMENT_TRIPLES:
        if year_branch not in triple:
            continue
        others = [branch for branch in triple if branch != year_branch]
        held = [(key, pillars[key]["branch"]) for key in ("year", "month", "day", "hour")
                if key in pillars and pillars[key]["branch"] in others]
        if len({branch for _, branch in held}) < len(others):
            continue
        name = "".join(triple)
        found.append({
            "triple": name,
            "branches": (f"{year_branch} the year · "
                         + " · ".join(f"{branch} {key}" for key, branch in held)),
            "pillars": [key for key, _ in held],
            "note": PUNISHMENT_TRIPLE_NOTE.get(name, ""),
        })
    return found


# ---------------------------------------------------------------------------
# 질문이 지목한 시기 · the year, the age, the stage a question names
# ---------------------------------------------------------------------------
# The reading carries the year ahead and the ten years behind, so a seeker who
# says "at seven", "in 1979" or "when I was a child" was answered from those two
# windows or not at all. The question is read here for the period it names — a
# four-digit year, an age in Korean or English, a life stage — and each of those
# years is calculated the way a past year already is: its pillar, its ten gods,
# its meetings (沖·刑·害·合·三刑) and the decade it fell inside.

ASKED_YEAR_MIN, ASKED_YEAR_MAX = 1950, 2030
STAGE_YEARS = 4          # years named for a life stage, sharpest first
TURNING_POINTS = 3       # the whole life, scanned, keeps three
TURNING_GAP = 3          # ... and they sit at least this many years apart

_KO_AGE = re.compile(r"(?:만\s*)?(\d{1,2})\s*(?:세|살)")
_EN_AGE = (
    re.compile(r"\bage(?:d)?\s*(\d{1,2})\b"),
    re.compile(r"\bat\s+(?:the\s+age\s+of\s+)?(\d{1,2})\b"),
    re.compile(r"\b(\d{1,2})\s*(?:years?|yrs?)\s*old\b"),
    re.compile(r"\bwhen\s+i\s+was\s+(\d{1,2})\b"),
)
# Any year a person can name — 1900 to 2099. The old window stopped at 2039, so
# "2045년" was not read as a year at all (2026-12-18).
_FOUR_DIGIT_YEAR = re.compile(r"(?<!\d)((?:19|20)\d{2})(?!\d)")
# Four digits glued to a unit are a price or a count, never a year ("2000만원").
_YEAR_UNIT_AFTER = ("원", "만", "달러", "불", "엔", "위안", "%", "명", "개", "회", "년생",
                   "km", "m", "초", "분", "시간")

# "3년 뒤", "삼 년 후", "5년 지나면" — counted forward from this year; "3년 전",
# "이십 년 전" — back from it. The owner's note (2026-12-18): "올해와 내년만이
# 아니자나" — a seeker who says "3년 뒤에 돈운은?" or "2020년에는 왜 힘들었을까"
# asked about that year, not about the house year.
_KO_REL_NUM = r"(?:\d{1,2}|[일이삼사오육칠팔구십]{1,3})"
_KO_YEARS_AFTER = re.compile(
    r"(?<![\d일이삼사오육칠팔구십])(" + _KO_REL_NUM + r")\s*년\s*(?:뒤|후|지나면)"
    r"(?:에는|에|는|쯤|부터|로|의)?")
_KO_YEARS_BEFORE = re.compile(
    r"(?<![\d일이삼사오육칠팔구십])(" + _KO_REL_NUM + r")\s*년\s*전"
    r"(?:에는|에|은|는|쯤|으로)?")
_EN_NUM = (r"(?:\d{1,2}|a|an|one|two|three|four|five|six|seven|eight|nine|ten|eleven|"
           r"twelve|fifteen|twenty|thirty)")
_EN_YEARS_AFTER = (
    re.compile(r"\b(?:in\s+)?(" + _EN_NUM + r")\s*(?:years?|yrs?)\s*"
               r"(?:from\s+now|later|ahead|from\s+today|hence|onwards?)\b"),
    re.compile(r"\bin\s+(" + _EN_NUM + r")\s*(?:years?|yrs?)\b"),
)
_EN_YEARS_BEFORE = re.compile(
    r"\b(" + _EN_NUM + r")\s*(?:years?|yrs?)\s*(?:ago|back|earlier|before)\b")
_EN_WORD_NUM = {"a": 1, "an": 1, "one": 1, "two": 2, "three": 3, "four": 4, "five": 5,
                "six": 6, "seven": 7, "eight": 8, "nine": 9, "ten": 10, "eleven": 11,
                "twelve": 12, "fifteen": 15, "twenty": 20, "thirty": 30}


def _ko_numeral(token: str) -> Optional[int]:
    """'3', '삼', '십오', '이십오' → int; None when the token is not a number."""
    if token.isdigit():
        return int(token)
    digits = {"일": 1, "이": 2, "삼": 3, "사": 4, "오": 5,
              "육": 6, "칠": 7, "팔": 8, "구": 9}
    if token == "십":
        return 10
    if "십" in token:
        tens, ones = token.split("십", 1)
        if (tens and tens not in digits) or (ones and ones not in digits):
            return None
        return (digits[tens] if tens else 1) * 10 + (digits[ones] if ones else 0)
    return digits.get(token)


def _en_numeral(token: str) -> Optional[int]:
    if token.isdigit():
        return int(token)
    return _EN_WORD_NUM.get(token)


def _relative_year_matches(text: str, today: date) -> list[tuple[int, int, int]]:
    """(start, end, year) for every 'N years from now / ago' the question carries."""
    found: list[tuple[int, int, int]] = []
    for match in _KO_YEARS_AFTER.finditer(text):
        n = _ko_numeral(match.group(1))
        if n is not None and 1 <= n <= 60:
            found.append((match.start(), match.end(), today.year + n))
    for match in _KO_YEARS_BEFORE.finditer(text):
        n = _ko_numeral(match.group(1))
        if n is not None and 1 <= n <= 110:
            found.append((match.start(), match.end(), today.year - n))
    for regex in _EN_YEARS_AFTER:
        for match in regex.finditer(text):
            n = _en_numeral(match.group(1))
            if n is not None and 1 <= n <= 60:
                found.append((match.start(), match.end(), today.year + n))
    for match in _EN_YEARS_BEFORE.finditer(text):
        n = _en_numeral(match.group(1))
        if n is not None and 1 <= n <= 110:
            found.append((match.start(), match.end(), today.year - n))
    return found


def _relative_year_hits(text: str, today: date) -> list[tuple[int, int]]:
    return [(start, year) for start, _, year in _relative_year_matches(text, today)]

# The stage words a question uses, with the ages each one covers. Korean glues
# its particles on, so those match inside the sentence; English matches whole.
LIFE_STAGES = (
    ("childhood", (0, 12),
     ("어릴 때", "어릴때", "어렸을 때", "어렸을때", "어릴 적", "어린 시절", "어린시절",
      "유년기", "초년", "childhood", "as a kid", "as a child", "when i was young",
      "when i was little", "growing up", "my early years")),
    ("teens", (10, 19), ("10대", "십대", "teen", "teens", "teenage", "teenager",
                         "high school")),
    ("twenties", (20, 29), ("20대", "이십대", "twenties", "in my 20s", "my 20s")),
    ("thirties", (30, 39), ("30대", "삼십대", "thirties", "in my 30s", "my 30s")),
    ("forties", (40, 49), ("40대", "사십대", "forties", "in my 40s", "my 40s")),
    ("fifties", (50, 59), ("50대", "오십대", "fifties", "in my 50s", "my 50s")),
    ("sixties", (60, 69), ("60대", "육십대", "sixties", "in my 60s", "my 60s")),
)


# The questions a visitor asks when they are testing the reader rather than
# talking with one: "guess my past", "when was the hardest year". They are the
# ones that make the whole life worth scanning, so they are the ones that open it.
TURNING_WORDS = (
    "hardest", "hardest year", "worst", "worst year", "turning point", "turn of my life",
    "changed my life", "biggest change", "rock bottom", "broke me", "broke my life",
    "hit me hardest", "hit me hardest", "shake", "shook", "unstable", "difficult time",
    "guess", "read my past", "my past", "tell me my past", "what happened to me",
    "my whole life", "life so far", "so far in my life",
    "힘들었", "힘들었던", "힘든 때", "힘든 시기", "힘들었던 때", "가장 힘", "제일 힘",
    "변곡점", "전환점", "맞혀", "맞춰봐", "떠보", "과거", "인생에서", "언제 크게",
    "언제 힘들", "내 인생",
)


def _stage_hits(text: str) -> list[tuple[str, int, int]]:
    """The life stages a question names, in the order they are listed above."""
    found: list[tuple[str, int, int]] = []
    for key, span, words in LIFE_STAGES:
        if _word_hit(words, text):
            found.append((key, span[0], span[1]))
    return found


def asked_periods(chart: dict[str, Any], question: str = "") -> dict[str, Any]:
    """Every period a question names: years, ages (both counts) and stages.

    An age is read twice on purpose — ``birth + age - 1`` is the count that
    starts at one and ``birth + age`` the count that starts at birth — because a
    person who says "seven" may mean either, and the reading must not choose for
    them and then be wrong by a year.
    """
    text = " ".join((question or "").lower().split())
    birth = date.fromisoformat(chart["solar_date"]).year
    this_year = datetime.now(KST).year
    last = min(this_year, ASKED_YEAR_MAX)
    first = max(birth, ASKED_YEAR_MIN)
    explicit: list[int] = []
    for match in _FOUR_DIGIT_YEAR.finditer(text):
        year = int(match.group(1))
        # "1990s" is a decade, not a year, and the stage words already read it.
        if text[match.end():match.end() + 1] == "s":
            continue
        if text[match.end():].startswith(_YEAR_UNIT_AFTER):
            continue
        if first <= year <= last and year not in explicit:
            explicit.append(year)
    # "3년 전", "two years ago" name a past year as surely as a four-digit year.
    for _, year in _relative_year_hits(text, date(this_year, 1, 1)):
        if first <= year <= last and year not in explicit:
            explicit.append(year)
    ages: list[int] = []
    for regex in (_KO_AGE,) + _EN_AGE:
        for match in regex.finditer(text):
            age = int(match.group(1))
            if 0 <= age <= 120 and age not in ages:
                ages.append(age)
    years = list(explicit)
    for age in ages:
        for year in (birth + age - 1, birth + age):
            if first <= year <= last and year not in years:
                years.append(year)
    stages = []
    for key, low, high in _stage_hits(text):
        from_year, to_year = max(birth, birth + low), min(last, birth + high)
        if from_year <= to_year:
            stages.append({"key": key, "from_age": low, "to_age": high,
                           "from_year": from_year, "to_year": to_year})
    return {"years": sorted(years), "explicit_years": explicit, "ages": ages,
            "stages": stages}


def _asked_year_line(info: dict[str, Any]) -> str:
    """A named year with the decade it fell in — one line, prompt-sized."""
    line = _past_line(info)
    band = info.get("band")
    if band:
        line += (f" · 대운 {band['hanja']} {band['ten_god']['korean']} "
                 f"({band['ages']}, {band['starts']}→{band['ends']})")
    return line


def asked_years_context(chart: dict[str, Any], question: str = "") -> str:
    """The years this question names, calculated, for the prompts.

    Nothing is predicted and nothing about the person is assumed: the block is
    the calendar of the stretch they pointed at, so the reader can say "1980,
    庚申 — it met your 寅 and your 巳 as the three-way punishment" and stop,
    letting them say what happened. A stage with no meeting says so plainly; a
    reader who invents drama for a quiet childhood is not reading the chart.
    """
    period = asked_periods(chart, question)
    if not period["years"] and not period["stages"]:
        return ""
    bands = daewoon_bands(chart)
    lines: list[str] = []
    for year in period["years"]:
        lines.append("  - " + _asked_year_line(past_year(chart, year, bands)))
    stage_lines: list[str] = []
    for stage in period["stages"]:
        span = [past_year(chart, year, bands)
                for year in range(stage["from_year"], stage["to_year"] + 1)]
        ranked = sorted([item for item in span if item["score"] > 0],
                        key=lambda item: (-item["score"], item["year"]))[:STAGE_YEARS]
        ranked.sort(key=lambda item: item["year"])
        label = (f"{stage['key']} (age {stage['from_age']}–{stage['to_age']}, "
                 f"{stage['from_year']}–{stage['to_year']})")
        if ranked:
            stage_lines.append("  - " + label + ": "
                               + "; ".join(_asked_year_line(item) for item in ranked))
        else:
            stage_lines.append("  - " + label + ": no year in it makes a clash, punishment, "
                               "three-way punishment, stem clash or turn of the decade — say the "
                               "stretch ran quiet, never invent one")
    counted = ""
    if period["ages"] and period["years"]:
        birth = date.fromisoformat(chart["solar_date"]).year
        named = "; ".join(f"{year} = age {year - birth} counted from birth, "
                          f"age {year - birth + 1} counted from one"
                          for year in period["years"])
        ages = ", ".join(str(age) for age in period["ages"])
        counted = (f"The question's age {ages} is read both ways — the count that starts at birth "
                   f"and the count that starts at one — and both years are calculated: {named}.")
    elif period["explicit_years"]:
        counted = ("The question names " + ", ".join(str(year) for year in period["explicit_years"])
                   + ", calculated below against this chart.")
    stages_text = ("\nLife stage, the four years in it that moved most:\n" + "\n".join(stage_lines)
                   if stage_lines else "")
    years_text = ("Year by year (沖 clash · 刑 punishment · 三刑 three-way punishment · 害 harm · "
                  "六合 combination · 三合 trine):\n" + "\n".join(lines) if lines else
                  "No single year is named by the question — read the stage below.")
    return f"""
## ASKED PERIOD — THE YEAR(S) THIS QUESTION NAMES (calculated — treat as fact)
{counted}
{years_text}{stages_text}
Answer from THIS year (or this one stretch) before the rest of the chart: its hanja, the branch it met, the decade it fell in, and one short line of what that felt like inside. Never say what happened in it — they will tell you — and never move to another year of the stretch they did not ask about.""".strip()


def life_turning_points(chart: dict[str, Any], top: int = TURNING_POINTS,
                        gap: int = TURNING_GAP) -> list[dict[str, Any]]:
    """The years that moved this life most, from birth to now.

    The ten years behind answer "why was 2022 hard"; a seeker asking "when was
    the hardest year of my life" is asking about the whole of it, and answering
    from the last decade is how a reader misses a childhood accident forty years
    back. Every year the person has lived is scored by the same arithmetic the
    year ahead gets — 沖·刑·三刑·天干沖 against the four pillars, and the years a
    decade turns — and the three that stand highest are kept, spaced so that one
    event is not counted three times as three turning points.
    """
    birth = date.fromisoformat(chart["solar_date"]).year
    this_year = datetime.now(KST).year
    bands = daewoon_bands(chart)
    scored = [past_year(chart, year, bands) for year in range(birth + 1, this_year + 1)]
    scored = [item for item in scored if item["score"] > 0]
    scored.sort(key=lambda item: (-item["score"], item["year"]))
    picked: list[dict[str, Any]] = []
    for item in scored:
        if all(abs(item["year"] - other["year"]) >= gap for other in picked):
            picked.append(item)
        if len(picked) >= top:
            break
    if len(picked) < top:                      # a short life, or a quiet chart
        for item in scored:
            if item["year"] not in [other["year"] for other in picked]:
                picked.append(item)
            if len(picked) >= top:
                break
    picked.sort(key=lambda item: -item["score"])
    return picked[:top]


def turning_points_context(chart: dict[str, Any], question: str = "") -> str:
    """The three years of the whole life that moved it most, when asked to guess.

    Only when the question is a probe ("guess my past", "hardest year"): the scan
    is cheap but the block is not free, and a reading asked about 2027 does not
    need 1979 in it.
    """
    text = " ".join((question or "").lower().split())
    if not text or not _word_hit(TURNING_WORDS, text):
        return ""
    this_year = datetime.now(KST).year
    points = life_turning_points(chart)
    if not points:
        return ("## THE TURNING POINTS OF THE WHOLE LIFE (calculated — treat as fact)\n"
                "No year from birth to now makes a clash, punishment, three-way punishment or a "
                "turn of the decade: say the life has run quiet on the branch weather and read the "
                "natal chart instead — never invent a hard year.")
    numbered = "\n".join(f"{index}. {_asked_year_line(item)}"
                          for index, item in enumerate(points, 1))
    return f"""
## THE TURNING POINTS OF THE WHOLE LIFE, TO {this_year} (calculated — treat as fact)
The years that moved this chart most, scored on 沖·刑·三刑·天干沖 and the turn of the decade:
{numbered}
Place ONE of them — the year, its hanja, the branch it met, one line of what that felt like inside — then stop and let them say what it was. Never three at once, never what happened, never a cause, never a name.""".strip()


# ---------------------------------------------------------------------------
# 질문 주제별 핵심 지표 · the topic focus
# ---------------------------------------------------------------------------
# A reading answers a question, and the question already says which part of the
# chart matters. So the marks are picked before the model writes: the spouse
# palace and the spouse star for a love question, 재성 · 식상 · 재고 for money, 인성 ·
# 관성 · 문창 for an exam, the weakest element and the hard months for the body.
# The block is handed over as fact, the way the chart itself is, so an answer
# starts from the right letters instead of touring all of them first.

TOPIC_ORDER = ("love", "wealth", "career", "achievement", "study", "health", "self", "roots",
               "parents", "children", "family")

TOPIC_TITLES = {
    "love": "LOVE · MARRIAGE · THE SPOUSE PALACE",
    "self": "THE SELF · WHAT IS SHOWN · WHAT IS KEPT UNDER IT",
    "wealth": "MONEY · WORK · BUSINESS",
    "career": "WORK · CALLING · BUSINESS OR EMPLOYMENT",
    "study": "EXAMS · STUDY · DOCUMENTS",
    "achievement": "A CONTEST · A DEBUT · A PRIZE — THE WORK AND ITS RECOGNITION",
    "health": "HEALTH · ENERGY · THE BODY",
    "roots": "ANCESTORS · THE HOUSE YOU CAME FROM · THE FIRST YEARS",
    "parents": "PARENTS · SIBLINGS · THE FAMILY YOU CAME UP IN",
    "children": "CHILDREN · THE HOUR PILLAR · THE CHILD STAR",
    "family": "MARRIAGE BED · IN-LAWS · RELATIVES (부부·시댁·처가·친척)",
    "general": "WHOLE CHART — NO SINGLE TOPIC ASKED",
}

# The words a question uses. English words match whole, so "date" in "birth date"
# never opens the love block; the Korean ones match inside the sentence, because
# Korean glues its particles on. Only words that can stand alone are listed: a
# bare 형 would open the family block on 형편 or 유형.
TOPIC_WORDS = {
    "love": (
        "love", "lover", "romance", "romantic", "marriage", "marry", "married",
        "partner", "boyfriend", "girlfriend", "husband", "wife", "spouse", "crush",
        "dating", "relationship", "relationships", "soulmate", "soul mate", "breakup",
        "break up", "separation", "reunion", "get back together", "chemistry with",
        "lover", "lovers", "my ex", "ex-boyfriend", "ex-girlfriend",
        "wedding", "engage", "engaged", "engagement", "divorce", "divorced", "fiance",
        "fiancee", "my person", "the one for me", "affair", "true love", "remarry",
        "supposed to be with", "the right person", "settle down", "find someone",
        "find the one", "future wife", "future husband", "end up with",
        "연애", "결혼", "배우자", "남친", "여친", "애인", "인연", "궁합", "이별", "재회",
        "썸", "신랑", "신부", "아내", "남편", "애정", "연인", "커플", "소개팅", "맞선",
        "이혼", "재혼", "고백", "배필", "혼인", "신접", "홍연",
    ),
    "wealth": (
        "money", "wealth", "wealthy", "rich", "salary", "income", "business",
        "job", "career", "promotion", "raise", "invest", "investment", "debt",
        "loan", "pay", "client", "clients", "company", "work", "hire", "hiring",
        "contract", "customer", "store", "shop", "sell", "selling", "profit",
        "savings", "save", "saving", "bonus", "cash", "budget", "dividend", "stock",
        "stocks", "crypto", "coin", "real estate", "rental", "side income", "side hustle",
        "wage", "paycheck", "commission", "fortune", "finances", "finance", "debt-free",
        "재물", "돈", "사업", "직장", "취업", "이직", "승진", "월급", "연봉", "투자",
        "빚", "대출", "수입", "매출", "장사", "가게", "계약", "수익", "횡재", "벌이",
        "급여", "보너스", "재테크", "주식", "코인", "부동산", "월세", "임대", "목돈",
        "돈벌이", "재산", "자산", "소득",
    ),
    "study": (
        "exam", "exams", "test", "tests", "pass", "passed", "passing", "fail", "failed",
        "fails", "failing", "admission", "admissions", "admitted", "accept", "accepted",
        "acceptance", "get in", "got in", "getting in", "college", "university", "school",
        "study", "studying", "score", "grade", "grades", "interview", "interviewer",
        "scholarship", "dissertation", "thesis", "license", "certificate", "apply",
        "application", "major", "tuition", "enrol", "enrolled", "enrollment", "semester",
        "cutoff", "waitlist", "rejected", "rejection", "graduation", "graduate",
        "시험", "합격", "불합격", "입시", "학업", "공부", "대학", "성적", "논술",
        "면접", "자격증", "유학", "수능", "원서", "붙을까", "붙을 수 있", "붙나", "붙었",
        "붙는다", "붙느냐", "수시", "정시", "학종", "내신", "모의고사", "입학", "장학금",
        "추합", "예비번호", "대학원", "학위", "논문", "낙방", "재수", "반수",
    ),
    "health": (
        "health", "healthy", "sick", "illness", "ill", "disease", "body", "energy",
        "sleep", "insomnia", "tired", "exhausted", "pain", "doctor", "hospital",
        "surgery", "recovery", "stress", "burnout", "weight",
        "건강", "병", "아픈", "아파", "아프", "수술", "잠", "피로", "체력",
        "컨디션", "스트레스", "다이어트", "면역",
    ),
    "career": (
        "career", "job", "jobs", "work", "working", "profession", "vocation", "calling",
        "aptitude", "talent", "business", "company", "office", "employee", "employed",
        "self-employed", "freelance", "startup", "promotion", "colleague", "boss",
        "quit", "resign", "resignation", "career change", "transfer", "leadership",
        "entrepreneur", "own business", "office job", "coworker", "retirement", "retire",
        "직업", "적성", "진로", "사업", "직장", "회사", "창업", "이직", "승진",
        "취업", "전문직", "장사", "자영업", "상사", "동료", "퇴사", "전직", "발령",
        "부업", "명예퇴직", "은퇴", "직무", "배치",
    ),
    "roots": (
        "ancestor", "ancestors", "ancestry", "roots", "lineage", "family background",
        "house i came from", "where i come from", "early environment", "early life",
        "조상", "뿌리", "가문", "집안", "초년", "태생", "어느 집안", "집안 환경",
    ),
    "self": (
        "personality", "character", "my true self", "true self", "real me", "what do i hide",
        "what am i hiding", "what i hide", "hidden self", "inner self", "strengths",
        "weaknesses", "성격", "속마음", "본성", "내면", "나라는 사람", "장단점",
    ),
    "parents": (
        "parent", "parents", "mother", "father", "mom", "mum", "dad", "siblings",
        "brother", "brothers", "sister", "sisters", "upbringing", "raised",
        "부모", "부모님", "어머니", "아버지", "엄마", "아빠", "모친", "부친",
        "형제", "자매", "누나", "언니", "오빠", "동생", "남매", "형님",
    ),
    "children": (
        "child", "children", "son", "sons", "daughter", "daughters", "kid", "kids",
        "baby", "babies", "pregnant", "pregnancy", "my child", "자식", "자녀", "아들",
        "딸", "출산", "임신", "자식운", "아이 운",
    ),
    "family": (
        "family", "in-law", "in law", "in-laws", "inlaws", "mother-in-law",
        "father-in-law", "sister-in-law", "brother-in-law", "relatives", "relative",
        "cousins", "clan", "husband's family", "wife's family",
        "가족", "부부", "부부관계", "시댁", "처가", "시어머니", "시아버지",
        "장모", "장인", "친척", "친인척", "인덕", "며느리", "사위", "혼인",
        "결혼생활",
    ),
    # A contest, a debut, a prize, a selection, a manuscript placed somewhere: the
    # owner's wife asked "올해 신춘문예에 당선될까?" and the engine, which knew only
    # 시험·합격, answered it with no verdict anchor at all (2026-12-18). Words that
    # cannot stand alone are not listed — 수상 lives in 수상하다 — so those are
    # matched as patterns below instead.
    "achievement": (
        "contest", "contests", "competition", "competitions", "award", "awards", "prize",
        "prizes", "winner", "shortlist", "shortlisted", "nominee", "nomination", "nominated",
        "grant", "fellowship", "residency", "submission", "submitted", "manuscript",
        "publish", "published", "publication", "jury", "audition", "debut", "literary",
        "anthology", "byline", "screening", "selected",
        "신춘문예", "당선", "당선작", "당선되", "등단", "입상", "수상작", "공모전", "공모",
        "응모", "투고", "출품", "최종심", "예심", "본심", "심사위원", "문예", "작품상",
        "대상작", "우승", "콘테스트", "경연", "오디션", "신인상", "문학상",
    ),
}

# 십신 → its group, the four names a Korean reading moves in.
GOD_GROUP = {
    "비견": "비겁", "겁재": "비겁",
    "식신": "식상", "상관": "식상",
    "편재": "재성", "정재": "재성",
    "편관": "관성", "정관": "관성",
    "편인": "인성", "정인": "인성",
}
GROUP_HANJA = {"비겁": "比劫", "식상": "食傷", "재성": "財星", "관성": "官星", "인성": "印星"}
GROUP_PLAIN = {
    "비겁": "equals and rivals — the self and the people who mirror it",
    "식상": "output — craft, expression, the work of one's own hands",
    "재성": "wealth — money, and what one manages for other people",
    "관성": "officer — duty, rule, exam and the shape of a role",
    "인성": "resource — support, learning, credentials, a season that rewards study",
}

# 紅艶 (홍염): the classical branch each day stem sets, read as magnetism.
HONG_YEOM = {"甲": "午", "乙": "午", "丙": "寅", "丁": "未", "戊": "辰",
             "己": "辰", "庚": "戌", "辛": "酉", "壬": "子", "癸": "申"}
# 文昌 (문창): the scholar star — the branch of the day stem that reads and writes.
MUN_CHANG = {"甲": "巳", "乙": "午", "丙": "申", "丁": "酉", "戊": "申",
             "己": "酉", "庚": "亥", "辛": "子", "壬": "寅", "癸": "卯"}
# 學堂 (학당): the branch where the day stem is at its 長生 — where it learns.
HAK_DANG = {"甲": "亥", "乙": "午", "丙": "寅", "丁": "酉", "戊": "寅",
            "己": "酉", "庚": "巳", "辛": "子", "壬": "申", "癸": "卯"}

# 財庫: the four storage branches — a vault of money that needs an 沖 to open.
_STORAGE_BRANCHES = ("辰", "戌", "丑", "未")


def _word_hit(words: tuple[str, ...], text: str) -> bool:
    for word in words:
        if not word:
            continue
        if any("가" <= char <= "힣" for char in word):
            if word in text:
                return True
        elif re.search(r"(?<![a-z])" + re.escape(word) + r"(?![a-z])", text):
            return True
    return False


# A question ending is not a subject. "될까" and "떨어질까" are how Korean ends
# almost any yes-or-no question — "올해 잘 될까요?" is not an exam — so the endings
# are matched as one pattern together with the exam object they follow. Every
# exam-shaped question still lands ("수시 될까", "대학은 될까", "시험 떨어질까"),
# and a general question stays general instead of being answered as an exam.
TOPIC_PATTERNS = {
    "study": (r"(붙|합격|불합격|시험|대학|입시|수시|정시|학종|내신|자격증|면접|수능|논술|원서|학위)"
              r"[^?？!\n]{0,14}?(될까|될지|되나|되냐|떨어질|떨)",
              r"(될까|될지|되나|되냐)[^?？!\n]{0,6}?(붙|합격|떨어지)"),
    # 수상 and 선정 are glued to other words (수상하다, 선정적), so they are matched in
    # the forms a question actually uses them in — 수상했어, 선정될까, 당선됐어 — and
    # 함께 이름 붙은 대회·작품과 같이 올 때만 성취 과제로 읽는다.
    "achievement": (r"(수상|선정|입상|당선|등단|채택|게재)(했|할|을|운|됐|된|돼|식|작|받|되)",
                     r"(당선|등단|입상|수상|선정|채택|게재)[^?？!\n]{0,12}?(될까|될지|되나|되냐|될 수)",
                     r"(공모전|공모|신춘문예|콘테스트|경연|오디션|투고|응모)[^?？!\n]{0,16}?"
                     r"(될까|붙을|뽑힐|당선|선정|수상|되나|될지)"),
}


def question_topics(question: str, limit: int = 2) -> list[str]:
    """The subjects a question asks about, in the order the chart reads them.

    Two at most: "will money come with the marriage" is one answer, and a block
    for every word would push the chart the reader actually needs out of view.
    A question with no subject of its own is ``general`` and gets the chart's own
    three marks instead.
    """
    text = (question or "").lower()
    hits = [topic for topic in TOPIC_ORDER if _word_hit(TOPIC_WORDS[topic], text)]
    for topic, patterns in TOPIC_PATTERNS.items():
        if topic in hits:
            continue
        if any(re.search(pattern, text) for pattern in patterns):
            hits.append(topic)
    hits = [topic for topic in TOPIC_ORDER if topic in hits]
    return hits[:max(1, limit)]


def question_topic(question: str) -> str:
    """The first (strongest) subject of a question, or ``general``."""
    topics = question_topics(question, limit=1)
    return topics[0] if topics else "general"


# ---------------------------------------------------------------------------
# 무료 답변의 마지막 한 절 · the one variable a free answer leaves open
# ---------------------------------------------------------------------------
# The owner's note (2026-12-15): "마지막에 내년에 대해 푸는건 왜 그런거야?" and
# "나머지 질문도 꼬리를 물어야지. 내년이면 내년, 다른 주제면 그 주제에 맞는 떡밥을
# 던저야지" — every free answer closed on a 2027 month, so a visitor who asked about
# love or money was sold a year they had never asked about. What the last clause
# points at is decided here, from the question, before a word of the answer is
# written: a question about timing keeps the calculated 2027 window, and every
# other question gets the one unresolved mark of its own subject — read only from
# the letters this chart actually carries, so no cliffhanger is ever invented.

# The words that make a question one about time. English matches whole words, so
# "when" inside "whenever" does not open the 2027 window; Korean matches inside
# the sentence, because Korean glues its particles on.
TIME_WORDS = (
    "next year", "this year", "coming year", "year ahead", "years ahead", "next month",
    "this month", "which month", "what month", "what months", "months ahead", "month ahead",
    "when", "timing", "how soon", "how long", "soon", "future", "ahead", "by the end of",
    "from now", "내년", "올해", "금년", "다음 해", "앞으로", "미래", "언제", "시기",
    "몇 월", "이번 달", "다음 달", "올 한 해", "요즘", "흐름", "상반기", "하반기", "연내",
    "몇 년", "몇년", "몇 해", "몇해", "몇 년도", "몇년도", "어느 해", "어느해",
    "어느 시기", "어느시기",
)
_ANY_YEAR = re.compile(r"(?<!\d)(?:19|20)\d{2}(?!\d)")

# The subject, said the way the free note says it back to the reader.
OPEN_TOPIC_NAMES = {
    "love": "love and the spouse palace",
    "wealth": "money",
    "career": "work",
    "study": "exams and study",
    "health": "health and energy",
    "self": "the self",
    "family": "the marriage bed and the in-laws",
    "parents": "parents and siblings",
    "children": "children",
    "roots": "the family they came from",
    "general": "the whole chart",
}


def asks_about_time(question: str) -> bool:
    """Whether the question reaches for a year, a month or the flow ahead.

    "Will I get the job in 2027", "언제 결혼해", "요즘 흐름 어때" and "내년 운세" are
    timing questions: the free answer closes on the chart's own 2027 window. "Do I
    have a soulmate coming" and "why do my relationships always end" are not, and
    must not be handed a 2027 month they never asked about.
    """
    text = " ".join((question or "").lower().split())
    if not text:
        return False
    if "몇 년생" in text or "몇년생" in text:      # "what year were you born" is not timing
        return False
    if _ANY_YEAR.search(text):
        return True
    # "3년 뒤", "2년 전", "in three years" reach for a year just as a typed year does.
    if _relative_year_hits(text, datetime.now(KST).date()):
        return True
    return _word_hit(TIME_WORDS, text)


def _hidden_words(chart: dict[str, Any], key: str) -> str:
    """The stems under one pillar: '丁 정관 · 己 정인'."""
    rows = hidden_stem_table(chart).get(key) or []
    return " · ".join(f"{row['stem']} {row['god']['korean']}" for row in rows)


def _now_decade(chart: dict[str, Any]) -> Optional[dict[str, Any]]:
    """The ten-year cycle the chart is living in (2026 falls inside one)."""
    return _daewoon_band_in(daewoon_bands(chart), datetime.now(KST).year)


def _open_mark(chart: dict[str, Any], topic: str, year: int = 2027) -> str:
    """The one mark of this subject the free answer has not opened yet.

    Only calculated letters: a star and where it sits, the stem buried under a
    palace, the decade now, the element the chart is thin in. Nothing is predicted
    and nothing about the person is assumed — the reader says why the mark decides
    what they asked, and the paid reading is what opens it.
    """
    counts = god_counts(chart)
    pillars = chart["pillars"]
    gender = ((chart.get("input") or {}).get("gender") or "").strip()
    day = pillars.get("day") or {}
    day_branch = day.get("branch", "")
    band = _decade_at(chart, year)
    decade = (f"the decade {band['hanja']} {band['ten_god']['korean']} "
              f"({band['starts']}→{band['ends']})" if band else "")
    if topic == "love":
        star = "관성" if gender == "female" else ("재성" if gender == "male" else "")
        bits = [_god_summary(counts, star, 2) if star else
                "관성 " + _god_summary(counts, "관성", 1) + " / 재성 " + _god_summary(counts, "재성", 1)]
        if day_branch and _hidden_words(chart, "day"):
            bits.append(f"the spouse palace {day_branch} keeping {_hidden_words(chart, 'day')}")
        return "spouse star — " + "; ".join(bits)
    if topic == "wealth":
        return (_god_summary(counts, "재성", 2) + "; what earns it, "
                + _god_summary(counts, "식상", 1) + "; what splits it, "
                + _god_summary(counts, "비겁", 1))
    if topic == "career":
        return (_god_summary(counts, "관성", 2) + "; own work "
                + _god_summary(counts, "식상", 1) + "; " + decade)
    if topic == "study":
        made = strength(chart)
        return (_god_summary(counts, "인성", 2) + "; " + _god_summary(counts, "관성", 1)
                + f"; what the day master can carry, {made['bias']}")
    if topic == "achievement":
        return (_god_summary(counts, "인성", 1) + "; the work itself " + _god_summary(counts, "식상", 1)
                + "; " + decade)
    if topic == "health":
        warmth = climate(chart)
        thin = ", ".join(chart.get("missing_elements") or [])
        return (f"thin in {chart['weakest_element']}" + (f" (missing {thin})" if thin else "")
                + f", heavy in {chart['dominant_element']}; born into a {warmth['bias']} chart "
                f"(Fire {warmth['fire']}, Water {warmth['water']}, {warmth['season']} month)")
    if topic == "self":
        groups = counts["by_group"]
        quiet = min(groups, key=lambda group: groups[group]) if groups else ""
        bits = []
        if day_branch and _hidden_words(chart, "day"):
            bits.append(f"the day branch {day_branch} keeping {_hidden_words(chart, 'day')}")
        if quiet:
            bits.append(f"the thinnest in the chart, {quiet} {groups[quiet]}")
        return "; ".join(bits)
    if topic == "family":
        month_branch = (pillars.get("month") or {}).get("branch", "")
        bits = []
        if month_branch and day_branch:
            rel = branch_relations(month_branch, day_branch)
            bits.append(f"the house they came from (month {month_branch}) and the bed (day {day_branch}): "
                        + (", ".join(_brief(item) for item in rel) if rel else "no meeting between them"))
        star = "관성" if gender == "female" else ("재성" if gender == "male" else "관성")
        bits.append(_god_summary(counts, star, 1))
        return "; ".join(bits)
    if topic == "parents":
        month = pillars.get("month") or {}
        bits = []
        if month:
            _, god = ten_god(chart["day_master"]["stem"], month["stem"])
            bits.append(f"the month pillar {month['hanja']}, its stem {month['stem']} {god}")
        bits.append("mother star " + _god_summary(counts, "인성", 1))
        bits.append("father star " + _god_summary(counts, "재성", 1))
        return "; ".join(bits)
    if topic == "children":
        hour = pillars.get("hour") or {}
        star = "식상" if gender == "female" else ("관성" if gender == "male" else "식상")
        if not hour:
            return ("no birth time, so no hour pillar: the child star alone, "
                    + _god_summary(counts, star, 1))
        bits = [f"the hour pillar {hour['hanja']}"]
        if _hidden_words(chart, "hour"):
            bits.append(f"its branch {hour['branch']} keeping {_hidden_words(chart, 'hour')}")
        bits.append("child star " + _god_summary(counts, star, 1))
        return "; ".join(bits)
    if topic == "roots":
        year_pillar = pillars.get("year") or {}
        bits = []
        if year_pillar:
            _, god = ten_god(chart["day_master"]["stem"], year_pillar["stem"])
            bits.append(f"the year pillar {year_pillar['hanja']}, its stem {year_pillar['stem']} {god}")
        bands = daewoon_bands(chart)
        if bands:
            bits.append(f"the first decade {bands[0]['hanja']} {bands[0]['ten_god']['korean']} "
                        f"({bands[0]['from_year']}→{bands[0]['to_year']})")
        return "; ".join(bits)
    # No single subject: the cycle a life is inside, and the mark it is thin in.
    groups = counts["by_group"]
    quiet = min(groups, key=lambda group: groups[group]) if groups else ""
    turn = next_transition(chart)
    bits = [decade] if decade else []
    if turn:
        bits.append(f"the next turn, {turn['year']}, into {turn['to_band']['hanja']} "
                    f"{turn['to_band']['ten_god']['korean']}")
    if quiet:
        bits.append(f"the thinnest in the chart, {quiet} {groups[quiet]}")
    return "; ".join(bits)


def open_variable(chart: dict[str, Any], question: str = "", year: int = 2027,
                  topic: Optional[str] = None) -> dict[str, Any]:
    """What the free answer's last clause points at, decided before it is written.

    A timing question gets the chart's calculated window (a month, with its date).
    Any other question gets the unresolved mark of its own subject, in the same
    words the TOPIC FOCUS block carries, so the closing clause is never about a
    year the visitor did not ask about.
    """
    topics = [topic] if topic else question_topics(question, limit=1)
    topic = topics[0] if topics else "general"
    if asks_about_time(question):
        return {"kind": "timing", "topic": topic, "month": decisive_month(chart, year),
                "mark": ""}
    return {"kind": "topic", "topic": topic, "month": None,
            "mark": _open_mark(chart, topic, year)}


def god_counts(chart: dict[str, Any]) -> dict[str, Any]:
    """Every ten god in the chart, visible stems and hidden stems, counted.

    The visible stem of a pillar is the role the world sees; the hidden stems in
    its branch are what is stored underneath. A spouse star or a wealth star that
    is only hidden is still there, so both are counted and each is named where it
    sits — the reader can then say "your 財 is in the hour" instead of a number.
    """
    day_stem = chart["day_master"]["stem"]
    by_god: dict[str, list[str]] = {}
    for key in ("year", "month", "day", "hour"):
        pillar = chart["pillars"].get(key)
        if not pillar:
            continue
        if key != "day":
            _, korean = ten_god(day_stem, pillar["stem"])
            by_god.setdefault(korean, []).append(f"{key} stem {pillar['stem']}")
        for hidden in HIDDEN_STEMS.get(pillar["branch"], ()):
            _, korean = ten_god(day_stem, hidden)
            by_god.setdefault(korean, []).append(
                f"{key} branch {pillar['branch']} (hidden {hidden})")
    by_group: dict[str, int] = {group: 0 for group in GROUP_HANJA}
    where: dict[str, list[str]] = {group: [] for group in GROUP_HANJA}
    for god, places in by_god.items():
        group = GOD_GROUP.get(god)
        if not group:
            continue
        by_group[group] += len(places)
        where[group].extend(places)
    return {"by_god": by_god, "by_group": by_group, "where": where}


def _group_state(count: int) -> str:
    if count <= 0:
        return "none"
    if count == 1:
        return "thin"
    if count >= 4:
        return "heavy"
    return "present"


def _god_summary(counts: dict[str, Any], group: str, limit: int = 2) -> str:
    """'財星 3 (present) — month stem 庚, hour branch 子 (hidden 癸)' in one line."""
    total = counts["by_group"].get(group, 0)
    places = counts["where"].get(group) or []
    shown = ", ".join(places[:limit])
    more = "" if len(places) <= limit else f", +{len(places) - limit} more"
    if not total:
        return f"{group} ({GROUP_HANJA[group]}) none — {GROUP_PLAIN[group]}"
    return f"{group} ({GROUP_HANJA[group]}) {total} ({_group_state(total)}) — {shown}{more}"


def _hidden_gods_line(chart: dict[str, Any],
                      keys: tuple[str, ...] = ("year", "month", "day", "hour")) -> str:
    """The ten gods sitting *under* the visible stems — what a pillar really holds.

    A branch is not one character: 巳 holds 丙 戊 庚, 未 holds 己 丁 乙. A family
    star that is nowhere on the four stems may be sitting in a hidden stem, and
    that is the difference between "no father star" (false) and "the father star
    is buried in the month branch" — the sentence a seeker remembers.
    """
    table = hidden_stem_table(chart)
    bits: list[str] = []
    for key in keys:
        rows = table.get(key) or []
        if not rows:
            continue
        branch = (chart["pillars"].get(key) or {}).get("branch", "")
        names = " · ".join(f"{row['stem']} {row['god']['korean']}" for row in rows)
        bits.append(f"{key} {branch} (藏 {names})")
    return ("Hidden stems (지장간, what the visible chart does not show): "
            + (" · ".join(bits) if bits else "none"))


def _six_kin_line(chart: dict[str, Any]) -> str:
    """육친 전체 in one line, so a family question can open on the group that is loud."""
    counts = god_counts(chart)
    parts = [f"{group} {counts['by_group'].get(group, 0)}" for group in
             ("비겁", "식상", "재성", "관성", "인성")]
    return "Six kin (육친), counted: " + " · ".join(parts)


def _star_hits(chart: dict[str, Any], table: dict[str, str]) -> list[str]:
    """Which pillars carry the star branch the day stem sets (文昌, 學堂, 紅艶)."""
    day_stem = chart["day_master"]["stem"]
    target = table.get(day_stem)
    if not target:
        return []
    return [key for key in ("year", "month", "day", "hour")
            if (chart["pillars"].get(key) or {}).get("branch") == target]


def _month_lines(chart: dict[str, Any], year: int, gods: tuple[str, ...],
                 limit: int = 2) -> list[str]:
    """The months whose stem is one of ``gods``, with the dates they cover."""
    found = []
    for month in sewoon_months(year, chart):
        god = (month.get("ten_god") or {}).get("korean")
        if god in gods:
            found.append(f"{month['hanja']} ({month['starts']}→{month['ends']}, "
                         f"its stem {god})")
    return found[:limit]


def _day_branch_months(chart: dict[str, Any], year: int,
                       words: tuple[str, ...], limit: int = 3) -> list[str]:
    """The months whose branch meets the Day branch the given way, with dates."""
    found = []
    for month in sewoon_months(year, chart):
        kinds = " ".join(month.get("day_relations") or [])
        if any(word in kinds for word in words):
            found.append(f"{month['hanja']} ({month['starts']}→{month['ends']})")
    return found[:limit]


def _love_marks(chart: dict[str, Any], year: int) -> list[str]:
    lines: list[str] = []
    day = chart["pillars"].get("day") or {}
    day_branch = day.get("branch", "")
    if day_branch:
        inside = []
        for key in ("year", "month", "hour"):
            pillar = chart["pillars"].get(key)
            if not pillar:
                continue
            rel = branch_relations(day_branch, pillar["branch"])
            if rel:
                inside.append(f"{key} {pillar['branch']} " + ", ".join(_brief(item) for item in rel))
        lines.append(f"Spouse palace (배우자궁) = Day branch {day_branch}: "
                     + (" · ".join(inside) if inside else
                        "no combination, clash, harm or punishment against it inside the chart"))
        meeting = (sewoon(year, chart)["branch_relations"] or {}).get("day") or []
        lines.append(f"The {year} year branch {sewoon(year, chart)['branch']} "
                     + ("meets the spouse palace as " + ", ".join(_brief(item) for item in meeting)
                        if meeting else "does not meet the spouse palace — that year works on love as weather, not as a door"))
    counts = god_counts(chart)
    gender = ((chart.get("input") or {}).get("gender") or "").strip()
    if gender == "female":
        lines.append("Her spouse star is 관성 (官星, the officer): " + _god_summary(counts, "관성"))
    elif gender == "male":
        lines.append("His spouse star is 재성 (財星, the wealth star): " + _god_summary(counts, "재성"))
    else:
        lines.append("Spouse star (gender not given, so both are shown): "
                     + _god_summary(counts, "관성", 2) + " / " + _god_summary(counts, "재성", 2))
    charm = []
    for label, table in (("桃花 peach blossom", PEACH_BLOSSOM), ("紅艶 red charm", HONG_YEOM)):
        if label.startswith("桃花"):
            hits = [star["pillars"] for star in symbolic_stars(chart)["stars"]
                    if star["key"] == "peach"]
            where = ", ".join(", ".join(hit) for hit in hits)
        else:
            where = ", ".join(_star_hits(chart, table))
        if where:
            charm.append(f"{label} on the {where} pillar")
    lines.append("Attraction stars: " + ("; ".join(charm) if charm else
                 "no 桃花 or 紅艶 branch in the four pillars — the pull is read from the spouse palace alone"))
    opens = _day_branch_months(chart, year, ("six-combination", "trine affinity"))
    if opens:
        lines.append(f"{year} months meeting the spouse palace as a combination: " + "; ".join(opens))
    lines.append(_hidden_gods_line(chart, ("day", "month")))
    return lines


def _wealth_marks(chart: dict[str, Any], year: int) -> list[str]:
    lines: list[str] = []
    counts = god_counts(chart)
    lines.append("Wealth star: " + _god_summary(counts, "재성"))
    lines.append("What produces it: " + _god_summary(counts, "식상"))
    stores = [key for key in ("year", "month", "day", "hour")
              if (chart["pillars"].get(key) or {}).get("branch") in _STORAGE_BRANCHES]
    if stores:
        detail = []
        year_branch = sewoon(year, chart)["branch"]
        for key in stores:
            branch = chart["pillars"][key]["branch"]
            rel = branch_relations(year_branch, branch)
            detail.append(f"{key} {branch}" + (" (" + ", ".join(_brief(item) for item in rel) + ")" if rel else ""))
        lines.append("재고 (財庫, the storage branches 辰戌丑未) in the chart: " + "; ".join(detail)
                     + f" — against the {year} branch {year_branch}")
    else:
        lines.append("재고 (財庫) none — no 辰戌丑未 in the four pillars, so money is read from "
                     "재성 and 식상 alone, never from an opened vault")
    months = _month_lines(chart, year, ("편재", "정재", "식신", "상관"))
    if months:
        lines.append(f"{year} months whose stem is 재성 or 식상: " + "; ".join(months))
    thin = ", ".join(chart.get("missing_elements") or []) or "none"
    lines.append(f"Read the money against: dominant {chart['dominant_element']}, weakest "
                 f"{chart['weakest_element']}, missing {thin}")
    return lines


def _study_marks(chart: dict[str, Any], year: int) -> list[str]:
    lines: list[str] = []
    counts = god_counts(chart)
    lines.append("Resource star (learning, credentials): " + _god_summary(counts, "인성"))
    lines.append("Officer star (exam, rule, the shape of the role): " + _god_summary(counts, "관성"))
    stars = []
    for label, table in (("文昌 문창", MUN_CHANG), ("學堂 학당", HAK_DANG)):
        where = ", ".join(_star_hits(chart, table))
        if where:
            stars.append(f"{label} on the {where} pillar")
    lines.append("Scholar stars: " + ("; ".join(stars) if stars else
                 "no 文昌 or 學堂 branch among the four pillars — the exam is read from 인성 and 관성 alone"))
    months = _month_lines(chart, year, ("정인", "편인", "정관", "편관"))
    if months:
        lines.append(f"{year} months whose stem is 인성 or 관성 (the reading months): " + "; ".join(months))
    made = strength(chart)
    lines.append("Can the day master carry a long preparation: " + made["bias"] + " — " + made["line"].split(".")[0])
    return lines


def _achievement_marks(chart: dict[str, Any], year: int) -> list[str]:
    """The papers a contest or a debut is read from — 인성, 식상 and the decade.

    Only calculated letters, the way every block here is: what the chart holds of
    the paper (인성) and of the work itself (식상), what the decade now supplies,
    the scholar stars, and the months of the asked year whose stem is one of them.
    Nothing here says whether the piece is good; it says what the reading stands on.
    """
    lines: list[str] = []
    counts = god_counts(chart)
    lines.append("The paper a jury reads (인성): " + _god_summary(counts, "인성"))
    lines.append("The work itself (식상): " + _god_summary(counts, "식상"))
    lines.append("The field of rivals (비겁): " + _god_summary(counts, "비겁"))
    decade = _decade_at(chart, year)
    if decade:
        group = GOD_GROUP.get(decade["ten_god"]["korean"], "")
        lines.append(f"The decade in {year}: {decade['hanja']} {decade['ten_god']['korean']} "
                     f"({decade['ages']}) — supplies {group or 'nothing on this subject'} for its "
                     "ten years, so a star thin in the natal chart is not thin in that decade")
    stars = []
    for label, table in (("文昌 문창", MUN_CHANG), ("學堂 학당", HAK_DANG)):
        where = ", ".join(_star_hits(chart, table))
        if where:
            stars.append(f"{label} on the {where} pillar")
    lines.append("Scholar stars: " + ("; ".join(stars) if stars else
                 "none — the entry is read from 인성 and 식상 alone"))
    months = _month_lines(chart, year, ("정인", "편인", "식신", "상관"))
    if months:
        lines.append(f"{year} months whose stem is 인성 or 식상 (the months the work can be sent out): "
                     + "; ".join(months))
    return lines


def _health_marks(chart: dict[str, Any], year: int) -> list[str]:
    lines: list[str] = []
    thin = ", ".join(chart.get("missing_elements") or [])
    lines.append(f"Element that is thin: weakest {chart['weakest_element']}"
                 + (f", missing {thin}" if thin else ", nothing missing")
                 + f"; heaviest {chart['dominant_element']} (what the body has too much of)")
    warmth = climate(chart)
    lines.append(f"Climate it was born into: {warmth['bias']} — Fire {warmth['fire']}, "
                 f"Water {warmth['water']}, month branch {warmth['month_branch']} ({warmth['season']})")
    hard = _day_branch_months(chart, year, ("clash", "harm", "punishment"))
    lines.append(f"{year} months that press on the Day branch (pace them, do not fear them): "
                 + ("; ".join(hard) if hard else "none — no clash, harm or punishment to the Day branch this year"))
    made = strength(chart)
    lines.append("Load the chart carries: " + made["line"])
    return lines


def _roots_marks(chart: dict[str, Any], year: int) -> list[str]:
    """Ancestors, the house they came from, and the first years — the Year pillar.

    The Year pillar is 조상 and 초년 in the old reading: what was handed over
    before the person could choose anything. Its stem is named as a god, its
    branch as the meetings it makes, and its hidden stems as whatever family star
    is buried there — a root that never shows on the surface still counts.
    """
    lines: list[str] = []
    pillars = chart["pillars"]
    year_pillar = pillars.get("year") or {}
    day_stem = chart["day_master"]["stem"]
    if year_pillar:
        _, god = ten_god(day_stem, year_pillar["stem"])
        lines.append(f"Year pillar {year_pillar['hanja']} (조상·초년) — its stem "
                     f"{year_pillar['stem']} is {god} to the Day Master: the root of the line, "
                     "and the first dozen years")
        inside = []
        for key in ("month", "day", "hour"):
            other = pillars.get(key)
            if not other:
                continue
            rel = branch_relations(year_pillar["branch"], other["branch"])
            if rel:
                inside.append(f"{key} {other['branch']} " + ", ".join(_brief(item) for item in rel))
        lines.append(f"The root branch {year_pillar['branch']}: "
                     + (" · ".join(inside) if inside else
                        "no combination, clash, harm or punishment inside the chart — the root sits quiet"))
    bands = daewoon_bands(chart)
    if bands:
        first = bands[0]
        lines.append(f"The first decade (초년 대운) {first['hanja']} {first['ten_god']['korean']} "
                     f"{first['ages']} ({first['starts']}→{first['ends']}) — what the house gave "
                     "and what it asked, before the person chose anything")
    void = (symbolic_stars(chart).get("void") or {})
    lines.append("空亡 on the root: "
                 + ("the " + ", ".join(void.get("pillars") or []) + " pillar — a bond that asks "
                    "distance, never a lost one" if void.get("pillars") else "none"))
    lines.append(_hidden_gods_line(chart, ("year",)))
    lines.append("Support star that carries a family line (인성): " + _god_summary(god_counts(chart), "인성", 1))
    return lines


def _career_marks(chart: dict[str, Any], year: int) -> list[str]:
    """What the chart is built to do: structure, the balancing element, the three gods.

    격국 says the shape of the work, 용신 what it needs around it, and the three
    gods say which side of it thrills: 식상 for craft and voice, 관성 for office,
    duty and a name, 재성 for the result and the money. 驛馬 and 華蓋 sit beside
    them — the chart that travels and the chart that works alone — and the stems
    buried under the pillars say what the work is when nobody is watching.
    """
    lines: list[str] = []
    counts = god_counts(chart)
    structure = gyeokguk(chart)
    balance = yongsin(chart)
    lines.append("Structure (격국): " + (structure["line"] or "not set by the month branch"))
    lines.append("The element the work needs around it (용신): " + balance["line"])
    lines.append("Craft, voice, the work of one's own hands (식상): " + _god_summary(counts, "식상"))
    lines.append("Office, duty, a name, a rank (관성): " + _god_summary(counts, "관성"))
    lines.append("Result and the money it makes (재성): " + _god_summary(counts, "재성"))
    stars = symbolic_stars(chart)["stars"]
    horse = ", ".join(", ".join(item["pillars"]) for item in stars if item["key"] == "horse")
    canopy = ", ".join(", ".join(item["pillars"]) for item in stars if item["key"] == "canopy")
    lines.append("驛馬 (movement, travel, a trade that moves): "
                 + (f"on the {horse} pillar" if horse else "none in the four pillars"))
    lines.append("華蓋 (solitary craft, the specialist's temperament): "
                 + (f"on the {canopy} pillar" if canopy else "none in the four pillars"))
    lines.append(_hidden_gods_line(chart, ("month", "day")))
    groups = counts["by_group"]
    lines.append(f"Employment or one's own business, as the chart weighs it: 관성 {groups.get('관성', 0)} "
                 f"(an organization) against 식상 {groups.get('식상', 0)} + 재성 {groups.get('재성', 0)} "
                 "(one's own work and its money)")
    return lines


def _parents_marks(chart: dict[str, Any], year: int) -> list[str]:
    """Parents and siblings: the Month pillar, the mother·father·sibling stars.

    The Month pillar is 부모·형제궁 — the house a person grew up in — so it is
    read with the same branch rules as any palace, its 空亡 named, and the stems
    buried under it read as the kinship nobody says out loud.
    """
    lines: list[str] = []
    pillars = chart["pillars"]
    counts = god_counts(chart)
    day_stem = chart["day_master"]["stem"]
    month = pillars.get("month") or {}
    if month:
        _, god = ten_god(day_stem, month["stem"])
        lines.append(f"Month pillar {month['hanja']} (부모·형제궁, the house you came up in) — its "
                     f"stem {month['stem']} is {god}")
        inside = []
        for key in ("year", "day", "hour"):
            other = pillars.get(key)
            if not other:
                continue
            rel = branch_relations(month["branch"], other["branch"])
            if rel:
                inside.append(f"{key} {other['branch']} " + ", ".join(_brief(item) for item in rel))
        lines.append(f"The house branch {month['branch']}: "
                     + (" · ".join(inside) if inside else
                        "no combination, clash, harm or punishment inside the chart — the "
                        "parents' house stands quiet, and so does the leaving of it"))
    lines.append("Mother star (인성, 印星): " + _god_summary(counts, "인성"))
    lines.append("Father star (재성, 財星): " + _god_summary(counts, "재성"))
    lines.append("Siblings and equals (비겁, 比劫): " + _god_summary(counts, "비겁"))
    void = (symbolic_stars(chart).get("void") or {})
    lines.append("空亡 on the family pillars: "
                 + (", ".join(void.get("pillars") or [])
                    + " — a bond that asks distance, never a bond that is gone"
                    if void.get("pillars") else "none"))
    lines.append(_hidden_gods_line(chart, ("year", "month")))
    lines.append(_six_kin_line(chart))
    return lines


def _children_marks(chart: dict[str, Any], year: int) -> list[str]:
    """Children: the Hour pillar, the child star, and what the hour meets.

    자녀궁 is the hour, and the child star differs by gender — 식상 for a woman,
    관성 for a man — so both are carried when the gender is not given. Without a
    birth time there is no hour pillar at all, and the block says so once rather
    than reading a palace that is not in the chart.
    """
    lines: list[str] = []
    pillars = chart["pillars"]
    counts = god_counts(chart)
    gender = ((chart.get("input") or {}).get("gender") or "").strip()
    hour = pillars.get("hour") or {}
    if hour:
        inside = []
        for key in ("year", "month", "day"):
            other = pillars.get(key)
            if not other:
                continue
            rel = branch_relations(hour["branch"], other["branch"])
            if rel:
                inside.append(f"{key} {other['branch']} " + ", ".join(_brief(item) for item in rel))
        lines.append(f"Hour pillar {hour['hanja']} (자녀궁, the children's palace) = branch "
                     f"{hour['branch']}: "
                     + (" · ".join(inside) if inside else
                        "no meeting inside the chart — the palace stands quiet"))
        lines.append(_hidden_gods_line(chart, ("hour",)))
    else:
        lines.append("No birth time was given, so this chart has no Hour pillar: the children are "
                     "read from the child star alone — say once, in half a sentence, that the hour "
                     "is not in the chart")
    if gender == "female":
        lines.append("Her child star is 식상 (食傷, her output): " + _god_summary(counts, "식상"))
    elif gender == "male":
        lines.append("His child star is 관성 (官星, the officer): " + _god_summary(counts, "관성"))
    else:
        lines.append("Child star (gender not given, so both are shown): "
                     + _god_summary(counts, "식상", 2) + " / " + _god_summary(counts, "관성", 2))
    return lines


def _family_marks(chart: dict[str, Any], year: int) -> list[str]:
    """The marriage bed, the in-law house, and the relatives a life leans on.

    부부 is read from the Day branch — the spouse palace — and the balance of the
    spouse star; 시댁·처가 from that star's household meeting the Month branch
    (the family one came from) and the Day branch (the bed): the further apart
    they sit, the more the marriage asks a separate house. 친척 and 인덕 are the
    비겁·인성 counts and whatever the hidden stems keep of them.
    """
    lines: list[str] = []
    pillars = chart["pillars"]
    counts = god_counts(chart)
    gender = ((chart.get("input") or {}).get("gender") or "").strip()
    day_branch = (pillars.get("day") or {}).get("branch", "")
    month_branch = (pillars.get("month") or {}).get("branch", "")
    if day_branch:
        inside = []
        for key in ("year", "month", "hour"):
            other = pillars.get(key)
            if not other:
                continue
            rel = branch_relations(day_branch, other["branch"])
            if rel:
                inside.append(f"{key} {other['branch']} " + ", ".join(_brief(item) for item in rel))
        lines.append(f"The marriage bed (일지 배우자궁 {day_branch}): "
                     + (" · ".join(inside) if inside else
                        "nothing inside the chart meets it — the bond is read from the spouse star alone"))
    if gender == "female":
        lines.append("Spouse star, and the house she marries into (관성, 시댁): "
                     + _god_summary(counts, "관성"))
    elif gender == "male":
        lines.append("Spouse star, and the house he marries into (재성, 처가): "
                     + _god_summary(counts, "재성"))
    else:
        lines.append("Spouse star (gender not given, both shown): 관성 "
                     + _god_summary(counts, "관성", 1) + " / " + _god_summary(counts, "재성", 1))
    if month_branch and day_branch:
        rel = branch_relations(month_branch, day_branch)
        lines.append(f"The two houses — the one you came from (month {month_branch}) and the bed "
                     f"(day {day_branch}): "
                     + (", ".join(_brief(item) for item in rel)
                        + " — how close the two families end up living, in the old reading"
                        if rel else
                        "no meeting between them — the marriage asks its own house, at a distance"))
    lines.append("Relatives and the support of people (비겁 + 인성): "
                 + _god_summary(counts, "비겁", 1) + " / " + _god_summary(counts, "인성", 1))
    lines.append(_hidden_gods_line(chart, ("month", "day")))
    lines.append(_six_kin_line(chart))
    return lines


def _self_marks(chart: dict[str, Any], year: int) -> list[str]:
    """The self: the Day Master, the mask, and what is kept under the surface.

    "Read my personality" is the question a visitor asks to see whether the
    reader has anything at all, and the answer that lands is never a list of
    traits: it is the Day Master's own image, the god the world meets (관성 is the
    mask, 인성 what is kept private, 식상 what leaks out) and the stems buried under
    the day branch — the part that only shows when someone gets close.
    """
    lines: list[str] = []
    dm = chart["day_master"]
    plain = chart.get("plain") or plain_chart(chart)
    image = ((plain.get("day") or {}).get("short") or "")
    lines.append(f"Day Master {dm['hanja']} ({dm['roman']}) — {dm['yin_yang']} {dm['element']}"
                 + (f", which reads like {image}" if image else ""))
    counts = god_counts(chart)
    groups = counts["by_group"]
    if groups:
        loud = max(groups, key=lambda group: groups[group])
        quiet = min(groups, key=lambda group: groups[group])
        lines.append(f"What the world meets first: {loud} {groups[loud]} ({GROUP_PLAIN[loud]}); "
                     f"what is thinnest in the chart: {quiet} {groups[quiet]}")
    lines.append("The mask and the private room — 관성 (the face kept) / 인성 (what is kept back): "
                 + _god_summary(counts, "관성", 1) + " / " + _god_summary(counts, "인성", 1))
    lines.append("What leaks out without meaning to (식상): " + _god_summary(counts, "식상", 1))
    lines.append(_hidden_gods_line(chart, ("day",)))
    canopy = ", ".join(", ".join(item["pillars"]) for item in symbolic_stars(chart)["stars"]
                       if item["key"] == "canopy")
    if canopy:
        lines.append(f"華蓋 on the {canopy} pillar — the solitary streak: someone who is alone "
                     "well, and needs it")
    return lines


_TOPIC_BUILDERS = {"love": _love_marks, "wealth": _wealth_marks, "career": _career_marks,
                   "study": _study_marks, "achievement": _achievement_marks,
                   "health": _health_marks, "self": _self_marks,
                   "roots": _roots_marks, "parents": _parents_marks,
                   "children": _children_marks, "family": _family_marks}


# ---------------------------------------------------------------------------
# 판정 앵커 · the verdict anchor
# ---------------------------------------------------------------------------
# The owner's note (2026-12-15): "여전히 이랬다 저랬다해. 합격 불합격을 다른 질문으로
# 하면" — ask one chart "will he get in?" and then "could he fail?" and the same
# letters were weighed twice and answered on two sides. ``chatcache`` cannot help:
# it only hands back an answer to a question it has already seen word for word, and
# the words changed. What was missing was a decision taken before the model writes
# a single sentence.
#
# So the engine decides it here, once, in plain arithmetic: the pans a Korean
# reader keeps for each subject — 인성·관성 against 재성·비겁 for an exam, 재성·식상
# against 비겁 for money, the spouse palace and the spouse star for love, 관성·식상
# and 驛馬 for a career — read together with the decade they are living and the two
# years that sit on it, 2026 丙午 closing and 2027 丁未 ahead. The same chart and the
# same subject always return the same number, and the number sets the direction the
# answer has to take: ``topic_focus`` puts it at the top of its block, and the rules
# in ``prompts.py`` forbid the reader from turning it around because the question
# was worded the other way.
#
# What the three verdicts mean, in the words the reader answers with:
#   Leans Yes     — the energy of this chart and this year stands on the side of it
#                   happening (붙는 쪽으로 기울어 있음)
#   Close Contest — the support and the resistance are level, and what decides it is
#                   a month or a move, not the chart (접전)
#   Uphill        — clash, pressure and a thin star leave it on the harder side
#                   (기운이 눌려 있음)

VERDICT_TOPICS = {"study": "exam", "wealth": "money", "love": "love", "career": "career",
                  # A contest, a debut, a prize or a selection is its own subject: it
                  # carries 인성 (the paper a jury reads) and 식상 (the work itself)
                  # rather than the 관성 a school seat is read from (2026-12-18).
                  "achievement": "achievement"}
VERDICT_LABELS = {"exam": "EXAM", "money": "MONEY", "love": "LOVE", "career": "CAREER",
                  "achievement": "ACHIEVEMENT"}
VERDICT_SUBJECT = {
    "exam": "a pass or a place (합격·입시·수시)",
    "money": "money and what the work earns (재물·돈)",
    "love": "love and marriage (연애·결혼)",
    "career": "work, staying or leaving (직장·이직)",
    "achievement": ("a contest, a debut or a prize — 당선·등단·수상·선정·공모전 "
                    "(the work itself, and the recognition it asks for)"),
}
VERDICT_YEAR = 2027            # the year this service reads
VERDICT_LEANS = "Leans Yes"
VERDICT_CLOSE = "Close Contest"
VERDICT_UPHILL = "Uphill"
VERDICT_CUT = 2                # from here the score is a direction; under it, a contest

# How the answer is shaped once the direction is fixed. A negative question is a
# question, never a new reading: "could I fail?" is the same chart asked sideways.
VERDICT_GUIDE = {
    VERDICT_LEANS: ("Answer it first, in that direction — \"this one goes your way\" / \"붙는 "
                    "쪽으로 기운이 기울어 있습니다\" — then the margin it is read from. Leaning is "
                    "not a promise."),
    VERDICT_CLOSE: ("Answer it first as a close contest — \"접전입니다\" / \"a close one, and this "
                    "is what decides it\" — then the mark or the month that decides. Never a flat "
                    "yes, never a flat no."),
    VERDICT_UPHILL: ("Answer it first as the harder side — \"기운이 눌려 있습니다\" / \"this one "
                     "runs uphill\" — then the mark that presses and the month that manages it. "
                     "Never a flat no, never a certainty of failure."),
}


def _year_pillar_letters(year: int) -> tuple[str, str, str, str]:
    """The two characters of one year pillar and their elements — for any year.

    ``sewoon`` carries the long description of 2027 only, but the balance behind a
    verdict needs the year that is closing as well, and 2026 丙午 is the ordinary
    60-cycle: 丙 Fire over 午 Fire. Counted here rather than looked up.
    """
    stem, branch = STEMS[(year - 4) % 10], BRANCHES[(year - 4) % 12]
    return stem, branch, STEM_ELEMENT[stem], BRANCH_ELEMENT[branch]


def _year_reading(chart: dict[str, Any], year: int) -> dict[str, Any]:
    """A year pillar read against this chart: its god, its elements, its meetings."""
    stem, branch, stem_element, branch_element = _year_pillar_letters(year)
    _, god = ten_god(chart["day_master"]["stem"], stem)
    meets = {key: branch_relations(branch, pillar["branch"])
             for key, pillar in chart["pillars"].items()}
    return {"year": year, "hanja": stem + branch, "stem": stem, "branch": branch,
            "stem_element": stem_element, "branch_element": branch_element,
            "god": god, "meets": {key: value for key, value in meets.items() if value}}


def _relation_lean(relations: list[str]) -> str:
    """'presses' / 'opens' / '' — the way one set of branch meetings leans.

    A clash, a punishment or a harm is read before a combination: a year branch
    that both combines and punishes a pillar is still pressing on it.
    """
    text = " ".join(relations or [])
    if any(word in text for word in ("clash", "punishment", "harm", "same branch")):
        return "presses"
    if "six-combination" in text or "trine affinity" in text:
        return "opens"
    return ""


def _decade_now(chart: dict[str, Any]) -> Optional[dict[str, Any]]:
    """The ten-year cycle the seeker is living, whichever gate this chart reads by."""
    data = daewoon(chart, 5)
    cycles = data["forward"] if data["direction"] == "undetermined" else data["cycles"]
    if not cycles:
        return None
    return next((cycle for cycle in cycles if cycle.get("now")), cycles[0])


def _decade_at(chart: dict[str, Any], year: int) -> Optional[dict[str, Any]]:
    """The ten-year cycle the chart lives in during calendar ``year``, or None.

    The verdict used to stand on today's decade whatever year the question named,
    so a question about 2033 was weighed with the decade of 2026 (2026-12-18).
    ``daewoon_bands`` counts the real dates — 대운수 in years and months — and the
    band that holds the year is the cycle then, the turning year taking the band
    that starts in it (``_daewoon_band_in``). Before the first cycle turns there is
    no decade to stand on, so None is returned instead of borrowing one.
    """
    if not chart:
        return None
    return _daewoon_band_in(daewoon_bands(chart, 14), year)


def _pan_margin(groups: dict[str, int], support: tuple[str, ...],
                against: tuple[str, ...]) -> tuple[int, str]:
    """The two pans of one subject, and the margin between them.

    A Korean reader keeps two pans rather than a list of bonuses: the groups that
    carry the subject on one side, the groups that press on it on the other, and
    the difference between the two counts is what the answer leans on. It is
    written out so the reader can quote the margin instead of inventing one.
    """
    up = sum(groups.get(group, 0) for group in support)
    down = sum(groups.get(group, 0) for group in against)
    line = (f"{' + '.join(f'{group} {groups.get(group, 0)}' for group in support)} = {up} "
            f"against {' + '.join(f'{group} {groups.get(group, 0)}' for group in against)} = {down}")
    return up - down, line


# The two pans each subject is weighed on. The counts are the chart's own; this
# table only says which side of the scale each group stands on for this question —
# 인성 and 관성 carry a pass, 재성 and 비겁 press on it; 재성 and 식상 carry money, 비겁
# and the ease of 인성 take it away; 관성 and 식상 carry a career, 비겁 and the same
# comfort hold it still. Love is one star against a crowd, so ``_love_pans`` builds
# it from the seeker's own spouse star.
VERDICT_PANS = {
    "exam": (("인성", "관성"), ("재성", "비겁")),
    "money": (("재성", "식상"), ("비겁", "인성")),
    "career": (("관성", "식상"), ("비겁", "인성")),
    # A contest or a debut is won with a manuscript: 인성 is the paper a jury reads
    # (and the credential that lands it), 식상 is the work itself; 재성 presses 인성
    # (재극인, the living that eats the writing hours) and 비겁 is the field of rivals
    # who sent something too. 상관패인 — 인성 holding strong 식상 — is the old mark of
    # the writer who is read, and it is counted as a situation below.
    "achievement": (("인성", "식상"), ("재성", "비겁")),
}


def _love_pans(groups: dict[str, int],
               gender: str) -> tuple[tuple[str, ...], tuple[str, ...], str]:
    """Love weighs one star against the crowd that competes for it.

    재성 is a man's wife star and 관성 a woman's husband star, and 비겁 is the equals
    who stand in the same line, so the pan is that star against 비겁. With no gender
    given both are read and the heavier one speaks, the way the topic block does.
    """
    if gender == "female":
        # 상관 is on the other pan as well: 상관견관, the output that argues with the
        # officer, is the old reading of the bond that keeps slipping away.
        return ("관성",), ("비겁", "상관"), "관성 (the husband star)"
    if gender == "male":
        return ("재성",), ("비겁",), "재성 (the wife star)"
    star = "관성" if groups.get("관성", 0) >= groups.get("재성", 0) else "재성"
    return (star,), ("비겁",), f"{star} (the spouse star, read both ways)"


def _verdict_situations(chart: dict[str, Any], name: str, year: int,
                        gender: str, support: tuple[str, ...] = (),
                        against: tuple[str, ...] = ()) -> list[tuple[int, str]]:
    """The weather on top of the pans: the years, the decade, and the stars.

    Each row is one mark that moves the scale a single step, and each one is
    quotable: the year's own god over the day master, the branch it sends against
    the pillar that subject lives in, the decade's god, the scholar star or the
    charm. This is what makes two charts with the same counts come out
    differently — and what the answer names after the margin.

    The decade is read on the pan (2026-12-18): a letter the 대운 brings counts as
    present for its ten years, so a subject the natal chart is thin in is not thin
    while a decade supplies it. That is the difference between the letters a person
    owns and the weather they live under, and a verdict that ignores it marks down
    every chart with one 인성 and no regard for the 인성 decade it is standing in.
    """
    groups = god_counts(chart)["by_group"]
    made = strength(chart)
    # The decade of the year the question asks about, never today's by habit.
    decade = _decade_at(chart, year)
    this_year = _year_reading(chart, year)
    last_year = _year_reading(chart, year - 1)
    dm = chart["day_master"]["stem"]
    rows: list[tuple[int, str]] = []

    def year_god_row(favour: tuple[str, ...], against: tuple[str, ...], forit: str,
                     opposed: str) -> None:
        god = this_year["god"]
        if god in favour:
            rows.append((1, f"{year} {this_year['stem']} is {god} to your {dm} — {forit}"))
        elif god in against:
            rows.append((-1, f"{year} {this_year['stem']} is {god} to your {dm} — {opposed}"))

    def meeting_rows(keys: tuple[str, ...], opening: str, pressing: str) -> None:
        for key in keys:
            relations = this_year["meets"].get(key) or []
            lean = _relation_lean(relations)
            if lean == "presses":
                rows.append((-1, f"{this_year['hanja']} meets your {key} branch as "
                                 f"{_brief(relations[0])} — {pressing}"))
            elif lean == "opens":
                rows.append((1, f"{this_year['hanja']} meets your {key} branch as "
                                f"{_brief(relations[0])} — {opening}"))

    def last_year_row(key: str, opening: str, pressing: str) -> None:
        relations = last_year["meets"].get(key) or []
        lean = _relation_lean(relations)
        # 2026 is "the year that closes" only when the verdict is read on 2027. On any
        # other year it is simply the year before, and calling it the closing year
        # would put next year's story on this year's answer (2026-12-18).
        label = (f"{last_year['year']} {last_year['hanja']}, the year that closes" if year == VERDICT_YEAR
                 else f"{last_year['year']} {last_year['hanja']}, the year before")
        if lean == "presses":
            rows.append((-1, f"{label}, met your {key} branch "
                             f"as {_brief(relations[0])} — {pressing}"))
        elif lean == "opens":
            rows.append((1, f"{label}, met your {key} branch "
                            f"as {_brief(relations[0])} — {opening}"))

    scholar = sorted({key for key in ("year", "month", "day", "hour")
                      if (chart["pillars"].get(key) or {}).get("branch")
                      in (_star_hits(chart, MUN_CHANG) + _star_hits(chart, HAK_DANG))})
    horse = [item["pillars"] for item in symbolic_stars(chart)["stars"] if item["key"] == "horse"]
    charm = [item["pillars"] for item in symbolic_stars(chart)["stars"] if item["key"] == "peach"]
    if _star_hits(chart, HONG_YEOM):
        charm.append(_star_hits(chart, HONG_YEOM))

    # The decade on the pan: a letter the 대운 brings counts as present for its ten
    # years, so a star the natal chart is thin in is not thin while a decade supplies
    # it. This sits above the branch rows because it is the whole point (2026-12-18):
    # 「인성 1개뿐이라 안 된다」는 재단은 그 사람이 인성 대운에 서 있다는 사실을 놓친
    # 것이다. Love keeps its own row below — its pan is one star, not a pair of groups.
    decade_group = GOD_GROUP.get(decade["ten_god"]["korean"], "") if decade else ""
    if decade and name != "love" and decade_group in support:
        rows.append((1, f"the decade {decade['hanja']} is {decade['ten_god']['korean']} — it supplies "
                        f"{decade_group}, where the natal chart holds {groups.get(decade_group, 0)}"))
    elif decade and name != "love" and decade_group in against:
        rows.append((-1, f"the decade {decade['hanja']} is {decade['ten_god']['korean']} — {decade_group} "
                         "sits on the far pan of this subject for these ten years"))

    if name == "exam":
        if scholar:
            rows.append((1, "文昌·學堂 on the " + ", ".join(scholar) + " pillar — the scholar star "
                            "an exam is read from"))
        year_god_row(("정인", "편인", "정관", "편관"), ("정재", "편재", "상관"),
                     "the year itself signs the paper", "the year pulls the other way")
        meeting_rows(("day", "month"), "the reading seat opens", "the seat is contested")
        last_year_row("day", "last year's door is still open", "the ground under the study moved")
        officer = groups.get("관성", 0)
        if made["bias"] == "weak" and officer >= 3:
            rows.append((-1, f"신약 against 관성 {officer} — the pressure outruns the body this year"))

    elif name == "achievement":
        # 공모전·당선·등단·수상: the manuscript against the field. The two marks that
        # decide it are 인성 (the paper a jury reads, the credential that lands it) and
        # 식상 (the work itself), and 상관패인 is the classical signature of the writer
        # who is read — strong output held by a resource star.
        if scholar:
            rows.append((1, "文昌·學堂 on the " + ", ".join(scholar) + " pillar — the star a "
                            "manuscript is read from"))
        year_god_row(("정인", "편인", "식신", "상관"), ("정재", "편재", "비견", "겁재"),
                     "the year carries the work out into the world",
                     "the year asks for the living before the work")
        meeting_rows(("day", "month"), "the work's door opens", "the work is held at the door")
        last_year_row("day", "last year kept the door open", "last year pressed on the work")
        resource = groups.get("인성", 0)
        if groups.get("식상", 0) >= 2 and resource >= 1:
            rows.append((1, f"상관패인 — 식상 {groups.get('식상', 0)} held by 인성 {resource} "
                            "in the chart itself: the old mark of a writer whose work is read"))
        elif groups.get("식상", 0) >= 2 and resource == 0 and decade_group != "인성":
            rows.append((-1, "식상 is loud and no 인성 holds it — the writing runs ahead of the paper "
                             "that would carry it"))
        rivals = groups.get("비겁", 0)
        if rivals >= 2:
            rows.append((-1, f"비겁 {rivals} — a crowded field, and the same prize has many hands on it"))

    elif name == "money":
        stores = [key for key in ("year", "month", "day", "hour")
                  if (chart["pillars"].get(key) or {}).get("branch") in _STORAGE_BRANCHES]
        if stores:
            opened = [key for key in stores
                      if _relation_lean(this_year["meets"].get(key) or []) == "presses"]
            if opened:
                rows.append((1, f"the vault (재고) on the {', '.join(opened)} branch is opened by "
                                f"{this_year['hanja']} — money that was stored moves"))
            else:
                rows.append((-1, "a vault (재고) sits in the chart and no clash opens it this year"))
        year_god_row(("정재", "편재", "식신", "상관"), ("비견", "겁재"),
                     "the year pays for the work", "the year spends what it brings")
        meeting_rows(("day",), "the money door opens", "the purse is pressed")
        last_year_row("day", "last year kept a door open", "last year pressed on the purse")
        wealth = groups.get("재성", 0)
        if made["bias"] == "weak" and wealth >= 3:
            rows.append((-1, f"신약 with 재성 {wealth} — more money than the body can carry"))

    elif name == "love":
        star = "관성" if gender == "female" else "재성" if gender == "male" else ""
        meeting_rows(("day",), "the spouse palace opens", "the spouse palace is pressed")
        last_year_row("day", "last year kept the door open", "last year pressed on the palace")
        if charm:
            rows.append((1, ", ".join(sum(charm, [])) + " carries 桃花·紅艶 — the pull is in the chart"))
        natal = branch_relations((chart["pillars"].get("day") or {}).get("branch", ""),
                                 (chart["pillars"].get("month") or {}).get("branch", ""))
        if _relation_lean(natal) == "presses":
            rows.append((-1, "the bed branch and the month branch already meet as "
                             f"{_brief(natal[0])} — the palace asks distance"))
        if star:
            year_god_row((star,), ("상관",) if star == "관성" else ("비견", "겁재"),
                         "the year brings the person", "the year pushes the bond aside")
            if decade and decade["ten_god"]["korean"] == star:
                rows.append((1, f"the decade {decade['hanja']} is {star} — the spouse star's own "
                                "decade"))

    elif name == "career":
        if horse:
            rows.append((1, f"驛馬 on the {', '.join(sum(horse, []))} pillar — work that changes "
                            "its address"))
        year_god_row(("정관", "편관", "정인", "편인"), ("상관", "비견", "겁재"),
                     "the year gives the role a shape", "the year pulls against the role")
        meeting_rows(("month", "day"), "the office door opens", "the post is unsettled")
        officer = groups.get("관성", 0)
        if officer == 0 and groups.get("식상", 0) == 0:
            rows.append((-1, "no 관성 and no 식상 in the four pillars — no office and no craft"))
        elif made["bias"] == "weak" and officer >= 3:
            rows.append((-1, f"신약 with 관성 {officer} — a role heavier than the body carrying it"))

    return rows


def _verdict_rows(chart: dict[str, Any], name: str, year: int) -> list[tuple[int, str]]:
    """The pans and the weather for one subject: (points, reason) in a fixed order.

    The first row is the margin between the two pans — the counts a Korean reader
    names first — and the rows after it are the year, the decade and the stars that
    move the scale a step. Nothing here reads the question, which is why two
    wordings of one question cannot come out two ways.

    The pans count one step, not their difference (2026-12-18). A raw margin of
    six letters against three settled every verdict before the 운 was read at all
    and made the engine say "yes" to four questions out of five; the natal chart is
    the disposition a person starts from, and the decade and the year are what
    decide the run. One step from the chart, one from the decade, one from the
    year's own god and from the meeting it makes: the verdict is the sum, and a
    chart whose stars are thin can still be carried by the decade it stands in.
    """
    groups = god_counts(chart)["by_group"]
    gender = ((chart.get("input") or {}).get("gender") or "").strip()
    if name == "love":
        support, against, _ = _love_pans(groups, gender)
    else:
        support, against = VERDICT_PANS[name]
    margin, line = _pan_margin(groups, support, against)
    rows = [((margin > 0) - (margin < 0), "the pans — " + line)]
    rows.extend(_verdict_situations(chart, name, year, gender, support, against))
    return rows


# ---------------------------------------------------------------------------
# 질문의 시점 · the year a question is read on
# ---------------------------------------------------------------------------
# The owner's note (2026-12-18): "기가막히게 맞추도록 고처" — and the sharpest defect
# under it: every verdict was settled on ``VERDICT_YEAR`` (2027 丁未) because that is
# the year the report sells, so "올해 신춘문예에 당선될까?", asked in December 2026, was
# weighed on next year's pillar — its 丁 재성 pressing 인성 and its 未 punishing the
# month branch — and came back uphill for a year that had already carried the person.
# A verdict is only as good as the year it is read on, so the year is resolved from
# the words of the question before anything is counted: this year (2026 丙午), next
# year (2027 丁未), or the year they typed. A question that names no time is read on
# the house year, which is what the report and the month windows are written for.
_YEAR_NOW = ("올해", "금년", "올 한 해", "이번 해", "올해는", "요즘", "지금", "현재", "당장",
             "이번 달", "이달", "this year", "this month", "right now", "now", "currently",
             "at the moment", "these days")
_YEAR_NEXT = ("내년", "명년", "다음 해", "next year", "the coming year", "year ahead",
              "the year ahead")
_YEAR_AFTER_NEXT = ("내후년",)
_YEAR_PREV = ("작년", "지난해", "last year")
_YEAR_PREV2 = ("재작년",)
# "다음 달" sits on the side of Ipchun: in January the next month is February, which
# holds the new year pillar from 4 February, so it is next year's weather; in any
# other month it is this year's.
_YEAR_NEXT_MONTH = ("다음 달", "next month")


ASKED_VERDICT_AHEAD = 30      # a question reaches at most thirty years ahead
ASKED_VERDICT_YEARS = 120     # and back to birth, never before it


def _verdict_year_window(today: date, birth_year: Optional[int] = None) -> tuple[int, int]:
    """The years a question may be read on: from birth to thirty years ahead.

    The old window was the year just closed and the two open (2025–2028), so a
    legitimate "2020년에는 왜 힘들었을까" or "2030년 재물운은" was not seen as a
    year at all and every one fell onto the house year (2026-12-18: "올해와 내년만이
    아니자나"). A year before the person was born is not a year of their life, so
    that is the floor; thirty years ahead (capped at the 120th year of life) is
    the ceiling.
    """
    low = max(birth_year if birth_year is not None else 1900, 1900)
    high = min(today.year + ASKED_VERDICT_AHEAD, 2099)
    if birth_year is not None:
        high = min(high, birth_year + ASKED_VERDICT_YEARS)
    return low, high


def _time_candidates(text: str, today: date) -> list[tuple[int, int]]:
    """(position in the question, year) for every year or time word it carries."""
    found: list[tuple[int, int]] = []
    for match in _FOUR_DIGIT_YEAR.finditer(text):
        if text[match.end():match.end() + 1] == "s":      # "1990s" is a decade
            continue
        if text[match.end():].startswith(_YEAR_UNIT_AFTER):   # "2000만원" is not a year
            continue
        found.append((match.start(), int(match.group(1))))
    relatives = _relative_year_matches(text, today)
    found.extend((start, year) for start, _, year in relatives)
    spans = [(start, end) for start, end, _ in relatives]

    def inside_relative(position: int) -> bool:
        # "from now" carries the word "now"; it belongs to the counted phrase, not
        # a second time word that would swallow the year ("3 years from now" → 2029).
        return any(start <= position < end for start, end in spans)

    offsets = ((_YEAR_AFTER_NEXT, 2), (_YEAR_NEXT, 1), (_YEAR_PREV, -1), (_YEAR_PREV2, -2),
               (_YEAR_NOW, 0))
    for words, offset in offsets:
        for word in words:
            if any("가" <= char <= "힣" for char in word):
                start = text.find(word)
                while start >= 0:
                    if not inside_relative(start):
                        found.append((start, today.year + offset))
                    start = text.find(word, start + 1)
            else:
                pattern = r"(?<![a-z])" + re.escape(word) + r"(?![a-z])"
                for match in re.finditer(pattern, text):
                    if not inside_relative(match.start()):
                        found.append((match.start(), today.year + offset))
    next_month = 1 if today.month == 1 else 0
    for word in _YEAR_NEXT_MONTH:
        start = text.find(word)
        if start >= 0:
            found.append((start, today.year + next_month))
    return sorted(found)


def asked_year(question: str = "", *, default: int = VERDICT_YEAR,
               today: Optional[date] = None,
               chart: Optional[dict[str, Any]] = None) -> int:
    """The year this question is read on — the year its words name, or the house year.

    Any year of the person's life is read literally now: a past year ("2020년에는 왜
    힘들었을까"), a far year ("2030년 재물운은") and a counted one ("3년 뒤에 돈운은?"
    → 2029, "2년 전에는?" → 2024). With a chart the window starts at birth, so a
    number before the person was born never becomes their year; without one the
    floor is 1900. When several time words appear, the last one is the year the
    question turns on ("1999년은 힘들었고 올해는 어때?" → this year). No time word
    at all falls back to ``default``, the house year.
    """
    text = " ".join((question or "").lower().split())
    if not text:
        return default
    day = today or datetime.now(KST).date()
    birth = date.fromisoformat(chart["solar_date"]).year if chart else None
    low, high = _verdict_year_window(day, birth)
    named = [(pos, year) for pos, year in _time_candidates(text, day)
             if low <= year <= high]
    if not named:
        return default
    return named[-1][1]


# Words that ask the reader to pick a year rather than naming one.
WHEN_SEARCH_WORDS = (
    "언제", "몇 년", "몇년", "몇 해", "몇해", "몇 년도", "몇년도", "어느 해", "어느해",
    "무슨 해", "무슨해", "어떤 해", "어떤해", "어느 시기", "어느시기", "어느 때", "어느때",
    "when", "which year", "what year", "how soon",
)
WHEN_PAST_WORDS = (
    "힘들었", "힘들었던", "어땠", "그랬", "지났", "보냈", "태어났", "아팠",
    "was ", "were ", "did ", "happened", "past",
)


def asks_which_year(question: str = "", today: Optional[date] = None) -> bool:
    """Whether the question asks *which* year ("언제쯤 이직 운이 좋을까?") and names none.

    A question that names its year — "2028년에 운이 어떨까", "3년 뒤에 돈운은?" — is
    read on that year by ``asked_year``. A question that names none and asks when is
    a search across the years ahead, answered from ``timing_outlook_context`` rather
    than a single fixed year. Past probes ("언제 제일 힘들었어?") are not a search
    ahead and keep their own turning-point block.
    """
    text = " ".join((question or "").lower().split())
    if not text or not _word_hit(WHEN_SEARCH_WORDS, text):
        return False
    if "년생" in text:                                       # "몇 년생이야?" is a birth year
        return False
    if _word_hit(TURNING_WORDS, text) or _word_hit(WHEN_PAST_WORDS, text):
        return False
    day = today or datetime.now(KST).date()
    return not _time_candidates(text, day)


# The one line that fixes the year for the reader, so an answer cannot slide back to
# next year because the block below it is written for next year.
VERDICT_YEAR_RULE = (
    "- The year is fixed with the direction: answer about {year} {hanja}, the year "
    "the question names. Never slide the verdict to another year, and never answer a "
    "question about {year} with next year's pillar."
)


def topic_verdict(chart: dict[str, Any], topic: str, year: Optional[int] = None) -> dict[str, Any]:
    """The direction this chart leans on one subject, counted once and fixed.

    ``topic`` is either the verdict's own name (``exam`` · ``money`` · ``love`` ·
    ``career`` · ``achievement``) or the topic-focus name it is read from (``study`` ·
    ``wealth`` · ``love`` · ``career`` · ``achievement``). ``year`` is the year the
    question is read on (``asked_year``); with none given, the house year. The score
    is the sum of the pans in ``_verdict_rows``; nothing here looks at the words of
    the question, which is the whole point: two ways of asking one thing cannot
    return two answers. A subject this engine does not pass a verdict on (health,
    the self, the family) returns ``{}``.
    """
    name = topic if topic in VERDICT_LABELS else VERDICT_TOPICS.get(topic or "", "")
    if not name:
        return {}
    rows = _verdict_rows(chart, name, year if year is not None else VERDICT_YEAR)
    year = year if year is not None else VERDICT_YEAR
    score = sum(points for points, _ in rows)
    if score >= VERDICT_CUT:
        verdict = VERDICT_LEANS
    elif score <= -VERDICT_CUT:
        verdict = VERDICT_UPHILL
    else:
        verdict = VERDICT_CLOSE
    moved = [(abs(points), points, reason) for points, reason in rows if points]
    # The reasons that explain the direction come first: for a leaning verdict the
    # marks on its own side, for a contest the heaviest marks from both sides — the
    # model has to be able to say what the margin is made of.
    leaning = 1 if verdict == VERDICT_LEANS else -1 if verdict == VERDICT_UPHILL else 0
    moved.sort(key=lambda row: (0 if leaning and row[1] * leaning > 0 else 1, -row[0]))
    reasons = "; ".join(reason for _, _, reason in moved[:3])
    return {"topic": name, "label": VERDICT_LABELS[name], "score": score,
            "verdict": verdict, "reasons": reasons or "the marks are level",
            "year": year, "hanja": "".join(_year_pillar_letters(year)[:2]),
            "rows": rows}


# ---------------------------------------------------------------------------
# 시기 탐색 · which year, when the question names no year
# ---------------------------------------------------------------------------
# The owner's note (2026-12-18): "올해와 내년만이 아니자나". A question that names
# its year is read on that year by ``asked_year``; a question that names none and
# asks when — "언제쯤 이직 운이 가장 좋을까?", "몇 년도에 결혼운이 좋아?" — used to
# fall on the house year (2027) and answer the wrong question. The years ahead are
# laid out here instead: this year and the four after it, each with the decade it
# stands in, its stem god, the branches it meets and the subject's own direction.
OUTLOOK_YEARS = 5      # this year and the four after it


def _outlook_years(today: Optional[date] = None, count: int = OUTLOOK_YEARS) -> list[int]:
    day = today or datetime.now(KST).date()
    return list(range(day.year, day.year + max(1, count)))


def _year_lean(chart: dict[str, Any], year: int, favour: set[str]) -> int:
    """How one year stands against the chart's 용신·희신 and its Day branch."""
    reading = _year_reading(chart, year)
    score = sum(1 for element in {reading["stem_element"], reading["branch_element"]}
                if element in favour)
    for key in ("day", "month"):
        lean = _relation_lean(reading["meets"].get(key) or [])
        if lean == "opens":
            score += 1
        elif lean == "presses":
            score -= 1
    band = _decade_at(chart, year)
    if band and (band.get("stem_element") in favour or band.get("branch_element") in favour):
        score += 1
    return score


def timing_outlook(chart: dict[str, Any], question: str = "", topic: Optional[str] = None,
                   today: Optional[date] = None, count: int = OUTLOOK_YEARS) -> dict[str, Any]:
    """The years ahead calculated for a "which year?" question.

    Each year carries its pillar, the god its stem is to the Day Master, the branches
    of the chart it meets (Day and Month first, the closest to the self), the decade
    it stands in (:func:`_decade_at` — the cycle can turn inside these five years),
    the 용신·희신 it supplies and, for a subject this engine passes verdicts on, the
    same deterministic score and direction a single-year question gets.
    """
    years = _outlook_years(today, count)
    asked = [topic] if topic else question_topics(question, limit=2)
    names = [VERDICT_TOPICS.get(item, "") for item in asked]
    names = [name for name in dict.fromkeys(names) if name]
    balance = yongsin(chart)
    favour = {balance["primary"], balance["secondary"]}
    if balance.get("climate"):
        favour.add(balance["climate"])
    entries: list[dict[str, Any]] = []
    for year in years:
        reading = _year_reading(chart, year)
        band = _decade_at(chart, year)
        meets = []
        for key in ("day", "month"):
            rel = reading["meets"].get(key) or []
            if rel:
                meets.append(f"{key} " + ", ".join(_brief(item) for item in rel))
        supplies = sorted({element for element in (reading["stem_element"], reading["branch_element"])
                           if element in favour})
        verdicts = {}
        for name in names:
            verdict = topic_verdict(chart, name, year)
            if verdict:
                verdicts[name] = verdict
        entries.append({
            "year": year, "hanja": reading["hanja"], "stem": reading["stem"],
            "god": reading["god"], "meets": meets, "decade": band,
            "supplies": supplies, "favour": _year_lean(chart, year, favour),
            "verdicts": verdicts,
        })
    subjects: list[dict[str, Any]] = []
    for name in names:
        scored = [(entry["verdicts"][name]["score"], entry) for entry in entries
                  if name in entry["verdicts"]]
        if not scored:
            continue
        top = max(score for score, _ in scored)
        low = min(score for score, _ in scored)
        subjects.append({
            "name": name, "label": VERDICT_LABELS[name],
            "best_score": top, "best": [entry for score, entry in scored if score == top],
            "worst_score": low,
            "worst": [entry for score, entry in scored if score == low],
        })
    top_favour = max(entry["favour"] for entry in entries)
    return {"years": years, "entries": entries, "subjects": subjects,
            "favour": sorted(favour), "favour_best": top_favour,
            "favour_years": [entry["year"] for entry in entries if entry["favour"] == top_favour]}


def timing_outlook_context(chart: dict[str, Any], question: str = "", topic: Optional[str] = None,
                           today: Optional[date] = None) -> str:
    """The years-ahead block for a question that asks which year, as prompt text."""
    outlook = timing_outlook(chart, question, topic=topic, today=today)
    entries = outlook["entries"]
    if not entries:
        return ""
    show_verdicts = bool(outlook["subjects"])
    bands = [entry["decade"] for entry in entries]
    first_band = bands[0]
    if first_band and all(band is not None and band["hanja"] == first_band["hanja"] for band in bands):
        decade_head = (f"decade {first_band['hanja']} {first_band['ten_god']['korean']} "
                       f"({first_band['from_year']}–{first_band['to_year']})")
    elif not any(bands):
        decade_head = "no 대운 cycle has turned yet"
    else:
        decade_head = "the decade turns inside these years"
    balance = yongsin(chart)
    favour_text = (f"{balance['primary']} first, {balance['secondary']} beside it"
                   + (f", {balance['climate']} warms it" if balance.get("climate") else ""))
    lines: list[str] = []
    for entry in entries:
        bits = [f"{entry['year']} {entry['hanja']}: {entry['stem']} {entry['god']}"]
        bits.append("meets " + "; ".join(entry["meets"]) if entry["meets"] else "no day/month meeting")
        if entry["supplies"]:
            bits.append("supplies " + ", ".join(entry["supplies"]))
        band = entry["decade"]
        if band is None:
            bits.append("no decade yet")
        elif band["from_year"] == entry["year"]:
            bits.append(f"decade turns to {band['hanja']} {band['ten_god']['korean']}")
        for name, verdict in entry["verdicts"].items():
            bits.append(f"{VERDICT_LABELS[name]} {verdict['verdict']} ({verdict['score']:+d})")
        if not show_verdicts:
            bits.append(f"lean {entry['favour']:+d}")
        lines.append("  - " + " · ".join(bits))
    summaries: list[str] = []
    for subject in outlook["subjects"]:
        best = " / ".join(f"{entry['year']} {entry['hanja']}" for entry in subject["best"])
        best_verdict = subject["best"][0]["verdicts"][subject["name"]]["verdict"]
        worst = subject["worst"][0]
        summaries.append(f"Best for {subject['label']}: {best} = {best_verdict} ({subject['best_score']:+d}); "
                         f"hardest {worst['year']} {worst['hanja']} ({subject['worst_score']:+d}).")
    if not summaries:
        fav_years = ", ".join(str(year) for year in outlook["favour_years"])
        summaries.append(f"Strongest lean (용신·희신 supply, branch meetings): {fav_years} "
                         f"({outlook['favour_best']:+d}).")
    head = (f"## THE YEARS AHEAD — THE QUESTION ASKS WHEN (calculated — treat as fact)\n"
            f"No year named: read {entries[0]['year']}–{entries[-1]['year']}. {decade_head}. "
            f"용신·희신: {favour_text}\n" + "\n".join(lines))
    rule = ("Answer with the best year first — its hanja, its score, one reason — then the runner-up; "
            "name no year outside this list and never settle on 2027 by habit.")
    return head + "\n" + "\n".join(summaries) + "\n" + rule


def timing_best_year(chart: dict[str, Any], question: str = "", topic: Optional[str] = None,
                     today: Optional[date] = None) -> Optional[int]:
    """The single year the years-ahead outlook leans to most, for the month blocks."""
    outlook = timing_outlook(chart, question, topic=topic, today=today)
    if outlook["subjects"]:
        return outlook["subjects"][0]["best"][0]["year"]
    return outlook["favour_years"][0] if outlook["favour_years"] else None


def verdict_anchor(chart: dict[str, Any], question: str = "", topic: Optional[str] = None,
                   year: Optional[int] = None) -> str:
    """The block that fixes an answer's direction before the reader writes it.

    A question about an exam, money, love, a career or a contest carries one line per
    subject — ``EXAM = Uphill (score -3, core reasons …)`` — the year it was read on,
    and the rule for saying it. ``year`` is the year the question asks about
    (``asked_year``); with none given it is resolved from the question, so "올해" is
    weighed on this year's pillar and "내년" on next year's. A question that asks
    *which* year without naming one (``asks_which_year``) gets the years ahead
    instead — the best year of the five, by the same score — so a "언제쯤" question
    is never answered with 2027 by habit. Empty for a question with no such subject,
    and empty for a two-person reading, where the pair's note already forbids a
    verdict on the bond: a compat answer reads two charts and takes no side, so no
    anchor may overrule it.
    """
    if asks_which_year(question):
        outlook = timing_outlook(chart, question, topic=topic)
        if not outlook["subjects"]:
            return ""
        anchors: list[str] = []
        guides: list[str] = []
        for subject in outlook["subjects"]:
            name, label = subject["name"], subject["label"]
            best = subject["best"][0]["verdicts"][name]
            best_years = " / ".join(f"{entry['year']} {entry['hanja']}" for entry in subject["best"])
            year_scores = ", ".join(
                f"{entry['year']} {entry['verdicts'][name]['verdict']} "
                f"({entry['verdicts'][name]['score']:+d})" for entry in outlook["entries"])
            anchors.append(
                f"DETERMINISTIC VERDICT ANCHOR: {label} — the question asks WHEN: best {best_years} = "
                f"{best['verdict']} (score {best['score']:+d}, core reasons: {best['reasons']}); "
                f"{outlook['years'][0]}–{outlook['years'][-1]}: {year_scores}")
            guide = (f"- {label} = {VERDICT_SUBJECT[name]}. {VERDICT_GUIDE[best['verdict']]}")
            if guide not in guides:
                guides.append(guide)
        return ("## DETERMINISTIC VERDICT ANCHOR (calculated once, before the answer is written)\n"
                + "\n".join(anchors + guides
                            + ["- The question asks which year, so no single year is fixed: answer with the "
                               "best year first, then the runner-up or the hardest year, and never settle "
                               "on 2027 by habit."])
                + "\n- The wording never changes it: \"could I fail?\" and \"떨어질까?\" are this "
                  "same direction, in their words.")
    if year is None:
        year = asked_year(question, chart=chart)
    if topic:
        asked = [topic]
    else:
        asked = question_topics(question, limit=2)
    names = [VERDICT_TOPICS.get(item, "") for item in asked]
    names = [name for name in dict.fromkeys(names) if name]
    anchors = []
    guides = []
    for name in names:
        verdict = topic_verdict(chart, name, year)
        if not verdict:
            continue
        anchors.append(f"DETERMINISTIC VERDICT ANCHOR: {verdict['label']} = {verdict['verdict']} "
                       f"(score {verdict['score']:+d}, core reasons: {verdict['reasons']}) "
                       f"— read on {verdict['year']} {verdict['hanja']}")
        guide = (f"- {verdict['label']} = {VERDICT_SUBJECT[name]}. "
                 f"{VERDICT_GUIDE[verdict['verdict']]}")
        if guide not in guides:
            guides.append(guide)
    if not anchors:
        return ""
    hanja = "".join(_year_pillar_letters(year)[:2])
    return ("## DETERMINISTIC VERDICT ANCHOR (calculated once, before the answer is written)\n"
            + "\n".join(anchors + guides
                        + [VERDICT_YEAR_RULE.format(year=year, hanja=hanja)])
            + "\n- The wording never changes it: \"could I fail?\" and \"떨어질까?\" are this "
              "same direction, in their words.")


def topic_focus(chart: dict[str, Any], question: str = "", topic: Optional[str] = None,
                partner_chart: Optional[dict[str, Any]] = None,
                year: Optional[int] = None) -> str:
    """The marks this question needs, calculated, for the reader to answer from.

    ``question`` is what the seeker typed or said; the topic is taken from it
    unless one is handed in. Nothing here predicts: every line is a count, a
    relation or a date the engine already computed, so an answer can start on
    the right letters and the model has nothing left to invent.

    ``year`` is the year the question is read on: resolved from its words when none
    is given, so a question about this year is answered from this year's pillar and
    its months. A question that names no year and asks which year is answered from
    the years ahead (``timing_outlook``): its month marks use the best year of the
    five, and its anchor reads all five.

    A question about an exam, money, love, a career or a contest opens with the
    verdict anchor (``verdict_anchor``): the direction of that subject, counted from
    this chart, its decade and its years, so the marks below are read toward one
    answer instead of being weighed fresh at every wording of the question.
    """
    if year is None:
        year = asked_year(question, chart=chart)
    block_year = year
    if partner_chart is None and asks_which_year(question):
        best_year = timing_best_year(chart, question, topic=topic)
        if best_year is not None:
            block_year = best_year
    topics = [topic] if topic else question_topics(question)
    if not topics:
        topics = ["general"]
    blocks: list[str] = []
    for name in topics:
        builder = _TOPIC_BUILDERS.get(name)
        if builder is None:
            continue
        lines = builder(chart, block_year)
        if partner_chart is not None and name == "love":
            spouse = pair_spouse_stars(chart, partner_chart)
            if spouse["partner_as_spouse_star"]:
                lines.append(spouse["line"])
        blocks.append(f"### {TOPIC_TITLES[name]}\n" + "\n".join("- " + line for line in lines))
    if not blocks:
        # No subject in the question: the three marks every reading stands on.
        counts = god_counts(chart)
        day = chart["pillars"].get("day") or {}
        dec = decisive_month(chart, block_year)
        lines = [f"Day master {chart['day_master']['hanja']} and spouse palace "
                 f"{day.get('branch', 'unknown')}: " + _god_summary(counts, "관성", 1)
                 + " / " + _god_summary(counts, "재성", 1),
                 f"Thin element {chart['weakest_element']}, heaviest {chart['dominant_element']}",
                 (f"The one decisive month of {block_year} (the same month as the free card; use it "
                  f"for a turning-point question): {dec['hanja']} ({dec['animal']}) month, "
                  f"{block_year} {dec['starts']}→{dec['ends']}" if dec
                  else "No month of the year meets the Day branch directly"),
                 _hidden_gods_line(chart, ("day",))]
        blocks.append("### " + TOPIC_TITLES["general"] + "\n"
                      + "\n".join("- " + line for line in lines))
    focus = ("## TOPIC FOCUS, CALCULATED FOR THIS QUESTION (treat as fact)\n"
             + "\n\n".join(blocks)
             + "\nAnswer from these marks first: name one or two of them, in the seeker's words, "
               "and never list the block.")
    # The direction the answer must take, decided before the model writes a word:
    # the same chart and the same subject return the same line however the question
    # was worded (see ``verdict_anchor``). A two-person reading passes no anchor —
    # its own note forbids a verdict on the bond.
    anchor = "" if partner_chart is not None else verdict_anchor(chart, question, topic=topic,
                                                                 year=year)
    return f"{anchor}\n\n{focus}" if anchor else focus


def _spouse_star_element(chart: dict[str, Any]) -> tuple[str, str]:
    """The element this person's spouse star is, by the classical gender rule."""
    gender = ((chart.get("input") or {}).get("gender") or "").strip()
    dm = chart["day_master"]["element"]
    if gender == "female":
        return CONTROLLED_BY[dm], "관성"
    if gender == "male":
        return CONTROLS[dm], "재성"
    return "", ""


def pair_spouse_stars(chart_a: dict[str, Any], chart_b: dict[str, Any]) -> dict[str, Any]:
    """Whether each person's chart carries the other as their own spouse star.

    재성 is a man's wife star and 관성 a woman's husband star, so a partner whose
    day master *is* that element is, in the old reading, the person the chart was
    asking for. It is one more calculated mark for a pair reading, never a verdict.
    """
    element_a, name_a = _spouse_star_element(chart_a)
    element_b, name_b = _spouse_star_element(chart_b)
    dm_a = chart_a["day_master"]
    dm_b = chart_b["day_master"]
    a_takes_b = bool(element_a) and dm_b["element"] == element_a
    b_takes_a = bool(element_b) and dm_a["element"] == element_b
    bits = []
    if a_takes_b:
        bits.append(f"your {dm_b['hanja']} {dm_b['element']} is your own {name_a} — "
                    "the spouse star standing in their day master")
    if b_takes_a:
        bits.append(f"your {dm_a['hanja']} {dm_a['element']} is their {name_b} — "
                    "the same mark read from the other side")
    if not bits:
        bits.append("neither day master is the other's spouse star (재성·관성), so the bond is "
                    "read from the spouse palaces and the element exchange, not from this mark")
    return {
        "a_element": element_a, "b_element": element_b,
        "partner_as_spouse_star": a_takes_b or b_takes_a,
        "line": "Spouse star across the pair: " + "; ".join(bits),
    }


# ---------------------------------------------------------------------------
# 두 사람의 궁합 · 2-person compatibility
# ---------------------------------------------------------------------------
# Two charts read against each other, by the ordinary rules Korean readers pair
# people with: the Day Masters' stems (合 · 生 · 剋 · 比), the Day branches — the
# spouse palace (배우자궁) — meeting as 六合 · 三合 · 方合 · 沖 · 刑 · 破 · 害, the
# element one person carries and the other is thin in, the 용신 each chart asks for,
# and the 2027 months that treat both people the same way at once. Everything is
# calculated from the two charts already drawn; nothing is guessed about anyone.

# 방합: the seasonal combinations, which a single chart rarely completes and two
# charts can easily meet across.
DIRECTIONAL = (("寅", "卯", "辰", "Wood"), ("巳", "午", "未", "Fire"),
               ("申", "酉", "戌", "Metal"), ("亥", "子", "丑", "Water"))

STEM_KIND_WEIGHT = {"combine": 20, "a_generates_b": 12, "b_generates_a": 12,
                    "same": 5, "a_controls_b": -6, "b_controls_a": -6, "clash": -8}
BRANCH_KIND_WEIGHT = {"six-combination": 24, "trine": 18, "directional": 12,
                      "same": 3, "harm": -8, "punishment": -10, "clash": -16,
                      "neutral": 0}


def _stem_korean(stem: str) -> str:
    return STEMS_KO[STEMS.index(stem)] if stem in STEMS else stem


def _branch_korean(branch: str) -> str:
    return BRANCHES_KO[BRANCHES.index(branch)] if branch in BRANCHES else branch


def _bare_article(text: str) -> str:
    """'a cut jewel' → 'cut jewel', so it can follow 'your' or 'their'."""
    for article in ("a ", "an ", "the "):
        if text.startswith(article):
            return text[len(article):]
    return text


def day_master_pair(day_a: str, day_b: str) -> dict[str, Any]:
    """How two Day Master stems meet: 天干合, one generating the other, 剋, or 比.

    The pair is read in both directions as well as together: the ten-god each day
    master is to the other is the classical way to say what one person *is* to the
    other (재성·관성 are the spouse stars), so both names are carried.
    """
    element_a, element_b = STEM_ELEMENT[day_a], STEM_ELEMENT[day_b]
    same_polarity = STEM_YINYANG[day_a] == STEM_YINYANG[day_b]
    to_b = ten_god(day_a, day_b)
    to_a = ten_god(day_b, day_a)
    hanja = f"{day_a}{day_b}"
    if STEM_COMBINE.get(day_a) == day_b:
        made = STEM_COMBINE_ELEMENT.get(day_a, "")
        kind = "combine"
        english = f"stem combination (天干合 {hanja}) into {made}"
        korean = f"{_stem_korean(day_a)}{_stem_korean(day_b)}합(合)"
        line = (f"Your day master {day_a} and their {day_b} combine (天干合 {hanja}) into {made}: "
                "the two of you lock together on contact, the way a key meets its own lock.")
        if STEM_CLASH.get(day_a) == day_b:
            line = line
    elif STEM_CLASH.get(day_a) == day_b:
        kind = "clash"
        english = f"stem clash (天干沖 {hanja})"
        korean = f"{_stem_korean(day_a)}{_stem_korean(day_b)}충(沖)"
        line = (f"Your day master {day_a} and their {day_b} clash (天干沖 {hanja}): strong pull, "
                "quick friction — the pair that argues and then cannot stay away.")
    elif element_a == element_b:
        kind = "same"
        korean = "비견" if same_polarity else "겁재"
        english = f"the same element ({element_a})"
        line = (f"Both day masters are {element_a} — {day_a} and {day_b} read each other like a "
                "mirror: instant understanding, and the same blind spot twice.")
    elif GENERATES[element_a] == element_b:
        kind = "a_generates_b"
        english = f"yours generates theirs ({element_a} → {element_b})"
        korean = "상생(相生)"
        line = (f"Your {element_a} day master feeds their {element_b} one: you pour into them "
                "without being asked, and they grow in your weather.")
    elif GENERATES[element_b] == element_a:
        kind = "b_generates_a"
        english = f"theirs generates yours ({element_b} → {element_a})"
        korean = "상생(相生)"
        line = (f"Their {element_b} day master feeds your {element_a} one: they steady you, and "
                "being near them quietly refills what your chart spends.")
    elif CONTROLS[element_a] == element_b:
        kind = "a_controls_b"
        english = f"yours controls theirs ({element_a} → {element_b})"
        korean = "상극(相剋)"
        line = (f"Your {element_a} day master presses on their {element_b} one: you set the shape "
                "of things, and they feel the weight of your standards.")
    else:
        kind = "b_controls_a"
        english = f"theirs controls yours ({element_b} → {element_a})"
        korean = "상극(相剋)"
        line = (f"Their {element_b} day master presses on your {element_a} one: they set the pace, "
                "and you do the adjusting.")
    return {
        "a": day_a, "b": day_b, "hanja": hanja, "kind": kind,
        "english": english, "korean": korean,
        "to_b": {"english": to_b[0], "korean": to_b[1]},
        "to_a": {"english": to_a[0], "korean": to_a[1]},
        "weight": STEM_KIND_WEIGHT.get(kind, 0),
        "line": line,
    }


def day_branch_pair(branch_a: str, branch_b: str) -> dict[str, Any]:
    """How the two Day branches — the spouse palaces — meet.

    The strongest meeting wins as ``kind``; every meeting found is kept in
    ``relations`` so the reader can name the second one when it matters.
    """
    relations = branch_relations(branch_a, branch_b)
    joined = " ".join(relations)
    kind, weight = "neutral", 0
    if branch_a == branch_b:
        kind, weight = "same", BRANCH_KIND_WEIGHT["same"]
    if "six-combination" in joined and BRANCH_KIND_WEIGHT["six-combination"] > weight:
        kind, weight = "six-combination", BRANCH_KIND_WEIGHT["six-combination"]
    if "trine affinity" in joined and BRANCH_KIND_WEIGHT["trine"] > weight:
        kind, weight = "trine", BRANCH_KIND_WEIGHT["trine"]
    for first, second, third, element in DIRECTIONAL:
        members = (first, second, third)
        if branch_a in members and branch_b in members and branch_a != branch_b:
            if BRANCH_KIND_WEIGHT["directional"] > weight:
                kind, weight = "directional", BRANCH_KIND_WEIGHT["directional"]
            if f"{element} directional combination" not in " ".join(relations):
                missing = [m for m in members if m not in (branch_a, branch_b)][0]
                relations.append(f"{element} directional combination (方合 {element}局) — "
                                 f"complete only with {missing}")
            break
    # A clash or punishment outranks a small harmony only in severity, never
    # hides it: the hardest relation is what a reader names first.
    for needle, name in (("clash", "clash"), ("punishment", "punishment"), ("harm", "harm")):
        if needle in joined and BRANCH_KIND_WEIGHT[name] < weight:
            kind, weight = name, BRANCH_KIND_WEIGHT[name]
    english = {
        "six-combination": "six-combination (六合) — the spouse palaces click",
        "trine": "trine affinity (三合) — the spouse palaces belong to one family of elements",
        "directional": "directional combination (方合) — the spouse palaces share a season",
        "same": "the same Day branch (伏吟) — the spouse palaces are one note struck twice",
        "clash": "clash (沖) — the spouse palaces pull in opposite directions",
        "punishment": "punishment (刑) — the spouse palaces repeat one knot",
        "harm": "harm (害) — the spouse palaces rub, quietly and constantly",
        "neutral": "no combination, clash, harm or punishment between the Day branches",
    }[kind]
    line = {
        "six-combination": (f"Your Day branches {branch_a} and {branch_b} form a six-combination "
                            "(六合): the bond Korean readers call a natural marriage tie — "
                            "two people who settle into each other without negotiating."),
        "trine": (f"Your Day branches {branch_a} and {branch_b} sit in the same trine (三合): "
                  "you move in the same direction and keep the same rhythm, almost by accident."),
        "directional": (f"Your Day branches {branch_a} and {branch_b} share a directional "
                        "combination (方合): you come from the same season of temperament."),
        "same": (f"Both Day branches are {branch_a}: one note struck twice — deep recognition, "
                 "and the same argument returning in the same words."),
        "clash": (f"Your Day branches {branch_a} and {branch_b} clash (沖): the bond that pulls "
                  "hard and bounces hard — magnetic, and never quiet for long."),
        "punishment": (f"Your Day branches {branch_a} and {branch_b} punish (刑): the same knot "
                       "tied twice — a pattern the two of you keep repeating until it is named."),
        "harm": (f"Your Day branches {branch_a} and {branch_b} harm (害): a small constant rubbing "
                 "— it does not break the bond, but it leaves the grain standing up."),
        "neutral": (f"Your Day branches {branch_a} and {branch_b} simply stand side by side: "
                    "nothing pulls and nothing cuts, so the bond is what the two of you build."),
    }[kind]
    return {
        "a": branch_a, "b": branch_b, "kind": kind, "weight": weight,
        "relations": relations,
        "english": english, "korean": {
            "six-combination": "육합(六合)", "trine": "삼합(三合)", "directional": "방합(方合)",
            "same": "복음(伏吟)", "clash": "충(沖)", "punishment": "형(刑)", "harm": "해(害)",
            "neutral": ""}[kind],
        "line": line,
    }


def _element_gifts(source: dict[str, Any], target: dict[str, Any]) -> dict[str, Any]:
    """What one chart carries that the other is thin in — the 용신 question, counted."""
    thin = set(target.get("missing_elements") or [])
    weakest = target.get("weakest_element")
    if weakest:
        thin.add(weakest)
    counts = source.get("elements") or {}
    gives = sorted(element for element in thin if counts.get(element, 0) > 0)
    balance = yongsin(target)
    wanted = {balance.get("primary"), balance.get("secondary")} - {None}
    feeds_yongsin = sorted(wanted & {element for element in gives})
    return {
        "gives": gives,
        "counts": {element: counts.get(element, 0) for element in gives},
        "yongsin": sorted(wanted),
        "feeds_yongsin": feeds_yongsin,
        "thin": sorted(thin),
    }


def _month_favour(month: dict[str, Any]) -> int:
    """Whether a 2027 month treats one chart kindly: openings up, friction down."""
    kinds = " ".join(month.get("day_relations") or [])
    score = 0
    if "six-combination" in kinds or "trine affinity" in kinds:
        score += 2
    if "clash" in kinds:
        score -= 2
    elif "punishment" in kinds or "harm" in kinds:
        score -= 1
    if month.get("supplies"):
        score += 1
    if month.get("heaps"):
        score -= 1
    return score


def _month_reading(month: dict[str, Any], score: int) -> str:
    kinds = ", ".join(_brief(item) for item in month.get("day_relations") or []) or "no meeting"
    bits = [f"{month['hanja']} ({month['starts']} → {month['ends']})"]
    bits.append(kinds)
    if month.get("supplies"):
        bits.append("supplies " + ", ".join(month["supplies"]))
    if month.get("heaps"):
        bits.append("heaps " + ", ".join(month["heaps"]))
    bits.append("opens" if score > 0 else ("asks for pacing" if score < 0 else "neutral"))
    return " · ".join(bits)


def compatible_months(chart_a: dict[str, Any], chart_b: dict[str, Any],
                      year: int = 2027) -> dict[str, Any]:
    """The 2027 months read for both charts at once.

    A month is kept as *good* when it opens a door for both people in the same
    month, *careful* when it presses on both, and *split* when it treats one kindly
    and the other hard — the month a couple has to talk about rather than avoid.
    """
    months_a = sewoon_months(year, chart_a)
    months_b = sewoon_months(year, chart_b)
    good: list[dict[str, Any]] = []
    careful: list[dict[str, Any]] = []
    split: list[dict[str, Any]] = []
    for month_a, month_b in zip(months_a, months_b):
        a_score, b_score = _month_favour(month_a), _month_favour(month_b)
        item = {
            "hanja": month_a["hanja"], "korean": month_a["korean"], "animal": month_a["animal"],
            "season": month_a["season"],
            "starts": month_a["starts"], "ends": month_a["ends"],
            "jeol": month_a["jeol"], "jeol_english": month_a["jeol_english"],
            "score_a": a_score, "score_b": b_score,
            "a": _month_reading(month_a, a_score), "b": _month_reading(month_b, b_score),
        }
        if a_score >= 1 and b_score >= 1:
            good.append(item)
        elif a_score <= -1 and b_score <= -1:
            careful.append(item)
        elif a_score * b_score < 0:
            split.append(item)
    best = max(good, key=lambda item: item["score_a"] + item["score_b"], default=None)
    hardest = min(careful, key=lambda item: item["score_a"] + item["score_b"], default=None)
    return {"year": year, "good": good, "careful": careful, "split": split,
            "best": best, "hardest": hardest}


def _harmony_band(score: int) -> tuple[str, str]:
    if score >= 78:
        return "strong", "the kind of bond that holds on a bad week"
    if score >= 64:
        return "warm", "a bond that gets warmer every time something is said out loud"
    if score >= 50:
        return "workable", "a bond that works once the two of you stop expecting the other to guess"
    if score >= 38:
        return "mixed", "a bond with real pull and real wear — the kind that stays interesting and costs something"
    return "demanding", "a bond that asks both of you to grow in the same direction"


# ---------------------------------------------------------------------------
# What the two of them actually do — the free line in a couple's own words
# ---------------------------------------------------------------------------
# Every relation below has already been calculated above it: which stems combine
# or clash by name, which element feeds or presses on which, which branch meeting
# the two spouse palaces carry, and what one chart supplies the other is thin in.
# The tables only decide how it is said. A line that translates 오행 correctly but
# says nothing about a Tuesday night is the textbook the reader already owns; a
# line they recognise on sight is what the free screen is for. The day master's
# picture is already named in the sentence before these words, so none of them
# repeats it.
#
# Keys: the two stems for a 天干合/沖 (direction-free, one entry per pair), and
# "element>element" for everything else, read from the seeker to the partner.
STEM_MOOD: dict[str, str] = {
    # 天干合 — the five pairs that lock together on contact.
    "甲己": "one grows upward while the other holds the ground, and you merge into one "
           "landscape faster than either of you expected.",
    "乙庚": "one finds the gap while the other holds the line, and the fit is immediate "
           "enough to feel decided for you rather than by you.",
    "丙辛": "one makes the other shine, and the pull is the kind you don’t talk your way out of.",
    "丁壬": "one gives direction while the other gives depth, and the quiet between you works "
           "like a language rather than a gap.",
    "戊癸": "one holds the shape while the other fills it, and the two of you become the kind of "
           "place other people settle into.",
    # 天干沖 — the four pairs that spark and bruise.
    "甲庚": "one pushes into the other’s space, the other cuts back, and neither of you can "
           "leave an argument unfinished.",
    "乙辛": "one slips past the rules, the other trims things back, and the tug-of-war is most "
           "of the relationship.",
    "丙壬": "it’s a charge rather than a comfort: one runs hot, the other cools, and the fight "
           "ends closer than it started.",
    "丁癸": "one of you is always slightly too much, the other slightly too little, and the flat "
           "option has never once felt as alive.",
    # The same element twice — a mirror in both directions.
    "Wood>Wood": "you’re made of the same stubbornness: you grow in the same direction, compete "
                 "for the same light, and call it supporting each other.",
    "Fire>Fire": "you both run hot, so nothing between you stays small: the fun is enormous, the "
                 "fight is too, and neither of you wants to be the one who cools first.",
    "Earth>Earth": "you both carry the house, and both of you hate drama — which is the comfort, "
                   "right up until the day you’re each carrying something alone.",
    "Metal>Metal": "you’re the same kind of exacting: you read each other on sight, and the flaw "
                   "you can’t forgive in them is the one you hide in yourself.",
    "Water>Water": "you understand each other without explaining, and you also vanish into your own "
                   "current at exactly the wrong moment.",
    # Yours feeds theirs — you are the one who pours.
    "Wood>Fire": "you keep them burning, they make your effort visible, and it’s easy to forget "
                 "who needs feeding.",
    "Fire>Earth": "you warm them and they give you somewhere to land, the world gets softer for "
                  "both of you, and they start believing they deserve the warmth.",
    "Earth>Metal": "you make them solid and useful, and they rarely notice how much of that is "
                   "your patience.",
    "Metal>Water": "you give their feelings a shape: they flow more easily around you, and then "
                   "get used to you doing the containing.",
    "Water>Wood": "you feed them without being asked, and they grow in your weather and call it "
                  "their own.",
    # Theirs feeds yours — they are the one who steadies.
    "Fire>Wood": "you get braver near them, and you start leaning before you’ve decided to.",
    "Earth>Fire": "they slow you down, and you stop burning through yourself to feel alive.",
    "Metal>Earth": "they say the hard thing for you, and you finally stop carrying it alone.",
    "Water>Metal": "your guard comes down near them, and you rest in a way you don’t allow yourself "
                   "otherwise.",
    "Wood>Water": "they give your restlessness somewhere to go, and you feel less like you’re "
                  "circling.",
    # Yours presses on theirs — you set the shape.
    "Wood>Earth": "you push them to change, and they feel your care as pressure.",
    "Fire>Metal": "you get them to soften, and they feel the heat long before they feel the "
                  "intention.",
    "Earth>Water": "you give them banks to run in, and they remember the dam better than the safety.",
    "Water>Fire": "you’re the check on their heat, and in a fight it lands as being told to calm "
                  "down.",
    "Metal>Wood": "you prune them: you make them better, and they feel cut, because you’re usually "
                  "right and rarely gentle.",
    # Theirs presses on yours — they set the pace.
    "Earth>Wood": "they take root in you, grow things out of your steadiness, and you end up living "
                  "around their plans.",
    "Metal>Fire": "they get your honesty out of you, and you don’t entirely like how easy that is "
                  "for them.",
    "Water>Earth": "you take their form, and you forget what you wanted before that.",
    "Wood>Metal": "they set the standard and you grow to fit it, and you call that being understood.",
    "Fire>Water": "they damp your certainty, and you start double-checking a mind you used to trust.",
}

_STEM_ORDER = "甲乙丙丁戊己庚辛壬癸"


# How the two spouse palaces behave once the two of you are under one roof. Named
# by their branches and their Korean term, then said as the thing that actually
# happens at home — the line the couple has felt and never put in words.
BRANCH_MOOD: dict[str, str] = {
    "six-combination": "Your Day branches {a} and {b} click (六合) — the natural marriage tie, the "
                       "kind that builds a routine without a single negotiation",
    "trine": "Your Day branches {a} and {b} share a trine (三合) — you settle into one rhythm "
             "without discussing it: same weekends, same worries, same instinct for when to go quiet",
    "directional": "Your Day branches {a} and {b} share a season (方合) — the same idea of what a "
                   "home should feel like, down to how the towels are folded",
    "same": "Both Day branches are {a} (伏吟) — in close quarters you run the same script in the "
            "same words, and you know each other’s lines better than your own",
    "clash": "Your Day branches {a} and {b} clash (沖) — up close it’s weather: one week you can’t "
             "keep your hands off each other, the next you sleep with a wall of pillows between you",
    "punishment": "Your Day branches {a} and {b} punish (刑) — close up you both land on the same "
                  "nerve: one goes quiet to keep the peace, the other hears the silence as a verdict",
    "harm": "Your Day branches {a} and {b} rub (害) — the tone, the timing, the way one of you says "
            "“fine”: never big enough to name, never small enough to drop",
    "neutral": "Nothing in the two charts decides the everyday: day to day, it is entirely what "
               "the two of you build",
}

# What a person carries for the other, in the element the other's chart is thin in.
GIFT_MOOD: dict[str, str] = {
    "Fire": "the warmth the other never asks for out loud",
    "Water": "the rest the other never takes on their own",
    "Metal": "the structure that holds when the other’s resolve wavers",
    "Earth": "the ground under everything the other starts",
    "Wood": "the push that turns the other’s plan into a move",
}

# The same element that steadies both charts, said as what a person would do.
STEADY_MOOD: dict[str, str] = {
    "Fire": "more light and more being seen",
    "Water": "rest, and something that lets a mind think",
    "Metal": "a decision made and a line drawn",
    "Earth": "routine, and a place that feels like yours",
    "Wood": "movement, and something to grow",
}


def _stem_mood(stems: dict[str, Any]) -> str:
    """The chemistry of two Day Masters, in the words a couple would use for it."""
    pair = "".join(sorted((stems["a"], stems["b"]), key=_STEM_ORDER.index))
    if pair in STEM_MOOD:
        return STEM_MOOD[pair]
    elements = f"{STEM_ELEMENT[stems['a']]}>{STEM_ELEMENT[stems['b']]}"
    return STEM_MOOD.get(
        elements, "your two elements simply meet, and what happens after that is the two of you.")


def _gift_mood(mine: list[str], theirs: list[str]) -> str:
    """What each chart hands the other, said as the leaning it becomes."""
    if mine and theirs:
        first, second = mine[0], theirs[0]
        return (f"You each supply what the other’s chart is thin in — your {first}, their {second} — "
                f"so each of you eases where the other is steady, and neither keeps count")
    if mine:
        return (f"What you carry is exactly what their chart is thin in — {mine[0]}, "
                f"{GIFT_MOOD.get(mine[0], 'a steadiness of their own')} — and they lean on it "
                "without ever saying so")
    return (f"What they carry is exactly what your chart is thin in — {theirs[0]}, "
            f"{GIFT_MOOD.get(theirs[0], 'a steadiness of your own')} — and you lean on it without "
            "ever saying so")

def build_compatibility(chart_a: dict[str, Any], chart_b: dict[str, Any],
                        year: int = 2027) -> dict[str, Any]:
    """Two charts read against each other, as structured facts (never a verdict).

    ``chart_a`` is the seeker, ``chart_b`` the partner. The result carries the
    calculated relations, the element each person gives the other, the 2027 month
    windows both charts share, and a harmony figure that is only the sum of those
    stated parts — never a prediction about the people.
    """
    dm_a, dm_b = chart_a["day_master"], chart_b["day_master"]
    day_a = (chart_a["pillars"].get("day") or {}).get("branch") or ""
    day_b = (chart_b["pillars"].get("day") or {}).get("branch") or ""
    name_a = (chart_a.get("input") or {}).get("name") or "You"
    name_b = (chart_b.get("input") or {}).get("name") or "Your partner"

    stems = day_master_pair(dm_a["stem"], dm_b["stem"])
    branches = day_branch_pair(day_a, day_b)
    spouse_stars = pair_spouse_stars(chart_a, chart_b)
    gives_a_to_b = _element_gifts(chart_a, chart_b)
    gives_b_to_a = _element_gifts(chart_b, chart_a)
    months = compatible_months(chart_a, chart_b, year)

    gift_points = 0
    for gift in (gives_a_to_b, gives_b_to_a):
        if gift["gives"]:
            gift_points += 6 if max(gift["counts"].values() or [0]) >= 2 else 3
    balance_a, balance_b = yongsin(chart_a), yongsin(chart_b)
    shared_yongsin = sorted({balance_a["primary"], balance_b["primary"]} &
                            set(gives_a_to_b["gives"] + gives_b_to_a["gives"]))
    score = 50 + stems["weight"] + branches["weight"] + gift_points + (5 if shared_yongsin else 0)
    score = max(20, min(96, score))
    band, band_line = _harmony_band(score)

    plain_a = (chart_a.get("plain") or {}).get("day") or {}
    plain_b = (chart_b.get("plain") or {}).get("day") or {}

    facts: list[str] = [stems["line"], branches["line"]]
    facts.append(spouse_stars["line"] + ".")
    if gives_a_to_b["gives"]:
        facts.append(f"{name_a}'s chart supplies {', '.join(gives_a_to_b['gives'])} that "
                     f"{name_b} is thin in.")
    if gives_b_to_a["gives"]:
        facts.append(f"{name_b}'s chart supplies {', '.join(gives_b_to_a['gives'])} that "
                     f"{name_a} is thin in.")
    if not gives_a_to_b["gives"] and not gives_b_to_a["gives"]:
        facts.append("Neither chart carries the element the other is short of; the balance is "
                     "made by what the two of you do, not by what you are made of.")
    if gives_a_to_b["feeds_yongsin"]:
        facts.append(f"{name_a} carries the element {name_b}'s balancing element asks for "
                     f"({', '.join(gives_a_to_b['feeds_yongsin'])}).")
    if gives_b_to_a["feeds_yongsin"]:
        facts.append(f"{name_b} carries the element {name_a}'s balancing element asks for "
                     f"({', '.join(gives_b_to_a['feeds_yongsin'])}).")
    if shared_yongsin:
        facts.append(f"Both charts ask for {', '.join(shared_yongsin)} — the same element steadies "
                     "both of you, so a shared practice helps twice.")

    def month_line(item: Optional[dict[str, Any]]) -> str:
        if not item:
            return ""
        return (f"{item['hanja']} {item['korean']} ({item['animal']} month), "
                f"{item['starts']} → {item['ends']}")

    if months["best"]:
        facts.append(f"The {year} month that opens a door for both of you at once: "
                     f"{month_line(months['best'])}.")
    if months["hardest"]:
        facts.append(f"The {year} month that asks the most of both of you: "
                     f"{month_line(months['hardest'])} — pace it, do not fear it.")
    if months["good"]:
        facts.append("Months that treat both charts kindly: "
                     + "; ".join(month_line(item) for item in months["good"]) + ".")
    if months["careful"]:
        facts.append("Months that press on both charts: "
                     + "; ".join(month_line(item) for item in months["careful"]) + ".")
    if months["split"]:
        facts.append("Months that treat one of you kindly and the other hard: "
                     + "; ".join(month_line(item) for item in months["split"]) + ".")
    if not months["good"] and not months["careful"]:
        facts.append(f"No {year} month opens or presses on both charts in the same month; the "
                     "year is read one month at a time for each of you.")

    # The free minute's line: the two day-master pictures, then the chemistry said
    # the way a couple would say it — not as translated 오행, but as the thing that
    # happens between two people on a Tuesday night. The hanja, the romanisation
    # and the element stay in the brackets, where they read as provenance; the
    # sentence itself is about behaviour.
    image_a = _bare_article(plain_a.get("short") or f"{dm_a['hanja']} {dm_a['roman']}")
    image_b = _bare_article(plain_b.get("short") or f"{dm_b['hanja']} {dm_b['roman']}")
    day_line = (f"Your {image_a} ({dm_a['hanja']} {dm_a['roman']}, {dm_a['yin_yang']} "
                f"{dm_a['element']}) meets their {image_b} ({dm_b['hanja']} {dm_b['roman']}, "
                f"{dm_b['yin_yang']} {dm_b['element']}) — {_stem_mood(stems)}")
    # The one insight is the pair's most pointed calculated fact: the loop the two
    # spouse palaces keep repeating, or what each chart hands the other, or the ease
    # of a combination, or the element that steadies both. The harmony line closes
    # it and never verdicts anyone.
    if branches["kind"] in ("clash", "punishment", "harm", "same"):
        insight = BRANCH_MOOD[branches["kind"]].format(a=day_a, b=day_b)
    elif branches["kind"] in ("six-combination", "trine", "directional"):
        insight = BRANCH_MOOD[branches["kind"]].format(a=day_a, b=day_b)
    elif gives_a_to_b["gives"] or gives_b_to_a["gives"]:
        insight = _gift_mood(gives_a_to_b["gives"], gives_b_to_a["gives"])
    elif shared_yongsin:
        element = shared_yongsin[0]
        insight = (f"Both charts settle the same way: the cure is {element} for each of you — "
                   f"{STEADY_MOOD.get(element, 'the same thing')} — and it works twice as fast when "
                   "you do it together")
    else:
        insight = BRANCH_MOOD["neutral"]
    one_line = f"{insight}. {band_line[0].upper()}{band_line[1:]}."

    return {
        "year": year,
        "people": {
            "a": {"name": name_a, "day_master": dm_a, "day_branch": day_a,
                  "four_pillars": chart_a.get("four_pillars", ""),
                  "elements": chart_a.get("elements") or {},
                  "missing": chart_a.get("missing_elements") or [],
                  "yongsin": balance_a},
            "b": {"name": name_b, "day_master": dm_b, "day_branch": day_b,
                  "four_pillars": chart_b.get("four_pillars", ""),
                  "elements": chart_b.get("elements") or {},
                  "missing": chart_b.get("missing_elements") or [],
                  "yongsin": balance_b},
        },
        "day_master": stems,
        "day_branch": branches,
        "spouse_star": spouse_stars,
        "elements": {"a_to_b": gives_a_to_b, "b_to_a": gives_b_to_a,
                     "shared_yongsin": shared_yongsin},
        "months": months,
        "harmony": {"score": score, "band": band, "line": band_line},
        "day_line": day_line,
        "one_line": one_line,
        "line": f"{stems['line']} {branches['line']}",
        "facts": facts,
    }


def compatibility_hook(compat: dict[str, Any]) -> dict[str, Any]:
    """The free-minute half of a compatibility reading: the chemistry, one insight.

    Two lines only — what the two day masters are to each other, and the one thing
    the charts say about the bond — so the sixty seconds have something true to open
    on without giving away the months the five paid minutes sell.
    """
    return {
        "day_line": compat.get("day_line", ""),
        "one_line": compat.get("one_line", ""),
        "korean": (compat.get("day_master") or {}).get("korean", ""),
        "band": (compat.get("harmony") or {}).get("band", ""),
        "score": (compat.get("harmony") or {}).get("score"),
        "best_month": (compat.get("months") or {}).get("best"),
        "hardest_month": (compat.get("months") or {}).get("hardest"),
        "a_name": (compat.get("people") or {}).get("a", {}).get("name", "You"),
        "b_name": (compat.get("people") or {}).get("b", {}).get("name", "Your partner"),
    }


def compatibility_context(compat: dict[str, Any]) -> str:
    """The compatibility block handed to the AI reader, beside both charts.

    Written the same way as the chart block: every line is a calculated fact the
    reader may quote, and the harmony figure is named as the sum of those facts
    rather than as a verdict on two people.
    """
    dm = compat["day_master"]
    branch = compat["day_branch"]
    people = compat["people"]
    name_a, name_b = people["a"]["name"], people["b"]["name"]
    months = compat["months"]
    lines = [
        "# THE TWO OF YOU (calculated — treat as fact)",
        f"{name_a}: {people['a']['day_master']['hanja']} "
        f"({people['a']['day_master']['roman']}, {people['a']['day_master']['yin_yang']} "
        f"{people['a']['day_master']['element']}) day master · Day branch {people['a']['day_branch']} "
        f"· {people['a']['four_pillars']}",
        f"{name_b}: {people['b']['day_master']['hanja']} "
        f"({people['b']['day_master']['roman']}, {people['b']['day_master']['yin_yang']} "
        f"{people['b']['day_master']['element']}) day master · Day branch {people['b']['day_branch']} "
        f"· {people['b']['four_pillars']}",
        f"Day masters: {dm['english']} ({dm['korean']}) — {name_a} reads as "
        f"{dm['to_b']['english']} ({dm['to_b']['korean']}) to {name_b}, and {name_b} reads as "
        f"{dm['to_a']['english']} ({dm['to_a']['korean']}) to {name_a}.",
        f"Spouse palaces (Day branches): {branch['english']}"
        + (f" ({branch['korean']})" if branch["korean"] else "") + ".",
        f"Spouse star across the pair: {compat['spouse_star']['line'].split(': ', 1)[-1]}.",
    ]
    gifts = compat["elements"]
    if gifts["a_to_b"]["gives"]:
        lines.append(f"{name_a} supplies {', '.join(gifts['a_to_b']['gives'])} that {name_b} is thin in.")
    if gifts["b_to_a"]["gives"]:
        lines.append(f"{name_b} supplies {', '.join(gifts['b_to_a']['gives'])} that {name_a} is thin in.")
    if gifts["shared_yongsin"]:
        lines.append(f"Both charts ask for {', '.join(gifts['shared_yongsin'])}.")
    if months["good"]:
        lines.append("Months that open for both: " + "; ".join(
            f"{item['hanja']} {item['starts']}→{item['ends']}" for item in months["good"]))
    if months["careful"]:
        lines.append("Months that ask pacing from both: " + "; ".join(
            f"{item['hanja']} {item['starts']}→{item['ends']}" for item in months["careful"]))
    if months["split"]:
        lines.append("Months that treat one kindly and the other hard: " + "; ".join(
            f"{item['hanja']} {item['starts']}→{item['ends']} ({name_a} {item['score_a']:+d}, "
            f"{name_b} {item['score_b']:+d})" for item in months["split"]))
    if not months["good"] and not months["careful"]:
        lines.append(f"No {compat['year']} month opens or presses on both charts at once.")
    lines.append(f"Calculated harmony, from the relations above only: {compat['harmony']['score']}/100 "
                 f"({compat['harmony']['band']}) — {compat['harmony']['line']}. It is a sum of the "
                 "stated relations, never a verdict on the two people.")
    return "\n".join(lines)


def compatibility_sections(compat: dict[str, Any]) -> list[dict[str, str]]:
    """The written compatibility section a two-chart report always carries.

    Built entirely from the engine so it is complete even when the writing model
    is unavailable: the two day masters, the spouse palaces, the elements each
    gives the other, and the 2027 months both charts meet.
    """
    dm = compat["day_master"]
    branch = compat["day_branch"]
    people = compat["people"]
    name_a, name_b = people["a"]["name"], people["b"]["name"]
    months = compat["months"]

    def month_text(item: Optional[dict[str, Any]]) -> str:
        if not item:
            return ""
        return (f"{item['hanja']} ({item['korean']}, {item['animal']} month) "
                f"{item['starts']} → {item['ends']}")

    day_body = (
        f"{name_a}'s day master is {people['a']['day_master']['hanja']} "
        f"({people['a']['day_master']['roman']}, {people['a']['day_master']['yin_yang']} "
        f"{people['a']['day_master']['element']}); {name_b}'s is "
        f"{people['b']['day_master']['hanja']} ({people['b']['day_master']['roman']}, "
        f"{people['b']['day_master']['yin_yang']} {people['b']['day_master']['element']}). "
        f"{dm['line']}\n\n"
        f"Read the other way: to {name_b}, {name_a} is {dm['to_b']['english']} "
        f"({dm['to_b']['korean']}); to {name_a}, {name_b} is {dm['to_a']['english']} "
        f"({dm['to_a']['korean']})."
    )
    bond_body = (
        f"The Day branch is the spouse palace. {name_a}'s is {people['a']['day_branch']}, "
        f"{name_b}'s is {people['b']['day_branch']}: {branch['english']}. {branch['line']}"
    )
    gifts = compat["elements"]
    gift_bits = []
    if gifts["a_to_b"]["gives"]:
        gift_bits.append(f"{name_a} carries {', '.join(gifts['a_to_b']['gives'])}, which {name_b}'s "
                         "chart is thin in")
    if gifts["b_to_a"]["gives"]:
        gift_bits.append(f"{name_b} carries {', '.join(gifts['b_to_a']['gives'])}, which {name_a}'s "
                         "chart is thin in")
    if gifts["shared_yongsin"]:
        gift_bits.append(f"both charts ask for {', '.join(gifts['shared_yongsin'])}")
    element_body = ("- " + ";\n- ".join(gift_bits) + ".") if gift_bits else (
        "Neither chart supplies the element the other is short of. That is not a fault in the "
        "bond — it means the balance comes from what the two of you do, not from what you are "
        "made of.")
    if months["best"] or months["hardest"] or months["good"] or months["careful"]:
        rows = []
        if months["best"]:
            rows.append(f"- The month that opens a door for both at once: {month_text(months['best'])}.")
        if months["hardest"]:
            rows.append(f"- The month that asks the most of both: {month_text(months['hardest'])} — "
                        "a season to pace, not to fear.")
        if months["good"]:
            rows.append("- Months that treat both kindly: "
                        + "; ".join(month_text(item) for item in months["good"]) + ".")
        if months["careful"]:
            rows.append("- Months that press on both: "
                        + "; ".join(month_text(item) for item in months["careful"]) + ".")
        if months["split"]:
            rows.append("- Months that treat one of you kindly and the other hard: "
                        + "; ".join(month_text(item) for item in months["split"]) + ".")
        month_body = "\n".join(rows)
    else:
        month_body = (f"No {compat['year']} month opens or presses on both charts in the same "
                      "month, so the year is read one month at a time for each of you.")
    return [
        {"heading": "Compatibility — the two Day Masters", "body": day_body},
        {"heading": "Compatibility — the two spouse palaces", "body": bond_body},
        {"heading": "Compatibility — what each gives the other", "body": element_body},
        {"heading": f"Compatibility — the {compat['year']} months you share", "body": month_body},
    ]
