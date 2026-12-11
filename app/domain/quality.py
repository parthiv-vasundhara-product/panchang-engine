"""Quality gate: a result failing any check must not be published (spec 12.4)."""
from __future__ import annotations

from datetime import datetime

KINDS = ("tithi", "nakshatra", "yoga", "karana")


def _p(s: str) -> datetime:
    return datetime.fromisoformat(s)


def check_daily(result: dict) -> list[str]:
    """Return a list of problems (empty list = publishable)."""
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
    return problems
