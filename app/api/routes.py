from __future__ import annotations

import hmac
from datetime import date, datetime, timedelta
from zoneinfo import ZoneInfo

from bson import ObjectId
from fastapi import APIRouter, BackgroundTasks, Depends, Query, Request
from fastapi.security import APIKeyHeader
from fastapi.encoders import jsonable_encoder
from fastapi.responses import JSONResponse

from ..config import ENGINE_NAME, ENGINE_VERSION, EPHEMERIS_NAME
from ..services.panchang_service import PanchangService, ServiceError
from ..rashifal.engine import (generate_daily_rashifal, generate_period_rashifal, generate_transits,
                               generate_weekly_rashifal, period_bounds)
from .schemas import RunRequest


def encode(obj):
    """JSON-encode a MongoDB document (ObjectId -> 24-char hex string, datetimes -> ISO)."""
    return jsonable_encoder(obj, custom_encoder={ObjectId: str})


def get_service(request: Request) -> PanchangService:
    return request.app.state.service


token_header = APIKeyHeader(name="X-Internal-Token", auto_error=False, description="Shared secret (INTERNAL_API_TOKEN)")


def require_token(request: Request, x_internal_token: str | None = Depends(token_header)) -> None:
    settings = request.app.state.settings
    if settings.allow_no_auth:
        return
    expected = settings.internal_token or ""
    if not expected or not x_internal_token or not hmac.compare_digest(x_internal_token, expected):
        raise ServiceError("UNAUTHORIZED", "missing or invalid internal token", 401)


ERRORS = {
    401: {"description": "`UNAUTHORIZED`: missing or invalid X-Internal-Token"},
    404: {"description": "`UNKNOWN_LOCATION` / `UNKNOWN_PROFILE` / `UNKNOWN_JOB`"},
    422: {"description": "`INVALID_REQUEST` (bad or conflicting parameters) / `CALCULATION_QUALITY_GATE_FAILED`"},
}
public = APIRouter(tags=["Health"])
internal = APIRouter(prefix="/v1", dependencies=[Depends(require_token)], responses=ERRORS)


@public.get("/health", summary="Liveness")
def health():
    return {"status": "ok"}


@public.get("/ready", summary="Readiness (MongoDB and ephemeris)")
def ready(request: Request):
    problems = []
    try:
        request.app.state.service.repo.db.command("ping")
    except Exception:
        problems.append("mongodb")
    if request.app.state.service.adapter is None:
        problems.append("ephemeris")
    if problems:
        return JSONResponse({"status": "not_ready", "failing": problems}, status_code=503)
    return {"status": "ready", "engine": ENGINE_NAME, "engineVersion": ENGINE_VERSION,
            "ephemeris": EPHEMERIS_NAME}


@internal.get("/selftest", tags=["Reference"], summary="Known-answer self test")
def selftest(svc: PanchangService = Depends(get_service)):
    r = svc.self_test()
    return JSONResponse(r, status_code=200 if r["passed"] else 500)


@internal.get("/profiles", tags=["Reference"], summary="List calculation profiles")
def profiles(svc: PanchangService = Depends(get_service)):
    return [p.snapshot() for p in svc.registry.all()]


@internal.get("/cities", tags=["Reference"], summary="Search cities by name prefix")
def cities(search: str | None = Query(default=None, max_length=60, description="Name prefix, e.g. `raj`"),
           limit: int = Query(default=20, ge=1, le=50, description="Maximum results"),
           svc: PanchangService = Depends(get_service)):
    """Prefix search over all stored places, most populous first."""
    docs = svc.repo.search_locations(search, limit)
    return [{"id": str(d["_id"]), "name": d["name"], "slug": d["slug"], "state": d.get("state"),
             "district": d.get("district"), "population": d.get("population"),
             "geonameId": d.get("geonameId"),
             "latitude": d["latitude"], "longitude": d["longitude"], "timezone": d["timezone"]}
            for d in docs]


