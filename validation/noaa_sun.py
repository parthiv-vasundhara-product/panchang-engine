"""Independent sunrise/sunset (NOAA solar calculator algorithm, Meeus-based).

Deliberately shares NO code with the engine (no Skyfield, no JPL data).
Accuracy is about +-1 minute for latitudes below ~72 deg, so it is a
sanity check on the engine, not a replacement for a published almanac.
"""
from __future__ import annotations

import math
from datetime import date, datetime, timedelta, timezone


def _julian_day(d: date, minutes_utc: float) -> float:
    y, m = d.year, d.month
    if m <= 2:
        y -= 1
        m += 12
    a = y // 100
    b = 2 - a + a // 4
    jd0 = math.floor(365.25 * (y + 4716)) + math.floor(30.6001 * (m + 1)) + d.day + b - 1524.5
    return jd0 + minutes_utc / 1440.0


def _sun(jd: float):
    t = (jd - 2451545.0) / 36525.0
    l0 = (280.46646 + t * (36000.76983 + t * 0.0003032)) % 360
    m = 357.52911 + t * (35999.05029 - 0.0001537 * t)
    e = 0.016708634 - t * (0.000042037 + 0.0000001267 * t)
    mr = math.radians(m)
    c = (math.sin(mr) * (1.914602 - t * (0.004817 + 0.000014 * t))
         + math.sin(2 * mr) * (0.019993 - 0.000101 * t) + math.sin(3 * mr) * 0.000289)
    true_long = l0 + c
    omega = 125.04 - 1934.136 * t
    app_long = true_long - 0.00569 - 0.00478 * math.sin(math.radians(omega))
    seconds = 21.448 - t * (46.815 + t * (0.00059 - t * 0.001813))
    obliq0 = 23 + (26 + seconds / 60) / 60
    obliq = obliq0 + 0.00256 * math.cos(math.radians(omega))
    decl = math.degrees(math.asin(math.sin(math.radians(obliq)) * math.sin(math.radians(app_long))))
    y = math.tan(math.radians(obliq / 2)) ** 2
    l0r = math.radians(l0)
    eqtime = 4 * math.degrees(
        y * math.sin(2 * l0r) - 2 * e * math.sin(mr) + 4 * e * y * math.sin(mr) * math.cos(2 * l0r)
        - 0.5 * y * y * math.sin(4 * l0r) - 1.25 * e * e * math.sin(2 * mr))
    return decl, eqtime


def _event_minutes(d: date, lat: float, lon: float, rising: bool) -> float | None:
    """Minutes after 00:00 UTC of calendar date d (may fall outside 0..1440)."""
    minutes = 720.0 - 4 * lon  # start at local solar noon, iterate once or twice
    for _ in range(3):
        decl, eqtime = _sun(_julian_day(d, minutes))
        la, de = math.radians(lat), math.radians(decl)
        cos_ha = (math.cos(math.radians(90.833)) / (math.cos(la) * math.cos(de))
                  - math.tan(la) * math.tan(de))
        if not -1.0 <= cos_ha <= 1.0:
            return None
        ha = math.degrees(math.acos(cos_ha))
        ha = ha if rising else -ha
        minutes = 720.0 - 4 * (lon + ha) - eqtime
    return minutes


def sunrise_sunset_utc(d_local: date, lat: float, lon: float, utc_offset_h: float):
    """Sunrise/sunset (aware UTC datetimes) for the LOCAL civil date d_local."""
    # The UTC calendar date that contains the event is the local date minus the offset.
    base = datetime(d_local.year, d_local.month, d_local.day, tzinfo=timezone.utc)
    out = []
    for rising in (True, False):
        m = _event_minutes(d_local, lat, lon, rising)
        out.append(None if m is None else base + timedelta(minutes=m))
    return tuple(out)
