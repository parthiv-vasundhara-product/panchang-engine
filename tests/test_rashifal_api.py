import sys
from datetime import date
from pathlib import Path

import mongomock
from fastapi.testclient import TestClient

from app.config import Settings
from app.main import create_app

sys.path.insert(0, str(Path(__file__).resolve().parent))
from rashifal_fakes import FakeAdapter  # noqa: E402


def make_client():
    db = mongomock.MongoClient(tz_aware=True)["rashifal_api_test"]
    app = create_app(Settings(internal_token="test-token"), db=db, adapter=FakeAdapter())
    return TestClient(app), {"X-Internal-Token": "test-token"}


def test_daily_rashifal_route_returns_categories_and_transits():
    client, headers = make_client()
    response = client.get(
        "/v1/rashifal/daily",
        params={"rashi": "virgo", "date": "2026-12-11", "lang": "gu", "lat": 23.0225, "lon": 72.5714},
        headers=headers,
    )
    assert response.status_code == 200, response.text
    body = response.json()
    assert body["sign"] == "virgo"
    assert body["language"] == "gu"
    assert set(body["categories"]) == {"love", "career", "health", "money"}
    assert len(body["transits"]) == 9


def test_transits_route_requires_internal_token():
    client, headers = make_client()
    assert client.get("/v1/rashifal/transits", params={"date": "2026-12-11"}).status_code == 401
    response = client.get("/v1/rashifal/transits", params={"date": "2026-12-11", "lat": 23.0225, "lon": 72.5714}, headers=headers)
    assert response.status_code == 200, response.text
    assert len(response.json()["positions"]) == 9


def test_all_rashifal_routes_require_explicit_coordinates():
    client, headers = make_client()
    requests = [
        ("/v1/rashifal/daily", {"rashi": "virgo", "date": "2026-12-11"}),
        ("/v1/rashifal/weekly", {"rashi": "virgo", "date": "2026-12-11"}),
        ("/v1/rashifal/transits", {"date": "2026-12-11"}),
    ]
    for path, params in requests:
        response = client.get(path, params=params, headers=headers)
        assert response.status_code == 422, (path, response.text)


def test_daily_rashifal_rejects_unknown_sign():
    client, headers = make_client()
    response = client.get(
        "/v1/rashifal/daily",
        params={"rashi": "ophiuchus", "date": "2026-12-11", "lat": 23.0225, "lon": 72.5714},
        headers=headers,
    )
    assert response.status_code == 422


def test_weekly_rashifal_route_returns_monday_to_sunday_aggregation():
    client, headers = make_client()
    response = client.get(
        "/v1/rashifal/weekly",
        params={"rashi": "virgo", "date": "2026-12-11", "lang": "hi", "lat": 23.0225, "lon": 72.5714},
        headers=headers,
    )
    assert response.status_code == 200, response.text
    body = response.json()
    assert body["period"] == "weekly"
    assert body["weekStart"] == "2026-12-07"
    assert body["weekEnd"] == "2026-12-13"
    assert len(body["daily"]) == 7
    assert set(body["categories"]) == {"love", "career", "health", "money"}