# Plausibility limit for a supplied timezone against the longitude (hours). Real zones can sit well away from
# lon/15 (China spans 5 time zones with one clock), so this only catches gross mismatches such as Asia/Kolkata for
# New York; it is NOT a coordinate-to-timezone lookup and the caller stays responsible for a correct zone.
TZ_LONGITUDE_TOLERANCE_HOURS = 5.0


def _check_timezone_plausible(zone, day, lon):
    noon = datetime(day.year, day.month, day.day, 12, tzinfo=zone)
    offset_hours = noon.utcoffset().total_seconds() / 3600.0
    gap = abs((offset_hours - lon / 15.0 + 12.0) % 24.0 - 12.0)
    if gap > TZ_LONGITUDE_TOLERANCE_HOURS:
        raise ValueError(f"timezone {zone.key} (UTC{offset_hours:+g}) is implausible for longitude {lon}; "
                         "pass the IANA timezone of the location")


DEFAULT_RASHIFAL_TIMEZONE = "Asia/Kolkata"


def _rashifal_place(svc, city, state, lat, lon, timezone):
    """Resolve the reference place for a Rashifal request: city OR lat+lon (like /v1/panchang).

    Returns (timezone name, lat, lon, slug). A city brings its own stored timezone and coordinates and its slug
    (results for a named city are stored); coordinates use `timezone` (default Asia/Kolkata), which is still
    checked against the longitude for plausibility, and have no slug (never stored).
    """
    by_coords = lat is not None or lon is not None
    if by_coords and (lat is None or lon is None):
        raise ValueError("lat and lon must be given together")
    if by_coords == (city is not None):
        raise ValueError("give either city or lat+lon")
    if by_coords:
        return timezone or DEFAULT_RASHIFAL_TIMEZONE, lat, lon, None
    loc = svc.resolve_location(city, state)
    return loc["timezone"], loc["latitude"], loc["longitude"], loc["slug"]


@internal.get("/rashifal", tags=["Rashifal"], summary="Moon-sign Rashifal: daily, weekly, monthly or yearly",
              responses={404: {"description": "`UNKNOWN_LOCATION` (unknown city)"}})
def rashifal(
        rashi: str = Query(min_length=2, max_length=20, examples=["virgo"]),
        period: str = Query(default="daily", pattern="^(daily|weekly|monthly|yearly)$",
                            description="`daily`, `weekly` (Mon-Sun), `monthly` (calendar month) or `yearly` (calendar year) "
                                        "containing `date`"),
        date_: date | None = Query(default=None, alias="date",
                                   description="YYYY-MM-DD; any day inside the wanted period; defaults to today in the timezone"),
        lang: str = Query(default="en", pattern="^(en|hi|gu)$"),
        city: str | None = Query(default=None, min_length=1, max_length=80, examples=["surat"],
                                 description="City name, slug or GeoNames id. Use this OR lat+lon"),
        state: str | None = Query(default=None, min_length=1, max_length=60, description="With `city`: pick the place in this state"),
        lat: float | None = Query(default=None, ge=-90, le=90, description="Latitude for local sunrise. Use with `lon` instead of `city`"),
        lon: float | None = Query(default=None, ge=-180, le=180, description="Longitude for local sunrise. Use with `lat` instead of `city`"),
        timezone: str | None = Query(default=None, max_length=64,
                                     description="IANA timezone for lat+lon (default Asia/Kolkata). With `city` the city's own timezone is used"),
        refresh: bool = Query(default=False, description="City form only: recalculate and overwrite the stored result"),
        svc: PanchangService = Depends(get_service)):
    """One Rashifal route for every period. `monthly` and `yearly` are calculated as one continuous
    sunrise-to-sunrise window over the whole calendar month/year (time-weighted), so the first call for a place can
    take a few seconds (month) or about half a minute (year); the engine keeps the result in memory afterwards, and
    it is shared by all 12 signs.

    Results for a named place (`city`) are stored in MongoDB: `source` is `cache` (read from the database) or
    `calculated` (calculated now and stored). Results for free `lat`+`lon` are always `calculated` and not stored."""
    try:
        timezone, lat, lon, slug = _rashifal_place(svc, city, state, lat, lon, timezone)
        zone = ZoneInfo(timezone)
        day = date_ or datetime.now(zone).date()
        _check_timezone_plausible(zone, day, lon)
        if period == "daily":
            svc.check_date(day)
        elif period == "weekly":
            week_start = day - timedelta(days=day.weekday())
            for offset in range(7):
                svc.check_date(week_start + timedelta(days=offset))
        else:
            first, last = period_bounds(day, period)
            svc.check_date(first)
            svc.check_date(last)
        result, source = svc.rashifal(rashi, period, day, lang, timezone, lat, lon, slug=slug, refresh=refresh)
        return {"source": source, **result}
    except (ValueError, KeyError) as exc:
        raise ServiceError("INVALID_REQUEST", str(exc), 422) from exc


