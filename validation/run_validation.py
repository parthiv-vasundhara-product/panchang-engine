"""Validation run: 100 (city, date) pairs -> report.

  .venv\Scripts\python validation\run_validation.py [N] [seed]

Checks per day
  1. Sunrise/sunset vs independent NOAA algorithm.
  2. Anga intervals: contiguous, plausible durations, cover the Panchang day.
  3. Cross-kind consistency: every Tithi boundary is also a Karana boundary.
  4. Vara matches the civil weekday; Tithi numbers advance by exactly 1.
Writes validation/report.json and prints a summary.
"""
import json
import random
import statistics
import sys
import time
from datetime import date, datetime, timedelta
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "validation"))

from app.astronomy.ephemeris import AstronomyAdapter
from app.domain.daily_panchang import compute_daily
from cities import CITIES
from noaa_sun import sunrise_sunset_utc

DURATION_H = {"tithi": (18.0, 27.0), "karana": (9.0, 13.6),
              "nakshatra": (18.0, 28.0), "yoga": (18.0, 28.0)}


def parse(s):
    return datetime.fromisoformat(s)


def check_day(r, loc, d):
    issues = []
    # 1. sunrise/sunset vs NOAA
    nsr, nss = sunrise_sunset_utc(d, loc.latitude, loc.longitude, 5.5)
    sr, ss = parse(r["sun"]["sunrise"]["atUtc"]), parse(r["sun"]["sunset"]["atUtc"])
    d_sr, d_ss = (sr - nsr).total_seconds(), (ss - nss).total_seconds()
    # 2-4. anga checks
    sunrise, next_sunrise = parse(r["dayStartAtUtc"]), parse(r["dayEndAtUtc"])
    if r["vara"]["number"] != d.weekday() + 1:
        issues.append("vara mismatch")
    bounds = {}
    for kind, (lo, hi) in DURATION_H.items():
        iv = r[kind]["intervals"]
        bounds[kind] = [parse(x["endsAtUtc"]) for x in iv]
        if not (parse(iv[0]["startsAtUtc"]) <= sunrise < parse(iv[0]["endsAtUtc"])):
            issues.append(f"{kind}: first interval does not contain sunrise")
        if parse(iv[-1]["endsAtUtc"]) < next_sunrise:
            issues.append(f"{kind}: intervals stop before next sunrise")
        for a, b in zip(iv, iv[1:]):
            if abs((parse(b["startsAtUtc"]) - parse(a["endsAtUtc"])).total_seconds()) > 5:
                issues.append(f"{kind}: gap between intervals")
            step = (b["number"] - a["number"]) % (30 if kind == "tithi" else 60 if kind == "karana" else 27)
            if step != 1:
                issues.append(f"{kind}: number jumps {a['number']}->{b['number']}")
        for x in iv[1:-1]:  # complete segments only
            h = (parse(x["endsAtUtc"]) - parse(x["startsAtUtc"])).total_seconds() / 3600
            if not lo <= h <= hi:
                issues.append(f"{kind}: duration {h:.2f}h out of range")
    covered_until = max(bounds["karana"])  # karana list stops at its first end >= next sunrise
    for t in (b for b in bounds["tithi"] if b <= covered_until):
        if min(abs((t - k).total_seconds()) for k in bounds["karana"]) > 2:
            issues.append("tithi boundary is not a karana boundary")
    return {"d_sunrise_s": d_sr, "d_sunset_s": d_ss, "issues": issues}


def main():
    n = int(sys.argv[1]) if len(sys.argv) > 1 else 100
    seed = int(sys.argv[2]) if len(sys.argv) > 2 else 2025
    rng = random.Random(seed)
    start, span = date(2020, 1, 1), (date(2035, 12, 31) - date(2020, 1, 1)).days
    adapter = AstronomyAdapter()
    rows, t0 = [], time.time()
    for i in range(n):
        loc, d = CITIES[i % len(CITIES)], start + timedelta(days=rng.randrange(span))
        r = compute_daily(adapter, loc, d)
        res = check_day(r, loc, d)
        rows.append({"city": loc.id, "date": d.isoformat(), **res})
        print(f"[{i+1}/{n}] {loc.id:10s} {d}  dSR={res['d_sunrise_s']:+6.0f}s dSS={res['d_sunset_s']:+6.0f}s "
              f"{'OK' if not res['issues'] else res['issues']}", flush=True)
    sr = [abs(x["d_sunrise_s"]) for x in rows]
    ss = [abs(x["d_sunset_s"]) for x in rows]
    bad = [x for x in rows if x["issues"]]
    summary = {
        "days": n, "seed": seed, "elapsedSeconds": round(time.time() - t0),
        "sunriseAbsDiffSeconds": {"mean": statistics.mean(sr), "max": max(sr)},
        "sunsetAbsDiffSeconds": {"mean": statistics.mean(ss), "max": max(ss)},
        "daysWithIssues": len(bad),
    }
    (ROOT / "validation" / "report.json").write_text(json.dumps({"summary": summary, "rows": rows}, indent=2))
    print("\nSUMMARY", json.dumps(summary, indent=2))


if __name__ == "__main__":
    main()
