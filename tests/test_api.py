"""API + persistence tests (mongomock; no real MongoDB needed)."""
import sys
import threading
from datetime import date
from pathlib import Path

import mongomock
import pytest
from bson import ObjectId
from fastapi.testclient import TestClient
from pymongo.errors import DuplicateKeyError

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
pytestmark = pytest.mark.skipif(not (ROOT / "data" / "de440s.bsp").exists(),
                                reason="de440s.bsp not downloaded")

from app.config import Settings
from app.main import create_app
from app.rules.registry import ProfileError, ProfileRegistry

TOKEN = "test-token"
H = {"X-Internal-Token": TOKEN}
HOLI = {"date": "2025-03-14", "city": "ahmedabad"}


@pytest.fixture(scope="module")
def adapter():
    from app.astronomy.ephemeris import AstronomyAdapter
    return AstronomyAdapter()


@pytest.fixture(scope="module")
def db():
    return mongomock.MongoClient(tz_aware=True)["panchang_test"]


@pytest.fixture(scope="module")
def client(adapter, db):
    app = create_app(Settings(internal_token=TOKEN), db=db, adapter=adapter)
    return TestClient(app, raise_server_exceptions=False)


# ---- profiles ----------------------------------------------------------
def test_registry_loads_both_profiles():
    reg = ProfileRegistry()
    assert {p.id for p in reg.all()} == {"gujarati", "north_indian"}
    assert reg.get("north-indian").primary_month_system == "purnimanta"
    assert reg.get("gujarati").primary_month_system == "amanta"


def test_registry_rejects_unsupported_ayanamsha(tmp_path):
    src = (ROOT / "app/rules/profiles/gujarati.toml").read_text()
    (tmp_path / "bad.toml").write_text(src.replace('ayanamsha = "lahiri"', 'ayanamsha = "raman"'))
    with pytest.raises(ProfileError):
        ProfileRegistry(tmp_path)


# ---- auth / basic ------------------------------------------------------
def test_health_is_public_and_ready_checks_db(client):
    assert client.get("/health").json() == {"status": "ok"}
    assert client.get("/ready").status_code == 200


def test_internal_endpoints_require_token(client):
    assert client.get("/v1/cities").status_code == 401
    assert client.get("/v1/cities", headers={"X-Internal-Token": "wrong"}).status_code == 401
    assert client.get("/v1/cities", headers=H).status_code == 200


def test_refuses_to_start_without_token(adapter, db):
    with pytest.raises(RuntimeError):
        create_app(Settings(), db=db, adapter=adapter)


def test_indexes_created(db):
    names = set(db["panchang_daily"].index_information())
    assert "uq_location_date_profile_engine" in names and "idx_date_location" in names
    assert "uq_calculation_job" in db["calculation_runs"].index_information()
    assert "uq_location_slug" in db["locations"].index_information()


def test_cities_search(client):
    r = client.get("/v1/cities", params={"search": "ahme"}, headers=H).json()
    assert [c["slug"] for c in r] == ["ahmedabad"]
    assert len(client.get("/v1/cities", headers=H).json()) == 10


# ---- read-through cache + idempotency -------------------------------------
def test_daily_calculates_then_serves_from_database(client, db):
    r1 = client.get("/v1/panchang", params=HOLI, headers=H)
    assert r1.status_code == 200, r1.text
    assert r1.json()["source"] == "calculated"
    r2 = client.get("/v1/panchang", params=HOLI, headers=H)
    assert r2.json()["source"] == "cache"
    assert r2.json()["data"]["calculation"]["inputHash"] == r1.json()["data"]["calculation"]["inputHash"]
    assert db["panchang_daily"].count_documents({"localDate": "2025-03-14"}) == 1

    d = r1.json()["data"]
    assert d["calendar"]["tithi"]["name"] == "Purnima"
    assert d["calendar"]["vara"]["name"] == "Friday"
    assert d["calendar"]["masa"]["primarySystem"] == "amanta"          # gujarati profile
    assert d["calendar"]["samvat"]["primaryYear"] == 2081               # Kartikadi
    assert d["calculation"]["status"] == "quality_gate_passed"
    assert d["calculation"]["referenceValidation"] == "not_verified"
    assert d["calculation"]["traditionalReview"] == "pending"
    assert d["calculation"]["engineVersion"] == "1.2.1+drik-v1@1"
    assert d["sun"]["sunrise"]["status"] == "available"
    assert {t["type"] for t in d["timings"]} >= {"rahu_kaal", "choghadiya", "hora"}


