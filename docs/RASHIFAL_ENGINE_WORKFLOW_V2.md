# Rashifal Engine Workflow V2

**Status:** Implementation specification — not production approval  
**Scope:** Daily and weekly, Moon-sign-based Vedic Gochar Rashifal  
**Repository:** `parthiv-vasundhara-product/panchang-engine`  
**Target branch:** `feature/rashifal-engine-v1`

> This document upgrades the original workflow into an implementation and validation specification. It does not claim that astrological interpretations are scientifically validated. Astronomical positions can be tested numerically; interpretive rules and scores must be documented and reviewed by a qualified Jyotish practitioner.

---

## 1. Goals and non-goals

### 1.1 Goals

1. Produce reproducible geocentric sidereal positions for the nine Navagraha.
2. Use one explicit, versioned astronomical convention across Panchang and Rashifal, or clearly declare and test a deliberate difference.
3. Calculate Gochar houses from each of the 12 reference Moon signs using whole-sign houses.
4. Evaluate a versioned, auditable set of Jyotish rules.
5. Generate deterministic daily and weekly readings in English, Hindi and Gujarati.
6. Expose stable, documented API responses with provenance and warnings.
7. Validate calculations with independent numerical fixtures and boundary tests before production release.

### 1.2 Non-goals for V2

- Birth-chart, Lagna-based, personalized or dasha-based horoscope.
- Individual medical, legal, financial or investment advice.
- Lucky gemstones, lucky numbers, lucky colours or lucky times unless a separately reviewed rule source and product requirement are approved.
- Monthly and yearly Rashifal. These require separate period-specific specifications and are out of scope for this version.
- Claims that a score is a probability, guarantee or scientifically measured outcome.

## 2. Terminology and invariants

- **Reference Rashi:** The user's selected Chandra Rashi (Moon sign), not a computed natal chart.
- **Transit Rashi:** The sidereal sign occupied by a transiting graha at the selected reference instant.
- **Gochar house:** Whole-sign house counted from the selected Reference Rashi.
- **Reference instant:** The exact UTC instant used to calculate a daily snapshot.
- **Rulebook:** Versioned, reviewable data defining the interpretive rules and weights.
- **Score:** A deterministic product index derived from the approved rulebook; not a probability.

Invariants:

1. All internal instants are timezone-aware UTC.
2. All longitudes are normalized to `[0°, 360°)`.
3. Rashi index is an integer from 0 through 11.
4. House number is an integer from 1 through 12.
5. Nakshatra index is 0 through 26 and Pada is 1 through 4.
6. Planetary calculations use full-precision values; rounding is only for display.
7. Every result records astronomy convention, ephemeris identity, engine version and rulebook version.
8. Missing or unsupported rule data must produce an explicit warning or validation failure; never silently invent a rule.

## 3. Supported inputs and reference-time policy

### 3.1 Required request data

- `date`: ISO local calendar date, `YYYY-MM-DD`.
- `rashi`: one of the 12 supported Moon signs.
- `timezone`: IANA timezone identifier, e.g. `Asia/Kolkata`.
- `lang`: `en`, `hi` or `gu`.
- `reference_mode`: `sunrise` or `fixed_time`.

### 3.2 Sunrise mode (recommended product default)

Sunrise mode requires the geographic latitude and longitude for the requested location, in addition to timezone. Use the Panchang engine's established sunrise definition and calculation profile; do not introduce a second, subtly different sunrise algorithm in Rashifal.

- Resolve the local date and timezone.
- Calculate the local sunrise instant for that location and date.
- Convert the resulting instant to UTC.
- Calculate all planetary positions at that exact instant.
- Store the local and UTC reference timestamps in the response.
- If sunrise cannot be calculated, return a structured error or use an explicitly requested fallback. Never silently fall back to noon.

The product must decide whether Rashifal is location-specific. If the product wants one globally identical daily reading per Rashi, it must choose a fixed, published reference timezone/location or fixed UTC instant instead of calling the result sunrise-based.

### 3.3 Fixed-time mode

Fixed-time mode is useful for tests and reproducible comparisons. Require an explicit local time or UTC instant. Do not assume noon without recording that convention in metadata.

### 3.4 Timezone and date edge cases

