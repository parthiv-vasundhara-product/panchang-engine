# Independent audit 2: Rashifal astronomy vs Drik Panchang (multi-date, multi-city, multi-time)

Scope: astronomical calculation accuracy only (geocentric sidereal longitudes, motion flags, boundaries). **Nothing here says
whether a Rashifal score or text is correct; that is Jyotish interpretation and is not validated by matching Drik.**
No engine code was changed for this audit. Data and script were added: `validation/audit_positions_vs_drik.py`,
`validation/reference/drik_positions_multi.txt` (29 Ahmedabad obs) and `validation/reference/_obs_plan.json` +
`_multiloc_rows.txt` (44 obs, 6 cities; plan and values are matched by index). Reproduce: `.venv/Scripts/python.exe validation/audit_positions_vs_drik.py`.

## Data
* Source: Drik sidereal positions page, `?geoname-id=<id>&date=dd/mm/yyyy&time=HH:MM:SS` (the `time` parameter works and is echoed
  in the page's "Rashi Chart on … at HH:MM:SS" label; all 44 labels equal what was requested).
* 73 observations x 9 grahas = 657 values. Cities: Ahmedabad, Mumbai, New York, London, Sydney, Tokyo (local times, DST honoured).
  Dates 2025-03 to 2030-08. Local times 00:00:00, 01:30, 06:00, 12:00, 18:00, 23:59:59 and event-relative times.
  Special samples: 12 sign-ingress straddles at +/-4 min (Sun, Jupiter, Saturn, Rahu/Ketu, Moon, Venus), 18 samples at +/-36 h
  around 9 retrograde stations (Saturn x2, Jupiter, Mars, Mercury x3, Venus x2), plus an 8-sample Moon-ingress ladder (5-10 s steps).
* Drik shows degrees/minutes/whole seconds (truncated), so each value carries 0 to -1 arcsec quantisation (mean ~0.5 arcsec).
* Engine = branch code with convention `drik-v1`. The current Rashifal branch includes sunrise-to-next-sunrise segmentation; that window/scoring work does not alter the underlying sidereal longitude convention.

## Verdicts
| # | Item | Verdict | Numbers |
|---|------|---------|---------|
| 1 | Nine longitudes, identical timestamps, non-Moon bodies (Sun, Mars, Mercury, Jupiter, Venus, Saturn, Rahu, Ketu) | **PASS** | at the label time max abs diff 5.1 arcsec (Mercury), rms 0.6-3.4 arcsec, mean -2.4..+0.6; both data sets agree |
| 1b | Moon at the label time | **NEEDS INVESTIGATION (explained, by design)** | mean -16.0, rms 16.3, max 23.7 arcsec (equivalent to ~29 s of Moon motion). Cause below (#7) |
| 2 | Ayanamsha (24.4 arcsec over mean Lahiri; Drik prints 24.240193 deg) and Panchang/Rashifal consistency | **PASS** | fitted constant common offset -0.34 +/- 0.03 (Ahmedabad) and -0.13 +/- 0.03 arcsec (multi-city), i.e. within the +0.5 arcsec expected from truncation. Rashifal Sun/Moon equal Panchang values in tests |
| 3a | Rashi (sign) at identical timestamps | **PASS** | 0 mismatches in 657 values, incl. 12 ingress straddles at +/-4 min (e.g. Sun 359deg59'53" 4 min before Mesha; Saturn 1295998 arcsec = 2" before Mesha, 0" four minutes later) |
| 3b | Nakshatra and pada | **PASS** | 0 pada mismatches in 657 values (pada number agrees whenever longitude agrees to arcseconds, so nakshatra and its 4 pada boundaries agree) |
| 3c | Moon sign-change *instant* | **NEEDS INVESTIGATION** | Drik shows the Moon at exactly 0deg00'00" Makara at 09:51:00 IST 12 Dec 2026 and 29deg59'55" Dhanu at 09:50:50. The engine (drik-v1) crosses at 09:51:33, i.e. **33 s later** (constant -16.3 arcsec difference down the whole ladder). A reading taken in that 33 s window gets the previous sign |
| 4 | Rahu/Ketu positions, node convention | **PASS (mean node only)** | max diff 1.03 arcsec; Ketu = Rahu + 180 exactly; always listed retrograde. **NOT VERIFIED:** true node (Drik shows mean by default; no true-node data collected) |
| 5a | Retrograde flag, 6 planets | **PASS** | 0 mismatches in 438 planet-observations incl. 18 at +/-36 h around 9 stations |
| 5b | Behaviour within +/-12 h of a station | **NEEDS INVESTIGATION** | not sampled. The engine flag is the sign of a centred 24 h difference, so it flips at the same time as the true station; Drik's own rule near stations (and its Speed column) was not checked |
| 5c | Combustion marker (Drik shows a flame) vs engine's classical orbs | **NEEDS INVESTIGATION** | 170/174 agree on 29 dates; 4 differences are limit cases (Moon 17.4 deg, Saturn 13.9/10.4 deg, Mercury 13.3 deg). Drik uses visibility limits, the engine fixed orbs |
| 6 | Moon Rashi changes and daily reference-time | **PARTIAL** | The current branch implements sunrise-to-next-sunrise windows and splits the day at detected Moon sign ingresses. The 33-second difference against Drik's positions-page sign-change instant remains an acknowledged convention discrepancy; verify the sunrise-window result against exact-time fixtures before release |
| 7 | The ~69 s time shift hypothesis | **NEEDS INVESTIGATION - partly supported, not confirmed as DeltaT** | see below |
| 8 | DST/time zone handling of the comparison | **PASS (with a note)** | 5 zones and DST dates agree to the same shift (59.5-63.4 s). London 25 Oct 2026 01:30 occurs twice (BST->GMT); Drik used the second (GMT) occurrence, and the engine seen with that fold fits (without it the Sun is 151" = exactly 1 h off). Any future API taking a local time must define fold behaviour |

## Item 7 in detail: the time-shift hypothesis
Model: Drik(label) = engine(label + s) + c, fitted on the non-Moon bodies (each body's speed gives the leverage).

| data set | n obs | best shift s | rms at best | rms at 0 s | rms at 60 s | rms at 65 s | rms at 69.1 s |
|---|---|---|---|---|---|---|---|
| Ahmedabad, label = browser clock | 29 | 66.2 +/- 1.1 s | 0.42" | 1.84" | 0.50" | 0.53" | 0.58" |
| 6 cities, label = requested time | 44 | 61.5 +/- 1.3 s | 0.54" | 1.71" | 0.55" | 0.58" | 0.62" |

Per zone (explicit times): Kolkata 63.4, New York 60.8, London 59.7, Sydney 59.5, Tokyo 62.8 s (no dependence on city, hemisphere,
time of day or DST). Moon with the Panchang offset undone: rms 2.4-2.8 arcsec at +60..+69 s (vs 16 arcsec with the offset and no shift).

What this supports: a ~1 minute positive shift is real and reproducible, with sub-arcsecond residuals for all non-Moon bodies; it is
not caused by location, DST or time of day. What it does **not** support: that it equals DeltaT. The best-fit values (61.5 and 66.2 s)
differ from each other by ~2.8 sigma and from 69.1 s by 2-6 sigma, 60 s is not excluded, and DeltaT changes by < 1 s over 2025-2030,
so the dates cannot test a DeltaT dependence. In the clock-labelled set the label is the browser clock while Drik computes on the
server, which can add seconds of error; the explicit-time estimate (61.5 s) is cleaner. The existing repo test uses 69.1 s with a 2.5 arcsec
tolerance, which cannot distinguish 60 s from 69 s (rms 0.55 vs 0.62). **Recommendation:** describe it as an empirical ~60-66 s lag of
Drik's positions page, not as DeltaT; do not apply it in the engine; treat Drik as a comparison reference, not ground truth.

### Moon: why 1b happens
Engine Moon = mean Lahiri + the Panchang Moon offset (+20 arcsec, fitted to Drik *Panchang end times*). Drik's *positions page* has no
such offset: at +65 s without it the Moon matches to rms 2.4-2.8 arcsec. So Panchang and the positions page disagree about the Moon by
~20 arcsec inside Drik itself, and the engine follows the Panchang side (by design, for Panchang/Rashifal consistency). Effect on
Rashifal: the Moon's sign changes ~33 s earlier/later than the positions page shows, affecting a negligible share of a sunrise window.

## Not verified
Another reference source; true node; times before 2025 or after 2030; polar/high-latitude sunrise; any time within 12 h of a station;
Drik's own interpretation rules. Sample sizes (73 observations, 12 ingress and 18 station samples) are evidence, not a guarantee.

## Astronomy accuracy vs Jyotish accuracy
Everything above concerns longitudes, signs, padas and motion. Score formulas, favourable houses, dignity, aspects, combustion orbs,
band cutoffs and all Hindi/Gujarati/English text are heuristics (`gochar-experimental-2.0.0`) and remain unreviewed by a qualified
Jyotish practitioner; agreement with Drik on positions does not validate them.

## Follow-up implementation status (2026-12-11)
1. **Decided (product owner): keep the Panchang Moon offset in Rashifal** so Panchang and Rashifal share one Moon. The Moon therefore differs from Drik's positions page by ~16 arcsec (~29-33 s of Moon motion); this is accepted and documented, not a defect. Do not tune `moon_arcsec` from positions-page data.
2. **Implemented on the Rashifal branch:** removed the 69.1 s / Delta-T-shifted pass assertions from both Drik comparison test modules. The committed regression checks now compare the engine at the exact timestamp shown by the Drik fixture and retain the documented label-time tolerances. The empirical ~60-66 s page lag remains an audit observation only; it is not applied to engine calculations and is not used to make tests pass.
3. Sample hourly around 2-3 retrograde stations and 2-3 Moon ingresses, collect true-node values, and re-estimate the shift with explicit times only.
4. **Already configured in CI:** the Rashifal workflow downloads/caches DE440s, fails if the file is absent, and runs the Rashifal tests. A fresh workflow run is still required to verify this branch after the test changes.