def test_stored_timestamps_are_utc_bson_dates(db):
    doc = db["panchang_daily"].find_one({"localDate": "2025-03-14"})
    assert doc["dayStartAt"].tzinfo is not None
    assert doc["calendar"]["tithi"]["startsAt"].utcoffset().total_seconds() == 0
    assert doc["location"]["timezone"] == "Asia/Kolkata"


def test_profiles_are_stored_separately(client, db):
    r = client.get("/v1/panchang", params={**HOLI, "profile": "north_indian"}, headers=H)
    assert r.json()["source"] == "calculated"
    d = r.json()["data"]
    assert d["calendar"]["masa"]["primarySystem"] == "purnimanta"
    assert d["calendar"]["samvat"]["primaryYear"] == 2081               # Chaitradi (same this day)
    assert db["panchang_daily"].count_documents({"localDate": "2025-03-14"}) == 2


def test_repository_upsert_is_idempotent_and_unique_index_enforced(client, db):
    repo = client.app.state.service.repo
    doc = db["panchang_daily"].find_one({"localDate": "2025-03-14", "profile.id": "gujarati"})
    for _ in range(3):
        assert repo.upsert_daily(doc) == "updated"
    assert db["panchang_daily"].count_documents({"localDate": "2025-03-14", "profile.id": "gujarati"}) == 1
    dup = dict(doc, _id=ObjectId())
    with pytest.raises(DuplicateKeyError):
        db["panchang_daily"].insert_one(dup)


def test_concurrent_requests_make_one_record(client, db):
    params = {"date": "2025-03-15", "city": "mumbai"}
    out = []
    ts = [threading.Thread(target=lambda: out.append(
        client.get("/v1/panchang", params=params, headers=H).json()["source"])) for _ in range(3)]
    [t.start() for t in ts]
    [t.join() for t in ts]
    assert sorted(out) == ["cache", "cache", "calculated"]
    assert db["panchang_daily"].count_documents({"localDate": "2025-03-15", "location.id": db["locations"].find_one({"slug": "mumbai"})["_id"]}) == 1


# ---- errors -----------------------------------------------------------------
@pytest.mark.parametrize("params,status,code", [
    ({"date": "2099-01-01", "city": "ahmedabad"}, 400, "DATE_OUT_OF_SUPPORTED_RANGE"),
    ({"date": "1700-01-01", "city": "ahmedabad"}, 400, "DATE_OUT_OF_SUPPORTED_RANGE"),
    ({"date": "2025-03-14", "city": "atlantis"}, 404, "UNKNOWN_LOCATION"),
    ({"date": "2025-03-14", "city": "ahmedabad", "profile": "nope"}, 404, "UNKNOWN_PROFILE"),
    ({"date": "not-a-date", "city": "ahmedabad"}, 422, "INVALID_REQUEST"),
])
def test_error_responses(client, params, status, code):
    r = client.get("/v1/panchang", params=params, headers=H)
    assert r.status_code == status
    assert r.json()["error"]["code"] == code


def test_coordinates_are_calculated_and_not_stored(client, db):
    before = db["panchang_daily"].count_documents({})
    p = {"date": "2025-03-14", "lat": 23.0225, "lon": 72.5714}
    r = client.get("/v1/panchang", params=p, headers=H)
    j = r.json()
    assert r.status_code == 200 and j["source"] == "calculated-not-stored"
    assert j["data"]["location"]["latitude"] == 23.0225 and j["data"]["calendar"]["tithi"]["name"] == "Purnima"
    assert db["panchang_daily"].count_documents({}) == before
    assert client.get("/v1/panchang", params={**p, "tz": "Mars/Olympus"}, headers=H).status_code == 400
    assert client.get("/v1/panchang", params={**p, "lat": 123}, headers=H).status_code == 422


@pytest.mark.parametrize("params", [
    {"date": "2025-03-14"},                                           # neither city nor coordinates
    {"date": "2025-03-14", "city": "ahmedabad", "lat": 23, "lon": 72},  # both
    {"date": "2025-03-14", "lat": 23},                                 # lat without lon
])
def test_city_or_coordinates_required_exactly_one(client, params):
    r = client.get("/v1/panchang", params=params, headers=H)
    assert r.status_code == 422 and r.json()["error"]["code"] == "INVALID_REQUEST"