- Reject invalid IANA timezone identifiers.
- Handle daylight-saving gaps and folds explicitly for zones that observe DST.
- Do not assume every local day is exactly 24 hours.
- Define behaviour for polar locations where sunrise may not occur; return `REFERENCE_TIME_UNAVAILABLE` unless an approved fallback is configured.
- Never use the server's local timezone implicitly.

## 4. Astronomy and ephemeris contract

### 4.1 Single source of calculation truth

Use the repository's existing Skyfield + JPL DE440s adapter as the primary production calculation implementation unless a documented engineering decision changes it. Rashifal must call the shared astronomy service/adapter; it must not instantiate a second independent ephemeris stack per request.

The existing Panchang `drik-v1` convention contains empirical offsets fitted to a limited Drik Panchang sample. Do not automatically assume it is a universal astronomical standard. The project must explicitly decide whether Rashifal uses:

- the same `drik-v1` convention for product consistency; or
- the `astronomical` convention for unadjusted apparent positions.

Record the decision, its rationale, supported date/location range and convention version. Do not mix results from these conventions in one comparison.

### 4.2 Required convention metadata

Every calculation must be traceable to:

- Ephemeris name and exact file identity (SHA-256).
- Astronomy adapter version.
- Convention name and version.
- Ayanamsha name and implementation version.
- Nutation/aberration and apparent/geometric position settings.
- Geocentric/topocentric setting.
- Node mode: mean or true.
- Reference UTC instant.
- Time scale and conversion method used by the library.

The current product convention is geocentric. Do not use the user's city coordinates to calculate topocentric planetary longitudes unless a separately versioned product requirement explicitly calls for it. Coordinates are used for sunrise reference-time calculation.

### 4.3 Nine graha

Calculate:

1. Sun
2. Moon
3. Mars
4. Mercury
5. Jupiter
6. Venus
7. Saturn
8. Rahu
9. Ketu

For the seven physical grahas, calculate geocentric apparent ecliptic longitude using the selected adapter convention. Calculate longitudinal speed using a documented numerical or ephemeris-native method.

For lunar nodes:
- Select either mean node or true node as a product-wide convention.
- Never compare mean-node output to a true-node reference as if they were identical.
- If Ketu is defined as exactly opposite Rahu, set `ketu = (rahu + 180°) mod 360°` and document that convention.
- Do not apply independent Rahu/Ketu scoring deltas without an approved node-pair rule; otherwise the two opposite nodes can double-count or cancel the same signal.

### 4.4 Rashi calculation

For longitude `L` in degrees:

```text
normalized = L mod 360
rashi_index = floor(normalized / 30)
degree_in_rashi = normalized - (rashi_index * 30)
```

Rashi indices:

| Index | Rashi |
|---:|---|
| 0 | Mesha (Aries) |
| 1 | Vrishabha (Taurus) |
| 2 | Mithuna (Gemini) |
| 3 | Karka (Cancer) |
| 4 | Simha (Leo) |
| 5 | Kanya (Virgo) |
| 6 | Tula (Libra) |
| 7 | Vrishchika (Scorpio) |
| 8 | Dhanu (Sagittarius) |
| 9 | Makara (Capricorn) |
| 10 | Kumbha (Aquarius) |
| 11 | Meena (Pisces) |

Use unrounded longitude for sign-boundary decisions.

### 4.5 Nakshatra and Pada

A Nakshatra is exactly `13°20′ = 800 arcminutes = 40/3 degrees`. Do not use the rounded decimal `13.3333` as the divisor.

For normalized sidereal Moon longitude `L`:

```text
nakshatra_span = 40 / 3 degrees
nakshatra_index = floor(L / nakshatra_span)       # 0..26
position_in_nakshatra = L - nakshatra_index * nakshatra_span
pada = floor(position_in_nakshatra / (10 / 3 degrees)) + 1  # 1..4
```

Use full-precision longitude. Validate the 27 names, order, Pada and boundary behaviour against fixtures. If a product later needs Abhijit or another special convention, define it separately; do not silently alter the 27-Nakshatra index.

### 4.6 Retrograde

- Derive direct/retrograde from signed longitudinal speed using a documented threshold around zero.
- Avoid classifying a planet as retrograde because of floating-point noise near a station.
- Return `motion` as `direct`, `retrograde` or `stationary` when the speed is within the configured station threshold.
- Node motion follows the selected node calculation convention; do not apply physical-planet assumptions blindly.
- Retrograde status must only influence interpretation if the approved rulebook defines that effect.

