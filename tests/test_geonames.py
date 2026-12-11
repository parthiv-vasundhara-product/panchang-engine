import sys
from pathlib import Path

import mongomock

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from app.geonames import (KEEP_FEATURE_CODES, assign_slugs, parse_row, read_names, read_places, slugify,
                          to_document)
from app.locations import seed_documents
from app.persistence.repository import PanchangRepository

ADMIN1 = {"IN.09": "Gujarat", "IN.24": "Rajasthan"}
ADMIN2 = {"IN.09.1": "Rajkot", "IN.24.2": "Tonk"}


def row(gid, name, lat, lon, code, a1, a2, pop, tz="Asia/Kolkata", alt="", feature_class="P", elev=""):
    return [str(gid), name, name, alt, str(lat), str(lon), feature_class, code, "IN", "", a1, a2, "", "",
            str(pop), elev, "10", tz, "2020-01-01"]


RAJKOT_GJ = row(1, "Rājkot", 22.3, 70.78, "PPLA2", "09", "1", 1390640, alt="Rajkot,राजकोट,Rajkot City")
RAJKOT_RJ = row(2, "Rajkot", 25.7, 75.6, "PPL", "24", "2", 0)
VILLAGE = row(3, "Rajkot", 21.0, 71.0, "PPL", "09", "1", 0)


def test_slugify_strips_diacritics():
    assert slugify("Rājkot") == "rajkot" and slugify("Dwārka  Dham!") == "dwarka-dham"


def test_parse_row_names_state_district_and_search_names():
    p = parse_row(RAJKOT_GJ, ADMIN1, ADMIN2)
    assert (p["state"], p["district"], p["population"]) == ("Gujarat", "Rajkot", 1390640)
    assert "rājkot" in p["searchNames"] and "rajkot" in p["searchNames"] and "rajkot city" in p["searchNames"]
    assert all(n.isascii() or n == "rājkot" for n in p["searchNames"])        # non-Latin alternates dropped
    assert p["timezone"] == "Asia/Kolkata"


def test_disputed_region_timezone_is_forced_to_ist():
    assert parse_row(row(9, "X", 34.0, 74.0, "PPL", "09", "", 0, tz="Asia/Karachi"), ADMIN1, ADMIN2)["timezone"] == "Asia/Kolkata"


def test_read_places_keeps_only_inhabited_places(tmp_path):
    f = tmp_path / "IN.txt"
    rows = [RAJKOT_GJ, row(4, "Old", 1, 1, "PPLQ", "09", "", 0), row(5, "Hill", 1, 1, "MT", "09", "", 0, feature_class="T")]
    f.write_text("\n".join("\t".join(r) for r in rows), encoding="utf-8")
    assert [r[0] for r in read_places(f)] == ["1"] and "PPLQ" not in KEEP_FEATURE_CODES


def test_read_names(tmp_path):
    f = tmp_path / "a1.txt"
    f.write_text("IN.09\tGujarāt\tGujarat\t1\nUS.01\tAlabama\tAlabama\t2\n", encoding="utf-8")
    assert read_names(f) == {"IN.09": "Gujarat"}


def test_slugs_most_populous_gets_plain_slug_and_are_unique_and_stable():
    places = [parse_row(r, ADMIN1, ADMIN2) for r in (RAJKOT_RJ, VILLAGE, RAJKOT_GJ)]
    slugs = assign_slugs(places, {})
    assert slugs[1] == "rajkot"                       # the 1.39 million city, regardless of input order
    assert slugs[2] == "rajkot-rajasthan"
    assert slugs[3] == "rajkot-gujarat"
    assert len(set(slugs.values())) == 3
    assert assign_slugs(list(reversed(places)), {}) == slugs
    # a later import never renames an existing slug, and new places avoid taken slugs
    later = assign_slugs(places + [parse_row(row(7, "Rajkot", 1, 1, "PPL", "09", "1", 5), ADMIN1, ADMIN2)], slugs)
    assert all(later[k] == v for k, v in slugs.items()) and later[7] not in slugs.values()


def test_to_document_shape():
    d = to_document(parse_row(RAJKOT_GJ, ADMIN1, ADMIN2), "rajkot")
    assert d["coordinates"] == {"type": "Point", "coordinates": [70.78, 22.3]}
    assert d["geonameId"] == 1 and d["isActive"] is True and d["source"] == "geonames" and "_id" not in d


def _repo():
    repo = PanchangRepository(mongomock.MongoClient(tz_aware=True)["t"])
    repo.ensure_indexes()
    return repo


def test_import_is_idempotent_keeps_slug_id_and_created_at():
    repo = _repo()
    p = parse_row(RAJKOT_GJ, ADMIN1, ADMIN2)
    repo.import_places([to_document(p, "rajkot")])
    first = repo.locations.find_one({"geonameId": 1})
    repo.import_places([to_document(p, "something-else")])     # slug is insert-only
    again = repo.locations.find_one({"geonameId": 1})
    assert repo.locations.count_documents({}) == 1
    assert again["_id"] == first["_id"] and again["slug"] == "rajkot" and again["createdAt"] == first["createdAt"]
    assert again["updatedAt"] >= first["updatedAt"]


def test_seed_cities_are_adopted_and_never_overwritten_by_startup_seeding():
    repo = _repo()
    repo.upsert_locations(seed_documents(), insert_only=True)
    seed = repo.locations.find_one({"slug": "ahmedabad"})
    assert repo.adopt_seed_location("ahmedabad", 1279233) is True
    assert repo.adopt_seed_location("ahmedabad", 1279233) is False       # already adopted
    ahm = row(1279233, "Ahmedabad", 23.02579, 72.58727, "PPL", "09", "", 6357693)
    repo.import_places([to_document(parse_row(ahm, ADMIN1, ADMIN2), "ahmedabad")])
    repo.upsert_locations(seed_documents(), insert_only=True)            # next app start
    cur = repo.locations.find_one({"slug": "ahmedabad"})
    assert cur["_id"] == seed["_id"] and cur["latitude"] == 23.02579 and cur["source"] == "geonames"
    assert repo.locations.count_documents({"slug": "ahmedabad"}) == 1


def test_search_is_prefix_and_orders_by_population_and_get_location_by_geonameid():
    repo = _repo()
    repo.import_places([to_document(parse_row(r, ADMIN1, ADMIN2), s) for r, s in
                        ((RAJKOT_GJ, "rajkot"), (RAJKOT_RJ, "rajkot-rajasthan"), (VILLAGE, "rajkot-gujarat"))])
    hits = repo.search_locations("RAJ")
    assert [h["slug"] for h in hits][0] == "rajkot" and len(hits) == 3
    assert repo.search_locations("kot") == []                             # prefix, not substring
    assert [h["slug"] for h in repo.search_locations("rājkot")] == ["rajkot"]   # diacritic spelling
    assert repo.get_location("1")["slug"] == "rajkot"                     # by GeoNames id
    assert repo.get_location("rajkot-rajasthan")["state"] == "Rajasthan"
    assert repo.get_location("nope") is None
