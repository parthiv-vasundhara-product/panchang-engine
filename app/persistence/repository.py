"""MongoDB persistence. Stores and serves results; calculates nothing."""
from __future__ import annotations

import re
from datetime import datetime, timedelta, timezone

from bson import ObjectId
from pymongo import ASCENDING, DESCENDING, UpdateOne
from pymongo.database import Database
from pymongo.errors import DuplicateKeyError

DAILY_KEY_FIELDS = ("location.id", "localDate", "profile.id",
                    "profile.version", "calculation.engineVersion")


def _now() -> datetime:
    return datetime.now(timezone.utc)


class PanchangRepository:
    def __init__(self, db: Database):
        self.db = db
        self.locations = db["locations"]
        self.profiles = db["calculation_profiles"]
        self.daily = db["panchang_daily"]
        self.runs = db["calculation_runs"]
        self.rashifal = db["rashifal_results"]

    # ---- schema -------------------------------------------------------
    def ensure_indexes(self) -> None:
        # No TTL index on permanent Panchang records (spec section 8).
        self.daily.create_index(
            [(f, ASCENDING) for f in DAILY_KEY_FIELDS],
            unique=True, name="uq_location_date_profile_engine")
        self.daily.create_index(
            [("localDate", ASCENDING), ("location.id", ASCENDING)],
            name="idx_date_location")
        self.locations.create_index([("slug", ASCENDING)], unique=True, name="uq_location_slug")
        self.profiles.create_index([("id", ASCENDING), ("version", ASCENDING)],
                                   unique=True, name="uq_profile_id_version")
        self.locations.create_index([("coordinates", "2dsphere")], name="idx_location_geo")
        self.locations.create_index([("geonameId", ASCENDING)], unique=True, sparse=True, name="uq_location_geonameid")
        self.locations.create_index([("searchNames", ASCENDING), ("population", DESCENDING)], name="idx_location_search")
        # Rashifal results: the key already contains every input and version, so it is the natural unique key.
        self.rashifal.create_index([("key", ASCENDING)], unique=True, name="uq_rashifal_key")
        self.rashifal.create_index([("rulesetVersion", ASCENDING), ("engineKey", ASCENDING)], name="idx_rashifal_versions")
        self.runs.create_index([("jobId", ASCENDING)], unique=True, name="uq_calculation_job")
        self.runs.create_index([("status", ASCENDING), ("createdAt", DESCENDING)],
                               name="idx_calculation_status_created")

    # ---- locations / profiles ----------------------------------------
    def upsert_locations(self, docs: list[dict], insert_only: bool = False) -> None:
        """Slug is the natural key.  insert_only=True never touches a location that already exists
        (used for the built-in seed cities so they can never overwrite imported GeoNames data)."""
        for d in docs:
            d = dict(d)
            d.pop("_id", None)               # MongoDB assigns the ObjectId
            created = d.pop("createdAt", _now())
            now = _now()
            if insert_only:
                self.locations.update_one({"slug": d["slug"]},
                                          {"$setOnInsert": {**d, "createdAt": created, "updatedAt": now}}, upsert=True)
                continue
            d["updatedAt"] = now
            self.locations.update_one(
                {"slug": d["slug"]}, {"$set": d, "$setOnInsert": {"createdAt": created}},
                upsert=True)

    def import_places(self, docs: list[dict]) -> int:
        """Bulk upsert GeoNames places keyed by geonameId.  `slug` and `createdAt` are insert-only, so an
        existing location keeps its slug, ObjectId and createdAt; everything else is refreshed."""
        if not docs:
            return 0
        now = _now()
        pairs = []
        for d in docs:
            d = dict(d)
            slug = d.pop("slug")
            pairs.append(({"geonameId": d["geonameId"]},
                          {"$set": {**d, "updatedAt": now}, "$setOnInsert": {"slug": slug, "createdAt": now}}))
        try:
            self.locations.bulk_write([UpdateOne(f, u, upsert=True) for f, u in pairs], ordered=False)
        except TypeError:
            # In-memory test doubles (mongomock) do not support pymongo's bulk_write; same semantics, one by one.
            for f, u in pairs:
                self.locations.update_one(f, u, upsert=True)
        return len(pairs)

    def adopt_seed_location(self, slug: str, geoname_id: int) -> bool:
        """Attach a GeoNames id to a built-in seed city (same ObjectId and slug), so the import refreshes it."""
        res = self.locations.update_one({"slug": slug, "geonameId": {"$exists": False}},
                                        {"$set": {"geonameId": geoname_id, "updatedAt": _now()}})
        return res.modified_count == 1

    def existing_slugs(self) -> dict[int, str]:
        return {d["geonameId"]: d["slug"]
                for d in self.locations.find({"geonameId": {"$exists": True}}, {"geonameId": 1, "slug": 1})}

    def get_location(self, key: str, state: str | None = None) -> dict | None:
        """Find an active location.  With `state`: by exact city name within that state.  Without: by slug, GeoNames
        id, ObjectId (24-char hex), then by exact city name (the most populous place with that name)."""
        key = key.strip()
        by_population = [("population", DESCENDING)]
        if state and state.strip():
            return self.locations.find_one(
                {"searchNames": key.lower(), "isActive": True,
                 "state": {"$regex": "^" + re.escape(state.strip()) + "$", "$options": "i"}}, sort=by_population)
        found = self.locations.find_one({"slug": key.lower(), "isActive": True})
        if found is None and key.isdigit():
            found = self.locations.find_one({"geonameId": int(key), "isActive": True})
        if found is None and ObjectId.is_valid(key):
            found = self.locations.find_one({"_id": ObjectId(key), "isActive": True})
        if found is None:
            found = self.locations.find_one({"searchNames": key.lower(), "isActive": True}, sort=by_population)
        return found

    def search_locations(self, query: str | None, limit: int = 20) -> list[dict]:
        """Prefix search on lower-cased names (index-backed), most populous first."""
        flt: dict = {"isActive": True}
        if query and query.strip():
            flt["searchNames"] = {"$regex": "^" + re.escape(query.strip().lower())}
        return list(self.locations.find(flt).sort([("population", DESCENDING), ("name", ASCENDING)]).limit(limit))

    def upsert_profile(self, doc: dict) -> None:
        doc = dict(doc)
        doc.pop("_id", None)
        created = doc.pop("createdAt", _now())
        doc["updatedAt"] = _now()
        self.profiles.update_one(
            {"id": doc["id"], "version": doc["version"]},
            {"$set": doc, "$setOnInsert": {"createdAt": created}}, upsert=True)

    # ---- daily records -------------------------------------------------
    def get_daily(self, location_id: ObjectId, local_date: str, profile_id: str,
                  profile_version: str, engine_version: str) -> dict | None:
        return self.daily.find_one({
            "location.id": location_id, "localDate": local_date,
            "profile.id": profile_id, "profile.version": profile_version,
            "calculation.engineVersion": engine_version})

    def get_daily_range(self, location_id: ObjectId, start: str, end: str, profile_id: str,
                        profile_version: str, engine_version: str) -> list[dict]:
        """Stored days between two ISO dates (inclusive) for one location and profile."""
        return list(self.daily.find({
            "location.id": location_id, "localDate": {"$gte": start, "$lte": end},
            "profile.id": profile_id, "profile.version": profile_version,
            "calculation.engineVersion": engine_version}))

    def upsert_daily(self, doc: dict) -> str:
        """Idempotent write. Returns 'inserted' or 'updated'."""
        doc = dict(doc)
        doc.pop("_id", None)                 # MongoDB assigns the ObjectId; uniqueness is the unique index
        created = doc.pop("createdAt", _now())
        doc["updatedAt"] = _now()
        flt = {"location.id": doc["location"]["id"], "localDate": doc["localDate"],
               "profile.id": doc["profile"]["id"], "profile.version": doc["profile"]["version"],
               "calculation.engineVersion": doc["calculation"]["engineVersion"]}
        update = {"$set": doc, "$setOnInsert": {"createdAt": created}}
        for attempt in (1, 2):
            try:
                res = self.daily.update_one(flt, update, upsert=True)
                return "inserted" if res.upserted_id is not None else "updated"
            except DuplicateKeyError:
                # Two writers raced to insert the same key: the retry takes the update path.
                if attempt == 2:
                    raise
        raise AssertionError("unreachable")

    # ---- runs -----------------------------------------------------------
    def create_run(self, run: dict) -> None:
        run = dict(run)
        run.setdefault("createdAt", _now())
        run["updatedAt"] = run["createdAt"]
        self.runs.insert_one(run)

    def update_run(self, job_id: str, fields: dict) -> None:
        self.runs.update_one({"jobId": job_id}, {"$set": {**fields, "updatedAt": _now()}})

    def find_active_run(self, slug: str, start: str, end: str, profile_id: str, max_age_minutes: int = 30) -> str | None:
        """jobId of a queued/running run for the same place, range and profile started recently (a run that
        died with the server is ignored after `max_age_minutes`)."""
        cutoff = _now() - timedelta(minutes=max_age_minutes)
        run = self.runs.find_one({"location.slug": slug, "startDate": start, "endDate": end,
                                  "profile.id": profile_id, "status": {"$in": ["queued", "running"]},
                                  "createdAt": {"$gte": cutoff}}, {"jobId": 1})
        return run["jobId"] if run else None

    def get_run(self, job_id: str) -> dict | None:
        return self.runs.find_one({"jobId": job_id}, {"_id": 0})

    # ---- Rashifal results ---------------------------------------------
    def get_rashifal(self, key: str) -> dict | None:
        return self.rashifal.find_one({"key": key}, {"_id": 0})

    def put_rashifal(self, doc: dict) -> None:
        """Idempotent: two writers for one key leave exactly one record (first writer wins)."""
        try:
            self.rashifal.update_one({"key": doc["key"]}, {"$setOnInsert": {**doc, "createdAt": _now()}}, upsert=True)
        except DuplicateKeyError:          # lost a race with an identical writer: the stored copy is equivalent
            pass

    def count_rashifal(self) -> int:
        return self.rashifal.count_documents({})

    def purge_rashifal(self, ruleset_version: str | None = None, engine_key: str | None = None,
                       location_slug: str | None = None) -> int:
        """Delete stored Rashifal results. With no arguments: all. With the current versions: only the stale ones
        (anything not produced by this ruleset and engine). `location_slug` limits it to one place."""
        query: dict = {}
        if ruleset_version is not None and engine_key is not None:
            query["$or"] = [{"rulesetVersion": {"$ne": ruleset_version}}, {"engineKey": {"$ne": engine_key}}]
        if location_slug:
            query["location.slug"] = location_slug
        return self.rashifal.delete_many(query).deleted_count

