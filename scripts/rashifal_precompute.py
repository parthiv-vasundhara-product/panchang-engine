"""Pre-calculate Rashifal into MongoDB so visitors never wait for a calculation.

  .venv\\Scripts\\python -I scripts\\rashifal_precompute.py                       # popular cities, 7 days, this+next month, this year
  .venv\\Scripts\\python -I scripts\\rashifal_precompute.py --days 14 --months 3
  .venv\\Scripts\\python -I scripts\\rashifal_precompute.py --cities "Surat,Rajkot@Gujarat" --langs en,gu
  .venv\\Scripts\\python -I scripts\\rashifal_precompute.py --refresh             # recalculate even if stored

For every city it stores all 12 signs in every requested language for: the next `--days` daily results, the weeks
those days fall in, the next `--months` calendar months and the next `--years` calendar years (the current one
first). Results already stored for the current ruleset/engine are skipped, so the job is safe to run every night.
The slow part is the astronomy (about 1 s per new day, 4 s per month, 30 s per year, per city); the 12 signs and
3 languages share it. Needs MONGO_URI / MONGO_DB. Exit code 1 if anything failed.
"""
import argparse
import sys
import time
from datetime import date, datetime, timedelta
from pathlib import Path
from zoneinfo import ZoneInfo

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))
sys.path.insert(0, str(HERE))

from precompute import POPULAR, parse_cities            # noqa: E402  (same folder)
from app.rashifal.engine import LANGUAGES, RASHIS          # noqa: E402


def plan(start: date, days: int, months: int, years: int) -> list[tuple[str, date]]:
    """(period, any date inside it) for everything to store, de-duplicated, daily first."""
    items: list[tuple[str, date]] = []
    seen = set()

    def add(period, d):
        if (period, d) not in seen:
            seen.add((period, d))
            items.append((period, d))
    for i in range(days):
        add("daily", start + timedelta(days=i))
    for i in range(days):
        d = start + timedelta(days=i)
        add("weekly", d - timedelta(days=d.weekday()))
    first = start.replace(day=1)
    for m in range(months):
        add("monthly", date(first.year + (first.month - 1 + m) // 12, (first.month - 1 + m) % 12 + 1, 1))
    for y in range(years):
        add("yearly", date(start.year + y, 1, 1))
    return items


def precompute_city(svc, slug: str, items, langs, refresh: bool = False) -> dict:
    loc = svc.resolve_location(slug)
    done = {"slug": loc["slug"], "calculated": 0, "stored": 0, "failed": 0, "errors": []}
    for period, d in items:
        for lang in langs:
            for rashi in RASHIS:
                try:
                    _, source = svc.rashifal(rashi, period, d, lang, loc["timezone"], loc["latitude"],
                                             loc["longitude"], slug=loc["slug"], refresh=refresh)
                    done["calculated" if source == "calculated" else "stored"] += 1
                except Exception as e:                       # keep going; report at the end
                    done["failed"] += 1
                    done["errors"].append(f"{period} {d} {lang} {rashi}: {type(e).__name__} {e}")
    return done


def main() -> int:
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--cities", help='"name[@state],..." (default: scripts\\popular_cities.txt)')
    ap.add_argument("--from", dest="start", help="first date YYYY-MM-DD (default: today in Asia/Kolkata)")
    ap.add_argument("--days", type=int, default=7, help="daily results from the start date (default 7)")
    ap.add_argument("--months", type=int, default=2, help="calendar months from the start month (default 2)")
    ap.add_argument("--years", type=int, default=1, help="calendar years from the start year (default 1)")
    ap.add_argument("--langs", default=",".join(LANGUAGES), help="comma list of en,hi,gu (default all)")
    ap.add_argument("--refresh", action="store_true", help="recalculate results that are already stored")
    a = ap.parse_args()
    langs = [x.strip() for x in a.langs.split(",") if x.strip()]
    if not langs or any(x not in LANGUAGES for x in langs):
        print(f"--langs must be a comma list of {','.join(LANGUAGES)}")
        return 2

    from app.config import load_settings
    from app.main import build_service
    svc = build_service(load_settings())
    start = date.fromisoformat(a.start) if a.start else datetime.now(ZoneInfo("Asia/Kolkata")).date()
    lo, hi = svc.settings.supported_start, svc.settings.supported_end
    items = [(p, d) for p, d in plan(start, a.days, a.months, a.years) if lo <= d <= hi]
    wanted = parse_cities(a.cities) if a.cities else parse_cities(POPULAR.read_text(encoding="utf-8"))
    places, bad = [], []
    for name, state in wanted:
        loc = svc.repo.get_location(name, state)
        (places if loc else bad).append(loc or name)
    for name in bad:
        print(f"UNKNOWN CITY, skipped: {name}")
    print(f"{len(places)} cities, {len(items)} periods, languages {','.join(langs)}, 12 signs each")
    t0, calc, stored, failed = time.time(), 0, 0, 0
    for loc in places:
        r = precompute_city(svc, loc["slug"], items, langs, a.refresh)
        calc += r["calculated"]; stored += r["stored"]; failed += r["failed"]
        extra = f"  FAILED {r['failed']}: {'; '.join(r['errors'][:2])}" if r["failed"] else ""
        print(f"{r['slug']:24s} calculated {r['calculated']:5d}  already stored {r['stored']:5d}{extra}", flush=True)
    print(f"\ndone in {time.time() - t0:.0f}s: {calc} calculated, {stored} already stored, {failed} failed")
    return 1 if failed or bad else 0


if __name__ == "__main__":
    sys.exit(main())
