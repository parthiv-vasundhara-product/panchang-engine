# Rashifal edge-case fixes

Branch: `rashifal/step1-astronomy-consistency`

This change set addresses implementation defects found in the latest code review. It does not change Panchang calculations or establish that the experimental Jyotish score rules are correct.

## Implemented

1. **DST-safe fallback window** — when sunrise is unavailable, calculate both endpoints independently as 06:00 on the requested local date and 06:00 on the next local calendar date. The elapsed UTC duration may therefore be 23 or 25 hours.
2. **Explicit reference location** — omitted coordinates continue to use the fixed Ahmedabad reference point for compatibility, but the API parameter descriptions, response metadata, and warnings disclose this. Clients should pass `lat` and `lon` for a location-specific sunrise boundary.
3. **Per-segment retrograde and combustion** — evaluate planetary motion flags and combustion at each constant-sign segment midpoint; scoring consumes those segment-specific flags. Sunrise transits remain the reference snapshot.
4. **Multiple ingress detection** — sample each graha hourly across the day and bisect every observed sign transition. This detects a crossing followed by a return even when the start and end signs match. The interval is half-open: an event at the next sunrise belongs to the next Rashifal day.
5. **Exact coordinate cache keys** — do not round latitude/longitude to four decimal places before caching.
6. **Aspect terminology and convention** — label the configured offsets as experimental Graha Drishti mapped onto whole-sign houses, not Rashi Drishti. The rulebook now explicitly records that Rahu/Ketu aspects are separate configured rays while their base-score vote is combined.

## Regression coverage added

- 23-hour fallback window across the New York spring DST transition.
- Retrograde boundary crossing and return within one sunrise window.
- Retrograde and combustion flags changing between segment midpoints.
- Distinct nearby coordinates do not share a cached day context.
- Default Ahmedabad reference location is visible in response metadata and warnings.

## Remaining limitations and release gates

- Hourly sampling can theoretically miss two or more crossings occurring inside one sample interval. This is a practical improvement, not a mathematical guarantee; targeted station-near-boundary tests should be added if the ephemeris exposes such cases.
- Ahmedabad remains the compatibility fallback when callers omit coordinates. Production clients should always send the user's selected location coordinates and timezone.
- The rulebook remains explicitly **UNREVIEWED**. A qualified Jyotish practitioner must review the house tables, dignity, aspect conventions, weights, score bands, flags and multilingual copy.
- Run the full test suite with the DE440s ephemeris and inspect the actual GitHub Actions run before requesting Claude/Drik re-validation. No CI pass is claimed by this document.
- Do not merge to `main` until astronomy regressions, API tests, the Drik re-validation, and Jyotish rule review are complete.