@internal.get("/rashifal/daily", tags=["Rashifal"], summary="Daily Moon-sign Rashifal")
def daily_rashifal(
        rashi: str = Query(min_length=2, max_length=20, examples=["virgo"]),
        date_: date | None = Query(default=None, alias="date", description="YYYY-MM-DD; defaults to today in timezone"),
        lang: str = Query(default="en", pattern="^(en|hi|gu)$"),
        city: str | None = Query(default=None, min_length=1, max_length=80, examples=["surat"],
                                 description="City name, slug or GeoNames id. Use this OR lat+lon"),
        state: str | None = Query(default=None, min_length=1, max_length=60, description="With `city`: pick the place in this state"),
        lat: float | None = Query(default=None, ge=-90, le=90, description="Latitude for local sunrise. Use with `lon` instead of `city`"),
        lon: float | None = Query(default=None, ge=-180, le=180, description="Longitude for local sunrise. Use with `lat` instead of `city`"),
        timezone: str | None = Query(default=None, max_length=64,
                                     description="IANA timezone for lat+lon (default Asia/Kolkata). With `city` the city's own timezone is used"),
        svc: PanchangService = Depends(get_service)):
    """Deterministic Gochar reading for a Moon sign: sunrise to next sunrise, split at sign ingresses."""
    try:
        timezone, lat, lon, _ = _rashifal_place(svc, city, state, lat, lon, timezone)
        zone = ZoneInfo(timezone)
        day = date_ or datetime.now(zone).date()
        _check_timezone_plausible(zone, day, lon)
        svc.check_date(day)
        return generate_daily_rashifal(svc.adapter, day, rashi, lang, timezone, lat, lon)
    except (ValueError, KeyError) as exc:
        raise ServiceError("INVALID_REQUEST", str(exc), 422) from exc


@internal.get("/rashifal/weekly", tags=["Rashifal"], summary="Weekly Moon-sign Rashifal")
def weekly_rashifal(
        rashi: str = Query(min_length=2, max_length=20, examples=["virgo"]),
        date_: date | None = Query(default=None, alias="date", description="Any date in the target week; defaults to today"),
        lang: str = Query(default="en", pattern="^(en|hi|gu)$"),
        city: str | None = Query(default=None, min_length=1, max_length=80, examples=["surat"],
                                 description="City name, slug or GeoNames id. Use this OR lat+lon"),
        state: str | None = Query(default=None, min_length=1, max_length=60, description="With `city`: pick the place in this state"),
        lat: float | None = Query(default=None, ge=-90, le=90, description="Latitude for local sunrise. Use with `lon` instead of `city`"),
        lon: float | None = Query(default=None, ge=-180, le=180, description="Longitude for local sunrise. Use with `lat` instead of `city`"),
        timezone: str | None = Query(default=None, max_length=64,
                                     description="IANA timezone for lat+lon (default Asia/Kolkata). With `city` the city's own timezone is used"),
        svc: PanchangService = Depends(get_service)):
    """Aggregate Monday-Sunday daily Gochar readings for a Moon sign."""
    try:
        timezone, lat, lon, _ = _rashifal_place(svc, city, state, lat, lon, timezone)
        zone = ZoneInfo(timezone)
        day = date_ or datetime.now(zone).date()
        _check_timezone_plausible(zone, day, lon)
        week_start = day - timedelta(days=day.weekday())
        for offset in range(7):
            svc.check_date(week_start + timedelta(days=offset))
        return generate_weekly_rashifal(svc.adapter, day, rashi, lang, timezone, lat, lon)
    except (ValueError, KeyError) as exc:
        raise ServiceError("INVALID_REQUEST", str(exc), 422) from exc


