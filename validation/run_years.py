"""Consistency check for every 3rd day of 2025-2027, cities rotating. Usage: run_years.py [convention]"""
import json, sys, time
from datetime import date, timedelta
from pathlib import Path
ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT)); sys.path.insert(0, str(ROOT / "validation"))
from app.astronomy.ephemeris import AstronomyAdapter
from app.domain.daily_panchang import compute_daily
from cities import CITIES
from run_validation import check_day

conv = sys.argv[1] if len(sys.argv) > 1 else "drik-v1"
a = AstronomyAdapter(convention=conv)
d, end, i, rows, t0 = date(2025, 1, 1), date(2027, 12, 31), 0, [], time.time()
while d <= end:
    loc = CITIES[i % len(CITIES)]
    r = compute_daily(a, loc, d)
    res = check_day(r, loc, d)
    rows.append({"city": loc.id, "date": d.isoformat(), "tithi": r["tithi"]["atSunrise"]["name"],
                 "masa": r.get("masa", {}).get("amanta", r.get("masa", {})) if isinstance(r.get("masa"), dict) else None, **res})
    if res["issues"]: print(loc.id, d, res["issues"], flush=True)
    i += 1; d += timedelta(days=3)
    if i % 40 == 0: print(f"{i} days done, {time.time()-t0:.0f}s", flush=True)
bad = [x for x in rows if x["issues"]]
mx = max(abs(x["d_sunrise_s"]) for x in rows), max(abs(x["d_sunset_s"]) for x in rows)
print(f"DONE {len(rows)} days, issues on {len(bad)}, max |sunrise diff| {mx[0]:.0f}s, max |sunset diff| {mx[1]:.0f}s")
json.dump({"convention": conv, "rows": rows}, open(ROOT / "validation" / "report_2025_2027.json", "w"), indent=1, default=str)
