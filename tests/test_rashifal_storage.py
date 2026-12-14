"""Stored Rashifal results: read-through, keys, versions, fallback, purge, concurrency."""
import sys
import threading
import time
from datetime import date
from pathlib import Path

import mongomock
import pytest
from fastapi.testclient import TestClient

from app.config import Settings
from app.main import create_app

sys.path.insert(0, str(Path(__file__).resolve().parent))
from rashifal_fakes import FakeAdapter  # noqa: E402

H = {"X-Internal-Token": "test-token"}
BASE = {"rashi": "virgo", "date": "2026-12-12", "city": "ahmedabad"}


class Counting:
    """Wraps the service's calculation so tests can count real calculations."""
    def __init__(self, svc):
        self.calls = 0
        self.inner = svc._calculate_rashifal
        svc._calculate_rashifal = self

    def __call__(self, *a, **k):
        self.calls += 1
        return self.inner(*a, **k)


@pytest.fixture()
def env():
    db = mongomock.MongoClient(tz_aware=True)["rashifal_storage_test"]
    app = create_app(Settings(internal_token="test-token"), db=db, adapter=FakeAdapter())
    svc = app.state.service
    return TestClient(app), svc, Counting(svc)


def get(client, **params):
    return client.get("/v1/rashifal", params={**BASE, **params}, headers=H)


def test_second_request_for_the_same_city_sign_period_and_date_comes_from_the_database(env):
    client, svc, counter = env
    first, second = get(client), get(client)
    assert (first.json()["source"], second.json()["source"]) == ("calculated", "cache")
    assert counter.calls == 1 and svc.repo.count_rashifal() == 1
    a, b = first.json(), second.json()
    a.pop("source"); b.pop("source")
    assert a == b                                   # the stored copy is identical to the fresh calculation


def test_other_sign_language_or_date_is_a_separate_record(env):
    client, svc, counter = env
    get(client)
    for extra in ({"rashi": "leo"}, {"lang": "hi"}, {"date": "2026-12-13"}, {"period": "monthly"}):
        assert get(client, **extra).json()["source"] == "calculated", extra
    assert counter.calls == 5 and svc.repo.count_rashifal() == 5


def test_sign_aliases_share_one_record(env):
    client, svc, counter = env
    get(client, rashi="virgo")
    assert get(client, rashi="kanya").json()["source"] == "cache"
    assert counter.calls == 1


def test_any_day_of_the_same_week_or_month_or_year_shares_one_record(env):
    client, svc, counter = env
    get(client, period="weekly", date="2026-12-07")
    assert get(client, period="weekly", date="2026-12-13").json()["source"] == "cache"       # Mon..Sun
    assert get(client, period="weekly", date="2026-12-14").json()["source"] == "calculated"  # next week
    get(client, period="monthly", date="2026-12-01")
    assert get(client, period="monthly", date="2026-12-31").json()["source"] == "cache"
    get(client, period="yearly", date="2026-01-05")
    assert get(client, period="yearly", date="2026-11-20").json()["source"] == "cache"
    assert get(client, period="yearly", date="2027-01-05").json()["source"] == "calculated"


def test_free_coordinates_are_calculated_every_time_and_never_stored(env):
    client, svc, counter = env
    params = {"rashi": "virgo", "date": "2026-12-12", "lat": 23.0225, "lon": 72.5714}
    for _ in range(2):
        response = client.get("/v1/rashifal", params=params, headers=H)
        assert response.json()["source"] == "calculated"
    assert counter.calls == 2 and svc.repo.count_rashifal() == 0


def test_a_new_ruleset_version_never_reuses_an_old_record(env, monkeypatch):
    client, svc, counter = env
    get(client)
    monkeypatch.setattr("app.services.panchang_service.RULESET_VERSION", "gochar-next-9.9.9")
    assert get(client).json()["source"] == "calculated"
    assert svc.repo.count_rashifal() == 2


def test_a_changed_engine_identity_never_reuses_an_old_record(env):
    client, svc, counter = env
    get(client)
    svc.engine_key = svc.engine_key + "+other"
    assert get(client).json()["source"] == "calculated"


def test_refresh_recalculates_and_leaves_exactly_one_record(env):
    client, svc, counter = env
    get(client)
    assert get(client, refresh="true").json()["source"] == "calculated"
    assert counter.calls == 2 and svc.repo.count_rashifal() == 1
    assert get(client).json()["source"] == "cache"


def test_unique_index_keeps_one_record_per_key(env):
    client, svc, counter = env
    svc.repo.put_rashifal({"key": "k", "result": {"n": 1}, "rulesetVersion": "r", "engineKey": "e"})
    svc.repo.put_rashifal({"key": "k", "result": {"n": 2}, "rulesetVersion": "r", "engineKey": "e"})
    assert svc.repo.count_rashifal() == 1 and svc.repo.get_rashifal("k")["result"] == {"n": 1}
    assert any(i.get("unique") for i in svc.repo.rashifal.index_information().values())


