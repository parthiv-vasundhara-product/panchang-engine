"""Import India populated places from GeoNames into `locations` (idempotent; safe to re-run).

  .venv\Scripts\python -I scripts\import_geonames.py [data\geonames]

Needs, in the directory: IN.txt (unzipped from IN.zip), admin1CodesASCII.txt, admin2Codes.txt, all from
https://download.geonames.org/export/dump/ .  Uses MONGO_URI / MONGO_DB (default panchang_engine).
Existing slugs, ObjectIds and createdAt never change; the built-in seed cities are adopted by name+state
(so 'ahmedabad' stays the same record but now carries GeoNames coordinates).  Data licence: CC BY 4.0, GeoNames.
"""
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from pymongo import MongoClient

from app.config import load_settings
from app.geonames import assign_slugs, parse_row, read_names, read_places, to_document
from app.locations import _SEED
from app.persistence.repository import PanchangRepository

BATCH = 5000


def main() -> None:
    folder = Path(sys.argv[1]) if len(sys.argv) > 1 else Path(__file__).resolve().parents[1] / "data" / "geonames"
    s = load_settings()
    t0 = time.time()
    admin1, admin2 = read_names(folder / "admin1CodesASCII.txt"), read_names(folder / "admin2Codes.txt")
    places = [parse_row(r, admin1, admin2) for r in read_places(folder / "IN.txt")]
    print(f"parsed {len(places):,} places in {time.time() - t0:.0f}s")

    client = MongoClient(s.mongo_uri, tz_aware=True, serverSelectionTimeoutMS=5000)
    repo = PanchangRepository(client[s.mongo_db])
    repo.ensure_indexes()

    # adopt the built-in seed cities: most populous GeoNames place with the same name and state
    adopted = 0
    for slug, name, state, _lat, _lon in _SEED:
        cands = [p for p in places if p["asciiName"].lower() == name.lower() and p["state"] == state]
        if cands:
            best = max(cands, key=lambda p: p["population"])
            adopted += repo.adopt_seed_location(slug, best["geonameId"])
    print(f"adopted {adopted} seed cities")

    slugs = assign_slugs(places, repo.existing_slugs())
    done = 0
    for i in range(0, len(places), BATCH):
        done += repo.import_places([to_document(p, slugs[p["geonameId"]]) for p in places[i:i + BATCH]])
        print(f"  {done:,}/{len(places):,}", end="\r", flush=True)
    print(f"\nimported {done:,} places into {s.mongo_db}.locations in {time.time() - t0:.0f}s")
    print("locations now:", repo.locations.count_documents({}))


if __name__ == "__main__":
    main()
