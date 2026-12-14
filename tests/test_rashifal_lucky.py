"""Lucky colour and number: fixed per sign, present in every period and language, localised."""
import sys
from datetime import date
from pathlib import Path

import mongomock
import pytest
from fastapi.testclient import TestClient

from app.config import Settings
from app.main import create_app
from app.rashifal import engine as E
from app.rashifal.lucky import COLOR_NAMES, DAY_NAMES, PLANET_DAY, PLANET_LUCKY, RULERS, lucky_for

sys.path.insert(0, str(Path(__file__).resolve().parent))
from rashifal_fakes import FakeAdapter  # noqa: E402

H = {"X-Internal-Token": "test-token"}


@pytest.fixture()
def client():
    db = mongomock.MongoClient(tz_aware=True)["rashifal_lucky_test"]
    return TestClient(create_app(Settings(internal_token="test-token"), db=db, adapter=FakeAdapter()))


def test_every_sign_has_a_ruler_colour_and_a_single_digit_number():
    assert len(RULERS) == len(E.RASHIS) == 12
    for index in range(12):
        data = lucky_for(index, "en", E.PLANET_NAMES)
        assert data["color"] in COLOR_NAMES["en"] and 1 <= data["number"] <= 9
        assert data["rulingPlanet"] == RULERS[index]


def test_known_traditional_pairs():
    expected = {"aries": ("red", 9), "taurus": ("pink", 6), "gemini": ("green", 5), "cancer": ("white", 2),
                "leo": ("orange", 1), "virgo": ("green", 5), "libra": ("pink", 6), "scorpio": ("red", 9),
                "sagittarius": ("yellow", 3), "capricorn": ("blue", 8), "aquarius": ("blue", 8),
                "pisces": ("yellow", 3)}
    for index, sign in enumerate(E.RASHIS):
        data = lucky_for(index, "en", E.PLANET_NAMES)
        assert (data["color"], data["number"]) == expected[sign], sign


def test_colour_and_planet_labels_are_translated_for_every_language():
    assert set(COLOR_NAMES["en"]) == set(COLOR_NAMES["hi"]) == set(COLOR_NAMES["gu"]) == {c for c, _ in PLANET_LUCKY.values()}
    virgo = {lang: lucky_for(5, lang, E.PLANET_NAMES) for lang in E.LANGUAGES}
    assert virgo["en"]["colorLabel"] == "Green" and virgo["en"]["rulingPlanetLabel"] == "Mercury"
    assert virgo["hi"]["colorLabel"] == "हरा" and virgo["hi"]["rulingPlanetLabel"] == "बुध"
    assert virgo["gu"]["colorLabel"] == "લીલો" and virgo["gu"]["rulingPlanetLabel"] == "બુધ"
    assert len({v["color"] for v in virgo.values()}) == 1          # the key stays language independent


@pytest.mark.parametrize("period", ["daily", "weekly", "monthly", "yearly"])
def test_lucky_is_in_every_period_and_does_not_change_with_the_date(client, period):
    one = client.get("/v1/rashifal", params={"rashi": "virgo", "period": period, "date": "2026-12-12",
                                             "city": "ahmedabad", "lang": "gu"}, headers=H).json()
    other = client.get("/v1/rashifal", params={"rashi": "virgo", "period": period, "date": "2026-03-03",
                                               "city": "ahmedabad", "lang": "gu"}, headers=H).json()
    assert one["lucky"] == other["lucky"] == {"color": "green", "colorLabel": "લીલો", "number": 5,
                                               "day": "wednesday", "dayLabel": "બુધવાર",
                                               "rulingPlanet": "mercury", "rulingPlanetLabel": "બુધ"}
    assert "traditional association" in one["calculation"]["luckyBasis"]


def test_lucky_does_not_affect_scores():
    for sign in E.RASHIS:
        with_lucky = E.generate_daily_rashifal(FakeAdapter(), date(2026, 12, 12), sign, "en", "Asia/Kolkata", 23.0, 72.5)
        assert "lucky" in with_lucky and set(with_lucky["scores"]) == {"love", "career", "health", "money"}


def test_stored_records_use_the_new_schema_so_older_results_are_never_served(client):
    svc = client.app.state.service
    key = svc.rashifal_key("virgo", "daily", date(2026, 12, 12), "en", "ahmedabad", "Asia/Kolkata", 23.0, 72.5)
    assert key.startswith("v3|")
    svc.repo.put_rashifal({"key": key.replace("v3|", "v2|", 1), "rulesetVersion": "x", "engineKey": "y",
                           "result": {"no": "lucky"}})        # an old-layout record
    body = client.get("/v1/rashifal", params={"rashi": "virgo", "date": "2026-12-12", "city": "ahmedabad"},
                      headers=H).json()
    assert body["source"] == "calculated" and "lucky" in body


def test_lucky_day_is_the_weekday_of_the_ruling_planet_for_every_sign():
    expected = {"aries": "tuesday", "taurus": "friday", "gemini": "wednesday", "cancer": "monday", "leo": "sunday",
                "virgo": "wednesday", "libra": "friday", "scorpio": "tuesday", "sagittarius": "thursday",
                "capricorn": "saturday", "aquarius": "saturday", "pisces": "thursday"}
    for index, sign in enumerate(E.RASHIS):
        assert lucky_for(index, "en", E.PLANET_NAMES)["day"] == expected[sign], sign
    assert set(PLANET_DAY.values()) == set(DAY_NAMES["en"]) == set(DAY_NAMES["hi"]) == set(DAY_NAMES["gu"])
    assert len(set(PLANET_DAY.values())) == 7                     # seven planets, seven distinct weekdays


def test_lucky_day_labels_are_translated():
    virgo = {lang: lucky_for(5, lang, E.PLANET_NAMES) for lang in E.LANGUAGES}
    assert (virgo["en"]["dayLabel"], virgo["hi"]["dayLabel"], virgo["gu"]["dayLabel"]) == ("Wednesday", "बुधवार", "બુધવાર")
    assert len({v["day"] for v in virgo.values()}) == 1