@internal.get("/rashifal/transits", tags=["Rashifal"], summary="Nine sidereal graha positions for a date")
def rashifal_transits(
        date_: date | None = Query(default=None, alias="date", description="YYYY-MM-DD; defaults to today in timezone"),
        lang: str = Query(default="en", pattern="^(en|hi|gu)$"),
        city: str | None = Query(default=None, min_length=1, max_length=80, examples=["surat"],
                                 description="City name, slug or GeoNames id. Use this OR lat+lon"),
        state: str | None = Query(default=None, min_length=1, max_length=60, description="With `city`: pick the place in this state"),
        lat: float | None = Query(default=None, ge=-90, le=90, description="Latitude for local sunrise. Use with `lon` instead of `city`"),
        lon: float | None = Query(default=None, ge=-180, le=180, description="Longitude for local sunrise. Use with `lat` instead of `city`"),
        timezone: str | None = Query(default=None, max_length=64,
                                     description="IANA timezone for lat+lon (default Asia/Kolkata). With `city` the city's own timezone is used"),
        svc: PanchangService = Depends(get_service)):
    """Return geocentric sidereal positions (Panchang convention) at local sunrise of the reference location."""
    try:
        timezone, lat, lon, _ = _rashifal_place(svc, city, state, lat, lon, timezone)
        zone = ZoneInfo(timezone)
        day = date_ or datetime.now(zone).date()
        _check_timezone_plausible(zone, day, lon)
        svc.check_date(day)
        return generate_transits(svc.adapter, day, timezone, lang, lat, lon)
    except (ValueError, KeyError) as exc:
        raise ServiceError("INVALID_REQUEST", str(exc), 422) from exc


@internal.get("/panchang", tags=["Panchang"], summary="Panchang for a day, by city or by coordinates",
              responses={400: {"description": "`DATE_OUT_OF_SUPPORTED_RANGE` / `INVALID_TIMEZONE`"}})
def panchang(date_: date | None = Query(default=None, alias="date",
                                         description="`YYYY-MM-DD`. Optional: defaults to today in the location's time zone"),
             city: str | None = Query(default=None, min_length=1, max_length=80, examples=["surat"],
                                      description="City name, slug, GeoNames id or id. Use this OR lat+lon"),
             state: str | None = Query(default=None, min_length=1, max_length=60, examples=["Rajasthan"],
                                       description="With `city`: pick the place in this state (for same-named cities)"),
             lat: float | None = Query(default=None, ge=-90, le=90, examples=[23.0225],
                                       description="Latitude. Use with `lon` instead of `city`"),
             lon: float | None = Query(default=None, ge=-180, le=180, examples=[72.5714],
                                       description="Longitude. Use with `lat` instead of `city`"),
             tz: str = Query(default="Asia/Kolkata", max_length=64,
                             description="IANA time zone. Only used with lat+lon"),
             elevation: float = Query(default=0.0, ge=-500, le=9000,
                                      description="Metres above sea level. Only used with lat+lon"),
             profile: str = Query(default="gujarati", max_length=40,
                                  description="Calculation profile: `gujarati` or `north_indian`"),
             refresh: bool = Query(default=False, description="City form only: recalculate and overwrite the stored record"),
             svc: PanchangService = Depends(get_service)):
    """Panchang for one day, by city name or by coordinates.

    city  = name, slug, GeoNames id or id (optionally with `state` to pick between same-named places):
            stored result is returned if present, else calculated and stored (source "cache" / "calculated").
    lat+lon = calculated for exactly that point, not stored (source "calculated-not-stored");
            `tz` (IANA, default Asia/Kolkata) and `elevation` (metres) apply to this form only.
    `date` defaults to today in the location's time zone.

    Response: `source` is `cache`, `calculated` or `calculated-not-stored`; `data` holds `location`, `calendar`
    (vara, paksha, tithi, nakshatra, yoga, karana, masa, samvat, season), `sun`, `moon` and `timings`
    (Rahu, Yamaganda, Gulika, Abhijit, Brahma, Dur Muhurta, Choghadiya, Hora, Varjyam, Amrit Kaal)."""
    by_coords = lat is not None or lon is not None
    if by_coords and (lat is None or lon is None):
        raise ServiceError("INVALID_REQUEST", "lat and lon must be given together", 422)
    if by_coords == (city is not None):
        raise ServiceError("INVALID_REQUEST", "give either city or lat+lon", 422)
    if by_coords:
        loc = svc.adhoc_location(lat, lon, tz, elevation)
        day = date_ or datetime.now(ZoneInfo(tz)).date()
        svc.check_date(day)
        doc = svc.calculate_document(loc, day, svc.resolve_profile(profile))
        return encode({"source": "calculated-not-stored", "data": doc})
    if date_ is None:
        date_ = datetime.now(ZoneInfo(svc.resolve_location(city, state)["timezone"])).date()
    doc, source = svc.get_or_calculate(city, date_, profile, refresh=refresh, state=state)
    return encode({"source": source, "data": doc})