def test_city_by_name_state_and_default_date(client, db):
    from app.geonames import to_document, parse_row
    rows = [["2", "Rajkot", "Rajkot", "", "25.7", "75.6", "P", "PPL", "IN", "", "24", "", "", "", "0", "", "", "Asia/Kolkata", ""],
            ["1", "Rajkot", "Rajkot", "", "22.3", "70.78", "P", "PPLA2", "IN", "", "09", "", "", "", "1390640", "", "", "Asia/Kolkata", ""]]
    client.app.state.service.repo.import_places(
        [to_document(parse_row(r, {"IN.09": "Gujarat", "IN.24": "Rajasthan"}, {}), slug)
         for r, slug in zip(rows, ("rajkot-rajasthan", "rajkot"))])
    base = {"date": "2025-03-14"}
    assert client.get("/v1/panchang", params={**base, "city": "RAJKOT"}, headers=H).json()["data"]["location"]["state"] == "Gujarat"
    r = client.get("/v1/panchang", params={**base, "city": "rajkot", "state": "rajasthan"}, headers=H)
    assert r.json()["data"]["location"]["state"] == "Rajasthan"
    assert client.get("/v1/panchang", params={**base, "city": "rajkot", "state": "Goa"}, headers=H).status_code == 404



def test_date_defaults_to_today_and_a_given_date_wins(client):
    from datetime import datetime
    from zoneinfo import ZoneInfo
    today = datetime.now(ZoneInfo("Asia/Kolkata")).date().isoformat()
    for p in ({"city": "ahmedabad"}, {"lat": 23.0225, "lon": 72.5714}):
        r = client.get("/v1/panchang", params=p, headers=H)
        assert r.status_code == 200 and r.json()["data"]["localDate"] == today          # no date -> today
        r = client.get("/v1/panchang", params={**p, "date": "2025-03-14"}, headers=H)
        assert r.json()["data"]["localDate"] == "2025-03-14"                            # given date is used


# ---- batch run -----------------------------------------------------------
def test_run_job_tracks_progress_and_reuses_records(client, db):
    body = {"city": "ahmedabad", "profile": "gujarati", "startDate": "2025-03-14", "endDate": "2025-03-15"}
    r = client.post("/v1/runs", json=body, headers=H)
    assert r.status_code == 202
    job = r.json()["jobId"]
    run = client.get(f"/v1/runs/{job}", headers=H).json()   # TestClient runs background task first
    assert run["status"] == "completed", run
    assert (run["total"], run["persisted"], run["failed"]) == (2, 2, 0)
    assert run["calculated"] == 1          # 14 Mar was already stored; only 15 Mar is new
    assert client.get("/v1/runs/doesnotexist", headers=H).status_code == 404
    big = dict(body, startDate="2020-01-01", endDate="2025-01-01")
    assert client.post("/v1/runs", json=big, headers=H).json()["error"]["code"] == "RANGE_TOO_LARGE"



def test_batch_initialization_service_error_marks_job_failed(client, monkeypatch):
    from app.services.panchang_service import ServiceError

    svc = client.app.state.service
    job_id = svc.create_run("ahmedabad", "gujarati", date(2025, 3, 14), date(2025, 3, 15))
    monkeypatch.setattr(svc, "resolve_profile",
                        lambda *args, **kwargs: (_ for _ in ()).throw(
                            ServiceError("UNKNOWN_PROFILE", "profile unavailable", 404)))
    svc.execute_run(job_id)
    run = svc.repo.get_run(job_id)
    assert run["status"] == "failed"
    assert run["validationStatus"] == "failed"
    assert run["failed"] == 2
    assert run["errors"][0]["code"] == "UNKNOWN_PROFILE"
    assert run["completedAt"] is not None


def test_batch_unexpected_initialization_error_marks_job_failed(client, monkeypatch):
    svc = client.app.state.service
    job_id = svc.create_run("ahmedabad", "gujarati", date(2025, 3, 14), date(2025, 3, 15))
    monkeypatch.setattr(svc, "resolve_location",
                        lambda *args, **kwargs: (_ for _ in ()).throw(RuntimeError("private details")))
    svc.execute_run(job_id)
    run = svc.repo.get_run(job_id)
    assert run["status"] == "failed"
    assert run["validationStatus"] == "failed"
    assert run["failed"] == 2
    assert run["errors"][0]["code"] == "INITIALIZATION_FAILED"
    assert "private details" not in run["errors"][0]["message"]
    assert run["completedAt"] is not None


def test_selftest(client):
    r = client.get("/v1/selftest", headers=H)
    assert r.status_code == 200 and r.json()["passed"] is True


# ---- ids and timestamps --------------------------------------------------------
def test_ids_are_default_objectids_in_all_three_collections(client, db):
    for name in ("locations", "calculation_profiles", "panchang_daily"):
        docs = list(db[name].find())
        assert docs, name
        assert all(isinstance(d["_id"], ObjectId) for d in docs), name


