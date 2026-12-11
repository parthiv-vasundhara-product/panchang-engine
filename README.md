# Panchang Engine

Self-hosted Panchang calculation service for India. The engine **calculates**; MongoDB only **stores and serves** results.

- Astronomy: Skyfield (MIT) + JPL DE440s ephemeris (public domain). **No Swiss Ephemeris / AGPL code.**
- Ayanamsha: Lahiri, implemented in `app/astronomy/ayanamsha.py`.
- API: FastAPI (private, internal token). Storage: MongoDB (`pymongo`), one database: `panchang_engine`.
- Status: **beta** (see [Status and limits](#status-and-limits)). Version 1.2.0.

## Contents

1. [How a request flows](#how-a-request-flows)
   (and [using it from your website](#using-it-from-your-website))
2. [How a day is calculated](#how-a-day-is-calculated)
3. [Setup](#setup)
4. [Run](#run)
5. [API](#api)
6. [Database](#database)
7. [Importing cities (GeoNames)](#importing-cities-geonames)
8. [Validation workflow](#validation-workflow)
9. [Tests](#tests)
10. [Release checklist](#release-checklist)
11. [Status and limits](#status-and-limits)
12. [Project layout](#project-layout)

## How a request flows

```
Your website / Node backend  --(X-Internal-Token)-->  GET /v1/panchang
                                                          |
              +-------------------------------------------+------------------------------+
              | city (name / slug / GeoNames id)                       | lat + lon        |
              v                                                        v                  |
   resolve place in `locations`                              build an ad-hoc location     |
              |                                                        |                  |
   stored in `panchang_daily`?  --yes--> return it ("cache")           |                  |
              | no                                                     |                  |
              v                                                        v                  |
   calculate  ->  quality gate  ->  store  ->  return        calculate -> quality gate -> return
              ("calculated")                                           ("calculated-not-stored")
```

- One calculation per unique city + date + profile + engine version; concurrent requests for the same key wait for
  the first one, so a record is never calculated twice.
- A calculation takes about 2 seconds: **precalculate in batches** (`POST /v1/runs`), do not calculate per visitor.
- If the quality gate fails (impossible values, such as a missing sunrise or unordered intervals), nothing is stored
  and the request returns `422 CALCULATION_QUALITY_GATE_FAILED`.

## Using it from your website

```
Browser -> Next.js (SSR/ISR + CDN) -> Node.js API -> Node cache / own store -> (fallback) this engine
                                                          ^
                                nightly job: scripts\precompute.py fills the engine, Node pulls the month
```

- **Never call the engine from the browser** (the token would be public). Node is the only caller.
- **Keep the engine out of the visitor's request path.** Run `scripts\precompute.py` nightly so the next 90 days of
  the popular cities are already stored; Node reads `/v1/panchang/month` (calendar) and `/v1/panchang` (one day), caches
  the responses (Redis plus its own store) and serves stale data if the engine is down.
- Node side: 3 to 5 s timeout, one retry, a circuit breaker, and a clear "unavailable" message (never guessed data)
  when a date was never stored and the engine is down.
- Alert on engine `/ready` failures, precompute failures and Node cache hit rate.

## How a day is calculated

A Panchang day runs **sunrise to the next sunrise** in the place's time zone.

1. **Astronomy** (`app/astronomy/ephemeris.py`): Sun and Moon positions from DE440s, sunrise/sunset/moonrise/moonset
   by root finding, sidereal longitudes using Lahiri ayanamsha. The convention is `drik-v1` (default): the small
   offsets fitted to Drik Panchang (ayanamsha mean + 24.4", Moon +20", Moon horizon 0, window sunrise to next sunrise).
   `PANCHANG_CONVENTION=astronomical` switches to the plain astronomical convention.
2. **Angas** (`app/domain/angas.py`): Tithi (12 degrees of Moon-Sun), Nakshatra (13 deg 20'), Yoga, Karana, with exact
   start/end times found by boundary crossing, plus the value at sunrise.
3. **Month and year** (`app/domain/masa.py`): Amanta and Purnimanta month, Adhika/Kshaya handling, Vikram and Shaka
   samvat, Ritu (`ritu` sidereal, `drikRitu` as Drik shows it) and Ayana.
4. **Timings** (`app/timings/timings.py`, rule set `standard-v4`): Rahu Kaal, Yamaganda, Gulika (8-part day),
   Abhijit (8th of 15 day muhurtas, none on Wednesday), Brahma Muhurta (Drik: 2/15 to 1/15 of the night before
   sunrise), Dur Muhurta, Day/Night Choghadiya, Hora.
5. **Varjyam and Amrit Kaal** (`app/timings/nakshatra_muhurtas.py`, `nakshatra-muhurta-v1`): from each Nakshatra's
   real length.
6. **Quality gate** (`app/domain/quality.py`) -> **document** (`app/services/document.py`: adds profile, engine
   version, ephemeris, input hash, timestamps) -> **store**.

Profiles (`app/rules/profiles/*.toml`): `gujarati` (default; Amanta primary, Kartikadi Vikram) and `north_indian`.
The stored record names the profile and version it was calculated with.

## Setup

```powershell
python -m venv .venv
.\.venv\Scripts\python -m pip install -r requirements-dev.txt
.\.venv\Scripts\python scripts\fetch_ephemeris.py    # downloads de440s.bsp (about 32 MB) into data\
```

Developed and tested with Python 3.14 and MongoDB 8.2.0 (the end-to-end check); other versions are untested.

## Run

```powershell
$env:INTERNAL_API_TOKEN = "<long random string>"
$env:MONGO_URI = "mongodb://localhost:27017"; $env:MONGO_DB = "panchang_engine"
.\.venv\Scripts\python -m uvicorn app.main:create_app --factory --host 127.0.0.1 --port 8000
```

Keep it **private**: bind to localhost or an internal network and let your own backend call it. On start-up the
service creates the indexes, seeds the 10 built-in cities (insert-only) and registers the profiles.

| Variable | Default | Meaning |
|---|---|---|
| `INTERNAL_API_TOKEN` | none | Required unless `ALLOW_NO_AUTH=true`; sent as `X-Internal-Token`. Put it in `.env` (read automatically); a real environment variable overrides the file |
| `ALLOW_NO_AUTH` | false | Local development only |
| `MONGO_URI` / `MONGO_DB` | `mongodb://localhost:27017` / `panchang_engine` | Storage |
| `SUPPORTED_START` / `SUPPORTED_END` | 2020-01-01 / 2035-12-31 | Validated date range (ephemeris allows 1849-2150) |
| `MAX_RANGE_DAYS` | 366 | Largest batch run |
| `PANCHANG_CONVENTION` | `drik-v1` | `drik-v1` or `astronomical` |

## API

All `/v1/*` calls need header `X-Internal-Token`. Public: `GET /health`, `GET /ready`.

| Endpoint | Purpose |
|---|---|
| `GET /v1/panchang?date=2025-03-14&city=ahmedabad[&state=Gujarat][&profile=gujarati][&refresh=true]` | By city: stored record, else calculated and stored |
| `GET /v1/panchang?date=2025-03-14&lat=23.0225&lon=72.5714[&tz=Asia/Kolkata][&elevation=0]` | By coordinates: calculated, **not stored** |
| `GET /v1/panchang/month?year=2026&month=12&city=surat[&state=][&profile=][&fill=true]` | Calendar grid: compact stored days (Tithi, Nakshatra, Yoga, Karana at sunrise, sunrise, sunset, `ekadashi`/`purnima`/`amavasya` markers). **Never calculates in the request**; missing days are listed and queued in the background |
| `POST /v1/runs` / `GET /v1/runs/{jobId}` | Batch-calculate a date range for one city (max 366 days), poll progress |
| `GET /v1/cities?search=raj&limit=20` | City search: prefix match, most populous first |
| `GET /v1/profiles`, `GET /v1/selftest` | Profiles, known-answer check (Holi 2025, Ahmedabad) |

**`/v1/panchang` rules**

- Give **either** `city` **or** `lat`+`lon`; anything else returns `422 INVALID_REQUEST`.
- `city` accepts a name (case-insensitive), slug (`rajkot`, `rajkot-rajasthan`), GeoNames id or ObjectId string.
  A name without `state` picks the most populous place with that name; add `state` to choose another.
- `date` defaults to today in the location's time zone. Dates outside the validated range return `400`.
- Response: `{"source": "cache" | "calculated" | "calculated-not-stored", "data": {...}}`.

```powershell
curl -H "X-Internal-Token: $env:INTERNAL_API_TOKEN" "http://127.0.0.1:8000/v1/panchang?date=2025-03-14&city=ahmedabad"
curl -H "X-Internal-Token: $env:INTERNAL_API_TOKEN" "http://127.0.0.1:8000/v1/panchang?date=2025-03-14&lat=23.0225&lon=72.5714"
```

**`data` fields**: `location`, `localDate`, `profile`, `calculation` (engine, version, ephemeris, input hash),
`dayStartAt`/`dayEndAt`, `calendar` (`vara`, `paksha`, `tithi`, `nakshatra`, `yoga`, `karana`, `masa`, `samvat`,
`season`; each anga has `atSunrise` and `intervals` with start/end times), `sun` and `moon` events, `timings`
(`rahu_kaal`, `yamaganda`, `gulika_kaal`, `abhijit_muhurta`, `brahma_muhurta`, `dur_muhurta`, `choghadiya`, `hora`,
`varjyam`, `amrit_kaal`), `warnings`, `createdAt`, `updatedAt`.

- A moonrise or moonset that falls outside the sunrise-to-sunrise day comes back as `status: "unavailable"`; show
  "No Moonset" (Drik does the same).
- Errors: `{"error": {"code", "message"}}`. Codes: `UNAUTHORIZED` 401, `UNKNOWN_LOCATION`/`UNKNOWN_PROFILE`/
  `UNKNOWN_JOB` 404, `DATE_OUT_OF_SUPPORTED_RANGE`/`INVALID_TIMEZONE`/`INVALID_RANGE`/`RANGE_TOO_LARGE` 400,
  `INVALID_REQUEST` 422, `CALCULATION_QUALITY_GATE_FAILED` 422, `INTERNAL_ERROR` 500 (details stay in the log).

## Database

One database, `panchang_engine`. `_id` is the default MongoDB ObjectId everywhere (serialised as 24-character hex in
the API); `createdAt` and `updatedAt` exist on every document.

| Collection | Holds | Key / indexes |
|---|---|---|
| `locations` | Places: name, slug, state, district, GeoJSON `coordinates`, timezone, population, `geonameId`, `searchNames` | unique `slug`; unique sparse `geonameId`; `2dsphere` on coordinates; search index |
| `calculation_profiles` | Rule profiles and their settings | unique (`id`, `version`) |
| `panchang_daily` | One finished Panchang per place + date + profile + engine version | unique `uq_location_date_profile_engine` |
| `calculation_runs` | Batch-run progress and errors | unique `jobId` |

## Precomputing days

```powershell
.\.venv\Scripts\python -I scripts\precompute.py                          # popular cities (scripts\popular_cities.txt), today + 90 days
.\.venv\Scripts\python -I scripts\precompute.py --days 366 --workers 4   # a year, 4 processes
.\.venv\Scripts\python -I scripts\precompute.py --cities "Surat,Rajkot@Rajasthan" --from 2026-12-01 --days 31
```

- Days already stored are skipped, so it is safe to run every night (Windows Task Scheduler or cron).
- About 2 seconds per new day per process: 40 cities x 90 days is about 2 hours on one process, 30 minutes on four.
- The first lines list each city it resolved (name, state); check them. A name without `@state` takes the most
  populous place with that name. Exit code 1 if any day failed or a city was unknown.
- `GET /v1/panchang/month` queues a background run for a month with missing days (one run at a time per city and
  month), so a visitor's first request for an uncached month shows partial data and the rest appears shortly after.

## Syncing whole years (manual)

`scripts\sync_years.py` stores whole years for the popular cities. You start it yourself; nothing runs it for you.

```powershell
.\.venv\Scripts\python -I scripts\sync_years.py --dry-run     # count stored and missing days, calculate nothing
.\.venv\Scripts\python -I scripts\sync_years.py               # 2025, 2026, 2027 (default)
.\.venv\Scripts\python -I scripts\sync_years.py --years 2026 --cities "Surat,Rajkot" --workers 2
```

- Stop with Ctrl+C and start again any time: stored days are skipped, so it continues where it stopped.
- It prints a `PROGRESS` line every 30 seconds (`--every N` to change): days stored out of the total, percent, speed and time left, plus one line each time a city-year finishes. The estimate is rough for the first minute or two. 40 cities x 3 years is about 44,000 days, roughly 12 hours with 4 workers.
- Settings (`MONGO_URI`, `MONGO_DB`, `INTERNAL_API_TOKEN`) are read from `.env`, so no environment variables need to be set by hand.

## Importing cities (GeoNames)

About 547,000 inhabited places in India (CC BY 4.0). Download `IN.zip` (unzip to `IN.txt`), `admin1CodesASCII.txt`
and `admin2Codes.txt` from https://download.geonames.org/export/dump/ into `data\geonames\`, then:

```powershell
.\.venv\Scripts\python -I scripts\import_geonames.py      # about 3 minutes
```

- Safe to re-run: existing slugs, ObjectIds and `createdAt` never change.
- The most populous place with a given name gets the plain slug (`rajkot`); others become `<name>-<state>`, then
  `<name>-<state>-<district>`, then `<name>-<geonameId>`.
- The 10 built-in cities (Ahmedabad, Dwarka, Somnath, Mumbai, Delhi, Varanasi, Kolkata, Chennai, Bengaluru, Guwahati)
  keep their ObjectIds and slugs and take GeoNames coordinates.
- Every place uses time zone `Asia/Kolkata`. Show "Place data © GeoNames (CC BY 4.0)" on your site; see
  `THIRD_PARTY_NOTICES.md`.

## Validation workflow

Reference sources used to check the engine: **Drik Panchang** (read by hand through Chrome, because it blocks automated
requests), **Prokerala**, timeanddate (moon phases) and the NOAA sun algorithm. Nothing is copied from them into the
engine; they are only compared against. All scripts are in `validation\`; run from the project folder.

| Step | Command | What it checks |
|---|---|---|
| Everything at once | `.\.venv\Scripts\python validation\run_all_comparisons.py` | All steps below (about 25 minutes); writes `validation\reference\all_comparisons_report.txt` |
| Drik, 11 city-days | `validation\compare_drik.py [drik-v1\|astronomical]` | Names and end times against `reference\drik_panchang_samples.json` |
| Drik, 5 new cities | `validation\compare_drik_all.py` | Sun/Moon times, Brahma, Rahu, Anga ends, month, samvat, Ritu, Yamaganda, Gulika, Abhijit, Dur Muhurta, Amrit Kalam, Varjyam |
| Drik, Choghadiya and Hora | `validation\compare_drik_choghadiya_hora.py` | 16 + 24 slots per day, Surat, 5 dates |
| Prokerala, Ujjain 22 days | `compare_prokerala_full.py`, `compare_prokerala_timings.py`, `compare_prokerala_hora_muhurta.py`, `compare_prokerala_nakshatra_muhurtas.py` | Names, months, samvat, Ritu, end times, Rahu/Yamaganda/Gulika/Abhijit/Brahma, Choghadiya, Hora, Dur Muhurta, Varjyam, Amrit Kaal |
| Prokerala, 5 new cities | `validation\compare_prokerala_cities.py` | 25 city-days |
| Internal consistency | `validation\run_years.py` and `run_validation.py` | Rules hold across 2025-2027; sunrise against NOAA |

Method: pick a city and date, read the reference page once, put its values in the script (24-hour times), run, and
look at every `BAD` line. A difference is either an engine bug (fix it, add a test) or a convention difference
between sources (record it). Findings so far:

- Matches Drik on all fields it prints, within about a minute (13 city-days; Choghadiya and Hora 200 of 200 slots).
- Prokerala uses a slightly different horizon (its sunset is about 4.5 minutes earlier, sunrise about 3.7 later),
  fixed Brahma Muhurta (96 to 48 minutes before sunrise) and prints the next day's moon events; these are expected
  differences, not bugs.
- Abhijit: none on Wednesday (Drik and Prokerala); other sites print one.
- The Drik conventions (`drik-v1`) were fitted on 11 Drik city-days, so agreement on the main elements is not a fully
  independent test.

## Calculation status and cache identity

Newly generated records use `calculation.status: "quality_gate_passed"` to mean that the internal structural and astronomy invariants passed. This is **not** an independent reference-data validation or traditional Panchang-expert approval: those are explicitly recorded as `referenceValidation: "not_verified"` and `traditionalReview: "pending"`.

The cache identity now includes the astronomy convention version (for example, `1.2.0+drik-v1@1`). After deploying this change, existing daily records will miss the new cache key and be recalculated as requested or during the next precompute run. Existing records are not deleted.

## Tests

```powershell
.\.venv\Scripts\python -m pytest -q                       # full suite (includes DE440s-dependent tests)
.\.venv\Scripts\python scripts\e2e_real_mongo.py          # real MongoDB: indexes, duplicates, concurrency, ObjectIds
```

The suite covers the astronomy known answers, Anga/Masa logic, timings rules, GeoNames import, and the API against an
in-memory MongoDB (`mongomock`). `e2e_real_mongo.py` needs a MongoDB on `MONGO_URI` and uses only `panchang_engine`.

## Release checklist

Before putting the service behind your website:

1. Keep it private; call it from your own backend with a long random `INTERNAL_API_TOKEN`.
2. Production MongoDB with authentication and backups; connection string from the environment.
   Schedule `scripts\precompute.py` nightly.
3. Show the GeoNames credit; do not claim "same as Drik Panchang" or "verified" in marketing.
4. Decide Abhijit-on-Wednesday and Brahma Muhurta rules once and use them consistently on the site.
5. Show "No Moonset" when a moon event is `unavailable`.
6. Add rate limiting, monitoring and logging on your backend side.
7. Launch as **beta** with a disclaimer ("calculated times may differ by a few minutes from other almanacs") and an
   error-report link.

Not built yet: festivals, Sun/Moon sign (Rashi), Dishashool, samvatsara names, Anandadi/Tamil yoga, Chandrabalam and
Tarabalam, a Dockerfile, and the Node.js/Next.js integration.

## Status and limits

- Validated date range is 2020-2035 (`SUPPORTED_START/END`); the ephemeris allows 1849-2150.
- The rule tables (timings, Masa, profiles) have **not** been reviewed by a Panchang expert.
- The comparison sample is small (13 Drik city-days, 22 Prokerala days); other regions, years and edge cases are
  untested.
- City coordinates are GeoNames values, not independently reviewed; most villages have no population figure.
- A daily result takes about 2 seconds; precalculate in batches.

## Project layout

```
app/
  main.py                  app factory (indexes, seeding, error handlers)
  config.py                settings, engine version, ephemeris range
  api/routes.py, schemas.py   endpoints, request models
  services/                orchestration (panchang_service.py), stored document (document.py)
  astronomy/               ephemeris adapter and conventions, Lahiri ayanamsha
  domain/                  angas, masa/samvat/ritu, daily_panchang (assembly), quality gate
  timings/                 rule-based timings, Varjyam and Amrit Kaal
  rules/                   profile registry and profiles/*.toml
  persistence/repository.py   all MongoDB access
  locations.py, geonames.py   built-in cities, GeoNames parsing and slugs
scripts/                   fetch_ephemeris.py, import_geonames.py, precompute.py, sync_years.py (+ popular_cities.txt), e2e_real_mongo.py
tests/                     pytest suite
validation/                comparison scripts and reference data
data/                      de440s.bsp, geonames/ (downloaded; not in the repo)
```

Licences: see `THIRD_PARTY_NOTICES.md`.
