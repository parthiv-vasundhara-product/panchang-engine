"""Sunrise-based Rashifal day windows, ingress detection and constant-sign segments.

The sunrise location is a reference point for the day boundary; graha longitudes remain geocentric.
If coordinates are omitted by an internal caller, Ahmedabad is an explicit fixed reference fallback and
is reported in the response. Public clients should pass their location coordinates for local sunrise.
"""
from __future__ import annotations

import math
from datetime import date, datetime, time, timedelta, timezone
from zoneinfo import ZoneInfo

from .scoring import GRAHAS, combust_flags, sign_index

DEFAULT_LATITUDE = 23.0225      # Ahmedabad, India: explicit fixed reference fallback
DEFAULT_LONGITUDE = 72.5714
DEFAULT_ELEVATION_M = 0.0
FALLBACK_LOCAL_TIME = time(6, 0)
INGRESS_SAMPLE_INTERVAL = timedelta(hours=1)


def _first_rise(events):
    for at, kind in events:
        if kind == "rise":
            return at
    return None


def _local_instant(day: date, wall_time: time, tz: ZoneInfo) -> datetime:
    """Convert a local wall time independently; never add a fixed UTC duration across DST."""
    return datetime.combine(day, wall_time, tzinfo=tz).astimezone(timezone.utc)


def sunrise_window(adapter, day: date, tz_name: str, lat: float, lon: float,
                   elevation_m: float = DEFAULT_ELEVATION_M) -> tuple[datetime, datetime, str, list]:
    """Return UTC sunrise-to-next-sunrise, or local 06:00-to-next-local-06:00 fallback."""
    tz = ZoneInfo(tz_name)

    def local_day(d):
        s = _local_instant(d, time.min, tz)
        e = _local_instant(d + timedelta(days=1), time.min, tz)
        return s, e

    sr = _first_rise(adapter.rise_set("sun", lat, lon, *local_day(day), elevation_m))
    nsr = _first_rise(adapter.rise_set("sun", lat, lon, *local_day(day + timedelta(days=1)), elevation_m))
    if sr is not None and nsr is not None:
        return sr, nsr, "sunrise", []
    start = _local_instant(day, FALLBACK_LOCAL_TIME, tz)
    end = _local_instant(day + timedelta(days=1), FALLBACK_LOCAL_TIME, tz)
    return start, end, "fixed-local-time", [
        "sunrise unavailable at this location/date; using 06:00 local to next-day 06:00 local"]


def _bisect_ingress(adapter, graha: str, lo: datetime, hi: datetime, from_sign: int,
                    iterations: int = 32) -> datetime:
    """Refine one sampled sign transition to substantially better than one second."""
    for _ in range(iterations):
        mid = lo + (hi - lo) / 2
        if sign_index(adapter.sidereal_graha_longitude(graha, mid)) == from_sign:
            lo = mid
        else:
            hi = mid
    return hi


def find_ingresses(adapter, start: datetime, end: datetime,
                   interval: timedelta = INGRESS_SAMPLE_INTERVAL, iterations: int = 32) -> list:
    """Find all sampled sign changes in [start,end), refining each by bisection.

    Hourly samples detect a boundary crossing followed by a return to the original sign,
    which endpoint-only comparison misses (notably near a retrograde station).
    """
    if end <= start:
        return []
    duration = end - start
    steps = max(1, math.ceil(duration.total_seconds() / interval.total_seconds()))
    sample_times = [start + duration * i / steps for i in range(steps + 1)]
    # One vector ephemeris query per sample, rather than nine independent queries.
    samples = [adapter.sidereal_graha_longitudes(instant) for instant in sample_times]
    events = []
    for graha in GRAHAS:
        previous_time = sample_times[0]
        previous_sign = sign_index(samples[0][graha])
        for sample_index, current_time in enumerate(sample_times[1:], start=1):
            current_sign = sign_index(samples[sample_index][graha])
            if current_sign != previous_sign:
                at = _bisect_ingress(adapter, graha, previous_time, current_time, previous_sign, iterations)
                # The window is half-open: an ingress exactly at the next sunrise belongs to the next day.
                if at < end:
                    events.append({"graha": graha, "fromSign": previous_sign,
                                   "toSign": current_sign, "at": at})
            previous_time, previous_sign = current_time, current_sign
    return sorted(events, key=lambda event: event["at"])


