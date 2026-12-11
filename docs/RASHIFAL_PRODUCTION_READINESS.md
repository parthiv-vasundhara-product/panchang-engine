# Rashifal production-readiness gate

Status date: 2026-12-11  
Target branch: `rashifal/step1-astronomy-consistency`  
Scope: daily and weekly Moon-sign Gochar Rashifal; English, Hindi and Gujarati.

## Current release decision

**NOT APPROVED FOR PRODUCTION.** The astronomy has a substantial Drik Panchang comparison dataset, but the scoring and narrative rules remain explicitly unreviewed heuristics. Matching planetary positions does not validate Jyotish interpretations or predictions.

Keep the feature behind an internal/controlled beta until every blocking gate below is evidenced. Do not describe the scores as verified, authoritative, probabilistic, medical, or financial advice.

## Changes applied in this hardening pass

- Drik regression tests compare at the exact timestamp printed in each reference fixture. The unsupported 69.1-second / Delta-T-shifted test assertions were removed.
- The empirical approximately 60–66-second Drik positions-page lag remains documented as an observation only; it is not applied as an engine correction.
- Daily, weekly and transit HTTP endpoints now require both latitude and longitude. The API no longer silently substitutes Ahmedabad for a caller that omitted location coordinates.
- API tests explicitly supply coordinates and cover the missing-coordinate rejection.

The lower-level Python generator retains an explicit Ahmedabad fallback for internal/test callers; production HTTP routes do not rely on it.

## Blocking gates

| Gate | Current evidence | Required before production |
|---|---|---|
| Astronomy at reference timestamps | 73 observations / 657 graha values in the audit; 69.1-second shifted assertions removed | Run current CI on this exact branch head; add independent reference source and fixtures |
| Moon convention | Panchang Moon offset intentionally retained; positions-page difference documented | Product owner must accept the documented sign-ingress timing discrepancy and verify all Panchang consumers share the intended convention |
| Retrograde stations | 18 samples around 9 stations at +/-36 hours; no dense +/-12-hour study | Add high-resolution samples around representative stations and confirm station/flag policy |
| Combustion | 170/174 Drik marker agreements; four limit differences documented | Select and document the intended Jyotish/visibility convention; obtain reviewer approval |
| Nodes | Mean Rahu/Ketu compared; true node not verified | Confirm mean-node policy is the product decision; test true node only if it will be offered |
| Sunrise/location | Coordinates required at HTTP boundary; fallback remains in low-level generator | Validate timezone against coordinates, high-latitude/no-sunrise behaviour, DST and location precision; decide whether no-sunrise fallback is acceptable |
| Weekly semantics | Monday-Sunday, equal mean of seven daily scores implemented | Obtain product approval for equal weighting and test local-week/DST boundaries |
| Jyotish rulebook | `gochar-experimental-2.0.0`, status UNREVIEWED | Qualified Jyotish reviewer must approve source tradition, houses, Drishti, dignity, combustion, retrograde, nodes, weights, score bands and sample readings |
| Scoring and narratives | Deterministic tests and three-language templates exist | Review every claim against the approved rule trace; confirm all score bands and category weights are justified |
| Localization | English/Hindi/Gujarati coverage tests exist | Human language review for all templates and cultural terminology |
| API/security | Internal token dependency exists; coordinates now required | Verify production secret rotation, rate limits, CORS/network exposure, timezone handling, error contracts and logging |
| Operations | DE440s CI download/cache configured | Verify latest CI, deploy readiness, pinned ephemeris checksum, monitoring, rollback and cache/version invalidation |

## Release checklist

- [ ] Current branch-head CI passes, including real DE440s integration and full Panchang regression suite.
- [ ] Drik fixtures are independently re-collected/reviewed at exact labelled timestamps.
- [ ] Independent ephemeris cross-check passes with matched conventions and justified tolerances.
- [ ] Retrograde-station and combustion edge cases are resolved or explicitly excluded from supported claims.
- [ ] Mean-node policy and Moon offset are approved and versioned.
- [ ] No-sunrise and timezone/location policy is approved and tested.
- [ ] Qualified Jyotish reviewer signs off on the exact ruleset version.
- [ ] English, Hindi and Gujarati content is reviewed by fluent human reviewers.
- [ ] API threat model, rate limits, secrets, observability and deployment rollback are verified.
- [ ] Product owner approves controlled release and public wording.

## API usage requirement

The HTTP endpoints below require explicit coordinates:

- `GET /v1/rashifal/daily?rashi=virgo&date=YYYY-MM-DD&lang=en&timezone=Asia/Kolkata&lat=23.0225&lon=72.5714`
- `GET /v1/rashifal/weekly?rashi=virgo&date=YYYY-MM-DD&lang=en&timezone=Asia/Kolkata&lat=23.0225&lon=72.5714`
- `GET /v1/rashifal/transits?date=YYYY-MM-DD&lang=en&timezone=Asia/Kolkata&lat=23.0225&lon=72.5714`

The caller must provide a timezone that is correct for the supplied coordinates. The API rejects missing or out-of-range coordinates rather than silently calculating for Ahmedabad.

## Release rule

A green CI run is necessary but not sufficient. Until the Jyotish rulebook and operational gates are approved, the engine remains **experimental / beta**, not production-validated.
