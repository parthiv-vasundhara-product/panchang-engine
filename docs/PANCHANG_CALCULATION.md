# How We Calculate Panchang Data

This document describes how `panchang-engine` (v1.2.0) computes one day's Panchang. It is derived from the source code; file references are given so each rule can be checked.

**Principle:** the engine *calculates* from astronomy; MongoDB only stores and serves results. No Swiss Ephemeris / AGPL code is used.

---

## 1. Pipeline overview

```
request (city or lat/lon, date, profile)
   │
   ▼
PanchangService.get_or_calculate            app/services/panchang_service.py
   │  check date range → resolve profile → resolve location → cache lookup
   ▼
compute_daily                               app/domain/daily_panchang.py
   │  1. Sunrise / sunset / moonrise / moonset
   │  2. Vara
   │  3. Tithi, Nakshatra, Yoga, Karana (intervals across the day)
   │  4. Sunrise/sunset-based timings (Rahu Kaal, Choghadiya, Hora, ...)
   │  5. Nakshatra-based windows (Varjyam, Amrit Kaal)
   │  6. Masa, Samvat, Ritu, Ayana
   ▼
check_daily  (quality gate)                 app/domain/quality.py
   ▼
build_document (adds profile, versions, input hash)   app/services/document.py
   ▼
store in MongoDB → return
```

If the quality gate fails, the result is **not published** (HTTP 422 `CALCULATION_QUALITY_GATE_FAILED`).

---

## 2. Astronomy layer (`app/astronomy/`)

| Item | Choice |
|---|---|
| Library | Skyfield (MIT) |
| Ephemeris | JPL **DE440s** (public domain), valid 1849-12-26 … 2150-01-22 |
| Validated range | 2020-01-01 … 2035-12-31 (configurable via `SUPPORTED_START/END`) |
| Ayanamsha | **Lahiri (Chitrapaksha)**, own implementation |
| Zodiac | Sidereal (nirayana) |

### 2.1 Sidereal longitude

For the Sun and Moon:

1. Observe the body from Earth, **apparent** position, ecliptic longitude of date.
2. Subtract the ayanamsha:

```
sidereal_lon = (true_tropical_lon − ayanamsha − body_correction) mod 360°
```

### 2.2 Lahiri ayanamsha (`ayanamsha.py`)

```
mean_ayanamsha = 23.245524743°  at JD 2435553.5 TT (= 1956-03-21 00:00; the code comment's "1956-09-22" is wrong)
               + (p_A(t) − p_A(t0)) / 3600
```

`p_A` is the IAU 2006 (P03) accumulated general precession in longitude (5th-degree polynomial in Julian centuries from J2000).

### 2.3 Calculation conventions (`ephemeris.py`, `CONVENTIONS`)

Two conventions exist; **`drik-v1` is the default** (env `PANCHANG_CONVENTION`).

| Setting | `drik-v1` (default) | `astronomical` |
|---|---|---|
| Nutation in ayanamsha | no | yes |
| Ayanamsha offset | +24.4″ | 0 |
| Sun longitude offset | 0 | 0 |
| Moon longitude offset | −20″ (i.e. Moon +20″) | 0 |
| Moonrise/set horizon | 0° (Moon centre, geometric horizon) | −34′ refraction, 0.25° upper-limb radius |
| Moon event window | sunrise → next sunrise | civil day (midnight → midnight) |

`drik-v1` is an **empirical compatibility convention**, not part of the standard Lahiri definition. It is derived from Drik Panchang (11 city-days, 43 Tithi/Karana/Yoga/Nakshatra end times, 2025–2030, 6 cities). The derivation is reproducible: `validation/fit_drik_offsets.py` refits the offsets from the baseline (no nutation, no offsets) using **calibration samples only** and checks them on **holdout samples** it never fitted on. Current result: the calibration-only fit gives ayanamsha offset +23.6″ and Moon offset −16.0″ (shipped: +24.4″ / −20.0″), and all holdout residuals lie in the expected +0..+65 s window (Drik shows truncated minutes). Each stored record carries the convention name, version and parameters. Sample size is still small: re-verify before relying on it elsewhere.

### 2.4 Sunrise and sunset

Computed with Skyfield's `almanac.risings_and_settings` for the observer's latitude, longitude and elevation (WGS84):

