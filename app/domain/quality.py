"""Quality gate: a result failing any check must not be published (spec 12.4)."""
from __future__ import annotations

import math
from datetime import datetime

KINDS = ("tithi", "nakshatra", "yoga", "karana")

ANGA_LIMITS = {
    "tithi": (1, 30, 12 * 3600.0, 48 * 3600.0),
    "karana": (1, 60, 6 * 3600.0, 24 * 3600.0),
    "nakshatra": (1, 27, 12 * 3600.0, 48 * 3600.0),
    "yoga": (1, 27, 12 * 3600.0, 48 * 3600.0),
}


def _p(s: str) -> datetime:
    return datetime.fromisoformat(s)


def _parse_ok(s) -> datetime | None:
    try:
        d = datetime.fromisoformat(s)
    except (TypeError, ValueError):
        return None
    return d if d.tzinfo is not None else None


def check_invariants(result: dict, adapter) -> list[str]:
    """Independent domain/astronomy invariants (need the adapter to re-derive longitudes at sunrise).

    Failures are returned as stable codes; nothing is repaired."""
    problems: list[str] = []
    sunrise, next_sunrise = _p(result["dayStartAtUtc"]), _p(result["dayEndAtUtc"])

    # --- events: valid UTC + local instants, chronological order -------------------------------------
    sun = result["sun"]
    for name in ("sunrise", "sunset"):
        e = sun[name]
        if _parse_ok(e.get("atUtc")) is None or _parse_ok(e.get("atLocal")) is None:
            problems.append(f"EVENT_INVALID_{name.upper()}")
    sunset = _parse_ok(sun["sunset"].get("atUtc"))
    if sunset is not None and not sunrise < sunset < next_sunrise:
        problems.append("SUN_EVENTS_OUT_OF_ORDER")
    for name in ("moonrise", "moonset"):
        e = result["moon"][name]
        if e["status"] == "available" and (_parse_ok(e.get("atUtc")) is None or _parse_ok(e.get("atLocal")) is None):
            problems.append(f"EVENT_INVALID_{name.upper()}")

    # --- every interval: valid, positive length, atSunrise = first interval (seams/overlap: base gate) ------------------------
    for kind in KINDS:
        iv = result[kind]["intervals"]
        minimum, maximum, min_seconds, max_seconds = ANGA_LIMITS[kind]
        for index, x in enumerate(iv):
            a, b = _parse_ok(x["startsAtUtc"]), _parse_ok(x["endsAtUtc"])
            if a is None or b is None or not a < b:
                problems.append(f"{kind.upper()}_INTERVAL_INVALID")
                break
            if not minimum <= x.get("number", -1) <= maximum:
                problems.append(f"{kind.upper()}_NUMBER_OUT_OF_RANGE")
            duration = (b - a).total_seconds()
            if not min_seconds <= duration <= max_seconds:
                problems.append(f"{kind.upper()}_DURATION_IMPLAUSIBLE")
            if index:
                expected_number = (iv[index - 1]["number"] % maximum) + 1
                if x.get("number") != expected_number:
                    problems.append(f"{kind.upper()}_SEQUENCE_INVALID")
        head = result[kind]["atSunrise"]
        if (head["number"], head["startsAtUtc"], head["endsAtUtc"]) != (
                iv[0]["number"], iv[0]["startsAtUtc"], iv[0]["endsAtUtc"]):
            problems.append(f"{kind.upper()}_ATSUNRISE_MISMATCH")

    # --- timings --------------------------------------------------------------------------------------
    for t in result.get("timings", []):
        a, b = _parse_ok(t.get("startsAtUtc")), _parse_ok(t.get("endsAtUtc"))
        if a is None or b is None or not a < b:
            problems.append(f"TIMING_INVALID_{str(t.get('type')).upper()}")

    # --- masa consistency -----------------------------------------------------------------------------
    m = result["masa"]
    ms, me = _parse_ok(m.get("monthStartsAtUtc")), _parse_ok(m.get("monthEndsAtUtc"))
    if ms is None or me is None or not ms <= sunrise < me:
        problems.append("MASA_DOES_NOT_CONTAIN_SUNRISE")
    for key in ("amanta", "purnimanta"):
        if not m.get(key, {}).get("name"):
            problems.append("MASA_NAME_MISSING")
            break

    # --- anga numbers must agree with the longitudes at sunrise ---------------------------------------
    sun_lon, moon_lon = (float(v) for v in adapter.sidereal_longitudes(sunrise, 0.0))
    if not all(math.isfinite(v) and 0.0 <= v < 360.0 for v in (sun_lon, moon_lon)):
        problems.append("LONGITUDE_NOT_NORMALISED")
        return problems
    elong = (moon_lon - sun_lon) % 360.0
    expected = {
        "tithi": int(elong // 12.0) + 1,
        "karana": int(elong // 6.0) + 1,
        "nakshatra": int(moon_lon // (360.0 / 27.0)) + 1,
        "yoga": int(((sun_lon + moon_lon) % 360.0) // (360.0 / 27.0)) + 1,
    }
    for kind, want in expected.items():
        if result[kind]["atSunrise"]["number"] != want:
            problems.append(f"{kind.upper()}_DISAGREES_WITH_LONGITUDES")
    pada = int((moon_lon % (360.0 / 27.0)) // (360.0 / 27.0 / 4.0)) + 1
    if result["nakshatra"]["atSunrise"].get("padaAtSunrise") != pada:
        problems.append("PADA_DISAGREES_WITH_LONGITUDE")
    if result["paksha"] != ("shukla" if expected["tithi"] <= 15 else "krishna"):
        problems.append("PAKSHA_DISAGREES_WITH_TITHI")
    return problems


def check_daily(result: dict, adapter=None) -> list[str]:
    """Return a list of problems (empty list = publishable).  With `adapter`, the deeper invariants run too."""
    problems: list[str] = []
    if result["sun"]["sunrise"]["status"] != "available":
        return ["SUNRISE_UNAVAILABLE"]
    if result["sun"]["sunset"]["status"] != "available":
        return ["SUNSET_UNAVAILABLE"]
    if "vara" not in result or "dayStartAtUtc" not in result:
        return ["INCOMPLETE_RESULT"]
    sunrise, next_sunrise = _p(result["dayStartAtUtc"]), _p(result["dayEndAtUtc"])
    if not sunrise < next_sunrise:
        problems.append("DAY_BOUNDARY_INCONSISTENT")
    for kind in KINDS:
        iv = result.get(kind, {}).get("intervals") or []
        if not iv:
            problems.append(f"{kind.upper()}_MISSING")
            continue
        if not _p(iv[0]["startsAtUtc"]) <= sunrise < _p(iv[0]["endsAtUtc"]):
            problems.append(f"{kind.upper()}_DOES_NOT_COVER_SUNRISE")
        if _p(iv[-1]["endsAtUtc"]) < next_sunrise:
            problems.append(f"{kind.upper()}_DOES_NOT_COVER_DAY")
        for a, b in zip(iv, iv[1:]):
            if abs((_p(b["startsAtUtc"]) - _p(a["endsAtUtc"])).total_seconds()) > 5:
                problems.append(f"{kind.upper()}_INTERVAL_GAP")
                break
    if not result.get("timings"):
        problems.append("TIMINGS_MISSING")
    if "masa" not in result:
        problems.append("MASA_MISSING")
    if adapter is not None and not problems:
        problems += check_invariants(result, adapter)
    return problems
