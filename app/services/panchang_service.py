"""Orchestration: validate -> calculate -> quality gate -> persist. Thread-safe."""
from __future__ import annotations

import logging
import threading
import uuid
from collections import defaultdict
from datetime import date, datetime, timedelta, timezone
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

from ..astronomy.ephemeris import AstronomyAdapter
from ..config import (ENGINE_NAME, EPHEMERIS_NAME, EPHEMERIS_RANGE,
                      Settings, cache_version)
from ..domain.daily_panchang import Location, compute_daily
from ..domain.quality import check_daily
from ..locations import to_engine_location
from ..rashifal.engine import (RASHIS, RULESET_VERSION, generate_daily_rashifal, generate_period_rashifal,
                               generate_weekly_rashifal, period_bounds, rashi_index)
from ..persistence.repository import PanchangRepository
from ..rules.registry import Profile, ProfileRegistry
from .document import build_document, compact_day


log = logging.getLogger("panchang")
RASHIFAL_SCHEMA = 1          # bump when the stored Rashifal document layout changes


class ServiceError(Exception):
    def __init__(self, code: str, message: str, status: int = 400):
        super().__init__(message)
        self.code, self.message, self.status = code, message, status


class PanchangService:
    def __init__(self, adapter: AstronomyAdapter, repo: PanchangRepository,
                 registry: ProfileRegistry, settings: Settings):
        self.adapter, self.repo = adapter, repo
        self.registry, self.settings = registry, settings
        self.astronomy_identity = adapter.identity()  # stable convention/version/ephemeris identity
        self.engine_key = cache_version(adapter.convention, self.astronomy_identity["conventionVersion"])
        self._calc_lock = threading.Lock()           # Skyfield use is serialised
        self._key_locks: dict[str, threading.Lock] = defaultdict(threading.Lock)
        self._key_guard = threading.Lock()

    # ---- validation helpers ------------------------------------------------
    def check_date(self, d: date) -> None:
        lo, hi = EPHEMERIS_RANGE
        if not lo <= d <= hi:
            raise ServiceError("DATE_OUT_OF_SUPPORTED_RANGE",
                               f"{d} is outside the ephemeris range {lo}..{hi}", 400)
        if not self.settings.supported_start <= d <= self.settings.supported_end:
            raise ServiceError(
                "DATE_OUT_OF_SUPPORTED_RANGE",
                f"{d} is outside the validated range "
                f"{self.settings.supported_start}..{self.settings.supported_end}", 400)

    def resolve_profile(self, profile_id: str, version: str | None = None) -> Profile:
        try:
            return self.registry.get(profile_id, version)
        except KeyError:
            raise ServiceError("UNKNOWN_PROFILE", f"unknown profile {profile_id!r}", 404)

    def resolve_location(self, key: str, state: str | None = None) -> dict:
        loc = self.repo.get_location(key, state)
        if loc is None:
            where = f" in {state!r}" if state else ""
            raise ServiceError("UNKNOWN_LOCATION", f"unknown city {key!r}{where}", 404)
        return loc

    def adhoc_location(self, lat: float, lon: float, tz: str, elevation_m: float = 0.0) -> dict:
        try:
            ZoneInfo(tz)
        except (ZoneInfoNotFoundError, ValueError):
            raise ServiceError("INVALID_TIMEZONE", f"unknown timezone {tz!r}", 400)
        return {"_id": None, "slug": "coordinates", "name": f"{lat:.4f}, {lon:.4f}", "state": None,
                "latitude": lat, "longitude": lon, "timezone": tz, "elevationM": elevation_m}

    # ---- calculation ---------------------------------------------------------
    def calculate_document(self, loc: dict, local_date: date, profile: Profile) -> dict:
        """Calculate and quality-gate; does NOT persist."""
        try:
            ZoneInfo(loc["timezone"])
        except ZoneInfoNotFoundError:
            raise ServiceError("INVALID_TIMEZONE", f"unknown timezone {loc['timezone']!r}", 400)
        with self._calc_lock:
            result = compute_daily(self.adapter, to_engine_location(loc), local_date)
            problems = check_daily(result, self.adapter)
        if problems:
            raise ServiceError("CALCULATION_QUALITY_GATE_FAILED",
                               "not published: " + ", ".join(problems), 422)
        if result.get("masa", {}).get("kshayaPossible"):
            # Two sankrantis in one lunar month: month naming is not implemented.  Never publish a normal label.
            raise ServiceError(
                "UNSUPPORTED_CALENDAR_CASE",
                f"{local_date} falls in a possible Kshaya masa, which this rule set ({result['masa']['ruleSet']}) "
                "does not resolve; not published", 422)
        return build_document(result, loc, profile, local_date, self.astronomy_identity, self.engine_key)

    def _key_lock(self, key: str) -> threading.Lock:
        with self._key_guard:
            return self._key_locks[key]

    def get_or_calculate(self, city: str, local_date: date, profile_id: str,
                         refresh: bool = False, state: str | None = None) -> tuple[dict, str]:
        """Read-through: stored record if present, else calculate and store once."""
        self.check_date(local_date)
        profile = self.resolve_profile(profile_id)
        loc = self.resolve_location(city, state)
        key = f"{loc['slug']}:{local_date}:{profile.id}@{profile.version}"
        iso = local_date.isoformat()
        if not refresh:
            hit = self.repo.get_daily(loc["_id"], iso, profile.id, profile.version, self.engine_key)
            if hit:
                return hit, "cache"
        with self._key_lock(key):               # no duplicate calculation per unique key
            if not refresh:
                hit = self.repo.get_daily(loc["_id"], iso, profile.id, profile.version, self.engine_key)
                if hit:
                    return hit, "cache"
            doc = self.calculate_document(loc, local_date, profile)
            self.repo.upsert_daily(doc)
        return self.repo.get_daily(loc["_id"], iso, profile.id, profile.version, self.engine_key), "calculated"

    # ---- Rashifal: read-through storage -----------------------------------------
    def rashifal_period_key(self, period: str, day: date) -> str:
        if period == "daily":
            return day.isoformat()
        if period == "weekly":
            return (day - timedelta(days=day.weekday())).isoformat()
        return period_bounds(day, period)[0].isoformat()

    def rashifal_key(self, rashi: str, period: str, day: date, lang: str, slug: str,
                     tz: str, lat: float, lon: float) -> str:
        """Every input and version that can change the result. A new ruleset, engine/ephemeris identity or place
        coordinates therefore never matches an old record."""
        return "|".join([f"v{RASHIFAL_SCHEMA}", RULESET_VERSION, self.engine_key, slug, f"{lat:.5f},{lon:.5f},{tz}",
                         RASHIS[rashi_index(rashi)], period, self.rashifal_period_key(period, day), lang])

    def _calculate_rashifal(self, rashi: str, period: str, day: date, lang: str, tz: str, lat: float, lon: float) -> dict:
        if period == "daily":
            return generate_daily_rashifal(self.adapter, day, rashi, lang, tz, lat, lon)
        if period == "weekly":
            return generate_weekly_rashifal(self.adapter, day, rashi, lang, tz, lat, lon)
        return generate_period_rashifal(self.adapter, day, rashi, lang, tz, lat, lon, period)

    def rashifal(self, rashi: str, period: str, day: date, lang: str, tz: str, lat: float, lon: float,
                 slug: str | None = None, refresh: bool = False) -> tuple[dict, str]:
        """Rashifal for one sign and period. Named places are stored: a repeat request (any user, same sign, period,
        date, language) is read from MongoDB and not calculated again. Free coordinates (`slug` is None) are always
        calculated and never stored, so arbitrary lat/lon values cannot grow the database. A storage problem never
        fails the request: it is logged and the result is calculated."""
        if slug is None:
            return self._calculate_rashifal(rashi, period, day, lang, tz, lat, lon), "calculated"
        key = self.rashifal_key(rashi, period, day, lang, slug, tz, lat, lon)

        def read():
            try:
                hit = None if refresh else self.repo.get_rashifal(key)
                return hit["result"] if hit else None
            except Exception:                      # MongoDB trouble: fall back to calculating
                log.warning("rashifal read failed; calculating instead", exc_info=True)
                return None

        hit = read()
        if hit is not None:
            return hit, "cache"
        with self._key_lock(key):                  # one calculation per unique key, even with parallel requests
            hit = read()
            if hit is not None:
                return hit, "cache"
            result = self._calculate_rashifal(rashi, period, day, lang, tz, lat, lon)
            try:
                doc = {"key": key, "schema": RASHIFAL_SCHEMA, "rulesetVersion": RULESET_VERSION,
                       "engineKey": self.engine_key, "rashi": RASHIS[rashi_index(rashi)], "period": period,
                       "periodKey": self.rashifal_period_key(period, day), "language": lang,
                       "location": {"slug": slug, "latitude": lat, "longitude": lon, "timezone": tz},
                       "result": result}
                if refresh:
                    self.repo.rashifal.delete_one({"key": key})
                self.repo.put_rashifal(doc)
            except Exception:
                log.warning("rashifal store failed; result not saved", exc_info=True)
            return result, "calculated"

    # ---- month view ---------------------------------------------------------
    def month_view(self, city: str, year: int, month: int, profile_id: str, state: str | None = None):
        """Stored days of a month in compact form, plus the dates that are not stored yet.  Never calculates."""
        first = date(year, month, 1)
        last = date(year + (month == 12), month % 12 + 1, 1) - timedelta(days=1)
        self.check_date(first)
        self.check_date(last)
        profile = self.resolve_profile(profile_id)
        loc = self.resolve_location(city, state)
        stored = {d["localDate"]: d for d in self.repo.get_daily_range(
            loc["_id"], first.isoformat(), last.isoformat(), profile.id, profile.version, self.engine_key)}
        tz = ZoneInfo(loc["timezone"])
        days, missing = [], []
        for i in range((last - first).days + 1):
            iso = (first + timedelta(days=i)).isoformat()
            if iso in stored:
                days.append(compact_day(stored[iso], tz))
            else:
                missing.append(iso)
        return loc, profile, first, last, days, missing

    def fill_month(self, loc: dict, profile: Profile, first: date, last: date) -> tuple[str, bool]:
        """Queue a batch run for the month unless one is already active.  Returns (jobId, newly_created)."""
        active = self.repo.find_active_run(loc["slug"], first.isoformat(), last.isoformat(), profile.id)
        if active:
            return active, False
        return self.create_run(loc["slug"], profile.id, first, last), True

    # ---- batch runs ---------------------------------------------------------
    def create_run(self, city: str, profile_id: str, start: date, end: date) -> str:
        if end < start:
            raise ServiceError("INVALID_RANGE", "endDate is before startDate", 400)
        days = (end - start).days + 1
        if days > self.settings.max_range_days:
            raise ServiceError("RANGE_TOO_LARGE",
                               f"at most {self.settings.max_range_days} days per run", 400)
        self.check_date(start)
        self.check_date(end)
        profile = self.resolve_profile(profile_id)
        loc = self.resolve_location(city)
        job_id = uuid.uuid4().hex
        self.repo.create_run({
            "jobId": job_id, "status": "queued",
            "location": {"id": loc["_id"], "slug": loc["slug"]}, "startDate": start.isoformat(),
            "endDate": end.isoformat(), "profile": {"id": profile.id, "version": profile.version},
            "engine": ENGINE_NAME, "engineVersion": self.engine_key, "ephemeris": EPHEMERIS_NAME,
            "total": days, "calculated": 0, "persisted": 0, "failed": 0,
            "validationStatus": None, "errors": [], "retryCount": 0,
            "startedAt": None, "completedAt": None,
        })
        return job_id

    def execute_run(self, job_id: str) -> None:
        run = self.repo.get_run(job_id)
        if not run:
            return
        try:
            profile = self.resolve_profile(run["profile"]["id"], run["profile"]["version"])
            loc = self.resolve_location(run["location"]["slug"])
        except ServiceError as exc:
            self.repo.update_run(job_id, {
                "status": "failed", "validationStatus": "failed",
                "failed": run.get("total", 0),
                "errors": [{"code": exc.code, "message": exc.message}],
                "completedAt": datetime.now(timezone.utc),
            })
            return
        except Exception:
            self.repo.update_run(job_id, {
                "status": "failed", "validationStatus": "failed",
                "failed": run.get("total", 0),
                "errors": [{"code": "INITIALIZATION_FAILED", "message": "batch initialization failed"}],
                "completedAt": datetime.now(timezone.utc),
            })
            return
        self.repo.update_run(job_id, {"status": "running", "startedAt": datetime.now(timezone.utc)})
        d, end = date.fromisoformat(run["startDate"]), date.fromisoformat(run["endDate"])
        calculated = persisted = failed = 0
        errors: list[dict] = []
        while d <= end:
            try:
                _, source = self.get_or_calculate(loc["slug"], d, profile.id)
                persisted += 1
                calculated += source == "calculated"
            except ServiceError as e:
                failed += 1
                errors.append({"date": d.isoformat(), "code": e.code, "message": e.message})
            except Exception:  # safe message only; details belong in server logs
                failed += 1
                errors.append({"date": d.isoformat(), "code": "INTERNAL_ERROR",
                               "message": "calculation failed"})
            self.repo.update_run(job_id, {"calculated": calculated, "persisted": persisted,
                                          "failed": failed, "errors": errors[-20:]})
            d += timedelta(days=1)
        self.repo.update_run(job_id, {
            "status": "completed" if failed == 0 else "completed_with_errors",
            "validationStatus": "quality_gate_passed" if failed == 0 else "failed",
            "completedAt": datetime.now(timezone.utc)})

    # ---- self test --------------------------------------------------------------
    def self_test(self) -> dict:
        """Holi 2025, Ahmedabad: Friday, Purnima at sunrise."""
        loc = Location("selftest", 23.0225, 72.5714, "Asia/Kolkata")
        with self._calc_lock:
            r = compute_daily(self.adapter, loc, date(2025, 3, 14))
        checks = {
            "vara_friday": r["vara"]["name"] == "Friday",
            "tithi_purnima_at_sunrise": r["tithi"]["atSunrise"]["name"] == "Purnima",
            "masa_phalguna": r["masa"]["amanta"]["name"] == "Phalguna",
            "quality_gate": check_daily(r, self.adapter) == [],
        }
        return {"passed": all(checks.values()), "checks": checks}
