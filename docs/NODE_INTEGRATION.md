# Node.js integration guide

How the Bhakti365 Node.js backend should call the Panchang engine. The browser never talks to the engine.

```
Browser -> Next.js (SSR/ISR + CDN) -> Node.js API -> cache -> Node store (own DB) -> Panchang engine (Python)
```

Why Node is the only caller:

- The engine token must stay secret, so it can only live on a server.
- Your Node API can keep serving data when the engine is down (cache, then its own store).
- One place to add timeouts, retries, a circuit breaker and monitoring.

---

## 1. Setup

Node 18 or newer (global `fetch`, no extra package needed).

Add to the Node project's `.env`:

```env
PANCHANG_URL=http://127.0.0.1:8000        # private address of the engine, never public
PANCHANG_TOKEN=<same value as INTERNAL_API_TOKEN in the engine .env>
PANCHANG_TIMEOUT_MS=4000
```

Start the engine (in `panchang-engine`):

```powershell
.\.venv\Scripts\python -m uvicorn app.main:create_app --factory --host 127.0.0.1 --port 8000
```

Check it from Node's machine:

```powershell
curl http://127.0.0.1:8000/health
curl -H "X-Internal-Token: <token>" "http://127.0.0.1:8000/v1/panchang?city=surat&date=2026-12-10"
```

Every `/v1/...` call needs the header `X-Internal-Token`. `/health` and `/ready` do not.

---

## 2. Endpoints you will use

| Endpoint | Use it for |
|---|---|
| `GET /v1/panchang?city=surat&date=2026-12-10` | Full details of one day (the Panchang page) |
| `GET /v1/panchang?lat=21.1959&lon=72.8302&date=2026-12-10` | Same, for any coordinates (not stored by the engine) |
| `GET /v1/panchang/month?year=2026&month=12&city=surat` | Calendar grid: compact data for every day of a month |
| `GET /v1/cities?search=raj&limit=10` | City search box (prefix search, most populous first) |
| `GET /health`, `GET /ready` | Monitoring (`/ready` returns 503 when MongoDB or the ephemeris is down) |

Parameters of `/v1/panchang`:

- `city`: name, slug or GeoNames id. Add `state=Rajasthan` when several cities share a name.
- `date`: `YYYY-MM-DD`. If missing, the engine uses today's date in the city's time zone.
- `profile`: optional, default `gujarati`.
- Give either `city`, or `lat` and `lon` together. Not both.

Supported dates: 2020-01-01 to 2035-12-31 (anything else returns `DATE_OUT_OF_SUPPORTED_RANGE`).

Speed: a stored day returns in milliseconds. A day that was never stored is calculated first (about 2 seconds) and then stored. That is why you precompute (section 7) and why Node keeps its own copy.

---

## 3. Response shapes

### 3.1 One day: `GET /v1/panchang`

```json
{
  "source": "cache",
  "data": {
    "localDate": "2026-12-10",
    "location": { "slug": "surat", "name": "Surat", "state": "Gujarat",
                  "latitude": 21.19594, "longitude": 72.83023, "timezone": "Asia/Kolkata" },
    "calendar": {
      "vara":      { "number": 4, "name": "Thursday" },
      "paksha":    "shukla",
      "tithi":     { "number": 1, "name": "Pratipada", "startsAt": "...", "endsAt": "...", "intervals": [ { "number": 1, "name": "Pratipada", "startsAt": "...", "endsAt": "..." }, { "number": 2, "name": "Dwitiya", "startsAt": "...", "endsAt": "..." } ] },
      "nakshatra": { "number": 19, "name": "Mula", "padaAtSunrise": 2, "startsAt": "...", "endsAt": "...", "intervals": [ ] },
      "yoga":      { "number": 9, "name": "Shula", "startsAt": "...", "endsAt": "...", "intervals": [ ] },
      "karana":    { "number": 2, "name": "Bava", "startsAt": "...", "endsAt": "...", "intervals": [ ] },
      "masa":      { "amanta": "Margashirsha", "purnimanta": "Margashirsha", "isAdhika": false, "primarySystem": "amanta" },
      "samvat":    { "vikramChaitradi": 2083, "vikramKartikadi": 2083, "shaka": 1948, "primarySystem": "vikram_kartikadi", "primaryYear": 2083 },
      "season":    { "ritu": "Hemanta", "ayana": "Dakshinayana" }
    },
    "sun":  { "sunrise": { "status": "available", "at": "2026-12-10T01:35:02.460000+00:00" },
              "sunset":  { "status": "available", "at": "2026-12-10T12:27:35.875000+00:00" } },
    "moon": { "moonrise": { "status": "available", "at": "..." },
              "moonset":  { "status": "available", "at": "..." } },
    "timings": [ { "type": "rahu_kaal", "segment": 6, "status": "available", "startsAt": "...", "endsAt": "..." } ],
    "warnings": []
  }
}
```