- **Sun:** upper limb (radius 0.2666°), standard refraction → horizon −34′. Solved to ±0.5 s.
- **Moon:** topocentric, horizon/radius per the convention above.

Times are handled in UTC internally and converted to the location's **IANA timezone** only for display (`atLocal`).

---

## 3. The Panchang day

A Panchang day runs **sunrise → next sunrise** (`day_assignment = local_sunrise`).

- The local calendar date selects the day; sunrise is the first rise inside that local date, next sunrise the first rise in the following local date.
- If either sunrise is missing (e.g. polar regions) the sunrise-based Panchang is **not computed** and a warning is returned.
- If sunset is missing, timings are skipped with a warning (and the quality gate fails).

---

## 4. Vara (weekday)

Taken from the local calendar date: Monday = 1 … Sunday = 7. (It is the weekday of the date whose sunrise starts the day.)

---

## 5. The four Angas (`app/domain/angas.py`)

Each is a fixed slice of an angle that grows monotonically with time:

| Anga | Angle | Slice width | Count |
|---|---|---|---|
| **Tithi** | Moon − Sun (mod 360°) | 12° | 30 |
| **Karana** | Moon − Sun (mod 360°) | 6° | 60 (half-tithi) |
| **Nakshatra** | Moon sidereal longitude | 13°20′ (360/27) | 27 |
| **Yoga** | Sun + Moon (mod 360°) | 13°20′ | 27 |

```
index = floor(angle / width)
```

- **Tithi names:** 1–14 Pratipada … Chaturdashi; 15 = Purnima (Shukla), 30 = Amavasya (Krishna). Paksha is Shukla for 1–15, Krishna for 16–30.
- **Karana names:** position 0 = Kimstughna (fixed); 1–56 = the 7 movable karanas (Bava, Balava, Kaulava, Taitila, Gara, Vanija, Vishti) cycling; 57–59 = Shakuni, Chatushpada, Naga (fixed).
- **Nakshatra pada:** `floor((angle mod 13°20′) / 3°20′) + 1`, reported for the instant of sunrise.
- 27 Nakshatra and 27 Yoga names are fixed lists (Ashwini … Revati; Vishkambha … Vaidhriti).

### 5.1 Exact start / end times

For the segment in force at an instant:

1. Compute the angle, find its index, derive `start_target` and `end_target` angles.
2. **Coarse scan:** evaluate the angle every 1 hour (up to 4 days) in one vectorised call. One hour moves the angle < 0.7°, so a crossing cannot be skipped. Uses a signed angular difference in (−180°, 180°].
3. **Bisection** between the bracketing hours until the interval is ≤ 1 ms.

`start_target` is searched backward from the instant; `end_target` forward.

### 5.2 What is reported for a day

For each Anga, `segments_between(sunrise, next_sunrise)` returns **all** segments overlapping the day, in order:

- `atSunrise` — the segment active at sunrise (this is the Anga "of the day").
- `intervals` — every segment in the day with exact start/end times.

The Paksha comes from the Tithi at sunrise.

---

## 6. Month, year, season (`app/domain/masa.py`, rule set `masa-v1`)

### 6.1 Lunar month (Masa)

1. Find the **new moon** that starts the current lunar month and the next one (Moon−Sun elongation crossing 0°): hourly scan in a ±84 h window around a mean-rate guess (12.1907°/day), then bisection. The window must bracket exactly one crossing.
2. A month runs **new moon → new moon** (Amanta).
   Every **sankranti** (sidereal solar ingress, 6-hour scan + bisection) strictly inside the month is found explicitly and stored with the decision (`masa.sankrantis`, `masa.decision`).
3. The Sun's sidereal rashi (1 = Mesha … 12 = Meena) at the starting new moon is `r0`.
4. **Name** comes from the rashi at the *starting* new moon: `name_index = r0 mod 12` (Meena → Chaitra, Mesha → Vaishakha, …).
5. **Adhika:** zero sankrantis inside the month (`NO_SANKRANTI_ADHIKA`). It shares its name with the following Nija month. Tests confirm this agrees with the older endpoint-rashi test for every month 2024–2027.
6. **Kshaya possible:** two or more sankrantis (`MULTIPLE_SANKRANTIS_KSHAYA_POSSIBLE`). Naming rules need expert approval, so the service **refuses to publish** these days: HTTP 422 `UNSUPPORTED_CALENDAR_CASE`. No month 2020–2035 triggers it.

