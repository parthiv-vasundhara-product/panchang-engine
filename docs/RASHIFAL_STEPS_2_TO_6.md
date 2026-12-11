# Rashifal steps 2–6: sunrise window, rebuilt scoring, versioned rules, Drik tests, API validation

Branch `rashifal/step1-astronomy-consistency` (uncommitted at time of writing). Ruleset `gochar-experimental-2.0.0`.
**The rules are an unreviewed experimental heuristic. Matching Drik's positions says nothing about whether a score is
"correct"; a qualified Jyotish reviewer must approve `app/rashifal/rules/gochar_v2.json` before any claim of accuracy.**

## Step 2 – sunrise-based day (`app/rashifal/window.py`)
* Day = local sunrise → next sunrise at a reference location (default Ahmedabad; `lat`/`lon` query params, both or neither).
  If sunrise is unavailable: 06:00 → 06:00 local plus a `warnings` entry.
* Every graha ingress in the window is found by bisection (~0.01 s); the window is split into constant-sign segments,
  each scored at its midpoint; daily score = time-weighted mean (`segments`, `ingresses`, `window` in the payload).
* Retrograde and combustion are evaluated at sunrise. Known limit: a graha crossing the same boundary twice in one window is
  not detected.
* Astronomy per day is computed once and shared by all 12 signs (per-adapter cache).

## Steps 3–4 – scoring and rules (`app/rashifal/scoring.py`, `rules/gochar_v2.json`)
* Favourable-house tables → zero-mean house value (a graha favourable in k of 12 houses no longer biases scores),
  ± dignity (exalted/own/friend/neutral/enemy/debilitated; verified against Drik's "Residing in" states for 11 Dec 2026),
  × 0.8 if retrograde, × 0.5 if combust (classical orbs), plus capped graha-drishti term (Sun/Moon/Mercury/Venus 7; Mars 4,7,8;
  Jupiter 5,7,9; Saturn 3,7,10; Rahu/Ketu 5,7,9).
* Rahu+Ketu count as **one** vote (mean) – no double counting. Saturn Sade Sati / Ashtama / Kantaka are informational `flags`.
* Score = clamp(round_half_up(55 + 45·x), 5, 95); bands: Supportive ≥ 60, Challenging < 40.
  Calibrated over 365 days × 12 signs × 4 categories (2026): shares Supportive 19–29 %, Mixed 47–59 %, Challenging 20–26 %;
  observed range 10–95 (old engine: reachable 33–67, 74–93 % "Mixed").
* Weekly = Monday–Sunday mean of seven daily scores, with overall score and reading (previously missing).
* Responses stay backward compatible (`scores`, `scoreNotes`, `categories`, `transits`, `calculation`, `reading`) and add
  `overall`, `drivers`, `aspectTerm`, `segments`, `ingresses`, `flags`, `window`, `warnings`.
* Combustion: classical fixed orbs. Drik uses visibility-based (asta) limits (Mercury elongations 9.8°–17.5°). Over 29 dates ×
  6 bodies, engine and Drik's 🔥 marker agree on 170 of 174; the 4 differences (Moon 17.4°, Saturn 13.9°/10.4°, Mercury 13.3°) are
  limit cases. Documented, not tuned.

## Step 5 – Drik validation (`validation/reference/drik_positions_multi.txt`, `tests/test_rashifal_drik_multidate.py`)
29 dates 2025–2030, Ahmedabad, label times from the Drik page (clock time, read 2026-12-11), including sign-ingress days
(Venus, Sun, Mars, Mercury, Jupiter, Saturn, Moon near 0°) and retrograde stations (Mercury, Venus, Mars, Jupiter, Saturn).
* At the label time: non-Moon within 5″ (max), Moon within 23″; sign and retrograde flag match on all 29 dates.
* Evaluated ~60-66 s later every non-Moon body is within ~2 arcsec. See `docs/RASHIFAL_ASTRONOMY_AUDIT_2.md`: the shift is empirical (61.5 +/- 1.3 s with explicit times, 66.2 +/- 1.1 s clock-labelled), not proven to be DeltaT (69.1 s). The Moon
  carries the Panchang +20 arcsec offset, so it stays 16-23 arcsec off the positions page; `moon_arcsec` is deliberately **not** changed.
* Not verified: any Drik value for dates I did not read; weekly/daily *scores* (Drik publishes none).

## Step 6 – API validation (`tests/test_rashifal_all_signs_api.py`)
12 Rashis × en/hi/gu × daily and weekly with the real ephemeris: score bounds, band/note/description consistency, script of
language, window/segments, weekly = mean of dailies, weekly days = daily endpoint, Moon house per segment, ingress-day split
(12 Dec 2026), lat/lon, bad inputs, band distribution over a month.
Other new tests: `test_rashifal_scoring.py`, `test_rashifal_window.py`; shared fake `tests/rashifal_fakes.py`.

## Open items
Qualified review of the rules and house tables; Hindi/Gujarati copy review; whether to expose ruleset version selection;
merge strategy for this branch vs `feature/rashifal-engine-v1`/`main`.