def test_created_and_updated_at_exist_by_default_in_all_three_collections(client, db):
    for name in ("locations", "calculation_profiles", "panchang_daily"):
        for d in db[name].find():
            assert d["createdAt"].tzinfo is not None and d["updatedAt"].tzinfo is not None, name
            assert d["updatedAt"] >= d["createdAt"], name


def test_reupsert_keeps_id_and_created_at_but_moves_updated_at(client, db):
    repo = client.app.state.service.repo
    before = db["panchang_daily"].find_one({"localDate": "2025-03-14", "profile.id": "gujarati"})
    repo.upsert_daily(before)
    repo.upsert_locations([{"slug": "ahmedabad", "name": "Ahmedabad", "isActive": True}])
    repo.upsert_profile({"id": "gujarati", "version": before["profile"]["version"], "name": "Gujarati"})
    after = db["panchang_daily"].find_one({"localDate": "2025-03-14", "profile.id": "gujarati"})
    assert after["_id"] == before["_id"] and after["createdAt"] == before["createdAt"]
    assert after["updatedAt"] >= before["updatedAt"]
    loc = db["locations"].find_one({"slug": "ahmedabad"})
    prof = db["calculation_profiles"].find_one({"id": "gujarati"})
    assert db["locations"].count_documents({"slug": "ahmedabad"}) == 1
    assert db["calculation_profiles"].count_documents({"id": "gujarati"}) == 1
    assert loc["updatedAt"] >= loc["createdAt"] and prof["updatedAt"] >= prof["createdAt"]


def test_api_returns_object_ids_as_hex_strings(client, db):
    r = client.get("/v1/panchang", params=HOLI, headers=H).json()["data"]
    assert isinstance(r["_id"], str) and len(r["_id"]) == 24
    assert isinstance(r["location"]["id"], str) and len(r["location"]["id"]) == 24
    cities = client.get("/v1/cities", headers=H).json()
    assert all(len(c["id"]) == 24 for c in cities)
    # a city can be addressed by slug or by its ObjectId string
    by_id = client.get("/v1/panchang", params={"date": HOLI["date"], "city": cities[0]["id"]}, headers=H)
    assert by_id.status_code == 200


# ---- month view + precompute ---------------------------------------------------------------------
def test_month_returns_stored_days_compactly_and_lists_missing(client):
    for d in ("2025-06-11", "2025-06-25"):
        assert client.get("/v1/panchang", params={"date": d, "city": "ahmedabad"}, headers=H).status_code == 200
    r = client.get("/v1/panchang/month", params={"year": 2025, "month": 6, "city": "ahmedabad", "fill": "false"}, headers=H)
    j = r.json()
    assert r.status_code == 200 and j["complete"] is False and j["fillJobId"] is None
    assert [d["date"] for d in j["days"]] == ["2025-06-11", "2025-06-25"] and len(j["missing"]) == 28
    holi = j["days"][0]
    assert holi["tithi"]["name"] == "Purnima" and holi["markers"] == ["purnima"] and holi["weekday"] == "Wednesday"
    assert holi["sunrise"].startswith("2025-06-11T05:") and holi["sunrise"].endswith("+05:30")     # local time
    assert set(holi) == {"date", "weekday", "paksha", "tithi", "nakshatra", "yoga", "karana", "sunrise", "sunset", "markers"}
    assert j["days"][1]["markers"] == ["amavasya"]
    assert j["location"]["slug"] == "ahmedabad" and "_id" not in j and j["location"]["id"]


def test_month_never_calculates_and_fill_queues_one_background_run(client, db, monkeypatch):
    svc = client.app.state.service
    started = []
    monkeypatch.setattr(svc, "execute_run", lambda job_id: started.append(job_id))      # do not really calculate 31 days
    before = db["panchang_daily"].count_documents({})
    p = {"year": 2025, "month": 4, "city": "ahmedabad"}
    a = client.get("/v1/panchang/month", params=p, headers=H).json()
    b = client.get("/v1/panchang/month", params=p, headers=H).json()
    assert db["panchang_daily"].count_documents({}) == before                      # request never calculates
    assert a["complete"] is False and a["days"] == [] and len(a["missing"]) == 30
    assert a["fillJobId"] and a["statusUrl"] == f"/v1/runs/{a['fillJobId']}"
    assert b["fillJobId"] == a["fillJobId"] and started == [a["fillJobId"]]          # same run reused, queued once
    run = client.get(a["statusUrl"], headers=H).json()
    assert run["startDate"] == "2025-04-01" and run["endDate"] == "2025-04-30" and run["total"] == 30


