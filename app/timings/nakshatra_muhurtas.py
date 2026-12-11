"""Varjyam and Amrit Kaal: nakshatra-based windows.

Each nakshatra (60 ghatis, whatever its real duration) has a fixed ghati at which Varjyam / Amrit Kaal begin,
and each lasts 4 ghatis = 1/15 of that nakshatra's actual duration.  The tables below are the classical ones;
two entries differ from the common printed table to match Prokerala's published values (Ardra Varjyam 21 not 11,
Hasta Varjyam 21 not 22, Hasta Amrit Kaal 45 not 46); the other 12 nakshatras seen so far agree.  Checked against Prokerala in validation/compare_prokerala_nakshatra_muhurtas.py.
Rule set id: "nakshatra-muhurta-v1" -- must be approved by a Panchang reviewer.
"""
from __future__ import annotations

from datetime import datetime

RULE_SET = "nakshatra-muhurta-v1"

# index 0 = Ashwini ... 26 = Revati; start ghati (of 60) from the start of the nakshatra
VARJYAM_START = [50, 24, 30, 40, 14, 21, 30, 20, 32, 30, 20, 18, 21, 20, 14, 14, 10, 14, 20, 24, 20, 10, 10, 18, 16, 24, 30]
AMRIT_START = [42, 48, 54, 52, 38, 35, 54, 44, 56, 54, 44, 42, 45, 44, 38, 38, 34, 38, 44, 48, 44, 34, 34, 42, 40, 48, 54]


def nakshatra_windows(segments, window_start: datetime, window_end: datetime) -> list[dict]:
    """Varjyam / Amrit Kaal windows that OVERLAP [window_start, window_end), for the given nakshatra segments."""
    out = []
    for s in segments:
        length = s.ends_at - s.starts_at
        for kind, table in (("varjyam", VARJYAM_START), ("amrit_kaal", AMRIT_START)):
            start = s.starts_at + length * (table[s.index] / 60.0)
            end = start + length / 15
            if start < window_end and end > window_start:
                out.append({"type": kind, "startsAt": start, "endsAt": end,
                            "nakshatra": s.name, "ruleSet": RULE_SET})
    return sorted(out, key=lambda i: i["startsAt"])
