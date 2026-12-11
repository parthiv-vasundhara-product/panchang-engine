# Rashifal reference comparison — initial audit

Status: preliminary reference review; **not a passing validation of the branch's live Skyfield output**.

## Test case

- Civil date: 2026-12-11
- Comparison location/time zone: New Delhi / Asia-Kolkata
- Reference snapshot used by the prototype: 12:00 local time (06:30 UTC)
- Zodiac: sidereal, Lahiri / Chitrapaksha
- Positions: geocentric
- Nodes: mean Rahu, Ketu exactly opposite Rahu
- Moon sign for house mapping: Virgo

## Independent reference sources

1. Astrodienst's 2026 sidereal ephemeris identifies its data as geocentric Lahiri and says it is based on Swiss Ephemeris / JPL DE441:
   https://www.astro.com/swisseph/slae/2000/slae_2026d.pdf
2. Swiss Ephemeris documentation describes the Lahiri / Chitrapaksha convention:
   https://www.astro.com/swisseph/swisseph.htm
3. Divya Panchangam documents Swiss Ephemeris + Lahiri and an independent Sun/Moon check against NASA JPL DE421 using Skyfield:
   https://www.divyapanchangam.com/methodology
4. AstroLogics provides a time-selectable sidereal planetary-position page. Its 2026-12-11 New Delhi snapshot at 06:48:59 IST reports Sun Scorpio, Moon Sagittarius, Mars Leo, Mercury Scorpio, Jupiter Leo, Venus Libra and Saturn Pisces:
   https://www.astrologics.in/planetary-positions?date=2026-12-11&lat=28.6139&lon=77.209&time=06%3A48%3A59
5. Applied Jyotish publishes 2026-12-11 Lahiri positions and explicitly distinguishes true and mean nodes:
   https://appliedjyotish.com/current-planet-positions?date=2026-12-11

## Preliminary sign-level comparison

The user's sample Rashifal payload for Virgo states:
- Moon: Sagittarius, house 4, Purva Ashadha
- Venus: Libra, house 2
- Sun: Scorpio, house 3
- Mercury: Scorpio, house 3

The independent 2026-12-11 sidereal reference snapshot agrees with all four stated sign placements. Whole-sign houses counted from Virgo also agree:
- Libra = 2nd
- Scorpio = 3rd
- Sagittarius = 4th

The other graha signs in the independent references are Mars Leo, Jupiter Leo, Saturn Pisces, mean Rahu Capricorn and mean Ketu Cancer. For Virgo Moon, these map to houses 12, 12, 7, 5 and 11 respectively.

This is a sign/house consistency check only. It does not validate the user's third-party scores, the tone labels ("benefic"/"challenging"), or the prose.

## Important validation gap in this branch

The current Rashifal tests use a FakeAdapter. They test sign indexing, house arithmetic, output structure and route authentication, but do not execute the real Skyfield + DE440s planetary calculation against an independent numerical fixture. No GitHub Actions run/status was visible when this report was prepared.

Therefore:
- Do not mark the branch's actual nine-graha longitudes as verified yet.
- Run the branch with its real DE440s file and record exact UTC instant, ephemeris hash, ayanamsha, node method and apparent/geometric convention.
- Compare all nine longitudes and daily speeds against Swiss Ephemeris with matching flags and the same timestamp. Use a stated angular tolerance; separately assert Rashi/Nakshatra boundaries.
- Compare mean node with mean node, not true node. Applied Jyotish lists both and they differ by over a degree on this date.
- Include dates immediately before/after sign ingress and retrograde stations.

## Interpretation validation

There is no objective empirical gold standard for daily horoscope prose or category scores. A source's score such as 49/100 cannot be reproduced unless its rulebook and weighting are known.

The current `gochar-experimental-1.0.0` rule weights are provisional heuristics. They do not yet implement a complete classical Jyotish evaluation of graha drishti, sign dignity, lordship/functional beneficence, combustion, retrogression effects, or a reviewed category-specific rulebook. A qualified Jyotish reviewer should approve a versioned rulebook before the scores or descriptions are presented as validated.

Reference for a documented, rule-reviewed methodology and its stated use of BPHS/PyJHora checks:
https://www.divyapanchangam.com/methodology

## Conclusion

The four planetary sign placements in the supplied Virgo example are consistent with independent 2026-12-11 references. The new branch's real astronomy output and its interpretation/scoring system are **not yet independently validated**. Keep PR #2 in draft and do not merge it into main until numerical integration tests and rule review pass.