@pytest.mark.parametrize("params,status,code", [
    ({"year": 2025, "month": 13, "city": "ahmedabad"}, 422, "INVALID_REQUEST"),
    ({"year": 2025, "month": 3}, 422, "INVALID_REQUEST"),
    ({"year": 2099, "month": 1, "city": "ahmedabad"}, 400, "DATE_OUT_OF_SUPPORTED_RANGE"),
    ({"year": 2025, "month": 3, "city": "atlantis"}, 404, "UNKNOWN_LOCATION"),
])
def test_month_errors(client, params, status, code):
    r = client.get("/v1/panchang/month", params=params, headers=H)
    assert r.status_code == status and r.json()["error"]["code"] == code


def test_month_needs_token(client):
    assert client.get("/v1/panchang/month", params={"year": 2025, "month": 3, "city": "ahmedabad"}).status_code == 401


def test_precompute_skips_stored_days_and_reports_failures(client, monkeypatch):
    sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
    import precompute
    monkeypatch.setattr(precompute, "_svc", client.app.state.service)
    first = precompute.run_city("ahmedabad", "2025-05-01", 2, "gujarati", False)
    assert (first["calculated"], first["cached"], first["failed"]) == (2, 0, 0)
    again = precompute.run_city("ahmedabad", "2025-05-01", 2, "gujarati", False)
    assert (again["calculated"], again["cached"]) == (0, 2)                                # stored days are skipped
    bad = precompute.run_city("ahmedabad", "2099-01-01", 1, "gujarati", False)
    assert bad["failed"] == 1 and "DATE_OUT_OF_SUPPORTED_RANGE" in bad["errors"][0]
    assert precompute.parse_cities("Surat, Rajkot@Rajasthan, # note") == [("Surat", None), ("Rajkot", "Rajasthan")]
    assert precompute.parse_cities("Surat\n# note\nRajkot@Rajasthan") == [("Surat", None), ("Rajkot", "Rajasthan")]


def test_dotenv_file_is_loaded_and_real_environment_wins(tmp_path):
    from app.config import load_dotenv, load_settings
    f = tmp_path / ".env"
    f.write_text('# comment\nINTERNAL_API_TOKEN="from-file"\nMONGO_DB=file_db\nexport SUPPORTED_END=2030-12-31\n', encoding="utf-8")
    env = {"MONGO_DB": "from-shell"}
    load_dotenv(f, env)
    s = load_settings(env)
    assert s.internal_token == "from-file" and s.mongo_db == "from-shell" and s.supported_end.year == 2030
    load_dotenv(tmp_path / "missing.env", env)                                     # no file is fine


# ---- Phase 1: convention in cache key / metadata, Kshaya fail-closed ------------------------------
def test_calculation_records_convention_and_rule_sets(client):
    d = client.get("/v1/panchang", params=HOLI, headers=H).json()["data"]
    c = d["calculation"]
    assert c["convention"] == "drik-v1" and c["conventionVersion"] == "1"
    assert c["ruleSets"] == {"masa": "masa-v2", "timings": "standard-v4",
                             "nakshatraMuhurtas": "nakshatra-muhurta-v1"}
    assert len(c["ephemerisSha256"]) == 64
    assert c["engineVersion"] == "1.2.1+drik-v1@1"


def test_other_convention_has_separate_cache_key(adapter):
    from app.config import cache_version
    assert cache_version("drik-v1", "1") == "1.2.1+drik-v1@1"
    assert cache_version("astronomical", "1") == "1.2.1+astronomical@1"
    with pytest.raises(ValueError):
        cache_version("drik-v1", "")


def test_input_hash_changes_with_convention(adapter):
    from datetime import date
    from app.rules.registry import ProfileRegistry
    from app.services.document import input_hash
    loc = {"latitude": 23.02, "longitude": 72.57, "timezone": "Asia/Kolkata"}
    prof = ProfileRegistry().get("gujarati")
    a = input_hash(date(2025, 3, 14), loc, prof, adapter.identity())
    b = input_hash(date(2025, 3, 14), loc, prof, {**adapter.identity(), "convention": "astronomical"})
    assert a != b


def test_kshaya_possible_is_not_published(client, db, monkeypatch):
    import app.services.panchang_service as ps
    real = ps.compute_daily

    def fake(adapter, loc, d):
        r = real(adapter, loc, d)
        r["masa"]["kshayaPossible"] = True
        return r
    monkeypatch.setattr(ps, "compute_daily", fake)
    r = client.get("/v1/panchang", params={"date": "2025-03-20", "city": "ahmedabad"}, headers=H)
    assert r.status_code == 422
    assert r.json()["error"]["code"] == "UNSUPPORTED_CALENDAR_CASE"
    assert db["panchang_daily"].count_documents({"localDate": "2025-03-20"}) == 0
