"""Delete stored Rashifal results (use after a rules review or a bug fix).

  .venv\\Scripts\\python -I scripts\\rashifal_purge.py --count              # how many are stored
  .venv\\Scripts\\python -I scripts\\rashifal_purge.py --stale              # not made by the current ruleset/engine
  .venv\\Scripts\\python -I scripts\\rashifal_purge.py --all                # everything
  .venv\\Scripts\\python -I scripts\\rashifal_purge.py --all --city surat   # everything for one place

Stale results are never served (the key contains the ruleset and engine version), so --stale only reclaims space.
Use --all when a stored result must not be served any more even though the versions did not change.
"""
import argparse
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    g = ap.add_mutually_exclusive_group(required=True)
    g.add_argument("--count", action="store_true")
    g.add_argument("--stale", action="store_true")
    g.add_argument("--all", action="store_true")
    ap.add_argument("--city", help="limit to one place (slug)")
    a = ap.parse_args()
    from app.config import load_settings
    from app.main import build_service
    from app.rashifal.engine import RULESET_VERSION
    svc = build_service(load_settings())
    if a.count:
        print(f"{svc.repo.count_rashifal()} stored Rashifal results")
        return 0
    if a.stale:
        n = svc.repo.purge_rashifal(RULESET_VERSION, svc.engine_key, a.city)
    else:
        n = svc.repo.purge_rashifal(location_slug=a.city)
    print(f"deleted {n} stored Rashifal results; {svc.repo.count_rashifal()} left")
    return 0


if __name__ == "__main__":
    sys.exit(main())
