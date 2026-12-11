"""Pre-calculate Panchang days into MongoDB so visitors never wait for a calculation.

  .venv\\Scripts\\python -I scripts\\precompute.py                          # popular cities, today + 90 days
  .venv\\Scripts\\python -I scripts\\precompute.py --days 366 --workers 4   # a year, 4 processes
  .venv\\Scripts\\python -I scripts\\precompute.py --cities "Surat,Rajkot@Rajasthan" --from 2026-12-01 --days 31
  .venv\\Scripts\\python -I scripts\\precompute.py --refresh                # recalculate even if stored

Cities: `--popular` (default; scripts\\popular_cities.txt) or `--cities "name[@state],..."`. Days already stored are
skipped (cache), so the job is safe to re-run every night (cron / Task Scheduler). Needs MONGO_URI / MONGO_DB.
Exit code 1 if any day failed. About 2 s per new day per process.
"""
import argparse
import sys
import time
from concurrent.futures import ProcessPoolExecutor
from datetime import date, datetime, timedelta
from pathlib import Path
from zoneinfo import ZoneInfo

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from app.config import load_settings
from app.main import build_service
from app.services.panchang_service import ServiceError

POPULAR = Path(__file__).resolve().parent / "popular_cities.txt"
_svc = None


def _service():
    global _svc
    if _svc is None:
        _svc = build_service(load_settings())
    return _svc


def parse_cities(text: str) -> list[tuple[str, str | None]]:
    out = []
    for line in text.splitlines():
        if line.strip().startswith("#"):          # whole-line comment (may itself contain commas)
            continue
        for item in line.split(","):
            item = item.strip()
            if item and not item.startswith("#"):
                name, _, state = item.partition("@")
                out.append((name.strip(), state.strip() or None))
    return out


def run_city(slug: str, start: str, days: int, profile: str, refresh: bool) -> dict:
    """Calculate `days` days from `start` for one place.  Returns counts and error messages."""
    svc = _service()
    d0 = date.fromisoformat(start)
    done = {"slug": slug, "calculated": 0, "cached": 0, "failed": 0, "errors": []}
    for i in range(days):
        d = d0 + timedelta(days=i)
        try:
            _, source = svc.get_or_calculate(slug, d, profile, refresh=refresh)
            done["calculated" if source == "calculated" else "cached"] += 1
        except ServiceError as e:
            done["failed"] += 1
            done["errors"].append(f"{d} {e.code}")
        except Exception as e:                         # keep going; report at the end
            done["failed"] += 1
            done["errors"].append(f"{d} {type(e).__name__}")
    return done


def main() -> int:
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")      # Windows consoles default to cp1252
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--cities", help='"name[@state],..." (default: popular list)')
    ap.add_argument("--popular", action="store_true", help="use scripts\\popular_cities.txt (default)")
    ap.add_argument("--from", dest="start", help="first date YYYY-MM-DD (default: today in Asia/Kolkata)")
    ap.add_argument("--days", type=int, default=90, help="number of days (default 90)")
    ap.add_argument("--profile", default="gujarati")
    ap.add_argument("--workers", type=int, default=1, help="processes (each calculates serially)")
    ap.add_argument("--refresh", action="store_true", help="recalculate days that are already stored")
    a = ap.parse_args()

    start = date.fromisoformat(a.start) if a.start else datetime.now(ZoneInfo("Asia/Kolkata")).date()
    wanted = parse_cities(a.cities) if a.cities else parse_cities(POPULAR.read_text(encoding="utf-8"))
    svc = _service()
    lo, hi = svc.settings.supported_start, svc.settings.supported_end
    first, last = max(start, lo), min(start + timedelta(days=a.days - 1), hi)
    if last < first:
        print(f"nothing to do: {start}..{start + timedelta(days=a.days - 1)} is outside the supported range {lo}..{hi}")
        return 1
    if (first, last) != (start, start + timedelta(days=a.days - 1)):
        print(f"range clipped to the supported range: {first}..{last}")
    days = (last - first).days + 1

    places, bad = [], []
    for name, state in wanted:
        loc = svc.repo.get_location(name, state)
        (places if loc else bad).append(loc or name)
    for name in bad:
        print(f"UNKNOWN CITY, skipped: {name}")
    print(f"{len(places)} cities x {days} days ({first}..{last}), profile {a.profile}, workers {a.workers}")
    for loc in places:
        print(f"  {loc['slug']:24s} {loc['name']}, {loc.get('state')}")

    t0, calc, cached, failed = time.time(), 0, 0, 0
    args = [(loc["slug"], first.isoformat(), days, a.profile, a.refresh) for loc in places]

    def report(r):
        nonlocal calc, cached, failed
        calc += r["calculated"]; cached += r["cached"]; failed += r["failed"]
        extra = f"  FAILED {r['failed']}: {', '.join(r['errors'][:3])}" if r["failed"] else ""
        print(f"{r['slug']:24s} calculated {r['calculated']:4d}  already stored {r['cached']:4d}{extra}", flush=True)

    if a.workers <= 1:
        for x in args:
            report(run_city(*x))
    else:
        with ProcessPoolExecutor(max_workers=a.workers) as pool:
            for r in pool.map(run_city, *zip(*args)):
                report(r)
    print(f"\ndone in {time.time() - t0:.0f}s: {calc} calculated, {cached} already stored, {failed} failed")
    return 1 if failed or bad else 0


if __name__ == "__main__":
    sys.exit(main())
