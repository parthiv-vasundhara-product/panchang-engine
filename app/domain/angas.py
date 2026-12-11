"""Tithi, Nakshatra, Yoga, Karana: classification and exact boundaries.

Pure maths on top of AstronomyAdapter.sidereal_longitudes(); no I/O.
"""

from __future__ import annotations

import math
from dataclasses import dataclass
from datetime import datetime, timedelta, timezone

import numpy as np

from ..astronomy.ephemeris import AstronomyAdapter

NAKSHATRA_NAMES = [
    "Ashwini", "Bharani", "Krittika", "Rohini", "Mrigashira", "Ardra",
    "Punarvasu", "Pushya", "Ashlesha", "Magha", "Purva Phalguni",
    "Uttara Phalguni", "Hasta", "Chitra", "Swati", "Vishakha", "Anuradha",
    "Jyeshtha", "Mula", "Purva Ashadha", "Uttara Ashadha", "Shravana",
    "Dhanishta", "Shatabhisha", "Purva Bhadrapada", "Uttara Bhadrapada",
    "Revati",
]
YOGA_NAMES = [
    "Vishkambha", "Priti", "Ayushman", "Saubhagya", "Shobhana", "Atiganda",
    "Sukarma", "Dhriti", "Shula", "Ganda", "Vriddhi", "Dhruva", "Vyaghata",
    "Harshana", "Vajra", "Siddhi", "Vyatipata", "Variyana", "Parigha",
    "Shiva", "Siddha", "Sadhya", "Shubha", "Shukla", "Brahma", "Indra",
    "Vaidhriti",
]
TITHI_NAMES = [
    "Pratipada", "Dwitiya", "Tritiya", "Chaturthi", "Panchami", "Shashthi",
    "Saptami", "Ashtami", "Navami", "Dashami", "Ekadashi", "Dwadashi",
    "Trayodashi", "Chaturdashi",
]  # 15th is Purnima (Shukla) / Amavasya (Krishna)
MOVABLE_KARANAS = ["Bava", "Balava", "Kaulava", "Taitila", "Gara", "Vanija", "Vishti"]


def tithi_name(number: int) -> str:
    """number 1..30 -> name."""
    if number == 15:
        return "Purnima"
    if number == 30:
        return "Amavasya"
    return TITHI_NAMES[(number - 1) % 15]


def paksha(number: int) -> str:
    return "shukla" if number <= 15 else "krishna"


def karana_name(position: int) -> str:
    """position 0..59 (6-degree slots of the Moon-Sun elongation)."""
    if position == 0:
        return "Kimstughna"
    if 1 <= position <= 56:
        return MOVABLE_KARANAS[(position - 1) % 7]
    return {57: "Shakuni", 58: "Chatushpada", 59: "Naga"}[position]


# kind -> (width in degrees, angle function of (sun, moon), name function(index))
_THIRD = 360.0 / 27.0
KINDS = {
    "tithi": (12.0, lambda s, m: (m - s) % 360.0, lambda i: tithi_name(i + 1)),
    "karana": (6.0, lambda s, m: (m - s) % 360.0, karana_name),
    "nakshatra": (_THIRD, lambda s, m: m % 360.0, lambda i: NAKSHATRA_NAMES[i]),
    "yoga": (_THIRD, lambda s, m: (s + m) % 360.0, lambda i: YOGA_NAMES[i]),
}


@dataclass(frozen=True)
class Segment:
    kind: str
    index: int            # zero-based
    number: int           # one-based (karana: position 1..60)
    name: str
    starts_at: datetime   # UTC
    ends_at: datetime     # UTC
    pada: int | None = None  # nakshatra only


def _signed_diff(angle, target):
    """Signed angular difference in (-180, 180]."""
    return (angle - target + 180.0) % 360.0 - 180.0


def _angle(adapter: AstronomyAdapter, kind: str, base: datetime, offs):
    sun, moon = adapter.sidereal_longitudes(base, offs)
    return KINDS[kind][1](sun, moon)


def _crossing(adapter, kind, base, t0_s, target, forward,
              step_s=3600.0, max_s=4 * 86400.0, tol_s=1e-3):
    """Offset (s) of the instant the angle crosses `target`.

    forward=True : first time after t0 where angle reaches target (g: <0 -> >=0)
    forward=False: last time before t0 where angle was at target (g: <0 -> >=0)
    The angle always increases (Sun/Moon sums and differences are monotonic),
    and 1 hour moves it < 0.7 deg, so the signed difference cannot skip a crossing.
    """
    n = int(max_s / step_s)
    k = np.arange(0, n + 1, dtype=float)
    offs = t0_s + (k if forward else -k) * step_s
    g = _signed_diff(_angle(adapter, kind, base, offs), target)
    if forward:
        hits = np.nonzero(g >= 0.0)[0]
        if hits.size == 0:
            raise RuntimeError("boundary not found (forward)")
        if hits[0] == 0:
            raise RuntimeError("boundary bracket invalid: angle already past target at the start (forward)")
        hi, lo = offs[hits[0]], offs[hits[0] - 1]
    else:
        hits = np.nonzero(g < 0.0)[0]
        if hits.size == 0:
            raise RuntimeError("boundary not found (backward)")
        if hits[0] == 0:
            raise RuntimeError("boundary bracket invalid: angle already before target at the start (backward)")
        lo, hi = offs[hits[0]], offs[hits[0] - 1]
    # bisection: g(lo) < 0 <= g(hi)
    while hi - lo > tol_s:
        mid = 0.5 * (lo + hi)
        gm = float(_signed_diff(_angle(adapter, kind, base, mid), target))
        if gm >= 0.0:
            hi = mid
        else:
            lo = mid
    return 0.5 * (lo + hi)


def segment_at(adapter: AstronomyAdapter, kind: str, instant: datetime) -> Segment:
    """The Tithi/Nakshatra/Yoga/Karana segment in force at `instant` (aware)."""
    width, _, namer = KINDS[kind]
    count = int(round(360.0 / width))
    base = instant.astimezone(timezone.utc)
    a = float(_angle(adapter, kind, base, 0.0))
    idx = int(math.floor(a / width)) % count
    start_target = (idx * width) % 360.0
    end_target = ((idx + 1) * width) % 360.0

    s_start = _crossing(adapter, kind, base, 0.0, start_target, forward=False)
    s_end = _crossing(adapter, kind, base, 0.0, end_target, forward=True)

    pada = None
    if kind == "nakshatra":
        pada = int((a % width) // (width / 4.0)) + 1
    return Segment(
        kind=kind, index=idx, number=idx + 1, name=namer(idx),
        starts_at=base + timedelta(seconds=s_start),
        ends_at=base + timedelta(seconds=s_end),
        pada=pada,
    )


def segments_between(adapter: AstronomyAdapter, kind: str,
                     start: datetime, end: datetime) -> list[Segment]:
    """All segments overlapping [start, end), in order."""
    out = [segment_at(adapter, kind, start)]
    while out[-1].ends_at < end:
        out.append(segment_at(adapter, kind, out[-1].ends_at + timedelta(seconds=2)))
    return out