Things to know:

- **All times are UTC ISO strings** (`+00:00`). Convert to the city's `location.timezone` for display (see section 5).
- `source` is `cache` (read from the engine's database), `calculated` (calculated just now) or `calculated-not-stored` (the lat/lon form).
- **A Tithi, Nakshatra, Yoga or Karana can change during the day.** `calendar.tithi` is the one at sunrise; `intervals` lists every one that runs during the Panchang day (sunrise to next sunrise). Show all intervals, as Drik Panchang does.
- The Panchang day runs from sunrise to the next sunrise. It is not midnight to midnight.
- `sun`, `moon` and timings carry `status`. When `status` is not `available` (for example no moonset in that day), there is no `at` or `startsAt`: show "No Moonset".
- The `data` object also contains internal fields (`_id`, `profile`, `calculation`, `createdAt`, `updatedAt`). Ignore them; do not send them to the browser.

`timings[]` types:

| `type` | Extra fields | Notes |
|---|---|---|
| `rahu_kaal`, `yamaganda`, `gulika_kaal` | `segment` | One period each |
| `abhijit_muhurta` | | `status` is not `available` on Wednesday (no Abhijit) |
| `brahma_muhurta` | | |
| `dur_muhurta` | | One or two periods |
| `varjyam`, `amrit_kaal` | `nakshatra`, `ruleSet` | Zero or more periods |
| `choghadiya` | `period` (`day`/`night`), `name`, `nature` (`good`/`neutral`/`inauspicious`) | 8 day plus 8 night |
| `hora` | `period` (`day`/`night`), `planet` | 12 day plus 12 night |

### 3.2 One month: `GET /v1/panchang/month`

```json
{
  "location": { "id": "...", "slug": "surat", "name": "Surat", "state": "Gujarat", "timezone": "Asia/Kolkata" },
  "year": 2026, "month": 12,
  "profile": { "id": "gujarati", "version": "..." },
  "complete": true,
  "missing": [],
  "fillJobId": null, "statusUrl": null,
  "days": [
    { "date": "2026-12-10", "weekday": "Thursday", "paksha": "shukla",
      "tithi": { "number": 1, "name": "Pratipada" }, "nakshatra": { "number": 19, "name": "Mula" },
      "yoga": { "number": 9, "name": "Shula" }, "karana": { "number": 2, "name": "Bava" },
      "sunrise": "2026-12-10T07:05:02.460000+05:30", "sunset": "2026-12-10T17:57:35.875000+05:30",
      "markers": [] }
  ]
}
```

- Times here are already in the city's local time (with `+05:30`), unlike the day endpoint.
- `markers` can contain `ekadashi`, `purnima` or `amavasya` (from the Tithi at sunrise). This is not a festival list.
- **This endpoint never calculates during the request.** It returns the days that are stored. If some are missing, `complete` is `false`, `missing` lists the dates and the engine starts a background calculation (`fillJobId`). Show what you have and ask again later. For cities in `scripts\popular_cities.txt` the months are normally complete because of the precompute (section 7).

### 3.3 City search: `GET /v1/cities?search=raj`

```json
[ { "id": "...", "name": "Rājkot", "slug": "rajkot", "state": "Gujarat", "district": "Rajkot",
    "population": 1390640, "geonameId": 1263780, "latitude": 22.30, "longitude": 70.78, "timezone": "Asia/Kolkata" } ]
```

Save the `slug` and use it as `city` in the other calls.

### 3.4 Errors

All errors look like this:

```json
{ "error": { "code": "UNKNOWN_LOCATION", "message": "unknown city 'atlantis'" } }
```

| HTTP | `code` | What to do in Node |
|---|---|---|
| 401 | `UNAUTHORIZED` | Wrong or missing token. Fix configuration and alert. Do not retry |
| 404 | `UNKNOWN_LOCATION`, `UNKNOWN_PROFILE`, `UNKNOWN_JOB` | Return 404 to your client. Do not retry |
| 400 | `DATE_OUT_OF_SUPPORTED_RANGE`, `INVALID_TIMEZONE`, `INVALID_RANGE`, `RANGE_TOO_LARGE` | Return 400 to your client. Do not retry |
| 422 | `INVALID_REQUEST` (bad parameters) | Bug in your call. Do not retry |
| 422 | `CALCULATION_QUALITY_GATE_FAILED` | The engine refused to publish a result that failed its checks. Serve stored data if you have it, and alert |
| 5xx, timeout, connection refused | none | Engine problem: retry once, then use the fallback (section 4) |

Only 5xx, timeouts and connection errors are worth retrying.

---

## 4. Reference implementation

Three small files. Adjust names to your project. They use plain `fetch`, so there are no dependencies except what you already use for Redis and the database.

### 4.1 `src/services/panchang/client.js`: HTTP client (timeout, one retry, circuit breaker)

```js
const BASE = process.env.PANCHANG_URL;
const TOKEN = process.env.PANCHANG_TOKEN;
const TIMEOUT_MS = Number(process.env.PANCHANG_TIMEOUT_MS || 4000);

class PanchangError extends Error {
  constructor(message, { status, code, retryable }) {
    super(message);
    this.name = 'PanchangError';
    this.status = status;
    this.code = code;
    this.retryable = retryable; // true = engine/network problem, false = our request is wrong
  }
}

// Circuit breaker: after 5 engine failures in a row, stop calling it for 30 seconds.
const breaker = { failures: 0, openUntil: 0 };
const sleep = (ms) => new Promise((r) => setTimeout(r, ms));

async function request(path, params = {}) {
  if (Date.now() < breaker.openUntil) {
    throw new PanchangError('engine circuit open', { code: 'CIRCUIT_OPEN', retryable: true });
  }
  const url = new URL(path, BASE);
  for (const [k, v] of Object.entries(params)) {
    if (v !== undefined && v !== null && v !== '') url.searchParams.set(k, String(v));
  }

  let lastError;
  for (let attempt = 0; attempt < 2; attempt++) {
    try {
      const res = await fetch(url, {
        headers: { 'X-Internal-Token': TOKEN },
        signal: AbortSignal.timeout(TIMEOUT_MS),
      });
      if (res.ok) {
        breaker.failures = 0;
        return await res.json();
      }
      const body = await res.json().catch(() => ({}));
      const err = new PanchangError(body?.error?.message || res.statusText, {
        status: res.status,
        code: body?.error?.code,
        retryable: res.status >= 500,
      });
      if (!err.retryable) throw err; // our request is wrong: no retry, and the engine is healthy
      lastError = err;
    } catch (e) {
      if (e instanceof PanchangError && !e.retryable) throw e;
      lastError = e instanceof PanchangError
        ? e
        : new PanchangError(e.message, { code: 'NETWORK', retryable: true }); // timeout, refused, DNS
    }
    if (attempt === 0) await sleep(200);
  }

  breaker.failures += 1;
  if (breaker.failures >= 5) breaker.openUntil = Date.now() + 30_000;
  throw lastError;
}

module.exports = {
  PanchangError,
  getDay: (city, date, extra = {}) => request('/v1/panchang', { city, date, ...extra }),
  getDayByCoords: (lat, lon, date, extra = {}) => request('/v1/panchang', { lat, lon, date, ...extra }),
  getMonth: (city, year, month, extra = {}) => request('/v1/panchang/month', { city, year, month, ...extra }),
  searchCities: (search, limit = 10) => request('/v1/cities', { search, limit }),
};
```

### 4.2 `src/services/panchang/index.js`: cache, then your store, then the engine

`cache` is Redis (or any key-value store with `get`/`set`). `store` is a collection in **your own** database. It is the copy that keeps the site working when the engine is down. Both are shown as small interfaces; plug in your own.

```js
const client = require('./client');

// cache: { get(key) -> object|null, set(key, object, ttlSeconds) }   (Redis)
// store: { get(key) -> object|null, put(key, object) }                 (your MongoDB/SQL table "panchang_days")
const { cache, store } = require('./storage');

const DAY = 24 * 3600;

function ttlForDate(date) {
  // Past and future days do not change. Today gets a short TTL.
  const today = new Date().toISOString().slice(0, 10);
  return date === today ? 3600 : DAY;
}

async function getDay(city, date) {
  const key = `panchang:day:${city}:${date}`;

  const hot = await cache.get(key);
  if (hot) return { data: hot, source: 'cache' };

  const saved = await store.get(key);
  if (saved) {
    await cache.set(key, saved, ttlForDate(date));
    return { data: saved, source: 'store' };
  }

  try {
    const res = await client.getDay(city, date);            // engine (may take ~2 s for a never-stored day)
    await store.put(key, res.data);
    await cache.set(key, res.data, ttlForDate(date));
    return { data: res.data, source: 'engine' };
  } catch (err) {
    if (err instanceof client.PanchangError && !err.retryable) throw err;   // bad request: pass it on
    const unavailable = new Error('Panchang is temporarily unavailable');
    unavailable.status = 503;
    unavailable.code = 'PANCHANG_UNAVAILABLE';
    throw unavailable;                                       // never invent data
  }
}

async function getMonth(city, year, month) {
  const key = `panchang:month:${city}:${year}-${month}`;
  const hot = await cache.get(key);
  if (hot) return hot;
  try {
    const res = await client.getMonth(city, year, month);
    // A complete month can be cached for a day. A partial one only for a minute, so it fills in soon.
    await cache.set(key, res, res.complete ? DAY : 60);
    if (res.complete) await store.put(key, res);
    return res;
  } catch (err) {
    const saved = await store.get(key);
    if (saved) return saved;
    throw err;
  }
}

module.exports = { getDay, getMonth, searchCities: client.searchCities };
```

Order of fallbacks, from fastest to last resort: Redis, your database, the engine, then a clear "unavailable" message. Do not show guessed or old-year data in place of missing data.

### 4.3 `src/routes/panchang.js`: Express routes

```js
const express = require('express');
const panchang = require('../services/panchang');
const { formatDay } = require('../services/panchang/format');

const router = express.Router();
const DATE_RE = /^\d{4}-\d{2}-\d{2}$/;
const CITY_RE = /^[\p{L}\p{N} .'-]{1,80}$/u;

function fail(res, err) {
  const status = err.status || 500;
  res.status(status).json({ error: { code: err.code || 'INTERNAL_ERROR', message: err.message } });
}

// GET /api/panchang?city=surat&date=2026-12-10   (date optional: engine uses today in the city's time zone)
router.get('/panchang', async (req, res) => {
  const { city, date } = req.query;
  if (!city || !CITY_RE.test(city)) return res.status(400).json({ error: { code: 'INVALID_CITY' } });
  if (date && !DATE_RE.test(date)) return res.status(400).json({ error: { code: 'INVALID_DATE' } });
  try {
    const day = date || new Date().toLocaleDateString('en-CA', { timeZone: 'Asia/Kolkata' }); // YYYY-MM-DD
    const { data, source } = await panchang.getDay(city.toLowerCase(), day);
    res.set('Cache-Control', 'public, max-age=300, stale-while-revalidate=3600'); // lets the CDN cache it
    res.json({ source, ...formatDay(data) });
  } catch (err) { fail(res, err); }
});

// GET /api/panchang/month?city=surat&year=2026&month=12
router.get('/panchang/month', async (req, res) => {
  const { city } = req.query;
  const year = Number(req.query.year), month = Number(req.query.month);
  if (!city || !CITY_RE.test(city) || !Number.isInteger(year) || !(month >= 1 && month <= 12)) {
    return res.status(400).json({ error: { code: 'INVALID_REQUEST' } });
  }
  try {
    res.set('Cache-Control', 'public, max-age=300, stale-while-revalidate=3600');
    res.json(await panchang.getMonth(city.toLowerCase(), year, month));
  } catch (err) { fail(res, err); }
});

// GET /api/cities?search=raj
router.get('/cities', async (req, res) => {
  try { res.json(await panchang.searchCities(String(req.query.search || '').slice(0, 60))); }
  catch (err) { fail(res, err); }
});

module.exports = router;
```

Mount it with `app.use('/api', require('./routes/panchang'))`.

---

## 5. Time zones and formatting

The day endpoint returns UTC. Convert with `Intl`, using `data.location.timezone`. Do not add 5:30 by hand.

`src/services/panchang/format.js`:

```js
function hm(iso, tz) {
  return new Intl.DateTimeFormat('en-IN', { timeZone: tz, hour: 'numeric', minute: '2-digit', hour12: true })
    .format(new Date(iso));                      // "6:39 am"
}

// Sun/moon events: status is "available" only when the event happens.
const evt = (e, tz, missingText) => (e?.status === 'available' ? hm(e.at, tz) : missingText);
const span = (t, tz) => `${hm(t.startsAt, tz)} to ${hm(t.endsAt, tz)}`;

function formatDay(d) {
  const tz = d.location.timezone;
  const cal = d.calendar;
  const timing = (type) => d.timings.filter((t) => t.type === type && t.status === 'available');
  const angas = (a) => a.intervals.map((i) => ({ number: i.number, name: i.name, endsAt: hm(i.endsAt, tz) }));

  return {
    date: d.localDate,
    city: d.location.name,
    state: d.location.state,
    weekday: cal.vara.name,
    paksha: cal.paksha,
    tithi: angas(cal.tithi),
    nakshatra: angas(cal.nakshatra),
    yoga: angas(cal.yoga),
    karana: angas(cal.karana),
    month: { amanta: cal.masa.amanta, purnimanta: cal.masa.purnimanta, isAdhika: cal.masa.isAdhika },
    samvat: { vikram: cal.samvat.vikramKartikadi, shaka: cal.samvat.shaka },
    season: cal.season,
    sunrise: evt(d.sun.sunrise, tz, '-'),
    sunset: evt(d.sun.sunset, tz, '-'),
    moonrise: evt(d.moon.moonrise, tz, 'No Moonrise'),
    moonset: evt(d.moon.moonset, tz, 'No Moonset'),
    rahuKaal: timing('rahu_kaal').map((t) => span(t, tz)),
    yamaganda: timing('yamaganda').map((t) => span(t, tz)),
    gulika: timing('gulika_kaal').map((t) => span(t, tz)),
    abhijit: timing('abhijit_muhurta').map((t) => span(t, tz)),       // empty on Wednesday
    brahmaMuhurta: timing('brahma_muhurta').map((t) => span(t, tz)),
    durMuhurta: timing('dur_muhurta').map((t) => span(t, tz)),
    varjyam: timing('varjyam').map((t) => span(t, tz)),
    amritKaal: timing('amrit_kaal').map((t) => span(t, tz)),
    choghadiya: ['day', 'night'].map((p) => ({
      period: p,
      slots: timing('choghadiya').filter((t) => t.period === p)
        .map((t) => ({ name: t.name, nature: t.nature, time: span(t, tz) })),
    })),
    hora: timing('hora').map((t) => ({ period: t.period, planet: t.planet, time: span(t, tz) })),
  };
}

module.exports = { formatDay, hm };
```

Notes:

- Tithi, Nakshatra, Yoga and Karana are lists. The last item usually ends after the next sunrise (`endsAt` can be on the next day). Add the date when `endsAt` falls on another day, as Drik Panchang does ("Dwitiya upto 5:52 am, Dec 11").
- Use `location.timezone` from the response, even though today every city is `Asia/Kolkata`.
- The date shown to the user is `localDate`, not the date of a UTC time.

---

## 6. Next.js side

- Call **your Node API** from Next.js, never the engine. Use server-side fetching, so the page is HTML for SEO.
- Day page: `fetch(`${API}/api/panchang?city=surat&date=2026-12-10`, { next: { revalidate: 300 } })`. Panchang data does not change during the day, so a 5 to 60 minute revalidate is plenty. With the `Cache-Control` header above, a CDN in front also absorbs traffic.
- If Node returns 503 `PANCHANG_UNAVAILABLE`, render a friendly "Panchang is being updated, please try again shortly" message and do not cache that page.
- City search box: call `/api/cities?search=...` after the user types 2 or more letters, with a short debounce.
- Month calendar: one call to `/api/panchang/month` per month shown; show a loading state when `complete` is `false` and call again after a minute.

---

## 7. Keeping the engine filled (so users never wait)

The engine stores every day it calculates. Fill it ahead of time from the engine machine:

```powershell
# Nightly (Windows Task Scheduler): the next 90 days for the popular cities. Only new days are calculated.
.\.venv\Scripts\python -I scripts\precompute.py

# One-time or occasional: whole years (default 2025, 2026, 2027). Safe to stop and run again.
.\.venv\Scripts\python -I scripts\sync_years.py
```

The city list is `scripts\popular_cities.txt` (one name per line, or `name@state`). Add the cities your site shows. Details are in the README.

A city that is not in the precomputed list still works: the first request calculates the day (about 2 seconds) and stores it, so the second request is fast.

Optional warm-up in Node: after a deployment or at night, call `getMonth` for your top cities for the current and next month so your Redis and database copies are ready.

---

## 8. Production checklist

- [ ] Engine on a private network or localhost only. Never exposed to the internet.
- [ ] `PANCHANG_TOKEN` is long and random, stored in the server environment, and different per environment. Rotate it when people leave. (Change `INTERNAL_API_TOKEN` in the engine `.env`, restart the engine, then change the Node variable.)
- [ ] Node timeout 3 to 5 seconds, one retry on 5xx or network errors only, circuit breaker (as in `client.js`).
- [ ] Node keeps its own copy of every day it serves (`store`), so an engine or MongoDB outage does not break pages already seen.
- [ ] Past and future days cached for a long time, today for a short time.
- [ ] Validate `city` and `date` in Node before forwarding. Never pass raw user input as a URL path.
- [ ] Do not send engine internals (`_id`, `profile`, `calculation`) to the browser. `formatDay` already drops them.
- [ ] Monitoring: engine `/ready` (503 means MongoDB or the ephemeris is down), Node's count of `engine` versus `cache`/`store` responses, and alerts when `PANCHANG_UNAVAILABLE` appears.
- [ ] The precompute job runs nightly and its exit code is watched (exit code 1 means some day failed).
- [ ] Show the credit that the engine's place names come from GeoNames (CC BY 4.0): see `THIRD_PARTY_NOTICES.md`.

---

## 9. Quick test from Node

```js
// test-panchang.js   run with: node test-panchang.js
require('dotenv').config();
const client = require('./src/services/panchang/client');
const { formatDay } = require('./src/services/panchang/format');

(async () => {
  const res = await client.getDay('surat', '2026-12-10');
  console.log(res.source, formatDay(res.data));
  const month = await client.getMonth('surat', 2026, 12);
  console.log('month complete:', month.complete, 'days:', month.days.length);
})().catch((e) => { console.error(e.code || e.name, e.message); process.exit(1); });
```

If you see `UNAUTHORIZED`, the token differs from the engine's `.env`. `NETWORK` means the engine is not running or `PANCHANG_URL` is wrong.
