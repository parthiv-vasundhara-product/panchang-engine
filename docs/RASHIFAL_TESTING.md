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

The daily reference instant is 12:00 local time on the requested date. Weekly output aggregates Monday through Sunday using the arithmetic mean of seven daily scores. Houses
are whole-sign houses counted from the requested natal Moon sign. The API is
not a birth-chart/personalized horoscope.

## Astronomy convention

- Geocentric apparent ecliptic longitudes from JPL DE440s / Skyfield.
- Lahiri true ayanamsha (mean Lahiri plus IAU 2000B nutation).
- Rahu/Ketu use the mean lunar node; Ketu is exactly 180 degrees from Rahu.
- Retrograde is estimated from a centred 24-hour longitude difference.
- The existing Panchang `drik-v1` fitted offsets are not applied to these transits.

This is a prototype convention, not yet externally validated. Compare longitudes,
Rashi boundaries, node convention and retrograde flags with an agreed reference
before relying on generated interpretations.

## Interpretation and score limits

`gochar-experimental-1.0.0` is an explicit, deterministic heuristic ruleset.
Its house/graha weights and text tiers are provisional, not a fully authoritative
classical Jyotish system. Scores are relative indices, not probabilities. Health
text is general wellbeing language and is not diagnosis or treatment advice.
Financial text is not investment advice.

The lucky colour, lucky number, gemstone and lucky time fields from commercial
horoscope APIs are deliberately omitted: they are not calculated by this engine.

## Validation before production

1. Run `python -m pytest -q tests/test_rashifal_rules.py tests/test_rashifal_api.py`.
2. Run the complete existing test suite and Panchang Drik comparison suite.
3. Compare nine graha sidereal longitudes with a trusted reference at fixed UTC
   instants, including dates near sign ingresses and retrograde stations.
4. Decide whether mean or true nodes are required by the product's chosen
   Jyotish convention; do not mix them between comparison datasets.
5. Have a qualified Jyotish reviewer approve the house/graha rules and language.
6. Version any astronomy or interpretation rule change.

No third-party Rashifal API is called. No Rashifal data is persisted in MongoDB
in this prototype; results are generated deterministically on request.
