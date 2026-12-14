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
        params={"rashi": "virgo", "date": "2026-12-11", "lang": "gu", "lat": 23.0225, "lon": 72.5714, "timezone": "Asia/Kolkata"},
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
    assert client.get("/v1/rashifal/transits", params={"date": "2026-12-11", "timezone": "Asia/Kolkata"}).status_code == 401
    response = client.get("/v1/rashifal/transits", params={"date": "2026-12-11", "lat": 23.0225, "lon": 72.5714, "timezone": "Asia/Kolkata"}, headers=headers)
    assert response.status_code == 200, response.text
    assert len(response.json()["positions"]) == 9


def test_all_rashifal_routes_require_a_place():
    client, headers = make_client()
    requests = [
        ("/v1/rashifal/daily", {"rashi": "virgo", "date": "2026-12-11", "timezone": "Asia/Kolkata"}),
        ("/v1/rashifal/weekly", {"rashi": "virgo", "date": "2026-12-11", "timezone": "Asia/Kolkata"}),
        ("/v1/rashifal/transits", {"date": "2026-12-11", "timezone": "Asia/Kolkata"}),
    ]
    for path, params in requests:
        response = client.get(path, params=params, headers=headers)
        assert response.status_code == 422, (path, response.text)


def test_daily_rashifal_rejects_unknown_sign():
    client, headers = make_client()
    response = client.get(
        "/v1/rashifal/daily",
        params={"rashi": "ophiuchus", "date": "2026-12-11", "lat": 23.0225, "lon": 72.5714, "timezone": "Asia/Kolkata"},
        headers=headers,
    )
    assert response.status_code == 422


def test_weekly_rashifal_route_returns_monday_to_sunday_aggregation():
    client, headers = make_client()
    response = client.get(
        "/v1/rashifal/weekly",
        params={"rashi": "virgo", "date": "2026-12-11", "lang": "hi", "lat": 23.0225, "lon": 72.5714, "timezone": "Asia/Kolkata"},
        headers=headers,
    )
    assert response.status_code == 200, response.text
    body = response.json()
    assert body["period"] == "weekly"
    assert body["weekStart"] == "2026-12-07"
    assert body["weekEnd"] == "2026-12-13"
    assert len(body["daily"]) == 7
    assert set(body["categories"]) == {"love", "career", "health", "money"}


def test_timezone_defaults_to_asia_kolkata_for_coordinates():
    client, headers = make_client()
    base = {"date": "2026-12-11", "lat": 23.0225, "lon": 72.5714}
    for path, extra in (("daily", {"rashi": "virgo"}), ("weekly", {"rashi": "virgo"}), ("transits", {})):
        response = client.get(f"/v1/rashifal/{path}", params={**base, **extra}, headers=headers)
        assert response.status_code == 200, (path, response.text)
    daily = client.get("/v1/rashifal/daily", params={**base, "rashi": "virgo"}, headers=headers).json()
    assert daily["window"]["timezone"] == "Asia/Kolkata"


def test_default_timezone_is_still_checked_against_the_longitude():
    client, headers = make_client()
    # No timezone sent: the Asia/Kolkata default must not silently accept New York coordinates.
    response = client.get("/v1/rashifal/daily", headers=headers,
                          params={"rashi": "virgo", "date": "2026-12-11", "lat": 40.7128, "lon": -74.006})
    assert response.status_code == 422 and "implausible" in response.text


def test_city_name_resolves_coordinates_and_timezone():
    client, headers = make_client()
    for path, extra in (("daily", {"rashi": "virgo"}), ("weekly", {"rashi": "virgo"}), ("transits", {})):
        response = client.get(f"/v1/rashifal/{path}", params={"date": "2026-12-11", "city": "ahmedabad", **extra},
                              headers=headers)
        assert response.status_code == 200, (path, response.text)
    window = client.get("/v1/rashifal/daily", headers=headers,
                        params={"rashi": "virgo", "date": "2026-12-11", "city": "ahmedabad"}).json()["window"]
    assert window["timezone"] == "Asia/Kolkata"
    assert abs(window["latitude"] - 23.02) < 0.1 and abs(window["longitude"] - 72.57) < 0.1


def test_unknown_city_is_a_404_and_city_with_coordinates_or_neither_is_422():
    client, headers = make_client()
    base = {"rashi": "virgo", "date": "2026-12-11"}
    assert client.get("/v1/rashifal/daily", params={**base, "city": "nowhere-land"}, headers=headers).status_code == 404
    both = {**base, "city": "ahmedabad", "lat": 23.0, "lon": 72.5}
    assert client.get("/v1/rashifal/daily", params=both, headers=headers).status_code == 422
    assert client.get("/v1/rashifal/daily", params=base, headers=headers).status_code == 422
    assert client.get("/v1/rashifal/daily", params={**base, "lat": 23.0}, headers=headers).status_code == 422


