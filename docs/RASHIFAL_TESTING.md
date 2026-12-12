# Experimental Rashifal API (test branch)

This branch adds a first deterministic Moon-sign Gochar prototype to the Panchang
service. It is intentionally isolated from Panchang result calculation and uses
a separate astronomy convention.

## Endpoints

All endpoints below inherit the existing `X-Internal-Token` requirement.

- `GET /v1/rashifal/daily?rashi=virgo&date=2026-12-11&lang=en&timezone=Asia/Kolkata`
- `GET /v1/rashifal/weekly?rashi=virgo&date=2026-12-11&lang=en&timezone=Asia/Kolkata`
- `GET /v1/rashifal/transits?date=2026-12-11&lang=en&timezone=Asia/Kolkata`

Supported Moon signs: aries, taurus, gemini, cancer, leo, virgo, libra, scorpio,
sagittarius, capricorn, aquarius, pisces. Languages: en, hi, gu.

The daily reading covers the Panchang day: local sunrise to next sunrise at a reference location (default Ahmedabad;
optional `lat` and `lon`, given together). The window is split at every graha sign change and scored as a time-weighted
mean of constant-sign segments (see `docs/RASHIFAL_STEPS_2_TO_6.md`). Weekly output is the Monday-Sunday arithmetic mean
of seven daily scores with an overall score and reading; it is not yet a separately reviewed weekly rule system. Houses
are whole-sign houses counted from the requested natal Moon sign. The API is not a birth-chart/personalized horoscope.

## Astronomy convention

Rashifal shares the Panchang convention (`drik-v1`, version 1; see `docs/RASHIFAL_ASTRONOMY_CONSISTENCY.md`):

- Geocentric apparent ecliptic longitudes from JPL DE440s / Skyfield, no nutation.
- Mean Lahiri ayanamsha plus 24.4 arcsec (Drik's printed value, 24.240193 deg on 11 Dec 2026); Sun/Moon fitted offsets
  as in Panchang (Moon -20 arcsec). Decision: the Panchang Moon offset is kept for Rashifal, so the Moon is ~16 arcsec
  from Drik's positions page by design.
- Rahu/Ketu use the mean lunar node; Ketu is exactly 180 degrees from Rahu.
- Retrograde is from a centred 24-hour longitude difference.
- Responses report `ayanamsha`, `ayanamshaDegrees`, `convention`, `conventionVersion`, `nodeMethod`, `referenceTime`,
  and each transit includes nakshatra number/name and pada.

Validation status: compared with Drik's sidereal positions page at the page's label times on 29 Ahmedabad dates (2025-2030) plus 44 observations in six cities (incl. sign ingresses and retrograde stations): non-Moon bodies within 5 arcsec, Moon within 23 arcsec,
signs and retrograde flags matching. A ~60-66 s lag of Drik's positions page is an empirical finding, not a confirmed DeltaT effect (see `docs/RASHIFAL_ASTRONOMY_AUDIT_2.md`). This is a
regression fixture from one source and one city, not independent verification.
Compare longitudes, Rashi boundaries, node convention and retrograde flags with further references (other cities,
times, sources) before relying on generated interpretations.

## Interpretation and score limits

`gochar-experimental-3.0.0` (`app/rashifal/rules/gochar_v3.json`; v2 kept for history) is an explicit, deterministic, unreviewed heuristic
ruleset (house tables, vedha, dignity, retrograde, classical-orb combustion, graha drishti, Saturn flags). Its weights, band cutoffs and text tiers are provisional, not a fully authoritative
classical Jyotish system. Scores are relative indices, not probabilities. Health
text is general wellbeing language and is not diagnosis or treatment advice.
Financial text is not investment advice.

The lucky colour, lucky number, gemstone and lucky time fields from commercial
horoscope APIs are deliberately omitted: they are not calculated by this engine.

## Validation before production

1. Run `python -m pytest -q tests/test_rashifal_*.py` (needs `data/de440s.bsp`; CI downloads it and fails if it is missing).
2. Run the complete existing test suite and Panchang Drik comparison suite.
3. Compare nine graha sidereal longitudes with a trusted reference at fixed UTC
   instants, including dates near sign ingresses and retrograde stations.
4. Decide whether mean or true nodes are required by the product's chosen
   Jyotish convention; do not mix them between comparison datasets.
5. Have a qualified Jyotish reviewer approve the house/graha rules and language.
6. Version any astronomy or interpretation rule change.

No third-party Rashifal API is called. No Rashifal data is persisted in MongoDB
in this prototype; results are generated deterministically on request.

Design spec: `docs/RASHIFAL_ENGINE_WORKFLOW_V2.md` (kept from the earlier feature branch; some items in it are
superseded, see `docs/RASHIFAL_STEPS_2_TO_6.md`).
