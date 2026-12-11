"""Manual sync: calculate Panchang for whole years and store it in MongoDB.

Run it yourself (nothing starts it automatically):

  .venv\\Scripts\\python -I scripts\\sync_years.py                       # 2025, 2026, 2027 for the popular cities
  .venv\\Scripts\\python -I scripts\\sync_years.py --years 2026          # one year
  .venv\\Scripts\\python -I scripts\\sync_years.py --cities "Surat,Rajkot" --workers 2
  .venv\\Scripts\\python -I scripts\\sync_years.py --dry-run             # show what is missing, calculate nothing

Safe to stop (Ctrl+C) and start again: days already stored are skipped, so it carries on where it stopped.
Cities: scripts\\popular_cities.txt (or --cities "name[@state],..."). MONGO_URI / MONGO_DB come from .env.
Needs MongoDB running. Roughly 1 second per day with 4 workers: 40 cities x 3 years is about 12 hours.
"""
import argparse
import os
import sys
import time
from concurrent.futures import FIRST_COMPLETED, ProcessPoolExecutor, wait
from datetime import date
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
sys.path.insert(0, str(Path(__file__).resolve().parent))

import precompute                                  # noqa: E402  (same folder)



def main() -> int:
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")      # Windows consoles default to cp1252
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--years", default="2025,2026,2027", help="comma separated (default 2025,2026,2027)")
    ap.add_argument("--cities", help='"name[@state],..." (default: scripts\\popular_cities.txt)')
    ap.add_argument("--profile", default="gujarati")
    ap.add_argument("--workers", type=int, default=4, help="processes (default 4)")
    ap.add_argument("--every", type=int, default=30, help="seconds between progress lines (default 30)")
    ap.add_argument("--refresh", action="store_true", help="recalculate days that are already stored")
    ap.add_argument("--dry-run", action="store_true", help="only count stored and missing days")
    a = ap.parse_args()

    years = sorted({int(y) for y in a.years.replace(" ", "").split(",") if y})
    wanted = precompute.parse_cities(a.cities if a.cities else precompute.POPULAR.read_text(encoding="utf-8"))
    svc = precompute._service()
    lo, hi = svc.settings.supported_start.year, svc.settings.supported_end.year
    outside = [y for y in years if not lo <= y <= hi]
    if outside:
        print(f"unsupported year(s) {outside}: the engine supports {lo}..{hi} (SUPPORTED_START / SUPPORTED_END in .env)")
        return 1
    prof = svc.resolve_profile(a.profile)

    places, bad = [], []
    for name, state in wanted:
        loc = svc.repo.get_location(name, state)
        (places if loc else bad).append(loc or name)
    for name in bad:
        print(f"UNKNOWN CITY, skipped: {name}")

    # One unit of work = one city and one year, so progress prints regularly and Ctrl+C loses little.
    todo, stored_total, missing_total = [], 0, 0
    for loc in places:
        for y in years:
            first, last = date(y, 1, 1), date(y, 12, 31)
            have = len(svc.repo.get_daily_range(loc["_id"], first.isoformat(), last.isoformat(),
                                                prof.id, prof.version, svc.engine_key))
            days = (last - first).days + 1
            stored_total += have
            missing_total += 0 if a.refresh else days - have
            if a.refresh or have < days:
                todo.append((loc["slug"], first.isoformat(), days, prof.id, a.refresh, y))
    if a.refresh:
        print(f"{len(places)} cities x years {years}: recalculating everything")
    else:
        print(f"{len(places)} cities x years {years}: {stored_total} days already stored, {missing_total} to calculate")
    if a.dry_run or not todo:
        print("nothing to calculate." if not todo else "dry run: nothing calculated.")
        return 1 if bad else 0

    t0, calc, cached, failed, finished = time.time(), 0, 0, 0, 0
    print(f"{len(todo)} city-years to do with {a.workers} workers. Ctrl+C to stop; run again to continue.\n", flush=True)
    ids = [loc["_id"] for loc in places]
    target = sum(((date(y, 12, 31) - date(y, 1, 1)).days + 1) for y in years) * len(places)
    day_filter = {"location.id": {"$in": ids}, "localDate": {"$gte": f"{years[0]}-01-01", "$lte": f"{years[-1]}-12-31"},
                  "profile.id": prof.id, "profile.version": prof.version, "calculation.engineVersion": svc.engine_key}
    years_set = {str(y) for y in years}

    def stored_now() -> int:                      # days in the database that belong to this sync
        n = svc.repo.daily.count_documents(day_filter)
        return n if len(years_set) == years[-1] - years[0] + 1 else sum(
            svc.repo.daily.count_documents({**day_filter, "localDate": {"$gte": f"{y}-01-01", "$lte": f"{y}-12-31"}})
            for y in years)

    start_count = stored_now()

    def progress_line() -> str:
        now = stored_now()
        new = now - start_count
        secs = max(time.time() - t0, 1)
        rate = new / secs
        left = (target - now) / rate if rate > 0 and not a.refresh else None
        eta = f"about {int(left // 3600)}h {int(left % 3600 // 60):02d}m left" if left is not None else "estimating..."
        return (f"PROGRESS {now:,}/{target:,} days ({now / target:.1%}) | {new:,} new this run | "
                f"{rate:.1f} days/s | city-years {finished}/{len(todo)} | {eta}")

    pool = ProcessPoolExecutor(max_workers=max(1, a.workers))
    try:
        pending = {pool.submit(precompute.run_city, *u[:5]): u for u in todo}
        last_tick = time.time()
        while pending:
            done, _ = wait(pending, timeout=a.every, return_when=FIRST_COMPLETED)
            for f in done:
                r, year = f.result(), pending.pop(f)[5]
                calc += r["calculated"]; cached += r["cached"]; failed += r["failed"]; finished += 1
                extra = f"  FAILED {r['failed']}: {', '.join(r['errors'][:3])}" if r["failed"] else ""
                print(f"[{finished}/{len(todo)}] {r['slug']:22s} {year}  calculated {r['calculated']:3d}  "
                      f"already stored {r['cached']:3d}{extra}", flush=True)
            if time.time() - last_tick >= a.every or done:
                print(progress_line(), flush=True)
                last_tick = time.time()
    except KeyboardInterrupt:
        # Stop the workers now instead of waiting for each one to finish its city-year (up to ~6 minutes).
        print("\nstopping workers... days already stored are kept; run the same command again to continue.", flush=True)
        for proc in list(getattr(pool, "_processes", {}).values()):
            proc.terminate()
        pool.shutdown(wait=False, cancel_futures=True)
        os._exit(130)                       # skip Python's slow exit-time wait for the pool
    pool.shutdown()
    print(f"\ndone in {(time.time() - t0) / 60:.0f} min: {calc} calculated, {cached} already stored, {failed} failed")
    return 1 if failed or bad else 0


if __name__ == "__main__":
    sys.exit(main())