### 4.7 Combustion and dignity

These are derived Jyotish properties, not astronomy-engine outputs.

- Implement combustion using a versioned table of graha-specific angular limits and a documented longitude/separation convention.
- Implement exaltation, debilitation, own sign and Moolatrikona using a reviewed canonical data table.
- Do not infer dignity from a generic planet/house weight.
- Record the source and reviewer approval for each rule table.
- Do not implement partial/retrograde-adjusted combustion variants until the chosen tradition and rule are explicitly approved.

## 5. Rashi and Gochar house mapping

Use whole-sign houses from the requested Reference Rashi.

```text
house = ((transit_rashi_index - reference_rashi_index + 12) % 12) + 1
```

The mapping is valid for all 12 × 12 combinations. Add exhaustive tests.

Example for Kanya/Virgo (index 5):
- Tula/Libra = 2nd house.
- Vrishchika/Scorpio = 3rd house.
- Dhanu/Sagittarius = 4th house.
- Meena/Pisces = 7th house.

Do not describe this as a Lagna-based chart. This is Moon-sign Gochar only.

## 6. Jyotish rule engine

### 6.1 Rule-engine design

Rules must be declarative, versioned and testable. Avoid scattering interpretation conditions throughout Python functions.

Each rule should define at least:

- `rule_id`
- `rulebook_version`
- `source/tradition`
- `review_status` and reviewer
- applicable graha
- applicable Gochar house(s), sign(s), aspect or condition
- domain(s): love, career, health, money, overall
- effect: favourable, challenging, neutral or mixed
- weight or bounded contribution
- priority/interaction policy
- required data fields
- language/content keys for explanation

### 6.2 Minimum rule families to model

The architecture should be capable of representing:

1. Gochar house effects from Chandra Rashi.
2. Graha Drishti, including special aspects where the selected tradition recognises them.
3. Sign dignity: exaltation, debilitation, own sign and Moolatrikona.
4. Natural planetary benefic/malefic classification.
5. Functional nature only if the product later defines a valid reference chart/Lagna; do not pretend Moon-sign-only Gochar provides Lagna lordship.
6. Retrograde and stationary conditions.
7. Combustion.
8. Relevant house lords and planetary relationships only where the rule is well-defined for the Moon-sign framework.
9. Rahu/Ketu node-pair interpretation and interaction handling.
10. Domain-specific significators, with explicit source and reviewer approval.

This list is a capability requirement, not permission to invent traditional rules. Every enabled rule must have an approved source, precise condition and test case.

### 6.3 Aspect model

Represent aspects as explicit relationships between graha and target sign/house, not as generic textual hints. Document:
- which aspects are included;
- whether aspects are sign-based or degree-based;
- special aspects for each graha;
- orb/strength treatment, if any;
- how multiple aspects combine;
- how an aspect interacts with dignity and house placement.

Do not combine incompatible aspect traditions in one rulebook.

### 6.4 Conflict resolution

When multiple rules affect the same domain:
- retain each contribution in an auditable trace;
- apply a documented aggregation policy;
- prevent duplicate application of the same underlying condition;
- handle opposing effects deterministically;
- cap each rule and the final domain result;
- never hide a conflict by silently choosing whichever rule ran last.

## 7. Scoring model

### 7.1 Product meaning

Love, Career, Health and Money scores are relative interpretive indices. They are not probabilities, guaranteed outcomes, medical assessments or financial recommendations.

### 7.2 Deterministic calculation contract

Use a configurable baseline and a normalized weighted contribution model. A recommended generic structure is:

```text
raw_domain = baseline + sum(approved_rule_contributions)
score = round(clamp(raw_domain, 0, 100))
```

However, the exact baseline, weights, caps, sign conventions and normalization must live in the versioned rulebook. They must not be selected ad hoc in code.

Before enabling production:
- define a complete contribution matrix for each domain;
- specify which grahas can affect each domain and why;
- specify how house, dignity, aspects, motion and combustion alter a contribution;
- define node-pair handling;
- define duplicate/conflicting rule handling;
- prove the advertised score range is reachable with tests;
- define score-tone thresholds with exhaustive boundary tests.

