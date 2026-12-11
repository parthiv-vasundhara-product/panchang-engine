# Independent audit: Rashifal engine vs Drik Panchang — 11 Dec 2026, Ahmedabad

Audited branch: `origin/feature/rashifal-engine-v1` (head `100ef15`), code read from the branch itself and executed
with the real DE440s ephemeris (not the `FakeAdapter` used by the branch's tests). Reference: Drik Panchang
"Sidereal Planetary Positions" page for Ahmedabad, read live in Chrome on 2026-12-11.

Labels used below: **[VERIFIED]** measured by me this session; **[ASSUMPTION]** inferred, not measured;
**[RECOMMENDATION]** my opinion; **[RULE REVIEW]** Jyotish interpretation, not an astronomical fact.

## 0. Limits of this audit (read first)

1. **Single instant.** Drik's page defaulted to the current clock, **15:48:20 IST (10:18:20 UTC)**. I could not
   confirm that Drik accepts other times, so the comparison is at that instant only. The branch's API uses a fixed
   **12:00 IST** snapshot; I did **not** compare the 12:00 snapshot against Drik, and I did not call the HTTP endpoints.
   I called the branch's own `AstronomyAdapter.sidereal_planetary_positions()` at 15:48:20 IST.
2. **One date.** No ingress days, retrograde stations or other years were tested.
3. Drik shows arcseconds to 2 decimals for longitude but the page clock to whole seconds; Moon moves ~0.55″/s, so
   a Moon difference of a few tens of arcseconds is within a clock-reading uncertainty of about a minute.
4. No Drik value below was estimated: every Drik number is copied from the page.
5. I did not re-check classical Jyotish texts this session; section 4 compares against the commonly cited Gochar
   tables from memory and every such item is a **[RULE REVIEW]** that a qualified reviewer must confirm.

## 1. Planetary comparison (11 Dec 2026, 15:48:20 IST)

Longitudes are sidereal Lahiri, geocentric. Difference = engine − Drik, in arcseconds. **[VERIFIED]**

| Graha | Drik (sign, d° m′ s″) | Engine (d° m′ s″) | Diff ″ | Rashi match | Nakshatra / Pada (Drik) | Nak/Pada from engine longitude | Motion (Drik / engine) |
|---|---|---|---|---|---|---|---|
| Sun | Scorpio 25°08′23.45″ | 25°08′35.42″ | +11.97 | yes | Jyeshtha 3 | Jyeshtha 3 | direct / direct |
| Moon | Sagittarius 21°08′01.33″ | 21°07′39.22″ | −22.11 | yes | Purva Ashadha 3 | Purva Ashadha 3 | direct / direct |
| Mars | Leo 11°13′08.43″ | 11°13′21.45″ | +13.02 | yes | Magha 4 | Magha 4 | direct / direct |
| Mercury | Scorpio 13°29′34.32″ | 13°29′45.34″ | +11.02 | yes | Anuradha 4 | Anuradha 4 | direct / direct |
| Jupiter | Leo 02°46′49.70″ | 02°47′03.35″ | +13.65 | yes | Magha 1 | Magha 1 | direct (+0.00) / direct (+0.0052) |
| Venus | Libra 10°45′44.39″ | 10°45′56.59″ | +12.20 | yes | Swati 2 | Swati 2 | direct / direct |
| Saturn | Pisces 13°41′27.19″ | 13°41′42.50″ | +15.31 | yes | Uttara Bhadrapada 4 | Uttara Bhadrapada 4 | direct (+0.00) / direct (+0.0008) |
| Rahu (mean) | Capricorn 29°41′24.49″ | 29°41′39.42″ | +14.93 | yes | Dhanishtha 2 | Dhanishtha 2 | retrograde −0.06 / retrograde −0.0530 |
| Ketu (mean) | Cancer 29°41′24.49″ | 29°41′39.42″ | +14.93 | yes | Ashlesha 4 | Ashlesha 4 | retrograde / retrograde |

Speeds (deg/day) agree to the 2 decimals Drik prints (Sun 1.0166 vs 1.01, Moon 11.8028 vs 11.80, Mars 0.3019 vs
0.30, Mercury 1.5344 vs 1.53, Venus 0.7687 vs 0.76).

**The branch API does not return Nakshatra or Pada** (`_format_transits` outputs longitude, rashi, house, speed,
retrograde only). The Nakshatra/Pada column above is derived by me from the engine longitude; the nakshatra
claimed in the user's sample payload ("Purva Ashadha") therefore cannot come from this engine. **[VERIFIED]**

### Why the engine is +11 to +15″ from Drik for everything except the Moon

- Engine ayanamsha = mean Lahiri **24.233442°** + nutation (+9.51″) = **24.236084°** ("Lahiri true"). **[VERIFIED]**
- Drik prints Lahiri ayanamsha **24.240193°** on its day page (instant of that value not stated). The Panchang
  `drik-v1` convention (mean + 24.4″) gives 24.240220°. Difference engine − Drik = −0.004109° = **14.8″**, which is
  the common offset in the table. **[VERIFIED arithmetic; cause is an inference]**
- After removing the 14.8″ ayanamsha difference the residuals are: Sun −2.8″, Mars −1.8″, Mercury −3.8″, Jupiter −1.1″,
  Venus −2.6″, Saturn +0.5″, Rahu/Ketu +0.1″ (within ±4″). The Moon residual is −36.9″ (≈ 67 s of Moon motion).
  I did not establish the cause of the Moon residual; it has the sign and rough size of the empirical `drik-v1` Moon
  offset used by the Panchang side. **[ASSUMPTION]**
- At the same instant the Panchang `drik-v1` adapter gives Sun −2.9″ and Moon −17.0″ versus Drik. So **one service
  currently uses two sidereal conventions** (Panchang drik-v1, Rashifal Lahiri-true) that differ by ~15″ for the Sun
  and ~5″ for the Moon. **[VERIFIED]**

## 2. Calculation settings

| Setting | Drik | Branch engine | Comparable? |
|---|---|---|---|
| Ayanamsha | Lahiri / Chitra Paksha, 24.240193° printed | Lahiri mean (own IAU-2006 polynomial) + IAU 2000B nutation = 24.236084° | Same family, **14.8″ apart** |
| Geocentric / topocentric | Geocentric: its latitude, RA and declination for 7 bodies match my geocentric apparent values to ≤0.01° / 0.01h-equivalent (e.g. Moon lat −3.06 vs −3.054, Dec −25.59 vs −25.587) | Geocentric apparent (`observe().apparent()`, ecliptic of date) | Yes. A topocentric Moon for Ahmedabad would differ by about −1313″ in longitude, so Drik is not topocentric **[VERIFIED]** |
| Lunar nodes | Mean Rahu by default (Drik offers a toggle); true node shown separately: 28°09′08.63″ Capricorn | Mean node (Meeus polynomial), Ketu = Rahu + 180° | Mean vs mean: +14.93″, same as other bodies, so the node formula matches. True node differs from mean by **1.54°** on this date — never compare across the two **[VERIFIED]** |
| Timestamp | Page clock 15:48:20 IST | API: fixed 12:00 local; my test: 15:48:20 IST | Matched only for my direct call |
| Ephemeris | Not published by Drik | Skyfield + JPL DE440s; Jupiter and Saturn from the planetary-system barycenter points (DE440s has no 599/699 bodies); Mars falls back to its barycenter | Barycenter-vs-planet-centre offset not quantified **[ASSUMPTION: negligible]** |
| Retrograde | Sign of daily speed | Sign of the 24 h central difference (±12 h) | Matches for all 9 |

## 3. Virgo (Kanya) Gochar houses (whole sign, Virgo = house 1)

| Graha | Sign (Drik) | Sign (engine) | House (Drik signs) | House (engine) | Result |
|---|---|---|---|---|---|
| Sun | Scorpio | Scorpio | 3 | 3 | PASS |
| Moon | Sagittarius | Sagittarius | 4 | 4 | PASS |
| Mars | Leo | Leo | 12 | 12 | PASS |
| Mercury | Scorpio | Scorpio | 3 | 3 | PASS |
| Jupiter | Leo | Leo | 12 | 12 | PASS |
| Venus | Libra | Libra | 2 | 2 | PASS |
| Saturn | Pisces | Pisces | 7 | 7 | PASS |
| Rahu (mean) | Capricorn | Capricorn | 5 | 5 | PASS |
| Ketu (mean) | Cancer | Cancer | 11 | 11 | PASS |

No incorrect placement found. The house formula `((sign − natal_sign) % 12) + 1` is correct. The branch
comparison report's own list (Moon 4, Venus 2, Sun 3, Mercury 3; Mars 12, Jupiter 12, Saturn 7, Rahu 5, Ketu 11) is
confirmed. **[VERIFIED]** Caveat: the Moon is 1.9° earlier at the engine's 12:00 snapshot than at 15:48; still Sagittarius.

## 4. Rashifal engine review (`app/rashifal/engine.py`, ruleset `gochar-experimental-1.0.0`)

Astronomical errors and interpretation disagreements are kept separate.

### 4a. Defects that are independent of Jyotish opinion (code / statistics) — [VERIFIED]

| # | Finding | Evidence |
|---|---|---|
| E1 | **Reachable score range is 33–67, not 30–90.** Score = 50 ± sum of weights; weight sums are love 15, career 17, health 12, money 15. The upper clamp 90 and lower clamp 30 can never trigger. | Computed from `RULES`; 2026 sweep over 12 signs × 365 days: love 37–64, career 37–66, health 41–61, money 37–64 |
| E2 | **Band thresholds do not fit that range.** "Supportive" needs ≥60 (net +10), "Challenging" <45 (net −6). Result: almost everything is "Mixed". | Share Supportive / Mixed / Challenging: love 9.5 / 81.6 / 8.9 %, career 8.4 / 73.9 / 17.7 %, health 1.8 / 92.7 / 5.5 %, money 7.5 / 82.6 / 9.9 %. Virgo on 2026-12-11 (real adapter): 49 / 51 / 51 / 52, all "Mixed" |
| E3 | **One noon snapshot per day.** The Moon changes sign on 160 of 365 days (44 %), so the day's Moon house is wrong for part of those days. Panchang elsewhere in this service is sunrise-based. | Moon sign at 00:00 ≠ next 00:00 IST on 160/365 days; 12:00 vs 06:00 changes a score in 340 of 5,760 sign-category-days (5.9 %) over the first 120 days |
| E4 | **Mean Rahu/Ketu always retrograde and always 6 houses apart**, with identical lists and weights, so their contributions are partly or wholly redundant or cancelling. Virgo today: Rahu in 5 (−1, love) and Ketu in 11 (+1) net to zero. | By construction |
| E5 | **`retrograde` is computed and returned but never used in any score.** | `_score` only reads houses |
| E6 | **Weekly has no overall reading or score**, unlike daily. Weekly score = mean of seven clamped integers; with E1/E2 the weekly band is even more compressed. Python `round()` rounds half to even (50.5 → 50). | `generate_weekly_rashifal` |
| E7 | **The Panchang and Rashifal paths use different sidereal conventions** (section 1). Sun ingress can differ by ~6 min and Moon nakshatra boundaries by ~10 s between the two on the same site. | Measured offsets above |
| E8 | **Tests use `FakeAdapter`**; no test compares real longitudes to a numeric fixture. | Branch comparison report, and `tests/test_rashifal_*.py` |
| E9 | Narrative text is chosen only by the score band, not by which planets caused the score; the same sentence appears for every sign and every cause. | `CATEGORY_COPY` |

### 4b. Jyotish rule problems — [RULE REVIEW], must be confirmed by a qualified reviewer

The lists below are the commonly cited Gochar-from-Moon favourable houses (Phaladeepika / BPHS-derived). I compared
from memory, not from a text open in this session.

| Graha | Commonly cited favourable houses from Moon | Engine "good" (varies by category) | Observation |
|---|---|---|---|
| Sun | 3, 6, 10, 11 | 3, 6, 10, 11 (+2 in money) | Close |
| Moon | 1, 3, 6, 7, 10, 11 | love 1,3,5,7,9,11; health 1,4,5,9,11 | Includes 5, 9 (and 4) which are not in the common table; omits 6, 10 |
| Mars | 3, 6, 11 | 3, 6, 10, 11 | Adds 10 |
| Mercury | 2, 4, 6, 8, 10, 11 | 2, 3, 6, 10, 11 | Adds 3; omits 4, 8 |
| Jupiter | 2, 5, 7, 9, 11 | 2, 5, 7, 9, 11 (some categories drop 7 or add 10, 1) | Close |
| Venus | 1, 2, 3, 4, 5, 8, 9, 11, 12 | 1, 2, 5, 7, 9, 11 (love) / 2, 5, 9, 11 (money) | Engine marks **8 and 12 as challenging**, the common table counts them favourable; includes 7 which the common table does not |
| Saturn | 3, 6, 11 | 3, 6, 10, 11 | Adds 10 |
| Rahu / Ketu | 3, 6, 11 (commonly) | 3, 6, 10, 11 | Adds 10 |

Other rule gaps: (i) **no Drishti/aspects** (Saturn 3/7/10, Mars 4/7/8, Jupiter 5/7/9, node aspects where used);
(ii) **no sign dignity** — Drik itself reports Venus "Own House / Mooltrikona", Sun/Mars/Jupiter in a friend's
house, Moon/Mercury/Saturn neutral on this date, and the engine uses none of it; no exaltation/debilitation;
(iii) **no combustion** — Mercury is 11.65° from the Sun on 2026-12-11 and Drik lists it "Udita" (not asta); the
threshold used is Drik's own and I did not verify it, so I only note that the engine has no combustion logic at all;
(iv) **no Vedha, Ashtakavarga, Sade Sati / Kantaka / Ashtama Shani** (Saturn in Pisces is Sade Sati for Aquarius,
Pisces and Aries Moon signs today); (v) all four categories reuse the same generic lists, so Love/Career/Health/Money
are not separately derived from houses or significators (e.g. no 7th house for love, 10th for career, 6th/8th for
health, 2nd/11th for money) — the category assignment is a heuristic; (vi) only the Moon sign is known, so the
engine cannot use ascendant-based houses or natal lordships (functional benefic/malefic) even where a rule needs them.

## 5. Result list

**PASS [VERIFIED, one date/instant]**
- All nine Rashi placements match Drik.
- All nine Nakshatra/Pada values derived from engine longitudes match Drik.
- All nine direct/retrograde states match; speeds match to Drik's printed precision.
- Geocentric apparent convention matches Drik (lat/RA/Dec on 7 bodies).
- Mean-node formula matches Drik's mean Rahu after the common ayanamsha offset.
- Virgo whole-sign houses for all nine grahas.
- Weekly = mean of seven daily scores (arithmetically consistent).

**FAIL / DEFECT**
- Longitudes differ from Drik by +11.0 to +15.3″ (Moon −22.1″): systematic ayanamsha-definition difference of 14.8″; Moon residual unexplained.
- Score range/band design (E1, E2).
- Single noon snapshot vs Moon ingress (E3).
- No numeric tests against real ephemeris output (E8).
- Two sidereal conventions in one service (E7).
- Nakshatra/Pada not exposed by the API although the sample payload shows one.

**NOT VERIFIABLE**
- Output at the branch's 12:00 IST snapshot vs Drik at 12:00 (Drik time selection not exercised).
- Other dates, sign ingress, retrograde stations, years outside 2026.
- Drik's combustion thresholds and the Moon's −37″ residual cause.
- Barycenter-vs-planet-centre effect for Mars/Jupiter/Saturn.
- Correctness of any forecast score or text (no gold standard exists; see the branch report).
- The user's third-party sample scores and prose.

## 6. Recommended code-level corrections — [RECOMMENDATION]

1. **Fix the convention in one place.** Decide whether Rashifal positions use the same `ayanamsha_deg()` as Panchang
   (`drik-v1`: mean + 24.4″, no nutation) or stay on Lahiri-true; record the choice in `calculation.ayanamsha` and
   `calculation.conventionVersion`, and include the Panchang `identity()` block (ephemeris hash) in the response.
2. **Add a numeric fixture test** with the real adapter: the nine longitudes at `2026-12-11T10:18:20Z` against the
   Drik values above with a stated tolerance (for example ±30″ per body once the convention is fixed), plus
   ingress and station dates. Drop `FakeAdapter` from the astronomy tests.
3. **Return Nakshatra and Pada** per graha, with the boundary distance, and add a test at a pada boundary ±1″.
4. **Rework scoring after reviewer sign-off:** make the score range honest (rescale so reachable range maps to the
   displayed range, or compute bands from the reachable distribution), remove the dead 30/90 clamps, and test
   that every band is reachable.
5. **Time handling:** evaluate the Moon at sunrise and, where the Moon changes sign during the day, return both
   segments (or a time-weighted score) instead of one noon snapshot; keep the reference time in the response.
6. **Rules:** move every house list into a versioned data file with a source citation per entry; correct or
   justify the Venus 8/12 contradiction and the extra houses (Moon 5/9, Mars/Saturn/nodes 10, Mercury 3, Venus 7);
   add dignity, retrograde, combustion and Drishti as explicit, separately versioned modules; give each category its
   own significators.
7. **Nodes:** state "mean" in every response, never mix with true node, and do not count Rahu and Ketu as
   independent evidence.
8. **Weekly:** add an overall reading/score, state the week convention (Monday–Sunday), and use consistent rounding.
9. Keep the experimental label and the `scoreMeaning` disclaimer until a qualified Jyotish reviewer approves a
   versioned rulebook.

## 7. Overall assessment

- **Planetary positions:** correct at sign, nakshatra and pada level for the single instant tested, and within
  15–22″ of Drik in longitude. The 14.8″ gap is an ayanamsha-definition choice, not a calculation fault. Not yet
  validated across dates, ingresses or stations. **Acceptable for a beta once the numeric fixture test exists.**
- **Gochar houses:** correct.
- **Rashifal scores and text:** **not production ready.** The scoring is an unreviewed heuristic with a compressed
  score range, a one-snapshot day, no dignity/aspect/combustion logic, and category rules that conflict with the
  commonly cited tables in several places. Keep it labelled experimental. Matching planetary positions says nothing
  about whether the forecast scores are right.