### 6.2 Amanta vs Purnimanta

- **Amanta:** the month as computed above.
- **Purnimanta:** Shukla paksha uses the same Amanta month. In a regular month, Krishna paksha uses the next Amanta month. **Exception:** Krishna paksha within an Adhika Amanta month retains that Adhika month label; it must not switch early to the following Nija month with the same name. Regression coverage includes Adhika Jyeshtha on 2026-06-14 (Drik Gujarati Panchang, New Delhi).

Both are always returned; the profile decides which is primary.

### 6.3 Samvat

From the start date of the Amanta month and its name index:

```
vikramChaitradi = year + 57   (year + 56 for Pausha..Phalguna months that start in Jan–Mar)
vikramKartikadi = vikramChaitradi          if month is Kartika or later (index ≥ 7)
                = vikramChaitradi − 1      otherwise      (Gujarati year starts at Kartika)
shaka           = vikramChaitradi − 135
```

### 6.4 Ritu and Ayana

Evaluated at sunrise:

- Every field names its basis in the output (`rituBasis`, `drikRituBasis`, `ayanaBasis`). Boundaries are lower-inclusive. Both profiles return both Ritu values; `drikRitu` is the one matching Drik/Prokerala.
- **Ritu (sidereal):** 60° seasons of the sidereal Sun, shifted by 30° so Meena+Mesha = Vasanta.
- **Drik Ritu (`drikRitu`):** same, but using the **tropical** Sun (Vasanta = 330°–30°), as Drik/Prokerala display it.
- **Ayana:** Uttarayana when the sidereal Sun is in 270°–90°, otherwise Dakshinayana.

---

## 7. Sunrise/sunset-derived timings (`app/timings/timings.py`, rule set `standard-v4`)

These need no ephemeris, only sunrise, sunset and next sunrise. All rules sit in lookup tables so a reviewer can check them in one place. Weekday index: Monday = 0 … Sunday = 6.

| Timing | Rule |
|---|---|
| **Rahu Kaal** | Day (sunrise→sunset) split in 8 equal parts; part per weekday Mon..Sun = `2,7,5,6,4,3,8` |
| **Yamaganda** | Same 8-part split; `4,3,2,1,7,6,5` |
| **Gulika Kaal** | Same 8-part split; `6,5,4,3,2,1,7` |
| **Abhijit Muhurta** | 8th of 15 equal day muhurtas (centred on local noon); **not given on Wednesday** |
| **Dur Muhurta** | Specific day (sunrise→sunset) or night (sunset→next sunrise) muhurta numbers out of 15, per weekday (table `DUR_MUHURTA`) |
| **Brahma Muhurta** | Night (sunset→next sunrise) ÷ 15 = `m`; window is `sunrise − 2m` → `sunrise − m` (varies with season, as Drik does) |
| **Choghadiya** | 8 day slots + 8 night slots of equal length. Day uses cycle `Udveg, Chal, Labh, Amrit, Kaal, Shubh, Rog` starting at index `[3,6,2,5,1,4,0]` by weekday. Night uses a **different** cycle `Shubh, Amrit, Chal, Rog, Kaal, Labh, Udveg` starting at `[2,4,6,1,3,5,0]`. Each tagged good / neutral / inauspicious |
| **Hora** | 12 day + 12 night equal parts, one continuous planetary cycle `Sun, Venus, Mercury, Moon, Saturn, Jupiter, Mars`, starting with the weekday lord (night continues the cycle at +12) |

Day/night parts are *unequal in clock time* (they are fractions of the actual day/night length), which is why the values shift through the year.

---

## 8. Nakshatra-based windows (`app/timings/nakshatra_muhurtas.py`, `nakshatra-muhurta-v1`)

**Varjyam** and **Amrit Kaal** depend on the Nakshatra, not the clock:

```
nakshatra_length = ends_at − starts_at           (real length, not a fixed 60 ghatis)
start = starts_at + nakshatra_length × (table[nakshatra] / 60)
end   = start + nakshatra_length / 15            (4 ghatis)
```

`VARJYAM_START` and `AMRIT_START` hold the ghati (of 60) per nakshatra. Three entries deviate from the common printed table to match Prokerala (Ardra Varjyam 21, Hasta Varjyam 21, Hasta Amrit Kaal 45).

