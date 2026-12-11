# Independent Validation Audit: panchang-engine vs Drik Panchang

**Engine:** v1.2.0, convention `drik-v1`, profile-independent astronomy. **Date of audit:** 2026-12-11.

## 0. Scope and limits (read first)

No engine JSON or Drik data was attached to the request, so this audit uses the Drik captures **already in the repository** and re-runs the engine against them:

| Dataset | Content | Used for |
|---|---|---|
| `validation/reference/drik_panchang_samples.json` | 11 city-days (10 Indian cities, 2025-2030), transcribed from Drik pages on 2026-12-09 | sunrise, sunset, moonrise, moonset, Tithi/Karana/Yoga/Nakshatra names and end times |
| `validation/compare_drik_cities.py` | 13 city-days (Surat, Jaipur, Pune, Lucknow, Hyderabad, 2025-2027) | sunrise/sunset/moon, Brahma Muhurta, Rahu Kaal, anga end times (124 checks) |
| `validation/compare_drik_all.py` | Surat, 5 dates | month, Vikram/Shaka, Drik Ritu, Yamaganda, Gulika, Abhijit, Dur Muhurta, Amrit Kaal, Varjyam (47 checks) |

Consequences:
- **Not fully independent.** The offsets of `drik-v1` were fitted to the first dataset. Half of its days are the calibration set; the other days (the holdout) and the two later datasets were not used in the fit.
- **Drik times are whole minutes**, so no check can prove accuracy better than about 1 minute.
- **Drik was treated as a reference, not as truth.** Where it differs from the engine, the cause is classified; none of the differences was found to be a Drik error.
- **Nothing here supports a claim of complete validation.** Coverage gaps are listed in section 4.

To re-run with your own JSON/Drik data, send both and the same field-by-field comparison will be repeated.

## 1. Final assessment

**PASS WITH WARNINGS**, for the fields and range actually covered: Indian cities, IST, 2025-2030, one-minute resolution.

- No Critical or High findings.
- 1 confirmed engine defect (Medium): mislabelled Nakshatra pada on later intervals (B1).
- Several fields have little or no Drik coverage (section 4), so they are **unvalidated, not passed**.

## 2. Field-by-field result

Residual = engine minus Drik, seconds. Drik displays truncated or rounded whole minutes, so a correct value is expected within about 0..+60 s (truncation) or -30..+30 s (rounding).

| Field | n | Mean | Min | Max | Result |
|---|---|---|---|---|---|
| Sunrise / sunset | 22 (+ 13 city-days, OK) | +5.4 | -31 | +34 | Pass, see M1 |
| Moonrise / moonset | 19 | +2.6 | -22 | +28 | Pass |
| "No Moonset" cases | 3 | n/a | n/a | n/a | engine also none, pass |
| Tithi / Karana end | 22 | +27.2 | +2 | +56 | Pass |
| Yoga end | 11 | +23.8 | -1 | +63 | Pass, see M2 |
| Nakshatra end | 10 | +23.7 | -1 | +52 | Pass |
| Anga end times, 5 other dates (Tithi, Nakshatra, Yoga, Karana) | 20 | +23.1 | -9 | +58 | Pass (recomputed here; the script only used a 120 s tolerance) |
| Tithi/Nakshatra/Yoga/Karana **names** at sunrise | all samples | n/a | n/a | n/a | no name mismatch flagged |
| Rahu Kaal, Brahma Muhurta | 13 city-days | n/a | n/a | n/a | all within 90 s |
| Yamaganda, Gulika, Abhijit, Dur Muhurta, Amrit Kaal, Varjyam | Surat, 5 dates | n/a | n/a | n/a | 47/47 OK (tolerance 90 s; 180 s for Varjyam/Amrit) |
| Amanta / Purnimanta month | Surat, 5 dates | n/a | n/a | n/a | match |
| Vikram Samvat (Chaitradi), Shaka | Surat, 5 dates | n/a | n/a | n/a | match |
| Drik Ritu | Surat, 5 dates | n/a | n/a | n/a | match |

The positive mean of about +23..+27 s on Anga end times fits Drik showing truncated minutes (expected centre +30 s). Sunrise, sunset and moon events are centred near 0, which fits rounding to the nearest minute.

## 3. Mismatches and borderline items

Nothing exceeds the display tolerance by more than a few seconds.