def test_timezone_that_is_implausible_for_the_longitude_is_rejected():
    client, headers = make_client()
    # Asia/Kolkata with New York coordinates would give a sunrise window about 10 hours wrong.
    for path, extra in (("daily", {"rashi": "virgo"}), ("weekly", {"rashi": "virgo"}), ("transits", {})):
        response = client.get(f"/v1/rashifal/{path}", params={"date": "2026-12-11", "lat": 40.7128, "lon": -74.006,
                                                                "timezone": "Asia/Kolkata", **extra}, headers=headers)
        assert response.status_code == 422, (path, response.text)
        assert "implausible" in response.text
    ok = client.get("/v1/rashifal/transits", params={"date": "2026-12-11", "lat": 40.7128, "lon": -74.006,
                                                     "timezone": "America/New_York"}, headers=headers)
    assert ok.status_code == 200, ok.text


def test_wide_single_clock_zones_and_the_date_line_are_not_falsely_rejected():
    client, headers = make_client()
    cases = [("Asia/Shanghai", 39.9, 116.4), ("Asia/Shanghai", 39.5, 76.0), ("Pacific/Kiritimati", 1.9, -157.4),
             ("Pacific/Auckland", -36.85, 174.76), ("Europe/Madrid", 43.3, -8.4), ("Asia/Kolkata", 23.0225, 72.5714)]
    for tz, lat, lon in cases:
        r = client.get("/v1/rashifal/transits", params={"date": "2026-12-11", "lat": lat, "lon": lon, "timezone": tz}, headers=headers)
        assert r.status_code == 200, (tz, lon, r.text)


# ---- single GET /v1/rashifal route with period=daily|weekly|monthly|yearly ----
def test_single_route_serves_all_four_periods():
    client, headers = make_client()
    base = {"rashi": "virgo", "date": "2026-12-12", "city": "ahmedabad"}
    expected = {"daily": ("date", "2026-12-12"), "weekly": ("weekStart", "2026-12-07"),
                "monthly": ("periodStart", "2026-12-01"), "yearly": ("periodStart", "2026-01-01")}
    for period, (key, value) in expected.items():
        response = client.get("/v1/rashifal", params={**base, "period": period}, headers=headers)
        assert response.status_code == 200, (period, response.text)
        body = response.json()
        assert body["period"] == period and body[key] == value
        assert set(body["scores"]) == {"love", "career", "health", "money"}
        assert set(body["categories"]) == {"love", "career", "health", "money"}
    assert client.get("/v1/rashifal", params={**base, "period": "yearly"}, headers=headers).json()["periodEnd"] == "2026-12-31"


def test_single_route_period_defaults_to_daily_and_matches_the_legacy_routes():
    client, headers = make_client()
    params = {"rashi": "virgo", "date": "2026-12-12", "lat": 23.0225, "lon": 72.5714, "lang": "hi"}
    def body(response):
        data = response.json()
        data.pop("source", None)          # only the new route reports where the result came from
        return data
    assert body(client.get("/v1/rashifal", params=params, headers=headers)) == \
        body(client.get("/v1/rashifal/daily", params=params, headers=headers))
    assert body(client.get("/v1/rashifal", params={**params, "period": "weekly"}, headers=headers)) == \
        body(client.get("/v1/rashifal/weekly", params=params, headers=headers))


def test_single_route_month_bounds_and_leap_year():
    client, headers = make_client()
    base = {"rashi": "leo", "city": "ahmedabad", "period": "monthly"}
    body = client.get("/v1/rashifal", params={**base, "date": "2028-02-10"}, headers=headers).json()
    assert (body["periodStart"], body["periodEnd"]) == ("2028-02-01", "2028-02-29")
    body = client.get("/v1/rashifal", params={**base, "date": "2026-12-31"}, headers=headers).json()
    assert (body["periodStart"], body["periodEnd"]) == ("2026-12-01", "2026-12-31")


def test_single_route_validates_period_place_and_supported_dates():
    client, headers = make_client()
    base = {"rashi": "virgo", "date": "2026-12-12", "city": "ahmedabad"}
    assert client.get("/v1/rashifal", params={**base, "period": "hourly"}, headers=headers).status_code == 422
    assert client.get("/v1/rashifal", params={"rashi": "virgo", "period": "monthly"}, headers=headers).status_code == 422
    assert client.get("/v1/rashifal", params={**base, "period": "yearly", "date": "2036-06-01"},
                      headers=headers).status_code == 400
    assert client.get("/v1/rashifal", params=base).status_code == 401
