"""Astronomical check: exact Moon phase instants vs timeanddate.com (UTC, minute precision).

Phase instants are where the geocentric Moon-Sun elongation D = 0/90/180/270 deg.
A Tithi boundary is the same quantity at every multiple of 12 deg, so this directly
tests the engine's Tithi/Karana timing against a neutral astronomical source.

  .venv\\Scripts\\python validation\\compare_moon_phases.py
"""
import statistics
import sys
from datetime import datetime, timedelta, timezone
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from app.astronomy.ephemeris import AstronomyAdapter
from app.domain.angas import _signed_diff

TARGET = {"NM": 0.0, "FQ": 90.0, "FM": 180.0, "TQ": 270.0}
UTC = timezone.utc


def engine_instant(adapter, listed: datetime, target: float) -> datetime:
    base = listed - timedelta(minutes=180)
    offs = np.arange(0, 361) * 60.0
    s, m = adapter.sidereal_longitudes(base, offs)
    g = _signed_diff((m - s) % 360.0, target)
    i = np.nonzero((g[:-1] < 0) & (g[1:] >= 0) & (np.abs(g[1:]) < 90))[0]
    assert i.size == 1, f"no unique crossing near {listed}"
    lo, hi = float(offs[i[0]]), float(offs[i[0] + 1])
    while hi - lo > 1e-3:
        mid = 0.5 * (lo + hi)
        s, m = adapter.sidereal_longitudes(base, mid)
        if float(_signed_diff((m - s) % 360.0, target)) >= 0:
            hi = mid
        else:
            lo = mid
    return base + timedelta(seconds=0.5 * (lo + hi))


def run(adapter=None):
    """Returns {phase: [engine - listed seconds]} for every reference event."""
    adapter = adapter or AstronomyAdapter()
    lines = (ROOT / "validation/reference/timeanddate_moon_phases_2025_2026.txt").read_text().splitlines()
    diffs = {k: [] for k in TARGET}
    for ln in lines:
        if not ln.strip() or ln.startswith("#"):
            continue
        d, t, ph = ln.split()
        listed = datetime.fromisoformat(f"{d}T{t}:00").replace(tzinfo=UTC)
        e = engine_instant(adapter, listed, TARGET[ph])
        diffs[ph].append((e - listed).total_seconds())
    return diffs


def main():
    diffs = run()
    allv = [x for v in diffs.values() for x in v]
    print("engine - listed (seconds; listed time shown to the minute)")
    for ph, v in diffs.items():
        print(f"  {ph}: n={len(v):2d} mean={statistics.mean(v):+6.1f} min={min(v):+6.1f} max={max(v):+6.1f}")
    print(f"  ALL: n={len(allv)} mean={statistics.mean(allv):+6.1f} min={min(allv):+6.1f} max={max(allv):+6.1f}")
    inside_trunc = sum(0 <= x < 60 for x in allv)
    inside_round = sum(-30 <= x < 30 for x in allv)
    print(f"  fits 'minute truncated' (0..60 s): {inside_trunc}/{len(allv)};  fits 'rounded' (-30..30 s): {inside_round}/{len(allv)}")


if __name__ == "__main__":
    main()