| ID | Field | Engine vs Drik | Diff | Likely cause | Severity | Recommendation |
|---|---|---|---|---|---|---|
| M1 | Sunrise/sunset: Ahmedabad 2025-03-14 sunrise, Guwahati 2025-10-10 sunrise, Kolkata 2026-02-15 sunrise, Chennai 2026-12-09 sunset | engine within -31..+34 s | up to 4 s outside +/-30 s | Rounding to the minute, plus small city-coordinate or elevation differences between engine and Drik | Low | None. Optionally record the exact Drik coordinates in fixtures |
| M2 | Yoga end: Guwahati 2025-10-10, Ahmedabad 2030-11-02 | engine +63 s and +60 s after the displayed minute | 3 s beyond the 60 s truncation window | Rounding, or a few arcseconds of ayanamsha/Sun difference (yoga uses 2x the ayanamsha) | Low | Gather more yoga samples before touching the offsets |
| M3 | Tithi/Karana end: Ahmedabad 2025-03-14 | +56 s | within window | Truncation, near the upper limit | Info | None |
| M4 | Nakshatra end: Surat 2027-03-22 (+58 s), 2026-01-14 (+54 s) | within window | n/a | Truncation, near the upper limit | Info | None |

## 4. Engine bug versus convention

### Engine defect (confirmed)

**B1 (Medium): `padaAtSunrise` is wrong on every Nakshatra interval after the first.**
- Cause: `segments_between` evaluates each later segment 2 s after the previous boundary, so the pada stored on that interval is the pada at that segment's **start**, which is always 1. `document._interval` still labels it `padaAtSunrise`.
- Evidence (Mumbai 2025-08-16): Krittika and Rohini both report `padaAtSunrise = 1`; the pada at sunrise is 1 only for Krittika, and Rohini starts after sunrise.
- The head `nakshatra.atSunrise` value is correct, and the quality gate validates only that one.
- Fix: emit the pada only on `atSunrise`; for the other intervals either omit it or rename it `padaAtStart`. The remote branch `origin/fix/panchang-quality-gate-and-cache` has a commit "Fix Nakshatra Pada sunrise field scope" (a73fa4e) that addresses this; verify it before merging.

### Convention differences (not defects, but must be documented)

- **drik-v1 offsets** (+24.4 arcsec ayanamsha, -20 arcsec Moon, no nutation): empirical, sample size small. A calibration-only refit gave +23.6 / -16.0 arcsec, and holdout residuals stayed in the expected window.
- **Moon rise/set:** Moon centre crossing the geometric horizon (0 degrees), listed over sunrise to next sunrise, as Drik does. Other almanacs use the upper limb with refraction.
- **Sun rise/set:** upper limb with standard 34' refraction.
- **Brahma Muhurta:** Drik's night-proportional formula, not Prokerala's fixed 96 minutes.
- **Abhijit:** none on Wednesday.
- **Varjyam/Amrit Kaal tables:** three entries (Ardra Varjyam, Hasta Varjyam, Hasta Amrit Kaal) are set to match published values rather than the common printed table.
- **Month/year label at sunrise:** the label follows the sunrise-day tithi. Gudi Padwa 2026 is 19 March by festival rule, but at Ahmedabad sunrise precedes the new moon, so the engine's Chaitra/Vikram 2083 label starts on 20 March. This is the festival-vs-calendar distinction, not an error.

## 5. Not validated against Drik (do not treat as passed)

- **Nakshatra pada:** no pada value exists in any Drik capture. Only self-consistency with the Moon longitude is checked (quality gate).
- **Gujarati calendar details:** Kartikadi Vikram Samvat was never compared with a Drik Gujarati page. The 5 Surat dates compared Chaitradi only; Kartikadi differs from it from Chaitra to Ashwin (e.g. 2025-07-29, 2026-08-28, 2027-03-22).
- **Adhika and Kshaya months:** no Drik sample falls in an Adhika month. Adhika Shravana 2023 and Adhika Jyeshtha 2026 are covered only by the engine's own tests.
- **Choghadiya and Hora:** compared with Prokerala only, not Drik.
- **Daily Muhurtas** (Yamaganda, Gulika, Abhijit, Dur Muhurta, Amrit, Varjyam): one city (Surat), 5 dates. Varjyam and Amrit Kaal tables cover 27 nakshatras and only a handful were seen.
- **Rahu Kaal, Brahma Muhurta:** 13 city-days, all India.
- **Geography and time:** no non-IST zone, high latitude, high elevation, or pre-2025 / post-2030 date compared with Drik.
- **Seasons:** each city-date is a single day; no equinox, solstice or month-boundary clustering.

## 6. Recommended actions

1. **Fix B1** (pada label on later intervals) and add a regression test with a multi-interval Nakshatra day.
2. **Add Drik pada samples** (at least 10 dates, include pada 1-4) and compare.
3. **Capture Drik's Gujarati page** for 10+ dates across Chaitra-Ashwin and Kartika-Phalguna, including Gujarati New Year days, and compare Kartikadi.
4. **Capture Adhika-month dates** (e.g. Adhika Jyeshtha 2026) from Drik.
5. **Enlarge the Drik fixture set** to 60+ city-days over several years, with exact Drik coordinates; keep a frozen holdout never used for tuning.
6. **Tighten the comparison scripts:** `compare_drik_cities.py` and `compare_drik_all.py` use 90-120 s tolerances; report signed residuals as `fit_drik_offsets.py` does.
7. **Keep convention differences documented** (section 4) in the API docs so consumers can tell them from errors.
