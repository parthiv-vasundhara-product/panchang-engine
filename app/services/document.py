"""Convert an engine result (ISO strings) into the stored panchang_daily document."""
from __future__ import annotations

import hashlib
import json
from datetime import date, datetime, timezone

import skyfield
import tzdata

from ..config import ENGINE_NAME, ENGINE_VERSION, EPHEMERIS_NAME
from ..domain.masa import RULE_SET as MASA_RULE_SET
from ..timings.nakshatra_muhurtas import RULE_SET as NAKSHATRA_RULE_SET
from ..timings.timings import RULE_SET as TIMINGS_RULE_SET
from ..rules.registry import Profile

SCHEMA_VERSION = 1


def _dt(s: str) -> datetime:
    return datetime.fromisoformat(s)


def _event(e: dict) -> dict:
    if e["status"] != "available":
        return {"status": e["status"], "reason": e.get("reason")}
    return {"status": "available", "at": _dt(e["atUtc"])}


def _interval(s: dict) -> dict:
    d = {"number": s["number"], "name": s["name"],
         "startsAt": _dt(s["startsAtUtc"]), "endsAt": _dt(s["endsAtUtc"])}
    if "padaAtSunrise" in s:
        d["padaAtSunrise"] = s["padaAtSunrise"]
    return d


RULE_SETS = {"masa": MASA_RULE_SET, "timings": TIMINGS_RULE_SET, "nakshatraMuhurtas": NAKSHATRA_RULE_SET}


def input_hash(local_date: date, loc: dict, profile: Profile, astronomy: dict | None = None) -> str:
    payload = {
        "localDate": local_date.isoformat(),
        "location": {k: loc[k] for k in ("latitude", "longitude", "timezone")},
        "elevationM": loc.get("elevationM", 0.0),
        "profile": profile.snapshot(),
        "engineVersion": ENGINE_VERSION, "ephemeris": EPHEMERIS_NAME,
        "skyfield": skyfield.__version__, "tzdata": tzdata.IANA_VERSION,
        "ruleSets": RULE_SETS, "astronomy": astronomy or {},
    }
    return "sha256-" + hashlib.sha256(
        json.dumps(payload, sort_keys=True).encode("utf-8")).hexdigest()