Because a window can fall in a nakshatra that began before sunrise, nakshatra segments are computed from **30 hours before sunrise** and every window that overlaps the sunrise→next-sunrise day is kept.

---

## 9. Profiles (`app/rules/profiles/*.toml`)

Profiles are versioned data, validated at startup (fail closed on anything unsupported).

| Profile | Primary month system | Samvat primary |
|---|---|---|
| `gujarati` (default) | Amanta | Vikram Kartikadi |
| `north_indian` | Purnimanta | Vikram Chaitradi |

Both use: Drik system, Lahiri sidereal ayanamsha, `local_sunrise` day assignment, IANA timezones. The profile changes which month system / samvat is presented as primary; the underlying astronomy is identical.

---

## 10. Quality gate (`app/domain/quality.py`)

A result is rejected if any of these hold. The basic checks come first; the deeper invariants then run against the adapter:

- Sunrise or sunset unavailable; result incomplete.
- `sunrise >= next_sunrise`.
- For each of Tithi, Nakshatra, Yoga, Karana: no intervals; first interval does not contain sunrise; last interval ends before next sunrise; any gap > 5 s between consecutive intervals.
- Timings or Masa missing.
- Invalid or unparsable UTC/local event times; sunrise < sunset < next sunrise violated.
- Any interval, or timing, whose start is not before its end.
- `atSunrise` not identical to the first interval.
- Month not containing sunrise.
- Tithi, Karana, Nakshatra, Yoga, Pada and Paksha **recomputed from the Sun/Moon longitudes at sunrise** and compared with the stored values; longitudes must be finite and within [0, 360).

---

## 11. Stored document and reproducibility (`app/services/document.py`)

Each record stores the profile snapshot, engine name/version, ephemeris, and an **input hash** (SHA-256 over date, lat/lon/timezone, elevation, profile, engine version, ephemeris, Skyfield version and tzdata version). Cache lookups key on location, date, profile id/version and the stored `engineVersion`. The engine version/cache identity includes the convention name and convention version (for example, `1.2.0+drik-v1@1` or `1.2.0+astronomical@1`), so switching `PANCHANG_CONVENTION` or its version cannot serve records from another convention. The record also stores convention name/version/parameters, SHA-256 of the ephemeris file and the rule-set versions (masa, timings, nakshatra-muhurta), all included in `inputHash`. Changing a rule set or convention parameter still requires bumping `ENGINE_VERSION` (or `CONVENTION_VERSIONS`).

A built-in self-test checks Holi 2025 in Ahmedabad (Friday, Purnima at sunrise, Phalguna, quality gate passes).

---

## 12. Known limits

- `drik-v1` offsets are empirical (see §2.3); only 2025–2030 / 6 cities sampled.
- Kshaya months are detected and **not published** (no naming rules approved).
- Festival dates are not calculated (only tithi markers); that needs a separate versioned rule module.
- A Panchang day's month/year label follows the sunrise: e.g. Gudi Padwa 2026 is 19 March, but Ahmedabad sunrise is before that day's new moon, so the Chaitra/Vikram 2083 label starts on 20 March.
- Rule sets (`masa-v1`, `standard-v4`, `nakshatra-muhurta-v1`) are marked as needing approval by a Panchang domain expert.
- No sunrise-based output for locations with no sunrise on the date.
- Validated range is 2020–2035, narrower than the ephemeris's 1849–2150.

## 13. How results are validated

Scripts in `validation/` compare output against Drik Panchang, Prokerala, NOAA solar calculations and moon-phase/moon-event references (`compare_drik*.py`, `compare_prokerala*.py`, `noaa_sun.py`, `run_validation.py`). Unit tests live in `tests/`.

- `validation/residuals.py` writes `validation/reports/residuals.md`: signed residuals per metric. Neutral astronomical references (timeanddate; `astronomical` convention) are kept separate from the Drik-compatibility comparison (`drik-v1`).
- `validation/fit_drik_offsets.py` writes `validation/reports/drik_fit.md`: calibration/holdout fit of the Drik offsets.
- `tests/test_boundaries.py`: one millisecond either side of every anga kind's boundary, 0°/360° wraparound, DST days, date-line zones, polar no-sunrise, high elevation. `tests/test_masa.py`: sankranti trail, Gudi Padwa / Gujarati New Year / Gregorian-year-boundary Samvat checks, all six Ritu and both Ayana boundaries.
