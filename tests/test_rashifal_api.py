from datetime import date

import mongomock
from fastapi.testclient import TestClient

from app.config import Settings
from app.main import create_app


class FakeAdapter:
    convention = "drik-v1"

    def sidereal_planetary_positions(self, instant):
        names = ("sun", "moon", "mars", "mercury", "jupiter", "venus", "saturn", "rahu", "ketu")
        positions = {}
        for index, name in enumerate(names):
            positions[name] = {
                "longitude": float(index * 40),
                "speed": -0.1 if name in ("rahu", "ketu") else 0.4,
                "retrograde": name in ("rahu", "ketu"),
            }
        return {
            "referenceTime": instant.isoformat(),
            "ayanamsha": "Lahiri true (test fixture)",
            "nodeMethod": "mean",
            "positions": positions,
        }


def make_client():
    db = mongomock.MongoClient(tz_aware=True)["rashifal_api_test"]
    app = create_app(Settings(internal_token="test-token"), db=db, adapter=FakeAdapter())
    return TestClient(app), {"X-Internal-Token": "test-token"}


def test_daily_rashifal_route_returns_categories_and_transits():
    client, headers = make_client()
    response = client.get(
        "/v1/rashifal/daily",
        params={"rashi": "virgo", "date": "2026-12-11", "lang": "gu"},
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
    response = client.get("/v1/rashifal/transits", params={"date": "2026-12-11"}, headers=headers)
    assert response.status_code == 200, response.text
    assert len(response.json()["positions"]) == 9


def test_daily_rashifal_rejects_unknown_sign():
    client, headers = make_client()
    response = client.get(
        "/v1/rashifal/daily",
        params={"rashi": "ophiuchus", "date": "2026-12-11"},
        headers=headers,
    )
    assert response.status_code == 422


def test_weekly_rashifal_route_returns_monday_to_sunday_aggregation():
    client, headers = make_client()
    response = client.get(
        "/v1/rashifal/weekly",
        params={"rashi": "virgo", "date": "2026-12-11", "lang": "hi"},
        headers=headers,
    )
    assert response.status_code == 200, response.text
    body = response.json()
    assert body["period"] == "weekly"
    assert body["weekStart"] == "2026-12-07"
    assert body["weekEnd"] == "2026-12-13"
    assert len(body["daily"]) == 7
    assert set(body["categories"]) == {"love", "career", "health", "money"}