def _build_window_context(adapter, start: datetime, end: datetime,
                          interval: timedelta = INGRESS_SAMPLE_INTERVAL, iterations: int = 32) -> dict:
    """Astronomy for one sunrise-bounded window: ingresses and constant-sign segments (flags at midpoints)."""
    raw = adapter.sidereal_planetary_positions(start)
    ingresses = find_ingresses(adapter, start, end, interval, iterations)
    cuts = [start] + [event["at"] for event in ingresses] + [end]
    total = (end - start).total_seconds()
    segments = []
    for left, right in zip(cuts, cuts[1:]):
        if right <= left:
            continue
        mid = left + (right - left) / 2
        longitudes = adapter.sidereal_graha_longitudes(mid)
        midpoint_raw = adapter.sidereal_planetary_positions(mid)
        retro = {g: p["retrograde"] for g, p in midpoint_raw["positions"].items()}
        midpoint_longitudes = {g: p["longitude"] for g, p in midpoint_raw["positions"].items()}
        segments.append({
            "startsAt": left, "endsAt": right,
            "midpoint": mid,
            "fraction": (right - left).total_seconds() / total,
            "signs": {g: sign_index(v) for g, v in longitudes.items()},
            "retrograde": retro,
            "combust": combust_flags(midpoint_longitudes, retro),
        })
    retro_at_start = {g: p["retrograde"] for g, p in raw["positions"].items()}
    longitudes_at_start = {g: p["longitude"] for g, p in raw["positions"].items()}
    return {
        "windowStart": start, "windowEnd": end,
        "raw": raw, "ingresses": ingresses, "segments": segments,
        # Retain sunrise flags for compatibility with older consumers; scoring uses segment flags.
        "retrograde": retro_at_start,
        "combust": combust_flags(longitudes_at_start, retro_at_start),
    }


def build_day_context(adapter, day: date, tz_name: str, lat: float, lon: float) -> dict:
    """Build astronomy once for a Rashifal day, with flags evaluated per segment midpoint."""
    start, end, basis, warnings = sunrise_window(adapter, day, tz_name, lat, lon)
    return {"day": day, "timezone": tz_name, "latitude": lat, "longitude": lon,
            "windowBasis": basis, "warnings": warnings, **_build_window_context(adapter, start, end)}


# Monthly and yearly windows are long, so sign changes are sampled every 6 hours (month) or 12 hours (year)
# instead of hourly. The Moon needs about 54 hours per sign and a retrograde re-entry takes days, so none can slip
# between samples; each change is still bisected (20 steps: about 0.05 s for a 12-hour bracket).
PERIOD_SAMPLE_HOURS = {"monthly": 6, "yearly": 12}
PERIOD_BISECT_STEPS = 20


def build_period_context(adapter, first_day: date, last_day: date, tz_name: str, lat: float, lon: float,
                         sample_hours: int = 6) -> dict:
    """One continuous window from sunrise on first_day to sunrise after last_day (inclusive days)."""
    start, _, basis_a, warn_a = sunrise_window(adapter, first_day, tz_name, lat, lon)
    _, end, basis_b, warn_b = sunrise_window(adapter, last_day, tz_name, lat, lon)
    basis = "sunrise" if basis_a == basis_b == "sunrise" else "fixed-local-time"
    return {"firstDay": first_day, "lastDay": last_day, "timezone": tz_name, "latitude": lat, "longitude": lon,
            "windowBasis": basis, "warnings": sorted(set(warn_a + warn_b)),
            **_build_window_context(adapter, start, end, timedelta(hours=sample_hours), PERIOD_BISECT_STEPS)}


def period_context(adapter, first_day: date, last_day: date, tz_name: str, lat: float, lon: float,
                   sample_hours: int = 6) -> dict:
    """Cached period context (same exact-coordinate keying as day_context)."""
    cache = adapter.__dict__.setdefault("_rashifal_period_cache", {})
    key = (first_day, last_day, tz_name, float(lat), float(lon), sample_hours)
    if key not in cache:
        if len(cache) > 32:
            cache.clear()
        cache[key] = build_period_context(adapter, first_day, last_day, tz_name, lat, lon, sample_hours)
    return cache[key]


def day_context(adapter, day: date, tz_name: str, lat: float, lon: float) -> dict:
    """Cached day context; exact coordinates prevent nearby points sharing sunrise data."""
    cache = adapter.__dict__.setdefault("_rashifal_day_cache", {})
    key = (day, tz_name, float(lat), float(lon))
    if key not in cache:
        if len(cache) > 256:
            cache.clear()
        cache[key] = build_day_context(adapter, day, tz_name, lat, lon)
    return cache[key]
