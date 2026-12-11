"""Moonrise/moonset for Ahmedabad, March 2025: engine vs timeanddate (civil-day, IST, minute precision)."""
import re
import statistics
import sys
from datetime import datetime, timezone
from pathlib import Path
from zoneinfo import ZoneInfo

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from app.astronomy.ephemeris import AstronomyAdapter

IST = ZoneInfo("Asia/Kolkata")
LAT, LON = 23.0225, 72.5714   # approximate; timeanddate's own coordinates for Ahmedabad may differ slightly


def load_reference():
    ref = []   # (datetime IST, 'rise'|'set')
    for ln in (ROOT / "validation/reference/timeanddate_moon_ahmedabad_2025-03.txt").read_text(encoding="utf-8").splitlines():
        if not ln or ln.startswith("#"):
            continue
        day = int(ln.split("|")[0])
        # Each rise/set cell looks like "07:50 | ↑ (92°)"; the meridian column has no arrow, so it never matches.
        for hh, mm, az in re.findall(r"(\d\d):(\d\d) \| \S+ \((\d+)°\)", ln):
            ref.append((datetime(2025, 3, day, int(hh), int(mm), tzinfo=IST), "rise" if int(az) < 180 else "set"))
    return ref


def run(adapter=None):
    """Returns (diffs by kind in seconds, reference events with no engine match, engine events with no reference)."""
    adapter = adapter or AstronomyAdapter()
    ref = load_reference()
    start = datetime(2025, 3, 1, tzinfo=IST).astimezone(timezone.utc)
    end = datetime(2025, 4, 1, tzinfo=IST).astimezone(timezone.utc)
    eng = [(t.astimezone(IST), k) for t, k in adapter.rise_set("moon", LAT, LON, start, end)]
    diffs, missing = {"rise": [], "set": []}, []
    for rt, kind in ref:
        cands = [e for e, k in eng if k == kind and abs((e - rt).total_seconds()) < 3600]
        if not cands:
            missing.append((rt, kind))
            continue
        e = min(cands, key=lambda x: abs((x - rt).total_seconds()))
        diffs[kind].append((e - rt).total_seconds())
    extra = [e for e, k in eng if not any(k == kk and abs((e - rt).total_seconds()) < 3600 for rt, kk in ref)]
    return diffs, missing, extra


if __name__ == "__main__":
    diffs, missing, extra = run()
    print("engine - timeanddate (seconds; listed time is truncated/rounded to the minute)")
    for k, v in diffs.items():
        print(f"  moon{k}: n={len(v)} mean={statistics.mean(v):+6.1f} min={min(v):+6.1f} max={max(v):+6.1f}")
    print("  reference events with no engine match:", missing)
    print("  engine events with no reference:", [f'{e:%d %H:%M}' for e in extra])