### 7.3 Explainability

Every domain response should expose an internal or diagnostic `score_breakdown` containing:
- baseline;
- applied rule IDs;
- graha and house involved;
- each signed contribution;
- any cap/normalization;
- final score;
- rulebook version.

Public API may expose a curated `score_notes` summary while detailed traces remain internal. Do not expose unsupported claims as factual explanations.

### 7.4 Tone thresholds

Define thresholds in one versioned configuration and test every boundary. The labels (e.g. challenging, mixed, steady, favourable, strong) are product language, not classical Jyotish categories. Ensure the actual score distribution can reach every advertised band; do not choose thresholds without evaluating test fixtures.

## 8. Daily Rashifal generation

For each requested Reference Rashi:

1. Resolve reference instant according to Section 3.
2. Calculate the nine graha positions once for that instant.
3. Map each graha to transit Rashi and whole-sign Gochar house.
4. Calculate Nakshatra/Pada for Moon.
5. Evaluate approved rulebook conditions.
6. Calculate domain scores and score traces.
7. Select key highlights from the strongest, non-duplicated rule contributions.
8. Generate language-specific text from reviewed content templates.
9. Validate prose against structured data.
10. Return data with provenance, warnings and version identifiers.

Daily content should state the applicable date, timezone and reference convention. If a graha changes sign after the reference instant, the reading remains a snapshot at the declared instant; optionally return a `transit_events` note if event-time calculation is implemented and verified.

## 9. Weekly Rashifal generation

Weekly means a clearly defined local calendar week, Monday 00:00 through the next Monday 00:00 in the requested timezone, unless the product deliberately chooses another convention.

For each of the seven local dates:
1. Resolve that date's reference instant using the selected daily policy.
2. Calculate that day's transits.
3. Evaluate the same rulebook version.
4. Preserve daily domain scores and significant transit events.

Weekly aggregation must not be a bare arithmetic mean without a documented product rule. Define and version:
- daily weighting (equal weights or another justified policy);
- treatment of missing sunrise/reference instants;
- treatment of major sign-ingress days;
- handling of short-lived Moon transits versus slow-moving grahas;
- weekly overall score formula;
- score-tone derivation;
- narrative highlight selection.

Return both the weekly summary and the seven daily records. Weekly prose must be consistent with the underlying daily records. If the aggregation policy has not been approved, label weekly output experimental and do not claim production readiness.

## 10. Narrative and localization

- Generate text from reviewed templates keyed by rule IDs and domain/tone.
- Keep calculations and copy separate.
- Support `en`, `hi`, `gu` with translation review.
- Do not let an LLM invent planetary placements, scores or Jyotish rules.
- If an LLM is later used for stylistic rewriting, pass validated structured facts and require a post-generation consistency check.
- Avoid deterministic repetition by maintaining a reviewed template library; do not introduce random text that harms reproducibility.
- Health text must state it is general wellbeing content, not diagnosis or treatment.
- Money text must not recommend specific investments, securities or transactions.
- Never claim a planet is favourable in prose when the applied rule trace marks the relevant effect as challenging.
- Every factual statement about a transit in the reading must match the response's structured transit data.

## 11. API contract

All Rashifal endpoints inherit the existing internal authentication policy. Do not expose internal endpoints publicly without a separate security review.

### 11.1 Daily

```http
GET /v1/rashifal/daily?rashi=virgo&date=2026-12-11&lang=en&timezone=Asia/Kolkata&reference_mode=sunrise&latitude=23.0225&longitude=72.5714
```

Coordinates are required for sunrise mode unless a validated location ID resolves them. For fixed-time mode, require an explicit reference time or documented fixed instant.

### 11.2 Weekly

```http
GET /v1/rashifal/weekly?rashi=virgo&date=2026-12-11&lang=en&timezone=Asia/Kolkata&reference_mode=sunrise&latitude=23.0225&longitude=72.5714
```

The supplied date identifies the local week containing that date.

### 11.3 Transit diagnostic

```http
GET /v1/rashifal/transits?date=2026-12-11&timezone=Asia/Kolkata&reference_time=2026-12-11T06:45:00%2B05:30
```

This endpoint is for diagnostic/reference use. It must clearly return the exact UTC instant and convention used.

### 11.4 Response envelope