@internal.get("/panchang/month", tags=["Panchang"], summary="Calendar view of one month (compact, stored days)")
def panchang_month(tasks: BackgroundTasks,
                   year: int = Query(ge=1900, le=2200, examples=[2026], description="Year"),
                   month: int = Query(ge=1, le=12, examples=[12], description="Month number"),
                   city: str = Query(min_length=1, max_length=80, examples=["surat"],
                                     description="City name, slug, GeoNames id or id"),
                   state: str | None = Query(default=None, min_length=1, max_length=60,
                                             description="Pick the place in this state (same-named cities)"),
                   profile: str = Query(default="gujarati", max_length=40, description="Calculation profile"),
                   fill: bool = Query(default=True, description="Queue a background calculation for missing days"),
                   svc: PanchangService = Depends(get_service)):
    """One entry per day with Tithi, Nakshatra, Yoga, Karana (at sunrise), sunrise, sunset and markers
    (`ekadashi`, `purnima`, `amavasya`, taken from the Tithi at sunrise).

    This call **never calculates in the request**: it returns the days already stored. If some are missing,
    `complete` is false, `missing` lists them and (with `fill=true`) a background run is queued: poll
    `statusUrl` or ask again in a minute. Pre-fill popular cities with `scripts/precompute.py` so users never wait.
    Full detail for one day: `GET /v1/panchang`."""
    loc, prof, first, last, days, missing = svc.month_view(city, year, month, profile, state)
    job_id = None
    if missing and fill:
        job_id, created = svc.fill_month(loc, prof, first, last)
        if created:
            tasks.add_task(svc.execute_run, job_id)
    return encode({
        "location": {"id": loc["_id"], "slug": loc["slug"], "name": loc["name"], "state": loc.get("state"),
                     "timezone": loc["timezone"]},
        "year": year, "month": month, "profile": {"id": prof.id, "version": prof.version},
        "complete": not missing, "missing": missing,
        "fillJobId": job_id, "statusUrl": f"/v1/runs/{job_id}" if job_id else None,
        "days": days})


@internal.post("/runs", status_code=202, tags=["Batch"], summary="Start a batch calculation for a date range")
def create_run(body: RunRequest, tasks: BackgroundTasks,
               svc: PanchangService = Depends(get_service)):
    job_id = svc.create_run(body.city, body.profile, body.startDate, body.endDate)
    tasks.add_task(svc.execute_run, job_id)
    return {"jobId": job_id, "status": "queued", "statusUrl": f"/v1/runs/{job_id}"}


@internal.get("/runs/{job_id}", tags=["Batch"], summary="Batch run progress")
def get_run(job_id: str, svc: PanchangService = Depends(get_service)):
    run = svc.repo.get_run(job_id)
    if run is None:
        raise ServiceError("UNKNOWN_JOB", "no such job", 404)
    return encode(run)
