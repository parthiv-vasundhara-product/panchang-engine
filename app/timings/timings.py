"""Sunrise/sunset-derived daily timings (no ephemeris needed).

All rules live in the tables below so they can be reviewed in one place.
Weekday index: Monday=0 ... Sunday=6 (Python's date.weekday()).
Rule set id: "standard-v1" -- must be approved by a Panchang reviewer.
"""

from __future__ import annotations

from datetime import datetime

RULE_SET = "standard-v4"  # v2: night Choghadiya cycle, no Abhijit on Wednesday; v3: Dur Muhurta; v4: Drik Brahma Muhurta

# 1-based segment (of 8 equal parts of sunrise->sunset) per weekday Mon..Sun
RAHU_SEGMENT = [2, 7, 5, 6, 4, 3, 8]
YAMAGANDA_SEGMENT = [4, 3, 2, 1, 7, 6, 5]
GULIKA_SEGMENT = [6, 5, 4, 3, 2, 1, 7]

# Choghadiya cycle and the day-start index per weekday Mon..Sun.
# Night starts 5 places later in the same cycle.
CHOGHADIYA_CYCLE = ["Udveg", "Chal", "Labh", "Amrit", "Kaal", "Shubh", "Rog"]
CHOGHADIYA_NATURE = {
    "Amrit": "good", "Shubh": "good", "Labh": "good",
    "Chal": "neutral", "Udveg": "inauspicious", "Rog": "inauspicious",
    "Kaal": "inauspicious",
}
# Night Choghadiya runs through a DIFFERENT cycle (verified against Prokerala's night tables):
CHOGHADIYA_NIGHT_CYCLE = ["Shubh", "Amrit", "Chal", "Rog", "Kaal", "Labh", "Udveg"]
CHOGHADIYA_NIGHT_START = [2, 4, 6, 1, 3, 5, 0]  # Mon Chal, Tue Kaal, Wed Udveg, Thu Amrit, Fri Rog, Sat Labh, Sun Shubh
CHOGHADIYA_DAY_START = [3, 6, 2, 5, 1, 4, 0]  # Mon Amrit, Tue Rog, Wed Labh, Thu Shubh, Fri Chal, Sat Kaal, Sun Udveg

# Dur Muhurta (inauspicious muhurta): 1-based index of the 15 equal DAY muhurtas (sunrise->sunset), or of the
# 15 NIGHT muhurtas (sunset->next sunrise), per weekday Mon..Sun.  Derived from, and checked against, 21 Prokerala days.
DUR_MUHURTA = [[("day", 9), ("day", 12)], [("day", 4), ("night", 7)], [("day", 8)],
               [("day", 6), ("day", 12)], [("day", 4), ("day", 9)], [("day", 3)], [("day", 14)]]

# Hora: planetary order, and index of each weekday's lord (Mon..Sun)
HORA_CYCLE = ["Sun", "Venus", "Mercury", "Moon", "Saturn", "Jupiter", "Mars"]
HORA_WEEKDAY_LORD = [3, 6, 2, 5, 1, 4, 0]  # Mon=Moon, Tue=Mars, Wed=Mercury, Thu=Jupiter, Fri=Venus, Sat=Saturn, Sun=Sun


def _item(kind: str, start: datetime, end: datetime, **extra) -> dict:
    return {"type": kind, "startsAt": start, "endsAt": end, **extra}


def _slice(start: datetime, end: datetime, parts: int, n_from_1: int):
    length = (end - start) / parts
    return start + length * (n_from_1 - 1), start + length * n_from_1


def compute_timings(weekday: int, sunrise: datetime, sunset: datetime,
                    next_sunrise: datetime) -> list[dict]:
    """Return timing items with aware datetimes (same tz as inputs)."""
    out: list[dict] = []

    for kind, table in (("rahu_kaal", RAHU_SEGMENT),
                        ("yamaganda", YAMAGANDA_SEGMENT),
                        ("gulika_kaal", GULIKA_SEGMENT)):
        s, e = _slice(sunrise, sunset, 8, table[weekday])
        out.append(_item(kind, s, e, segment=table[weekday]))

    # Abhijit: 8th of the 15 daytime muhurtas (the one centred on local noon)
    # Traditionally not observed on Wednesday (Drik and Prokerala both show none).
    if weekday != 2:
        s, e = _slice(sunrise, sunset, 15, 8)
        out.append(_item("abhijit_muhurta", s, e))

    for part, n in DUR_MUHURTA[weekday]:
        a, b = (sunrise, sunset) if part == "day" else (sunset, next_sunrise)
        s, e = _slice(a, b, 15, n)
        out.append(_item("dur_muhurta", s, e, period=part, muhurta=n))

    # Brahma Muhurta (Drik): the 14th of the 15 night muhurtas, i.e. 2/15 -> 1/15 of the night (Ratrimana,
    # sunset -> next sunrise) before sunrise.  v3 used a fixed 96 -> 48 min (Prokerala); Drik varies with the season.
    muhurta = (next_sunrise - sunset) / 15
    out.append(_item("brahma_muhurta", sunrise - 2 * muhurta, sunrise - muhurta))

    # Choghadiya: 8 day + 8 night slots
    day_start = CHOGHADIYA_DAY_START[weekday]
    night_start = CHOGHADIYA_NIGHT_START[weekday]
    for part, (a, b, first, cycle) in {"day": (sunrise, sunset, day_start, CHOGHADIYA_CYCLE),
                                       "night": (sunset, next_sunrise, night_start, CHOGHADIYA_NIGHT_CYCLE)}.items():
        for i in range(8):
            s, e = _slice(a, b, 8, i + 1)
            name = cycle[(first + i) % 7]
            out.append(_item("choghadiya", s, e, period=part, name=name,
                             nature=CHOGHADIYA_NATURE[name]))

    # Hora: 12 day + 12 night, one continuous planetary cycle starting with the weekday lord
    lord = HORA_WEEKDAY_LORD[weekday]
    for part, (a, b, offset) in {"day": (sunrise, sunset, 0),
                                 "night": (sunset, next_sunrise, 12)}.items():
        for i in range(12):
            s, e = _slice(a, b, 12, i + 1)
            out.append(_item("hora", s, e, period=part,
                             planet=HORA_CYCLE[(lord + offset + i) % 7]))
    return out
