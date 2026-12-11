"""End-to-end check against a REAL MongoDB. Only touches the database named by
MONGO_DB (default panchang_engine, the one and only database). Never drops anything.

  .venv\\Scripts\\python scripts\\e2e_real_mongo.py
"""
import os
import sys
import threading
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from fastapi.testclient import TestClient
from bson import ObjectId
from pymongo import MongoClient
from pymongo.errors import DuplicateKeyError

from app.config import Settings, load_settings
from app.main import create_app

s = load_settings()
db_name = os.environ.get("MONGO_DB", "panchang_engine")
assert db_name == "panchang_engine", "refusing to run against any other database"
settings = Settings(mongo_uri=s.mongo_uri, mongo_db=db_name, internal_token="e2e-token")

client = MongoClient(settings.mongo_uri, tz_aware=True, serverSelectionTimeoutMS=4000)
info = client.server_info()
print("MongoDB", info["version"])
db = client[db_name]

app = create_app(settings)           # creates indexes + seeds cities/profiles
api = TestClient(app, raise_server_exceptions=False)
H = {"X-Internal-Token": "e2e-token"}
ok = True


def check(name, cond, detail=""):
    global ok
    ok &= bool(cond)
    print(("PASS " if cond else "FAIL ") + name + (f"  {detail}" if detail else ""))


check("ready", api.get("/ready").status_code == 200)
idx = db["panchang_daily"].index_information()
check("unique compound index", idx.get("uq_location_date_profile_engine", {}).get("unique") is True)
check("2dsphere index", any("2dsphere" in str(v.get("key")) for v in db["locations"].index_information().values()))
check("10 built-in cities present",
      db["locations"].count_documents({"slug": {"$in": ["ahmedabad", "dwarka", "somnath", "mumbai", "delhi", "varanasi", "kolkata", "chennai", "bengaluru", "guwahati"]}}) == 10)
check("2 profiles stored", db["calculation_profiles"].count_documents({}) == 2)

near = list(db["locations"].find({"coordinates": {"$near": {"$geometry": {
    "type": "Point", "coordinates": [72.57, 23.02]}, "$maxDistance": 5000}}}))
check("geo $near finds Ahmedabad", "ahmedabad" in [d["slug"] for d in near])

p = {"date": "2025-03-14", "city": "ahmedabad"}
r1, r2 = api.get("/v1/panchang", params=p, headers=H), api.get("/v1/panchang", params=p, headers=H)
check("first call calculated (or already stored by a previous run)", r1.json().get("source") in ("calculated", "cache"), r1.text[:200] if r1.status_code != 200 else "")
check("second call from cache", r2.json().get("source") == "cache")
n = db["panchang_daily"].count_documents({"localDate": "2025-03-14", "location.id": db["locations"].find_one({"slug": "ahmedabad"})["_id"], "profile.id": "gujarati"})
check("exactly one stored record", n == 1, f"count={n}")

doc = db["panchang_daily"].find_one({"localDate": "2025-03-14", "profile.id": "gujarati"})
check("stored as BSON UTC dates", doc["dayStartAt"].tzinfo is not None and doc["calendar"]["tithi"]["startsAt"].utcoffset().total_seconds() == 0)
check("_id is ObjectId in locations, calculation_profiles, panchang_daily",
      all(isinstance(d["_id"], ObjectId) for c in ("locations", "calculation_profiles", "panchang_daily") for d in db[c].find()))
check("createdAt and updatedAt in locations, calculation_profiles, panchang_daily",
      all("createdAt" in d and "updatedAt" in d for c in ("locations", "calculation_profiles", "panchang_daily") for d in db[c].find()))
check("tithi Purnima", doc["calendar"]["tithi"]["name"] == "Purnima")

try:
    db["panchang_daily"].insert_one(dict(doc, _id=ObjectId()))
    check("duplicate insert rejected", False)
except DuplicateKeyError:
    check("duplicate insert rejected", True)

out = []
q = {"date": "2025-03-16", "city": "delhi"}
th = [threading.Thread(target=lambda: out.append(api.get("/v1/panchang", params=q, headers=H).json().get("source"))) for _ in range(4)]
[t.start() for t in th]; [t.join() for t in th]
n = db["panchang_daily"].count_documents({"localDate": "2025-03-16", "location.id": db["locations"].find_one({"slug": "delhi"})["_id"]})
check("4 concurrent requests -> 1 record", n == 1 and sorted(out).count("calculated") <= 1, f"{sorted(out)} count={n}")

run = api.post("/v1/runs", json={"city": "ahmedabad", "profile": "north_indian", "startDate": "2025-03-14", "endDate": "2025-03-15"}, headers=H)
job = run.json()["jobId"]
st = api.get(f"/v1/runs/{job}", headers=H).json()
check("batch run completed", st["status"] == "completed" and st["persisted"] == 2, str({k: st[k] for k in ("status", "total", "calculated", "persisted", "failed")}))
check("run stored in calculation_runs", db["calculation_runs"].count_documents({"jobId": job}) == 1)
print("\nALL PASSED" if ok else "\nSOME CHECKS FAILED")
sys.exit(0 if ok else 1)