def test_storage_failures_never_fail_the_request(env):
    client, svc, counter = env

    def boom(*a, **k):
        raise RuntimeError("mongo down")
    svc.repo.get_rashifal = boom
    svc.repo.put_rashifal = boom
    response = get(client)
    assert response.status_code == 200 and response.json()["source"] == "calculated"
    assert response.json()["scores"]


def test_parallel_requests_for_one_key_calculate_once(env):
    client, svc, counter = env
    slow = svc._calculate_rashifal

    def delayed(*a, **k):
        time.sleep(0.2)
        return slow(*a, **k)
    svc._calculate_rashifal = delayed
    results = []

    def run():
        results.append(svc.rashifal("virgo", "daily", date(2026, 12, 12), "en", "Asia/Kolkata", 23.0225, 72.5714,
                                    slug="ahmedabad")[1])
    threads = [threading.Thread(target=run) for _ in range(8)]
    [t.start() for t in threads]; [t.join() for t in threads]
    assert sorted(results) == ["cache"] * 7 + ["calculated"]
    assert counter.calls == 1 and svc.repo.count_rashifal() == 1


def test_purge_stale_keeps_current_versions_and_purge_all_clears(env):
    client, svc, counter = env
    get(client)
    svc.repo.put_rashifal({"key": "old1", "rulesetVersion": "gochar-experimental-2.0.0", "engineKey": svc.engine_key,
                           "location": {"slug": "ahmedabad"}, "result": {}})
    svc.repo.put_rashifal({"key": "old2", "rulesetVersion": "x", "engineKey": "old-engine",
                           "location": {"slug": "surat"}, "result": {}})
    from app.rashifal.engine import RULESET_VERSION
    assert svc.repo.purge_rashifal(RULESET_VERSION, svc.engine_key) == 2        # only the two stale ones
    assert svc.repo.count_rashifal() == 1 and get(client).json()["source"] == "cache"
    svc.repo.put_rashifal({"key": "surat1", "rulesetVersion": RULESET_VERSION, "engineKey": svc.engine_key,
                           "location": {"slug": "surat"}, "result": {}})
    assert svc.repo.purge_rashifal(location_slug="surat") == 1
    assert svc.repo.purge_rashifal() == 1 and svc.repo.count_rashifal() == 0


def test_stored_document_records_inputs_and_versions_without_personal_data(env):
    client, svc, counter = env
    get(client)
    doc = svc.repo.rashifal.find_one({})
    assert doc["rashi"] == "virgo" and doc["period"] == "daily" and doc["periodKey"] == "2026-12-12"
    assert doc["language"] == "en" and doc["location"]["slug"] == "ahmedabad"
    assert doc["rulesetVersion"] and doc["engineKey"] and doc["createdAt"]
    assert set(doc) == {"_id", "key", "schema", "rulesetVersion", "engineKey", "rashi", "period", "periodKey",
                        "language", "location", "result", "createdAt"}


# ---- precompute job ----
import importlib.util  # noqa: E402


def _load_script(name):
    spec = importlib.util.spec_from_file_location(name, Path(__file__).resolve().parents[1] / "scripts" / f"{name}.py")
    module = importlib.util.module_from_spec(spec)
    sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
    spec.loader.exec_module(module)
    return module


def test_precompute_plan_lists_each_period_once():
    pre = _load_script("rashifal_precompute")
    items = pre.plan(date(2026, 12, 28), days=8, months=2, years=2)
    daily = [d for p, d in items if p == "daily"]
    assert daily == [date(2026, 12, 28) + __import__("datetime").timedelta(days=i) for i in range(8)]
    assert [d for p, d in items if p == "weekly"] == [date(2026, 12, 28), date(2027, 1, 4)]   # Mon of each week
    assert [d for p, d in items if p == "monthly"] == [date(2026, 12, 1), date(2027, 1, 1)]
    assert [d for p, d in items if p == "yearly"] == [date(2026, 1, 1), date(2027, 1, 1)]
    assert len(items) == len(set(items))


def test_precompute_stores_everything_then_skips_on_the_second_run(env):
    client, svc, counter = env
    pre = _load_script("rashifal_precompute")
    items = pre.plan(date(2026, 12, 12), days=2, months=1, years=1)          # 2 daily + 1 weekly + 1 month + 1 year
    first = pre.precompute_city(svc, "ahmedabad", items, ["en", "hi"])
    assert first["failed"] == 0 and first["calculated"] == 5 * 2 * 12 and first["stored"] == 0
    assert svc.repo.count_rashifal() == 120
    second = pre.precompute_city(svc, "ahmedabad", items, ["en", "hi"])
    assert second["calculated"] == 0 and second["stored"] == 120
    # a user request for any of those is now a database hit
    assert get(client, rashi="pisces", lang="hi", date="2026-12-13").json()["source"] == "cache"
    assert get(client, rashi="aries", period="yearly", date="2026-05-05").json()["source"] == "cache"