def build_document(result: dict, loc: dict, profile: Profile, local_date: date,
                   astronomy: dict | None = None, engine_version: str = ENGINE_VERSION) -> dict:
    astronomy = astronomy or {}
    cal_masa = result["masa"]
    primary = profile.primary_month_system
    sam = cal_masa["samvat"]
    samvat_key = {"vikram_chaitradi": "vikramChaitradi",
                  "vikram_kartikadi": "vikramKartikadi", "shaka": "shaka"}[profile.samvat_primary]

    def anga(kind: str) -> dict:
        iv = [_interval(x) for x in result[kind]["intervals"]]
        head = _interval(result[kind]["atSunrise"])
        head["intervals"] = iv
        return head

    now = datetime.now(timezone.utc)
    return {
        "schemaVersion": SCHEMA_VERSION,
        "location": {"id": loc["_id"], "slug": loc["slug"], "name": loc["name"], "state": loc.get("state"),
                     "latitude": loc["latitude"], "longitude": loc["longitude"],
                     "timezone": loc["timezone"]},
        "localDate": local_date.isoformat(),
        "dayStartAt": _dt(result["dayStartAtUtc"]),   # local sunrise
        "dayEndAt": _dt(result["dayEndAtUtc"]),       # next local sunrise
        "profile": {"id": profile.id, "version": profile.version, "settings": profile.snapshot()},
        "calendar": {
            "vara": result["vara"],
            "paksha": result["paksha"],
            "tithi": anga("tithi"),
            "nakshatra": anga("nakshatra"),
            "yoga": anga("yoga"),
            "karana": anga("karana"),
            "masa": {
                "amanta": cal_masa["amanta"]["name"],
                "purnimanta": cal_masa["purnimanta"]["name"],
                "amantaIsAdhika": cal_masa["amanta"]["isAdhika"],
                "purnimantaIsAdhika": cal_masa["purnimanta"]["isAdhika"],
                "primarySystem": primary,
                "primary": cal_masa[primary],
                "isAdhika": cal_masa[primary]["isAdhika"],
                "kshayaPossible": cal_masa["kshayaPossible"],
                "sankrantis": [{**x, "atUtc": _dt(x["atUtc"])} for x in cal_masa["sankrantis"]],
                "decision": cal_masa["decision"],
                "startsAt": _dt(cal_masa["monthStartsAtUtc"]),
                "endsAt": _dt(cal_masa["monthEndsAtUtc"]),
                "ruleSet": cal_masa["ruleSet"],
            },
            "samvat": {**sam, "primarySystem": profile.samvat_primary,
                       "primaryYear": sam[samvat_key]},
            "season": result["season"],
        },
        "sun": {"sunrise": _event(result["sun"]["sunrise"]),
                "sunset": _event(result["sun"]["sunset"])},
        "moon": {"moonrise": _event(result["moon"]["moonrise"]),
                 "moonset": _event(result["moon"]["moonset"])},
        "timingsRuleSet": result.get("timingsRuleSet"),
        "timings": [
            {**{k: v for k, v in t.items()
                if k not in ("startsAtUtc", "endsAtUtc", "startsAtLocal", "endsAtLocal")},
             "startsAt": _dt(t["startsAtUtc"]), "endsAt": _dt(t["endsAtUtc"])}
            for t in result.get("timings", [])
        ],
        "calculation": {
            "engine": ENGINE_NAME, "engineVersion": engine_version,
            "convention": astronomy.get("convention"),
            "conventionVersion": astronomy.get("conventionVersion"),
            "conventionParameters": astronomy.get("conventionParameters"),
            "ephemerisSha256": astronomy.get("ephemerisSha256"),
            "ruleSets": RULE_SETS,
            "astronomyLibrary": "skyfield", "astronomyLibraryVersion": skyfield.__version__,
            "ephemeris": EPHEMERIS_NAME,
            "timezoneDatabaseVersion": tzdata.IANA_VERSION,
            "profileVersion": profile.version,
            "calculatedAt": now,
            "inputHash": input_hash(local_date, loc, profile, astronomy),
            "status": "quality_gate_passed",
            "referenceValidation": "not_verified",
            "traditionalReview": "pending",
        },
        "warnings": result.get("warnings", []),
        "createdAt": now, "updatedAt": now,
    }


MARKER_TITHIS = {"ekadashi": "ekadashi", "purnima": "purnima", "amavasya": "amavasya"}


def _local(dt: datetime, tz) -> str:
    if dt.tzinfo is None:                       # some drivers return naive UTC
        dt = dt.replace(tzinfo=timezone.utc)
    return dt.astimezone(tz).isoformat()


def compact_day(doc: dict, tz) -> dict:
    """Calendar-grid view of a stored day: names at sunrise, sunrise/sunset, and tithi markers
    (Ekadashi / Purnima / Amavasya, taken from the tithi at sunrise: not a festival rule)."""
    cal = doc["calendar"]

    def anga(a: dict) -> dict:
        return {"number": a["number"], "name": a["name"]}

    def event(e: dict):
        return _local(e["at"], tz) if e.get("status") == "available" else None

    tithi = cal["tithi"]
    marker = MARKER_TITHIS.get(tithi["name"].lower())
    return {
        "date": doc["localDate"], "weekday": cal["vara"]["name"], "paksha": cal["paksha"],
        "tithi": anga(tithi), "nakshatra": anga(cal["nakshatra"]), "yoga": anga(cal["yoga"]), "karana": anga(cal["karana"]),
        "sunrise": event(doc["sun"]["sunrise"]), "sunset": event(doc["sun"]["sunset"]),
        "markers": [marker] if marker else [],
    }