The exact casing should follow the repository's established API style. Required logical fields:

```json
{
  "data": {
    "rashi": "virgo",
    "date": "2026-12-11",
    "period": "daily",
    "reference": {
      "mode": "sunrise",
      "timezone": "Asia/Kolkata",
      "local_datetime": "2026-12-11T06:45:00+05:30",
      "utc_datetime": "2026-12-11T01:15:00Z"
    },
    "transits": [],
    "domains": {
      "love": { "score": 50, "tone": "steady", "reading": "", "score_notes": [] },
      "career": { "score": 50, "tone": "steady", "reading": "", "score_notes": [] },
      "health": { "score": 50, "tone": "steady", "reading": "", "score_notes": [] },
      "money": { "score": 50, "tone": "steady", "reading": "", "score_notes": [] }
    },
    "overall": { "score": 50, "tone": "steady", "reading": "" }
  },
  "meta": {
    "api_version": "v1",
    "engine_version": "rashifal-x.y.z",
    "rulebook_version": "gochar-x.y.z",
    "astronomy_convention": "drik-v1",
    "astronomy_convention_version": "1",
    "ephemeris": "de440s",
    "ephemeris_sha256": "..."
  },
  "warnings": []
}
```

The example values are illustrative schema placeholders, not verified predictions. The implementation must use actual calculated values and must not return hard-coded sample positions.

### 11.5 Error handling

Return stable machine-readable errors for:
- invalid Rashi/language/date/timezone;
- missing coordinates for sunrise mode;
- invalid latitude/longitude;
- unavailable sunrise;
- date outside ephemeris coverage;
- missing ephemeris file;
- unsupported rulebook version;
- astronomy calculation failure.

Never silently substitute another date, timezone, location, node mode or reference time.

## 12. Cache and persistence

Cache key must include every input that can change the result:

- local date and period;
- Rashi;
- language (if translated payload is cached);
- timezone;
- latitude/longitude or canonical location ID;
- reference mode and exact reference instant policy;
- astronomy convention and version;
- ephemeris file hash;
- engine version;
- rulebook version;
- API schema version.

Use the repository's existing persistence/cache architecture. Do not introduce Redis or a new database dependency without a separate decision. Cache expiry must not outlive a relevant version change. Include a cache invalidation strategy when astronomy or rulebook versions are bumped.

## 13. Testing and acceptance gates

### 13.1 Unit tests

- Rashi index at 0°, 30°, 360° and values immediately on either side.
- Nakshatra and Pada at every boundary and wrap-around.
- All 144 Reference Rashi × Transit Rashi house mappings.
- Retrograde/direct/stationary threshold behaviour.
- Mean/true node mode separation.
- Dignity and combustion table boundaries.
- Rule priority, duplicate suppression and conflicting contributions.
- Score bounds and every tone threshold boundary.
- Weekly local-week boundaries, timezone/DST behaviour and missing-day policy.
- English/Hindi/Gujarati schema and required content keys.

### 13.2 Real ephemeris integration tests

Mocked adapter tests are useful for rule logic but do not validate the actual ephemeris implementation.

Add integration tests that:
- load the actual DE440s file used by the application;
- calculate fixed UTC instants;
- verify all required body targets exist;
- validate longitudes, speeds, ayanamsha and node calculations;
- verify output remains deterministic for the same file and configuration;
- fail clearly when ephemeris data is absent.

### 13.3 Independent numerical fixtures

Maintain a checked-in fixture dataset with:
- exact UTC instant;
- location only where required by reference-time calculation;
- source and retrieval date;
- ephemeris and ayanamsha convention;
- apparent/geometric and geocentric/topocentric settings;
- mean/true node setting;
- reference longitude and speed;
- reference Nakshatra/Pada;
- tolerance and reason for that tolerance.

Compare like with like. Drik Panchang display values are a product reference and may use display conventions or empirical adjustments; an independent ephemeris such as Swiss Ephemeris is a separate numerical cross-check. Do not label one as the other's ground truth without matching conventions.

Use a test matrix with:
- ordinary dates across multiple years;
- all 12 sign placements;
- Sun/Moon and other graha sign ingresses;
- retrograde stations and direction changes;
- Nakshatra/Pada boundaries;
- year boundaries and leap days;
- supported ephemeris coverage edges.

