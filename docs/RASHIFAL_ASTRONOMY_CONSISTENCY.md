# Rashifal astronomy consistency (step 1)

## What changed

1. `AstronomyAdapter.sidereal_planetary_positions()` now uses the **same convention as Panchang** (`self._conv`,
   default `drik-v1`): the same `ayanamsha_deg()` for all nine grahas and the same Sun/Moon offsets as
   `sidereal_longitudes()`. Before, Rashifal used its own "Lahiri true" (mean + nutation), 14.8" away from Drik's
   printed ayanamsha, so one service had two sidereal definitions. Rashifal Sun and Moon now equal Panchang Sun and
   Moon at the same instant (test: `test_rashifal_sun_and_moon_equal_panchang_sun_and_moon`).
2. The response records `ayanamsha` (text), `ayanamshaDegrees`, `convention` and `conventionVersion`, both in
   `/rashifal/transits` and in `calculation` of daily readings.
3. Every graha in `transits` now has `nakshatraNumber`, `nakshatra` and `pada`. The index maths multiplies before
   truncating (`int(lon * 108 / 360)`); `lon // (360/108)` returned pada 3 at exactly 10 degrees.

## Moon residual — what was found (11 Dec 2026, Drik page for Ahmedabad)

Drik's page label said 15:48:20 IST (a second load said 16:04:54; the PC clock agreed with drikpanchang.com's HTTP
`Date` header to within 1 s, so there is no local clock error).

With Drik's printed ayanamsha (24.240193 deg) and the engine evaluated at a time shifted by `s` seconds:

| shift s | Sun | Moon | Mars | Mercury | Jupiter | Venus | Saturn | Rahu | rms (arcsec) |
|---|---|---|---|---|---|---|---|---|---|
| 0 | −2.8 | **−36.9** | −1.8 | −3.8 | −1.1 | −2.6 | +0.5 | +0.1 | 13.2 |
| 69.2 | +0.1 | −2.9 | −0.9 | +0.7 | −1.1 | −0.4 | +0.5 | 0.0 | 1.2 |
| 75 | +0.4 | 0.0 | −0.8 | +1.0 | −1.1 | −0.2 | +0.5 | 0.0 | 0.7 |

- The "Moon residual" is therefore **not a Moon-specific offset**: all fast-moving bodies (Moon 0.55"/s, Mercury,
  Sun, Venus) fit once the engine is evaluated about **69–75 s after Drik's label**, which equals the 2026 delta-T
  (TT − UT1 = 69.1 s). Slow bodies (Saturn, Jupiter, Rahu) are time-insensitive and fit at 0 shift, pinning the
  ayanamsha difference at ≈ 14.8–15.3".
- Working hypothesis (**not proven**): the Drik planetary-positions page evaluates the shown clock time without
  applying delta-T (treats it as dynamical time). I could not confirm this from Drik documentation.
- This does **not** carry over to Drik's Panchang end times: the shipped `drik-v1` Panchang offsets (ayanamsha
  +24.4", Moon −20") were fitted separately to 117 anga end times and still average +30 s (the truncation centre).
  With the Moon offset applied, Rashifal's Moon is 17" from Drik at the label time and 17" the other way at +69 s.
  Do not retune `moon_arcsec` from this single positions-page sample.
- Open: repeat the check at other times of day and other dates to see whether the +69 s shift is stable, and whether
  it grows with delta-T over the years.

## Remaining differences from Drik after this change (label time, 15:48:20 IST)

Sun −2.9", Moon −17.0", Mars −1.9", Mercury −3.9", Jupiter −1.2", Venus −2.7", Saturn +0.4", Rahu/Ketu 0.0".
