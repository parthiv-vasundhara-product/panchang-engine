"""Sunrise-based Rashifal day: window, graha sign ingresses and constant-sign segments.

The Rashifal day is the Panchang day: local sunrise -> next local sunrise at a reference location (default Ahmedabad;
graha longitudes are geocentric, so the location only fixes the sunrise instants).  Inside that window any graha
can change sign (the Moon does so on ~44% of days).  The window is split at every ingress so the score can be
weighted by how long each Moon/graha house arrangement lasted.

Known limitation: a graha that crosses a sign boundary twice inside one window (a retrograde station within
~0.2 degree of a boundary) is not detected; the sign at the start and at the end of the window is compared.
"""
from __future__ import annotations

from datetime import date, datetime, time, timedelta, timezone
from zoneinfo import ZoneInfo

from .scoring import GRAHAS, combust_flags, sign_index

DEFAULT_LATITUDE = 23.0225      # Ahmedabad
DEFAULT_LONGITUDE = 72.5714
DEFAULT_ELEVATION_M = 0.0
FALLBACK_LOCAL_TIME = time(6, 0)


def _first_rise(events):
    for at, kind in events:
        if kind == "rise":
            return at
    return None


def sunrise_window(adapter, day: date, tz_name: str, lat: float, lon: float,
                   elevation_m: float = DEFAULT_ELEVATION_M) -> tuple[datetime, datetime, str, list]:
    """(start_utc, end_utc, basis, warnings): sunrise to next sunrise, or a 06:00 local fallback."""
    tz = ZoneInfo(tz_name)

    def local_day(d):
        s = datetime.combine(d, time.min, tzinfo=tz).astimezone(timezone.utc)
        e = datetime.combine(d + timedelta(days=1), time.min, tzinfo=tz).astimezone(timezone.utc)
        return s, e

    sr = _first_rise(adapter.rise_set("sun", lat, lon, *local_day(day), elevation_m))
    nsr = _first_rise(adapter.rise_set("sun", lat, lon, *local_day(day + timedelta(days=1)), elevation_m))
    if sr is not None and nsr is not None:
        return sr, nsr, "sunrise", []
    start = datetime.combine(day, FALLBACK_LOCAL_TIME, tzinfo=tz).astimezone(timezone.utc)
    return start, start + timedelta(hours=24), "fixed-local-time", [
        "sunrise unavailable at this location/date; the window is 06:00 local to 06:00 local"]


def find_ingresses(adapter, start: datetime, end: datetime) -> list:
    """Sign changes inside [start, end): [{'graha', 'fromSign', 'toSign', 'at'}] sorted by time (bisection to ~0.01 s)."""
    a = adapter.sidereal_graha_longitudes(start)
    b = adapter.sidereal_graha_longitudes(end)
    events = []
    for graha in GRAHAS:
        s0, s1 = sign_index(a[graha]), sign_index(b[graha])
        if s0 == s1:
            continue
        lo, hi = start, end                      # sign(lo) == s0, sign(hi) == s1
        for _ in range(24):
            mid = lo + (hi - lo) / 2
            if sign_index(adapter.sidereal_graha_longitude(graha, mid)) == s0:
                lo = mid
            else:
                hi = mid
        events.append({"graha": graha, "fromSign": s0, "toSign": s1, "at": hi})
    return sorted(events, key=lambda e: e["at"])


def build_day_context(adapter, day: date, tz_name: str, lat: float, lon: float) -> dict:
    """Everything about one Rashifal day that does not depend on the Moon sign being read."""
    start, end, basis, warnings = sunrise_window(adapter, day, tz_name, lat, lon)
    raw = adapter.sidereal_planetary_positions(start)
    ingresses = find_ingresses(adapter, start, end)
    cuts = [start] + [e["at"] for e in ingresses] + [end]
    total = (end - start).total_seconds()
    segments = []
    for left, right in zip(cuts, cuts[1:]):
        if right <= left:
            continue
        mid = left + (right - left) / 2
        longitudes = adapter.sidereal_graha_longitudes(mid)
        segments.append({
            "startsAt": left, "endsAt": right,
            "fraction": (right - left).total_seconds() / total,
            "signs": {g: sign_index(v) for g, v in longitudes.items()},
        })
    retro = {g: p["retrograde"] for g, p in raw["positions"].items()}
    longitudes_at_start = {g: p["longitude"] for g, p in raw["positions"].items()}
    return {
        "day": day, "timezone": tz_name, "latitude": lat, "longitude": lon,
        "windowStart": start, "windowEnd": end, "windowBasis": basis, "warnings": warnings,
        "raw": raw, "ingresses": ingresses, "segments": segments,
        "retrograde": retro, "combust": combust_flags(longitudes_at_start, retro),
    }


def day_context(adapter, day: date, tz_name: str, lat: float, lon: float) -> dict:
    """build_day_context with a small per-adapter cache (12 signs and 7 weekly days share the same astronomy)."""
    cache = adapter.__dict__.setdefault("_rashifal_day_cache", {})
    key = (day, tz_name, round(lat, 4), round(lon, 4))
    if key not in cache:
        if len(cache) > 256:
            cache.clear()
        cache[key] = build_day_context(adapter, day, tz_name, lat, lon)
    return cache[key]