Set tolerances only after matching conventions and recording source precision. Do not claim arcsecond-level accuracy if the reference does not support it.

### 13.4 Rulebook validation

A qualified Jyotish reviewer must sign off on:
- chosen tradition and source references;
- Gochar house effects;
- Drishti model;
- dignity and combustion rules;
- retrograde treatment;
- node-pair treatment;
- domain significators;
- score weights and tone thresholds;
- sample readings in all supported languages.

Record reviewer, date and approved rulebook version. Without this review, keep the engine labelled experimental.

### 13.5 CI requirements

CI should run:
1. formatting/lint checks used by the repository;
2. unit tests;
3. API tests;
4. real ephemeris integration tests in a job that provisions the pinned DE440s file;
5. Panchang regression tests;
6. Rashifal fixture comparison tests.

A green mocked unit-test job alone is not a production acceptance gate.

## 14. Observability and operational safety

Log:
- request/correlation ID;
- engine, rulebook and astronomy versions;
- reference instant and timezone;
- calculation duration;
- cache hit/miss;
- structured failure code.

Do not log internal tokens or secrets. Avoid storing unnecessary user location data. Validate coordinates and rate-limit endpoints according to the service's existing policy.

Expose a readiness failure if required ephemeris assets or rulebook data are unavailable. Health and readiness checks must not trigger expensive full Rashifal calculations.

## 15. Rollout plan

### Phase A — specification and convention decision
- Approve reference-time policy.
- Approve astronomy convention and node mode.
- Define fixture format and independent reference sources.
- Obtain Jyotish reviewer for the rulebook.

### Phase B — astronomy correctness
- Reuse shared adapter/service.
- Align Panchang and Rashifal conventions or document the intentional difference.
- Add real DE440s integration tests.
- Resolve all material numerical discrepancies.

### Phase C — Gochar and rulebook
- Implement and test all 12 × 9 house mappings.
- Add only reviewed rules.
- Add auditable score breakdowns and deterministic thresholds.

### Phase D — daily and weekly
- Implement location-aware daily reference instant.
- Implement weekly local-calendar period and documented aggregation.
- Verify narrative/data consistency in all languages.

### Phase E — release readiness
- Run full Panchang and Rashifal CI.
- Complete reference comparison across the test matrix.
- Obtain rulebook sign-off.
- Review API security, performance and cache invalidation.
- Release behind a feature flag; monitor before general availability.

## 16. Definition of done

The V2 engine is not production-ready until all of the following are true:

- [ ] Astronomy convention is explicit, versioned and shared consistently with Panchang or intentionally documented.
- [ ] Actual DE440s integration tests pass.
- [ ] Independent numerical fixtures pass within justified tolerances.
- [ ] Mean/true node convention is explicit and consistently tested.
- [ ] Rashi, Nakshatra, Pada and house boundary tests pass.
- [ ] All 144 whole-sign house mappings pass.
- [ ] Rulebook has sources, version, reviewer and approval.
- [ ] Scoring range and tone thresholds are reachable and exhaustively tested.
- [ ] Rahu/Ketu and duplicate-rule interactions are controlled.
- [ ] Daily reference-time and location behaviour are explicit.
- [ ] Weekly aggregation is documented and tested.
- [ ] English, Hindi and Gujarati content passes schema and factual consistency checks.
- [ ] Full Panchang regression suite passes.
- [ ] API authentication, validation, observability and cache invalidation are reviewed.
- [ ] Release is approved by the project owner.

Until these gates pass, the API must identify itself as experimental and must not be marketed as a verified or authoritative prediction engine.

---

## 17. Key engineering decisions still requiring owner approval

Do not guess these decisions in code:

1. **Daily reference policy:** sunrise at the user's selected location, or one fixed global reference instant?
2. **Astronomy convention:** shared Panchang `drik-v1`, or the adapter's `astronomical` convention?
3. **Lunar node mode:** mean Rahu/Ketu or true Rahu/Ketu?
4. **Jyotish tradition:** which documented source/tradition governs Gochar, Drishti, dignity, combustion and retrograde rules?
5. **Weekly aggregation:** equal daily weighting or a reviewed event-weighted method?
6. **Location model:** city/location ID from the existing repository, or explicit coordinates?

These decisions affect results and must be settled before production implementation.
