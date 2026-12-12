"""Compose one daily Panchang (sunrise-to-next-sunrise day) for a location."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date, datetime, time, timedelta, timezone
from zoneinfo import ZoneInfo

from ..astronomy.ephemeris import AstronomyAdapter
from ..timings.timings import RULE_SET, compute_timings
from .angas import Segment, paksha, segments_between
from .masa import masa_info, ritu_ayana

VARA_NAMES = ["Monday", "Tuesday", "Wednesday", "Thursday", "Friday",
              "Saturday", "Sunday"]  # indexed by date.weekday()


@dataclass(frozen=True)
class Location:
    id: str
    latitude: float
    longitude: float
    timezone: str
    elevation_m: float = 0.0


def _event(at: datetime | None, tz: ZoneInfo, reason: str | None = None) -> dict:
    if at is None:
        return {"status": "unavailable", "reason": reason}
    return {"status": "available", "atUtc": at.isoformat(),
            "atLocal": at.astimezone(tz).isoformat()}


def _first(events, kind):
    for at, k in events:
        if k == kind:
            return at
    return None


def _seg(s: Segment, tz: ZoneInfo, include_pada: bool = False) -> dict:
    d = {
        "number": s.number, "name": s.name,
        "startsAtUtc": s.starts_at.isoformat(),
        "endsAtUtc": s.ends_at.isoformat(),
        "startsAtLocal": s.starts_at.astimezone(tz).isoformat(),
        "endsAtLocal": s.ends_at.astimezone(tz).isoformat(),
    }
    if include_pada and s.pada is not None:
        d["padaAtSunrise"] = s.pada
    return d


def compute_daily(adapter: AstronomyAdapter, loc: Location, local_date: date) -> dict:
    tz = ZoneInfo(loc.timezone)

    def local_day_window(d: date):
        start = datetime.combine(d, time.min, tzinfo=tz).astimezone(timezone.utc)
        end = datetime.combine(d + timedelta(days=1), time.min, tzinfo=tz).astimezone(timezone.utc)
        return start, end

    day_start, day_end = local_day_window(local_date)
    next_start, next_end = local_day_window(local_date + timedelta(days=1))

    sun_today = adapter.rise_set("sun", loc.latitude, loc.longitude, day_start, day_end, loc.elevation_m)
    sun_next = adapter.rise_set("sun", loc.latitude, loc.longitude, next_start, next_end, loc.elevation_m)

    sunrise = _first(sun_today, "rise")
    sunset = _first(sun_today, "set")
    next_sunrise = _first(sun_next, "rise")
    if (adapter._conv["moon_window"] == "sunrise_to_sunrise"
            and sunrise is not None and next_sunrise is not None):
        moon = adapter.rise_set("moon", loc.latitude, loc.longitude, sunrise, next_sunrise, loc.elevation_m)
    else:
        moon = adapter.rise_set("moon", loc.latitude, loc.longitude, day_start, day_end, loc.elevation_m)

    result: dict = {
        "localDate": local_date.isoformat(),
        "location": {"id": loc.id, "latitude": loc.latitude,
                     "longitude": loc.longitude, "timezone": loc.timezone},
        "sun": {
            "sunrise": _event(sunrise, tz, "no sunrise on this local date"),
            "sunset": _event(sunset, tz, "no sunset on this local date"),
        },
        "moon": {
            "moonrise": _event(_first(moon, "rise"), tz, "no moonrise within this local date"),
            "moonset": _event(_first(moon, "set"), tz, "no moonset within this local date"),
        },
        "warnings": [],
    }

    if sunrise is None or next_sunrise is None:
        result["warnings"].append("sunrise unavailable; sunrise-based Panchang not computed")
        return result

    result["vara"] = {"number": local_date.weekday() + 1,  # Monday=1
                      "name": VARA_NAMES[local_date.weekday()]}
    result["dayStartAtUtc"] = sunrise.isoformat()
    result["dayEndAtUtc"] = next_sunrise.isoformat()

    if sunset is None:
        result["warnings"].append("sunset unavailable; timings not computed")
    else:
        items = compute_timings(local_date.weekday(), sunrise, sunset, next_sunrise)
        result["timingsRuleSet"] = RULE_SET
        result["timings"] = []
        for it in items:
            d = {k: v for k, v in it.items() if k not in ("startsAt", "endsAt")}
            d.update({
                "status": "available",
                "startsAtUtc": it["startsAt"].isoformat(),
                "endsAtUtc": it["endsAt"].isoformat(),
                "startsAtLocal": it["startsAt"].astimezone(tz).isoformat(),
                "endsAtLocal": it["endsAt"].astimezone(tz).isoformat(),
            })
            result["timings"].append(d)

    for kind in ("tithi", "nakshatra", "yoga", "karana"):
        segs = segments_between(adapter, kind, sunrise, next_sunrise)
        result[kind] = {
            "atSunrise": _seg(segs[0], tz, include_pada=(kind == "nakshatra")),
            "intervals": [_seg(s, tz, include_pada=(kind == "nakshatra" and i == 0)) for i, s in enumerate(segs)],
        }
        # Pada is evaluated at the instant a segment was looked up. Only the first segment
        # is looked up at sunrise; later ones are looked up at their own start (pada is
        # always 1 there), so labelling them "...AtSunrise" would be wrong. Drop it.
        for iv in result[kind]["intervals"][1:]:
            iv.pop("padaAtSunrise", None)
        if kind == "tithi":
            result["paksha"] = paksha(segs[0].number)

    # Varjyam / Amrit Kaal: nakshatra-based, so they need the nakshatra segments (which can start before sunrise).
    from ..timings.nakshatra_muhurtas import nakshatra_windows
    nsegs = segments_between(adapter, "nakshatra", sunrise - timedelta(hours=30), next_sunrise)
    for it in nakshatra_windows(nsegs, sunrise, next_sunrise):
        d = {k: v for k, v in it.items() if k not in ("startsAt", "endsAt")}
        d.update({"status": "available",
                  "startsAtUtc": it["startsAt"].isoformat(), "endsAtUtc": it["endsAt"].isoformat(),
                  "startsAtLocal": it["startsAt"].astimezone(tz).isoformat(),
                  "endsAtLocal": it["endsAt"].astimezone(tz).isoformat()})
        result.setdefault("timings", []).append(d)

    result["masa"] = masa_info(adapter, sunrise, krishna=(result["paksha"] == "krishna"))
    result["season"] = ritu_ayana(adapter, sunrise)
    return result
